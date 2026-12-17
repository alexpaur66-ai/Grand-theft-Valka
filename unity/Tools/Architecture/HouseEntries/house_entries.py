#!/usr/bin/env python3
"""Tasks 350-352: entrances for two isolated Na Konvářce houses.

Survey (350): every wall of every residential footprint within 40 m of the
Na Konvářce drive line (stations 2,068-2,560), outside the #209 group, the
#246 frontage and the #204 garage. A wall is *public-facing* when it is at
least 3 m long, its outward normal points within 53° of the nearest mapped
public way (street, footway, steps or path in ``sources/osm-ways.json``)
within 20 m, and no other footprint stands in the plan line. The game's own
seeded doors (``buildings.Building.bays``) are counted on each wall.

Fit (351): on the chosen wall of each chosen house, the door goes where the
generated facade has no printed opening (the ``FacadeBays`` quads the bake
draws), nearest the mapped public way, at least 0.35 m from both corners.
The threshold is set from the baked ground; the path runs from the door
straight to the mapped way and follows the baked terrain, with steps where
the grade exceeds ``MAX_RAMP``.

Build (352): local-space door assembly (surround with reveals, frame,
panelled leaf with a top light, threshold, canopy on brackets, letter plate,
handle) and path slabs, as two PD01 batches on existing materials
(``FacadeLime``, ``Ironwork``). ``meshes()`` and ``walk_rows()`` are the
hooks for ``Smichov/Konvarce/layer.py`` and ``Smichov/SouthGardens/build.py``
(see INTEGRATION.md).

    python3 -I house_entries.py            # rewrite entries.json and preview.obj
    python3 -I house_entries.py --check    # fail if either is stale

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
# On 50215594's north wall the generated windows leave no gap for a 1.22 m
# door assembly (widest gap 0.97 m), so the door takes the place of window bay 1.
# Fixed here so the fit is the same before and after the buildings.py recipe
# (INTEGRATION.md) removes that window.
REPLACE_BAY = {50215594: 1}

# Door assembly (metres). Original design values, not measurements.
CLEAR_W, CLEAR_H = .90, 2.05          # clear opening
JAMB, HEAD, SURROUND_D = .16, .20, .14  # surround width, head height, projection
FRAME_W, FRAME_D = .06, .07
LEAF_SET = .035                       # leaf face in front of the wall plane
CANOPY_W, CANOPY_D, CANOPY_T = 1.50, .95, .07
CANOPY_GAP = .10                      # above the surround head
THRESH_W, THRESH_D, THRESH_T = 1.25, .40, .05
CORNER_CLEAR = .35
PATH_HALF = .50                       # 1.00 m path, 1.8 x the 0.56 m player
SLAB = 1.20                           # path slab length
MAX_RAMP = .10                        # steeper ground gets steps
RISER, TREAD = .16, .32
PATH_LIFT = .03                       # slab top above the highest ground under it
BURIED = .005

IRON = 'Ironwork'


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
    record, shape = scene.world.city.parcels[index]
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
            best = (k, face, o, t, n, pub)
    k, face, o, t, n, pub = best
    ops = openings_on(quads, o, t, n, face.length)
    half = CLEAR_W/2 + JAMB
    target_u = float((np.array(pub['point']) - o) @ t)
    # Candidate centres every 5 cm; keep those clear of every printed opening
    # and the corners, then take the one nearest the mapped way's foot point.
    free = []
    for u in np.arange(CORNER_CLEAR + half, face.length - CORNER_CLEAR - half + 1e-9, .05):
        if all(u + half <= a - .05 or u - half >= b + .05 for a, b, *_ in ops):
            free.append(float(u))
    replaced = None
    if way in REPLACE_BAY:
        bay = next(b for b in house.bays(face, grade, direction, house.base, house.eaves)
                   if b.index == REPLACE_BAY[way])
        u = float(bay.center)
        hit = [op for op in ops if op[0] <= u <= op[1] and op[2] < house.base + 2.35]
        # Same record before and after the recipe removes the printed window.
        replaced = {'bay_index': bay.index, 'bay_center': r3(bay.center), 'wall_key': [r3(face.x), r3(face.z)]}
        ops = [op for op in ops if op not in hit]
    elif free:
        u = min(free, key=lambda c: (abs(c - target_u), c))
    else:
        # No gap wide enough: the door takes the place of the ground-floor
        # window nearest the mapped way (needs the recipe in INTEGRATION.md).
        windows = [op for op in ops if op[1] - op[0] >= 2*half - .2 and op[2] < house.base + 2.35
                   and op[0] >= CORNER_CLEAR - .3 and op[1] <= face.length - CORNER_CLEAR + .3]
        replaced = min(windows, key=lambda op: (abs((op[0]+op[1])/2 - target_u), op[0]))
        u = (replaced[0] + replaced[1])/2
        bays = list(house.bays(face, grade, direction, house.base, house.eaves))
        bay = min(bays, key=lambda b: abs(b.center - u))
        replaced = {'opening': list(replaced), 'bay_index': bay.index, 'bay_center': r3(bay.center),
                    'wall_key': [r3(face.x), r3(face.z)]}
        ops = [op for op in ops if list(op) != replaced['opening']]
    door = o + t*u
    # Canopy: as wide as CANOPY_W, narrowed to stay 5 cm clear of any printed
    # opening at its height, never below the surround plus 5 cm each side.
    cy = max(house.base, float(scene.terrain(*(door + n*.15))[0])) + .02 + CLEAR_H + HEAD + CANOPY_GAP
    canopy_w = CANOPY_W
    for a, b, y0, y1 in ops:
        if y0 <= cy + CANOPY_T and y1 >= cy - .02:
            gap = min(abs(a - u), abs(b - u)) if not (a <= u <= b) else 0.0
            canopy_w = min(canopy_w, 2*(gap - .055))
    canopy_w = max(canopy_w, 2*(CLEAR_W/2 + JAMB + .05))
    ground_wall = float(scene.terrain(*(door + n*.15))[0])
    ground_1m = float(scene.terrain(*(door + n*1.0))[0])
    sill = max(house.base, ground_wall) + .02
    path = route(scene, index, door, n, pub, sill)
    rec = {
        'way': way, 'id': record['id'], 'wall': k, 'target': target,
        'wall_length': r3(face.length), 'wall_origin': [r3(o[0]), r3(o[1])],
        'tangent': [r3(t[0]), r3(t[1])], 'normal': [r3(n[0]), r3(n[1])],
        'u': r3(u), 'door_xz': [r3(door[0]), r3(door[1])], 'yaw': r3(math.degrees(math.atan2(n[0], n[1]))),
        'house_base': r3(house.base), 'house_eaves': r3(house.eaves),
        'sill': r3(sill), 'canopy_width': r3(canopy_w), 'ground_at_wall': r3(ground_wall), 'ground_1m': r3(ground_1m),
        'public_way': pub, 'printed_openings': [list(x) for x in ops], 'replaces_window': replaced,
        'path': path,
    }
    rec['checks'] = checks(scene, index, rec, ops)
    return rec


def route(scene, own, door, n, pub, sill):
    """Slabs and steps from the threshold to the game's paved surface on the
    way to the mapped public way's foot point. Every top sits PATH_LIFT above
    the highest baked ground under it; ground steeper than MAX_RAMP gets
    TREAD-long steps that follow it."""
    start = door + n*(THRESH_D + .05)
    end = np.array(pub['point'], float)
    v = end - start
    d = v / np.hypot(*v)
    # End where the game's own paved or road surface begins (it already runs
    # to the mapped way), or 0.5 m short of a footway / 3 m short of a street
    # centre line if no paving is met first.
    stop = 3.0 if pub['highway'] in ('residential', 'tertiary') else .5
    length = float(np.hypot(*v)) - stop
    probe = np.arange(.3, length, .05)
    kinds = scene.kind(start[0] + d[0]*probe, start[1] + d[1]*probe)
    paved = np.flatnonzero(np.isin(kinds, (0, 1, 2)))
    if len(paved):
        length = float(probe[paved[0]])

    def ground(s0, s1):
        xs = np.linspace(s0, s1, 5)[:, None]
        side = np.array([-1, 0, 1])[None, :]*PATH_HALF
        x = start[0] + d[0]*xs - d[1]*side
        z = start[1] + d[1]*xs + d[0]*side
        g = scene.terrain(x.ravel(), z.ravel())
        return float(g.max()), float(g.min())

    pieces, s = [], 0.0
    while s < length - 1e-6:
        step = min(SLAB, length - s)
        a, b = (float(scene.terrain(*(start + d*q))[0]) for q in (s, s + step))
        kind = 'slab'
        if abs(a - b) > MAX_RAMP*step:
            step, kind = min(TREAD, length - s), 'step'
        hi, lo = ground(s, s + step)
        c = start + d*(s + step/2)
        pieces.append({'kind': kind, 'center': [r3(c[0]), r3(c[1])], 'half_length': r3(step/2),
                       'top': r3(hi + PATH_LIFT), 'ground_low': r3(lo)})
        s += step
    # A last sliver under 0.12 m is folded into the piece before it.
    if len(pieces) > 1 and pieces[-1]['half_length'] < .06:
        last = pieces.pop()
        prev = pieces[-1]
        grow = last['half_length']
        c = np.array(prev['center']) + d*grow
        prev['center'] = [r3(c[0]), r3(c[1])]
        prev['half_length'] = r3(prev['half_length'] + grow)
    return {'from': [r3(start[0]), r3(start[1])], 'to': [r3((start + d*length)[0]), r3((start + d*length)[1])],
            'length': r3(length), 'direction': [r3(d[0]), r3(d[1])], 'pieces': pieces}


def piece_box(piece, d):
    c = np.array(piece['center'])
    return [float(c[0]), float(c[1]), PATH_HALF, piece['half_length'], math.degrees(math.atan2(d[0], d[1]))]


def checks(scene, own, rec, ops):
    H = scene.H
    t, n = np.array(rec['tangent']), np.array(rec['normal'])
    door = np.array(rec['door_xz'])
    u = rec['u']
    half = CLEAR_W/2 + JAMB
    overlap = sum(max(0.0, min(u + half, b) - max(u - half, a)) for a, b, *_ in ops)
    canopy_half = rec['canopy_width']/2
    canopy_y = rec['sill'] + CLEAR_H + HEAD + CANOPY_GAP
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
    buried = []
    for p in pieces:
        box = piece_box(p, d)
        g = H.terrain_under(scene.world, {'box': box}) if hasattr(H, 'terrain_under') else None
        hi = float(np.max(g)) if g is not None else None
        if hi is not None:
            buried.append(r3(p['top'] - hi))
    polys = H.box_polygons(np.array([piece_box(p, d) for p in pieces])) if pieces else []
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
        'path_top_minus_highest_ground_min_m': min(buried) if buried else None,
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


def draw(rec, batches):
    from buildings import LIME, tint
    lime, iron = batches[LIME], batches[IRON]
    L = Local(rec)
    finish = FINISH[rec['way']]
    hw = CLEAR_W/2
    top = CLEAR_H
    # Surround: jambs and head project SURROUND_D; their inner faces are the reveals.
    cuboid(lime, L, -hw - JAMB, -hw, -.02, top, 0, SURROUND_D, finish['surround'])
    cuboid(lime, L, hw, hw + JAMB, -.02, top, 0, SURROUND_D, finish['surround'])
    cuboid(lime, L, -hw - JAMB - .03, hw + JAMB + .03, top, top + HEAD, 0, SURROUND_D + .02, finish['surround'],
           'lrtbf')
    # Key stone / drip on the head.
    cuboid(lime, L, -.09, .09, top + .02, top + HEAD + .01, SURROUND_D + .02, SURROUND_D + .045,
           tint(finish['surround'], .9))
    # Frame inside the reveal.
    fr = finish['frame']
    cuboid(lime, L, -hw, -hw + FRAME_W, 0, top, LEAF_SET - .01, LEAF_SET + FRAME_D - .01, fr)
    cuboid(lime, L, hw - FRAME_W, hw, 0, top, LEAF_SET - .01, LEAF_SET + FRAME_D - .01, fr)
    cuboid(lime, L, -hw, hw, top - FRAME_W, top, LEAF_SET - .01, LEAF_SET + FRAME_D - .01, fr, 'lrtbf')
    transom = top - FRAME_W - .42
    cuboid(lime, L, -hw + FRAME_W, hw - FRAME_W, transom - .05, transom, LEAF_SET - .01,
           LEAF_SET + FRAME_D - .02, fr)
    # Top light (dark glazing tint) and the panelled leaf.
    lw = hw - FRAME_W
    cuboid(lime, L, -lw, lw, transom, top - FRAME_W, 0, LEAF_SET + .005, finish['glass'], 'f')
    cuboid(lime, L, -lw, lw, .02, transom - .05, 0, LEAF_SET + .02, finish['leaf'])
    for y0, y1 in ((.18, .82), (1.0, transom - .2)):
        for u0, u1 in ((-lw + .09, -.04), (.04, lw - .09)):
            cuboid(lime, L, u0, u1, y0, y1, LEAF_SET + .02, LEAF_SET + .035, tint(finish['leaf'], 1.08), 'flrtb')
    # Metal: letter plate, handle and kick plate.
    cuboid(iron, L, -.15, .15, .90, .96, LEAF_SET + .035, LEAF_SET + .047, finish['metal'], 'flrtb')
    cuboid(iron, L, lw - .16, lw - .12, .98, 1.16, LEAF_SET + .035, LEAF_SET + .09, finish['metal'])
    cuboid(iron, L, -lw + .02, lw - .02, .02, .17, LEAF_SET + .02, LEAF_SET + .026, tint(finish['metal'], .9), 'f')
    # Threshold: one stone slab with a nosing, flush with the sill.
    cuboid(lime, L, -THRESH_W/2, THRESH_W/2, -THRESH_T - .10, 0, 0, THRESH_D, finish['stone'])
    # Canopy: a shallow slab on two flat-bar brackets, falling 2 deg outward.
    cy = CLEAR_H + HEAD + CANOPY_GAP
    cw = rec['canopy_width']
    fall = math.tan(math.radians(2))*CANOPY_D
    cuboid(lime, L, -cw/2, cw/2, cy, cy + CANOPY_T, 0, CANOPY_D, finish['canopy'], 'lrtbf')
    cuboid(iron, L, -cw/2 + .03, cw/2 - .03, cy + CANOPY_T, cy + CANOPY_T + .012 - fall*.2, .02,
           CANOPY_D + .02, tint(finish['metal'], .85), 'ft')
    for su in (-cw/2 + .12, cw/2 - .16):
        cuboid(iron, L, su, su + .04, cy - .55, cy, 0, .06, finish['metal'])
        cuboid(iron, L, su, su + .04, cy - .05, cy, .06, CANOPY_D*.8, finish['metal'], 'flrb')
    # Path: slabs as pavers, steps as stone blocks down to the ground.
    d = np.array(rec['path']['direction'])
    for p in rec['path']['pieces']:
        c = np.array(p['center'])
        rel_u = float((c - L.o) @ L.t)
        rel_d = float((c - L.o) @ L.n)
        y = p['top'] - L.y0
        low = (p['ground_low'] - L.y0) - .10
        # pieces run along d, which is close to n; build them in door space.
        along = float(d @ L.n)
        if along < .7:
            raise ValueError('Path leaves the wall at more than 45 degrees; build it in its own frame')
        hl = p['half_length']
        color = finish['stone'] if p['kind'] == 'step' else finish['paving']
        cuboid(lime, L, rel_u - PATH_HALF, rel_u + PATH_HALF, min(low, y - .12), y,
               rel_d - hl, rel_d + hl, color)


FINISH = {
    # Rendered surround in a warm stone colour, oak-coloured leaf (house 50215594).
    50215594: {'surround': 'c9bfa8', 'frame': 'e9e5da', 'leaf': '6f4e36', 'glass': '2e3638',
               'metal': '3b3f3d', 'stone': 'a9a294', 'canopy': 'd8d2c2', 'paving': '9c968a'},
    # Off-white surround, green-painted leaf (house 50215591).
    50215591: {'surround': 'e2dccd', 'frame': 'f0ede4', 'leaf': '3f5a48', 'glass': '2b3335',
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
    for material, name in ((LIME, 'Konvářce house entries'), (IRON, 'Konvářce house entries metal')):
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
        rows.append([r3(c[0]), r3(c[1]), r3(THRESH_W/2), r3(THRESH_D/2), rec['yaw'], rec['sill']])
        d = rec['path']['direction']
        for p in rec['path']['pieces']:
            box = piece_box(p, d)
            rows.append([r3(box[0]), r3(box[1]), r3(box[2]), r3(box[3]), r3(box[4]), p['top']])
    return rows


def obj_text(batches):
    from buildings import LIME
    lines, base = ['# HouseEntries preview, world metres (x east, y up, z north)'], 1
    for material in (LIME, IRON):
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
