#!/usr/bin/env python3
"""Street-front walls, fences and the OSM retaining wall on Pod Závěrkou and Na Konvářce.

© OpenStreetMap contributors, ODbL 1.0 (way geometry in walls-source.json).
Aerial reading: Datový podklad © IPR Praha, CC BY (2025 orthophoto, March).

Hooked into Konvarce/layer.py: ``layer.write_all`` appends ``meshes()`` to the
Konvarce.bytes batches and stores the matching hard contacts in the ``walls``
group of proposed-collisions.json. See README.md section "Street walls".

    python3 -I unity/Tools/Smichov/Konvarce/walls.py            # print the report
    python3 -I unity/Tools/Smichov/Konvarce/walls.py --report   # same, JSON only

Evidence and design status. Observed means seen in a photo or in the 2025 aerial,
with the kind of wall and its side of the road; measured means the line is an OSM
way. Everything else (the exact stretch, heights, colours, pier spacing, slat and
log counts) is placed by design and carries no claim about a real property:

* measured: way 542664297, a 411 m retaining wall (OSM geometry; its height,
  facing and materials are design);
* observed type, design position: buff brick piers with dark slat panels on the
  left of Pod Závěrkou (photo c00, no coordinates), the retaining wall with light
  piers in front of 3a-3e (3D views and aerial), the stucco pier wall on the
  bend by no. 2 (3D view and aerial), black palisade on a low concrete wall,
  brick pillars with brown timber infill and a timber-log retaining wall on
  upper Na Konvářce (photo c17, camera about 50.055378 N, 14.402887 E; the Commons title says south view,
  the photo shows the climb to the bend, so palisade is on the west and the brick-and-timber
  and log walls on the east of way 1475113265).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))
sys.path.insert(0, str(SMICHOV/'data'))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402
from shapely.geometry import LineString, Point  # noqa: E402
from shapely.ops import substring  # noqa: E402

import projection  # noqa: E402
from buildings import Batch, City, LIME, Wall, tint  # noqa: E402
from gardens import plots  # noqa: E402
from surfaces import layer, make_layers, polygon  # noqa: E402
from Konvarce import layer as L  # noqa: E402

SOURCE = HERE/'walls-source.json'
STEP = .25            # sampling step of the offset boundary
OBSTACLE_GAP = .45    # new walls keep this from installed solid boxes (walking passage is the layer's job)
HOUSE_GAP = .6        # footprints
PAVING_GAP = .25      # a wall box never reaches closer than this to a paving triangle
APPROACH_GAP = .35    # inferred door and garage approaches (gardens.plots)
BUDGET = 40000        # triangles for this module alone
COLLISION_SOURCES = L.COLLISION_SOURCES

BRICK_BUFF = ('cdbf8e', 'c4b480', 'd2c696', 'bfae7a')
BRICK_PALE = ('d8d2c3', 'cfc9ba', 'dcd6c7')
RENDER_PALE = ('dcd3c0', 'd5ccb8', 'e0d8c6')
CONCRETE = ('b0aea6', 'a7a59d', 'bab8b0')
COPING = ('d4cfc3', 'c8c3b6', 'dcd7cb')
DARK_TIMBER = ('3f2d22', '4a3528', '35271e')
BROWN_TIMBER = ('6b4a35', '5f4230', '73513b')
BLACK_STEEL = ('26282b', '2b2d30')
LOG_BROWN = ('7a5b3f', '6d5036', '85654a', '735238')
POST_GREY = 'b9bdbe'
RETAIN_STONE = ('a39f94', '9a968b', 'b0aa9c', '8f8c82')

# Runs of the six frontages. `way` and `s` (metres along that way) place each
# run; `side` is left or right of the way's own direction; `off` is the distance
# of the wall centre behind the outer paving edge. Positions are by design.
RUNS = (
    dict(id='pz-bend-stucco', way='27112787', s=(0, 22), side='right', off=.62, style='stucco',
         basis='observed type: low stucco wall with regular piers along the bend (3D view + aerial)'),
    dict(id='pz-buff-brick-slats', way='27112787', s=(58, 86), side='left', off=.62, style='buff',
         basis='observed type: buff brick plinth, piers, dark slat panels (photo c00); stretch is design'),
    dict(id='pz-row-retaining', way='27112787', s=(88, 134), side='left', off=.6, style='retaining',
         basis='observed: retaining wall with light piers in front of the 3a-3e row (3D view); height is design'),
    dict(id='nk-palisade', way='1475113265', s=(0, 110), side='right', off=.6, style='palisade',
         basis='observed type: black steel palisade on a low concrete wall (photo c17); stretch is design'),
    dict(id='nk-timber-infill', way='1475113265', s=(4, 40), side='left', off=.6, style='infill',
         basis='observed type: light pillars with brown timber infill (photo c17); stretch is design'),
    dict(id='nk-log-wall', way='1475113265', s=(40, 80), side='left', off=.7, style='log',
         basis='observed type: horizontal timber-log retaining wall on steel posts (photo c17); stretch is design'),
)
RETAINING = dict(id='osm-542664297', way='542664297',
                 basis='measured line: OSM way 542664297, barrier=retaining_wall (411 m); facing, height, '
                       'stone finish are design')
RETAIN_REACH = 75.    # only the part within this distance of the drive line is built
HALF_RETAIN = .22


# --------------------------------------------------------------------------
# Site: ground, obstacles, paving


def ways():
    data = json.loads(SOURCE.read_text(encoding='utf-8'))
    return {i: LineString([projection.xz(lon, lat) for lon, lat in w['lonlat']])
            for i, w in data['ways'].items()}, data


def own_excluded(rows):
    """Installed obstacle rows without a previous bake of this module's own contacts (once each)."""
    if not L.PROPOSED.exists():
        return rows
    own = {r.tobytes() for r in np.asarray(json.loads(L.PROPOSED.read_text(encoding='utf-8')).get('walls', []),
                                           dtype='<f4').reshape(-1, 5)}
    kept = []
    for row in rows:
        key = row.tobytes()
        if key in own:
            own.remove(key)
        else:
            kept.append(row)
    return np.asarray(kept, dtype='<f4').reshape(-1, 5)


class Site:
    def __init__(self):
        self.ways, self.data = ways()
        pav, grass, rows = L.read_pg01()
        self.rows = own_excluded(rows)
        self.route = LineString(L.samples()[:, [1, 3]])
        areas = [self.route.buffer(RETAIN_REACH)]
        self.surface = L.Surface(grass, sh.union_all(areas))
        tris = np.concatenate(list(pav.values()))
        near = tris[(np.min(np.hypot(*(tris[:, :, [0, 2]]-np.array([-60., -1900.])).transpose(2, 0, 1)), 1) < 400)]
        self.paving_polys = sh.polygons(near[:, :, [0, 2]])
        self.paving_tree = sh.STRtree(self.paving_polys)
        rows = np.concatenate([np.asarray(layer(n+'-collisions'), dtype=float).reshape(-1, 5)
                               for n in COLLISION_SOURCES])
        rects = np.concatenate([L.rectangles(rows.tolist()), L.rectangles(self.rows.tolist())])
        self.obstacle_tree = sh.STRtree(rects)
        shapes = [polygon(r) for r in layer('buildings')+layer('parts')]
        self.building_tree = sh.STRtree(shapes)
        layers = make_layers()
        self.approaches = plots(City(), layers['road'])[2]
        sh.prepare(self.approaches)
        self.boxes, self.tops, self.styles = [], [], defaultdict(int)

    def walkable(self, line, s0, s1, reach):
        piece = substring(line, max(0, s0-6), min(line.length, s1+6)).buffer(reach)
        hit = self.paving_tree.query(piece, predicate='intersects')
        return sh.union_all(self.paving_polys[hit])

    def free(self, row):
        poly = L.rectangles([row])[0]
        if len(self.obstacle_tree.query(poly, predicate='dwithin', distance=OBSTACLE_GAP)):
            return False
        if len(self.building_tree.query(poly, predicate='dwithin', distance=HOUSE_GAP)):
            return False
        if len(self.paving_tree.query(poly, predicate='dwithin', distance=PAVING_GAP)):
            return False
        if sh.distance(poly, self.approaches) < APPROACH_GAP:
            return False
        # Whole footprint on installed grass (also guards the height samples).
        try:
            self.surface(sh.get_coordinates(poly)[:4])
        except ValueError:
            return False
        return True

    def heights(self, face, us, ds):
        try:
            return self.surface([face.xz(u, d) for u in us for d in ds])
        except ValueError:
            return None

    def emit(self, row, top, style):
        self.boxes.append([float(v) for v in row])
        self.tops.append(round(math.ceil(top*1000)/1000, 3))
        self.styles[style] += 1


# --------------------------------------------------------------------------
# Frontage lines


def chains(site, spec):
    """Polylines 0.6 m behind the outer paving edge, on one side of a way and one stretch."""
    way = site.ways[spec['way']]
    s0, s1 = spec['s']
    walk = site.walkable(way, s0, s1, 26)
    edge = walk.buffer(spec['off'], quad_segs=3).boundary
    sign = 1 if spec['side'] == 'left' else -1
    runs = []
    for ring in sh.get_parts(edge):
        n = int(ring.length/STEP)
        cur = []
        for i in range(n+1):
            p = ring.interpolate(min(i*STEP, ring.length))
            s = way.project(p)
            q = way.interpolate(s)
            a, b = way.interpolate(max(0, s-.5)), way.interpolate(min(way.length, s+.5))
            tx, tz = b.x-a.x, b.y-a.y
            norm = math.hypot(tx, tz) or 1
            side = ((p.x-q.x)*(-tz) + (p.y-q.y)*tx)/norm
            d = p.distance(q)
            ok = s0 <= s <= s1 and 1.5 <= d <= 16 and side*sign > 0
            if ok:
                cur.append((p.x, p.y))
            if (not ok or i == n) and cur:
                if len(cur) > 6:
                    runs.append(cur)
                cur = []
    result = []
    for run in runs:
        line = LineString(run).simplify(.09)
        pts = list(line.coords)
        # Road on the +d (right) side of the direction of travel.
        (x0, z0), (x1, z1) = pts[0], pts[1]
        length = math.hypot(x1-x0, z1-z0)
        mid = ((x0+x1)/2 + 2.2*(z1-z0)/length, (z0+z1)/2 - 2.2*(x1-x0)/length)
        if not walk.contains(Point(mid)):
            pts.reverse()
        result.append(pts)
    return sorted(result, key=lambda p: (round(p[0][0], 1), round(p[0][1], 1)))


# --------------------------------------------------------------------------
# Wall styles (face is a buildings.Wall: +d points at the road)


def pick(rng, colors, age=0.):
    return L.aged(colors[rng.randrange(len(colors))], age, rng)


def course_faces(face, left, right, low, high, depth, colors, rng, rows, age=.3):
    h = (high-low)/rows
    for j in range(rows):
        c = L.aged(colors[rng.randrange(len(colors))], age, rng)
        face.panel(left+.012, right-.012, low+j*h+.01, low+(j+1)*h-.01, depth+.012, c,
                   bottom=tint(c, .88))


def pier(site, face, u, w, base, top, cap, body, rng, style):
    """Square pier with a cap slab; skipped when the footprint is not free."""
    row = L.box(face, u-w-.03, u+w+.03, -w-.03, w+.03)
    if not site.free(row):
        return False
    L.block(face, u-w, u+w, base, top, w, -w, body, foot=tint(body, .68), top=False)
    L.block(face, u-w-.035, u+w+.035, top, top+.08, w+.035, -w-.035, cap)
    L.block(face, u-w+.03, u+w-.03, top+.08, top+.13, w-.03, -w+.03, tint(cap, .93))
    site.emit(row, top+.13, style)
    return True


def infill(face, kind, left, right, y0, h, half, rng):
    """Between two piers: dark slats, brown boards or black palisade pickets."""
    if kind == 'slat':
        rail = pick(rng, DARK_TIMBER)
        for lo in (y0, y0+h-.07):
            L.block(face, left, right, lo, lo+.07, .035, -.035, rail, foot=tint(rail, .8), top=False)
        u = left+.05
        while u < right-.05:
            c = pick(rng, DARK_TIMBER, .3)
            L.block(face, u, min(u+.05, right-.03), y0+.07, y0+h-.07, .02, -.02, c, top=False)
            u += .105
    elif kind == 'board':
        n = max(3, round(h/.125))
        bh = h/n
        for j in range(n):
            c = pick(rng, BROWN_TIMBER, .4)
            L.block(face, left, right, y0+j*bh+.006, y0+(j+1)*bh-.006, .028, -.028, c,
                    foot=tint(c, .82), top=False)
    elif kind == 'palisade':
        rail = pick(rng, BLACK_STEEL)
        for lo in (y0+.05, y0+h-.1):
            L.block(face, left, right, lo, lo+.05, .02, -.02, rail, top=False)
        u = left+.06
        while u < right-.04:
            L.block(face, u, u+.022, y0, y0+h, .011, -.011, rail, top=False)
            face.lime.face((face.at(u-.004, y0+h, .011), face.at(u+.011, y0+h+.07, 0),
                            face.at(u+.026, y0+h, .011)), rail)
            u += .125


STYLES = {
    # plinth height, plinth colours, pier colours, pier half width, pier height above plinth top,
    # bay length, infill (kind, height), course rows, bay jitter
    'buff': dict(plinth=1.0, body=BRICK_BUFF, pier_body=BRICK_BUFF, pw=.2, pier_up=.95, bay=2.7,
                 infill=('slat', .78), rows=5, half=.17, age=.45),
    'stucco': dict(plinth=.75, body=RENDER_PALE, pier_body=RENDER_PALE, pw=.2, pier_up=.35, bay=3.2,
                   infill=None, rows=0, half=.15, age=.25),
    'retaining': dict(plinth=None, body=RENDER_PALE, pier_body=BRICK_PALE, pw=.17, pier_up=.55, bay=4.0,
                      infill=None, rows=0, half=.2, age=.3),
    'palisade': dict(plinth=.55, body=CONCRETE, pier_body=BRICK_PALE, pw=.16, pier_up=.5, bay=3.0,
                     infill=('palisade', 1.0), rows=0, half=.11, age=.3),
    'infill': dict(plinth=.7, body=BRICK_PALE, pier_body=BRICK_PALE, pw=.17, pier_up=.5, bay=2.6,
                   infill=('board', .75), rows=0, half=.13, age=.35),
}


def pier_wall(site, face, length, first, last, spec, rng, name):
    """Piers every bay, plinth and optional infill between them (everything stepping with the ground)."""
    st = STYLES[spec['style']]
    pw, half = st['pw'], st['half']
    n = max(1, round(length/st['bay']))
    start = pw if first else 0.
    end = length-pw if last else length
    posts = np.linspace(start, end, n+1)
    cap = pick(rng, COPING)
    body_color = pick(rng, st['body'], st['age'])
    top_of = {}
    for i, u in enumerate(posts):
        if i == n and not last:
            continue
        g = site.heights(face, (u-pw, u+pw), (-pw, pw))
        if g is None:
            continue
        base = float(g.min())-.12
        ptop = float(g.max())+(st['plinth'] or 1.15)+st['pier_up']
        body = pick(rng, st['pier_body'], st['age']*.6)
        if pier(site, face, u, pw, base, ptop, cap, body, rng, spec['style']):
            top_of[i] = ptop
    for i, (u0, u1) in enumerate(zip(posts, posts[1:])):
        left, right = u0+pw+.01, u1-pw-.01
        if right-left < .3:
            continue
        ds = (-half-.05, 0, half+.05) if st['plinth'] else (-1.0, -half-.05, 0, half+.05)
        g = site.heights(face, np.linspace(left, right, 5), ds)
        if g is None:
            continue
        gm = g.reshape(5, len(ds))
        base = float(gm[:, -3:].min())-.12
        if st['plinth']:
            top = float(gm.max())+st['plinth']
        else:
            # Retaining wall: flush with the ground behind it, between 0.6 and 2.2 m on the street side.
            behind = float(gm[:, 0].max())+.1
            top = min(max(behind, base+.12+.6), base+.12+2.2)
        row = L.box(face, left-.02, right+.02, -half-.05, half+.05)
        if not site.free(row):
            continue
        color = L.aged(body_color if st['rows'] == 0 else BRICK_BUFF[0], st['age'], rng)
        L.block(face, left, right, base, top, half, -half, color, foot=tint(color, .62), top=False)
        if st['rows']:
            course_faces(face, left, right, max(base+.1, top-st['plinth']+.1), top-.04, half,
                         st['body'], rng, st['rows'], st['age'])
        L.block(face, left-.02, right+.02, top, top+.07, half+.04, -half-.04, pick(rng, COPING, .3))
        total = top+.07
        if st['infill']:
            kind, h = st['infill']
            infill(face, kind, left, right, top+.07, h, half, rng)
            total += h + (.07 if kind == 'palisade' else 0)
        site.emit(row, total, spec['style'])


def log_wall(site, face, length, first, last, spec, rng, name):
    """Horizontal logs held by thin steel posts; courses follow the ground."""
    n = max(1, round(length/2.4))
    posts = np.linspace(0, length, n+1)
    for u0, u1 in zip(posts, posts[1:]):
        g = site.heights(face, np.linspace(u0, u1, 5), (-.16, 0, .16))
        if g is None:
            continue
        row = L.box(face, u0, u1, -.17, .17)
        if not site.free(row):
            continue
        base = float(g.min())-.1
        top = float(g.max())+1.05
        courses = max(3, math.ceil((top-base)/.17))
        h = (top-base)/courses
        for j in range(courses):
            c = pick(rng, LOG_BROWN, .55)
            depth = .09 + .015*((j % 3)-1)
            L.block(face, u0+.025, u1-.025, base+j*h+.006, base+(j+1)*h-.006, depth, -.09, c,
                    foot=tint(c, .78), top=(j == courses-1))
        site.emit(row, top, spec['style'])
    for i, u in enumerate(posts):
        g = site.heights(face, (u-.04, u+.04), (-.04, .11))
        if g is None:
            continue
        row = L.box(face, u-.05, u+.05, -.05, .12)
        if site.free(row):
            top = float(g.max())+1.3
            L.block(face, u-.035, u+.035, float(g.min())-.1, top, .115, .045, POST_GREY, top=True)
            site.emit(row, top, spec['style'])


def parallel(site, spec, a, b, limit=38):
    """Segments that run along the street; spurs and path edges that cross it are left out."""
    way = site.ways[spec['way']]
    m = Point((a[0]+b[0])/2, (a[1]+b[1])/2)
    s = way.project(m)
    p, q = way.interpolate(max(0, s-1)), way.interpolate(min(way.length, s+1))
    turn = math.degrees(abs(math.atan2(b[1]-a[1], b[0]-a[0]) - math.atan2(q.y-p.y, q.x-p.x))) % 180
    return min(turn, 180-turn) <= limit


def build_run(site, spec):
    rng_base = spec['id']
    out = []
    for k, pts in enumerate(chains(site, spec)):
        for j, (a, b) in enumerate(zip(pts, pts[1:])):
            length = math.dist(a, b)
            if length < .9 or not parallel(site, spec, a, b):
                continue
            rng = random.Random(f'{rng_base} {k} {j}')
            face = Wall(a, b, site.batches)
            first, last = j == 0, j == len(pts)-2
            if spec['style'] == 'log':
                log_wall(site, face, length, first, last, spec, rng, rng_base)
            else:
                pier_wall(site, face, length, first, last, spec, rng, rng_base)
        out.append(pts)
    return out


# --------------------------------------------------------------------------
# OSM retaining wall 542664297


def retaining_lines(site):
    way = site.ways[RETAINING['way']]
    # Only the stretch within reach of the drive line.
    keep, cur = [], []
    for i in range(int(way.length/STEP)+1):
        p = way.interpolate(min(i*STEP, way.length))
        near = site.route.distance(p) <= RETAIN_REACH
        if near:
            cur.append((p.x, p.y))
        elif cur:
            keep.append(cur)
            cur = []
    if cur:
        keep.append(cur)
    return [list(LineString(c).simplify(.12).coords) for c in keep if len(c) > 8]


def retaining_wall(site):
    spec = dict(style='osm-retaining')
    lines = retaining_lines(site)
    module = 2.5
    built = 0
    for k, pts in enumerate(lines):
        # Lower side to the right (+d): sampled 0.6-3 m either side on installed grass.
        line = LineString(pts)
        sides = []
        for s in np.linspace(0, line.length, 24):
            p, q = line.interpolate(s), line.interpolate(min(line.length, s+1))
            tx, tz = q.x-p.x, q.y-p.y
            norm = math.hypot(tx, tz)
            if norm == 0:
                continue
            r = np.array([tz, -tx])/norm
            heights = []
            for sgn in (1, -1):
                try:
                    heights.append(float(np.mean(site.surface([(p.x+sgn*r[0]*d, p.y+sgn*r[1]*d)
                                                               for d in (1., 2., 3.)]))))
                except ValueError:
                    heights.append(None)
            if None not in heights:
                sides.append(heights[0]-heights[1])
        if sides and np.median(sides) > 0:
            pts = pts[::-1]
        for j, (a, b) in enumerate(zip(pts, pts[1:])):
            length = math.dist(a, b)
            if length < .5:
                continue
            face = Wall(a, b, site.batches)
            rng = random.Random(f'osm-542664297 {k} {j}')
            n = max(1, round(length/module))
            us = np.linspace(0, length, n+1)
            for u0, u1 in zip(us, us[1:]):
                row = L.box(face, u0-.01, u1+.01, -HALF_RETAIN-.03, HALF_RETAIN+.03)
                if not site.free(row):
                    continue
                grid = np.linspace(u0, u1, 4)
                centre = site.heights(face, grid, (-.2, 0, .2))
                low_side = site.heights(face, grid, (.9, 1.8, 2.8))
                high_side = site.heights(face, grid, (-.9, -1.8, -2.8))
                if centre is None:
                    continue
                lo = float(min(centre.min(), low_side.min() if low_side is not None else 1e9))
                hi_ground = float(high_side.max()) if high_side is not None else float(centre.max())
                top = hi_ground+.08 if hi_ground-lo >= .5 else lo+.9
                top = min(top, lo+3.0)
                top = max(top, float(centre.max())+.5)
                base = lo-.2
                color = L.aged(pick(rng, RETAIN_STONE), .5, rng)
                half = HALF_RETAIN
                L.block(face, u0, u1, base, top, half, -half, color,
                        foot=tint(color, .6), top=False)
                course_faces(face, u0, u1, max(base+.15, lo-.02), top-.03, half, RETAIN_STONE, rng,
                             max(2, round((top-lo)/.45)), .55)
                L.block(face, u0-.015, u1+.015, top, top+.08, half+.07, -half-.07, pick(rng, COPING, .4))
                site.emit(row, top+.08, 'osm-retaining')
                built += 1
    return lines, built


# --------------------------------------------------------------------------
# Build and report


def build(site=None):
    site = site or Site()
    site.batches = defaultdict(Batch)
    report = {'runs': {}}
    for spec in RUNS:
        before = len(site.boxes)
        pts = build_run(site, spec)
        length = sum(math.dist(a, b) for chain in pts for a, b in zip(chain, chain[1:]))
        report['runs'][spec['id']] = dict(style=spec['style'], line_m=round(length, 1),
                                          boxes=len(site.boxes)-before, basis=spec['basis'])
    before = len(site.boxes)
    lines, built = retaining_wall(site)
    report['runs'][RETAINING['id']] = dict(
        style='osm-retaining', line_m=round(sum(LineString(l).length for l in lines), 1),
        boxes=len(site.boxes)-before, basis=RETAINING['basis'])
    record = site.batches[LIME].export(('walls', 0), LIME)
    record['name'] = 'Konvářce street walls'
    count = len(record['indices'])//3
    if count > BUDGET:
        raise ValueError(f'Walls over budget: {count} triangles')
    report.update(triangles=count, boxes=len(site.boxes), styles=dict(site.styles))
    return site, [record], report


def meshes():
    return build()[1]


def rows():
    """Hard contacts and their camera tops, in emission order."""
    site = build()[0]
    return site.boxes, site.tops


def main():
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('--report', action='store_true')
    args = cli.parse_args()
    report = build()[2]
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
