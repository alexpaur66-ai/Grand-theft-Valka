"""Tram ride feasibility: boarding, landing and rider view clearances.

Reads only baked, committed data: Transit/Track.csv, Transit/Tram.bytes,
Smichov/Ground.bytes, Smichov/WalkSteps.csv, Traffic/Lanes.csv and
Crowd/Promenades.csv. It mirrors the pose rules of Transit/StreetTram.cs and
the footing rules of Walking/WalkModel.cs. Nothing in the game is changed.

World axes are district metres, +X east, +Y up, +Z north. Tram-local axes
follow the coach root: +X to the right (door side), +Y up, +Z forward.
"""
import argparse
import gzip
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE.parent.parent / 'Assets' / 'PragueDrive' / 'Resources'

# StreetTram.cs constants.
BOGIE, START, DWELL = 3.35, 10, 7.8
RAIL_LIFT = .012               # Road(s): ground height + 0.012
BODY_HALF_WIDTH = 1.27         # Boxes[0] and the clearance envelope
DOORS = (-5.4, 0.0, 5.4)       # Leaf hinges in StreetTram.Place, local z
# WalkModel.cs constants.
WALK_HALF = .28
WALK_RISE = .225               # Footing: |height - previous| <= 0.225
WALK_GRADE = .30               # Terrain spread over +/-0.25 m
WALK_EYE = 1.65
WALK_PROBE = .08
# FreeDriveMap.cs district bounds.
WEST, EAST, NORTH, SOUTH = -432, 336, 192, -2160
# StreetTraffic.cs and DriveModel.cs vehicle halves.
TRAFFIC_HALF = (.90, 2.15)
CROWD_HALF = .3                # Approximate standing person radius.

# Interior colours that belong to fittings in src/tram.js (rail, steel,
# step frame, nosing, straps, grips, seats, lamps, cab divider and desk).
FITTINGS = {0x91703f, 0x919493, 0x312f30, 0xd6ac58, 0x885230, 0xe4c492,
            0x87372b, 0xb04831, 0xcc6144, 0xa18562, 0x573928, 0x372c28,
            0x434a46, 0x282c2d, 0x86232b, 0x141920}


# --------------------------------------------------------------------------
# Readers

def read_pack(path):
    """PD01 mesh pack: list of dicts with part, name, mode, P (n,3), T (m,3,3), rgb."""
    data = gzip.decompress(Path(path).read_bytes())
    if data[:4] != b'PD01':
        raise ValueError('Expected a PD01 pack')
    size = struct.unpack_from('<i', data, 4)[0]
    manifest = json.loads(data[8:8 + size])
    offset = 8 + size
    out = []
    for b in manifest['batches']:
        nv, ni = b['nv'], b['ni']
        P, N = np.frombuffer(data, np.float32, 6 * nv, offset).reshape(2, -1, 3)
        P = P.astype(np.float64)
        offset += nv * 24
        uv = None
        if b['hasUV']:
            uv = np.frombuffer(data, np.float32, 2 * nv, offset).reshape(-1, 2)
            offset += nv * 8
        rgb = None
        if b['hasColor']:
            c = np.frombuffer(data, np.uint8, 4 * nv, offset).reshape(-1, 4)
            rgb = (c[:, 0].astype(np.int64) << 16) | (c[:, 1].astype(np.int64) << 8) | c[:, 2]
            offset += nv * 4
        I = np.frombuffer(data, np.int32, ni, offset).reshape(-1, 3)
        offset += ni * 4
        out.append(dict(part=b['part'], name=b['name'], mode=b['mode'], P=P, N=N, I=I, rgb=rgb, uv=uv))
    if offset != len(data):
        raise ValueError('Trailing pack data')
    return out


def read_track(path):
    lines = Path(path).read_text(encoding='utf8').split()
    if lines[0].lstrip('\ufeff') != 'x,z,wire,limit,andel':
        raise ValueError('Expected Track.csv')
    rows = np.array([[float(v) for v in l.split(',')] for l in lines[1:]])
    andel = int(np.flatnonzero(rows[:, 4] == 1)[0])
    return rows, andel, len(rows) - 1 - START


class Ground:
    """PG01 surface triangles and static obstacle boxes, as DistrictGround."""
    CELL = 10.0

    def __init__(self, path):
        data = gzip.decompress(Path(path).read_bytes())
        magic, groups, count = struct.unpack_from('<Iii', data, 0)
        if magic != 0x31304750:
            raise ValueError('Expected PG01 ground')
        offset, tris, kinds = 12, [], []
        for _ in range(groups):
            kind, n = struct.unpack_from('<Bi', data, offset)
            offset += 5
            t = np.frombuffer(data, np.float32, 9 * n, offset).reshape(-1, 3, 3).astype(np.float64)
            offset += 36 * n
            tris.append(t)
            kinds.append(np.full(n, kind))
        self.tris = np.concatenate(tris)
        self.kinds = np.concatenate(kinds)
        self.obstacles = np.frombuffer(data, np.float32, 5 * count, offset).reshape(-1, 5).astype(np.float64)
        offset += 20 * count
        if offset != len(data):
            raise ValueError('Unexpected ground data')
        t = self.tris
        a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        self.area = a[:, 0] * b[:, 2] - a[:, 2] * b[:, 0]
        keep = np.abs(self.area) >= 1e-8
        self.tris, self.kinds, self.area = t[keep], self.kinds[keep], self.area[keep]
        self.grid = {}
        lo = np.floor(self.tris[:, :, [0, 2]].min(1) / self.CELL).astype(int)
        hi = np.floor(self.tris[:, :, [0, 2]].max(1) / self.CELL).astype(int)
        for i in range(len(self.tris)):
            for x in range(lo[i, 0], hi[i, 0] + 1):
                for z in range(lo[i, 1], hi[i, 1] + 1):
                    self.grid.setdefault((x, z), []).append(i)
        self.grid = {k: np.array(v) for k, v in self.grid.items()}

    def sample(self, x, z):
        """(height, kind) like DistrictGround.Sample; kind 3 (grass, 0 m) off the map."""
        cell = self.grid.get((math.floor(x / self.CELL), math.floor(z / self.CELL)))
        if cell is None:
            return 0.0, 3
        t = self.tris[cell]
        ax, ay, az = (t[:, 1] - t[:, 0]).T
        bx, by, bz = (t[:, 2] - t[:, 0]).T
        dx, dz = x - t[:, 0, 0], z - t[:, 0, 2]
        area = self.area[cell]
        u = (dx * bz - dz * bx) / area
        v = (dz * ax - dx * az) / area
        edge = np.minimum(1 - u - v, np.minimum(u, v))
        inside = np.flatnonzero(edge >= -.00002)
        # DistrictGround returns the first inside face in insertion order,
        # otherwise the face with the largest edge value.
        k = inside[0] if len(inside) else int(np.argmax(edge))
        return float(t[k, 0, 1] + ay[k] * u[k] + by[k] * v[k]), int(self.kinds[cell[k]])

    def height(self, x, z):
        return self.sample(x, z)[0]


def read_regions(path, field='height'):
    lines = Path(path).read_text(encoding='utf8').split()
    if lines[0].lstrip('\ufeff') != 'x,z,halfWidth,halfLength,yaw,' + field:
        raise ValueError('Expected regions')
    return np.array([[float(v) for v in l.split(',')] for l in lines[1:]])


def read_lanes(path):
    """Traffic lanes as {name: (n,2) metre-spaced XZ polyline}."""
    lanes, name = {}, None
    for line in Path(path).read_text(encoding='utf8').splitlines()[1:]:
        if line.startswith('@'):
            name = line[1:].split(',')[0]
            lanes[name] = []
        elif line.strip():
            x, z = line.split(',')[:2]
            lanes[name].append((float(x), float(z)))
    return {k: np.array(v) for k, v in lanes.items()}


def read_crowd(path):
    """Promenade segments (x0, z0, x1, z1) of every resident, walking or still."""
    lines = Path(path).read_text(encoding='utf8').splitlines()
    head = lines[0].split(',')
    ix = [head.index(k) for k in ('x0', 'z0', 'x1', 'z1')]
    return np.array([[float(l.split(',')[i]) for i in ix] for l in lines[1:] if l.strip()])


# --------------------------------------------------------------------------
# Geometry helpers

def box_corners(x, z, hw, hl, yaw):
    r = math.radians(yaw)
    s, c = math.sin(r), math.cos(r)
    right, fwd = np.array([c, -s]), np.array([s, c])
    o = np.array([x, z])
    return np.array([o + right * a * hw + fwd * b * hl for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def point_box_gap(p, box):
    """Planar distance from point p to an oriented box (x, z, hw, hl, yaw); <0 inside."""
    x, z, hw, hl, yaw = box
    r = math.radians(yaw)
    s, c = math.sin(r), math.cos(r)
    dx, dz = p[0] - x, p[1] - z
    u, v = abs(dx * c - dz * s) - hw, abs(dx * s + dz * c) - hl
    if u <= 0 and v <= 0:
        return max(u, v)
    return math.hypot(max(u, 0), max(v, 0))


def segment_distance(p, a, b):
    ab = b - a
    t = 0.0 if not ab.any() else float(np.clip(np.dot(p - a, ab) / np.dot(ab, ab), 0, 1))
    return float(np.linalg.norm(p - (a + t * ab)))


def polyline_distance(p, line):
    a, b = line[:-1], line[1:]
    ab = b - a
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    return float(np.min(np.linalg.norm(p - (a + ab * t[:, None]), axis=1)))


def ray_hits(origin, direction, tris):
    """Möller–Trumbore: distances along a unit ray to every hit triangle."""
    e1, e2 = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    h = np.cross(direction, e2)
    a = (e1 * h).sum(1)
    ok = np.abs(a) > 1e-12
    f = np.where(ok, 1 / np.where(ok, a, 1), 0)
    s = origin - tris[:, 0]
    u = f * (s * h).sum(1)
    q = np.cross(s, e1)
    v = f * (q @ direction)
    t = f * (q * e2).sum(1)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
    return t[hit]


# --------------------------------------------------------------------------
# The tram

class Tram:
    def __init__(self, pack, track, ground):
        self.rows, self.andel, self.end = read_track(track)
        self.ground = ground
        self.pack_path = pack
        self._batches = batches = read_pack(pack)
        self.leaf_batches = [b for b in batches if b['part'] == 'leaf0']
        coach = [b for b in batches if b['part'] == 'coach']

        def tris(sel):
            out = [b['P'][b['I']][m] for b, m in sel]
            return np.concatenate(out) if out else np.zeros((0, 3, 3))

        def mask(b, keep):
            if b['rgb'] is None:
                return np.ones(len(b['I']), bool)
            colour = b['rgb'][b['I'][:, 0]]
            return keep(colour)

        fit = np.array(sorted(FITTINGS))
        people = [b for b in coach if b['name'] == 'Driver and passengers']
        seated = [b for b in batches if b['part'] == 'passengers']
        self.glass = tris([(b, np.ones(len(b['I']), bool)) for b in coach if b['mode'] == 'glass'])
        self.riders = tris([(b, mask(b, lambda c: ~np.isin(c, fit))) for b in people] +
                           [(b, np.ones(len(b['I']), bool)) for b in seated])
        self.fittings = tris([(b, mask(b, lambda c: np.isin(c, fit))) for b in people] +
                             [(b, np.ones(len(b['I']), bool)) for b in coach
                              if b['mode'] != 'glass' and b['name'] != 'Driver and passengers'])
        self.solid = np.concatenate([self.fittings, self.riders])

    # StreetTram.At, with linear interpolation between metre samples.
    def at(self, s):
        i = int(math.floor(s))
        t = s - i
        a, b = self.rows[i], self.rows[i + 1]
        return a[:4] + t * (b[:4] - a[:4])

    def road(self, s):
        x, z = self.at(s)[:2]
        return np.array([x, self.ground.height(x, z) + RAIL_LIFT, z])

    def frame(self, s):
        """Root origin and rotation (columns right, up, forward), as StreetTram.Place."""
        a, b = self.road(s - BOGIE), self.road(s + BOGIE)
        f = (b - a) / np.linalg.norm(b - a)
        r = np.cross([0, 1, 0], f)          # Unity LookRotation, left-handed
        r /= np.linalg.norm(r)
        u = np.cross(f, r)
        return (a + b) / 2, np.column_stack([r, u, f])

    def world(self, s, local):
        o, R = self.frame(s)
        return o + np.asarray(local) @ R.T

    def plan(self, s):
        """2D pose used for the contact boxes: centre, yaw and (S, C)."""
        ra, fr = self.at(s - BOGIE), self.at(s + BOGIE)
        x, z = (ra[0] + fr[0]) / 2, (ra[1] + fr[1]) / 2
        dx, dz = fr[0] - ra[0], fr[1] - ra[1]
        n = math.hypot(dx, dz)
        return x, z, math.degrees(math.atan2(dx / n, dz / n)), dx / n, dz / n

    def boxes(self, s):
        x, z, yaw, S, C = self.plan(s)
        return [(x, z, BODY_HALF_WIDTH, 6.32, yaw),
                (x + S * 6.765, z + C * 6.765, .98, .465, yaw),
                (x - S * 6.765, z - C * 6.765, .98, .465, yaw)]

    # ---- interior measurements in tram-local metres

    def surface(self, x, z, top=1.2):
        """Highest upward-facing coach surface below `top` at local (x, z)."""
        hits = ray_hits(np.array([x, top, z]), np.array([0., -1., 0.]), self.fittings)
        return top - float(hits.min()) if len(hits) else None

    def door_profile(self, door, step=.01):
        """Tread heights across the doorway centre line, from the floor out to the sill."""
        xs = np.round(np.arange(0.0, 1.245, step), 3)
        return [(float(x), self.surface(x, door)) for x in xs]


    def leaves(self, doors):
        """Folding leaf triangles (solid, glass) at a door opening 0..1, as StreetTram.Place."""
        a = doors * 1.259
        solid, glass = [], []
        for i in range(12):
            side, link = (-1 if i % 4 < 2 else 1), i % 2
            z = (i // 4 - 1) * 5.4 + side * (.707 - (.5 + link) * .352 * math.cos(a))
            yaw = side * a * (1 - 2 * link)
            c, s = math.cos(yaw), math.sin(yaw)
            for b in self.leaf_batches:
                P = b['P']
                Q = np.column_stack([P[:, 0] * c + P[:, 2] * s + 1.243 - .178 * math.sin(a), P[:, 1],
                                     -P[:, 0] * s + P[:, 2] * c + z])
                (glass if b['mode'] == 'glass' else solid).append(Q[b['I']])
        return np.concatenate(solid), np.concatenate(glass)

    def seats(self):
        """Seat cushion centres (x, top, z) from the upward faces of the cushion colour 0x87372b."""
        people = next(b for b in self._batches if b['name'] == 'Driver and passengers')
        keep = people['rgb'][people['I'][:, 0]] == 0x87372b
        T = people['P'][people['I'][keep]]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        up = n[:, 1] / (np.linalg.norm(n, axis=1) + 1e-12) > .98
        c = T[up].mean(1)
        top = c[:, 1].max()
        c = c[c[:, 1] > top - .01]
        out = []
        for side in (-1, 1):
            q = c[np.sign(c[:, 0]) == side]
            q = q[np.argsort(q[:, 2])]
            for g in np.split(q, np.flatnonzero(np.diff(q[:, 2]) > .3) + 1):
                out.append((round(float(g[:, 0].mean()), 3), round(float(top), 3), round(float(g[:, 2].mean()), 3)))
        return out

    def occupied(self, seat):
        x, top, z = seat
        c = self.riders.reshape(-1, 3)
        near = (np.abs(c[:, 0] - x) < .25) & (np.abs(c[:, 2] - z) < .25) & (c[:, 1] > top) & (c[:, 1] < top + .9)
        return bool(near.any())


def point_triangle_distance(p, tris):
    """Distances from point p to each triangle (Ericson, Real-Time Collision Detection 5.1.5)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    denom = va + vb + vc
    denom = np.where(np.abs(denom) < 1e-18, 1e-18, denom)
    v, w = vb / denom, vc / denom
    q = a + ab * v[:, None] + ac * w[:, None]          # interior
    with np.errstate(divide='ignore', invalid='ignore'):
        t_ab = np.clip(np.nan_to_num(d1 / (d1 - d3)), 0, 1)
        t_ac = np.clip(np.nan_to_num(d2 / (d2 - d6)), 0, 1)
        t_bc = np.clip(np.nan_to_num((d4 - d3) / ((d4 - d3) + (d5 - d6))), 0, 1)
    q = np.where(((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0))[:, None], b + (c - b) * t_bc[:, None], q)
    q = np.where(((vb <= 0) & (d2 >= 0) & (d6 <= 0))[:, None], a + ac * t_ac[:, None], q)
    q = np.where(((vc <= 0) & (d1 >= 0) & (d3 <= 0))[:, None], a + ab * t_ab[:, None], q)
    q = np.where(((d6 >= 0) & (d5 <= d6))[:, None], c, q)
    q = np.where(((d3 >= 0) & (d4 <= d3))[:, None], b, q)
    q = np.where(((d1 <= 0) & (d2 <= 0))[:, None], a, q)
    return np.linalg.norm(p - q, axis=1)


# --------------------------------------------------------------------------
# Motion: StreetTram.Tick without the GT or a walker in the way

class Motion:
    TICK = 1 / 120

    def __init__(self, tram):
        self.tram = tram
        self.station, self.stop = tram.andel - 4.0, float(tram.andel)
        self.speed, self.remaining, self.doors, self.time = 3.4, 0.0, 0.0, 0.0

    def tick(self):
        dt, t = self.TICK, self.tram
        self.time += dt
        if self.remaining > 0:
            self.remaining = max(0.0, self.remaining - dt)
            r = self.remaining
            self.doors = smooth((DWELL - r - .35) / 1.05) * smooth((r - .45) / 1.1)
            return
        if self.station >= t.end:
            return  # Holds while the rider is within 145 m of either end.
        room = self.stop - self.station
        target = min(t.at(self.station)[3], math.sqrt(2 * 1.5 * room))
        v = min(self.speed + 1.18 * dt, max(target, self.speed - 1.5 * dt))
        nxt = min(self.stop, self.station + .5 * (self.speed + v) * dt)
        if self.stop - nxt < .006:
            nxt = self.stop
        self.station, self.speed = nxt, v
        if self.station < self.stop:
            return
        self.speed, self.stop, self.remaining = 0.0, float(t.end), DWELL

    def run(self):
        """Ticks from the Anděl approach to the end of the terminus dwell."""
        while True:
            yield self
            self.tick()
            if self.station >= self.tram.end and self.remaining == 0 and self.speed == 0 and self.time > 1:
                yield self
                return


def smooth(v):
    t = min(1.0, max(0.0, v))
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------
# Walking rules (WalkModel.Footing, WalkContacts.Support and Sweep)

class Walker:
    def __init__(self, ground, steps):
        self.ground, self.steps = ground, steps
        o = ground.obstacles
        r = np.radians(o[:, 4])
        self.box = o
        self.S, self.C = np.sin(r), np.cos(r)

    def support(self, x, z, terrain):
        h = terrain
        for bx, bz, hw, hl, yaw, height in self.steps:
            if height <= h:
                continue
            r = math.radians(yaw)
            s, c = math.sin(r), math.cos(r)
            dx, dz = x - bx, z - bz
            if abs(dx * c - dz * s) <= hw + .001 and abs(dx * s + dz * c) <= hl + .001:
                h = height
        return h

    def footing(self, x, z, previous):
        terrain = self.ground.height(x, z)
        surface = self.support(x, z, terrain)
        edge = min(x - WEST, EAST - x, z - SOUTH, NORTH - z)
        if edge < 2 or abs(surface - previous) > WALK_RISE:
            return None
        hs = [terrain] + [self.ground.height(x + dx, z + dz) for dx, dz in
                          ((-.25, 0), (.25, 0), (0, -.25), (0, .25))]
        return surface if max(hs) - min(hs) <= WALK_GRADE else None

    def gap(self, x, z, boxes=None):
        """Separation (m) of the walker square from the nearest box; < 0 overlaps."""
        if boxes is None:
            o, S, C = self.box, self.S, self.C
        else:
            o = np.asarray(boxes, float).reshape(-1, 5)
            r = np.radians(o[:, 4])
            S, C = np.sin(r), np.cos(r)
        dx, dz = x - o[:, 0], z - o[:, 1]
        hw, hl, c, s = o[:, 2], o[:, 3], np.abs(C), np.abs(S)
        sep = np.max([np.abs(dx) - (WALK_HALF + hw * c + hl * s),
                      np.abs(dz) - (WALK_HALF + hl * c + hw * s),
                      np.abs(dx * C - dz * S) - (hw + WALK_HALF * (c + s)),
                      np.abs(dx * S + dz * C) - (hl + WALK_HALF * (c + s))], axis=0)
        return float(sep.min()) if len(sep) else math.inf

    def passage(self, a, b, level, extra=()):
        """Probe every 0.08 m like WalkModel.Passage. Returns the landing height or None."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(1, math.ceil(np.linalg.norm(b - a) / WALK_PROBE))
        for i in range(n + 1):
            p = a + (b - a) * (i / n)
            if self.gap(*p) <= 0 or (len(extra) and self.gap(*p, boxes=extra) <= 0):
                return None
            level = self.footing(p[0], p[1], level)
            if level is None:
                return None
        return level


def box_gap(a, boxes):
    """Separating-axis gap between box a and each of `boxes` (x, z, hw, hl, yaw); < 0 overlaps."""
    b = np.asarray(boxes, float).reshape(-1, 5)
    ra, rb = math.radians(a[4]), np.radians(b[:, 4])
    aS, aC, bS, bC = math.sin(ra), math.cos(ra), np.sin(rb), np.cos(rb)
    dx, dz = a[0] - b[:, 0], a[1] - b[:, 1]
    c, s = np.abs(aS * bS + aC * bC), np.abs(aS * bC - aC * bS)
    return np.max([np.abs(dx * aC - dz * aS) - (a[2] + b[:, 2] * c + b[:, 3] * s),
                   np.abs(dx * aS + dz * aC) - (a[3] + b[:, 3] * c + b[:, 2] * s),
                   np.abs(dx * bC - dz * bS) - (b[:, 2] + a[2] * c + a[3] * s),
                   np.abs(dx * bS + dz * bC) - (b[:, 3] + a[3] * c + a[2] * s)], axis=0)


# --------------------------------------------------------------------------
# 128 · Boarding and landing

LANDING_SETBACK = .07      # Walker square fully on the kerb, past its edge.
ESCAPE = .55               # WalkModel.TryExit escape legs.
INSIDE_X = .45             # Interior standing point, local x, on the floor.
SILL_X = 1.2375            # Outer edge of the bottom tread (measured below).


def doorway(tram, door, opening=1.0):
    """Clear half-widths (m) either side of the door centre, local z, between
    the grab poles and the open leaves, sampled over the boarding height."""
    solid, _ = tram.leaves(opening)
    tris = np.concatenate([tram.fittings, solid])
    near = tris[np.abs(tris[:, :, 2].mean(1) - door) < 1.2]
    lo = hi = math.inf
    for x in np.arange(.86, 1.24, .04):
        for y in np.arange(.95, 2.25, .1):
            for sign in (-1, 1):
                hits = ray_hits(np.array([x, y, door]), np.array([0, 0, sign]), near)
                d = float(hits.min()) if len(hits) else math.inf
                if sign < 0:
                    lo = min(lo, d)
                else:
                    hi = min(hi, d)
    return lo, hi


def kerb(tram, s, door, reach=3.0):
    """Offset (m) beyond the body side where the pavement edge rises, with heights."""
    base = None
    for off in np.arange(0, reach, .01):
        p = tram.world(s, [1.24 + off, 0, door])
        h, kind = tram.ground.sample(p[0], p[2])
        if base is None:
            base = h
        elif h - base > .05:
            return round(float(off), 2), base, h, kind
        else:
            base = min(base, h) if kind != 2 else base
    return None, base, None, None


def boarding(tram, walker, s, door, lanes, crowd, opening_profile):
    """Measured boarding row for one right-hand door at station s."""
    o, R = tram.frame(s)
    edge, road, kerb_h, kind = kerb(tram, s, door)
    if edge is None:
        return dict(station=s, door=door, usable=False, reason='no pavement edge within 3 m')
    off = max(edge + WALK_HALF + LANDING_SETBACK, BODY_HALF_WIDTH - 1.24 + WALK_HALF + .02)
    spot = tram.world(s, [1.24 + off, 0, door])
    land = walker.footing(spot[0], spot[2], tram.ground.height(spot[0], spot[2]))
    static = walker.gap(spot[0], spot[2])
    coach = walker.gap(spot[0], spot[2], boxes=tram.boxes(s))
    x, z, yaw, S, C = tram.plan(s)
    forward, outward = np.array([S, C]), np.array([C, -S])
    p = np.array([spot[0], spot[2]])
    escapes = [name for name, leg in (('forward', forward), ('back', -forward), ('outward', outward))
               if land is not None and walker.passage(p, p + leg * ESCAPE, land, extra=tram.boxes(s)) is not None]
    traffic = min((polyline_distance(p, v) for v in lanes.values()), default=math.inf) - TRAFFIC_HALF[0] - WALK_HALF
    people = min((segment_distance(p, c[:2], c[2:]) for c in crowd), default=math.inf) - CROWD_HALF - WALK_HALF
    tread = o + np.array([SILL_X, opening_profile['tread'], door]) @ R.T
    floor = o + np.array([INSIDE_X, opening_profile['floor'], door]) @ R.T
    gap = off - WALK_HALF - LANDING_SETBACK - (SILL_X - 1.24)
    rises = [opening_profile['tread'] + o[1] - (land if land is not None else kerb_h)] + opening_profile['risers']
    row = dict(station=s, door=door,
               landing=[round(float(spot[0]), 3), round(float(land if land is not None else np.nan), 3),
                        round(float(spot[2]), 3)],
               landing_local=[round(1.24 + off, 3), 0.0, door],
               inside=[round(float(v), 3) for v in floor], inside_local=[INSIDE_X, opening_profile['floor'], door],
               sill=[round(float(v), 3) for v in tread],
               kerb_offset=edge, road=round(float(road), 3), kerb=round(float(kerb_h), 3),
               gap=round(float(gap), 3), first_rise=round(float(rises[0]), 3),
               max_rise=round(float(max(rises)), 3), footing=land is not None,
               static_gap=round(static, 3), coach_gap=round(coach, 3), escapes=escapes,
               traffic_gap=round(float(traffic), 2), crowd_gap=round(float(people), 2))
    reasons = []
    if land is None:
        reasons.append('landing fails WalkModel footing')
    if static <= .05:
        reasons.append('static obstacle within 5 cm')
    if coach <= 0:
        reasons.append('landing overlaps the coach box')
    if not escapes:
        reasons.append('no 0.55 m escape leg')
    if traffic <= .5:
        reasons.append('traffic lane within 0.5 m')
    if people <= .1:
        reasons.append('resident path within 0.1 m')
    row['usable'] = not reasons
    row['reason'] = '; '.join(reasons)
    return row


def tread_profile(tram, door=0.0):
    """Measured tread heights (local) across the doorway: bottom tread, risers and floor."""
    prof = [(x, h) for x, h in tram.door_profile(door, .005) if h is not None]
    xs = np.array([x for x, _ in prof])
    hs = np.array([h for _, h in prof])
    floor = float(np.median(hs[xs < .7]))
    tread = float(hs[np.argmin(np.abs(xs - (SILL_X - .02)))])
    # Riser heights met walking in: from each tread to the next higher one.
    levels = []
    for x, h in zip(xs[::-1], hs[::-1]):
        if not levels or abs(h - levels[-1]) > .02:
            levels.append(float(h))
    climb = [levels[0]]
    for h in levels[1:]:
        if h > climb[-1]:
            climb.append(h)
    risers = [round(b - a, 3) for a, b in zip(climb, climb[1:])]
    return dict(tread=round(tread, 3), floor=round(floor, 3), levels=[round(v, 3) for v in climb],
                risers=risers)


def platform(row, profile, rise=WALK_RISE):
    """Smallest tiered boarding pad from the kerb to the bottom tread that keeps
    every riser within the walking rule. Heights are world metres."""
    start, goal = row['landing'][1], row['sill'][1]
    tiers = max(0, math.ceil((goal - start) / rise - 1e-9) - 1)
    heights = [round(start + (goal - start) * (k + 1) / (tiers + 1), 3) for k in range(tiers)]
    span = row['kerb_offset']
    return dict(tiers=tiers, heights=heights, span=span,
                tier_depth=round(span / tiers, 3) if tiers else 0.0)


def test_platform(tram, walker, s, door, row, pad):
    """Walk the landing → pad tiers → treads → floor with WalkModel footing, using
    the tiers and coach treads as step regions and no coach box in the doorway."""
    o, R = tram.frame(s)
    x, z, yaw, S, C = tram.plan(s)
    lo, hi = doorway(tram, door)
    half = min(lo, hi) - WALK_HALF - .02
    if half <= 0:
        return dict(passes=False, reason='doorway narrower than the walker')
    regions = []

    def strip(x0, x1, height, local=True):
        a, b = o + np.array([x0, 0, door]) @ R.T, o + np.array([x1, 0, door]) @ R.T
        cx, cz = (a[0] + b[0]) / 2, (a[2] + b[2]) / 2
        if local:  # Tread heights follow the coach pitch on a grade.
            height = float((o + np.array([(x0 + x1) / 2, height, door]) @ R.T)[1])
        regions.append((cx, cz, half, abs(x1 - x0) / 2, yaw + 90, height))

    # Coach treads from the measured profile, outermost first.
    levels = tram_levels(tram, door)
    for (x0, x1, h) in levels:
        strip(x0, x1, h)
    if pad['tiers']:
        span0, span1 = 1.24, 1.24 + row['kerb_offset']
        width = (span1 - span0) / pad['tiers']
        for k, h in enumerate(reversed(pad['heights'])):
            strip(span0 + k * width, span0 + (k + 1) * width, h, local=False)
    def walk(rows):
        test = Walker(walker.ground, np.concatenate([walker.steps, np.array(rows)]))
        a = np.array([row['landing'][0], row['landing'][2]])
        b = np.array([row['inside'][0], row['inside'][2]])
        return test.passage(a, b, row['landing'][1])

    pads = [r[:5] for r in regions[len(levels):]]
    pad_static = min((float(box_gap(p, walker.box).min()) for p in pads), default=math.inf)
    treads_only = walk(regions[:len(levels)])
    got = walk(regions)
    floor = float((o + np.array(row['inside_local']) @ R.T)[1])
    return dict(passes=got is not None, without_pad=treads_only is not None,
                pad_static_gap=round(pad_static, 3) if pads else None,
                pad_regions=[[round(float(v), 4) for v in r] for r in regions[len(levels):]],
                arrive=None if got is None else round(float(got), 3),
                expected=round(floor, 3), clear_half=round(half, 3))


def tram_levels(tram, door):
    """(x0, x1, height) tread strips across the doorway, outer tread first, ending on the floor."""
    prof = [(x, h) for x, h in tram.door_profile(door, .005) if h is not None]
    strips = []
    for x, h in reversed(prof):
        if strips and abs(strips[-1][2] - h) <= .02:
            strips[-1][0] = x
        else:
            strips.append([x, x, h])
    out = [(round(a - .0025, 4), round(b + .0025, 4), h) for a, b, h in strips if b - a > .02]
    return [(a, b, h) for a, b, h in out if a >= INSIDE_X - .05 or b > INSIDE_X]


# --------------------------------------------------------------------------
# 129 · Rider pose

BODY_RADIUS = .2           # Shoulder half-width of the baked riders' jackets (0.208).
HEAD_CLEAR = .12
SUPPORT_EPS = .001         # The floor or seat supports the body at its base.
FAN_YAW = np.arange(-60, 61, 10)
FAN_PITCH = np.arange(-20, 6, 5)


def _clip_height(polygon, height, direction):
    """Clip the polygon against one horizontal boundary of a height band."""
    clipped = []
    for a, b in zip(polygon, np.roll(polygon, -1, axis=0)):
        keep_a = direction * (a[1] - height) >= 0
        keep_b = direction * (b[1] - height) >= 0
        if keep_a:
            clipped.append(a)
        if keep_a != keep_b:
            clipped.append(a + (b - a) * ((height - a[1]) / (b[1] - a[1])))
    return np.asarray(clipped)


def body_section(tris, bottom, top):
    """Project the portion of the mesh within the body height band onto XZ."""
    low, high = tris[:, :, 1].min(1), tris[:, :, 1].max(1)
    whole = (low >= bottom) & (high <= top)
    clipped = []
    for tri in tris[(high >= bottom) & (low <= top) & ~whole]:
        polygon = _clip_height(tri, bottom, 1)
        polygon = _clip_height(polygon, top, -1)
        clipped.extend([polygon[0], polygon[i], polygon[i + 1]] for i in range(1, len(polygon) - 1))
    faces = np.concatenate([tris[whole], np.asarray(clipped).reshape(-1, 3, 3)])
    return faces[:, :, [0, 2]]


def body_gap(xz, section):
    """Cylinder-axis distance to projected faces, including edge-on fittings."""
    edges = np.roll(section, -1, axis=1) - section
    offsets = np.asarray(xz) - section
    cross = edges[:, :, 0] * offsets[:, :, 1] - edges[:, :, 1] * offsets[:, :, 0]
    a, b = edges[:, 0], edges[:, 1]
    area = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    inside = (abs(area) > 1e-12) & ((cross >= 0).all(1) | (cross <= 0).all(1))
    if inside.any():
        return 0.0
    projection = (offsets * edges).sum(2) / np.maximum((edges * edges).sum(2), 1e-18)
    delta = offsets - np.clip(projection, 0, 1)[:, :, None] * edges
    return float(np.sqrt((delta * delta).sum(2).min(initial=math.inf)))


def view(tram, eye, side, solid, glass):
    """Share of a fan of rays, centred on the window normal, that reaches glass first."""
    eye = np.asarray(eye, float)
    # Cull to the slab between the eye and that side of the coach.
    lo, hi = (eye[0] - .05, 1.6) if side > 0 else (-1.6, eye[0] + .05)
    reach = 2.6

    def cull(t):
        x, zz = t[:, :, 0], t[:, :, 2]
        return t[(x.max(1) >= lo) & (x.min(1) <= hi) & (np.abs(zz.mean(1) - eye[2]) < reach + 1)]

    S, G = cull(solid), cull(glass)
    clear = total = 0
    for yaw in FAN_YAW:
        for pitch in FAN_PITCH:
            y, p = math.radians(yaw), math.radians(pitch)
            d = np.array([side * math.cos(p) * math.cos(y), math.sin(p), math.cos(p) * math.sin(y)])
            hs, hg = ray_hits(eye, d, S), ray_hits(eye, d, G)
            first_solid = hs.min() if len(hs) else math.inf
            first_glass = hg.min() if len(hg) else math.inf
            clear += first_glass < first_solid
            total += 1
    return clear / total


def rider_eye_height(tram):
    """Eye height (local) from the baked seated riders: crown minus 0.11 m (approximate)."""
    tops = []
    c = tram.riders.reshape(-1, 3)
    for x, top, z in tram.seats():
        sel = (np.abs(c[:, 0] - x) < .25) & (np.abs(c[:, 2] - z) < .3) & (c[:, 1] > top)
        if sel.sum() > 50:
            tops.append(float(c[sel, 1].max()))
    return round(float(np.median(tops)) - .11, 3), len(tops)


def poses(tram, quick=False):
    """Find fixed rider viewpoints with room for a cylindrical body and head."""
    closed, closed_glass = tram.leaves(0.0)
    solid = np.concatenate([tram.fittings, tram.riders, closed])
    glass = np.concatenate([tram.glass, closed_glass])
    fixed = np.concatenate([tram.fittings, closed, glass])
    floor = tread_floor(tram)
    seated_eye, sample = rider_eye_height(tram)
    standing_eye = round(floor + WALK_EYE, 3)
    out = []

    def section(bottom, top):
        return (body_section(fixed, bottom + SUPPORT_EPS, top),
                body_section(tram.riders, bottom + SUPPORT_EPS, top))

    def score(kind, eye, sides, sections, head_lift):
        x, _, z = eye
        body = body_gap((x, z), sections[0])
        riders = body_gap((x, z), sections[1])
        if min(body, riders) < BODY_RADIUS:
            return []
        head_pos = np.asarray(eye) + [0, head_lift, 0]
        head = point_triangle_distance(head_pos, fixed).min()
        riders = min(riders, point_triangle_distance(head_pos, tram.riders).min())
        if head < HEAD_CLEAR or riders < BODY_RADIUS:
            return []
        return [
            dict(kind=kind, side=side, eye=list(eye), head=round(float(head), 3),
                 body=round(body, 3), riders=round(float(riders), 3),
                 view=round(view(tram, eye, side, solid, glass), 3))
            for side in sides
        ]

    # Allow the torso to sit forward on the cushion and clear the backrest.
    # Sections are shared by all cushions at a height.
    seat_sections = {}
    for x, top, z in tram.seats():
        if tram.occupied((x, top, z)) or abs(z) > 5.1:
            continue
        if top not in seat_sections:
            seat_sections[top] = section(top, seated_eye)
        candidates = []
        for forward in (0, .025, .05, .075, .10, .125, .15):
            candidates.extend(score('seated', (x, seated_eye, round(z + forward, 3)),
                                    (1 if x > 0 else -1,), seat_sections[top], 0))
        pick = best(candidates, 'seated')
        if pick:
            out.append(pick)

    standing_sections = section(floor, standing_eye)
    xs = np.round(np.arange(-.45, .46, .15), 3)
    zs = np.round(np.arange(-4.8, 4.81, .8 if quick else .4), 3)
    for x in xs:
        for z in zs:
            out.extend(score('standing', (float(x), standing_eye, float(z)), (-1, 1),
                             standing_sections, .1))
    return out, dict(seated_eye=seated_eye, seated_sample=sample, standing_eye=standing_eye)


def best(cands, kind):
    ok = [c for c in cands if c['kind'] == kind and c['head'] >= HEAD_CLEAR
          and c['body'] >= BODY_RADIUS and c['riders'] >= BODY_RADIUS]
    return max(ok, key=lambda c: (c['view'], c['riders'], c['head'])) if ok else None


# --------------------------------------------------------------------------
# 130 · The ride: bends, ground, scenery and traffic

def ride(tram, eye_local, lanes, walker):
    m = Motion(tram)
    prev = None
    worst = dict(yaw_rate=0.0, lateral=0.0, pitch=0.0)
    ground = [math.inf, -math.inf]
    scenery, traffic = (math.inf, None, None, None), (math.inf, None)
    crossings = set()
    stations = []
    for k, st in enumerate(m.run()):
        if k % 6:
            continue  # 20 Hz samples
        s = st.station
        x, z, yaw, S, C = tram.plan(s)
        e = tram.world(s, eye_local)
        f = tram.world(s, [eye_local[0], tread_floor(tram), eye_local[2]])
        under = tram.ground.height(f[0], f[2])
        ground = [min(ground[0], f[1] - under), max(ground[1], f[1] - under)]
        if prev is not None:
            dt = st.time - prev[0]
            dyaw = (yaw - prev[1] + 180) % 360 - 180
            rate = abs(dyaw) / dt if dt > 0 else 0
            o, R = tram.frame(s)
            pitch = math.degrees(math.asin(R[1, 2]))
            if rate > worst['yaw_rate']:
                worst['bend'] = round(s, 1)
            worst['yaw_rate'] = max(worst['yaw_rate'], rate)
            worst['lateral'] = max(worst['lateral'], st.speed * math.radians(rate))
            worst['pitch'] = max(worst['pitch'], abs(pitch))
        prev = (st.time, yaw)
        for b in tram.boxes(s):
            near = walker.box[(np.abs(walker.box[:, 0] - b[0]) < 20) & (np.abs(walker.box[:, 1] - b[1]) < 20)]
            if len(near):
                gaps = box_gap(b, near)
                g = float(gaps.min())
                if g < scenery[0]:
                    ob = near[int(np.argmin(gaps))]
                    side = 'right' if (ob[0] - x) * C - (ob[1] - z) * S > 0 else 'left'
                    scenery = (g, round(s, 1), side, [round(float(v), 3) for v in ob])
            for name, line in lanes.items():
                cand = line[(np.abs(line[:, 0] - b[0]) < 12) & (np.abs(line[:, 1] - b[1]) < 12)]
                for p in cand:
                    g = point_box_gap(p, b) - TRAFFIC_HALF[0]
                    if g < traffic[0]:
                        traffic = (g, f'{name} @ {round(s, 1)}')
                    if g < 0:
                        crossings.add(name)
        stations.append(s)
    run = tram.rows[tram.andel - 8:tram.end + 8, :2]
    nearest = min((float(np.min(np.linalg.norm(line[:, None, :] - run[None, ::4, :], axis=2))), name)
                  for name, line in lanes.items())
    return dict(seconds=round(m.time, 2), max_yaw_rate=round(worst['yaw_rate'], 2), bend_station=worst.get('bend'),
                nearest_lane=[round(nearest[0], 1), nearest[1]],
                max_lateral=round(float(worst['lateral']), 3), max_pitch=round(worst['pitch'], 2),
                floor_above_ground=[round(float(ground[0]), 3), round(float(ground[1]), 3)],
                scenery_gap=dict(gap=round(float(scenery[0]), 3), station=float(scenery[1]), side=scenery[2],
                                 box=scenery[3]),
                lanes_within_12m=traffic[1] is not None, lanes_crossing=sorted(crossings))


def envelope_occupied(tram, s, body, margin=0.0):
    """StreetTram.Pose.Occupied for a walker square (x, z, half, half, 0)."""
    X, Z, _, S, C = tram.plan(s)
    gx, gz, hw, hl = body
    gS, gC = 0.0, 1.0
    dx, dz = gx - X, gz - Z
    par, acr = abs(C * gC + S * gS), abs(S * gC - C * gS)
    w, l = 1.27 + margin, 7.23 + margin
    return (abs(dx * C - dz * S) < w + hw * par + hl * acr and abs(dx * S + dz * C) < l + hl * par + hw * acr
            and abs(dx * gC - dz * gS) < hw + w * par + l * acr and abs(dx * gS + dz * gC) < hl + l * par + w * acr)


def tread_floor(tram):
    if not hasattr(tram, '_floor'):
        tram._floor = tread_profile(tram)['floor']
    return tram._floor


def timeline(tram):
    """Door and motion events from the Anděl approach to the end of the terminus dwell."""
    events, prev = [], None
    for st in Motion(tram).run():
        state = ('open' if st.doors == 1 else 'moving doors' if st.doors > 0 else
                 'stopped' if st.speed == 0 else 'moving')
        if state != prev:
            events.append(dict(t=round(st.time, 3), station=round(st.station, 2), state=state))
            prev = state
    return events


def nearest_static(walker, x, z):
    gaps = [(walker.gap(x, z, boxes=[b]), b) for b in walker.box[(np.abs(walker.box[:, 0] - x) < 8) &
                                                                (np.abs(walker.box[:, 1] - z) < 8)]]
    if not gaps:
        return None
    g, b = min(gaps, key=lambda v: v[0])
    return dict(gap=round(g, 3), box=[round(float(v), 3) for v in b])


def earlier_point(tram, walker, lanes, crowd, profile, door=0.0):
    """Walk back from the terminus to the nearest station where all three doors pass."""
    for s in range(tram.end, tram.andel, -1):
        if all(boarding(tram, walker, s, d, lanes, crowd, profile)['usable'] for d in DOORS):
            return s
    return None


def analyse(quick=False):
    ground = Ground(RES / 'Smichov' / 'Ground.bytes')
    tram = Tram(RES / 'Transit' / 'Tram.bytes', RES / 'Transit' / 'Track.csv', ground)
    walker = Walker(ground, read_regions(RES / 'Smichov' / 'WalkSteps.csv'))
    lanes = read_lanes(RES / 'Traffic' / 'Lanes.csv')
    crowd = read_crowd(RES / 'Crowd' / 'Promenades.csv')
    profile = tread_profile(tram)
    lo, hi = doorway(tram, 0.0)
    doors = []
    for label, s in (('Anděl', tram.andel), ('terminus', tram.end)):
        for d in DOORS:
            row = boarding(tram, walker, s, d, lanes, crowd, profile)
            row['stop'] = label
            pad = platform(row, profile)
            row['pad'] = pad
            row['pad_test'] = test_platform(tram, walker, s, d, row, pad)
            row['nearest_static'] = nearest_static(walker, row['landing'][0], row['landing'][2])
            doors.append(row)
    end_ok = all(r['usable'] for r in doors if r['stop'] == 'terminus')
    cands, eyes = poses(tram, quick=quick)
    seated, standing = best(cands, 'seated'), best(cands, 'standing')
    pick = seated or standing
    if pick is None:
        raise ValueError('No rider pose clears the baked coach')
    o, R = tram.frame(tram.andel)
    ride_report = ride(tram, pick['eye'], lanes, walker)
    seat = tram.world(tram.andel + 1, pick['eye'])
    # StreetTram.Tick stops dead if the walker body passed to Step overlaps
    # the next pose, which is always true for a rider inside the coach.
    ride_report['rider_body_stops_tram'] = bool(envelope_occupied(tram, tram.andel + 1,
                                                                  (seat[0], seat[2], WALK_HALF, WALK_HALF)))
    for p in (seated, standing):
        if p:
            p['world_at_andel'] = [round(float(v), 3) for v in tram.world(tram.andel, p['eye'])]
    return dict(
        sources=['Transit/Track.csv', 'Transit/Tram.bytes', 'Smichov/Ground.bytes', 'Smichov/WalkSteps.csv',
                 'Traffic/Lanes.csv', 'Crowd/Promenades.csv'],
        stations=dict(andel=tram.andel, terminus=tram.end),
        coach=dict(profile=profile, doorway_half=[round(lo, 3), round(hi, 3)],
                   frame_andel=dict(origin=[round(float(v), 3) for v in o],
                                    yaw=round(tram.plan(tram.andel)[2], 3)),
                   frame_terminus=dict(origin=[round(float(v), 3) for v in tram.frame(tram.end)[0]],
                                       yaw=round(tram.plan(tram.end)[2], 3))),
        timeline=timeline(tram), doors=doors,
        terminus_usable=end_ok,
        earlier_point=None if end_ok else earlier_point(tram, walker, lanes, crowd, profile),
        eyes=eyes, seated=seated, standing=standing,
        free_seats=sum(not tram.occupied(seat) for seat in tram.seats()),
        clear_seats=sum(c['kind'] == 'seated' for c in cands),
        ride=ride_report)


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def render(report):
    return json.dumps(clean(report), ensure_ascii=False, indent=1) + '\n'


def doors_csv(report):
    head = ('stop,station,door,usable,landing_x,landing_y,landing_z,inside_x,inside_y,inside_z,'
            'kerb_offset,gap,first_rise,static_gap,traffic_gap,crowd_gap,pad_tiers,pad_heights,pad_passes,'
            'without_pad')
    rows = [head]
    for r in report['doors']:
        rows.append(','.join(str(v) for v in (
            r['stop'], r['station'], r['door'], int(r['usable']), *r['landing'], *r['inside'],
            r['kerb_offset'], r['gap'], r['first_rise'], r['static_gap'], r['traffic_gap'], r['crowd_gap'],
            r['pad']['tiers'], '/'.join(str(h) for h in r['pad']['heights']),
            int(r['pad_test']['passes']), int(r['pad_test']['without_pad']))))
    return '\n'.join(rows) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--check', action='store_true', help='fail if ride.json or doors.csv are stale')
    ap.add_argument('--out', type=Path, default=HERE)
    args = ap.parse_args(argv)
    report = analyse()
    files = {'ride.json': render(report), 'doors.csv': doors_csv(report)}
    if args.check:
        stale = [n for n, text in files.items()
                 if not (args.out / n).exists() or (args.out / n).read_text(encoding='utf8') != text]
        if stale:
            print('Stale outputs: ' + ', '.join(stale) + '. Run python3 -I unity/Tools/TramRide/tram_ride.py')
            return 1
        print('PASS  tram ride outputs are current')
        return 0
    for n, text in files.items():
        (args.out / n).write_text(text, encoding='utf8', newline='\n')
    s, st = report['seated'], report['standing']
    print(f"Boarding: {sum(r['usable'] for r in report['doors'])}/6 doors usable, "
          f"terminus {'usable' if report['terminus_usable'] else 'not usable'}")
    for kind, pose in (('Seated', s), ('Standing', st)):
        if pose:
            print(f"{kind} eye {pose['eye']} view {pose['view']}")
        else:
            print(f"{kind}: no clear pose")
    return 0


if __name__ == '__main__':
    sys.exit(main())
