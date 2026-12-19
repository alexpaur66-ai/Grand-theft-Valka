"""Offline photo-walk views from reachable foot positions (tasks 143–145).

    python3 -I unity/Tools/PhotoWalk/photowalk.py           # rewrite views.csv and summary.json
    python3 -I unity/Tools/PhotoWalk/photowalk.py --check   # fail if either is stale

For each authored landmark the generator searches the baked walking
surface near a seed for the standing eye that sees most of the landmark,
aims at it, and measures framing, tolerances and light on the actual
packs the player loads. See README.md for the method and limits.
"""
import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from world import (EYE_HEIGHT, FAR_CLIP, MAX_FOCAL, MIN_FOCAL, Ground, World,  # noqa: E402
                   focal_for, forward, light_towards_source, vfov_for, yaw_pitch)

VIEWS_CSV = HERE / 'views.csv'
SUMMARY = HERE / 'summary.json'

ASPECT = 16 / 9
FILL = .8                      # landmark spans 80% of the binding frame side
SEARCH_STEP = 1.0              # m between candidate eyes
SEARCH_SAMPLES = 64            # rays per candidate during the search
FULL_SAMPLES = 256             # rays for the chosen eye
RING = (.5, 1., 1.5, 2., 3.)   # radii tried for the position tolerance
# Walking surfaces a photographer may stand on. Asphalt and setts carry
# cars and trams in this district, so they are left out.
SIDEWALK, GRASS, GRAVEL = 2, 3, 4
KERB = .75
SURFACES = {0: 'asphalt', 1: 'cobble', 2: 'sidewalk', 3: 'grass', 4: 'gravel'}
# FreeDriveMap.cs: the walker stops 2 m inside the district boundary.
WEST, EAST, NORTH, SOUTH = -432., 336., 192., -2160.
ANDEL_SHOP_METAL = ('Architecture/Andel:Shop aluminium', 'Architecture/Andel:Shop painted steel')

# Lock a tested camera mark with radius=0 when the composition relies on
# a particular sight line. It still has to pass the same surface and FOV tests.
# Authored landmarks. 'mesh' targets use triangles of the named batches
# inside the box; 'sky' targets are points on the skyline layer (map
# positions from Architecture/Horizon), tested against meshes up to the
# far clip only.
VIEWS = [
    dict(id='andel-golden-corner', district='Anděl', look='afternoon',
         landmark='Zlatý Anděl', detail='glass prow and shop profiles over Nádražní',
         brief='Frame the glass prow above the aluminium shopfronts from the opposite pavement.',
         target=dict(kind='mesh', batches=('Architecture/Andel:Curtain wall', 'Architecture/Andel:Bronze',
                                           *ANDEL_SHOP_METAL),
                     box=((-36, 0, -46), (-8, 27, -14))),
         seed=(-50, 4), radius=0, distance=(25, 70)),
    dict(id='andel-shopfronts-dusk', district='Anděl', look='blue_hour',
         landmark='Zlatý Anděl', detail='aluminium bakery entrance beneath the lit Plzeňská soffit',
         brief='From the bakery-side pavement, frame the door profiles, kick plates and lit soffit.',
         target=dict(kind='mesh', batches=(*ANDEL_SHOP_METAL, 'Architecture/Andel:Shop glass',
                                           'Architecture/Andel:Soffit lights', 'Architecture/Andel:Enamel and shop signs'),
                     box=((-10.9, .10, -19.85), (-3.8, 4.46, -16.35))),
         seed=(-5.3, -10.2), radius=0, distance=(4, 12)),
    dict(id='domovy-letters-dusk', district='Ženské domovy', look='blue_hour',
         landmark='Ženské domovy', detail='raised name and warm light over the main entrance',
         brief='At blue hour, frame the raised name above the warm entrance light from the north court.',
         target=dict(kind='mesh', batches=('Smichov/Domovy:Domovy · metalwork', 'Smichov/Fixtures:Furniture 03'),
                     box=((-79, 6, -374.3), (-75, 11, -373.2))),
         seed=(-77.5, -364), radius=0, distance=(5, 20)),
    dict(id='domovy-court-wing', district='Ženské domovy', look='afternoon',
         landmark='Ženské domovy', detail='sunlit east wing across the north court',
         brief='With the afternoon sun behind you, fit the full height of the east wing across the north court.',
         target=dict(kind='mesh', batches=('Smichov/Domovy:Domovy · windows and doors', 'Smichov/Domovy:Domovy · plaster east'),
                     box=((-59, 6, -372), (-56.5, 29, -346))),
         seed=(-79, -350), radius=10, distance=(15, 40)),
    dict(id='knizeci-red-canopies', district='Na Knížecí', look='afternoon',
         landmark='Na Knížecí bus station', detail='red columns and flat roof of the middle island shelter',
         brief='From the south end of the middle island, look along the shelter so its red columns recede in a line.',
         target=dict(kind='mesh', batches=('Smichov/Terminal:Na Knížecí canopies solid',),
                     obox=(47.98, -364.30, 11.41, 32.5, 6.0, 0, 7)),
         seed=(50.5, -406), radius=0, distance=(15, 70)),
    dict(id='knizeci-bay-lights-night', district='Na Knížecí', look='night',
         landmark='Na Knížecí bus station', detail='bay lights under the shelter roofs',
         brief='At night, stand off the north end of the islands and follow the rows of bay lights under the roofs.',
         target=dict(kind='mesh', batches=('Smichov/Terminal:Terminal edge Furniture bay lights',),
                     box=((22, 4, -396), (74, 7, -332))),
         seed=(56, -326), radius=12, distance=(10, 70)),
    dict(id='konvarce-vysehrad', district='Na Konvářce', look='afternoon',
         landmark='Vyšehrad, Basilica of Saints Peter and Paul', detail='both spires above the far bluff',
         brief='Use the longest lens from the verge where both spires clear the garage roof.',
         target=dict(kind='sky', points=[(982.86, y, -834.33) for y in (72.35, 77.35, 82.35, 87.35, 92.35)] +
                                        [(981.81, y, -851.19) for y in (72.35, 77.35, 82.35, 87.35, 92.35)]),
         # Moved 2026-12-19: the edge houses (EdgeHouses/) pad the verge terrain up 0.6 m, so the old
         # mark lost its clear ring; this one 7 m north-west keeps a 3 m clear ring.
         seed=(26.697, -2098.482), radius=0, distance=(0, 1e9)),
    dict(id='konvarce-pankrac-dusk', district='Na Konvářce', look='blue_hour',
         landmark='Pankrác, City Tower', detail='the tower against the evening sky over the garages',
         brief='Look east from the hill at blue hour. Fill the upper half with the Pankrác skyline.',
         target=dict(kind='sky', points=[(2315.0, y, -2405.5) for y in np.linspace(127.8, 182.3, 8).round(2)]),
         seed=(34.2, -2108.19), radius=6, distance=(0, 1e9)),
]


def walkable(ground, x, z):
    if min(x - WEST, EAST - x, z - SOUTH, NORTH - z) < 2:
        return None
    y, kind = ground.sample(x, z)
    if y is None or kind not in (SIDEWALK, GRASS, GRAVEL) or ground.blocked(x, z, .30):
        return None
    # WalkModel.Footing: terrain within 0.25 m may vary by 0.30 m at most.
    h = [ground.sample(x + dx, z + dz)[0] for dx, dz in ((.25, 0), (-.25, 0), (0, .25), (0, -.25))]
    if any(v is None for v in h) or max(h + [y]) - min(h + [y]) > .30:
        return None
    # Keep the photographer at least KERB m from any carriageway surface.
    for k in range(8):
        a = k * math.pi / 4
        if ground.sample(x + KERB * math.sin(a), z + KERB * math.cos(a))[1] not in (SIDEWALK, GRASS, GRAVEL):
            return None
    return y, kind


def target_samples(world, spec, count):
    """Deterministic sample points with unit normals (None for sky)."""
    t = spec['target']
    if t['kind'] == 'sky':
        pts = np.array(t['points'], float)
        return pts, None, np.zeros(len(pts), bool), None
    want = [i for i, n in enumerate(world.names) if any(n.startswith(b) for b in t['batches'])]
    if not want:
        raise ValueError(f'{spec["id"]}: no batch matches {t["batches"]}')
    c = world.centroid
    m = np.isin(world.label, want)
    if 'box' in t:
        lo, hi = np.array(t['box'][0], float), np.array(t['box'][1], float)
        m &= np.all((c >= lo) & (c <= hi), 1)
    else:
        # Oriented box: centre X, Z, bearing of its long axis, half length,
        # half width, then the Y range.
        cx, cz, bearing, hl, hw, y0, y1 = t['obox']
        b = math.radians(bearing)
        dx, dz = c[:, 0] - cx, c[:, 2] - cz
        along = dx * math.sin(b) + dz * math.cos(b)
        across = dx * math.cos(b) - dz * math.sin(b)
        m &= (np.abs(along) <= hl) & (np.abs(across) <= hw) & (c[:, 1] >= y0) & (c[:, 1] <= y1)
    ids = np.flatnonzero(m)
    if not len(ids):
        raise ValueError(f'{spec["id"]}: empty target')
    area = np.linalg.norm(np.cross(world.e1[ids], world.e2[ids]), axis=1) * .5
    keep = area > 1e-6
    ids, area = ids[keep], area[keep]
    # Shading normals from the pack; double-sided batches face both ways (zero).
    n = np.where(world.double_sided[ids][:, None], 0., world.normal[ids])
    rng = np.random.default_rng(143)
    if not len(ids) or count <= 0:
        raise ValueError(f'{spec["id"]}: expected a positive area and a sample budget')
    # Stratify over surface area. A large face can get multiple rays, even
    # when the mesh has fewer triangles than the requested sample budget.
    cumulative = np.cumsum(area, dtype=np.float64)
    location = (np.arange(count) + rng.random(count)) * (cumulative[-1] / count)
    pick = np.searchsorted(cumulative, location, side='right')
    # A random point inside each picked triangle, also seeded.
    r1, r2 = rng.random(len(pick)), rng.random(len(pick))
    s = np.sqrt(r1)
    i = ids[pick]
    p = world.v0[i] + world.e1[i] * (s * (1 - r2))[:, None] + world.e2[i] * (s * r2)[:, None]
    lamp = np.array(['light' in world.names[k].lower() or 'unlit' in world.names[k].lower()
                     for k in world.label[i]])
    g = np.cross(world.e1[i], world.e2[i])
    g /= np.linalg.norm(g, axis=1)[:, None]
    return p, n[pick], lamp, g


def visibility(world, eye, pts, normals):
    """(visible, leaf, front) masks: solid-clear, crossing leaves, facing the eye."""
    eye = np.asarray(eye, float)
    d = pts - eye
    dist = np.linalg.norm(d, axis=1)
    if normals is None:
        front = np.ones(len(pts), bool)
        reach = np.minimum(dist, FAR_CLIP)
        ends = eye + d / dist[:, None] * reach[:, None]
        margin = np.where(dist > FAR_CLIP, 0, .05 / reach)
    else:
        # A sample counts only from the side its shading normal faces.
        # Double-sided batches (zero normal) face either way.
        front = np.einsum('ij,ij->i', normals, -d) >= 0
        ends = pts
        margin = .05 / dist
    centre = ends.mean(0)
    pad = float(np.max(np.linalg.norm(ends - centre, axis=1))) + 1
    ids = world.near_segment(eye, centre, pad)
    t, _, leaf = world.first_hit(eye, ends, ids)
    visible = t >= 1 - margin
    return visible & front, leaf & visible & front, front


def frame(eye, aim, pts):
    """Angular extent of pts about the aim, in tangent-plane units."""
    yaw, pitch = yaw_pitch(eye, aim)
    f = forward(yaw, pitch)
    r = np.array([math.cos(math.radians(yaw)), 0, -math.sin(math.radians(yaw))])
    u = np.cross(f, r)
    d = pts - np.asarray(eye, float)
    z = d @ f
    if np.any(z <= 0):
        return yaw, pitch, None
    return yaw, pitch, np.column_stack([d @ r / z, d @ u / z])


def recommend_vfov(xy):
    half_v = max(np.max(np.abs(xy[:, 1])), np.max(np.abs(xy[:, 0])) / ASPECT) / FILL
    vfov = 2 * math.degrees(math.atan(half_v))
    return min(max(vfov, vfov_for(MAX_FOCAL)), vfov_for(MIN_FOCAL))


def tolerance(xy, vfov):
    """Largest aim error (degrees) that keeps every visible sample in frame."""
    hv = math.radians(vfov) / 2
    hh = math.atan(math.tan(hv) * ASPECT)
    ex = math.atan(float(np.max(np.abs(xy[:, 0]))))
    ey = math.atan(float(np.max(np.abs(xy[:, 1]))))
    return math.degrees(min(hh - ex, hv - ey))


def score(world, eye, pts, normals, spec):
    vis, leaf, front = visibility(world, eye, pts, normals)
    if not front.any():
        return -1, vis, leaf
    # Share of the whole landmark seen clear, so a view of one small face
    # does not beat a view of the full front.
    return vis.mean() - .5 * leaf.mean(), vis, leaf


def best_eye(world, ground, spec, pts, normals):
    sx, sz = spec['seed']
    aim = pts.mean(0)
    best = None
    steps = int(spec['radius'] / SEARCH_STEP)
    for i in range(-steps, steps + 1):
        for j in range(-steps, steps + 1):
            x, z = sx + i * SEARCH_STEP, sz + j * SEARCH_STEP
            if math.hypot(x - sx, z - sz) > spec['radius']:
                continue
            w = walkable(ground, x, z)
            if w is None:
                continue
            eye = (x, w[0] + EYE_HEIGHT, z)
            dist = math.dist(eye, aim)
            if not spec['distance'][0] <= dist <= spec['distance'][1]:
                continue
            s, vis, _ = score(world, eye, pts, normals, spec)
            if not vis.any():
                continue
            # The visible part must fit the widest lens with a margin.
            _, _, xy = frame(eye, pts[vis].mean(0), pts[vis])
            if xy is None or tolerance(xy, vfov_for(MIN_FOCAL)) < 2:
                continue
            key = (round(s, 4), -round(math.hypot(x - sx, z - sz), 3))
            if best is None or key > best[0]:
                best = (key, eye)
    if best is None:
        raise ValueError(f'{spec["id"]}: no walkable eye near the seed')
    return best[1]


def lit_fraction(normals, eye, pts, look, visible):
    if normals is None or not visible.any():
        return ''
    light = light_towards_source(look)
    n = normals[visible].copy()
    toward = (np.asarray(eye, float) - pts[visible])
    n[np.einsum('ij,ij->i', n, toward) < 0] *= -1   # the side the camera sees
    return round(float(np.mean(n @ light > 0)), 3)


def light_offset(yaw, look):
    """Horizontal angle between the view and the light source: 0 means
    shooting straight into the sun or moon, 180 means it is behind you."""
    l = light_towards_source(look)
    az = math.degrees(math.atan2(l[0], l[2])) % 360
    d = abs((yaw - az + 180) % 360 - 180)
    return round(d, 1)


def position_radius(world, ground, spec, eye, aim, pts, normals, vfov, best_vis):
    keep = 0.
    for r in RING:
        ok, tried = True, 0
        for k in range(8):
            a = k * math.pi / 4
            x, z = eye[0] + r * math.sin(a), eye[2] + r * math.cos(a)
            w = walkable(ground, x, z)
            if w is None:
                continue
            tried += 1
            e = (x, w[0] + EYE_HEIGHT, z)
            vis, _, _ = visibility(world, e, pts, normals)
            _, _, xy = frame(e, aim, pts[vis] if vis.any() else pts)
            if (vis.mean() < .8 * best_vis or xy is None or tolerance(xy, vfov) < 0):
                ok = False
                break
        if not ok or tried < 4:
            break
        keep = r
    return keep


def build(world=None, ground=None, only=None, views=VIEWS):
    world = world or World()
    ground = ground or Ground()
    rows = []
    for spec in views:
        if only and spec['id'] not in only:
            continue
        search_pts, search_n, _, _ = target_samples(world, spec, SEARCH_SAMPLES)
        pts, normals, lamp, geo = target_samples(world, spec, FULL_SAMPLES)
        eye = best_eye(world, ground, spec, search_pts, search_n)
        vis, leaf, front = visibility(world, eye, pts, normals)
        if not vis.any():
            raise ValueError(f'{spec["id"]}: landmark hidden from the chosen eye')
        aim = pts[vis].mean(0)
        yaw, pitch, xy = frame(eye, aim, pts[vis])
        vfov = recommend_vfov(xy)
        tol = tolerance(xy, vfov)
        radius = position_radius(world, ground, spec, eye, aim, pts, normals, vfov, vis.mean())
        y, kind = ground.sample(eye[0], eye[2])
        rows.append(dict(
            id=spec['id'], district=spec['district'], look=spec['look'], landmark=spec['landmark'],
            detail=spec['detail'], brief=spec['brief'],
            eye_x=round(eye[0], 3), eye_y=round(eye[1], 3), eye_z=round(eye[2], 3),
            ground_y=round(y, 3), surface=SURFACES[kind],
            target_x=round(float(aim[0]), 3), target_y=round(float(aim[1]), 3), target_z=round(float(aim[2]), 3),
            yaw_deg=round(yaw, 2), pitch_deg=round(pitch, 2), distance_m=round(math.dist(eye, aim), 2),
            vfov_deg=round(vfov, 2), focal_mm=round(focal_for(vfov), 1),
            position_radius_m=radius, angular_tolerance_deg=round(tol, 2),
            visible_fraction=round(float(vis.mean()), 3), leaf_fraction=round(float(leaf.mean()), 3),
            lit_fraction=lit_fraction(geo, eye, pts, spec['look'], vis),
            lamp_samples=int((lamp & vis).sum()) if normals is not None else '',
            light_offset_deg=light_offset(yaw, spec['look']),
            target_kind=spec['target']['kind'], samples=len(pts)))
    return rows


FIELDS = ['id', 'district', 'look', 'landmark', 'detail', 'brief', 'eye_x', 'eye_y', 'eye_z', 'ground_y',
          'surface', 'target_x', 'target_y', 'target_z', 'yaw_deg', 'pitch_deg', 'distance_m', 'vfov_deg',
          'focal_mm', 'position_radius_m', 'angular_tolerance_deg', 'visible_fraction', 'leaf_fraction',
          'lit_fraction', 'lamp_samples', 'light_offset_deg', 'target_kind', 'samples']


def table(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, FIELDS, lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def summary(rows):
    return json.dumps(dict(
        views=len(rows),
        districts=sorted({r['district'] for r in rows}),
        evening=[r['id'] for r in rows if r['look'] in ('blue_hour', 'night')],
        hill=[r['id'] for r in rows if r['district'] == 'Na Konvářce'],
        min_visible_fraction=min(r['visible_fraction'] for r in rows),
        conventions=dict(axes='metres, +X east, +Y up, +Z north',
                         yaw='clockwise from north (+Z), Unity Euler Y',
                         pitch='Unity Euler X: positive looks down',
                         eye='walker ground + 1.65 m (WalkModel.EyeHeight)',
                         vfov='vertical degrees, 16:9; focal_mm for PhotoCamera (24 mm sensor height)'),
    ), indent=1, ensure_ascii=False) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='fail if views.csv or summary.json is stale')
    ap.add_argument('--only', help='comma-separated view ids: print only, write nothing')
    args = ap.parse_args(argv)
    rows = build(only=args.only.split(',') if args.only else None)
    text, summ = table(rows), summary(rows)
    if args.check:
        stale = [p.name for p, t in ((VIEWS_CSV, text), (SUMMARY, summ))
                 if not p.exists() or p.read_text(encoding='utf-8') != t]
        if stale:
            print('Stale:', ', '.join(stale), '- run photowalk.py')
            return 1
        print(f'PhotoWalk: {len(rows)} views current')
        return 0
    if not args.only:
        VIEWS_CSV.write_text(text, encoding='utf-8')
        SUMMARY.write_text(summ, encoding='utf-8')
    for r in rows:
        print(f"{r['id']:28} eye ({r['eye_x']}, {r['eye_y']}, {r['eye_z']}) {r['surface']:8} yaw {r['yaw_deg']:7} "
              f"pitch {r['pitch_deg']:6} d {r['distance_m']:7} vfov {r['vfov_deg']:5} vis {r['visible_fraction']} "
              f"leaf {r['leaf_fraction']} r {r['position_radius_m']} tol {r['angular_tolerance_deg']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
