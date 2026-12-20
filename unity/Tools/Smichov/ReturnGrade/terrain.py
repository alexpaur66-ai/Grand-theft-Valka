"""Grade the 652 m Anděl return (#324) into the district height field.

The route itself comes from AndelReturn (#324): its smoothed ČÚZK DMR 5G
centre profile (`profile.csv`, route 1). The game terrain is not on the
lidar datum: along this route the offset is −187.08 m at the Na Bělidle cut
and −193.43 m at the Nádražní stub. The target therefore is the lidar
profile plus an offset that runs linearly in station between the two
shipped ends, so both joins meet the existing road heights exactly. That
tilt is a design choice; it adds 6.35 m over 652 m (0.97 %) to the lidar
grade.

The correction is a smooth field on a 1.5 m grid:

* inside CORE metres of the centreline the ground takes the target height
  of the nearest station (flat crossfall, as on the shipped side streets);
* it fades out with a smoothstep to zero at CORE + FADE metres;
* it is held at zero on and within 2.25 m of the shipped paving, fading in
  over a further HOLD metres; that is zero for the shipped paving
  (roads, tram tracks, footways and tactile paths of `surfaces.district()`
  before #324), so existing streets, tracks and kerbs keep their heights;
* at both ends the target equals the shipped road height exactly (the
  linear offset is pinned there), and HOLD keeps the shipped stubs fixed.

All work is offline. The runtime only reads the finished PG01 triangles.
"""
import csv
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PITCH = 1.5
CORE = 8.5      # half road (≤3.5 m) + 1.38 m shoulder + footway + bench, design value
FADE = 25.0     # design value
HOLD = 3.0      # design value
JOIN = 60.0     # design value
SMOOTH = 8.0    # lidar profile smoothing (Gaussian sigma, m), design value
# Grid covers the route bounds (x 72.7…355.5, z −182.5…−25.5) plus CORE+FADE.
WEST, SOUTH, EAST, NORTH = 30.0, -228.0, 399.0, 12.0
# Shipped ground stops at surfaces.OUTER east edge.
OUTER_EAST = 336.0
PROFILE = 'unity/Tools/Smichov/AndelReturn/profile.csv'


def pinned_root():
    """Folder that holds the pinned #324 files (unity/Tools/Smichov/AndelReturn)."""
    import os
    return Path(os.environ.get('RETURN_GRADE_PIN', HERE.parents[3]))


@lru_cache(maxsize=1)
def profile():
    path = pinned_root() / PROFILE
    lines = [l for l in path.read_text(encoding='utf-8').splitlines() if not l.startswith('#')]
    rows = [r for r in csv.DictReader(lines) if r['route'] == '1']
    return np.array([[float(r[k]) for k in ('s', 'x', 'z', 'lidar_m')] for r in rows])


def _district_height(x, z):
    """Shipped height before this layer (geometry.elevation without ReturnGrade)."""
    import geometry
    from DriveLinks.terrain import reshape
    return reshape(x, z, geometry.district_elevation(x, z))


@lru_cache(maxsize=1)
def target():
    """Station, x, z, target game height and shipped height along the centreline."""
    from scipy.ndimage import gaussian_filter1d
    s, x, z, lidar = profile().T
    # The checked-in profile is a TIN sample every 2 m with short 6–8 %
    # steps (s 451, 561); smooth it like the #324 grade figure.
    lidar = gaussian_filter1d(lidar, SMOOTH / np.median(np.diff(s)), mode='nearest')
    game = _district_height(x, z)
    off0, off1 = game[0] - lidar[0], game[-1] - lidar[-1]
    tgt = lidar + off0 + (off1 - off0) * s / s[-1]
    # Both ends equal the shipped height by construction, but east of the
    # Na Bělidle cut the shipped radar ground rises 0.8 m in 20 m while the
    # lidar falls, and the held strip beside the shipped paving keeps that
    # ground. Blend from the shipped ground into the target over JOIN m at
    # both ends so the new road leaves each cut without a step.
    t = _smooth(np.minimum(s, s[-1] - s) / JOIN)
    tgt = game + (tgt - game) * t
    return np.column_stack([s, x, z, tgt, game])


@lru_cache(maxsize=1)
def held():
    """Shipped paving that must keep its height (district before #324)."""
    import shapely as sh
    from surfaces import district
    d = district()
    box = sh.box(WEST, SOUTH, EAST, NORTH)
    return sh.intersection(sh.union_all([d['road'], d['sidewalk'], d['gravel']]), box)


def _smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


@lru_cache(maxsize=1)
def fields():
    """Grid x, z, weight and correction (metres to add to the shipped height)."""
    import shapely as sh
    from scipy.ndimage import gaussian_filter
    s, px, pz, tgt, _ = target().T
    line = sh.LineString(np.column_stack([px, pz]))
    x, z = np.meshgrid(np.arange(WEST, EAST + .1, PITCH), np.arange(SOUTH, NORTH + .1, PITCH))
    pts = sh.points(x, z)
    dist = sh.distance(pts, line)
    along = sh.line_locate_point(line, pts)
    hold = held()
    sh.prepare(hold)
    dhold = sh.distance(pts, hold)
    # Nodes within one cell diagonal of shipped paving stay at zero, so a
    # bilinear lookup anywhere on that paving reads exactly zero.
    keep = _smooth((dhold - PITCH * 1.5) / HOLD)
    weight = (1 - _smooth((dist - CORE) / FADE)) * keep
    # Cumulative length of the polyline matches the profile stations to 2 cm.
    height = np.interp(along, np.r_[0, np.cumsum(np.hypot(np.diff(px), np.diff(pz)))], tgt)
    base = _district_height(x, z)
    corr = weight * (height - base)
    # Light smoothing removes the kink where the nearest station jumps at
    # inside corners; re-pin the held paving afterwards.
    corr = gaussian_filter(corr, 1.0, mode='nearest') * keep
    return x, z, weight, corr


def reshape(x, z, original):
    """Add the return correction; zero outside the grid and on shipped paving."""
    if np.ndim(x) == np.ndim(z) == 0 and not (WEST < x < EAST and SOUTH < z < NORTH):
        return original
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    active = (x > WEST) & (x < EAST - PITCH) & (z > SOUTH) & (z < NORTH - PITCH)
    if not np.any(active):
        return original
    from scipy.ndimage import map_coordinates
    corr = fields()[3]
    uv = np.array([(z[active] - SOUTH) / PITCH, (x[active] - WEST) / PITCH])
    result = np.array(original, dtype=float, copy=True)
    result[active] += map_coordinates(corr, uv, order=1)
    return result if result.ndim else float(result)


def mask_geojson():
    """Influence mask: cells where the correction can be non-zero (weight > 0)."""
    import shapely as sh
    x, z, weight, corr = fields()
    cells = sh.box(x - PITCH / 2, z - PITCH / 2, x + PITCH / 2, z + PITCH / 2)[weight > 1e-6]
    area = sh.union_all(cells).simplify(.5)
    s, px, pz, tgt, game = target().T
    feats = [dict(type='Feature', properties=dict(kind='influence', pitch_m=PITCH, core_m=CORE,
                  fade_m=FADE, join_m=JOIN, hold_m=HOLD, frame='game metres, +X east, +Z north'),
                  geometry=json.loads(sh.to_geojson(sh.set_precision(area, .01))))]
    feats.append(dict(type='Feature', properties=dict(kind='beyond_ground_east', x_min=OUTER_EAST),
                      geometry=json.loads(sh.to_geojson(sh.set_precision(
                          sh.intersection(area, sh.box(OUTER_EAST, SOUTH, EAST, NORTH)), .01)))))
    return dict(type='FeatureCollection', features=feats)
