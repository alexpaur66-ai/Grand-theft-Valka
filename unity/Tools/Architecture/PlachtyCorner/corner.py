"""Detailed corner house at Svornosti × Jindřicha Plachty (tasks 458–460).

OSM way 49353987, game id 35184421442819. Today the game draws it as a 14 m
distance shell. This builds an original street-facing shell on the measured
outline and roof: a shopfront ground floor with deep reveals and blank sign
plates, three upper storeys of recessed windows, a cornice and a hipped roof.

Measured: outline (OSM, ODbL), eave 16.9 m and roof top 20.4 m above the lidar
ground, no flat roof (heights.json). Design: everything else (storey split,
bays, depths, colours). It uses the Smíchov façade atlas (FacadeBays), lime
render (FacadeLime) and roof tile (RoofTile) through Smichov/buildings.py, read
only. No brand, name or photograph is used; the sign plates are blank.

    python3 unity/Tools/Architecture/PlachtyCorner/corner.py            # writes corner.json
    python3 unity/Tools/Architecture/PlachtyCorner/corner.py --check    # compares it
    python3 unity/Tools/Architecture/PlachtyCorner/corner.py --pack /tmp/PlachtyCorner.bytes
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parents[1] / 'Smichov'
sys.path.insert(0, str(SMICHOV))
sys.path.insert(0, str(HERE))
import buildings as bd  # noqa: E402  (read only: Batch, Wall, atlas tiles)
import corner_site  # noqa: E402

HEIGHTS = json.loads((HERE / 'heights.json').read_text(encoding='utf-8'))
ROW = next(r for r in HEIGHTS['rows'] if r['target_id'] == corner_site.GAME_ID)
EAVE, TOP = float(ROW['eave_m']), float(ROW['top_m'])          # measured
GROUND, UPPER = 4.40, (EAVE - 4.40) / 3                          # design split, 3 upper storeys
SOCLE = .55
FLOOR = .15                                                      # door threshold above the base
SHOP = dict(sill=SOCLE, head=3.35, depth=.35)
DOOR = dict(sill=FLOOR, head=2.80, depth=.45)
WINDOW = dict(width=1.30, sill=.95, head=3.05, depth=.22)
BACK_DEPTH = .15
PROJECT_LOW = .12                         # nothing below 2.5 m projects more than this
RENDER = 'e3d6bd'      # warm lime render
SOCLE_TONE = '8f8778'
TRIM = 'efe7d6'
SIGN = '2f3a37'        # blank dark plate
FRAME = '3b3631'
ROOF = 'a65a3f'
SHOP_TILE, DOOR_TILE, WINDOW_TILE, HOUSE_DOOR_TILE = ('shop', 15), ('door', 9), ('window', 5), ('door', 3)


def street_edges(ring, data):
    """Index of the wall facing each street: longest edge whose midpoint is within 12 m of the centre line."""
    lines = {name: LineString(corner_site.way_points(data, way))
             for name, way in (('svornosti', corner_site.SVORNOSTI), ('plachty', corner_site.PLACHTY))}
    found = {}
    for name, line in lines.items():
        best = None
        for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
            mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if mid.distance(line) <= 12 and (best is None or math.dist(a, b) > best[1]):
                best = (i, math.dist(a, b))
        found[name] = best[0]
    return found, lines


def bays(length, width, pier, edge_margin):
    """Centres of evenly spaced bays leaving at least edge_margin of wall at both ends."""
    usable = length - 2 * edge_margin
    n = max(1, int((usable + pier) // (width + pier)))
    step = usable / n
    return [edge_margin + step * (k + .5) for k in range(n)]


def recess(wall, left, right, sill, head, depth, tile, colour='ffffff'):
    """Opening with four reveal faces and the glazing tile set back by depth."""
    lime = wall.lime
    shade = bd.tint(RENDER, .82)
    lime.face((wall.at(left, sill, 0), wall.at(left, head, 0), wall.at(left, head, -depth),
               wall.at(left, sill, -depth)), shade)
    lime.face((wall.at(right, sill, -depth), wall.at(right, head, -depth), wall.at(right, head, 0),
               wall.at(right, sill, 0)), shade)
    lime.face((wall.at(left, head, 0), wall.at(right, head, 0), wall.at(right, head, -depth),
               wall.at(left, head, -depth)), bd.tint(RENDER, .7))
    lime.face((wall.at(left, sill, 0), wall.at(left, sill, -depth), wall.at(right, sill, -depth),
               wall.at(right, sill, 0)), bd.tint(RENDER, .92))
    wall.panel(left, right, sill, head, -depth, colour, bay=tile)


def facade(wall, kind, base):
    """kind: 'shops' (Jindřicha Plachty), 'house' (Svornosti, with the house door) or 'back'."""
    L = wall.length
    openings, doors, shopfronts = [], [], []
    y = lambda v: base + v  # noqa: E731
    if kind in ('shops', 'house'):
        centres = bays(L, 2.6, .9, 1.1)
        door_at = None
        if kind == 'house':
            door_at = min(range(len(centres)), key=lambda k: abs(centres[k] - L / 2))
        else:
            door_at = len(centres) - 1          # shop door in the bay next to the street corner
        ground = []
        for k, c in enumerate(centres):
            if k == door_at:
                w = 1.4 if kind == 'house' else 1.2
                spec, tile = DOOR, (HOUSE_DOOR_TILE if kind == 'house' else DOOR_TILE)
                doors.append(dict(u=round(c, 3), width=w, kind='house' if kind == 'house' else 'shop'))
            else:
                w, spec, tile = 2.6, SHOP, SHOP_TILE
                shopfronts.append(round(c, 3))
            ground.append((c - w / 2, c + w / 2, spec, tile))
        wall.openings = [(l_, r_, y(s['sill']), y(s['head'])) for l_, r_, s, _ in ground]
        wall.band(y(-.6), y(SOCLE), 0, SOCLE_TONE)
        wall.band(y(SOCLE), y(GROUND), 0, RENDER)
        for l_, r_, s, tile in ground:
            recess(wall, l_, r_, y(s['sill']), y(s['head']), s['depth'], tile)
            openings.append(dict(floor=0, left=round(l_, 3), right=round(r_, 3), sill=s['sill'],
                                 head=s['head'], depth=s['depth']))
            if s is SHOP:
                wall.ledge(l_ - .05, r_ + .05, y(3.47), y(3.95), .08, SIGN)       # blank sign plate
                wall.ledge(l_ - .04, r_ + .04, y(SOCLE - .05), y(SOCLE), .06, TRIM)
            else:
                wall.ledge(l_ - .12, r_ + .12, y(s['head']), y(s['head'] + .16), .1, TRIM)
        wall.ledge(0, L, y(-.6), y(SOCLE), .05, SOCLE_TONE, close=False)
    else:
        wall.openings = []
        wall.band(y(-.6), y(GROUND), 0, bd.tint(RENDER, .95))
    wall.ledge(0, L, y(GROUND - .18), y(GROUND), .14, TRIM, close=False)           # string course
    centres = bays(L, WINDOW['width'], 1.9, .9)
    for floor in range(3):
        low, high = GROUND + floor * UPPER, GROUND + (floor + 1) * UPPER
        depth = WINDOW['depth'] if kind != 'back' else BACK_DEPTH
        ws = [(c - WINDOW['width'] / 2, c + WINDOW['width'] / 2) for c in centres]
        wall.openings = [(l_, r_, y(low + WINDOW['sill']), y(low + WINDOW['head'])) for l_, r_ in ws]
        wall.band(y(low), y(high), 0, RENDER if kind != 'back' else bd.tint(RENDER, .95))
        for l_, r_ in ws:
            recess(wall, l_, r_, y(low + WINDOW['sill']), y(low + WINDOW['head']), depth, WINDOW_TILE)
            wall.ledge(l_ - .07, r_ + .07, y(low + WINDOW['sill'] - .08), y(low + WINDOW['sill']), .07, TRIM)
            if kind != 'back':
                wall.ledge(l_ - .1, r_ + .1, y(low + WINDOW['head']), y(low + WINDOW['head'] + .22), .09, TRIM)
            openings.append(dict(floor=floor + 1, left=round(l_, 3), right=round(r_, 3),
                                 sill=round(low + WINDOW['sill'], 3), head=round(low + WINDOW['head'], 3),
                                 depth=depth))
    wall.ledge(0, L, y(EAVE - .55), y(EAVE - .25), .25, TRIM, close=False)           # cornice, two steps
    wall.ledge(0, L, y(EAVE - .25), y(EAVE), .45, TRIM, close=False)
    return dict(openings=openings, doors=doors, shopfronts=shopfronts)


LEDGES = (('socle', -.6, SOCLE, .05, SOCLE_TONE, ('shops', 'house')),
          ('string', GROUND - .18, GROUND, .14, TRIM, None),
          ('cornice low', EAVE - .55, EAVE - .25, .25, TRIM, None),
          ('cornice', EAVE - .25, EAVE, .45, TRIM, None))


def corner_blocks(batches, ring, kinds, base):
    """Fill the wedge between two projecting ledges at each convex corner, so bands run round it."""
    n, filled = len(ring), 0
    for i in range(n):
        a, v, b = ring[i - 1], ring[i], ring[(i + 1) % n]
        turn = (v[0] - a[0]) * (b[1] - v[1]) - (v[1] - a[1]) * (b[0] - v[0])
        if turn <= 0:
            continue
        prev, nxt = bd.Wall(a, v, batches), bd.Wall(v, b, batches)
        for _, low, high, depth, colour, only in LEDGES:
            if only and not (kinds[i - 1] in only and kinds[i] in only):
                continue
            pa, pb = prev.xz(prev.length, depth), nxt.xz(0, depth)
            cap = bd.Wall(pa, pb, batches)
            cap.panel(0, cap.length, base + low, base + high, 0, colour)
            for y, up in ((base + high, True), (base + low, False)):
                tri = [(v[0], y, v[1]), (pa[0], y, pa[1]), (pb[0], y, pb[1])]
                (ax, _, az), (bx, _, bz), (cx, _, cz) = tri
                if ((bz - az) * (cx - ax) - (bx - ax) * (cz - az) < 0) == up:
                    tri = [tri[0], tri[2], tri[1]]
                batches[bd.LIME].face(tri, colour)
            filled += 1
    return filled


def subdivide(tri, depth):
    if depth == 0:
        return [tri]
    a, b, c = tri
    ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
    return [t for part in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)) for t in subdivide(part, depth - 1)]


def roof(batch, ring, base):
    """Hipped roof as a height field over the plan: eave at the walls, measured top at the deepest point."""
    shape = Polygon(ring)
    boundary = shape.exterior
    rise = TOP - EAVE
    tris = [t for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(shape))
            for t in subdivide(tuple(np.asarray(tri.exterior.coords[:3])), 3)]
    # The deepest mesh vertex reaches the measured top, so the slope follows the plan's depth.
    reach = max(boundary.distance(Point(q)) for t in tris for q in t)
    for t in tris:
        p = [(float(q[0]), base + EAVE + rise * boundary.distance(Point(q)) / reach, float(q[1])) for q in t]
        # Upward winding: cross((b-a),(c-a)).y must be positive.
        (ax, _, az), (bx, _, bz), (cx, _, cz) = p
        if (bz - az) * (cx - ax) - (bx - ax) * (cz - az) < 0:
            p = [p[0], p[2], p[1]]
        batch.face(p, ROOF, [(x / 2.0, z / 2.0) for x, _, z in p])
    return dict(reach_m=round(reach, 3), slope_deg=round(math.degrees(math.atan2(rise, reach)), 2))


def build(base=0.0):
    data = corner_site.snapshot()
    ring = corner_site.outline(data)
    streets, lines = street_edges(ring, data)
    batches = {name: bd.Batch() for name in (bd.LIME, bd.PANE, bd.TILE)}
    walls = []
    for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        kind = 'shops' if i == streets['plachty'] else 'house' if i == streets['svornosti'] else 'back'
        wall = bd.Wall(a, b, batches)
        info = facade(wall, kind, base)
        walls.append(dict(edge=i, kind=kind, a=list(a), b=list(b), length=round(wall.length, 3), **info))
    kinds = [w['kind'] for w in walls]
    roof_info = roof(batches[bd.TILE], ring, base)
    roof_info['corner_blocks'] = corner_blocks(batches, ring, kinds, base)
    meshes = [batches[m].export(('Plachty', 'corner'), m) for m in (bd.LIME, bd.PANE, bd.TILE)]
    for m in meshes:
        m['name'] = m['name'].replace('Smíchov Plachty corner', 'PlachtyCorner')
    return dict(ring=ring, streets=streets, walls=walls, roof=roof_info, meshes=meshes, lines=lines)


def collisions(ring):
    """Wall boxes in the distance_map.walls() row format: centre x, z, half-thickness, half-length, yaw."""
    rows = []
    for (x0, z0), (x1, z1) in zip(ring, ring[1:] + ring[:1]):
        length = math.dist((x0, z0), (x1, z1))
        rows.append([round((x0 + x1) / 2, 4), round((z0 + z1) / 2, 4), .079,
                     round(.5 * length + .023, 5), round(math.degrees(math.atan2(x1 - x0, z1 - z0)), 6)])
    return rows


def digest(meshes):
    h = hashlib.sha256()
    for m in meshes:
        for key in ('positions', 'normals', 'uvs', 'colors', 'indices'):
            arr = np.ascontiguousarray(m[key])
            h.update(np.round(arr.astype(np.float64), 4).tobytes() if arr.dtype.kind == 'f' else arr.tobytes())
    return h.hexdigest()


def summary(model):
    meshes = model['meshes']
    return dict(
        about='Generated by corner.py from osm-snapshot.json and heights.json. Base Y = 0 here; the '
              'installer lifts the pack to the terrain. Measured: outline, eave, top. Design: the rest.',
        game_id=corner_site.GAME_ID, osm_way=corner_site.WAY,
        measured=dict(eave_m=EAVE, top_m=TOP, flat_share=float(ROW['flat_share']),
                      model_month=ROW['model_month'], source='heights.json'),
        design=dict(ground_storey_m=GROUND, upper_storey_m=round(UPPER, 3), socle_m=SOCLE, shop=SHOP,
                    door=DOOR, window=WINDOW, back_reveal_m=BACK_DEPTH),
        roof=model['roof'], streets=model['streets'], walls=model['walls'],
        triangles={m['name']: int(len(m['indices']) // 3) for m in meshes},
        triangles_total=int(sum(len(m['indices']) // 3 for m in meshes)),
        mesh_sha256=digest(meshes), collisions=collisions(model['ring']))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--pack', type=Path, help='write a PD01 pack with base Y 0')
    args = parser.parse_args(argv)
    model = build()
    text = json.dumps(summary(model), ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'corner.json'
    if args.pack:
        from geometry import write_pack
        write_pack(args.pack, model['meshes'])
    if args.check:
        same = target.read_text(encoding='utf-8') == text
        print('corner.json matches' if same else 'corner.json differs')
        return 0 if same else 1
    target.write_text(text, encoding='utf-8')
    print(f"{summary(model)['triangles_total']} triangles")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
