"""Build the synagogue shell against the real generator and measure it (tasks 179–181).

    python3 unity/Tools/Architecture/PlzenskaLandmark/check_synagogue.py          # report, prints OK
    python3 unity/Tools/Architecture/PlzenskaLandmark/check_synagogue.py --json   # rewrite synagogue-report.json
    python3 unity/Tools/Architecture/PlzenskaLandmark/check_synagogue.py --check  # fail if the JSON is stale

Read-only: buildings.py is not changed and nothing is written to Resources.
The three integration hooks from synagogue.py are applied to the same
Building object the bake creates (hook 2 by wrapping regular_walls on the
instance). Batch.export() runs on every batch, which rejects inverted or
non-planar faces exactly as the bake does.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parents[1] / 'Smichov'
sys.path.insert(0, str(SMICHOV))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from shapely import LineString, Point  # noqa: E402

import buildings as B  # noqa: E402
import synagogue  # noqa: E402

DATA = SMICHOV / 'data'
COLLISIONS = ('fixture', 'foliage', 'fleet', 'garden', 'terminal', 'distance')
DISPLAY = ('Showcase', 'Prints', 'ShopGlass')   # generator batches for shop displays


def house(hooks=True):
    city = B.City()
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] == synagogue.KEY:
            h = B.Building(record, shape, city.parts[index], city, defaultdict(B.Batch))
            if hooks:
                h.landmark = synagogue.fit(h, record['id'])
                walls = h.regular_walls
                h.regular_walls = lambda: (w for w in walls() if not synagogue.owns(h.landmark, w[0]))
            return city, h, shape
    raise SystemExit('Synagogue outline is missing from buildings.json')


def triangles(batches):
    out = []
    for batch in batches.values():
        pts = np.asarray(batch.points, dtype=float)
        ids = np.asarray(batch.indices, dtype=int)
        if len(ids):
            out.append(pts[ids])
    return np.concatenate(out)


def front_reach(tris, shape, front):
    """Furthest point outside the footprint within 1 m of the Plzeňská wall line, metres."""
    line = LineString(front)
    worst = 0.0
    for p in tris.reshape(-1, 3):
        q = Point(p[0], p[2])
        if not shape.contains(q) and line.distance(q) < 2.5:
            worst = max(worst, shape.exterior.distance(q))
    return round(worst, 3)


def summary(city, h, shape):
    tris = triangles(h.batches)
    pts = tris.reshape(-1, 3)
    return {
        'triangles': int(len(tris)),
        'display_triangles': int(sum(len(h.batches[k].indices) for k in DISPLAY if k in h.batches)),
        'top_above_base_m': round(float(pts[:, 1].max()) - h.base, 2),
        'front_reach_outside_footprint_m': front_reach(tris, shape, synagogue.FRONT),
        'batches': sorted(h.batches),
    }


def measure():
    city0, old, shape = house(hooks=False)
    old.bake()
    before = summary(city0, old, shape)
    before.update(style=old.style, storeys=old.stories, walls=old.walls,
                  mapped_parts_drawn_m=sorted(h for h, _ in old.parts))

    city, h, shape = house()
    spec = h.landmark
    h.bake()
    generator_only = int(len(triangles(h.batches)))
    added = synagogue.build(h, B)
    for material, batch in h.batches.items():
        batch.export(('synagogue', 0), material)      # raises on inverted or non-planar faces
    after = summary(city, h, shape)
    after['triangles_added_by_module'] = int(added)
    after['generator_triangles_kept'] = generator_only
    report = {'before': before, 'after': after}
    tris = triangles(h.batches)
    pts = tris.reshape(-1, 3)
    S = synagogue.SPEC

    assert after['display_triangles'] == 0, 'shop displays still drawn'
    # The generator's roof cap stands up to 0.1 m above the apex.
    assert -.01 < after['top_above_base_m'] - S['block_top'] < .1, after['top_above_base_m']
    reach = max(p for p in (synagogue.OUTERMOST + .1,))
    outside = max((shape.exterior.distance(Point(p[0], p[2])) for p in pts
                   if not shape.contains(Point(p[0], p[2]))), default=0.0)
    report['max_outside_footprint_m'] = round(outside, 3)
    assert outside <= reach, f'element {outside:.3f} m outside the footprint'

    # Neighbours: nothing may enter another footprint.
    own = shape.buffer(.005)
    worst = 0.0
    for record, other in city.parcels:
        if record['id'] == synagogue.KEY or other.distance(shape) > 3:
            continue
        for p in pts:
            q = Point(p[0], p[2])
            if other.contains(q) and not own.contains(q):
                worst = max(worst, other.exterior.distance(q))
    report['max_inside_neighbour_m'] = round(worst, 3)
    assert worst <= .02, 'element inside a neighbouring footprint'

    # Every glass pane on the front faces the street.
    a, b = spec['front']
    w = math.dist(a, b)
    tx, tz = (b[0]-a[0])/w, (b[1]-a[1])/w
    nx, nz = tz, -tx
    pane = h.batches[B.PANE]
    ptri = np.asarray(pane.points, float)[np.asarray(pane.indices, int)]
    normal = np.cross(ptri[:, 1]-ptri[:, 0], ptri[:, 2]-ptri[:, 0])
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    facing = normal[:, 0]*nx + normal[:, 2]*nz
    report['front_glass_triangles'] = int(len(facing))
    assert facing.min() > .999, 'a front pane faces inward'

    # Walkway and traffic clearances from the outermost relief line.
    outer = LineString(spec['front']).offset_curve(-synagogue.OUTERMOST)
    rows = []
    for name in COLLISIONS:
        for x, z, hx, hz, _ in json.loads((DATA / f'{name}-collisions.json').read_text(encoding='utf-8')):
            d = outer.distance(Point(x, z)) - math.hypot(hx, hz)
            if d < 6:
                rows.append((round(d, 3), name, round(x, 3), round(z, 3)))
    report['collision_clearance_m'] = sorted(rows)[:4]
    assert not rows or min(rows)[0] > 0, 'a collision row touches the front'
    lines = []
    for name in ('roads', 'tram'):
        for f in json.loads((DATA / f'{name}.json').read_text(encoding='utf-8'))['features']:
            if len(f['xz']) > 1:
                d = outer.distance(LineString(f['xz']))
                if d < 20:
                    lines.append((round(d, 3), name, f['kind'], f['detail'], f.get('name', '')))
    report['nearest_sidewalk_line_m'] = sorted(l for l in lines if l[3] == 'sidewalk')[:2]
    report['nearest_carriageway_or_track_m'] = sorted(l for l in lines if l[1] == 'tram'
                                                      or l[2] in ('major_road', 'minor_road'))[:2]

    # Both directions along the route: is the front's lit side facing the eye,
    # and what elevation the old and new tops make at the GT eye.
    s = B.samples()
    route = LineString(s[:, (1, 3)])
    mid = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    at = route.project(Point(mid))
    views = []
    for offset in (-60, -30, 30, 60):
        k = at + offset
        x, y, z = (float(np.interp(k, s[:, 0], s[:, i])) for i in (1, 2, 3))
        eye = y + 1.085
        d = math.dist((x, z), mid)
        facing = ((x-mid[0])*nx + (z-mid[1])*nz) / d
        views.append({'route_s_m': round(k, 1), 'eye': 'before the front along the route' if offset < 0 else 'past the front along the route',
                      'distance_m': round(d, 1), 'front_facing_cos': round(facing, 3),
                      'old_top_deg': round(math.degrees(math.atan2(old.base + before['top_above_base_m'] - eye, d)), 2),
                      'new_top_deg': round(math.degrees(math.atan2(h.base + after['top_above_base_m'] - eye, d)), 2)})
    report['views'] = views
    assert all(v['front_facing_cos'] > 0 for v in views), 'front not visible from one direction'

    report['doors'] = [{'u_m': u, 'width_m': wd, 'xz': [round(c, 3) for c in Point(
        a[0]+u*tx + .2*nx, a[1]+u*tz + .2*nz).coords[0]]} for u, wd in spec['doors']]
    assert len(spec['doors']) == 1, 'expected one seeded portal on the front'
    # Openings as boxes (u0, u1, y0, y1) incl. surrounds and the portal band.
    boxes = [(u - wd/2 - S['surround'], u + wd/2 + S['surround'], sill - .12, crown + S['surround'])
             for _, u, wd, sill, _, crown in synagogue.windows(spec)]
    boxes += [(u - wd/2 - .18, u + wd/2 + .18, 0, S['portal_height'] + .22) for u, wd in spec['doors']]
    gap = min(max(b[0] - a[1], a[0] - b[1], b[2] - a[3], a[2] - b[3])
              for i, a in enumerate(boxes) for b in boxes[i+1:])
    report['smallest_gap_between_openings_m'] = round(gap, 3)
    assert gap > .2, 'portal and a window overlap'
    report['layout'] = [list(e[:2]) + [round(v, 3) for v in e[2:]] for e in synagogue.layout(spec)]
    report['base_m'] = round(h.base, 3)
    report['heights_m'] = {k: S[k] for k in ('wings', 'hall_eave', 'hall_ridge', 'block_eave', 'block_top')}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    report = measure()
    text = json.dumps(report, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'synagogue-report.json'
    if args.check and target.read_text(encoding='utf-8') != text:
        raise SystemExit('synagogue-report.json is stale: rerun with --json')
    if args.json:
        target.write_text(text, encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('before', 'after', 'max_outside_footprint_m',
                                             'max_inside_neighbour_m', 'nearest_sidewalk_line_m')},
                     ensure_ascii=False))
    print('OK')


if __name__ == '__main__':
    main()
