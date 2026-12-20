"""Geometry checks for the Plachty corner (tasks 458–460). Writes checks.json or compares it.

    git fetch origin 9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d
    git archive 9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d unity/Tools/Smichov/AndelReturn | tar -x -C /tmp/r324
    python3 unity/Tools/Architecture/PlachtyCorner/checks.py --route /tmp/r324/unity/Tools/Smichov/AndelReturn/prototype.geojson [--check]

The route file is the pinned #324 prototype (ODbL); it is read from temporary space, not copied here.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon, box, shape
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corner  # noqa: E402

ROUTE_PIN = '9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d'
PLAYER = .28           # WalkContacts.cs: world-aligned square, half-size 0.28 m
CAR_HALF_WIDTH = .90   # traffic box half-width shared by GT, crossover and saloon
LOW = 2.5


def triangles(meshes):
    for m in meshes:
        p = np.asarray(m['positions'], float)
        t = p[np.asarray(m['indices']).reshape(-1, 3)]
        yield m['name'], t


def wall_frame(w):
    (x0, z0), (x1, z1) = w['a'], w['b']
    L = math.dist(w['a'], w['b'])
    t = np.array([(x1 - x0) / L, (z1 - z0) / L])
    n = np.array([t[1], -t[0]])                 # outward for a CCW ring
    return np.array([x0, z0]), t, n, L


def coverage(model, w, cell=.02):
    """Share of the wall rectangle [0, L] × [-0.6, EAVE] covered by wall-plane or recessed glazing faces."""
    o, t, n, L = wall_frame(w)
    us, ys = np.arange(cell / 2, L, cell), np.arange(-.6 + cell / 2, corner.EAVE, cell)
    hit = np.zeros((len(ys), len(us)), bool)
    for name, tris in triangles(model['meshes']):
        if 'Roof' in name:
            continue
        a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
        nrm = np.cross(b - a, c - a)
        nrm /= np.linalg.norm(nrm, axis=1)[:, None]
        facing = nrm[:, 0] * n[0] + nrm[:, 2] * n[1] > .99
        d = (tris[:, :, [0, 2]] - o) @ n
        on = facing & (d.max(1) <= 1e-3) & (d.min(1) >= -.5)
        for tri in tris[on]:
            u = (tri[:, [0, 2]] - o) @ t
            y = tri[:, 1]
            iu = (us >= u.min() - 1e-6) & (us <= u.max() + 1e-6)
            iy = (ys >= y.min() - 1e-6) & (ys <= y.max() + 1e-6)
            if not iu.any() or not iy.any():
                continue
            U, Y = np.meshgrid(us[iu], ys[iy])
            (u0, u1, u2), (y0, y1, y2) = u, y
            den = (u1 - u0) * (y2 - y0) - (u2 - u0) * (y1 - y0)
            if abs(den) < 1e-12:
                continue
            l1 = ((U - u0) * (y2 - y0) - (u2 - u0) * (Y - y0)) / den
            l2 = ((u1 - u0) * (Y - y0) - (U - u0) * (y1 - y0)) / den
            inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l1 + l2 <= 1 + 1e-6)
            hit[np.ix_(iy, iu)] |= inside
    return float(hit.mean()), int((~hit).sum())


def winding(model, ring):
    """Wall-plane faces must face out; roof faces up; no vertex inside the plan above the eave except the roof."""
    plan = Polygon(ring)
    reversed_, roof_down = 0, 0
    for name, tris in triangles(model['meshes']):
        a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
        nrm = np.cross(b - a, c - a)
        nrm /= np.linalg.norm(nrm, axis=1)[:, None]
        if 'Roof' in name:
            roof_down += int((nrm[:, 1] <= 0).sum())
            continue
        for w in model['walls']:
            o, t, n, L = wall_frame(w)
            d = (tris[:, :, [0, 2]] - o) @ n
            u = (tris[:, :, [0, 2]] - o) @ t
            on = (np.abs(d).max(1) < 1e-4) & (u.min(1) >= -1e-4) & (u.max(1) <= L + 1e-4)
            reversed_ += int((on & (nrm[:, 0] * n[0] + nrm[:, 2] * n[1] < -.99)).sum())
    return reversed_, roof_down, plan


def projection_low(model, ring):
    """Largest horizontal distance outside the plan of any vertex below 2.5 m."""
    plan = Polygon(ring)
    worst = 0.0
    for m in model['meshes']:
        p = np.asarray(m['positions'], float)
        for x, y, z in p[p[:, 1] < LOW]:
            worst = max(worst, plan.exterior.distance(shape({'type': 'Point', 'coordinates': (x, z)}))
                        if not plan.contains(shape({'type': 'Point', 'coordinates': (x, z)})) else 0.0)
    return worst


def player_square(cx, cz):
    return box(cx - PLAYER, cz - PLAYER, cx + PLAYER, cz + PLAYER)


def doors(model, ring, footway, reach):
    plan = Polygon(ring).buffer(reach, join_style=2)
    rows = []
    for w in model['walls']:
        o, t, n, L = wall_frame(w)
        for d in w['doors']:
            extent = PLAYER * (abs(n[0]) + abs(n[1]))
            off = reach + extent + .02
            c = o + t * d['u'] + n * off
            sq = player_square(*c)
            rows.append(dict(wall=w['edge'], kind=d['kind'], u=d['u'], landing=[round(float(c[0]), 3), round(float(c[1]), 3)],
                             clear_of_building_m=round(sq.distance(plan), 3),
                             on_paving_share=round(sq.intersection(footway).area / sq.area, 3) if footway else None,
                             door_width_m=d['width'], fits_player=bool(d['width'] > 2 * PLAYER)))
    return rows


def forecourt(model, plan, footway, road, reach=1.70):
    """Proposed paving between the #324 footway and the two street walls (for 452–454), as a polygon."""
    strips = []
    for w in model['walls']:
        if w['kind'] == 'back':
            continue
        o, t, n, L = wall_frame(w)
        a, b = o, o + t * L
        strips.append(Polygon([tuple(a), tuple(b), tuple(b + n * reach), tuple(a + n * reach)]))
    court = unary_union(strips).buffer(.0)
    court = court.union(court.convex_hull.intersection(plan.buffer(reach, join_style=2))).difference(plan)
    court = court.difference(road).difference(footway)
    return court


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--route', type=Path, required=True, help='pinned #324 prototype.geojson')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    raw = args.route.read_bytes()
    feats = json.loads(raw)['features']
    road = unary_union([shape(f['geometry']) for f in feats if f['properties']['kind'] in ('road', 'stone')])
    footway = unary_union([shape(f['geometry']) for f in feats if f['properties']['kind'] == 'footway'])
    centre = unary_union([shape(f['geometry']) for f in feats if f['properties']['kind'] == 'centreline'])
    model = corner.build()
    ring = model['ring']
    plan = Polygon(ring)
    reversed_, roof_down, _ = winding(model, ring)
    low = projection_low(model, ring)
    reach = plan.buffer(low, join_style=2)
    court = forecourt(model, plan, footway, road)
    paved = footway.union(court)
    walls = {}
    for w in model['walls']:
        if w['kind'] == 'back':
            continue
        share, holes = coverage(model, w)
        walls[w['kind']] = dict(edge=w['edge'], length_m=w['length'], coverage=round(share, 5), empty_cells=holes)
    result = dict(
        about='Offline geometry checks of corner.py output against the pinned #324 route prototype.',
        route_pin=ROUTE_PIN, route_sha256=hashlib.sha256(raw).hexdigest(),
        triangles=sum(len(m['indices']) // 3 for m in model['meshes']),
        reversed_wall_triangles=reversed_, downward_roof_triangles=roof_down,
        max_projection_below_2_5m=round(low, 3),
        street_walls=walls,
        doors=doors(model, ring, paved, low),
        building_to_footway_m=round(plan.distance(footway), 3),
        forecourt_m2=round(court.area, 2),
        forecourt=[[round(x, 3), round(z, 3)] for x, z in court.exterior.coords] if court.geom_type == 'Polygon' else None,
        building_to_road_m=round(reach.distance(road), 3),
        building_overlaps_road_m2=round(reach.intersection(road).area, 3),
        building_overlaps_footway_m2=round(reach.intersection(footway).area, 3),
        building_to_route_centreline_m=round(reach.distance(centre), 3),
        car_body_to_building_on_centreline_m=round(reach.distance(centre) - CAR_HALF_WIDTH, 3),
    )
    text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'checks.json'
    if args.check:
        same = target.read_text(encoding='utf-8') == text
        print('checks.json matches' if same else 'checks.json differs')
        return 0 if same else 1
    target.write_text(text, encoding='utf-8')
    print(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
