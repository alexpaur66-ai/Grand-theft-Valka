"""Measure a rehearsed Ground.bytes against the shipped one along the return.

  python3 -B unity/Tools/Smichov/ReturnGrade/measure.py BEFORE.bytes AFTER.bytes [--write]

BEFORE is the shipped Ground.bytes (or a rebake of main, byte-identical),
AFTER the scratch rebake with #324, install.py and rehearse.py applied.
Writes report.json with --write; otherwise prints it.
"""
import argparse
import gzip
import json
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
KIND = {0: 'asphalt', 1: 'stone', 2: 'sidewalk', 3: 'grass', 4: 'gravel'}


def read_ground(path):
    data = gzip.decompress(Path(path).read_bytes())
    magic, groups, walls = struct.unpack_from('<4sII', data)
    assert magic == b'PG01'
    off, out = 12, []
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', data, off)
        off += 5
        tri = np.frombuffer(data, '<f4', n * 9, off).reshape(n, 3, 3).astype(float)
        off += n * 36
        out.append((kind, tri))
    return out


def heights(groups, kinds):
    tri = np.concatenate([t for k, t in groups if k in kinds])
    return tri


def surface_at(tri, px, pz):
    """Heights of every triangle containing each point (list per point)."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    lo = np.minimum(np.minimum(a, b), c)[:, [0, 2]]
    hi = np.maximum(np.maximum(a, b), c)[:, [0, 2]]
    res = []
    for x, z in zip(px, pz):
        idx = np.nonzero((lo[:, 0] <= x) & (hi[:, 0] >= x) & (lo[:, 1] <= z) & (hi[:, 1] >= z))[0]
        hits = []
        for i in idx:
            (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = tri[i]
            d = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2)
            if abs(d) < 1e-12:
                continue
            l0 = ((z1 - z2) * (x - x2) + (x2 - x1) * (z - z2)) / d
            l1 = ((z2 - z0) * (x - x2) + (x0 - x2) * (z - z2)) / d
            l2 = 1 - l0 - l1
            if min(l0, l1, l2) >= -1e-6:
                hits.append(l0 * y0 + l1 * y1 + l2 * y2)
        res.append(hits)
    return res


def vertex_map(groups):
    m = {}
    for k, t in groups:
        for x, y, z in t.reshape(-1, 3):
            m[(round(x, 3), round(z, 3), k)] = y
    return m


def build(before, after):
    import shapely as sh
    from ReturnGrade import terrain
    g0, g1 = read_ground(before), read_ground(after)
    area = sh.from_geojson(json.dumps(terrain.mask_geojson()['features'][0]['geometry']))
    v0, v1 = vertex_map(g0), vertex_map(g1)
    common = [k for k in v0 if k in v1]
    d = np.array([v1[k] - v0[k] for k in common])
    xz = np.array([[k[0], k[1]] for k in common])
    kinds = np.array([k[2] for k in common])
    inside = sh.contains_xy(area.buffer(1.0), xz[:, 0], xz[:, 1])
    paved = kinds != 3
    s, px, pz, tgt, game = terrain.target().T
    road = heights(g1, (0, 1))
    hits = surface_at(road, px, pz)
    covered = np.array([len(h) > 0 for h in hits])
    double = np.array([len(h) > 1 and np.ptp(h) > .01 for h in hits])
    y = np.array([h[0] if h else np.nan for h in hits])
    # Crossfall at ±2 m, perpendicular to the local direction.
    dx, dz = np.gradient(px), np.gradient(pz)
    n = np.hypot(dx, dz)
    nx, nz = -dz / n, dx / n
    left = surface_at(road, px + 2 * nx, pz + 2 * nz)
    right = surface_at(road, px - 2 * nx, pz - 2 * nz)
    cross = np.array([(l[0] - r[0]) / 4 if l and r else np.nan for l, r in zip(left, right)])
    # Body crest and sag over a wheelbase: mid-point height minus axle chord.
    ss = np.arange(0, s[-1], 0.5)
    yy = np.interp(ss, s[covered], y[covered])
    body = {}
    for wb in (2.42, 2.70):
        h = int(round(wb / 2 / 0.5))
        mid = yy[h:-h] - (yy[:-2 * h] + yy[2 * h:]) / 2
        body[str(wb)] = dict(crest_m=round(float(mid.max()), 4), sag_m=round(float(-mid.min()), 4),
                             crest_station=float(ss[h:-h][mid.argmax()]),
                             sag_station=float(ss[h:-h][mid.argmin()]))
    grade = np.diff(yy) / 0.5
    houses = json.loads((HERE.parent / 'data' / 'buildings.json').read_text(encoding='utf-8'))
    near = []
    for site in houses:
        pts = np.reshape(site['outline'], (-1, 2))
        poly = sh.Polygon(pts)
        if not poly.intersects(area):
            continue
        cx, cz = pts.T
        c = terrain.reshape(cx, cz, np.zeros(len(cx)))
        near.append(dict(id=site.get('id'), max_abs_change_m=round(float(np.abs(c).max()), 4)))
    gap = s[~covered]
    return dict(
        pinned_route='#324 agent/449-andel-return 9ee85cd unity/Tools/Smichov/AndelReturn/profile.csv',
        before_triangles=int(sum(len(t) for _, t in g0)), after_triangles=int(sum(len(t) for _, t in g1)),
        shared_vertices=len(common),
        max_abs_change_outside_mask_m=round(float(np.abs(d[~inside]).max()), 6),
        max_abs_change_shipped_paving_m=round(float(np.abs(d[paved]).max()), 6),
        changed_vertices=int((np.abs(d) > 1e-4).sum()),
        max_raise_m=round(float(d.max()), 3), max_lower_m=round(float(-d.min()), 3),
        centreline_stations=len(s), covered_stations=int(covered.sum()),
        uncovered_station_ranges=[[float(gap.min()), float(gap.max())]] if len(gap) else [],
        double_road_stations=int(double.sum()),
        centre_vs_target_max_m=round(float(np.nanmax(np.abs(y - tgt))), 4),
        centre_vs_target_rms_m=round(float(np.sqrt(np.nanmean((y - tgt) ** 2))), 4),
        join_steps_m=dict(na_belidle=round(float(y[0] - game[0]), 4), nadrazni=round(float(y[-1] - game[-1]), 4)),
        max_grade_pct=round(float(np.abs(grade).max() * 100), 2),
        max_crossfall_pct=round(float(np.nanmax(np.abs(cross)) * 100), 2),
        crossfall_p95_pct=round(float(np.nanpercentile(np.abs(cross), 95) * 100), 2),
        body=body, shipped_buildings_in_mask=near)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('before')
    ap.add_argument('after')
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    text = json.dumps(build(a.before, a.after), ensure_ascii=False, indent=1) + '\n'
    if a.write:
        (HERE / 'report.json').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
