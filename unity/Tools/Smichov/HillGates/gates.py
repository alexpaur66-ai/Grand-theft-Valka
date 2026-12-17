#!/usr/bin/env python3
"""Tasks 290-292: one gated frontage on Na Konvářce, just above the #209 homes.

© OpenStreetMap contributors via Protomaps, ODbL 1.0 (footprints, paths and
land cover). Ground fitted from ČÚZK DMR 5G, CC BY 4.0. See README.md.

The garden gate opens inward beside the mapped footway (OSM way 743436344).
The wall, clipped hedges and ironwork are inferred artwork. No barrier ways
were present in the 2026-12-17 OSM extract (see sources.json). The bake reads
the installed ground. street.py installs the contacts and Konvarce/layer.py
writes the two visible batches, planted strips and the nine low camera caps.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402
from shapely.ops import substring  # noqa: E402

import foliage  # noqa: E402
from Konvarce import layer as K  # noqa: E402
from HillGates import garden  # noqa: E402
from buildings import Batch, LIME, Wall, tint  # noqa: E402
from geometry import write_pack  # noqa: E402

OUT = HERE / 'cluster.json'
PLAN = HERE / 'plan.png'
ELEVATION = HERE / 'elevation.png'

# Window on the left of the climb. Task 35 gap rank 4 runs 2,365-2,391 m.
# The start keeps 2.8 m of station from the #233 hatchback pick at
# 2,363.67 m (its kerb door clears by 0.487 m in #233's own check).
WINDOW = (2364.0, 2394.0)
START = 2366.5
FOOTWAY = 743436344          # OSM highway=footway leaving the street at 2,378 m
# Node positions of way 743436344 (v1, 2019-11-08) in the district frame, road end last.
FOOTWAY_XZ = ((-39.6386, -1924.306), (-44.4868, -1923.6052), (-49.4282, -1923.1269))

WALL_H = .56          # rubble height above the highest ground under a length
HALF = .18            # wall half thickness
STEP = 2.4            # target length of one level wall length
PIER = .23            # pier half size
PIER_H = 1.02         # pier top above its highest ground (before cap)
LEAF = .98            # gate leaf width
LEAF_H = .92          # gate leaf height above the path
HEDGE_BACK = .32      # hedge face behind the wall centre line
HEDGE_W = .62
HEDGE_H = 1.0

STONE = 'a2977f'
COPING = 'c4bcaa'
IRON = '33352f'
HEDGE = 'c9dcb9'
AGE = .7              # weathering, 0 fresh .. 1 old (design choice)
SEED = 'hillgates-290'


def neighbours(walls):
    """Ignore only our own last bake. Keep earlier Konvářce walls in the test."""
    if not OUT.exists():
        return walls
    rows = json.loads(OUT.read_text(encoding='utf-8'))['solid']
    own = {r.tobytes() for r in np.asarray(rows, '<f4')}
    keep = []
    for wall in walls:
        key = wall.tobytes()
        if key in own:
            own.remove(key)
        else:
            keep.append(wall)
    if own and len(own) != len(rows):
        raise ValueError('Partial HillGates installation in Ground.bytes')
    return np.asarray(keep, '<f4').reshape(-1, 5)


class Context(K.Context):
    """Konvarce's context with this one window."""

    def __init__(self):
        super().__init__(window_override=[('left', 'gates', *WINDOW)], keep=neighbours)
        line = substring(self.route, *WINDOW)
        zone = line.buffer(K.BAND, single_sided=True)
        grass = self.layers['grass'].buffer(-.405, quad_segs=3)
        self.free_area = (grass.intersection(zone).intersection(self.residential.buffer(.5))
                          .difference(self.buildings.buffer(K.HOUSE_GAP, quad_segs=3))
                          .difference(self.obstacles.buffer(K.OBSTACLE_GAP, quad_segs=3))
                          .difference(self.closed).difference(self.sight)
                          .difference(self.approaches.buffer(K.APPROACH_GAP, quad_segs=3)))
        self.window = WINDOW
        self.zone = zone


def edge_pieces(ctx):
    edge = ctx.paved.buffer(K.EDGE, quad_segs=3, join_style='mitre', mitre_limit=1.5).boundary
    out = []
    for piece in sh.get_parts(edge.intersection(ctx.free_area)):
        if piece.geom_type == 'LineString' and piece.length > 2:
            out.append(piece)
    return sorted(out, key=lambda p: ctx.route.project(sh.Point(p.coords[0])))


def station(ctx, p):
    return ctx.route.project(sh.Point(p))


def oriented_to_travel(ctx, a, b):
    return (a, b) if station(ctx, a) < station(ctx, b) else (b, a)


def lichen(face, rng, left, right, y, depth, n):
    """Small irregular moss dabs on the coping top (weathering)."""
    for _ in range(n):
        u = rng.uniform(left+.05, right-.2)
        w = rng.uniform(.06, .17)
        d = rng.uniform(-depth+.03, depth-.1)
        e = rng.uniform(.04, .08)
        c = K.aged(K.MOSS, .3, rng)
        face.lime.face((face.at(u, y+.003, d+.2*e), face.at(u+.74*w, y+.003, d),
                        face.at(u+w, y+.003, d+.71*e), face.at(u+.29*w, y+.003, d+e)), c)


def capped(face, left, right, low, high, front, back, color, foot=None):
    """Add an upward lid and downward soffit on exposed overhangs and iron."""
    K.block(face, left, right, low, high, front, back, color, foot=foot, top=False)
    corners = ((left, back), (right, back), (right, front), (left, front))
    face.lime.face([face.at(u, high, d) for u, d in corners], tint(color, 1.06))
    face.lime.face([face.at(u, low, d) for u, d in reversed(corners)], tint(color, .67))


def wall_lengths(ctx, face, u0, u1, out, rng):
    """Level rubble lengths stepping up the grade, each closed and capped."""
    n = max(1, round((u1-u0)/STEP))
    posts = np.linspace(u0, u1, n+1)
    tops = []
    for a, b in zip(posts, posts[1:]):
        us = np.linspace(a, b, 5)
        g = np.concatenate([K.ground_line(ctx, face, us, d) for d in (-HALF-.04, 0, HALF+.04)])
        low, top = float(g.min())-.12, float(g.max())+WALL_H
        # Butt the steps together. Overlapping front faces would shimmer.
        left = a
        body = tint(K.aged(STONE, AGE*.5, rng), .81)
        K.block(face, left, b, low, top, HALF, -HALF, body, foot=tint(K.aged(STONE, AGE, rng), .58),
                top=False)
        # Random rubble on the street face: courses of varied stones.
        y = top-.06
        for row in range(4):
            h = (WALL_H-.08)/4*rng.uniform(.85, 1.12)
            lo = max(y-h, float(g.max())-.06)
            if lo >= y-.04:
                break
            u = left + (0 if row % 2 == 0 else rng.uniform(.08, .22))
            while u < b-.05:
                v = min(b, u+rng.uniform(.18, .46))
                c = K.aged(STONE, AGE*(1.2-.25*row), rng)
                face.panel(u+.012, v-.012, lo+.012, y-.012, HALF+.012, c, bottom=tint(c, .84))
                u = v
            y = lo
        cap = K.aged(COPING, AGE*.6, rng)
        capped(face, left-.02, b+.02, top, top+.07, HALF+.04, -HALF-.04, cap, foot=tint(cap, .72))
        lichen(face, rng, left, b, top+.07, HALF+.04, 2)
        tops.append(top+.073)  # Include the lichen above the coping.
        out.append(K.box(face, left-.02, b+.02, -HALF-.05, HALF+.05))
    return tops


def pier(ctx, face, u, out, rng, rust=False):
    g = np.concatenate([K.ground_line(ctx, face, (u-PIER, u+PIER), d) for d in (-PIER, PIER)])
    low, top = float(g.min())-.12, float(g.max())+PIER_H
    c = K.aged(STONE, AGE*.6, rng)
    K.block(face, u-PIER, u+PIER, low, top, PIER, -PIER, c, foot=tint(c, .55), top=False)
    # Damp plinth and a band under the projecting coping, inside the cap box.
    capped(face, u-PIER-.025, u+PIER+.025, low, top-.88,
           PIER+.025, -PIER-.025, tint(c, .83), foot=tint(c, .46))
    capped(face, u-PIER-.016, u+PIER+.016, top-.06, top,
           PIER+.016, -PIER-.016, tint(c, .9))
    cap = K.aged(COPING, AGE*.5, rng)
    capped(face, u-PIER-.04, u+PIER+.04, top, top+.08, PIER+.04, -PIER-.04, cap, foot=tint(cap, .75))
    capped(face, u-PIER+.05, u+PIER-.05, top+.08, top+.17, PIER-.05, -PIER+.05, tint(cap, .93))
    lichen(face, rng, u-PIER, u+PIER, top+.08, PIER+.04, 1)
    if rust:
        # Rust run-off below the hinge on the path-facing side.
        s = u+PIER+.001
        c0, c1 = tint('7a4a2c', .95), K.aged(STONE, AGE*.6, rng)
        face.lime.face((face.at(s, top-.45, -.182), face.at(s, top-.26, -.182),
                        face.at(s, top-.26, -.224), face.at(s, top-.45, -.224)), c1,
                       corners=(c1, c0, c0, c1))
    out.append(K.box(face, u-PIER-.04, u+PIER+.04, -PIER-.04, PIER+.04))
    return top+.17


def bar(face, u0, u1, y0, y1, d0, d1, color):
    """Close both ends for the exposed crown, rail undersides and hinge pins."""
    capped(face, u0, u1, y0, y1, d1, d0, color, foot=tint(color, .8))


def gate_leaf(face, u0, u1, y, out, rng):
    """Original flat-bar pedestrian gate on a leaf face from u0 (latch) to u1 (hinge)."""
    d0, d1 = -.02, .02
    iron = [tint(IRON, rng.uniform(.9, 1.1)) for _ in range(16)]
    top = y+LEAF_H
    bar(face, u0, u0+.04, y+.08, top, d0, d1, iron[0])          # latch stile
    bar(face, u1-.04, u1, y+.08, top, d0, d1, iron[1])          # hinge stile
    for k, h in enumerate((y+.08, y+.5, top-.04)):
        bar(face, u0+.04, u1-.04, h, h+.04, d0, d1, iron[2+k])
    n = 7
    for k in range(n):
        u = u0+.04+(k+.5)*(u1-u0-.08)/n
        rise = .06*math.sin(math.pi*(k+.5)/n)                      # gentle crown
        bar(face, u-.008, u+.008, y+.12, top+rise, d0+.005, d1-.005, iron[5+k])
    bar(face, u0+.04, u0+.13, y+.47, y+.57, d0-.012, d1+.012, tint('6b4631', .9))  # latch box
    # Worn brass grip on the latch. Two strap hinges bridge the centimetre
    # between the open leaf and the stone pier, tying into both stile and jamb.
    bar(face, u0+.08, u0+.19, y+.53, y+.55, -.039, -.018, 'a58b57')
    for h in (y+.18, y+.76):
        bar(face, u1-.09, u1, h-.027, h+.027, .016, .039, iron[12])
        bar(face, u1-.028, u1+.008, h-.049, h+.049, .007, .038, '604534')
    out.append(K.box(face, u0-.01, u1+.01, d0-.02, d1+.02))


def fits(ctx, row):
    """A solid on free lawn that keeps a walking passage to installed solids."""
    return bool(ctx.free_area.buffer(.05).covers(K.rectangles([row])[0])) and K.passable(ctx, row)


def layout(ctx):
    pieces = edge_pieces(ctx)
    run = next(p for p in pieces if min(station(ctx, p.coords[0]), station(ctx, p.coords[-1]))
               < START < max(station(ctx, p.coords[0]), station(ctx, p.coords[-1])))
    a, b = oriented_to_travel(ctx, run.coords[0], run.coords[-1])
    base = Wall(a, b, defaultdict(Batch))
    u_start = base.length - (station(ctx, b) - START)
    # Corner pier at the footway mouth: as near the path as fits.
    corner = base.length - PIER - .1
    while not fits(ctx, K.box(base, corner-PIER-.04, corner+PIER+.04, -PIER-.04, PIER+.04)):
        corner -= .05
        if corner < u_start + 6:
            raise ValueError('No corner pier fits at the footway mouth')
    # The paving edge that turns into the footway on its uphill (north) side.
    ret = next((p for p in pieces if p is not run and abs(station(ctx, p.coords[0]) - station(ctx, b)) < 1.5
                or p is not run and abs(station(ctx, p.coords[-1]) - station(ctx, b)) < 1.5), None)
    if ret is not None:
        ra, rb = ret.coords[0], ret.coords[-1]
        if math.dist(ra, b) > math.dist(rb, b):
            ra, rb = rb, ra
        ret = (ra, rb)
    return dict(a=a, b=b, u_start=u_start, corner=corner, ret=ret)


def build(ctx=None):
    ctx = ctx or Context()
    plan = layout(ctx)
    rng = random.Random(SEED)
    batches = defaultdict(Batch)
    face = Wall(plan['a'], plan['b'], batches)
    solid, dropped = [], []
    u0, corner = plan['u_start'], plan['corner']
    gate = u0 + .45*(corner-u0)
    p1, p2 = gate - LEAF/2 - .06 - PIER, gate + LEAF/2 + .06 + PIER
    tops = []
    for left, right in ((u0, p1-PIER), (p2+PIER, corner-PIER)):
        tops += wall_lengths(ctx, face, left, right, solid, rng)
    pier_tops = [pier(ctx, face, p1, solid, rng, rust=True), pier(ctx, face, p2, solid, rng),
                 pier(ctx, face, corner, solid, rng)]
    # Leaf hinged on the first pier, standing open into the garden.
    hinge = face.xz(p1+PIER+.03, -HALF-.03)
    inward = face.xz(p1+PIER+.03, -HALF-.03-LEAF)
    leaf = Wall(inward, hinge, batches)
    y_path = float(K.ground_line(ctx, face, (gate,), -HALF-.3)[0])
    # On a bank the lawn can rise across the swing: hang the leaf so its
    # bottom rail (0.08 m up) clears the highest swing ground by 0.02 m.
    hx, hz = hinge
    swing = [(hx+r*math.cos(t), hz+r*math.sin(t)) for r in (.3, .6, LEAF)
             for t in np.linspace(math.atan2(*(np.subtract(face.xz(p1+PIER+.03+LEAF, -HALF-.03), (hx, hz))[::-1])),
                                  math.atan2(*(np.subtract(inward, (hx, hz))[::-1])), 9)]
    y_path = max(y_path, float(np.max(ctx.ground(swing))) - .06)
    leaf_first = len(face.lime.points)
    gate_leaf(leaf, 0, LEAF, y_path, solid, rng)
    camera_tops = [*tops, *pier_tops, y_path+LEAF_H+.06]
    # Low return wall along the footway's uphill edge.
    ret_len = 0.
    if plan['ret'] is not None:
        rface = Wall(*plan['ret'], batches)
        r0, r1 = PIER+.3, min(2.2, rface.length-.2)
        while r1 - r0 > .8 and not fits(ctx, K.box(rface, r0-.02, r1+.02, -HALF-.05, HALF+.05)):
            r1 -= .05
        if r1 - r0 > .8:
            extra = wall_lengths(ctx, rface, r0, r1, solid, rng)
            tops.extend(extra)
            camera_tops.extend(extra)
            ret_len = r1 - r0
    for row in list(solid):
        if not fits(ctx, row):
            dropped.append(row)
    # Hedge behind the wall in two parts, leaving the gate and leaf swing open.
    plants = foliage.Mesh(0, 'LeafCanopy')
    plants.info['name'] = 'HillGates hedge'
    soft = []
    for left, right in ((u0+.25, p1-PIER-.3), (p2+PIER+.3, corner-PIER-.25)):
        hedge_face = Wall(face.xz(left, -HEDGE_BACK), face.xz(right, -HEDGE_BACK), batches)
        if hedge_face.length > 1.2:
            hedge_run(ctx, hedge_face, soft, plants, f'{left:.2f}')
    slab_first = len(face.lime.points)
    gate_cost = len(face.lime.indices) + len(plants.indices)//3
    plots = garden.fit(ctx, face, gate, plants)
    soft.extend(('bed', shape) for shape in plots['beds'])
    record = batches[LIME].export(('hillgates', 0), LIME)
    record['name'] = 'Konvářce gated frontage'
    meshes = [record]
    if soft:
        meshes.append(plants.checked())
    return ctx, dict(garden=plots, gate_cost=gate_cost, plan=plan, solid=solid, dropped=dropped, soft=soft, meshes=meshes,
                     wall_tops=tops, pier_tops=pier_tops, camera_tops=camera_tops, gate=gate, piers=(p1, p2, corner),
                     face=face, leaf_first=leaf_first, slab_first=slab_first, y_path=y_path, ret_len=ret_len, hinge=hinge)


def hedge_run(ctx, face, soft, plants, key):
    """Close-set sprays behind the masonry, rooted on the same PG01 as the gate."""
    left, right = .05, face.length-.05
    shape = sh.Polygon([face.xz(left-.03, .03), face.xz(right+.03, .03),
                        face.xz(right+.03, -HEDGE_W-.03), face.xz(left-.03, -HEDGE_W-.03)])
    if not ctx.free_area.covers(shape):
        return False
    soft.append(('hedge', shape))
    rng = random.Random(f'{SEED} hedge {key}')
    count = max(3, round((right-left)/.2))
    spacing = (right-left)/count
    for i in range(count):
        u = left+(i+.5+rng.uniform(-.17, .17))*spacing
        d = -HEDGE_W*rng.uniform(.41, .59)
        room = sh.Point(face.xz(u, d)).distance(shape.boundary)-.014
        peak = HEDGE_H*rng.uniform(.85, 1.0)
        for k in range(4):
            angle = (k+.2)*math.pi/4+rng.uniform(-.23, .23)
            colour = tint(HEDGE, rng.uniform(.87, 1.07))
            tile = 12 if k % 3 else 4+i % 2
            K.planting_spray(plants, ctx.ground, face, u, d, tile, angle,
                             peak*rng.uniform(.85, 1.), room*rng.uniform(1.23, 1.39), .105*room, colour)
    return True


# --------------------------------------------------------------------------
# Checks


def neighbours_on_climb():
    """Use the actual parked hatch, downhill porch and house-row camera."""
    tools = SMICHOV.parent
    cars = json.loads((tools/'MotorPool/HillParking/report.json').read_text(encoding='utf-8'))
    hatch = max(cars['picks'], key=lambda pick: pick['station'])
    entries = json.loads((SMICHOV/'HillHomes/layer.json').read_text(encoding='utf-8'))
    porch = next(d for d in entries['doors'] if d['way'] == 50215380 and d['door'] == 1)
    with (tools/'PhotoWalk/HillStops/views.csv').open(encoding='utf-8') as f:
        camera = next(row for row in csv.DictReader(f) if row['id'] == 'konvarce-house-row')
    sight = sh.LineString([(float(camera[k+'_x']), float(camera[k+'_z'])) for k in ('eye', 'target')])
    return hatch, sh.Point(porch['door_x'], porch['door_z']), sight


def visible_from_drive(ctx, points, s0=2300, s1=2366, step=2.0):
    """Plan sight from the drive line (uphill) to points 0.3 m in front of the wall."""
    blocks = ctx.buildings
    seen = 0
    total = 0
    for s in np.arange(s0, s1+.01, step):
        eye = ctx.route.interpolate(float(s))
        for p in points:
            if eye.distance(sh.Point(p)) > 45:
                continue
            total += 1
            if not sh.LineString((eye, p)).intersects(blocks):
                seen += 1
    return seen, total


def checks(ctx, out):
    face = out['face']
    solids = K.rectangles(out['solid'])
    union = sh.union_all(solids)
    soft = sh.union_all([s for _, s in out['soft']]) if out['soft'] else sh.Polygon()
    p1, p2, corner = out['piers']
    # Gate: clear width between the two piers, less the open leaf at the hinge.
    a = K.rectangles([K.box(face, p1-PIER-.04, p1+PIER+.04, -PIER-.04, PIER+.04)])[0]
    b = K.rectangles([K.box(face, p2-PIER-.04, p2+PIER+.04, -PIER-.04, PIER+.04)])[0]
    leaf = K.rectangles([out['solid'][[abs(r[2]-.04) < 1e-4 for r in out['solid']].index(True)]])[0]
    gate_clear = min(float(a.distance(b)), float(leaf.distance(b)))
    # A 0.56 m walker from the pavement through the gate to the lawn behind it.
    walk = sh.LineString((face.xz(out['gate'], HALF+1.0), face.xz(out['gate']+.15, -HALF-1.6)))
    through_gate = float(walk.distance(union.union(soft)))
    # Ground under the leaf's swing (closed across the opening to open inward).
    hx, hz = out['hinge']
    swing = [(hx+r*math.cos(t), hz+r*math.sin(t)) for r in (.3, .6, LEAF)
             for t in np.linspace(math.atan2(*(np.subtract(face.xz(p1+PIER+.03+LEAF, -HALF-.03), (hx, hz))[::-1])),
                                  math.atan2(*(np.subtract(face.xz(p1+PIER+.03, -HALF-.03-LEAF), (hx, hz))[::-1])), 9)]
    swing_rise = float(np.max(ctx.ground(swing))) - out['y_path']
    footway = sh.LineString(FOOTWAY_XZ)
    path_paving = ctx.paved.intersection(footway.buffer(4)).difference(ctx.route.buffer(7))
    stations = [station(ctx, p) for r in solids for p in sh.get_coordinates(r)]
    hard_gap = min(float(r.distance(ctx.hard)) for r in solids)
    front = [face.xz(u, HALF+.3) for u in np.linspace(out['plan']['u_start'], corner, 8)]
    seen, total = visible_from_drive(ctx, front)
    hatch, porch, sight = neighbours_on_climb()
    parked = K.rectangles([hatch['fleet_box']])[0]
    view_hit = sight.intersects(union.union(soft))
    tri = sum(len(m['indices'])//3 for m in out['meshes'])
    tops = out['wall_tops']
    beds = sh.union_all(out['garden']['beds'])
    route = sh.LineString(out['garden']['route'])
    report = {
        'window_m': list(WINDOW),
        'stations_m': [round(min(stations), 2), round(max(stations), 2)],
        'gate_station_m': round(station(ctx, face.xz(out['gate'])), 2),
        'triangles': {m['name']: len(m['indices'])//3 for m in out['meshes']},
        'triangles_total': tri,
        'solid_boxes': len(out['solid']),
        'dropped_boxes': len(out['dropped']),
        'hedge_m2': round(float(soft.area-beds.area), 2),
        'bed_m2': round(float(beds.area), 2),
        'garden_path_m': round(route.length, 2),
        'garden_path_clearance_m': round(route.distance(union.union(soft)), 3),
        'garden_triangles': tri-out['gate_cost'],
        'wall_lengths': len(tops),
        'wall_height_m': round(WALL_H+.07, 2),
        'checks': {
            'all_solids_on_free_lawn_with_passage': not out['dropped'],
            'min_gap_to_installed_solids_m': round(hard_gap, 3),
            'passage_m': round(K.PASSAGE, 2),
            'min_gap_to_paving_m': round(float(union.distance(ctx.paved)), 3),
            'footway_paving_overlap_m2': round(float(union.union(soft).intersection(path_paving).area), 4),
            'gate_clear_width_m': round(gate_clear, 3),
            'leaf_bottom_rail_over_swing_ground_m': round(.08 - swing_rise, 3),
            'footway_return_wall_m': round(out['ret_len'], 2),
            'walk_line_through_gate_clearance_m': round(through_gate, 3),
            'door_and_garage_approaches_gap_m': round(float(union.union(soft).distance(ctx.approaches)), 3),
            'parked_pick_2363_gap_m': round(float(union.distance(parked)), 3),
            'porch_209_gap_m': round(float(union.distance(porch)), 3),
            'drive_line_gap_m': round(min(float(ctx.route.distance(r)) for r in solids), 3),
            'view_218_house_row_crosses_cluster': bool(view_hit),
            'seen_from_uphill_drive_samples': [seen, total],
        },
    }
    return report


def evaluate(ctx=None):
    ctx, out = build(ctx)
    if out['dropped'] or len(out['solid']) != 9 or len(out['soft']) != 2 + len(garden.BEDS):
        raise ValueError('Revisit gate clearance and path access before baking')
    report = checks(ctx, out)
    data = {
        'note': 'Tasks 290-292 HillGates. Metres, +X east, +Y up, +Z north; stations on Route.csv. '
                'solid rows are x, z, half width, half length, yaw degrees as in '
                'garden-collisions.json. soft rows are render-only planting extents (corners_xz). '
                'All styles are inferred artwork, not surveyed.',
        'credits': ['© OpenStreetMap contributors, ODbL 1.0 (footprints, paths, land cover)',
                    'ČÚZK DMR 5G, 2026, CC BY 4.0 (fitted ground)'],
        'parameters': {'wall_h': WALL_H, 'half': HALF, 'step': STEP, 'pier_half': PIER,
                       'pier_h': PIER_H, 'leaf_w': LEAF, 'leaf_h': LEAF_H, 'hedge_w': HEDGE_W,
                       'hedge_h': HEDGE_H, 'age': AGE, 'seed': SEED},
        'report': report,
        'garden_path_xz': [[round(x, 4), round(z, 4)] for x, z in out['garden']['route']],
        'solid': [[round(v, 4) for v in r] for r in out['solid']],
        'camera_tops_m': [math.ceil(y*1000)/1000 for y in out['camera_tops']],
        'soft': [{'kind': k, 'side': 'left', 'plot': 'HillGates',
                  'stations': [round(v, 2) for v in K.station_range(ctx, shape)],
                  'corners_xz': [[round(x, 3), round(z, 3)] for x, z in list(shape.exterior.coords)[:-1]]}
                 for k, shape in out['soft']],
    }
    return ctx, out, data


def fitted():
    """The mesh, collision and camera bakes must describe the same frontage."""
    _, out, data = evaluate()
    if data != json.loads(OUT.read_text(encoding='utf-8')):
        raise ValueError('Rebuild HillGates/cluster.json before the Konvářce layer')
    return out['meshes'], data


def draw_plan(ctx, out, path):
    from PIL import Image, ImageDraw
    x0, z0, x1, z1 = ctx.zone.buffer(6).bounds
    scale = 14
    W, H = int((x1-x0)*scale), int((z1-z0)*scale)
    panels = []
    for after in (False, True):
        im = Image.new('RGB', (W, H), (236, 236, 232))
        dr = ImageDraw.Draw(im)
        def P(c):
            return [((x-x0)*scale, (z1-z)*scale) for x, z in c]
        def poly(g, fill, outline=None):
            for p in sh.get_parts(g):
                if p.geom_type == 'Polygon' and not p.is_empty:
                    dr.polygon(P(p.exterior.coords), fill=fill, outline=outline)
        area = ctx.zone.buffer(6)
        poly(ctx.layers['grass'].intersection(area), (196, 214, 176))
        poly(ctx.layers['road'].intersection(area), (120, 120, 120))
        poly(ctx.layers['sidewalk'].intersection(area), (176, 172, 166))
        poly(ctx.buildings.intersection(area), (205, 160, 120), (90, 60, 40))
        poly(ctx.approaches.intersection(area), None, (200, 60, 60))
        poly(ctx.hard.intersection(area), (60, 60, 160))
        dr.line(P(FOOTWAY_XZ), fill=(230, 150, 0), width=2)
        dr.polygon(P(sh.get_coordinates(K.rectangles([neighbours_on_climb()[0]['fleet_box']])[0])), outline=(40, 40, 200))
        dr.line(P(sh.get_coordinates(substring(ctx.route, *WINDOW))), fill=(255, 255, 255), width=1)
        if after:
            for slab in out['garden']['stones']:
                poly(slab, (172, 165, 146), (120, 114, 100))
            for _, s in out['soft']:
                poly(s, (60, 130, 60))
            for r in K.rectangles(out['solid']):
                poly(r, (90, 80, 70), (20, 20, 20))
        dr.text((8, 8), 'with frontage' if after else 'prior frontage', fill=(0, 0, 0))
        panels.append(im)
    sheet = Image.new('RGB', (2*W+10, H), (255, 255, 255))
    sheet.paste(panels[0], (0, 0))
    sheet.paste(panels[1], (W+10, 0))
    sheet.save(path)


def draw_elevation(out, path, scale=90):
    """Flat-shaded orthographic view from the pavement, looking at the wall face."""
    from PIL import Image, ImageDraw
    face = out['face']
    tris = []
    for m in out['meshes']:
        p = np.asarray(m['positions'], float)
        n = np.asarray(m['normals'], float)
        c = np.asarray(m['colors'])[:, :3].astype(float)
        idx = np.asarray(m['indices']).reshape(-1, 3)
        rel = p[:, [0, 2]] - (face.x, face.z)
        u = rel @ (face.tx, face.tz)
        d = rel @ (face.tz, -face.tx)
        light = np.clip(.45 + .55*(n @ np.array([face.tz*.8, .55, -face.tx*.8])), .25, 1.1)
        for t in idx:
            tris.append((float(d[t].mean()), [(u[i], p[i, 1]) for i in t], tuple(int(min(255, x)) for x in (c[t].mean(0)*light[t].mean()))))
    us = [q[0] for _, pts, _ in tris for q in pts]
    ys = [q[1] for _, pts, _ in tris for q in pts]
    u0, y0, y1 = min(us)-.3, min(ys)-.2, max(ys)+.3
    W, H = int((max(us)+.3-u0)*scale), int((y1-y0)*scale)
    im = Image.new('RGB', (W, H), (226, 232, 238))
    dr = ImageDraw.Draw(im)
    for _, pts, col in sorted(tris, key=lambda t: t[0]):
        dr.polygon([((uu-u0)*scale, (y1-yy)*scale) for uu, yy in pts], fill=col)
    im.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--pack', type=Path, help='also write a scratch PD01 pack here')
    ap.add_argument('--plan', action='store_true', help='redraw plan.png')
    args = ap.parse_args()
    ctx, out, data = evaluate()
    text = json.dumps(data, ensure_ascii=False, indent=1)+'\n'
    if args.check:
        if OUT.read_text(encoding='utf-8') != text:
            print(f'{OUT.name} is stale', file=sys.stderr)
            return 1
        print(f'{OUT.name} is current: {data["report"]["triangles_total"]} triangles, '
              f'{data["report"]["solid_boxes"]} solid boxes')
        return 0
    OUT.write_text(text, encoding='utf-8')
    if args.plan:
        draw_plan(ctx, out, PLAN)
        draw_elevation(out, ELEVATION)
    if args.pack:
        write_pack(args.pack, out['meshes'])
    print(json.dumps(data['report'], ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
