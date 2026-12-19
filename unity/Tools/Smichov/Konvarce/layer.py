#!/usr/bin/env python3
"""Tasks 36-38 and 47-49: front gardens along Na Konvářce.

© OpenStreetMap contributors via Protomaps, ODbL 1.0. See README.md.

Reads the gaps found by frontage.py (task 35) and dresses them with
individual front gardens rather than one continuous barrier:

* both sides of the climb, stations 2108-2234 m: plots of 4-11 m separated
  by open lawn. Each plot is a planted bed, a low clipped hedge, a short
  stone wall (at most 4.6 m, framing the mapped paths and the garage) or
  left open, with its own setback, depth, taper and finish. The trunks at
  2144 and 2201 m stand in 6 m openings (tasks 36 and 47);
* right of the descent, stations 2333-2363 m and 2400-2427 m: garden edges,
  sloping soil beds, mixed low planting and a few modest domestic details,
  in plots with openings (tasks 37 and 48).

Only hard parts (stone, edging, posts, pots) get collision boxes.
Planting and hedges are listed as passable extents in passable.json.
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

import foliage  # noqa: E402
from buildings import Batch, City, LIME, Wall, tint  # noqa: E402
from gardens import plots  # noqa: E402
from geometry import RES, samples, write_pack  # noqa: E402
from surfaces import layer, make_layers, polygon  # noqa: E402

PACK = RES / 'Konvarce.bytes'
PROPOSED = HERE / 'proposed-collisions.json'
PASSABLE = HERE / 'passable.json'
GAPS = HERE / 'gaps.csv'

# Which task-35 gaps are dressed, and how. The left window (ranks 1-3) is
# mirrored on the right so both directions of 2108-2234 m are assessed.
WINDOWS = (('left', '1', 'mixed'), ('left', '2', 'mixed'), ('left', '3', 'mixed'),
           ('right', '1', 'garden'), ('right', '2', 'garden'))
MIRROR = 'planting'   # right side over the merged left window
PAD = 1.0             # metres beyond each surveyed gap end
BAND = 9.0            # boundary must lie within this distance of the drive line
EDGE = .62            # boundary centre line behind the outer paving edge
GATE_TRIM = .35       # extra set-back of a run end where a path or drive crosses
SIGHT = 5.0           # kept clear of side carriageways for junction sight lines
OBSTACLE_GAP = .6     # clearance of any new geometry to existing collision boxes
HOUSE_GAP = .9        # clearance to mapped building footprints
APPROACH_GAP = .35    # clearance to inferred door and garage approaches (gardens.plots)
CLEAR = .3            # minimum footprint clearance to any paving triangle
BUDGET = 60000        # triangles for the whole pack
# Walking clearance between a new solid box and any other solid box. The
# player's body spans 0.56 m (Astra, issue #7 comment 7772614788); 0.17 m
# per shoulder for turning is an estimate, not a measured value.
BODY = .56
PASSAGE = BODY + 2*.17
TREES = (2144, 2201)  # trunks about 11 m left of the drive line (task 35)
TREE_OPEN = 3.0       # no new geometry within this many stations of those trunks
WALL_MAX = 4.6        # longest stone wall plot
OPENING = (1.0, 2.2)  # open lawn between neighbouring plots (> PASSAGE)
ROW_GAP = 1.0         # a second, parallel row is dropped within this station margin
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


def neighbours(walls):
    """Keep installed neighbours but exclude our own last bake, once.

    The layer needs Ground.bytes for the grass height. After street.py
    incorporates this pack, fitting against all obstacles would include
    the previous generation of each wall in its own clearance test.
    """
    if not PROPOSED.exists():
        return walls
    source = json.loads(PROPOSED.read_text(encoding='utf-8'))
    own = {r.tobytes() for r in np.asarray(source['stone'] + source['garden'] + source.get('walls', []),
                                           dtype='<f4').reshape(-1, 5)}
    kept = []
    for wall in walls:
        key = wall.tobytes()
        if key in own:
            own.remove(key)
        else:
            kept.append(wall)
    return np.asarray(kept, dtype='<f4').reshape(-1, 5)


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
    treat: str = 'bed'
    boxes: list = field(default_factory=list)
    soft: list = field(default_factory=list)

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
    result += [('right', MIRROR, s0, s1) for side, kind, s0, s1 in merged if side == 'left']
    return sorted(result, key=lambda w: (w[0], w[2]))


class Context:
    def __init__(self, *, window_override=None, keep=neighbours):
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
        self.windows = windows(self.route) if window_override is None else window_override
        area = sh.union_all([substring(self.route, s0, s1) for _, _, s0, s1 in self.windows]).buffer(25)
        self.ground = Surface(grass, area)
        # Every installed solid box near the layer (PG01 obstacle rows and the
        # collision sources): new solids keep PASSAGE from these.
        walls = rectangles(keep(self.walls).tolist())
        self.hard = sh.union_all([self.obstacles, *walls[sh.intersects(walls, area)]])
        sh.prepare(self.hard)
        # The two trunks that split the left gaps: open bands either side.
        trunks = []
        for b in layer('foliage-collisions'):
            p = sh.Point(b[0], b[1])
            s = self.route.project(p)
            if any(abs(s-t) < 1.5 for t in TREES) and self.route.distance(p) < 13:
                trunks.append((s, p))
        self.trunks = trunks
        self.tree_bands = sh.union_all([substring(self.route, s-TREE_OPEN, s+TREE_OPEN)
                                        .buffer(BAND+4, cap_style='flat') for s, _ in trunks])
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
        wide = line.buffer(14 if side == 'left' else -14, single_sided=True)
        trees = sh.union_all([substring(ctx.route, s-TREE_OPEN, s+TREE_OPEN).buffer(BAND+4, cap_style='flat')
                              for s, p in ctx.trunks if wide.contains(p)])
        free = (grass.intersection(zone).intersection(ctx.residential.buffer(.5))
                .difference(ctx.buildings.buffer(HOUSE_GAP, quad_segs=3))
                .difference(ctx.obstacles.buffer(OBSTACLE_GAP, quad_segs=3))
                .difference(ctx.closed).difference(ctx.sight)
                .difference(ctx.approaches.buffer(APPROACH_GAP, quad_segs=3))
                .difference(trees))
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
    runs = single_row(ctx, runs)
    runs.sort(key=lambda r: r.station)
    # Join consecutive runs into chains and find gates.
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
                d = np.subtract(run.b, run.a)/run.length
                if end == 'a':
                    run.a = tuple(np.add(run.a, d*GATE_TRIM))
                else:
                    run.b = tuple(np.subtract(run.b, d*GATE_TRIM))
        result.extend(plots_of(ctx, [r for r in chain if r.length > .05]))
    for run in result:
        if run.zone[0] == 'right':
            # Keep +d on the street side: walls on the right run against travel.
            run.a, run.b, run.gate_a, run.gate_b = run.b, run.a, run.gate_b, run.gate_a
    if not result:
        raise ValueError('No Konvářce frontage')
    return result, free_by_side


def span(ctx, run):
    s = sorted((ctx.route.project(sh.Point(run.a)), ctx.route.project(sh.Point(run.b))))
    return s[0], s[1]


def single_row(ctx, runs):
    """One row per side: where two boundary candidates follow near-parallel
    edges (a path or drive beside the pavement), keep the one nearer the road
    and cut the other back by ROW_GAP from its station range."""
    def offset(r):
        return (ctx.route.distance(sh.Point(r.a)) + ctx.route.distance(sh.Point(r.b)))/2
    kept = []
    for r in sorted(runs, key=offset):
        lo, hi = span(ctx, r)
        pieces = [(lo, hi)]
        for k in kept:
            if k.zone != r.zone:
                continue
            k0, k1 = span(ctx, k)
            if min(hi, k1)-max(lo, k0) < .5:
                continue            # neighbours along one edge only touch
            k0, k1 = k0-ROW_GAP, k1+ROW_GAP
            pieces = [p for a, b in pieces for p in ((a, min(b, k0)), (max(a, k1), b)) if p[1]-p[0] > 0]
        if not pieces:
            continue
        a, b = max(pieces, key=lambda p: p[1]-p[0])
        if (a, b) != (lo, hi):
            sa, sb = ctx.route.project(sh.Point(r.a)), ctx.route.project(sh.Point(r.b))
            def at(t):
                f = (t-sa)/(sb-sa)
                return (r.a[0]+(r.b[0]-r.a[0])*f, r.a[1]+(r.b[1]-r.a[1])*f)
            r = Run(r.kind, at(a), at(b), (a+b)/2, 0, zone=r.zone)
        if r.length >= 1.2:
            kept.append(r)
    return kept


# Treatments of a plot. Stone only frames gates; the rest is planting or lawn.
CYCLES = {'mixed': ('bed', 'hedge', 'open', 'bed', 'hedge'),
          'planting': ('bed', 'hedge', 'open'),
          'garden': ('bed',)}
LENGTHS = {'wall': (3.2, WALL_MAX), 'bed': (4.5, 9.5), 'hedge': (4.0, 8.0), 'open': (2.5, 5.0)}


def cut(chain, u0, u1):
    """Pieces of a chain between distances u0 and u1 along it."""
    out, c = [], 0.
    for r in chain:
        a, b = max(u0, c), min(u1, c+r.length)
        if b-a > .05:
            d = np.subtract(r.b, r.a)/r.length
            out.append(Run(r.kind, tuple(np.add(r.a, d*(a-c))), tuple(np.add(r.a, d*(b-c))),
                           r.station, 0, zone=r.zone))
        c += r.length
    return out


def plots_of(ctx, chain):
    """Split one boundary chain into individual gardens with lawn between.

    Plots adjacent to a path, drive or garage approach on the mixed (left)
    side become short stone walls whose piers frame the opening; the others
    follow a seeded cycle of bed, hedge and open lawn. Each plot carries its
    own seed for finish, setback, depth and taper."""
    first, last = chain[0], chain[-1]
    kind = first.kind
    total = sum(r.length for r in chain)
    rng = random.Random(f'plot {first.station:.0f} {kind}')
    cycle = list(CYCLES[kind])
    rng.shuffle(cycle)
    plan = []                       # (u0, u1, treatment)
    start, end = 0., total
    if kind == 'mixed' and last.gate_b and total > 2.5:
        length = min(rng.uniform(*LENGTHS['wall']), total)
        plan.append((total-length, total, 'wall'))
        end = total-length-rng.uniform(*OPENING)
    if kind == 'mixed' and first.gate_a and end > 2.5:
        length = min(rng.uniform(*LENGTHS['wall']), end)
        plan.append((0., length, 'wall'))
        start = length+rng.uniform(*OPENING)
    k, previous = rng.randrange(len(cycle)), None
    u = start
    while end-u > 1.2:
        treat = cycle[k % len(cycle)]
        k += 1
        if treat == previous and len(set(cycle)) > 1:
            continue
        length = rng.uniform(*LENGTHS[treat])
        if end-u-length < 2.5:
            length = end-u
        plan.append((u, u+length, treat))
        previous = treat
        u += length + rng.uniform(*OPENING)
    result = []
    for u0, u1, treat in sorted(plan):
        pieces = cut(chain, u0, u1)
        plot = rng.randrange(1 << 20)
        for i, r in enumerate(pieces):
            r.plot = plot
            r.treat = treat
            r.gate_a = i == 0 and u0 == 0 and first.gate_a
            r.gate_b = i == len(pieces)-1 and u1 == total and last.gate_b
            if r.length >= 1.2 and treat != 'open':
                result.append(r)
    return result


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


def passable(ctx, row):
    """A new solid box keeps a walking passage to every installed solid."""
    return float(rectangles([row])[0].distance(ctx.hard)) >= PASSAGE


def in_window(ctx, shape, face):
    """All corners project into this window, and back corners onto the same
    stretch as the front edge (a bed may not wrap a junction or a bend)."""
    s0, s1 = ctx.window
    pts = sh.get_coordinates(shape)
    st = np.array([ctx.route.project(sh.Point(p)) for p in pts])
    if st.min() < s0-.5 or st.max() > s1+.5:
        return False
    front = [ctx.route.project(sh.Point(face.xz(u, 0))) for u in (0, face.length)]
    return st.max()-st.min() <= abs(front[1]-front[0]) + 2.5


def street(face, up=.7):
    """World direction towards the road and slightly up, for one-sided leaves."""
    return (face.tz, up, -face.tx)


def stone_run(ctx, face, run, out, soft, _plants):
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
        if right-left < .3 or not passable(ctx, box(face, left-.02, right+.02, -half-.05, half+.05)):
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
    if not passable(ctx, box(face, left-.04, right+.04, -w-.04, w+.04)):
        return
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
        probe = Wall(a, b, face.batches) if sign > 0 else Wall(b, a, face.batches)
        if not passable(ctx, box(probe, -.03, length+.03, -.16, .16)):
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

LEAVES = ('e5edcd', 'd8e6d3', 'edebbc', 'cbdfc4', 'dce6e0', 'e6d9ce', 'f3e8c1', 'cfe4cc')
FLOWERS = ('fff0d4', 'ffe4aa', 'fff3d8', 'ffd5a9', 'ffe0bc', 'f6e5d8')
TIMBER = ('6b5541', '5c4a3a', '7a6550')
EDGINGS = ('9a5440', '7d7466', 'a39b8a')     # brick, concrete, dry stone


def garden_run(ctx, face, run, out, soft, plants):
    """Tasks 37 and 47-48: kerb edging, a soil bed rising to the plot and mixed planting.

    Each plot has its own depth and taper. Only the edging, posts and pots
    are solid; the edging keeps PASSAGE from every installed solid box, and
    the bed never wraps a bend into the next stretch."""
    prng = random.Random(run.plot)
    style = run.plot % 3
    age = prng.uniform(.1, 1)
    deep = prng.choice((1.55, 1.3, 1.05, .85))
    taper = prng.uniform(.5, 1.)
    flip = prng.random() < .5
    rng = random.Random(f'{run.station:.2f}')
    found = None
    for inset in (.02, .25, .5):
        left = .3 if run.gate_a else inset
        right = run.length-(.3 if run.gate_b else inset)
        while right-left >= .6 and not passable(ctx, box(face, left, right, -.14, .14)):
            # Shorten the end nearer the installed solid.
            near_left = (sh.Point(face.xz(left)).distance(ctx.hard)
                         < sh.Point(face.xz(right)).distance(ctx.hard))
            left, right = (left+.1, right) if near_left else (left, right-.1)
        if right-left < .6:
            continue
        for d in (deep, deep*.8, .75, .5):
            if d > deep:
                continue
            dl, dr = (d, max(.5, d*taper)) if flip else (max(.5, d*taper), d)
            shape = sh.Polygon([face.xz(left, .15), face.xz(right, .15), face.xz(right, -dr),
                                face.xz(left, -dl)])
            if ctx.free_area.covers(shape) and in_window(ctx, shape, face):
                found = left, right, dl, dr, shape
                break
        if found:
            break
    if found is None:
        return False
    left, right, dl, dr, shape = found
    depth = max(dl, dr)

    def depth_at(u):
        return float(np.interp(u, (left, right), (dl, dr)))
    soft.append(('bed', shape))
    out.append(box(face, left, right, -.14, .14))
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
    dep = np.array([depth_at(u) for u in us])
    ds = np.stack([np.full_like(dep, -.14), -.14-(dep-.14)*.6, -dep], axis=1)
    pts = np.array([[face.xz(u, d) for d in row] for u, row in zip(us, ds)])
    g = ctx.ground(pts.reshape(-1, 2)).reshape(len(us), 3)
    lift = np.array([kerb-.04, kerb-.04+rise, rise*.5])
    soil = aged('79634d', .2, rng)
    y = g + lift
    bed_top = []
    for k in range(len(us)-1):
        for j in range(2):
            p = [(*pts[k, j], y[k, j]), (*pts[k+1, j], y[k+1, j]),
                 (*pts[k+1, j+1], y[k+1, j+1]), (*pts[k, j+1], y[k, j+1])]
            p = [(x, yy, z) for x, z, yy in p]
            shade = tint(soil, .90+.075*j+.026*math.sin(1.43*k))
            for triangle in ((p[0], p[1], p[2]), (p[0], p[2], p[3])):
                bed_top.append(triangle)
                oriented(face.lime, triangle, shade, (0, 1, 0))
    # Back lip down into the lawn, and the two short ends.
    back = (-face.tz, 0, face.tx)
    for k in range(len(us)-1):
        top0, top1 = y[k, -1], y[k+1, -1]
        a0, a1 = pts[k, -1], pts[k+1, -1]
        q = [(a0[0], g[k, -1]-.06, a0[1]), (a1[0], g[k+1, -1]-.06, a1[1]),
             (a1[0], top1, a1[1]), (a0[0], top0, a0[1])]
        oriented(face.lime, (q[0], q[1], q[2]), tint(soil, .75), back)
        oriented(face.lime, (q[0], q[2], q[3]), tint(soil, .75), back)
    for k, s in ((0, -1), (len(us)-1, 1)):
        ring = [(pts[k, j][0], y[k, j], pts[k, j][1]) for j in range(3)]
        base = [(pts[k, j][0], g[k, j]-.06, pts[k, j][1]) for j in range(3)]
        out_dir = (s*face.tx, 0, s*face.tz)
        for j in range(2):
            oriented(face.lime, (base[j], base[j+1], ring[j+1]), tint(soil, .7), out_dir)
            oriented(face.lime, (base[j], ring[j+1], ring[j]), tint(soil, .7), out_dir)
    # Mixed underplanting: use the actual top triangles as the root surface.
    bed = Surface(np.asarray(bed_top), shape)
    # Keep the original bed layout random stream so placement of solid posts,
    # pots and other contacts stays the same when the foliage art changes.
    palette = prng.sample(LEAVES, 4)
    bloom = prng.sample(FLOWERS, 2)
    for row, frac in enumerate((None, .55, 1.)):
        u = left+.25+rng.uniform(0, .2)
        while u < right-.25:
            dep_u = depth_at(u)
            dd = (-min(.32, dep_u*.5) if frac is None else
                  -.14-(dep_u-.14)*.55 if frac < 1 else -dep_u+.25)
            if dd < -dep_u+.2 or (row and dep_u < (.7, .9)[row-1]):
                u += .3
                continue
            room = min(u-left, right-u, dd+dep_u, -.14-dd)-.03
            spread = min(.30, sh.Point(face.xz(u, dd)).distance(shape.boundary)-.014)
            if rng.random() < (.16 if row else .08) and room > .2:
                shrub(plants, bed, face, u, dd, min(room, .3), spread, rng, palette)
                u += rng.uniform(.7, 1.0)
            else:
                clump(plants, bed, face, u, dd, spread, rng, palette, bloom)
                u += rng.uniform(.26, .42)
    details(ctx, face, run, left, right, depth_at, style, age, prng, rng, out, bed)


HEDGES = ('d1dec1', 'e0e7ca', 'c5dab8', 'd4e5cf', 'e1e3be')


def planting_spray(mesh, surface, face, u, d, tile, angle, height, width, lean, colour):
    if width < .035:
        return
    x, z = face.xz(u, d)
    y = surface.at(x, z)
    reach = (lean*math.cos(angle), height+.025, lean*math.sin(angle))
    foliage.spray(mesh, tile, (x, y-.025, z), reach, width, angle, colour, curved=True)


def hedge_run(ctx, face, run, out, soft, plants):
    """Low clipped foliage with an irregular top, planted into the lawn."""
    prng = random.Random(run.plot)
    width = prng.uniform(.45, .7)
    height = prng.uniform(.45, .85)
    leaf = HEDGES[prng.randrange(len(HEDGES))]
    left = .3 if run.gate_a else .05
    right = run.length-(.3 if run.gate_b else .05)
    if right-left < 1.0:
        return False
    shape = sh.Polygon([face.xz(left-.03, .03), face.xz(right+.03, .03),
                        face.xz(right+.03, -width-.03), face.xz(left-.03, -width-.03)])
    if not (ctx.free_area.covers(shape) and in_window(ctx, shape, face)):
        return False
    soft.append(('hedge', shape))
    rng = random.Random(f'hedge {run.station:.2f}')
    count = max(3, round((right-left)/.29))
    spacing = (right-left)/count
    for i in range(count):
        u = left+(i+.5+rng.uniform(-.17, .17))*spacing
        d = -width*rng.uniform(.41, .59)
        room = sh.Point(face.xz(u, d)).distance(shape.boundary)-.014
        peak = height*rng.uniform(.77, 1.03)
        for k in range(4):
            angle = (k+.2)*math.pi/4+rng.uniform(-.23, .23)
            colour = tint(leaf, rng.uniform(.87, 1.07))
            tile = 12 if k%3 else 4+i%2
            planting_spray(plants, ctx.ground, face, u, d, tile, angle,
                           peak*rng.uniform(.8, 1.), room*rng.uniform(1.05, 1.32), .14*room, colour)
    return True


def clump(plants, bed, face, u, d, room, rng, palette, bloom):
    rise = rng.uniform(.14, .42)
    leaf = rng.choice(palette)
    count = rng.choice((5, 6, 7))
    for k in range(count):
        angle = math.tau*k/count + rng.uniform(-.3, .3)
        reach = rng.uniform(.1, .16)
        height = rise*rng.uniform(.55, .95)
        colour = tint(leaf, rng.uniform(.82, 1.12))
        if k%2 == 0:
            tile = 14 if k == 0 else (12 if k == 2 else 4)
            planting_spray(plants, bed, face, u, d, tile, angle, height,
                           room*(1.00+1.6*reach), .13*room, colour)
    if rng.random() < .45:
        colour = tint(rng.choice(bloom), rng.uniform(.88, 1.1))
        angles = [math.tau*k/4+rng.uniform(0, .6) for k in range(4)]
        for angle in angles[::2]:
            planting_spray(plants, bed, face, u, d, 15, angle, rise+.054,
                           1.25*room, .16*room, colour)


def shrub(plants, bed, face, u, d, limit, room, rng, palette):
    radius = rng.uniform(.18, limit)
    height = radius*rng.uniform(.95, 1.5)
    colour = tint(rng.choice(palette), rng.uniform(.75, .95))
    jitter = [rng.uniform(.88, 1.06) for _ in range(8)]
    for k in range(4):
        tile = 13 if k == 2 else 12
        angle = k*math.pi/4+jitter[2*k]*.48
        planting_spray(plants, bed, face, u, d, tile, angle, height*jitter[2*k],
                       min(1.32*room, 1.58*radius*jitter[2*k+1]), .13*room, colour)


def details(ctx, face, run, left, right, depth_at, style, age, prng, rng, out, bed):
    """Modest boundary details: posts and wire, a pair of pots, a bird box.
    Posts and pots are solid and get tight boxes; wire is drawn only."""
    wood = aged(TIMBER[run.plot % 3], age, rng)
    if style == 1 or (style == 2 and prng.random() < .5):
        # Old post-and-wire fence at the back of the bed.
        posts = np.linspace(left+.1, right-.1, max(2, round((right-left)/1.8)+1))
        tops, ds = [], []
        posts = [u for u in posts if passable(ctx, box(face, u-.08, u+.08, -depth_at(u)+.07,
                                                       -depth_at(u)+.17))]
        for u in posts:
            d = -depth_at(u)+.12
            g = ctx.ground([face.xz(u, d)])[0]
            lean = rng.uniform(-.03, .03)
            block(face, u-.045+lean, u+.045+lean, g-.1, g+.95, d+.045, d-.045, wood,
                  foot=tint(wood, .6))
            out.append(box(face, u-.08, u+.08, d-.05, d+.05))
            tops.append(g)
            ds.append(d)
        for k, (u0, u1) in enumerate(zip(posts, posts[1:])):
            for level in (.45, .85):
                y0, y1 = tops[k]+level, tops[k+1]+level
                p0, p1 = face.at(u0, y0, ds[k]+.05), face.at(u1, y1, ds[k+1]+.05)
                p2, p3 = face.at(u1, y1+.012, ds[k+1]+.05), face.at(u0, y0+.012, ds[k]+.05)
                oriented(face.lime, (p0, p1, p2), '5e5e58', street(face, up=0))
                oriented(face.lime, (p0, p2, p3), '5e5e58', street(face, up=0))
    gates = [(left, 1)] if run.gate_a else []
    gates += [(right, -1)] if run.gate_b else []
    for u, s in gates:
        # Timber gate post pair on the bed corner, without a gate leaf.
        if not passable(ctx, box(face, u+s*.08-.075, u+s*.08+.075, -.525, -.025)):
            continue
        for dd in (-.1, -.45):
            g = ctx.ground([face.xz(u+s*.08, dd)])[0]
            block(face, u+s*.08-.055, u+s*.08+.055, g-.1, g+1.05, dd+.055, dd-.055, wood,
                  foot=tint(wood, .6))
            block(face, u+s*.08-.07, u+s*.08+.07, g+1.05, g+1.09, dd+.07, dd-.07, tint(wood, .8))
            out.append(box(face, u+s*.08-.075, u+s*.08+.075, dd-.075, dd+.075))
    if (prng.random() < .5 and right-left > 2.5
            and passable(ctx, box(face, left+.17, left+.93, -.63, -.27))):
        # Two terracotta pots at the bed end nearest the road.
        for uu, r in ((left+.35, .17), (left+.75, .13)):
            pot(ctx, bed, face, uu, -.45, r, aged('b86a45', age*.6, rng))
            out.append(box(face, uu-r-.01, uu+r+.01, -.45-r-.01, -.45+r+.01))
    u = (left+right)/2
    d = -depth_at(u)+.3
    if run.plot % 5 == 0 and right-left > 3 and passable(ctx, box(face, u-.15, u+.15, d-.15, d+.15)):
        # Bird box on a slim post behind the planting.
        g = float(ctx.ground([face.xz(u, d)])[0])
        block(face, u-.035, u+.035, g-.1, g+1.45, d+.035, d-.035, wood, foot=tint(wood, .6))
        c = aged('8f7556', age, rng)
        block(face, u-.11, u+.11, g+1.45, g+1.72, d+.1, d-.1, c, foot=tint(c, .9), top=False)
        saddle(face, u-.14, u+.14, g+1.72, .14, tint(wood, .8))
        face.panel(u-.025, u+.025, g+1.6, g+1.65, d+.101, '1d1a16')
        out.append(box(face, u-.15, u+.15, d-.15, d+.15))


def pot_support(ctx, bed, points):
    """Use the raised bed triangles where a pot overhangs its sloping soil."""
    points = np.asarray(points, dtype='<f4').astype(float)
    height = ctx.ground(points)
    on_bed = np.unique(bed.tree.query(sh.points(points), predicate='intersects')[0])
    if len(on_bed):
        height[on_bed] = np.maximum(height[on_bed], bed(points[on_bed]))
    return height


def pot(ctx, bed, face, u, d, r, color):
    n = 8
    angles = np.arange(n)*math.tau/n
    direction = np.column_stack((np.cos(angles), np.sin(angles)))
    base = np.array([face.xz(u+.75*r*x, d+.75*r*z) for x, z in direction])
    lip = np.array([face.xz(u+r*x, d+r*z) for x, z in direction])
    under_base = pot_support(ctx, bed, base)
    support = pot_support(ctx, bed, np.vstack((base, lip, face.xz(u, d))))
    # Keep the rim level, and sink the lower rim slightly into the local soil
    # so the foot remains seated on the tapered bed or the lawn beside it.
    top = float(support.max()) + 1.4*r + .05
    lo = np.column_stack((base[:, 0], under_base-.012, base[:, 1]))
    hi = np.column_stack((lip[:, 0], np.full(n, top), lip[:, 1]))
    for k in range(n):
        j = (k+1) % n
        a0, a1 = math.tau*k/n, math.tau*(k+1)/n
        outward = np.subtract(face.at(u+math.cos((a0+a1)/2), 0, d+math.sin((a0+a1)/2)),
                              face.at(u, 0, d))
        oriented(face.lime, (lo[k], lo[j], hi[j]), color, outward)
        oriented(face.lime, (lo[k], hi[j], hi[k]), tint(color, .95), outward)
        oriented(face.lime, (hi[k], hi[j], face.at(u, top-.2*r, d)), '4a3b2c', (0, 1, 0))


# --------------------------------------------------------------------------
# Build and checks


TREATMENTS = {'wall': stone_run, 'bed': garden_run, 'hedge': hedge_run}


def build(ctx=None):
    ctx = ctx or Context()
    runs, free = layout(ctx)
    groups = {'stone': defaultdict(Batch), 'garden': defaultdict(Batch)}
    boxes = {'stone': [], 'garden': []}
    plants = foliage.Mesh(0, 'LeafCanopy')
    plants.info['name'] = 'Konvářce garden planting'
    for run in runs:
        ctx.free_area = free[run.zone]
        ctx.window = next((w[2], w[3]) for w in ctx.windows if (w[0], round(w[2])) == run.zone)
        group = 'stone' if run.treat == 'wall' else 'garden'
        prng = random.Random(f'setback {run.plot}')
        back = {'wall': 0., 'bed': prng.choice((0., 0., .35, .7, 1.1)),
                'hedge': prng.uniform(.25, .9)}[run.treat]
        run.setback, solid, soft = None, [], []
        for treat in (run.treat, 'bed') if run.treat == 'hedge' else (run.treat,):
            for sb in dict.fromkeys((back, back/2, 0.)):
                base = Wall(run.a, run.b, groups[group])
                face = Wall(base.xz(0, -sb), base.xz(run.length, -sb), groups[group])
                solid, soft = [], []
                if TREATMENTS[treat](ctx, face, run, solid, soft, plants) is not False:
                    run.setback, run.treat = sb, treat
                    break
            if run.setback is not None:
                break
        run.boxes, run.soft = solid, soft
        boxes[group].extend(solid)
    meshes = []
    for kind, name in (('stone', 'Konvářce stone frontage'), ('garden', 'Konvářce garden edges')):
        record = groups[kind][LIME].export((kind, 0), LIME)
        record['name'] = name
        meshes.append(record)
    # Keep the two hard-contact batches first for CameraTops.
    meshes.append(plants.checked())
    count = sum(len(m['indices'])//3 for m in meshes)
    if count > BUDGET:
        raise ValueError(f'Konvářce layer over budget: {count} triangles')
    return ctx, runs, boxes, meshes


def station_range(ctx, shape):
    st = [ctx.route.project(sh.Point(p)) for p in sh.get_coordinates(shape)]
    return min(st), max(st)


def passable_rows(ctx, runs):
    """Planting and hedges carry no collision: their exact extents, by side."""
    rows = []
    for r in sorted(runs, key=lambda r: (r.zone, r.station)):
        for kind, shape in r.soft:
            s0, s1 = station_range(ctx, shape)
            corners = sh.get_coordinates(sh.orient_polygons(shape))[:-1]
            rows.append(dict(kind=kind, side=r.zone[0], plot=r.plot,
                             stations=[round(s0, 2), round(s1, 2)],
                             corners_xz=[[round(float(x), 3), round(float(z), 3)] for x, z in corners]))
    return rows


def openings(ctx, runs):
    """Station ranges on each side with no new geometry at all, the clear
    distance between the geometry either side, and whether solids alone
    leave the same gap. Window ends count as open."""
    out = []
    for side, kind, w0, w1 in ctx.windows:
        zone = (side, round(w0))
        pieces = []
        for r in runs:
            if r.zone != zone:
                continue
            shapes = list(rectangles(r.boxes)) + [shape for _, shape in r.soft]
            for shape in shapes:
                pieces.append((*station_range(ctx, shape), shape))
        pieces.sort(key=lambda p: p[0])
        merged = []
        for a, b, shape in pieces:
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b), merged[-1][2] + [shape])
            else:
                merged.append((a, b, [shape]))
        edges = [(w0, w0, None)] + merged + [(w1, w1, None)]
        for (a0, a1, sa), (b0, b1, sb) in zip(edges, edges[1:]):
            if b0-a1 < PASSAGE:
                continue
            clear = (round(float(sh.union_all(sa).distance(sh.union_all(sb))), 2)
                     if sa and sb else None)
            out.append(dict(side=side, window=[round(w0), round(w1)],
                            stations=[round(a1, 2), round(b0, 2)], clear_m=clear))
    return out


# Openings that must stay: (label, side, station, least clear width in m
# between the geometry either side; None where it runs to a window end).
KEEP_OPEN = (('service drive and garage approach', 'left', 2169, 15.),
             ('garage approach', 'left', 2177.5, 15.),
             ('path gate', 'left', 2220, 3.),
             ('path and garage at the window end', 'left', 2233.5, None),
             ('path to the door on the bank', 'right', 2346, 4.))


def check_geometry(ctx, runs, boxes, meshes):
    """Clearances, ground fit, containment and openings. Returns a summary dict."""
    rows = boxes['stone'] + boxes['garden']
    shapes = rectangles(rows)
    solid = sh.union_all(shapes)
    soft = sh.union_all([shape for r in runs for _, shape in r.soft])
    footprint = sh.union_all([solid, soft])
    report = {}
    # Every vertex lies inside the declared solid boxes or passable extents.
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
    report['solid_to_installed_solid_m'] = round(float(sh.distance(solid, ctx.hard)), 3)
    report['approach_clearance_m'] = round(float(sh.distance(footprint, ctx.approaches)), 3)
    if report['approach_clearance_m'] < APPROACH_GAP - .2:
        raise ValueError('Layer blocks a door or garage approach')
    if report['solid_to_installed_solid_m'] < PASSAGE:
        raise ValueError(f'A new solid box leaves less than {PASSAGE} m to an installed one')
    report['side_road_sight_clear_m'] = round(float(sh.distance(footprint, ctx.sight.buffer(-SIGHT))), 3)
    # Test the soft footprint against the same neighbouring PG01 boxes as
    # the upright solids. Our own previous edges are already in Ground.
    if sh.intersects(ctx.hard, footprint):
        raise ValueError('Layer overlaps an installed collision box')
    if report['route_clearance_m'] < 4.5 or report['building_clearance_m'] < HOUSE_GAP - .01:
        raise ValueError(f'Clearance failure {report}')
    if report['obstacle_clearance_m'] < OBSTACLE_GAP - .01:
        raise ValueError(f'Too close to an existing object {report}')
    # Solids of neighbouring plots leave a walking passage between them.
    by_plot = defaultdict(list)
    for r in runs:
        by_plot[(r.zone, r.plot)].extend(r.boxes)
    keys = [k for k in by_plot if by_plot[k]]
    unions = {k: sh.union_all(rectangles(by_plot[k])) for k in keys}
    between = [float(unions[a].distance(unions[b])) for i, a in enumerate(keys) for b in keys[i+1:]
               if a[0] == b[0]]
    report['solid_between_plots_min_m'] = round(min(between), 3) if between else None
    if between and min(between) < PASSAGE:
        raise ValueError('Two plots leave a slot narrower than a walking passage')
    # The two trunks stand in openings.
    report['trunk_clearance'] = [dict(station=round(s, 1), nearest_m=round(float(footprint.distance(p)), 2))
                                 for s, p in ctx.trunks]
    # One row per side and nothing beyond the window or around a bend.
    rows_at = 0
    for zone in {r.zone for r in runs}:
        spans = [span(ctx, r) for r in runs if r.zone == zone and (r.boxes or r.soft)]
        for t in np.arange(min(a for a, _ in spans), max(b for _, b in spans), .25):
            rows_at = max(rows_at, int(sum(a < t < b for a, b in spans)))
    report['max_rows_per_station'] = rows_at
    if rows_at > 1:
        raise ValueError('Two parallel boundary rows on one side')
    windows_ = {(w[0], round(w[2])): (w[2], w[3]) for w in ctx.windows}
    beyond = 0.
    for r in runs:
        w0, w1 = windows_[r.zone]
        for shape in list(rectangles(r.boxes)) + [x for _, x in r.soft]:
            a, b = station_range(ctx, shape)
            beyond = max(beyond, w0-a, b-w1)
    report['max_beyond_window_m'] = round(beyond, 2)
    if beyond > .5:
        raise ValueError('Geometry reaches beyond its window')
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
    # Ground fit: every vertex against its local grass.
    for m in meshes:
        v = m['positions'].astype(float)
        g = ctx.ground(v[:, [0, 2]])
        report[m['name']+' lowest below ground m'] = round(-float((v[:, 1]-g).min()), 3)
        report[m['name']+' highest above ground m'] = round(float((v[:, 1]-g).max()), 3)
    report['openings'] = openings(ctx, runs)
    report['triangles'] = {m['name']: len(m['indices'])//3 for m in meshes}
    report['batches'] = len(meshes)
    report['plots'] = Counter(r.treat for r in {(r.zone, r.plot): r for r in runs}.values())
    report['run_length_m'] = {t: round(sum(r.length for r in runs if r.treat == t and (r.boxes or r.soft)), 1)
                              for t in ('wall', 'bed', 'hedge')}
    report['dropped_runs'] = sum(1 for r in runs if not (r.boxes or r.soft))
    report['solid_boxes'] = {k: len(v) for k, v in boxes.items()}
    report['soft_extents'] = len(passable_rows(ctx, runs))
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


def camera_tops(pack, boxes):
    """Bound each low contact by the highest triangle overlapping its local XZ bounds."""
    for mesh, group in zip(read_pack(pack), ('stone', 'garden')):
        tri = mesh['positions'][mesh['indices'].reshape(-1, 3)].astype(float)
        for row in boxes[group]:
            x, z, w, d, yaw = row
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            a, b = tri[:, :, 0]-x, tri[:, :, 2]-z
            u, v = a*c-b*s, a*s+b*c
            near = ((u.min(1) <= w+.001) & (u.max(1) >= -w-.001) &
                    (v.min(1) <= d+.001) & (v.max(1) >= -d-.001))
            top = math.ceil(tri[near, :, 1].max()*1000)/1000
            yield [*row, top]


def write_all(meshes, boxes, pack, proposed, ctx=None, runs=None, passable=None):
    from HillHomes import draw as hillhomes
    from DriveLinks.Verge import build as verge
    from HillGarage.ground import Ground
    from SouthGardens.build import contacts
    from HillGates import gates
    from HouseEntries import house_entries
    from Konvarce import walls
    frontage, gate_rows = gates.fitted()
    entrances, _ = house_entries.meshes()
    wall_site, wall_meshes, _ = walls.build()
    district = [*meshes, *hillhomes.meshes(), *frontage, *entrances, *wall_meshes]
    count = sum(len(mesh['indices'])//3 for mesh in district)
    if count > BUDGET:
        raise ValueError(f'Konvářce layer over budget: {count} triangles')
    write_pack(pack, district)
    _, south_tops = contacts()
    tops = [*camera_tops(pack, boxes), *south_tops, *hillhomes.camera_rows(),
            *verge.camera_tops(Ground(RES/'Ground.bytes')),
            *([*row, top] for row, top in zip(gate_rows['solid'], gate_rows['camera_tops_m'], strict=True))]
    np.savetxt(pack.with_name('CameraTops.csv'), tops,
               delimiter=',', fmt='%.5f', header='x,z,halfWidth,halfLength,yaw,top', comments='')
    rows = {'note': 'Read by street.py for the shared Ground.bytes. Same convention as '
                    'garden-collisions.json: x, z, half width, half length, yaw degrees, all in '
                    'metres and degrees. Solid parts only: stone walls and piers (stone); bed '
                    'edging, posts and pots (garden). Planting and hedges are in passable.json.',
            'stone': boxes['stone'], 'garden': boxes['garden'],
            'walls_note': 'Street walls, fences and the OSM retaining wall (walls.py). Not read by '
                          'street.py yet: the visible geometry is in Konvarce.bytes, the contacts '
                          'follow once Ground.bytes is rebaked (see walls-street-patch.md). '
                          'walls_top_m holds each box top for CameraTops.csv, same order.',
            'walls': wall_site.boxes, 'walls_top_m': wall_site.tops}
    proposed.write_text(json.dumps(rows, separators=(',', ':'))+'\n', encoding='utf-8')
    if passable is not None:
        data = {'note': 'Render-only planting with no collision, and the openings between plots. '
                        'Metres, +X east, +Z north; stations along Route.csv. corners_xz is each '
                        'extent in plan. Openings: station ranges on one side with no new '
                        'geometry; clear_m is the plan distance between the geometry either side '
                        '(null where the opening runs to a window end).',
                'body_m': BODY, 'passage_m': round(PASSAGE, 2),
                'soft': passable_rows(ctx, runs) + gate_rows['soft'], 'openings': openings(ctx, runs)}
        passable.write_text(json.dumps(data, ensure_ascii=False, indent=1)+'\n', encoding='utf-8')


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
            passable = Path(folder)/PASSABLE.name
            write_all(meshes, boxes, pack, proposed, ctx, runs, passable)
            if gzip.decompress(pack.read_bytes()) != gzip.decompress(PACK.read_bytes()):
                raise SystemExit('Rebuild ' + str(PACK))
            for new, old in ((proposed, PROPOSED), (passable, PASSABLE),
                             (pack.with_name('CameraTops.csv'), RES/'CameraTops.csv')):
                if new.read_bytes() != old.read_bytes():
                    raise SystemExit('Rebuild ' + str(old))
        print('Matches', PACK.name, PROPOSED.name, PASSABLE.name, 'and CameraTops.csv')
    else:
        write_all(meshes, boxes, PACK, PROPOSED, ctx, runs, PASSABLE)


if __name__ == '__main__':
    main()
