"""Build the Palác Anděl glass front against the real generator and measure it (task 133).

    python3 unity/Tools/Architecture/CornerStudy/check_palace.py           # report, prints OK
    python3 unity/Tools/Architecture/CornerStudy/check_palace.py --json    # rewrite palace-anchors.json
    python3 unity/Tools/Architecture/CornerStudy/check_palace.py --check   # fail if the JSON is stale

Read-only: nothing is written to Resources and buildings.py is not changed.
The same Building object the bake would create is fitted, then drawn into
fresh batches; the generic drawing of the same walls is drawn separately as
the baseline. Batch.export() runs on every batch, which rejects inverted or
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
from shapely import LineString, Point, Polygon  # noqa: E402

import buildings as B  # noqa: E402
import palace  # noqa: E402

DATA = SMICHOV / 'data'
COLLISIONS = ('fixture', 'foliage', 'fleet', 'garden', 'terminal', 'distance')
TOLERANCE = .02


def city_house(fit=True):
    city = B.City()
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] == palace.KEY:
            house = B.Building(record, shape, city.parts[index], city, defaultdict(B.Batch), palace_front=fit)
            return city, house, shape
    raise SystemExit('Palác Anděl outline is missing from buildings.json')


def baseline():
    """The generic period façade rendered before the custom frontage."""
    city, house, _ = city_house(fit=False)
    house.bake()
    tris = sum(len(b.indices) for b in house.batches.values())
    return {
        'style': house.style, 'storeys': house.stories, 'roof_rise_m': round(house.rise, 2),
        'eaves_m': round(house.eaves - house.base, 2), 'top_m': round(house.top - house.base, 2),
        'walls': house.walls, 'balconies': bool(house.balconies),
        'triangles_whole_building': tris,
        'roof_tile_triangles': len(house.batches[B.TILE].indices) if B.TILE in house.batches else 0,
    }


def triangles(batch):
    pts = np.asarray(batch.points, dtype=float)
    ids = np.asarray(batch.indices, dtype=int)
    return pts[ids] if len(ids) else np.zeros((0, 3, 3))


def drawn():
    city, house, shape = city_house()
    house.batches = defaultdict(B.Batch)
    added = palace.build(house, B)
    for material, batch in house.batches.items():
        batch.export(('palace', 0), material)   # raises on inverted or non-planar faces
    return city, house, shape, added


def collision_rows():
    rows = []
    for name in COLLISIONS:
        path = DATA / f'{name}-collisions.json'
        for x, z, hx, hz, _ in json.loads(path.read_text(encoding='utf-8')):
            rows.append((name, x, z, math.hypot(hx, hz)))
    return rows


def lines(kind_filter):
    for name in ('roads', 'tram'):
        for f in json.loads((DATA / f'{name}.json').read_text(encoding='utf-8'))['features']:
            if kind_filter(name, f) and len(f['xz']) > 1:
                yield name, f, LineString(f['xz'])


def measure():
    city, house, shape, added = drawn()
    spec = house.palace
    tris = np.concatenate([triangles(b) for b in house.batches.values()])
    pts = tris.reshape(-1, 3)
    report = {'triangles_added': int(added)}

    # Bounds and plan envelope.
    lo, hi = pts.min(0), pts.max(0)
    report['bounds'] = {'x': [round(lo[0], 3), round(hi[0], 3)], 'y': [round(lo[1], 3), round(hi[1], 3)],
                        'z': [round(lo[2], 3), round(hi[2], 3)]}
    reach = palace.SPEC['mullion_out'] + TOLERANCE
    outside = max(shape.exterior.distance(Point(p[0], p[2])) for p in pts
                  if not shape.contains(Point(p[0], p[2])))
    report['max_outside_footprint_m'] = round(outside, 3)
    assert outside <= reach, f'element {outside:.3f} m outside the footprint (allowed {reach:.3f})'
    top = spec['top'] + palace.SPEC['coping']
    assert hi[1] <= max(top, spec['attic_top']) + 1e-6, 'element above the coping and the mapped section'
    street = [LineString(spec['edges'][side]) for side in palace.SIDES]
    attic = spec['attic'].buffer(.1)
    front = [p for p in pts if min(l.distance(Point(p[0], p[2])) for l in street) < .3
             and not attic.contains(Point(p[0], p[2]))]
    assert max(p[1] for p in front) <= top + 1e-6, 'street-wall element above the coping'
    assert lo[1] >= house.bottom - .5, 'element buried below the plinth line'

    # Neighbours: nothing that projects past this footprint may enter another
    # one. The mapped outlines already overlap by up to 0.15 m along the
    # shared west wall; points inside both belong to this building.
    own = shape.buffer(.005)
    worst = 0.0
    for record, other in city.parcels:
        if record['id'] == palace.KEY or other.distance(shape) > 3:
            continue
        for p in pts:
            q = Point(p[0], p[2])
            if other.contains(q) and not own.contains(q):
                worst = max(worst, other.exterior.distance(q))
    report['max_inside_neighbour_m'] = round(worst, 3)
    assert worst <= TOLERANCE, 'element inside a neighbouring footprint'

    # Every street-facing quad of the glass faces outward (normals from winding).
    normal = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
    length = np.linalg.norm(normal, axis=1)
    keep = length > 1e-9
    normal = normal[keep]/length[keep, None]
    centre = tris[keep].mean(1)
    for side in palace.SIDES:
        (ax, az), (bx, bz) = spec['edges'][side]
        w = math.dist((ax, az), (bx, bz))
        tx, tz = (bx-ax)/w, (bz-az)/w
        nx, nz = tz, -tx
        depth = (centre[:, 0]-ax)*nx + (centre[:, 2]-az)*nz
        along = (centre[:, 0]-ax)*tx + (centre[:, 2]-az)*tz
        plane = (np.abs(depth - palace.SPEC['wall_out']) < 1e-4) & (along > .05) & (along < w-.05)
        facing = normal[plane][:, 0]*nx + normal[plane][:, 2]*nz
        assert len(facing) and facing.min() > .999, f'{side}: a glass panel faces inward'
        report.setdefault('glass_panels', {})[side] = int(len(facing))
    area = length[keep]/2
    head = spec['base'] + palace.SPEC['fascia'][0]
    soffit = [n for n, c, a in zip(normal, centre, area)
              if abs(n[1]) > .999 and abs(c[1]-head) < 1e-4 and a > 1]
    assert soffit and all(n[1] < 0 for n in soffit), 'the shop soffit must face down'

    # The wall generator measures depth to the right of each edge.
    # GEOS instead measures a positive offset to its left.
    reach = palace.SPEC['mullion_out']
    outer = [LineString(spec['edges'][s][:2]).offset_curve(-reach) for s in palace.SIDES]
    for line in outer:
        mid = line.interpolate(.5, normalized=True)
        assert abs(mid.distance(shape) - reach) < 1e-5, 'clearance line must sit on exterior mullion caps'
    near = []
    for name, x, z, r in collision_rows():
        d = min(o.distance(Point(x, z)) for o in outer) - r
        if d < 6:
            near.append((round(d, 3), name, round(x, 3), round(z, 3)))
    near.sort()
    report['collision_clearance_m'] = near[:6]
    assert not near or near[0][0] > 0, 'a collision row touches the new front'
    furniture = json.loads((DATA / 'furniture.json').read_text(encoding='utf-8'))
    items = sorted((round(min(o.distance(Point(f['x'], f['z'])) for o in outer), 3), f['kind'], f['id'])
                   for f in furniture)
    report['nearest_furniture_m'] = [i for i in items if i[0] < 12][:6]
    sidewalks = []
    roads = []
    for name, f, line in lines(lambda n, f: True):
        d = min(o.distance(line) for o in outer)
        if d > 25:
            continue
        row = (round(d, 3), name, f['kind'], f['detail'], f.get('name', ''))
        (sidewalks if f['detail'] == 'sidewalk' else roads).append(row)
    report['nearest_sidewalk_line_m'] = sorted(sidewalks)[:3]
    report['nearest_carriageway_or_track_m'] = sorted(r for r in roads if r[1] == 'tram' or
                                                      r[2] in ('major_road', 'minor_road'))[:3]
    report['route_centreline_m'] = round(min(o.distance(city.route) for o in outer), 3)

    # Sight lines from the GT eye on the route (degrees above eye level).
    eyes = []
    s = B.samples()
    base_line = baseline()
    for at in (40, 80, 120, 160):
        x, y, z = (float(np.interp(at, s[:, 0], s[:, k])) for k in (1, 2, 3))
        eye = y + 1.085
        a, b = spec['edges']['front']
        m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
        d = math.dist((x, z), m)
        eyes.append({
            's_m': at, 'distance_to_front_middle_m': round(d, 2),
            'old_eaves_deg': round(math.degrees(math.atan2(spec['base'] + base_line['eaves_m'] - eye, d)), 2),
            'old_ridge_deg': round(math.degrees(math.atan2(spec['base'] + base_line['top_m'] - eye, d)), 2),
            'new_coping_deg': round(math.degrees(math.atan2(top - .05 - eye, d)), 2),
        })
    report['sight_lines'] = eyes
    report['baseline'] = base_line
    report['anchors'] = palace.anchors(spec)
    report['base_m'] = round(spec['base'], 3)
    report['top_m'] = round(spec['top'], 3)
    report['attic_top_m'] = round(spec['attic_top'], 3)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    report = measure()
    text = json.dumps(report, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'palace-anchors.json'
    if args.check:
        if target.read_text(encoding='utf-8') != text:
            raise SystemExit('palace-anchors.json is stale: rerun with --json')
    if args.json:
        target.write_text(text, encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('triangles_added', 'bounds', 'max_outside_footprint_m',
                                             'max_inside_neighbour_m', 'collision_clearance_m',
                                             'route_centreline_m')}, ensure_ascii=False))
    print('OK')


if __name__ == '__main__':
    main()
