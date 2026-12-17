"""Build the Radlická corner shell against the real generator and check it (tasks 204–205).

    python3 unity/Tools/Architecture/RadlickaCorner/check_corner.py           # report, prints OK
    python3 unity/Tools/Architecture/RadlickaCorner/check_corner.py --json    # rewrite corner-anchors.json
    python3 unity/Tools/Architecture/RadlickaCorner/check_corner.py --check   # fail if the JSON is stale

A single building is baked into fresh batches through the production dispatch.
For the comparison, the same generator can disable the fitted shell.
Batch.export() runs on every batch and rejects inverted or non-planar faces
as the bake does.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parents[1] / 'Smichov'
sys.path.insert(0, str(SMICHOV))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from shapely import LineString, Point  # noqa: E402

import buildings as B  # noqa: E402
from RadlickaCorner import corner  # noqa: E402

DATA = SMICHOV / 'data'
COLLISIONS = ('fixture', 'foliage', 'fleet', 'garden', 'terminal', 'distance')
TOLERANCE = .02


def city_house(fitted=True):
    city = B.City()
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] == corner.KEY:
            house = B.Building(record, shape, city.parts[index], city, defaultdict(B.Batch),
                               radlicka_front=fitted)
            return city, house, shape
    raise SystemExit('Corner outline is missing from buildings.json')


def baseline():
    city, house, _ = city_house(fitted=False)
    house.bake()
    return {'style': house.style, 'storeys': house.stories, 'roof_rise_m': round(house.rise, 2),
            'eaves_m': round(house.eaves - house.base, 2), 'top_m': round(house.top - house.base, 2),
            'triangles_whole_building': sum(len(b.indices) for b in house.batches.values())}


def triangles(batch):
    pts = np.asarray(batch.points, dtype=float)
    ids = np.asarray(batch.indices, dtype=int)
    return pts[ids] if len(ids) else np.zeros((0, 3, 3))


def drawn():
    city, house, shape = city_house()
    marks = {}
    build = corner.build

    def observe(target, art):
        marks.update({m: len(b.indices) for m, b in target.batches.items()})
        return build(target, art)

    with patch.object(corner, 'build', side_effect=observe) as observed:
        house.bake()
        observed.assert_called_once_with(house, B)
    generic = sum(marks.values())
    added = city.stats['radlicka triangles']
    for material, batch in house.batches.items():
        batch.export(('radlicka', 0), material)
    house.corner_marks = marks
    return city, house, shape, generic, added


def new_triangles(house):
    """Triangles drawn by corner.build only."""
    out = []
    for m, b in house.batches.items():
        t = triangles(b)
        out.append(t[house.corner_marks.get(m, 0):])
    return np.concatenate(out)


def collision_rows():
    rows = []
    for name in COLLISIONS:
        for x, z, hx, hz, _ in json.loads((DATA / f'{name}-collisions.json').read_text(encoding='utf-8')):
            rows.append((name, x, z, math.hypot(hx, hz)))
    return rows


def coverage(tris, a, b, y0, y1, step=.25, depth=.6):
    """Share of (u, y) samples on wall a-b between y0 and y1 covered by a near-plane triangle."""
    w = math.dist(a, b)
    tx, tz = (b[0]-a[0])/w, (b[1]-a[1])/w
    nx, nz = tz, -tx
    rel = tris - np.array([a[0], 0, a[1]])
    u = rel[..., 0]*tx + rel[..., 2]*tz
    d = rel[..., 0]*nx + rel[..., 2]*nz
    y = tris[..., 1]
    keep = (np.abs(d) <= depth).all(1) & (np.ptp(u, 1) > 1e-4) & (np.ptp(y, 1) > 1e-4)
    U, Y = u[keep], y[keep]
    us = np.arange(step/2, w, step)
    ys = np.arange(y0 + step/2, y1, step)
    if not len(us) or not len(ys):
        return 1.0
    gu, gy = np.meshgrid(us, ys)
    p = np.column_stack((gu.ravel(), gy.ravel()))
    hit = np.zeros(len(p), bool)
    for (u0, u1, u2), (v0, v1, v2) in zip(U, Y):
        lo_u, hi_u = min(u0, u1, u2), max(u0, u1, u2)
        lo_v, hi_v = min(v0, v1, v2), max(v0, v1, v2)
        m = ~hit & (p[:, 0] >= lo_u - 1e-6) & (p[:, 0] <= hi_u + 1e-6) & (p[:, 1] >= lo_v - 1e-6) & (p[:, 1] <= hi_v + 1e-6)
        if not m.any():
            continue
        q = p[m]
        det = (v1 - v2)*(u0 - u2) + (u2 - u1)*(v0 - v2)
        if abs(det) < 1e-12:
            continue
        l1 = ((v1 - v2)*(q[:, 0] - u2) + (u2 - u1)*(q[:, 1] - v2)) / det
        l2 = ((v2 - v0)*(q[:, 0] - u2) + (u0 - u2)*(q[:, 1] - v2)) / det
        inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6)
        idx = np.flatnonzero(m)[inside]
        hit[idx] = True
    return float(hit.mean())


def measure():
    city, house, shape, generic, added = drawn()
    spec = house.radlicka
    base = spec['base']
    tris = np.concatenate([triangles(b) for b in house.batches.values()])
    pts = new_triangles(house).reshape(-1, 3)
    report = {'triangles_added': int(added), 'triangles_whole_building': int(generic + added)}
    # The three elevations use a shared grid, with only the last low pane shortened.
    rows = [corner.rows(t) for t in [spec['low']] + sorted(y for y, _ in spec['raised'])]
    assert [len(band) for band in rows] == [5, 6, 7]
    for low, high in zip(rows, rows[1:]):
        assert [a for a, _ in low] == [a for a, _ in high[:len(low)]]
    assert min(b-a for band in rows for a, b in band) >= 3
    report['entrance_pairs'] = spec['entries']
    assert spec['entries'] >= 3, 'street doors lost'
    assert generic + added < 13_000, 'more than half the old corner triangle count'
    lo, hi = pts.min(0), pts.max(0)   # the new geometry only
    report['bounds'] = {'x': [round(lo[0], 3), round(hi[0], 3)], 'y': [round(lo[1], 3), round(hi[1], 3)],
                        'z': [round(lo[2], 3), round(hi[2], 3)]}

    # Roof edges: nothing above the tower coping; the roofs sit at the measured levels.
    tallest = max(lv for lv, _ in spec['raised'])
    assert hi[1] <= base + tallest + corner.SPEC['coping'] + 1e-6, 'element above the tower coping'
    normal = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
    area = np.linalg.norm(normal, axis=1)
    keep = area > 1e-9
    unit = normal[keep]/area[keep, None]
    centre = tris[keep].mean(1)
    up = (unit[:, 1] > .999) & (area[keep] / 2 > 2.0)   # roof-sized, level, facing up
    roof_levels = sorted({round(float(c[1] - base), 2) for c in centre[up]})
    for lv in [spec['low']] + [lv for lv, _ in spec['raised']]:
        assert any(abs(r - lv) < .011 for r in roof_levels), f'no flat roof at {lv} m'
    report['flat_roof_levels_m'] = roof_levels
    # Each street run's coping matches the level measured just inside it.
    for name, a, b in spec['edges']:
        face = B.Wall(a, b, house.batches)
        for u0, u1, level in corner.runs(spec, face):
            assert level in [spec['low']] + [lv for lv, _ in spec['raised']]
    report['street_runs'] = [
        {'street': name, 'start': [round(a[0], 2), round(a[1], 2)],
         'levels_m': [[round(u0, 2), round(u1, 2), lv] for u0, u1, lv in corner.runs(spec, B.Wall(a, b, house.batches))]}
        for name, a, b in spec['edges'] if math.dist(a, b) > 2]

    # Footprint and neighbours.
    reach = corner.SPEC['band_out'] + .03 + TOLERANCE
    outside = max((shape.exterior.distance(Point(p[0], p[2])) for p in pts
                   if not shape.contains(Point(p[0], p[2]))), default=0.0)
    report['max_outside_footprint_m'] = round(outside, 3)
    assert outside <= reach, f'element {outside:.3f} m outside the footprint'
    own = shape.buffer(.005)
    worst, neighbours = 0.0, []
    for record, other in city.parcels:
        if record['id'] == corner.KEY or other.distance(shape) > 3:
            continue
        neighbours.append(record['id'])
        for p in pts:
            q = Point(p[0], p[2])
            if other.contains(q) and not own.contains(q):
                worst = max(worst, other.exterior.distance(q))
    report['neighbours'] = sorted(neighbours)
    report['max_inside_neighbour_m'] = round(worst, 3)
    assert worst <= TOLERANCE, 'element inside a neighbouring footprint'

    # Front: street glazing faces out of the building. Back: every outline wall is closed
    # from the plinth to the roof level measured behind it, with no gap at the step.
    for name, a, b in spec['edges']:
        w = math.dist(a, b)
        if w < 2:
            continue
        tx, tz = (b[0]-a[0])/w, (b[1]-a[1])/w
        nx, nz = tz, -tx
        depth = (centre[:, 0]-a[0])*nx + (centre[:, 2]-a[1])*nz
        along = (centre[:, 0]-a[0])*tx + (centre[:, 2]-a[1])*tz
        plane = (np.abs(depth + corner.SPEC['glass_in']) < 1e-4) & (along > .05) & (along < w-.05)
        facing = unit[plane][:, 0]*nx + unit[plane][:, 2]*nz
        assert len(facing) and facing.min() > .999, f'{name}: a pane faces inward'
    gaps = []
    for a, b in B.edges(shape):
        face = B.Wall(a, b, house.batches)
        for u0, u1, level in corner.runs(spec, face):
            if u1 - u0 < .5:
                continue
            a2 = face.xz(u0)
            b2 = face.xz(u1)
            share = coverage(tris, a2, b2, base + 1.0, base + level)
            gaps.append(round(share, 3))
            assert share > .97, f'wall {a}->{b} open between {u0:.1f} and {u1:.1f} m ({share:.3f})'
    report['wall_cover_min'] = min(gaps)

    # Grade: the plinth reaches below the ground along every street wall,
    # and the shop sills stay below the fascia.
    grades = []
    for name, a, b in spec['edges']:
        face = B.Wall(a, b, house.batches)
        for u in np.linspace(.1, face.length - .1, max(2, int(face.length))):
            g = float(B.elevation(*face.xz(u, -corner.SPEC['recess'])))
            grades.append(g - base)
            assert spec['bottom'] < g < base + corner.SPEC['fascia'][0] - 2.0, f'{name}: grade outside the plinth'
    report['street_grade_above_base_m'] = [round(min(grades), 2), round(max(grades), 2)]
    assert lo[1] >= spec['bottom'] - 1e-6, 'element below the plinth'

    # Existing street furniture, signs and collision rows outside the new walls.
    outer = [LineString([a, b]).offset_curve(-reach) for _, a, b in spec['edges']]
    near = []
    for name, x, z, r in collision_rows():
        d = min(o.distance(Point(x, z)) for o in outer) - r
        if d < 6:
            near.append((round(d, 3), name, round(x, 3), round(z, 3)))
    near.sort()
    report['collision_clearance_m'] = near[:6]
    assert not near or near[0][0] > 0, 'a collision row touches the new walls'
    furniture = json.loads((DATA / 'furniture.json').read_text(encoding='utf-8'))
    report['nearest_furniture_m'] = sorted(
        (round(min(o.distance(Point(f['x'], f['z'])) for o in outer), 3), f['kind'], f['id'])
        for f in furniture if min(o.distance(Point(f['x'], f['z'])) for o in outer) < 8)[:6]
    assert all(d > .3 for d, *_ in report['nearest_furniture_m']), 'furniture against the wall'
    report['route_centreline_m'] = round(min(o.distance(city.route) for o in outer), 3)
    report['baseline'] = baseline()
    report['anchors'] = corner.anchors(spec)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    report = measure()
    text = json.dumps(report, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'corner-anchors.json'
    if args.check and target.read_text(encoding='utf-8') != text:
        raise SystemExit('corner-anchors.json is stale: rerun with --json')
    if args.json:
        target.write_text(text, encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('triangles_added', 'bounds', 'flat_roof_levels_m',
                                             'max_outside_footprint_m', 'max_inside_neighbour_m',
                                             'wall_cover_min', 'street_grade_above_base_m',
                                             'collision_clearance_m')}, ensure_ascii=False))
    print('OK')


if __name__ == '__main__':
    main()
