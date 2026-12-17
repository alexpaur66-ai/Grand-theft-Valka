#!/usr/bin/env python3
"""Tasks 350-352: entrances for two isolated Na Konvářce houses.

Survey (350): walls in the villa, flats and period game styles within
40 m of the Na Konvářce drive line (stations 2,068-2,560), outside the #209 group, the
#246 frontage and the #204 garage. A wall is *public-facing* when it is at
least 3 m long, its outward normal points within 53° of the nearest mapped
public way (street, footway, steps or path in ``sources/osm-ways.json``)
within 20 m, and no other footprint stands in the plan line. The game's own
seeded doors (``buildings.Building.bays``) are counted on each wall.

Fit (351): follow each door normal to the local sidewalk edge. Keep the
existing paved width untouched, even where the joining line is oblique.
Use the exact PG01 triangle intersections to fit each horizontal tread.

Build (352): local-space door assembly (surround with reveals, frame,
panelled leaf with a top light, threshold, canopy on brackets, letter plate,
handle) and paving. Three PD01 batches share existing finishes. Read INTEGRATION.md
for the facade, gate district, walking, rain and lamp hooks.

    python3 -B house_entries.py            # rewrite entries.json and preview.obj
    python3 -B house_entries.py --check    # fail if either is stale

Every door position, size, finish and path here is an inference from the
footprint, the baked terrain and mapped ways. None of it is surveyed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
SMICHOV = UNITY / 'Tools/Smichov'
sys.path[:0] = [str(SMICHOV), str(SMICHOV / 'HillHomes')]

import shapely as sh                                  # noqa: E402
from shapely.geometry import LineString, Point        # noqa: E402

DATA = HERE / 'entries.json'
OBJ = HERE / 'preview.obj'
WAYS = HERE / 'sources/osm-ways.json'

STATIONS = (2068.0, 2560.0)
REACH = 40.0
# Keep clear of other packets: #209 (and its #251 integration), the #246
# frontage at stations 2,366-2,391 with the garage at 2,397, the #204 bay.
AVOID_WAYS = {50215602, 50215477, 50215479, 50215380, 1375645465}
AVOID_STATIONS = (2355.0, 2400.0)
MIN_WALL, FACING_COS, FACING_RANGE = 3.0, .6, 20.0

# Chosen in the survey: two detached houses (OSM building=house), each with a
# public-facing wall that has no seeded door. See README.md for why.
CHOSEN = {50215594: 'steps', 50215591: 'street'}
# Both door positions are centred on the chosen wall.
# The public stair door replaces bay 1 after the original seeded draws.
REPLACE_BAY = {50215594: 1}

# Original design dimensions in metres. Keep the green entry inside the
# narrower gap between the projecting sills, not just the glass panes.
LEAF_HALF, LEAF_H = .425, 2.01
FRAME_W = .048
JAMB = .061
SURROUND_HALF = LEAF_HALF + FRAME_W + JAMB
HEAD_Y, HEAD_H = 2.34, .14
CANOPY_Y, CANOPY_D, CANOPY_T = 2.61, 1.10, .075
THRESH_W, THRESH_D = 1.22, .92
CORNER_CLEAR = .35
PATH_HALF = .50
RISER = .16
PATH_LIFT = .019
IRON = 'Ironwork'
LENS = 'Showcase'  # untextured unlit vertex colour, as for the shop cases
LAMP_NAME = 'Konvářce awning lamps'
LAMP_D = .74
LAMP_Y = CANOPY_Y - .042


def r3(v):
    return round(float(v), 3)


# ------------------------------------------------------------ world access
class Scene:
    def __init__(self):
        import buildings as B
        import hillhomes as H
        self.B, self.H = B, H
        self.world = H.World()
        self.road = self.world.road
        self.ways = [(w['id'], w['highway'], w.get('name', ''), LineString(w['xz']))
                     for w in json.loads(WAYS.read_text(encoding='utf-8'))['ways']]

    def house(self, index):
        record, shape = self.world.city.parcels[index]
        return self.B.Building(record, shape, self.world.city.parts[index], self.world.city,
                               defaultdict(self.B.Batch))

    def printed(self, index):
        """Every FacadeBays quad the bake draws for this house, as world points."""
        house = self.house(index)
        house.bake()
        pts = np.asarray(house.batches[self.B.PANE].points, float)
        return pts.reshape(-1, 4, 3) if len(pts) else np.zeros((0, 4, 3))

    def terrain(self, x, z):
        return self.world.terrain_at(np.atleast_1d(x), np.atleast_1d(z))

    def kind(self, x, z):
        return self.world.ground.terrain(np.atleast_1d(x), np.atleast_1d(z))[1]


def wall_frame(face):
    """Origin, along-wall unit vector and outward normal of a buildings.Wall."""
    o = np.array(face.xz(0, 0))
    t = np.array(face.xz(1, 0)) - o
    n = np.array(face.xz(0, 1)) - o
    return o, t, n


def nearest_way(scene, own, mid, normal, kinds=None):
    best = None
    for wid, hw, name, line in scene.ways:
        if kinds and hw not in kinds:
            continue
        p = line.interpolate(line.project(Point(mid)))
        v = np.array([p.x, p.y]) - mid
        d = float(np.hypot(*v))
        if d < 1e-6:
            continue
        cos = float(v @ normal / d)
        ray = LineString((tuple(mid + normal*.2), (p.x, p.y)))
        blocked = any(j != own for j in scene.world.foot_tree.query(ray, predicate='intersects'))
        if cos >= FACING_COS and d <= FACING_RANGE and not blocked and (best is None or d < best['m']):
            best = {'way': wid, 'highway': hw, 'name': name, 'm': r3(d), 'cos': r3(cos),
                    'point': [r3(p.x), r3(p.y)]}
    return best


# ------------------------------------------------------------ 350 survey
def survey(scene):
    rows = []
    for index, (record, shape) in enumerate(scene.world.city.parcels):
        way = int(record['id']) - 2**45
        st = scene.road.project(shape.centroid)
        if not (STATIONS[0] <= st <= STATIONS[1]) or shape.distance(scene.road) > REACH:
            continue
        if way in AVOID_WAYS or AVOID_STATIONS[0] <= st <= AVOID_STATIONS[1] or shape.area < 60:
            continue
        house = scene.house(index)
        if house.style not in ('villa', 'flats', 'period') or house.mapped_garage:
            continue
        for k, (face, grade, direction) in enumerate(house.descriptors()):
            if face.length < MIN_WALL:
                continue
            o, t, n = wall_frame(face)
            mid = o + t*face.length/2
            pub = nearest_way(scene, index, mid, n)
            if not pub:
                continue
            doors = sum(b.entry == 'door' for b in house.bays(face, grade, direction, house.base, house.eaves))
            rows.append({'way': way, 'station': r3(st), 'wall': k, 'length': r3(face.length),
                         'public_way': pub['way'], 'public_kind': pub['highway'],
                         'public_name': pub['name'], 'distance': pub['m'], 'seeded_doors': doors})
    return rows


# ------------------------------------------------------------ 351 fit
def openings_on(quads, o, t, n, length):
    """(u0, u1, y0, y1) of printed quads lying on this wall (within 0.3 m of it)."""
    out = []
    for q in quads:
        rel = q[:, [0, 2]] - o
        u, d = rel @ t, rel @ n
        if np.all(np.abs(d) < .3) and u.max() > -.05 and u.min() < length+.05:
            out.append((r3(u.min()), r3(u.max()), r3(q[:, 1].min()), r3(q[:, 1].max())))
    return sorted(set(out))


def fit(scene, way, target):
    index = next(i for i, (r, _) in enumerate(scene.world.city.parcels) if int(r['id']) - 2**45 == way)
    record, _ = scene.world.city.parcels[index]
    house = scene.house(index)
    quads = scene.printed(index)
    kinds = {'steps': ('steps',), 'street': ('residential', 'tertiary')}[target]
    best = None
    for k, (face, grade, direction) in enumerate(house.descriptors()):
        if face.length < MIN_WALL:
            continue
        o, t, n = wall_frame(face)
        pub = nearest_way(scene, index, o + t*face.length/2, n, kinds)
        if not pub:
            continue
        doors = [b for b in house.bays(face, grade, direction, house.base, house.eaves) if b.entry == 'door']
        if doors:
            continue
        if best is None or face.length > best[1].length:
            best = (k, face, grade, direction, o, t, n, pub)
    if best is None:
        raise ValueError(f'No matching public wall on {way}')
    k, face, grade, direction, o, t, n, pub = best
    ops = openings_on(quads, o, t, n, face.length)
    replaced = None
    u = face.length/2
    if way in REPLACE_BAY:
        bay = next(b for b in house.bays(face, grade, direction, house.base, house.eaves)
                   if b.index == REPLACE_BAY[way])
        u = float(bay.center)
        replaced = {'bay_index': bay.index, 'bay_center': r3(u), 'wall_key': [r3(face.x), r3(face.z)]}
    if any(a < u + SURROUND_HALF and b > u - SURROUND_HALF for a, b, *_ in ops):
        raise ValueError(f'Opening blocks door on {way}. Check buildings.py window recipe.')
    door = o + t*u
    ground_wall = float(scene.terrain(*(door + n*.15))[0])
    ground_1m = float(scene.terrain(*(door + n))[0])
    landing = corners(door, t, n, THRESH_W/2, 0, THRESH_D)
    _, hi = ground_range(scene, landing)
    sill = r3(max(house.base, hi) + PATH_LIFT)
    path = route(scene, door, t, n, pub)
    canopy_w = 1.52 if target == 'steps' else 1.20
    rec = {
        'way': way, 'id': record['id'], 'wall': k, 'target': target,
        'wall_length': r3(face.length), 'wall_origin': [r3(o[0]), r3(o[1])],
        'tangent': pair(t), 'normal': pair(n),
        'u': r3(u), 'door_xz': pair(door), 'yaw': round(math.degrees(math.atan2(n[0], n[1])), 6),
        'house_base': r3(house.base), 'house_eaves': r3(house.eaves),
        'sill': r3(sill), 'canopy_width': r3(canopy_w), 'ground_at_wall': r3(ground_wall), 'ground_1m': r3(ground_1m),
        'public_way': pub, 'printed_openings': [list(x) for x in ops], 'replaces_window': replaced,
        'path': path,
    }
    rec['checks'] = checks(scene, index, rec, ops)
    return rec


def pair(v):
    return [round(float(k), 8) for k in v]


def corners(door, t, n, half, start, end):
    a, b = door + n*start, door + n*end
    return sh.Polygon([a-t*half, a+t*half, b+t*half, b-t*half])


def clips(scene, area, kind=None):
    """Convex patches with exact barycentric heights at every grade break."""
    g = scene.world.ground
    for idx in sorted(g.tree.query(area, predicate='intersects')):
        if kind is not None and g.kinds[idx] != kind:
            continue
        piece = area.intersection(g.tree.geometries[idx])
        if piece.area < 1e-9:
            continue
        xy = sh.get_coordinates(sh.orient_polygons(piece, exterior_cw=True))[:-1]
        tri = g.tris[idx]
        xz = tri[:, [0, 2]]
        slope = np.linalg.solve(xz[1:] - xz[0], tri[1:, 1] - tri[0, 1])
        yield xy, tri[0, 1] + (xy-xz[0]) @ slope


def ground_range(scene, area):
    heights = np.concatenate([y for _, y in clips(scene, area)])
    return float(heights.min()), float(heights.max())


def route(scene, door, t, n, pub):
    """Level treads on private grass with a flush stone apron to the pavement."""
    corridor = corners(door, t, n, PATH_HALF, 0, pub['m'] + 1.)
    paving = sh.union_all([sh.Polygon(xy) for xy, _ in clips(scene, corridor, 2)])
    street_edge = np.min((sh.get_coordinates(paving)-door) @ n)
    middle = LineString([door, door+n*(pub['m']+1.)]).intersection(paving)
    end = sh.Point(door).distance(middle)
    # Leave a narrow joint before the final wedge. No hidden step or raised
    # corner on the public surface. The steps follow the steeper bank.
    stop = round(float(street_edge - .012), 4)
    if not THRESH_D < stop < end < stop + .55:
        raise ValueError('Recheck the pavement approach')
    if pub['highway'] == 'steps':
        runs = [('slab', 5, 4.68), ('step', 7, stop)]
    else:
        runs = [('slab', 4, stop)]
    pieces = []
    a = THRESH_D
    for kind, count, limit in runs:
        for b in np.linspace(a, limit, count+1)[1:]:
            b = round(float(b), 5)
            shape = corners(door, t, n, PATH_HALF, a, b)
            lo, hi = ground_range(scene, shape)
            pieces.append({'kind': kind, 'center': pair(door + n*((a+b)/2)),
                           'half_length': round((b-a)/2, 6), 'top': r3(hi+PATH_LIFT),
                           'ground_low': r3(lo)})
            a = b
    # The cut end is backed by grass and carries only a 6 mm stone skin.
    # Stop at the first strip of public paving even on a diagonal frontage.
    cap = corners(door, t, n, PATH_HALF, stop, stop + 1.)
    apron = [[[round(float(x), 6), round(float(y+.006), 6), round(float(z), 6)]
              for (x, z), y in zip(xy, height)] for xy, height in clips(scene, cap, 3)]
    return {'from': pair(door + n*THRESH_D), 'to': pair(door + n*(end+.005)),
            'length': r3(end - THRESH_D), 'direction': pair(n), 'pieces': pieces, 'apron': apron}


def piece_box(piece, d):
    c = piece['center']
    return [*c, PATH_HALF, piece['half_length'], math.degrees(math.atan2(d[0], d[1]))]


def checks(scene, own, rec, ops):
    H = scene.H
    t, n = np.array(rec['tangent']), np.array(rec['normal'])
    door = np.array(rec['door_xz'])
    u = rec['u']
    half = SURROUND_HALF
    overlap = sum(max(0.0, min(u + half, b) - max(u - half, a)) for a, b, *_ in ops)
    canopy_half = rec['canopy_width']/2
    canopy_y = rec['sill'] + CANOPY_Y
    canopy_overlap = sum(max(0.0, min(u + canopy_half, b) - max(u - canopy_half, a))
                         for a, b, y0, y1 in ops if y0 <= canopy_y + CANOPY_T and y1 >= canopy_y - .02)
    d = np.array(rec['path']['direction'])
    pieces = rec['path']['pieces']
    tops = [rec['sill']] + [p['top'] for p in pieces]
    rises = np.abs(np.diff(tops))
    slab_grades = []
    for a, b in zip(pieces, pieces[1:]):
        if a['kind'] == b['kind'] == 'slab':
            run = float(np.hypot(*(np.array(b['center']) - np.array(a['center']))))
            slab_grades.append(abs(b['top'] - a['top'])/run)
    polys = H.box_polygons(np.array([piece_box(p, d) for p in pieces]))
    clear = [p['top'] - ground_range(scene, poly)[1] for p, poly in zip(pieces, polys)]
    foot_hits = sorted({int(scene.world.city.parcels[j][0]['id']) - 2**45 for poly in polys
                        for j in scene.world.foot_tree.query(poly, predicate='intersects') if j != own})
    box_hits = sum(len(scene.world.box_tree.query(poly, predicate='intersects')) for poly in polys)
    surface = scene.kind(*np.array(rec['path']['to']))[0]
    beyond = np.array(rec['path']['to']) + d*.30
    end_step = float(pieces[-1]['top'] - scene.world.support(*beyond)) if pieces else 0.0
    front = door + n*.3
    seen, sight = H.visible(scene.world, own, tuple(front))
    station = scene.road.project(Point(front))
    return {
        'drive_line_station_m': r3(station),
        'door_to_drive_line_m': r3(scene.road.distance(Point(front))),
        'seen_from_drive_line_plan': bool(seen),
        'plan_sight_m': sight,
        'door_window_overlap_m': r3(overlap),
        'canopy_window_overlap_m': r3(canopy_overlap),
        'canopy_underside_above_sill_m': r3(canopy_y - rec['sill']),
        'canopy_top_below_eaves_m': r3(rec['house_eaves'] - (canopy_y + CANOPY_T)),
        'corner_clearance_m': r3(min(u - half, rec['wall_length'] - u - half)),
        'sill_minus_ground_at_wall_m': r3(rec['sill'] - rec['ground_at_wall']),
        'path_length_m': rec['path']['length'],
        'path_largest_rise_m': r3(rises.max() if len(rises) else 0),
        'path_slab_grade_max': r3(max(slab_grades) if slab_grades else 0),
        'path_steps': sum(p['kind'] == 'step' for p in pieces),
        'path_top_minus_highest_ground_min_m': r3(min(clear)),
        'path_crosses_other_footprints': foot_hits,
        'path_crosses_existing_solids': int(box_hits),
        'path_end_minus_public_surface_0_3m_beyond_m': r3(end_step),
        'path_end_surface': {-1: 'none', 0: 'asphalt', 1: 'setts', 2: 'pavement', 3: 'grass', 4: 'gravel'}[int(surface)],
        'player_clearance_m': r3(2*PATH_HALF - .56),
    }


# ------------------------------------------------------------ 352 geometry
class Local:
    """Door-local frame: u along the wall, y up from the sill, d out of the wall."""

    def __init__(self, rec):
        self.o = np.array(rec['door_xz'], float)
        self.t, self.n = np.array(rec['tangent'], float), np.array(rec['normal'], float)
        self.y0 = rec['sill']

    def p(self, u, y, d):
        x, z = self.o + self.t*u + self.n*d
        return (float(x), float(self.y0 + y), float(z))


def cuboid(batch, L, u0, u1, y0, y1, d0, d1, color, faces='all'):
    """Axis-aligned box in door space. faces='all' or a subset of 'lrtbfk'."""
    c = {k: L.p(*v) for k, v in {
        0: (u0, y0, d0), 1: (u1, y0, d0), 2: (u1, y1, d0), 3: (u0, y1, d0),
        4: (u0, y0, d1), 5: (u1, y0, d1), 6: (u1, y1, d1), 7: (u0, y1, d1)}.items()}
    quads = {'f': (4, 5, 6, 7), 'k': (1, 0, 3, 2), 'l': (0, 4, 7, 3), 'r': (5, 1, 2, 6),
             't': (7, 6, 2, 3), 'b': (0, 1, 5, 4)}
    want = 'lrtf' if faces == 'all' else faces   # undersides only where seen
    for key in want:
        a, b, cc, d = quads[key]
        # buildings.Batch.face winds (n, n+1, n+2): keep outward normals.
        batch.face((c[a], c[d], c[cc], c[b]), color)


def leaf(rec, lime, iron, L, finish):
    """A panelled door below a separate glazed fanlight."""
    from buildings import tint
    oak = rec['target'] == 'steps'
    frame = finish['frame']
    steel = finish['metal']
    wood = finish['leaf']
    w = LEAF_HALF
    inner = w + FRAME_W
    # The lintel, kick plate, fanlight and handle have real thickness.
    for side in (-1, 1):
        a, b = sorted((side*inner, side*SURROUND_HALF))
        cuboid(lime, L, a, b, 0, HEAD_Y, 0, .134, finish['surround'])
        cuboid(lime, L, a-.012, b+.012, 0, .225, 0, .155, tint(finish['stone'], .89))
        a, b = sorted((side*w, side*inner))
        cuboid(lime, L, a, b, 0, HEAD_Y, .018, .106, frame)
    hw = SURROUND_HALF + .025
    cuboid(lime, L, -hw, hw, HEAD_Y, HEAD_Y+HEAD_H, 0, .16, finish['surround'], 'lrtbf')
    cuboid(lime, L, -hw, hw, HEAD_Y+.092, HEAD_Y+.13, .16, .18, tint(finish['stone'], 1.05), 'lrtbf')
    cuboid(lime, L, -w, w, LEAF_H, LEAF_H+.052, .02, .111, frame, 'lrtbf')
    cuboid(lime, L, -w, w, HEAD_Y-FRAME_W, HEAD_Y, .02, .106, frame, 'lrtbf')
    # Soft reflected sky in narrow panes, opaque so there is no false room.
    pane_top = HEAD_Y-FRAME_W
    cuts = np.linspace(-w, w, 4 if oak else 6)
    for a, b in zip(cuts, cuts[1:]):
        low = LEAF_H+.052
        lime.face([L.p(a, low, .043), L.p(a, pane_top, .043),
                   L.p(b, pane_top, .043), L.p(b, low, .043)],
                  finish['glass'], bottom='768381')
    for u in cuts[1:-1]:
        cuboid(lime, L, u-.011, u+.011, LEAF_H+.052, pane_top, .043, .078, frame, 'lrf')
    cuboid(lime, L, -w, w, 0, LEAF_H, .018, .053, wood, 'f')
    # Cut a light and a dark bevel around each inset field.
    levels = ((.19, .82), (1.015, 1.91)) if oak else ((.19, .82), (1.015, 1.42), (1.51, 1.91))
    for y0, y1 in levels:
        for u0, u1 in ((-w+.075, -.047), (.047, w-.075)):
            cuboid(lime, L, u0, u1, y0, y1, .053, .067, tint(wood, .64), 'flrtb')
            cuboid(lime, L, u0+.017, u1-.017, y0+.017, y1-.017, .067, .082, tint(wood, 1.13), 'flrtb')
    brass = 'd7a962' if oak else 'c6baa6'
    # Brass hardware and a small unmarked pushbutton on the stone jamb.
    cuboid(iron, L, .481, .526, 1.24, 1.338, .134, .149, steel, 'flrtb')
    cuboid(lime, L, .489, .518, 1.26, 1.29, .149, .158, brass, 'flrtb')
    cuboid(lime, L, -.155, .155, .886, .963, .053, .07, brass, 'flrtb')
    cuboid(iron, L, -.136, .136, .897, .935, .07, .075, '2a2522', 'f')
    cuboid(lime, L, -.14, .14, .923, .948, .075, .089, brass, 'flrtb')
    cuboid(lime, L, w-.07, w-.018, .919, 1.127, .053, .072, brass, 'flrtb')
    cuboid(iron, L, w-.061, w-.027, 1.073, 1.106, .072, .145, steel, 'flrtb')
    cuboid(lime, L, w-.183, w-.031, 1.072, 1.108, .145, .17, brass, 'flrtbk')
    cuboid(iron, L, w-.05, w-.038, .955, .982, .072, .076, '252725', 'f')
    cuboid(iron, L, -w+.014, w-.014, .014, .132, .053, .06, tint(steel, 1.22), 'flrtb')


def awning(rec, lime, iron, light, L, finish):
    """Flat soffit for the ceiling model. Zinc weathering slopes to the street."""
    from buildings import tint
    y, half = CANOPY_Y, rec['canopy_width']/2
    metal = finish['metal']
    cuboid(lime, L, -half, half, y, y+CANOPY_T, 0, CANOPY_D, finish['canopy'], 'lrbf')
    # Sloped cap and a folded drip near the outer edge.
    top = y+CANOPY_T
    lip = top+.014
    def strip(u):
        return (L.p(u, top, 0), L.p(u, lip+.039, 0), L.p(u, lip, CANOPY_D), L.p(u, top, CANOPY_D))
    a, b = strip(-half), strip(half)
    iron.face(a, metal)
    iron.face(b[::-1], metal)
    iron.face((a[1], b[1], b[2], a[2]), tint(metal, 1.23))
    iron.face((a[3], a[2], b[2], b[3]), metal)
    cuboid(iron, L, -half, half, top-.046, top+.006, CANOPY_D-.018, CANOPY_D+.007, metal, 'lrtbf')
    # One small recessed diffuser per entrance. The four warm corners
    # identify one centre to LampField, using the Domovy entrance colour.
    cuboid(iron, L, -.17, .17, LAMP_Y+.006, y, LAMP_D-.076, LAMP_D+.076, metal, 'lrfk')
    cuboid(light, L, -.164, .164, LAMP_Y, y, LAMP_D-.07, LAMP_D+.07, 'fff3d4', 'b')
    # Cantilever braces attach to the jambs outside the head.
    for u in (-half+.019, half-.019):
        cuboid(iron, L, u-.018, u+.018, y-.48, y, 0, .046, metal, 'flrb')
        cuboid(iron, L, u-.018, u+.018, y-.040, y, .046, CANOPY_D*.82, metal, 'flrb')
        def brace(x):
            return (L.p(x, y-.442, .046), L.p(x, y-.398, .046),
                    L.p(x, y-.040, .774), L.p(x, y-.040, .832))
        a, b = brace(u-.014), brace(u+.014)
        iron.face(a, metal)
        iron.face(b[::-1], metal)
        iron.face((a[1], b[1], b[2], a[2]), tint(metal, 1.2))
        iron.face((a[0], a[3], b[3], b[0]), tint(metal, .7))


def path_mesh(rec, lime, L, finish):
    from buildings import tint
    # Cast blocks have a dark joint at the back and a pale front edge.
    # The landing and tread tops are exactly the WalkSteps rectangles.
    cuboid(lime, L, -THRESH_W/2, THRESH_W/2, -.21, 0, 0, THRESH_D, finish['stone'])
    # A coir strip at the oak door, ribbed rubber at the painted door.
    # Keep the mat entirely on the landing and below 9 mm.
    oak = rec['target'] == 'steps'
    mat = '8b6a47' if oak else '3a4544'
    cuboid(lime, L, -.354, .354, 0, .006, .164, .60, tint(mat, .68), 'tlrfk')
    cuboid(lime, L, -.327, .327, .006, .007, .19, .574, mat, 't')
    for j in range(8):
        start = .219 + j*.045
        cuboid(lime, L, -.317, .317, .007, .008, start, start+.008, tint(mat, .76), 't')
    for i, piece in enumerate(rec['path']['pieces']):
        d = float((np.array(piece['center']) - L.o) @ L.n)
        y = piece['top'] - L.y0
        low = piece['ground_low'] - .10 - L.y0
        a, b = d - piece['half_length'], d + piece['half_length']
        color = finish['stone'] if piece['kind'] == 'step' else finish['paving']
        color = tint(color, (.98, 1.035, .938, 1.01)[i % 4])
        w = PATH_HALF
        cuboid(lime, L, -w, w, low, y, a, b, tint(color, .68), 'lr')
        cuboid(lime, L, -w, w, low, y-.022, a, b, tint(color, .68), 'f')
        cuboid(lime, L, -w, w, y-.022, y, b-.026, b, tint(color, 1.07), 'tf')
        cuboid(lime, L, -w, w, y-.022, y, a, a+.009, tint(color, .62), 't')
        cuboid(lime, L, -w, w, y-.022, y, a+.009, b-.026, color, 't')
    for patch in rec['path']['apron']:
        for i in range(1, len(patch)-1):
            lime.face((patch[0], patch[i], patch[i+1]), tint(finish['stone'], .84))


def draw(rec, batches):
    from buildings import LIME
    L = Local(rec)
    lime, iron = batches[LIME], batches[IRON]
    finish = FINISH[rec['way']]
    leaf(rec, lime, iron, L, finish)
    awning(rec, lime, iron, batches[LENS], L, finish)
    path_mesh(rec, lime, L, finish)


FINISH = {
    # Rendered surround in a warm stone colour, oak-coloured leaf (house 50215594).
    50215594: {'surround': 'c9bfa8', 'frame': 'e9e5da', 'leaf': '8c6247', 'glass': '2e3638',
               'metal': '3b3f3d', 'stone': 'a9a294', 'canopy': 'd8d2c2', 'paving': '9c968a'},
    # Off-white surround, green-painted leaf (house 50215591).
    50215591: {'surround': 'e2dccd', 'frame': 'f0ede4', 'leaf': '4e765e', 'glass': '2b3335',
               'metal': '2f3331', 'stone': 'a59f92', 'canopy': 'cfc9b9', 'paving': '948f84'},
}


def meshes(data=None):
    """PD01 records in a fixed order. Reads only entries.json (no baked ground)."""
    from buildings import LIME, Batch
    data = data or json.loads(DATA.read_text(encoding='utf-8'))
    batches = defaultdict(Batch)
    for rec in data['entrances']:
        draw(rec, batches)
    out = []
    for material, name in ((LIME, 'Konvářce house entries'), (IRON, 'Konvářce house entries metal'),
                           (LENS, LAMP_NAME)):
        if batches[material].indices:
            record = batches[material].export(('houseentries', 0), material)
            record['name'] = name
            out.append(record)
    return out, batches


def walk_rows(data=None):
    """WalkSteps.csv rows (x, z, halfWidth, halfLength, yaw, height): threshold, then path."""
    data = data or json.loads(DATA.read_text(encoding='utf-8'))
    rows = []
    for rec in data['entrances']:
        n = np.array(rec['normal'])
        c = np.array(rec['door_xz']) + n*THRESH_D/2
        rows.append([*c, THRESH_W/2, THRESH_D/2, rec['yaw'], rec['sill']])
        for p in rec['path']['pieces']:
            rows.append([*piece_box(p, n), p['top']])
    return [[round(float(v), 6) for v in row] for row in rows]


def roofs(data=None):
    data = data or json.loads(DATA.read_text(encoding='utf-8'))
    rows = []
    for rec in data['entrances']:
        centre = np.array(rec['door_xz']) + np.array(rec['normal'])*(CANOPY_D/2)
        rows.append([*centre, rec['canopy_width']/2, CANOPY_D/2, rec['yaw'], rec['sill'] + CANOPY_Y])
    return rows


def obj_text(batches):
    from buildings import LIME
    lines, base = ['# HouseEntries preview, world metres (x east, y up, z north)'], 1
    for material in (LIME, IRON, LENS):
        b = batches[material]
        lines.append(f'o {material}')
        lines += [f'v {x:.4f} {y:.4f} {z:.4f}' for x, y, z in b.points]
        lines += [f'f {a+base} {b_+base} {c+base}' for a, b_, c in b.indices]
        base += len(b.points)
    return '\n'.join(lines) + '\n'


def build():
    scene = Scene()
    rows = survey(scene)
    lacking = [r for r in rows if r['seeded_doors'] == 0]
    entrances = [fit(scene, way, target) for way, target in CHOSEN.items()]
    data = {
        'note': 'Tasks 350-352. Door positions, sizes, finishes and paths are inferences from footprints, '
                'baked terrain and mapped ways, not surveys. World metres, +x east, +z north, y up.',
        'credits': 'Ways and building tags: © OpenStreetMap contributors, ODbL 1.0 (sources/osm-ways.json).',
        'survey': {'walls_public_facing': len(rows), 'walls_without_seeded_door': len(lacking),
                   'houses_with_such_walls': sorted({r['way'] for r in lacking}), 'walls': rows},
        'entrances': entrances,
    }
    recs, batches = meshes(data)
    data['cost'] = {'triangles': {r['name']: len(r['indices'])//3 for r in recs},
                    'walk_rows': len(walk_rows(data))}
    return data, obj_text(batches)


def dump(data):
    return json.dumps(data, indent=1, ensure_ascii=False) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    data, obj = build()
    text = dump(data)
    if args.check:
        stale = [p.name for p, body in ((DATA, text), (OBJ, obj))
                 if not p.exists() or p.read_text(encoding='utf-8') != body]
        if stale:
            sys.exit('Stale: ' + ', '.join(stale))
        print('entries.json and preview.obj are current')
        return
    DATA.write_text(text, encoding='utf-8')
    OBJ.write_text(obj, encoding='utf-8')
    for rec in data['entrances']:
        print(rec['way'], 'wall', rec['wall'], 'u', rec['u'], json.dumps(rec['checks']))
    print('cost', data['cost'], hashlib.sha256(text.encode()).hexdigest()[:12])


if __name__ == '__main__':
    main()
