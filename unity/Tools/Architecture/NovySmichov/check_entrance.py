"""Build the Nový Smíchov entrance against the real generator and measure it (tasks 176–178).

    python3 unity/Tools/Architecture/NovySmichov/check_entrance.py           # report, prints OK
    python3 unity/Tools/Architecture/NovySmichov/check_entrance.py --json    # rewrite entrance-anchors.json
    python3 unity/Tools/Architecture/NovySmichov/check_entrance.py --check   # fail if the JSON is stale

Compare the production bake with the original façade pass, recording which
geometry the production pass discards. Batch.export() runs on every batch,
which rejects inverted or non-planar faces as the district bake does.
Nothing is written to Resources.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parents[1] / 'Smichov'
sys.path.insert(0, str(SMICHOV))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from shapely import LineString, Point, Polygon, box  # noqa: E402

import buildings as B  # noqa: E402
from NovySmichov import contact, entrance  # noqa: E402
from tactile import ground  # noqa: E402

DATA = SMICHOV / 'data'
COLLISIONS = ('fixture', 'foliage', 'fleet', 'garden', 'terminal', 'distance')
RIDE = HERE.parents[1] / 'TramRide' / 'ride.json'
PEDESTRIAN_EYE = 1.6   # estimate, metres above the raised footway
TOLERANCE = .02


def city_house():
    city = B.City()
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] == entrance.KEY:
            return city, index, record, shape
    raise SystemExit('Nový Smíchov outline is missing from buildings.json')


def bake(integrated):
    """Run Building.bake and record the geometry sent to scratch walls."""
    city, index, record, shape = city_house()
    house = B.Building(record, shape, city.parts[index], city, defaultdict(B.Batch),
                       surveyed_fronts=integrated)
    discarded = []
    scratch = entrance.scratch

    def record_scratch(face):
        face = scratch(face)
        discarded.append(face)
        return face

    with patch.object(entrance, 'scratch', record_scratch):
        house.bake()
    return house, discarded, city.stats['novy smichov entrance triangles']


def tri_set(batches_list):
    """Multiset of triangles with colour and UV, rounded to 0.1 mm."""
    out = Counter()
    for batches in batches_list:
        for material, batch in batches.items():
            for i, j, k in batch.indices:
                key = tuple((round(batch.points[n][0], 4), round(batch.points[n][1], 4),
                             round(batch.points[n][2], 4), tuple(batch.colors[n]),
                             tuple(round(t, 5) for t in batch.uv[n])) for n in (i, j, k))
                out[(material, key)] += 1
    return out


def triangles(batch):
    pts = np.asarray(batch.points, dtype=float)
    ids = np.asarray(batch.indices, dtype=int)
    return pts[ids] if len(ids) else np.zeros((0, 3, 3))


def collision_rows():
    rows = []
    for name in COLLISIONS:
        for x, z, hx, hz, _ in json.loads((DATA / f'{name}-collisions.json').read_text(encoding='utf-8')):
            rows.append((name, x, z, math.hypot(hx, hz)))
    return rows


def lines():
    for name in ('roads', 'tram'):
        for f in json.loads((DATA / f'{name}.json').read_text(encoding='utf-8'))['features']:
            if len(f['xz']) > 1:
                yield name, f, LineString(f['xz'])


def recess_clearance(spec):
    """Verify the installed wall boxes and pavement along a walking approach."""
    _, changed = contact.updated_payload(contact.GROUND)
    assert not changed, 'the installed wall boxes close the vestibule mouth'
    run = np.asarray(entrance.vestibule_run(spec['edges']))
    _, boxes = ground({'vestibule': Polygon(run).buffer(2)})
    mouth = np.asarray(spec['edges']['east'][0])
    depth = run[2] - mouth
    direction = depth / np.linalg.norm(depth)
    points = mouth + np.linspace(-2.0, 1.15, 64)[:, None] * direction
    height = contact.pavement_height(points)
    assert np.max(np.abs(np.diff(height))) < .02, 'step at the vestibule'
    # WalkModel.Half is .28 m. Require enough room for its square body
    # throughout the approach, then check the recessed doors stop it.
    def body(point):
        x, z = point
        return box(x - .28, z - .28, x + .28, z + .28)

    assert not any(body(p).intersects(obstacle) for p in points for obstacle in boxes), +        'wall crosses the walking approach'
    assert any(body(run[2]).intersects(obstacle) for obstacle in boxes), 'recessed door is not solid'
    inside = [entrance.xy(spec['edges'][side], u, -1.55)
              for side in entrance.SIDES
              for u in np.linspace(*entrance.span(spec, side, -1.55), 9)]
    grade = contact.pavement_height(inside)
    threshold = spec['ground'] + entrance.SPEC['threshold']
    assert np.max(np.abs(grade - threshold)) < .05, 'door threshold does not meet the pavement'
    return {
        'approach_pavement_y_m': [round(float(height.min()), 3), round(float(height.max()), 3)],
        'glazing_pavement_y_m': [round(float(grade.min()), 3), round(float(grade.max()), 3)],
        'threshold_y_m': round(float(threshold), 3),
        'collision_setback_m': round(float(np.linalg.norm(depth)), 3),
    }


def measure():
    S = entrance.SPEC
    base_house, _, _ = bake(False)
    house, discarded, added = bake(True)
    spec = house.entrance
    city = house.city
    shape = house.shape
    report = {'triangles_added': int(added)}

    # 1. Nothing else changes: the baseline equals the integrated generic
    # pass plus what went to the throwaway batches, triangle for triangle.
    layer = defaultdict(B.Batch)
    probe = B.Building.__new__(B.Building)
    probe.__dict__.update(house.__dict__)
    probe.batches = layer
    entrance.build(probe, B)
    baseline = tri_set([base_house.batches])
    generic = tri_set([house.batches]) - tri_set([layer])
    scratch = tri_set([f.batches for f in discarded])
    assert len(discarded) == 2, 'both entrance walls must reach the generic pass once'
    assert baseline == generic + scratch, 'the hook changed geometry outside the two entrance walls'
    report['generic_triangles_unchanged'] = int(sum(generic.values()))
    report['generic_triangles_moved_to_scratch'] = int(sum(scratch.values()))
    removed = Counter()
    # Count the generic openings that the new layer replaces, from the tile UVs.
    tiles = {kind: [tuple(map(tuple, B.tile_uv(kind, i))) for i in range(B.TILES[kind][3])]
             for kind in ('door', 'shop', 'sign', 'office') if kind in B.TILES}
    for f in discarded:
        batch = f.batches[B.PANE]
        for q in range(0, len(batch.uv), 4):
            quad = tuple(map(tuple, batch.uv[q:q+4]))
            for kind, options in tiles.items():
                if any(o[:4] == quad for o in options):
                    removed[kind] += 1
    report['generic_openings_replaced'] = dict(sorted(removed.items()))

    # 2. Winding and planarity, as the bake checks them.
    for material, batch in layer.items():
        batch.export(('novy-smichov', 0), material)
    tris = np.concatenate([triangles(b) for b in layer.values()])
    pts = tris.reshape(-1, 3)
    lo, hi = pts.min(0), pts.max(0)
    report['bounds'] = {'x': [round(lo[0], 3), round(hi[0], 3)], 'y': [round(lo[1], 3), round(hi[1], 3)],
                        'z': [round(lo[2], 3), round(hi[2], 3)]}
    normal = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
    length = np.linalg.norm(normal, axis=1)
    keep = length > 1e-9
    normal, centre, area = normal[keep]/length[keep, None], tris[keep].mean(1), length[keep]/2
    glass = {}
    for side in entrance.SIDES:
        (ax, az), (bx, bz) = spec['edges'][side]
        w = math.dist((ax, az), (bx, bz))
        tx, tz = (bx-ax)/w, (bz-az)/w
        nx, nz = tz, -tx
        depth = (centre[:, 0]-ax)*nx + (centre[:, 2]-az)*nz
        along = (centre[:, 0]-ax)*tx + (centre[:, 2]-az)*tz
        for name, d in (('upper', S['wall_out']), ('vestibule', -S['recess'])):
            plane = (np.abs(depth - d) < 1e-4) & (along > .05) & (along < w-.05) & (np.abs(normal[:, 1]) < 1e-6)
            facing = normal[plane][:, 0]*nx + normal[plane][:, 2]*nz
            assert len(facing) and facing.min() > .999, f'{side} {name}: a panel faces inward'
            glass[f'{side}_{name}'] = int(len(facing))
    report['outward_panels'] = glass
    soffit_y = spec['ground'] + S['head']
    flats = [(n, c) for n, c, a in zip(normal, centre, area) if abs(n[1]) > .999 and a > .5]
    assert any(abs(c[1]-soffit_y) < 1e-4 and n[1] < 0 for n, c in flats), 'the soffit must face down'
    report['recess_contact'] = recess_clearance(spec)
    assert not any(abs(c[1]-soffit_y) < 1e-4 and n[1] > 0 for n, c in flats), 'a soffit faces up'

    # 3. Footprint: below the sloping glass nothing stands further out than
    # the mullion caps; the glass top reaches its stated depth and no more.
    cut = spec['top'] - S['canopy_drop'] - 1e-6
    low_out = max((shape.exterior.distance(Point(p[0], p[2])) for p in pts
                    if p[1] < cut and not shape.contains(Point(p[0], p[2]))), default=0)
    all_out = max(shape.exterior.distance(Point(p[0], p[2])) for p in pts if not shape.contains(Point(p[0], p[2])))
    report['max_outside_below_canopy_m'] = round(low_out, 3)
    report['max_outside_canopy_m'] = round(all_out, 3)
    assert low_out <= S['mullion_out'] + TOLERANCE, 'street-level element outside the footprint'
    assert all_out <= S['canopy_depth'] + .06 + TOLERANCE, 'canopy reaches too far'
    assert hi[1] <= spec['top'] + S['canopy_rise'] + .06 + 1e-6, 'element above the canopy edge'
    assert lo[1] >= house.bottom - 1e-6, 'element below the plinth line'
    worst = 0.0
    own = shape.buffer(.005)
    for record, other in city.parcels:
        if record['id'] == entrance.KEY or other.distance(shape) > 5:
            continue
        for p in pts:
            q = Point(p[0], p[2])
            if other.contains(q) and not own.contains(q):
                worst = max(worst, other.exterior.distance(q))
    report['max_inside_neighbour_m'] = round(worst, 3)
    assert worst <= TOLERANCE, 'element inside a neighbouring footprint'
    # The recess stays inside this building.
    recess = [Point(p[0], p[2]) for p in pts if p[1] < spec['ground'] + S['head'] + 1e-6]
    assert all(own.contains(q) or shape.exterior.distance(q) <= S['mullion_out'] + TOLERANCE for q in recess)

    # 4. Existing entrance: the two sliding leaves meet at the mapped node.
    a = entrance.anchors(spec)
    node = Point(entrance.DOOR_NODE)
    gap = []
    for side in entrance.SIDES:
        face = B.Wall(*spec['edges'][side], defaultdict(B.Batch))
        u0, u1 = entrance.door(spec, side)
        u = u1 if side == 'west' else u0
        gap.append(Point(face.xz(u, -S['recess'])))
    report['leaf_meeting_gap_m'] = round(gap[0].distance(gap[1]), 4)
    assert gap[0].distance(gap[1]) < .005, 'the two vestibule planes do not meet at the corner'
    # The leaves meet straight behind the mapped node, one recess deep.
    report['leaves_meet_behind_node_m'] = round(gap[0].distance(node), 3)
    assert abs(gap[0].distance(node) - S['recess']) < .15, 'the leaves moved away from the mapped entrance'

    # 5. Surroundings, measured from the outer edge at street level and from the canopy edge.
    street = [LineString(spec['edges'][s]).offset_curve(-S['mullion_out']) for s in entrance.SIDES]
    lip = [LineString(spec['edges'][s]).offset_curve(-S['canopy_depth']) for s in entrance.SIDES]
    near = sorted((round(min(o.distance(Point(x, z)) for o in street) - r, 3), name, round(x, 3), round(z, 3))
                  for name, x, z, r in collision_rows())
    report['collision_clearance_m'] = [n for n in near if n[0] < 8][:6]
    assert not near or near[0][0] > 0, 'a collision row touches the entrance'
    furniture = json.loads((DATA / 'furniture.json').read_text(encoding='utf-8'))
    report['nearest_furniture_m'] = sorted(
        (round(min(o.distance(Point(f['x'], f['z'])) for o in street), 3), f['kind'], f['id'])
        for f in furniture)[:6]
    rows = []
    for name, f, line in lines():
        d = min(o.distance(line) for o in street)
        if line.intersects(shape) and not line.touches(shape):
            continue  # ways mapped through the mall (its passage and parking), not the street
        if d < 30:
            rows.append((round(d, 3), round(min(o.distance(line) for o in lip), 3), name, f['kind'],
                         f['detail'], f.get('name', '')))
    rows.sort()
    report['nearest_sidewalk_m'] = [r for r in rows if r[4] == 'sidewalk'][:2]
    report['nearest_track_or_carriageway_m'] = [r for r in rows if r[2] == 'tram' or r[3] in
                                                ('major_road', 'minor_road')][:3]
    report['route_centreline_m'] = round(min(o.distance(city.route) for o in street), 3)

    # 6. What a pedestrian, a standing tram rider and the GT driver see.
    ride = json.loads(RIDE.read_text(encoding='utf-8'))
    tram_eye = ride['eyes']['standing_eye']
    centre_xz = node
    views = []
    walk = [r for r in lines() if r[1]['detail'] == 'sidewalk']
    walk_line = min(walk, key=lambda r: r[2].distance(centre_xz))[2]
    track_line = min((r for r in lines() if r[0] == 'tram'), key=lambda r: r[2].distance(centre_xz))[2]
    route_xz = city.route.interpolate(city.route.project(centre_xz))
    for who, line, eye, raised in (('pedestrian', walk_line, PEDESTRIAN_EYE, .14),
                                   ('tram_standing', track_line, tram_eye, 0.0),
                                   ('gt_driver', None, 1.085, 0.0)):
        p = route_xz if line is None else line.interpolate(line.project(centre_xz))
        y = float(B.elevation(p.x, p.y)) + raised + eye
        d = p.distance(centre_xz)
        views.append({
            'viewer': who, 'at': (round(p.x, 2), round(p.y, 2)), 'eye_y': round(y, 3),
            'distance_m': round(d, 2),
            'soffit_deg': round(math.degrees(math.atan2(soffit_y - y, d)), 2),
            'fascia_top_deg': round(math.degrees(math.atan2(spec['base'] + S['fascia_top'] - y, d)), 2),
            'canopy_lip_deg': round(math.degrees(math.atan2(spec['top'] + S['canopy_rise'] - y,
                                                            d - S['canopy_depth'])), 2),
            'bay_width_deg': round(math.degrees(2*math.atan2(
                (math.dist(*spec['edges']['west']) + math.dist(*spec['edges']['east']))/2, d)), 2),
        })
    report['views'] = views
    report['anchors'] = a
    report['base_m'] = round(spec['base'], 3)
    report['ground_m'] = round(spec['ground'], 3)
    report['top_m'] = round(spec['top'], 3)
    report['corner_half_turn_tan'] = round(spec['k'], 5)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    report = measure()
    text = json.dumps(report, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'entrance-anchors.json'
    if args.check and target.read_text(encoding='utf-8') != text:
        raise SystemExit('entrance-anchors.json is stale: rerun with --json')
    if args.json:
        target.write_text(text, encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('triangles_added', 'generic_openings_replaced', 'bounds',
                                             'max_outside_below_canopy_m', 'max_inside_neighbour_m',
                                             'collision_clearance_m', 'route_centreline_m')},
                     ensure_ascii=False))
    print('OK')


if __name__ == '__main__':
    main()
