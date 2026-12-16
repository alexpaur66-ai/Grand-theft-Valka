#!/usr/bin/env python3
"""Tasks 36-38: render-only boundary layer for the bare Na Konvářce frontage.

© OpenStreetMap contributors via Protomaps, ODbL 1.0. See README.md.

Reads the gaps found by frontage.py (task 35) and dresses two of them:

* left of the climb, stations 2109-2233 m: low stone plinths, stepped
  coping, plaster returns and piers that frame the mapped paths and the
  service drive (task 36);
* right of the descent, stations 2333-2363 m and 2400-2427 m: small garden
  edges, sloping soil beds, mixed low planting and a few modest domestic
  details (task 37).

Everything sits on the baked grass of Ground.bytes, behind the pavement,
outside the mapped buildings and every existing collision box. Boundary
lines are inferred from the paving edge inside residential land cover; no
mapped wall or fence exists here. Nothing in this artwork identifies a home.

    python3 -I unity/Tools/Smichov/Konvarce/layer.py           # rebuild Konvarce.bytes
    python3 -I unity/Tools/Smichov/Konvarce/layer.py --check   # rebuild in memory and compare
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
import gzip
import json
import math
from pathlib import Path
import random
import struct
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402
from shapely.ops import substring  # noqa: E402

from buildings import Batch, City, LIME, Wall, tint  # noqa: E402
from gardens import plots  # noqa: E402
from geometry import RES, samples, write_pack  # noqa: E402
from surfaces import layer, make_layers, polygon  # noqa: E402

PACK = RES / 'Konvarce.bytes'
PROPOSED = HERE / 'proposed-collisions.json'
GAPS = HERE / 'gaps.csv'

# Which task-35 gaps are dressed, and how.
WINDOWS = (('left', '1', 'stone'), ('left', '2', 'stone'), ('left', '3', 'stone'),
           ('right', '1', 'garden'), ('right', '2', 'garden'))
PAD = 1.0             # metres beyond each surveyed gap end
BAND = 9.0            # boundary must lie within this distance of the drive line
EDGE = .62            # boundary centre line behind the outer paving edge
GATE_TRIM = .35       # extra set-back of a run end where a path or drive crosses
SIGHT = 5.0           # kept clear of side carriageways for junction sight lines
OBSTACLE_GAP = .6     # clearance to existing gardens, trees, poles and cars
HOUSE_GAP = .9        # clearance to mapped building footprints
APPROACH_GAP = .35    # clearance to inferred door and garage approaches (gardens.plots)
CLEAR = .3            # minimum footprint clearance to any paving triangle
BUDGET = 60000        # triangles for the whole pack
COLLISION_SOURCES = ('fixture', 'foliage', 'fleet', 'distance', 'garden')


# --------------------------------------------------------------------------
# Ground


def read_pg01(path=RES/'Ground.bytes'):
    """Return (paving triangles by kind, grass triangles, obstacle rows)."""
    data = gzip.decompress(path.read_bytes())
    magic, groups, count = struct.unpack_from('<4sII', data)
    if magic != b'PG01':
        raise ValueError('Expected PG01')
    offset, paving, grass = 12, defaultdict(list), []
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', data, offset)
        offset += 5
        tri = np.frombuffer(data, '<f4', n*9, offset).reshape(n, 3, 3)
        offset += 36*n
        (grass if kind == 3 else paving[kind]).append(tri)
    walls = np.frombuffer(data, '<f4', 5*count, offset).reshape(-1, 5)
    return ({k: np.concatenate(v) for k, v in paving.items()}, np.concatenate(grass), walls)


class Surface:
    """Barycentric height on the installed grass triangles (as foliage.surface_samples)."""

    def __init__(self, triangles, area):
        x0, z0, x1, z1 = area.bounds
        cx, cz = triangles[:, :, 0], triangles[:, :, 2]
        keep = ((cx.max(1) >= x0) & (cx.min(1) <= x1) & (cz.max(1) >= z0) & (cz.min(1) <= z1))
        self.tri = triangles[keep].astype(float)
        self.tree = sh.STRtree(sh.polygons(self.tri[:, :, [0, 2]]))

    def __call__(self, points):
        coords = np.asarray(points, dtype='<f4').astype(float).reshape(-1, 2)
        i, j = self.tree.query(sh.points(coords), predicate='intersects')
        order = np.unique(i, return_index=True)[1]
        i, j = i[order], j[order]
        if len(i) != len(coords):
            raise ValueError('Sample outside the installed grass')
        tri = self.tri[j]
        x, z = (coords[i]-tri[:, 0, [0, 2]]).T
        ax, az = (tri[:, 1, [0, 2]]-tri[:, 0, [0, 2]]).T
        bx, bz = (tri[:, 2, [0, 2]]-tri[:, 0, [0, 2]]).T
        ay, by = tri[:, 1, 1]-tri[:, 0, 1], tri[:, 2, 1]-tri[:, 0, 1]
        det = ax*bz - az*bx
        y = tri[:, 0, 1] + x*(ay*bz-az*by)/det + z*(ax*by-ay*bx)/det
        out = np.empty(len(coords))
        out[i] = y
        return out

    def at(self, x, z):
        return float(self([(x, z)])[0])


# --------------------------------------------------------------------------
# Layout


@dataclass
class Run:
    """One straight boundary piece. +d (Wall depth) points to the road."""
    kind: str
    a: tuple
    b: tuple
    station: float
    plot: int
    gate_a: bool = False
    gate_b: bool = False
    zone: tuple = ()
    boxes: list = field(default_factory=list)

    @property
    def length(self):
        return math.dist(self.a, self.b)


def box(wall, u0, u1, d0, d1):
    """Oriented rectangle [x, z, half width, half length, yaw] as in garden-collisions."""
    (x0, z0), (x1, z1) = wall.xz(u0, (d0+d1)/2), wall.xz(u1, (d0+d1)/2)
    return [round((x0+x1)/2, 5), round((z0+z1)/2, 5), round(abs(d1-d0)/2, 5),
            round((u1-u0)/2, 5), round(math.degrees(math.atan2(x1-x0, z1-z0)), 5)]


def rectangles(rows):
    if not len(rows):
        return np.array([], dtype=object)
    x, z, w, d, yaw = np.asarray(rows, dtype=float).reshape(-1, 5).T[:, :, None]
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    u, v = w*np.array([-1, 1, 1, -1]), d*np.array([-1, -1, 1, 1])
    return sh.polygons(np.stack((x+c*u+s*v, z-s*u+c*v), axis=-1))


def windows(route):
    """Station windows for the chosen task-35 gaps, projected on Route.csv."""
    with GAPS.open(encoding='utf-8', newline='') as f:
        rows = {(r['stretch'], r['side'], r['rank']): r for r in csv.DictReader(f)}
    result = []
    for side, rank, kind in WINDOWS:
        r = rows[('route', side, rank)]
        s0 = route.project(sh.Point(float(r['x_from']), float(r['z_from'])))
        s1 = route.project(sh.Point(float(r['x_to']), float(r['z_to'])))
        result.append((side, kind, min(s0, s1)-PAD, max(s0, s1)+PAD))
    # Neighbouring gaps split only by a tree trunk become one window.
    result.sort(key=lambda w: (w[0], w[2]))
    merged = []
    for w in result:
        if merged and merged[-1][:2] == w[:2] and w[2] <= merged[-1][3] + 1.5:
            merged[-1] = (*w[:2], merged[-1][2], max(merged[-1][3], w[3]))
        else:
            merged.append(w)
    result = merged
    return sorted(result, key=lambda w: (w[0], w[2]))


class Context:
    def __init__(self):
        self.layers = make_layers()
        self.route = sh.LineString(samples()[:, [1, 3]])
        self.paving, grass, self.walls = read_pg01()
        self.paved = sh.union_all([self.layers[k] for k in ('road', 'sidewalk', 'gravel')])
        self.residential = sh.union_all([polygon(f) for f in layer('landuse')
                                         if f['kind'] == 'residential'])
        self.closed = sh.union_all([polygon(f) for f in layer('landuse')
                                    if f['kind'] in ('forest', 'park', 'playground', 'school',
                                                     'commercial', 'industrial', 'meadow')])
        self.buildings = sh.union_all([polygon(r) for r in layer('buildings')+layer('parts')])
        rows = [b for n in COLLISION_SOURCES for b in layer(n+'-collisions')]
        self.obstacles = sh.union_all(rectangles(rows))
        self.windows = windows(self.route)
        area = sh.union_all([substring(self.route, s0, s1) for _, _, s0, s1 in self.windows]).buffer(25)
        self.ground = Surface(grass, area)
        # Side carriageways: drives and junctions stay open for sight lines.
        main = self.route.buffer(6)
        sides = []
        for f in layer('roads')['features']:
            if f['kind'] in ('major_road', 'minor_road') and not f['tunnel']:
                line = sh.LineString(f['xz'])
                if line.distance(area) < 30:
                    rest = line.difference(main)
                    if not rest.is_empty:
                        sides.append(rest.buffer(SIGHT+3.2))
        self.sight = sh.union_all(sides)
        # Door and garage approaches inferred by gardens.py from the house generator.
        self.approaches = plots(City(), self.layers['road'])[2]


def straight(piece):
    coords = np.asarray(piece.simplify(.12).coords)
    return list(zip(map(tuple, coords[:-1]), map(tuple, coords[1:])))


def layout(ctx):
    edge = ctx.paved.buffer(EDGE, quad_segs=3, join_style='mitre', mitre_limit=1.5).boundary
    grass = ctx.layers['grass'].buffer(-.405, quad_segs=3)
    runs, free_by_side = [], {}
    for side, kind, s0, s1 in ctx.windows:
        line = substring(ctx.route, s0, s1)
        zone = line.buffer(BAND if side == 'left' else -BAND, single_sided=True)
        free = (grass.intersection(zone).intersection(ctx.residential.buffer(.5))
                .difference(ctx.buildings.buffer(HOUSE_GAP, quad_segs=3))
                .difference(ctx.obstacles.buffer(OBSTACLE_GAP, quad_segs=3))
                .difference(ctx.closed).difference(ctx.sight)
                .difference(ctx.approaches.buffer(APPROACH_GAP, quad_segs=3)))
        free_by_side[(side, round(s0))] = free
        for piece in sh.get_parts(edge.intersection(free)):
            if piece.geom_type != 'LineString':
                continue
            for a, b in straight(piece):
                length = math.dist(a, b)
                mid = ((a[0]+b[0])/2, (a[1]+b[1])/2)
                s = ctx.route.project(sh.Point(mid))
                p, q = ctx.route.interpolate(s-1), ctx.route.interpolate(s+1)
                tangent = np.array([q.x-p.x, q.y-p.y])
                tangent /= np.linalg.norm(tangent)
                direction = (np.array(b)-a)/length
                if (length < 1.2 or abs(float(direction @ tangent)) < .87 or not s0 <= s <= s1
                        or ctx.route.distance(sh.Point(mid)) > BAND-1):
                    continue
                if direction @ tangent < 0:
                    a, b = b, a
                runs.append(Run(kind, a, b, s, 0, zone=(side, round(s0))))
    runs.sort(key=lambda r: r.station)
    # Join consecutive runs into chains, find gates and split plots.
    chains = []
    for r in runs:
        if chains and chains[-1][-1].zone == r.zone and math.dist(chains[-1][-1].b, r.a) < .05:
            chains[-1].append(r)
        else:
            chains.append([r])
    result = []
    for chain in chains:
        first, last = chain[0], chain[-1]
        for run, end, sign in ((first, 'a', -1), (last, 'b', 1)):
            wall = Wall(run.a, run.b, defaultdict(Batch))
            tip = run.a if end == 'a' else run.b
            u = 0 if end == 'a' else run.length
            probe = sh.Point(wall.xz(u+sign*1.5))
            near = (sh.Point(tip).distance(ctx.sight) < 1.2
                    or sh.Point(tip).distance(ctx.approaches) < APPROACH_GAP+.6)
            if ctx.paved.contains(probe) or ctx.approaches.contains(probe) or near:
                setattr(run, 'gate_'+end, True)
                trim = GATE_TRIM
                d = np.subtract(run.b, run.a)/run.length
                if end == 'a':
                    run.a = tuple(np.add(run.a, d*trim))
                else:
                    run.b = tuple(np.subtract(run.b, d*trim))
        # Plots: change at gates and every 11-19 m, seeded by station. Finishes
        # follow a shuffled cycle so neighbouring plots never share one.
        rng = random.Random(f'plot {first.station:.0f}')
        count = 4 if first.kind == 'stone' else 3
        order = rng.sample(range(count), count)
        serial = [rng.randrange(count)]

        def new_plot():
            serial[0] += 1
            return rng.randrange(250)*12 + order[serial[0] % count], rng.uniform(11, 19)
        plot, budget = new_plot()
        for run in chain:
            if run.length < 1.2:
                continue
            if run.gate_a and run is not first:
                plot, budget = new_plot()
            budget -= run.length
            if budget < 0:
                plot, budget = new_plot()
            run.plot = plot
            result.append(run)
    for run in result:
        if run.zone[0] == 'right':
            # Keep +d on the street side: walls on the right run against travel.
            run.a, run.b, run.gate_a, run.gate_b = run.b, run.a, run.gate_b, run.gate_a
    if not result:
        raise ValueError('No Konvářce frontage')
    return result, free_by_side


# --------------------------------------------------------------------------
# Shapes. All boxes face the road on +d like gardens.py.


def oriented(batch, pts, color, outward, bottom=None):
    """Triangle with its normal on the side of `outward`."""
    a, b, c = (np.asarray(p, float) for p in pts)
    if np.cross(b-a, c-a) @ np.asarray(outward, float) < 0:
        pts = (pts[0], pts[2], pts[1])
    if bottom is None:
        batch.face(pts, color)
    else:
        batch.face(pts, color, corners=bottom)


def block(face, left, right, low, high, front, back, color, foot=None, top=True):
    """Closed box from depth `back` to `front` (front > back), darker at the foot."""
    foot = tint(color, .7) if foot is None else foot
    face.panel(left, right, low, high, front, color, bottom=foot)
    face.panel(right, left, low, high, back, color, bottom=foot)
    for u, a, b in ((left, back, front), (right, front, back)):
        face.lime.face((face.at(u, low, a), face.at(u, high, a),
                        face.at(u, high, b), face.at(u, low, b)), color, bottom=foot)
    if top:
        face.lime.face((face.at(left, high, back), face.at(left, high, front),
                        face.at(right, high, front), face.at(right, high, back)), tint(color, 1.06))


def side_quads(face, left, right, low, high, front, back, color):
    """Only the two faces seen from the street on a thin relief element."""
    face.panel(left, right, low, high, front, color, bottom=tint(color, .85))
    face.lime.face((face.at(left, high, back), face.at(left, high, front),
                    face.at(right, high, front), face.at(right, high, back)), tint(color, 1.05))


STONES = ('a49a86', '9a8f7b', 'b1a58e', '8e8a80', 'a89a7f')
COPINGS = ('cdc5b3', 'bdb6a8', 'c9bfa9', 'aaa59a')
PLASTERS = ('e2d2ae', 'd8d1c2', 'cfb69a', 'e6dcc5', 'c9c2ad')
BRICK = ('9c513c', 'a85f45', '8b4a38')
MOSS = '6c7353'


def aged(color, age, rng):
    """Weathered towards moss and soot; age 0 is fresh, 1 is old."""
    c = tint(color, rng.uniform(.9, 1.05) - .12*age)
    m = tint(MOSS, 1)
    k = .35*age*rng.random()
    return tuple(round(x*(1-k)+y*k) for x, y in zip(c, m))


def ground_line(ctx, wall, us, d=0.):
    return ctx.ground([wall.xz(u, d) for u in us])


def stone_run(ctx, face, run, out, rng_plot):
    """Task 36: low plinth with stepped coping; four related finishes per plot."""
    style = run.plot % 4
    prng = random.Random(run.plot)
    stone = STONES[prng.randrange(len(STONES))]
    cap = COPINGS[prng.randrange(len(COPINGS))]
    plaster = PLASTERS[prng.randrange(len(PLASTERS))]
    age = prng.uniform(.1, 1)
    height = (.62, .34, .48, .5)[style] + prng.uniform(-.06, .06)
    upper = prng.uniform(.34, .46) if style == 1 else 0
    half = .17
    rng = random.Random(f'{run.station:.2f}')
    n = max(1, round(run.length/2.35))
    posts = np.linspace(0, run.length, n+1)
    for i, (u0, u1) in enumerate(zip(posts, posts[1:])):
        us = np.linspace(u0, u1, 5)
        g = np.concatenate([ground_line(ctx, face, us, d) for d in (-half-.04, 0, half+.04)])
        low, top = float(g.min())-.12, float(g.max())+height
        inner = .01 if style == 1 else .2      # rendered walls run on between end piers
        left = u0 + (.2 if i == 0 and run.gate_a else inner if i else .01)
        right = u1 - (.2 if i == n-1 and run.gate_b else inner if i < n-1 else .01)
        if right-left < .3:
            continue
        foot = aged(stone, age, rng)
        block(face, left, right, low, top, half, -half, aged(stone, age*.5, rng),
              foot=tint(foot, .62), top=False)
        out.append(box(face, left, right, -half-.03, half+.03))
        if style in (0, 2):
            # Coursed (2) or random rubble (0) faces on the street side.
            rows = 3 if style == 2 else 4
            y = top-.07
            for row in range(rows):
                h = (height-.1)/rows*rng.uniform(.85, 1.1)
                lo = max(y-h, float(g.max())-.05)
                if lo >= y-.04:
                    break
                u = left + (0 if row % 2 == 0 else rng.uniform(.1, .25))
                while u < right-.05:
                    w = (.42 if style == 2 else rng.uniform(.18, .44))
                    v = min(right, u+w)
                    c = aged(stone, age, rng)
                    face.panel(u+.012, v-.012, lo+.012, y-.012, half+.012, c, bottom=tint(c, .86))
                    u = v
                y = lo
        if style == 1:
            # Stone base with a rendered upper wall and a tiled saddle coping.
            base = top
            top = base+upper
            plaster_c = aged(plaster, age*.6, rng)
            face.ledge(left, right, base-.04, base, half+.02, tint(cap, .9), inset=-half-.02,
                       back=True)
            block(face, left+.01, right-.01, base, top, half-.03, -half+.03, plaster_c,
                  foot=tint(plaster_c, .88), top=False)
            saddle(face, left, right, top, half+.05, aged(BRICK[run.plot % 3], age*.4, rng))
            top += .12
        elif style == 3:
            # Brick soldier course above a thin bed joint.
            face.ledge(left, right, top, top+.025, half+.01, tint(cap, .8), inset=-half-.01,
                       back=True)
            brick = BRICK[(run.plot//4) % 3]
            u = left
            while u < right-.03:
                v = min(right, u+.115)
                c = aged(brick, age*.7, rng)
                block(face, u+.006, v-.006, top+.025, top+.24, half, -half, c, foot=tint(c, .85))
                u = v
            top += .24
        else:
            face.ledge(left, right, top-.03, top, half+.012, tint(stone, .6), inset=-half-.012,
                       back=True, close=False)
            block(face, left-.02, right+.02, top, top+.07, half+.045, -half-.045,
                  aged(cap, age*.5, rng), foot=tint(cap, .8))
            top += .07
        out[-1] = box(face, left-.02, right+.02, -half-.05, half+.05)
    for i, u in enumerate(posts):
        gate = (i == 0 and run.gate_a) or (i == n and run.gate_b)
        if not gate and style == 1 and 0 < i < n:
            continue
        pier_stone(ctx, face, run, u, i, n, gate, stone, cap, plaster, age, height+upper, out, rng)
        if gate:
            plaster_return(ctx, face, run, u, i == 0, plaster, cap, age, height, out, rng)


def saddle(face, left, right, y, half, color):
    """Two pitched planes of a tiled coping with gable ends."""
    peak = y+.12
    lime = face.lime
    lime.face((face.at(left, y, half), face.at(left, peak, 0), face.at(right, peak, 0),
               face.at(right, y, half)), color)
    lime.face((face.at(right, y, -half), face.at(right, peak, 0), face.at(left, peak, 0),
               face.at(left, y, -half)), tint(color, .85))
    for u, s in ((left, -1), (right, 1)):
        pts = (face.at(u, y, half), face.at(u, peak, 0), face.at(u, y, -half))
        oriented(lime, pts, tint(color, .9), (s*face.tx, 0, s*face.tz))
    lime.face((face.at(left, y, -half), face.at(left, y, half),
               face.at(right, y, half), face.at(right, y, -half)), tint(color, .6))


def pier_stone(ctx, face, run, u, i, n, gate, stone, cap, plaster, age, height, out, rng):
    w = .23 if gate else .19
    left, right = max(u-w, -.0) if i == 0 and not run.gate_a else u-w, u+w
    if i == 0:
        left, right = (u-w+.04, u+w+.04) if run.gate_a else (u, u+2*w)
    if i == n:
        left, right = (u-w-.04, u+w-.04) if run.gate_b else (u-2*w, u)
    g = np.concatenate([ground_line(ctx, face, (left, right), d) for d in (-w, w)])
    low = float(g.min())-.12
    top = float(g.max()) + height + (.32 if gate else .1)
    color = aged(stone if not gate else plaster, age*.5, rng)
    block(face, left, right, low, top, w, -w, color, foot=tint(color, .6), top=False)
    block(face, left-.035, right+.035, top, top+.07, w+.035, -w-.035, aged(cap, age*.4, rng))
    if gate:
        block(face, left+.03, right-.03, top+.07, top+.16, w-.03, -w+.03, tint(cap, .92))
    out.append(box(face, left-.04, right+.04, -w-.04, w+.04))


def plaster_return(ctx, face, run, u, start, plaster, cap, age, height, out, rng):
    """A short rendered wing that turns back into the plot and frames the gate."""
    sign = 1 if start else -1
    a = face.xz(u + sign*.04, -.23)
    for length in (1.35, 1.0, .7):
        b = face.xz(u + sign*.04, -.23-length)
        if not ctx.free_area.covers(sh.LineString((a, b)).buffer(.15)):
            continue
        wing = Wall(a, b, face.batches)
        # Depth +d on the wing faces the gate opening.
        if sign < 0:
            wing = Wall(b, a, face.batches)
        us = np.linspace(0, length, 4)
        g = np.concatenate([ground_line(ctx, wing, us, d) for d in (-.15, .15)])
        low, top = float(g.min())-.12, float(g.max())+height+.12
        c = aged(plaster, age*.5, rng)
        block(wing, 0, length, low, top, .11, -.11, c, foot=tint(c, .7), top=False)
        block(wing, -.02, length+.02, top, top+.06, .15, -.15, aged(cap, age*.4, rng))
        out.append(box(wing, -.03, length+.03, -.16, .16))
        return


# Garden edges ---------------------------------------------------------------

LEAVES = ('5f7d3e', '4f6f35', '879a4b', '35553a', '8a9a8a', '6b4d5c', '9aa86a', '41613d')
FLOWERS = ('f2f0e6', 'e7c34f', 'b59ad6', 'd2574f', 'e59a5e', 'f0b7c9')
TIMBER = ('6b5541', '5c4a3a', '7a6550')
EDGINGS = ('9a5440', '7d7466', 'a39b8a')     # brick, concrete, dry stone


def garden_run(ctx, face, run, out, rng_plot):
    """Task 37: kerb edging, a soil bed rising to the plot and mixed planting."""
    prng = random.Random(run.plot)
    style = run.plot % 3
    age = prng.uniform(.1, 1)
    rng = random.Random(f'{run.station:.2f}')
    depth = None
    for inset in (.02, .25, .5):
        left = .3 if run.gate_a else inset
        right = run.length-(.3 if run.gate_b else inset)
        if right-left < .6:
            return
        for d in (1.25, 1.0, .75, .5):
            shape = sh.Polygon([face.xz(left, .15), face.xz(right, .15), face.xz(right, -d),
                                face.xz(left, -d)])
            if ctx.free_area.covers(shape):
                depth = d
                break
        if depth:
            break
    if depth is None:
        return
    out.append(box(face, left, right, -depth, .15))
    kerb = (.17, .24, .26)[style] + prng.uniform(-.03, .03)
    rise = prng.uniform(.12, .26)
    # Edging: brick on edge, timber sleepers or irregular dry stone.
    u = left
    while u < right-.02:
        w = (.105, rng.uniform(1.0, 1.4), rng.uniform(.22, .45))[style]
        v = min(right, u+w)
        g = ground_line(ctx, face, (u, v), .05)
        g2 = ground_line(ctx, face, (u, v), -.12)
        lo = float(min(g.min(), g2.min()))-.08
        hi = float(max(g.max(), g2.max()))+kerb*(rng.uniform(.75, 1.05) if style == 2 else 1)
        if style == 0:
            c = aged(EDGINGS[0], age, rng)
        elif style == 1:
            c = aged(TIMBER[prng.randrange(3)], age, rng)
        else:
            c = aged(EDGINGS[2 if rng.random() < .7 else 1], age, rng)
        block(face, u+.004, v-.004, lo, hi, .13, -.13, c, foot=tint(c, .7))
        if style == 1 and kerb > .2:
            face.panel(u+.004, v-.004, (lo+hi)/2-.006, (lo+hi)/2+.006, .131, tint(c, .6))
        u = v
    # Soil bed rising from behind the edging to the plot, then a short drop.
    us = np.linspace(left, right, max(2, math.ceil((right-left)/.6))+1)
    ds = np.array([-.14, -.14-(depth-.14)*.6, -depth])
    pts = np.array([[face.xz(u, d) for d in ds] for u in us])
    g = ctx.ground(pts.reshape(-1, 2)).reshape(len(us), len(ds))
    lift = np.array([kerb-.04, kerb-.04+rise, rise*.5])
    soil = aged('5a4a3a', .2, rng)
    y = g + lift
    for k in range(len(us)-1):
        for j in range(len(ds)-1):
            p = [(*pts[k, j], y[k, j]), (*pts[k+1, j], y[k+1, j]),
                 (*pts[k+1, j+1], y[k+1, j+1]), (*pts[k, j+1], y[k, j+1])]
            p = [(x, yy, z) for x, z, yy in p]
            shade = tint(soil, .9+.1*j)
            oriented(face.lime, (p[0], p[1], p[2]), shade, (0, 1, 0))
            oriented(face.lime, (p[0], p[2], p[3]), shade, (0, 1, 0))
    # Back lip down into the lawn, and the two short ends.
    for k in range(len(us)-1):
        top0, top1 = y[k, -1], y[k+1, -1]
        a0, a1 = pts[k, -1], pts[k+1, -1]
        q = [(a0[0], g[k, -1]-.06, a0[1]), (a1[0], g[k+1, -1]-.06, a1[1]),
             (a1[0], top1, a1[1]), (a0[0], top0, a0[1])]
        back = (-face.tz, 0, face.tx)
        oriented(face.lime, (q[0], q[1], q[2]), tint(soil, .75), back)
        oriented(face.lime, (q[0], q[2], q[3]), tint(soil, .75), back)
    for k, s in ((0, -1), (len(us)-1, 1)):
        ring = [(pts[k, j][0], y[k, j], pts[k, j][1]) for j in range(len(ds))]
        base = [(pts[k, j][0], g[k, j]-.06, pts[k, j][1]) for j in range(len(ds))]
        out_dir = (s*face.tx, 0, s*face.tz)
        for j in range(len(ds)-1):
            oriented(face.lime, (base[j], base[j+1], ring[j+1]), tint(soil, .7), out_dir)
            oriented(face.lime, (base[j], ring[j+1], ring[j]), tint(soil, .7), out_dir)
    # Mixed underplanting: two rows of varied clumps, a few low shrubs.
    palette = prng.sample(LEAVES, 4)
    bloom = prng.sample(FLOWERS, 2)
    for row, dd in enumerate((-.32, -.14-(depth-.14)*.55, -depth+.25)):
        if dd < -depth+.2 or (row == 2 and depth < .9):
            continue
        u = left+.25+rng.uniform(0, .2)
        while u < right-.25:
            surf = float(np.interp(dd, ds[::-1], (np.interp(u, us, y[:, 2]),
                                                  np.interp(u, us, y[:, 1]),
                                                  np.interp(u, us, y[:, 0]))))
            room = min(u-left, right-u, dd+depth, -.14-dd)-.03
            if rng.random() < (.16 if row else .08) and room > .2:
                shrub(face, u, dd, surf, min(room, .3), rng, palette)
                u += rng.uniform(.7, 1.0)
            else:
                clump(face, u, dd, surf, rng, palette, bloom)
                u += rng.uniform(.26, .42)
    details(ctx, face, run, left, right, depth, style, age, prng, rng, out)


def clump(face, u, d, y, rng, palette, bloom):
    rise = rng.uniform(.14, .42)
    leaf = rng.choice(palette)
    count = rng.choice((5, 6, 7))
    for k in range(count):
        angle = math.tau*k/count + rng.uniform(-.3, .3)
        cx, cz = math.cos(angle), math.sin(angle)
        r = rng.uniform(.1, .16)
        p = face.at(u, y-.02, d)
        q = face.at(u+.5*r*cx+.35*r*cz, y+.6*rise, d+.5*r*cz-.35*r*cx)
        s = face.at(u+r*cx, y+rise*rng.uniform(.55, .95), d+r*cz)
        t = face.at(u+.5*r*cx-.35*r*cz, y+.64*rise, d+.5*r*cz+.35*r*cx)
        c = tint(leaf, rng.uniform(.82, 1.12))
        face.lime.face((p, q, s), tint(c, .88))
        face.lime.face((p, s, t), c)
    if rng.random() < .45:
        top = y+rise*.95
        color = tint(rng.choice(bloom), rng.uniform(.88, 1.1))
        for k in range(4):
            a = math.tau*k/4 + rng.uniform(0, .6)
            x, z = .06*math.cos(a), .06*math.sin(a)
            p = face.at(u, top+.03, d)
            q = face.at(u+x, top-.01, d+z)
            r_ = face.at(u-z*.6+x*.4, top-.005, d+x*.6+z*.4)
            oriented(face.lime, (p, q, r_), color, (0, 1, 0))


def shrub(face, u, d, y, limit, rng, palette):
    """Clipped low shrub: a lumpy eight-sided mound, wider than tall."""
    r = rng.uniform(.18, limit)
    h = r*rng.uniform(.95, 1.5)
    color = tint(rng.choice(palette), rng.uniform(.75, .95))
    jitter = [rng.uniform(.88, 1.06) for _ in range(8)]
    levels = ((-.04, .92), (.5*h, 1.0), (.85*h, .66))
    rings = [[(u+k*r*j*math.cos(math.tau*i/8), d+k*r*j*math.sin(math.tau*i/8), y+dy)
              for i, j in enumerate(jitter)] for dy, k in levels]
    apex = face.at(u, y+h, d)
    for lo, hi, shade in ((rings[0], rings[1], .8), (rings[1], rings[2], .92)):
        for i in range(8):
            a, b = lo[i], lo[(i+1) % 8]
            c, e = hi[(i+1) % 8], hi[i]
            outward = np.subtract(face.at((a[0]+b[0])/2, 0, (a[1]+b[1])/2), face.at(u, 0, d))
            outward[1] = .3 if shade > .9 else 0
            quad = [face.at(p[0], p[2], p[1]) for p in (a, b, c, e)]
            oriented(face.lime, quad[:3], tint(color, shade), outward)
            oriented(face.lime, (quad[0], quad[2], quad[3]), tint(color, shade), outward)
    for i in range(8):
        a, b = rings[2][i], rings[2][(i+1) % 8]
        oriented(face.lime, (face.at(a[0], a[2], a[1]), face.at(b[0], b[2], b[1]), apex),
                 color, (0, 1, 0))


def details(ctx, face, run, left, right, depth, style, age, prng, rng, out):
    """Modest boundary details: posts and wire, a pair of pots, a bird box."""
    wood = aged(TIMBER[run.plot % 3], age, rng)
    if style == 1 or (style == 2 and prng.random() < .5):
        # Old post-and-wire fence at the back of the bed.
        d = -depth+.12
        posts = np.linspace(left+.1, right-.1, max(2, round((right-left)/1.8)+1))
        tops = []
        for u in posts:
            g = ctx.ground([face.xz(u, d)])[0]
            lean = rng.uniform(-.03, .03)
            block(face, u-.045+lean, u+.045+lean, g-.1, g+.95, d+.045, d-.045, wood,
                  foot=tint(wood, .6))
            tops.append(g)
        for k, (u0, u1) in enumerate(zip(posts, posts[1:])):
            for level in (.45, .85):
                y0, y1 = tops[k]+level, tops[k+1]+level
                p0, p1 = face.at(u0, y0, d+.05), face.at(u1, y1, d+.05)
                p2, p3 = face.at(u1, y1+.012, d+.05), face.at(u0, y0+.012, d+.05)
                face.lime.face((p0, p3, p2, p1) if False else (p0, p1, p2), '5e5e58')
                face.lime.face((p0, p2, p3), '5e5e58')
    gates = [(left, 1)] if run.gate_a else []
    gates += [(right, -1)] if run.gate_b else []
    for u, s in gates:
        # Timber gate post pair on the bed corner, without a gate leaf.
        for dd in (-.1, -.45):
            g = ctx.ground([face.xz(u+s*.08, dd)])[0]
            block(face, u+s*.08-.055, u+s*.08+.055, g-.1, g+1.05, dd+.055, dd-.055, wood,
                  foot=tint(wood, .6))
            block(face, u+s*.08-.07, u+s*.08+.07, g+1.05, g+1.09, dd+.07, dd-.07, tint(wood, .8))
    if prng.random() < .5 and right-left > 2.5:
        # Two terracotta pots at the bed end nearest the road.
        for k, (uu, r) in enumerate(((left+.35, .17), (left+.75, .13))):
            g = float(ctx.ground([face.xz(uu, -.45)])[0]) + .05
            pot(face, uu, -.45, g, r, aged('b86a45', age*.6, rng))
    if run.plot % 5 == 0 and right-left > 3:
        # Bird box on a slim post behind the planting.
        u, d = (left+right)/2, -depth+.3
        g = float(ctx.ground([face.xz(u, d)])[0])
        block(face, u-.035, u+.035, g-.1, g+1.45, d+.035, d-.035, wood, foot=tint(wood, .6))
        c = aged('8f7556', age, rng)
        block(face, u-.11, u+.11, g+1.45, g+1.72, d+.1, d-.1, c, foot=tint(c, .9), top=False)
        saddle(face, u-.14, u+.14, g+1.72, .14, tint(wood, .8))
        face.panel(u-.025, u+.025, g+1.6, g+1.65, d+.101, '1d1a16')


def pot(face, u, d, y, r, color):
    n = 8
    for k in range(n):
        a0, a1 = math.tau*k/n, math.tau*(k+1)/n
        lo = [face.at(u+.75*r*math.cos(a), y-.05, d+.75*r*math.sin(a)) for a in (a0, a1)]
        hi = [face.at(u+r*math.cos(a), y+1.4*r, d+r*math.sin(a)) for a in (a0, a1)]
        outward = np.subtract(face.at(u+math.cos((a0+a1)/2), 0, d+math.sin((a0+a1)/2)),
                              face.at(u, 0, d))
        oriented(face.lime, (lo[0], lo[1], hi[1]), color, outward)
        oriented(face.lime, (lo[0], hi[1], hi[0]), tint(color, .95), outward)
        oriented(face.lime, (hi[0], hi[1], face.at(u, y+1.2*r, d)), '4a3b2c', (0, 1, 0))


# --------------------------------------------------------------------------
# Build and checks


def build(ctx=None):
    ctx = ctx or Context()
    runs, free = layout(ctx)
    groups = {'stone': defaultdict(Batch), 'garden': defaultdict(Batch)}
    boxes = {'stone': [], 'garden': []}
    ends = []
    for run in runs:
        ctx.free_area = free[run.zone]
        face = Wall(run.a, run.b, groups[run.kind])
        mine = []
        (stone_run if run.kind == 'stone' else garden_run)(ctx, face, run, mine, None)
        run.boxes = mine
        boxes[run.kind].extend(mine)
    meshes = []
    for kind, name in (('stone', 'Konvářce stone frontage'), ('garden', 'Konvářce garden edges')):
        record = groups[kind][LIME].export((kind, 0), LIME)
        record['name'] = name
        meshes.append(record)
    count = sum(len(m['indices'])//3 for m in meshes)
    if count > BUDGET:
        raise ValueError(f'Konvářce layer over budget: {count} triangles')
    return ctx, runs, boxes, meshes


def check_geometry(ctx, runs, boxes, meshes):
    """Clearances, ground fit and containment. Returns a summary dict."""
    rows = boxes['stone'] + boxes['garden']
    shapes = rectangles(rows)
    footprint = sh.union_all(shapes)
    report = {}
    # Every vertex lies inside the declared footprints.
    shell = footprint.buffer(.002)
    sh.prepare(shell)
    for m in meshes:
        v = m['positions']
        if not sh.contains_xy(shell, v[:, 0], v[:, 2]).all():
            raise ValueError(f'{m["name"]} extends outside its footprints')
    # Nothing on paving: test the installed paving triangles themselves.
    paving = np.concatenate(list(ctx.paving.values()))
    tree = sh.STRtree(sh.polygons(paving[:, :, [0, 2]].astype(float)))
    near = tree.query(footprint.buffer(CLEAR), predicate='intersects')
    if len(near):
        raise ValueError(f'{len(near)} paving triangles within {CLEAR} m of the layer')
    report['paving_clearance_m'] = round(float(min(
        sh.distance(footprint, sh.union_all(sh.polygons(paving[tree.query(footprint.buffer(3))]
                                                        [:, :, [0, 2]].astype(float)))), 99)), 3)
    report['route_clearance_m'] = round(float(sh.distance(footprint, ctx.route)), 3)
    report['building_clearance_m'] = round(float(sh.distance(footprint, ctx.buildings)), 3)
    report['obstacle_clearance_m'] = round(float(sh.distance(footprint, ctx.obstacles)), 3)
    report['approach_clearance_m'] = round(float(sh.distance(footprint, ctx.approaches)), 3)
    if report['approach_clearance_m'] < APPROACH_GAP - .2:
        raise ValueError('Layer blocks a door or garage approach')
    report['side_road_sight_clear_m'] = round(float(sh.distance(footprint, ctx.sight.buffer(-SIGHT))), 3)
    walls = rectangles(ctx.walls[sh.intersects(rectangles(ctx.walls), footprint.buffer(5))].tolist())
    if len(walls) and sh.intersects(footprint, sh.union_all(walls)):
        raise ValueError('Layer overlaps an installed collision box')
    if report['route_clearance_m'] < 4.5 or report['building_clearance_m'] < HOUSE_GAP - .01:
        raise ValueError(f'Clearance failure {report}')
    if report['obstacle_clearance_m'] < OBSTACLE_GAP - .25:
        raise ValueError(f'Too close to an existing object {report}')
    # Other installed packs: no garden, bank, fixture or house vertex inside.
    for name in ('Gardens', 'Bank', 'Fixtures', 'Houses'):
        hits = 0
        for m in read_pack(RES/f'{name}.bytes'):
            p = m['positions']
            sel = sh.contains_xy(footprint.buffer(.2), p[:, 0], p[:, 2])
            hits += int(sel.sum())
        report[f'{name.lower()}_vertices_inside'] = hits
        if hits:
            raise ValueError(f'{name} geometry inside the Konvářce footprints')
    # Ground fit: every footprint corner, every vertex's local ground.
    corners = sh.get_coordinates(sh.boundary(shapes))
    report['ground_samples'] = len(corners)
    lowest = []
    for m in meshes:
        v = m['positions'].astype(float)
        g = ctx.ground(v[:, [0, 2]])
        lowest.append(float((v[:, 1]-g).min()))
        report[m['name']+' lowest below ground m'] = round(-float((v[:, 1]-g).min()), 3)
    # Gate clearance: free width between consecutive dressed runs, at gates and other gaps.
    gaps, openings = [], []
    ordered = [r for r in sorted(runs, key=lambda r: r.station) if r.boxes]
    for r0, r1 in zip(ordered, ordered[1:]):
        if r0.zone != r1.zone:
            continue
        a, b = sh.union_all(rectangles(r0.boxes)), sh.union_all(rectangles(r1.boxes))
        width = round(float(a.distance(b)), 2)
        if (r0.gate_a or r0.gate_b) and (r1.gate_a or r1.gate_b):
            gaps.append(width)
        elif width > 1:
            openings.append([round((r0.station+r1.station)/2), width])
    report['gate_openings_m'] = gaps
    report['other_openings_station_width_m'] = openings
    report['triangles'] = {m['name']: len(m['indices'])//3 for m in meshes}
    report['batches'] = len(meshes)
    report['runs'] = Counter(r.kind for r in runs)
    report['run_length_m'] = {k: round(sum(r.length for r in runs if r.kind == k), 1)
                              for k in ('stone', 'garden')}
    report['plots'] = {k: len({r.plot for r in runs if r.kind == k}) for k in ('stone', 'garden')}
    report['styles'] = {k: sorted({r.plot % (4 if k == 'stone' else 3) for r in runs if r.kind == k})
                        for k in ('stone', 'garden')}
    report['ends'] = ends_report(ctx, runs, meshes)
    return report


def ends_report(ctx, runs, meshes):
    """Ground under and lowest geometry at both ends of every run."""
    verts = np.concatenate([m['positions'] for m in meshes]).astype(float)
    tree = sh.STRtree(sh.points(verts[:, [0, 2]]))
    worst_float, worst_top = 0., 99.
    for r in runs:
        for p in (r.a, r.b):
            idx = tree.query(sh.Point(p).buffer(.35))
            if not len(idx):
                continue
            g = ctx.ground([p])[0]
            low = verts[idx, 1].min()
            worst_float = max(worst_float, low-g)
            worst_top = min(worst_top, verts[idx, 1].max()-g)
    if worst_float > 0:
        raise ValueError(f'A run end floats {worst_float:.3f} m above the grass')
    return dict(max_end_float_m=round(float(worst_float), 3),
                min_end_height_above_grass_m=round(float(worst_top), 3))


def read_pack(path):
    data = gzip.decompress(Path(path).read_bytes())
    magic, size = struct.unpack_from('<4sI', data)
    if magic != b'PD01':
        raise ValueError('Expected PD01')
    header = json.loads(data[8:8+size])
    offset, out = 8+size, []
    for b in header['batches']:
        nv, ni = b['nv'], b['ni']
        pos = np.frombuffer(data, '<f4', nv*3, offset).reshape(-1, 3)
        offset += nv*12
        nrm = np.frombuffer(data, '<f4', nv*3, offset).reshape(-1, 3)
        offset += nv*12
        uv = col = None
        if b['hasUV']:
            uv = np.frombuffer(data, '<f4', nv*2, offset).reshape(-1, 2)
            offset += nv*8
        if b['hasColor']:
            col = np.frombuffer(data, 'u1', nv*4, offset).reshape(-1, 4)
            offset += nv*4
        idx = np.frombuffer(data, '<u4', ni, offset)
        offset += ni*4
        out.append(dict(b, positions=pos, normals=nrm, uvs=uv, colors=col, indices=idx))
    if offset != len(data):
        raise ValueError('Trailing bytes in PD01')
    return out


def write_all(meshes, boxes, pack, proposed):
    write_pack(pack, meshes)
    rows = {'note': 'Proposed only. Not read by the runtime or street.py. Same convention as '
                    'garden-collisions.json: x, z, half width, half length, yaw degrees.',
            'stone': boxes['stone'], 'garden': boxes['garden']}
    proposed.write_text(json.dumps(rows, separators=(',', ':'))+'\n', encoding='utf-8')


def main():
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('--check', action='store_true', help='rebuild and compare byte for byte')
    cli.add_argument('--report', action='store_true', help='print the clearance and fit report')
    args = cli.parse_args()
    ctx, runs, boxes, meshes = build()
    report = check_geometry(ctx, runs, boxes, meshes)
    if args.report or not args.check:
        print(json.dumps(report, indent=1, ensure_ascii=False, default=dict))
    if args.check:
        with tempfile.TemporaryDirectory() as folder:
            pack, proposed = Path(folder)/PACK.name, Path(folder)/PROPOSED.name
            write_all(meshes, boxes, pack, proposed)
            if gzip.decompress(pack.read_bytes()) != gzip.decompress(PACK.read_bytes()):
                raise SystemExit('Rebuild ' + str(PACK))
            if proposed.read_bytes() != PROPOSED.read_bytes():
                raise SystemExit('Rebuild ' + str(PROPOSED))
        print('Matches', PACK.name, 'and', PROPOSED.name)
    else:
        write_all(meshes, boxes, PACK, PROPOSED)


if __name__ == '__main__':
    main()
