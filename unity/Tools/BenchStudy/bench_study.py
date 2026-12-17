"""Find public seats a walking player can use, from the baked packs.

Tasks 140–142. Reads only committed resources: every PD01 pack under
Resources, the PG01 ground and obstacle boxes, WalkSteps.csv, Route.csv and
the crowd layout in Crowd/Promenades.csv. Writes seats.csv (one row per
detected seat, with its verdict), summary.json and the validated subset
of usable poses in Resources/Smichov/Benches.csv.

    python3 -I unity/Tools/BenchStudy/bench_study.py          # rewrite the tables
    python3 -I unity/Tools/BenchStudy/bench_study.py --check  # fail if stale

Coordinates are Unity metres, +X east, +Y up, +Z north. Yaw is a heading in
degrees: forward = (sin yaw, cos yaw), the convention of Promenades.csv and
DriveObstacle. The walking rules copied below are from
Assets/PragueDrive/Walking/WalkModel.cs and WalkContacts.cs and the seated
resident rules from Assets/PragueDrive/Crowd/StreetLife.cs at the base commit.
"""
import argparse
import csv
import gzip
import heapq
import io
import json
import math
import re
from pathlib import Path
import struct
import sys

import numpy as np
import shapely as sh
from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[1]
RESOURCES = UNITY / 'Assets/PragueDrive/Resources'
SMICHOV = RESOURCES / 'Smichov'

# WalkContacts.cs: the player is a world-aligned square of half size 0.28 m.
PLAYER_HALF = .28
# WalkModel.Footing: one riser of at most 0.225 m, a 0.30 m rise across
# probes 0.25 m either side, and at least 2 m from the district edge.
MAX_RISE, MAX_SPREAD, PROBE = .225, .30, .25
WEST, EAST, NORTH, SOUTH = -432., 336., 192., -2160.   # FreeDriveMap.cs
# StreetLife.cs: resident body box half size, the seated slat height range
# and the seated legs box (0.435 m ahead, half 0.21 across, 0.235 along).
RESIDENT_HALF = .23
SEAT_LOW, SEAT_HIGH = .40, .53
LEGS_AHEAD, LEGS_HALF_ACROSS, LEGS_HALF_ALONG = .435, .21, .235
# check_canopy_trial.py: seated eye height above the ground.
SEATED_EYE = 1.20

# Choices made for this study (not taken from game code).
HIP_HALF = .23            # half width of one sitter along the seat
HEAD_ROOM = .95           # clear height above the slat top for a sitter
BACK_INSET = .06          # hips start this far in front of the back edge
KNEE_REACH = .25          # knees overhang the front edge by this much
STAND_MARGIN = .02        # stand point clearance from every PG01 box
MAX_STAND_GAP = .45       # furthest the stand point may be from the seat front
SEAT_SPACING = .60        # spacing of sitting positions on a long seat
# Walking search to the nearest road surface: a fine grid nearby, then a
# coarser one for seats deep in a plaza. Every blocked cell is at least the
# 0.56 m player square wide, so a 0.4 m grid cannot step across one.
STREET_SEARCH = ((45., .20), (110., .40))
WALKER_MARGIN = .10       # minimum gap to a walking resident's path
WALKER_SEARCH = 10.       # walker gaps are capped at this distance
STILL_MARGIN = .50        # minimum gap to a standing or seated resident
VIEW_RAYS = np.arange(-40, 41, 5)
VIEW_RANGE = 80.

SURFACES = {0: 'asphalt', 1: 'setts', 2: 'pavement', 3: 'grass', 4: 'gravel'}   # Domovy.Ground kinds

DISTRICTS = {
    # Rough district centres in game metres, used only to label rows.
    'Anděl': (-30., 0.),
    'Ženské domovy': (-75., -380.),
    'Na Knížecí': (60., -375.),
    'Na Konvářce': (0., -1990.),
}
DISTRICT_RADIUS = 150.


# ----------------------------------------------------------------- readers

def read_pack(path):
    """PD01 batches: name, mode and triangle corners (n, 3, 3)."""
    data = gzip.decompress(Path(path).read_bytes())
    magic, length = struct.unpack_from('<4sI', data)
    if magic != b'PD01':
        return None
    offset = 8 + length
    out = []
    for item in json.loads(data[8:offset])['batches']:
        nv, ni = item['nv'], item['ni']
        p = np.frombuffer(data, '<f4', nv*3, offset).reshape(-1, 3); offset += nv*24
        if item['hasUV']:
            offset += nv*8
        if item['hasColor']:
            offset += nv*4
        idx = np.frombuffer(data, '<u4', ni, offset).reshape(-1, 3); offset += ni*4
        out.append((item['name'], item['mode'], p.astype(float)[idx]))
    if offset != len(data):
        raise ValueError(f'Trailing data in {path}')
    return out


def read_ground(path=SMICHOV / 'Ground.bytes'):
    """PG01 surface triangles with kinds, and the obstacle boxes (x, z, hw, hl, yaw)."""
    data = gzip.decompress(Path(path).read_bytes())
    magic, groups, count = struct.unpack_from('<4sII', data)
    if magic != b'PG01':
        raise ValueError('Expected PG01')
    offset, tris, kinds = 12, [], []
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', data, offset)
        offset += 5
        tris.append(np.frombuffer(data, '<f4', n*9, offset).reshape(-1, 3, 3))
        kinds.append(np.full(n, kind))
        offset += 36*n
    boxes = np.frombuffer(data, '<f4', count*5, offset).reshape(count, 5).astype(float)
    if offset + count*20 != len(data):
        raise ValueError('Trailing data in Ground.bytes')
    return np.concatenate(tris).astype(float), np.concatenate(kinds), boxes


def box_polygons(boxes, grow=0.):
    """DriveObstacle footprints: width axis (cos, -sin), length axis (sin, cos)."""
    x, z, w, h, yaw = (np.asarray(c, float)[:, None] for c in np.atleast_2d(boxes).T)
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    u, v = (w + grow) * [-1, 1, 1, -1], (h + grow) * [-1, -1, 1, 1]
    return sh.polygons(np.stack((x + c*u + s*v, z - s*u + c*v), axis=-1))


def player_reach(boxes):
    """Minkowski sum of each box with the world-aligned player square."""
    square = sh.box(-PLAYER_HALF, -PLAYER_HALF, PLAYER_HALF, PLAYER_HALF)
    out = []
    for poly in box_polygons(boxes):
        corners = np.asarray(poly.exterior.coords)[:4]
        pts = (corners[:, None, :] + np.asarray(square.exterior.coords)[None, :4, :]).reshape(-1, 2)
        out.append(sh.MultiPoint(pts).convex_hull)
    return np.array(out, dtype=object)


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


class Ground:
    """Highest baked surface under a point, raised by WalkSteps treads (WalkModel.Support)."""

    def __init__(self, tris, kinds, steps):
        self.tris, self.kinds = tris, kinds
        self.tree = sh.STRtree(sh.polygons(tris[:, :, [0, 2]]))
        self.steps = steps

    def terrain(self, x, z):
        x, z = np.atleast_1d(x).astype(float), np.atleast_1d(z).astype(float)
        hit, tri = self.tree.query(sh.points(x, z), predicate='intersects')
        y = np.full(len(x), -np.inf)
        kind = np.full(len(x), -1)
        a, b, c = (self.tris[tri, i] for i in range(3))
        n = np.cross(b-a, c-a)
        level = a[:, 1] - (n[:, 0]*(x[hit]-a[:, 0]) + n[:, 2]*(z[hit]-a[:, 2]))/n[:, 1]
        order = np.lexsort((level, hit))
        y[hit[order]] = level[order]
        kind[hit[order]] = self.kinds[tri[order]]
        return y, kind

    def support(self, x, z):
        y, kind = self.terrain(x, z)
        x, z = np.atleast_1d(x).astype(float), np.atleast_1d(z).astype(float)
        for sx, sz, hw, hl, yaw, height in self.steps:
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            dx, dz = x - sx, z - sz
            on = (np.abs(dx*c - dz*s) <= hw + .001) & (np.abs(dx*s + dz*c) <= hl + .001) & (height > y)
            y = np.where(on, height, y)
            kind = np.where(on, 2, kind)
        return y, kind

    def footing(self, x, z):
        """WalkModel.Footing without the riser test: grade and district edge."""
        x, z = np.atleast_1d(x).astype(float), np.atleast_1d(z).astype(float)
        probes = [(0, 0), (-PROBE, 0), (PROBE, 0), (0, -PROBE), (0, PROBE)]
        heights = np.stack([self.terrain(x+dx, z+dz)[0] for dx, dz in probes])
        edge = np.minimum(np.minimum(x - WEST, EAST - x), np.minimum(z - SOUTH, NORTH - z))
        finite = np.isfinite(heights).all(0)
        spread = np.where(finite, np.ptp(np.where(finite, heights, 0), axis=0), np.inf)
        return finite & (spread <= MAX_SPREAD) & (edge >= 2)


# ------------------------------------------------------------- the world

class World:
    def __init__(self):
        tris, kinds, self.boxes = read_ground()
        steps = [[float(r[k]) for k in ('x', 'z', 'halfWidth', 'halfLength', 'yaw', 'height')]
                 for r in read_csv(SMICHOV / 'WalkSteps.csv')]
        self.ground = Ground(tris, kinds, steps)
        self.box_shapes = box_polygons(self.boxes)
        self.box_tree = sh.STRtree(self.box_shapes)
        self.reach = player_reach(self.boxes)
        self.reach_tree = sh.STRtree(self.reach)
        packs, names, modes, triangles = [], [], [], []
        for path in sorted(RESOURCES.rglob('*.bytes')):
            batches = read_pack(path)
            if batches is None:
                continue
            for name, mode, tri in batches:
                packs.append(path.relative_to(RESOURCES).with_suffix('').as_posix())
                names.append(name)
                modes.append(mode)
                triangles.append(tri)
        # Moving models (the GT, the tram, fleet cars and residents) are placed
        # at runtime, so their pack coordinates are not world positions.
        moving = ('Car/', 'Transit/', 'Fleet/', 'Crowd/', 'Cabin/', 'Radio/', 'Hud/')
        keep = [i for i, p in enumerate(packs) if not p.startswith(moving)]
        self.batch_pack = [packs[i] for i in keep]
        self.batch_name = [names[i] for i in keep]
        self.batch_mode = [modes[i] for i in keep]
        counts = [len(triangles[i]) for i in keep]
        self.tri = np.concatenate([triangles[i] for i in keep])
        self.tri_batch = np.repeat(np.arange(len(keep)), counts)
        lo, hi = self.tri.min(1), self.tri.max(1)
        self.tri_lo, self.tri_hi = lo, hi
        self.tri_tree = sh.STRtree(sh.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2]))
        self.route = read_csv(SMICHOV / 'Route.csv')
        self.route_xz = np.array([[float(r['x']), float(r['z'])] for r in self.route])
        self.people = read_csv(RESOURCES / 'Crowd/Promenades.csv')

    def near(self, polygon):
        return self.tri_tree.query(polygon)

    def street(self, x, z):
        i = int(np.argmin(np.hypot(*(self.route_xz - [x, z]).T)))
        return self.route[i]['street'], float(self.route[i]['s'])


def district(x, z):
    best = min(DISTRICTS, key=lambda k: math.hypot(x - DISTRICTS[k][0], z - DISTRICTS[k][1]))
    d = math.hypot(x - DISTRICTS[best][0], z - DISTRICTS[best][1])
    return best if d <= DISTRICT_RADIUS else ''


# --------------------------------------------------------- seat geometry

def frame(yaw):
    a = math.radians(yaw)
    forward = np.array([math.sin(a), math.cos(a)])
    right = np.array([math.cos(a), -math.sin(a)])
    return forward, right


def rect(centre, forward, right, along, across_lo, across_hi):
    """Rectangle spanning ±along on `right` and [lo, hi] on `forward`."""
    c = np.asarray(centre, float)
    pts = [c + right*a + forward*b for a, b in
           ((-along, across_lo), (along, across_lo), (along, across_hi), (-along, across_hi))]
    return sh.Polygon(pts)


def clip_slab(tri, lo, hi):
    """Part of a triangle between two heights, projected to XZ (or None)."""
    poly = [tuple(p) for p in tri]
    for level, keep_above in ((lo, True), (hi, False)):
        out = []
        for i in range(len(poly)):
            a, b = poly[i], poly[(i+1) % len(poly)]
            ina = a[1] >= level if keep_above else a[1] <= level
            inb = b[1] >= level if keep_above else b[1] <= level
            if ina:
                out.append(a)
            if ina != inb:
                t = (level - a[1]) / (b[1] - a[1])
                out.append(tuple(a[k] + t*(b[k]-a[k]) for k in range(3)))
        poly = out
        if not poly:
            return None
    pts = np.array(poly)[:, [0, 2]]
    if len(pts) < 3:
        return sh.LineString(pts) if len(pts) == 2 else Point(pts[0])
    shape = sh.MultiPoint(pts).convex_hull
    return shape


def obstructions(world, footprint, lo, hi, skip=None):
    """Triangles of the packs that enter the prism footprint × [lo, hi]."""
    found = []
    for i in world.near(footprint):
        if world.tri_hi[i, 1] < lo or world.tri_lo[i, 1] > hi:
            continue
        if skip is not None and skip(i):
            continue
        part = clip_slab(world.tri[i], lo, hi)
        if part is None:
            continue
        inter = part.intersection(footprint)
        if not inter.is_empty and (inter.area > 1e-6 or inter.length > 1e-4):
            found.append(i)
    return found


def seat_surfaces(world):
    """Seat-height timber tops: the dominant flat level inside each PG01 box."""
    up = world.tri
    n = np.cross(up[:, 1]-up[:, 0], up[:, 2]-up[:, 0])
    length = np.linalg.norm(n, axis=1)
    flat = (length > 1e-9) & (n[:, 1] > .9999*np.maximum(length, 1e-12)) & (np.ptp(up[:, :, 1], axis=1) < .001)
    solid = np.array([world.batch_mode[b] == 'solid' for b in world.tri_batch])
    idx = np.nonzero(flat & solid)[0]
    centre = up[idx].mean(1)
    ground, _ = world.ground.terrain(centre[:, 0], centre[:, 2])
    above = centre[:, 1] - ground
    keep = (above >= SEAT_LOW - .02) & (above <= SEAT_HIGH + .03)
    idx, centre = idx[keep], centre[keep]
    pi, bi = world.box_tree.query(sh.points(centre[:, 0], centre[:, 2]), predicate='within')
    found = []
    for b in np.unique(bi):
        mine = idx[pi[bi == b]]
        level = np.round(world.tri[mine, 0, 1], 3)
        area = length[mine] / 2
        levels, inverse = np.unique(level, return_inverse=True)
        totals = np.bincount(inverse, weights=area)
        top = levels[np.argmax(totals)]
        faces = mine[np.abs(level - top) < .0015]
        surface = sh.union_all(sh.polygons(world.tri[faces][:, :, [0, 2]]))
        rot = surface.minimum_rotated_rectangle
        coords = np.asarray(rot.exterior.coords)[:4]
        edges = np.diff(np.vstack([coords, coords[:1]]), axis=0)
        sides = np.hypot(*edges.T)
        long_edge = edges[int(np.argmax(sides))]
        seat_len, seat_depth = sides.max(), sides.min()
        # Simple slatted seats: a strip at least one sitter long, 0.30–0.65 m deep,
        # mostly filled by timber (slat gaps allowed) and level to a millimetre.
        if not (seat_len >= .90 and .30 <= seat_depth <= .65):
            continue
        if surface.area < .55 * rot.area:
            continue
        axis = long_edge / np.hypot(*long_edge)
        centre_xz = np.asarray(rot.centroid.coords[0])
        yaw_axis = math.degrees(math.atan2(axis[0], axis[1]))
        batches = sorted({world.batch_name[world.tri_batch[i]] for i in faces})
        packs = sorted({world.batch_pack[world.tri_batch[i]] for i in faces})
        found.append(dict(box=int(b), top=float(top), centre=centre_xz, axis=axis, length=float(seat_len),
                          depth=float(seat_depth), surface=surface, faces=faces,
                          batch='; '.join(batches), pack='; '.join(packs), axis_yaw=yaw_axis))
    return found


def backrest_side(world, seat):
    """+1 or -1 for the side holding a back or screen, 0 if none."""
    axis = seat['axis']
    normal = np.array([axis[1], -axis[0]])
    half = seat['length']/2
    reach = seat['depth']/2 + .30
    zone = rect(seat['centre'], normal, axis, half, -reach, reach)
    lo, hi = seat['top'] + .15, seat['top'] + .60
    weights = 0.
    total = 0.
    for i in obstructions(world, zone, lo, hi,
                          skip=lambda i: world.batch_mode[world.tri_batch[i]] not in ('solid', 'glass')):
        part = clip_slab(world.tri[i], lo, hi)
        inter = part.intersection(zone)
        if inter.is_empty:
            continue
        c = np.asarray(inter.centroid.coords[0]) - seat['centre']
        size = max(inter.area, inter.length * .01, 1e-6)
        weights += size * float(c @ normal)
        total += size
    if total < .01:
        return 0
    mean = weights / total
    if abs(mean) < .05:
        return 0
    return 1 if mean > 0 else -1


def sitting_positions(world, seat, facing):
    """Along-seat offsets with a clear hip and head volume, nearest the centre first."""
    axis = seat['axis']
    forward = facing * np.array([axis[1], -axis[0]])
    back, front = -seat['depth']/2 + BACK_INSET, seat['depth']/2 + KNEE_REACH
    lo, hi = seat['top'] + .015, seat['top'] + HEAD_ROOM
    usable = seat['length']/2 - HIP_HALF
    offsets = np.round(np.arange(-math.floor(usable/.05)*.05, usable + 1e-9, .05), 3)
    offsets = sorted(offsets, key=lambda o: (abs(o), o))
    clear, blockers = [], {}
    for o in offsets:
        centre = seat['centre'] + axis*o
        zone = rect(centre, forward, axis, HIP_HALF, back, front)
        # The sitter needs timber under the hips, not a slat gap or the end.
        hips = rect(centre, forward, axis, HIP_HALF, back, seat['depth']/2)
        if seat['surface'].intersection(hips).area < .55 * hips.area:
            continue
        hits = obstructions(world, zone, lo, hi)
        if not hits:
            clear.append(o)
        elif not blockers:
            blockers = {world.batch_name[world.tri_batch[i]] for i in hits}
    chosen = []
    for o in clear:
        if all(abs(o - c) >= SEAT_SPACING - 1e-9 for c in chosen):
            chosen.append(o)
    return chosen, sorted(blockers)


def stand_point(world, seat, root, forward):
    """First point ahead of the seat front where the player square fits."""
    front = seat['depth']/2
    for gap in np.arange(0, MAX_STAND_GAP + 1e-9, .01):
        d = front + PLAYER_HALF*(abs(forward[0]) + abs(forward[1])) + gap
        p = root + forward*d
        sq = sh.box(p[0]-PLAYER_HALF, p[1]-PLAYER_HALF, p[0]+PLAYER_HALF, p[1]+PLAYER_HALF)
        hits = world.box_tree.query(sq.buffer(STAND_MARGIN, join_style='mitre'), predicate='intersects')
        if len(hits) == 0:
            near = world.box_tree.query(sq.buffer(1.5))
            clearance = min([sq.distance(world.box_shapes[i]) for i in near], default=1.5)
            return p, float(d), float(gap), float(clearance)
    return None, None, None, None


def walk_to_street(world, start):
    for radius, grid in STREET_SEARCH:
        found, reached = walk_grid(world, start, radius, grid)
        if found is not None:
            return found, reached
    return None, reached


def walk_grid(world, start, radius, grid):
    """Grid search over walkable cells to the nearest road surface (kind 0)."""
    n = int(round(2*radius/grid)) + 1
    xs = start[0] - radius + grid*np.arange(n)
    zs = start[1] - radius + grid*np.arange(n)
    gx, gz = np.meshgrid(xs, zs)
    fx, fz = gx.ravel(), gz.ravel()
    height, kind = world.ground.support(fx, fz)
    window = sh.box(xs[0]-1, zs[0]-1, xs[-1]+1, zs[-1]+1)
    blocked = np.zeros(len(fx), bool)
    for i in world.reach_tree.query(window):
        blocked |= sh.contains_xy(world.reach[i], fx, fz)
    ok = ~blocked & np.isfinite(height) & world.ground.footing(fx, fz)
    ok, height, kind = ok.reshape(n, n), height.reshape(n, n), kind.reshape(n, n)
    centre = (n//2, n//2)
    if not ok[centre]:
        return None, 0
    dist = np.full((n, n), np.inf)
    dist[centre] = 0
    heap = [(0., centre)]
    steps = [(-1, 0, 1.), (1, 0, 1.), (0, -1, 1.), (0, 1, 1.),
             (-1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)), (1, 1, math.sqrt(2))]
    reached = 0
    while heap:
        d, (j, i) = heapq.heappop(heap)
        if d > dist[j, i]:
            continue
        reached += 1
        if kind[j, i] == 0:
            return d*grid, reached
        for dj, di, w in steps:
            jj, ii = j+dj, i+di
            if not (0 <= jj < n and 0 <= ii < n) or not ok[jj, ii]:
                continue
            if abs(height[jj, ii] - height[j, i]) > MAX_RISE:
                continue
            if dj and di and not (ok[j, ii] and ok[jj, i]):
                continue
            nd = d + w
            if nd < dist[jj, ii]:
                dist[jj, ii] = nd
                heapq.heappush(heap, (nd, (jj, ii)))
    return None, reached


def residents(world):
    walkers, still = [], []
    for r in world.people:
        a = (float(r['x0']), float(r['z0']))
        b = (float(r['x1']), float(r['z1']))
        role = r['role']
        if role == '0':
            walkers.append(LineString([a, b]))
        elif role == '4':
            yaw = float(r['heading'])
            f, rt = frame(yaw)
            legs = rect(np.array(a) + f*LEGS_AHEAD, f, rt, LEGS_HALF_ACROSS, -LEGS_HALF_ALONG, LEGS_HALF_ALONG)
            still.append(('seated', Point(a), legs))
        else:
            body = sh.box(a[0]-RESIDENT_HALF, a[1]-RESIDENT_HALF, a[0]+RESIDENT_HALF, a[1]+RESIDENT_HALF)
            still.append(('standing', Point(a), body))
    return walkers, still


def view(world, eye, yaw, own_box):
    """Clear plan distance along a fan of rays, against PG01 boxes and building walls."""
    lengths = []
    for d in VIEW_RAYS:
        f, _ = frame(yaw + d)
        ray = LineString([eye, eye + f*VIEW_RANGE])
        best = VIEW_RANGE
        for i in world.box_tree.query(ray, predicate='intersects'):
            if i == own_box:
                continue
            best = min(best, Point(eye).distance(world.box_shapes[i].intersection(ray)))
        lengths.append(best)
    return np.array(lengths)


def cover(world, root, top):
    """What covers the sitter 1–4 m above the slat: 'roof', 'tree' or ''."""
    p = Point(root)
    lo, hi = top + 1.0, top + 4.0
    kinds = set()
    for i in world.near(p):
        if world.tri_hi[i, 1] < lo or world.tri_lo[i, 1] > hi:
            continue
        if sh.polygons(world.tri[i][:, [0, 2]]).covers(p):
            name = world.batch_name[world.tri_batch[i]]
            kinds.add('tree' if name.startswith('Leaf') else 'roof')
    return 'roof' if 'roof' in kinds else 'tree' if kinds else ''


# --------------------------------------------------------------- study

def study(world=None):
    world = world or World()
    walkers, still = residents(world)
    walker_tree = sh.STRtree(walkers)
    rows = []
    for seat in sorted(seat_surfaces(world), key=lambda s: (round(s['centre'][1], 2), round(s['centre'][0], 2))):
        place = district(*seat['centre'])
        if not place:
            continue
        back = backrest_side(world, seat)
        facings = [-back] if back else [1, -1]
        for facing in facings:
            axis = seat['axis']
            forward = facing * np.array([axis[1], -axis[0]])
            yaw = math.degrees(math.atan2(forward[0], forward[1]))
            offsets, blockers = sitting_positions(world, seat, facing)
            if not offsets:
                why = 'no clear sitting position'
                if blockers:
                    why += ' (hip or head space enters ' + ', '.join(blockers) + ')'
                rows.append(row(world, seat, place, yaw, None, why, back))
                continue
            for o in offsets:
                root = seat['centre'] + axis*o
                rows.append(evaluate(world, seat, place, yaw, forward, root, back, walkers, walker_tree, still))
    return rows


def row(world, seat, place, yaw, root, reason, back):
    x, z = (root if root is not None else seat['centre'])
    street, station = world.street(x, z)
    ground, _ = world.ground.support(x, z)
    return dict(
        id='', district=place, street=street, route_m=round(station, 1), status='rejected', reason=reason,
        x=round(float(x), 3), y=round(float(seat['top']), 3), z=round(float(z), 3), yaw=round(yaw % 360, 2),
        seat_height=round(float(seat['top'] - ground[0]), 3), slat_above_root=round(float(seat['top'] - ground[0]), 4), stand_x='', stand_y='', stand_z='',
        stand_gap='', stand_clearance='', approach_m='', walker_gap='', resident_gap='',
        view_median='', view_min='', cover='', stand_surface='', backrest='yes' if back else 'no',
        seat_length=round(seat['length'], 3), seat_depth=round(seat['depth'], 3),
        box=seat['box'], pack=seat['pack'], batch=seat['batch'])


def evaluate(world, seat, place, yaw, forward, root, back, walkers, walker_tree, still):
    out = row(world, seat, place, yaw, root, '', back)
    problems = []
    ground_root, _ = world.ground.support(*root)
    out['slat_above_root'] = round(float(seat['top'] - ground_root[0]), 4)
    seat_height = seat['top'] - ground_root[0]
    stand, distance, gap, clearance = stand_point(world, seat, root, forward)
    if stand is None:
        problems.append('no stand point within %.2f m' % MAX_STAND_GAP)
    else:
        sy, skind = world.ground.support(*stand)
        out.update(stand_x=round(float(stand[0]), 3), stand_y=round(float(sy[0]), 3), stand_z=round(float(stand[1]), 3),
                   stand_surface=SURFACES.get(int(skind[0]), 'none'),
                   stand_gap=round(gap, 3), stand_clearance=round(clearance, 3))
        seat_height = seat['top'] - sy[0]
        if not world.ground.footing(*stand)[0]:
            problems.append('stand point fails the walking grade or edge rule')
        square = sh.box(stand[0]-PLAYER_HALF, stand[1]-PLAYER_HALF, stand[0]+PLAYER_HALF, stand[1]+PLAYER_HALF)
        f, rt = forward, np.array([forward[1], -forward[0]])
        legs = rect(root + f*LEGS_AHEAD, f, rt, LEGS_HALF_ACROSS, -LEGS_HALF_ALONG, LEGS_HALF_ALONG)
        body = sh.union_all([square, legs])
        near = walker_tree.query(body.buffer(WALKER_SEARCH))
        walker_gap = min([body.distance(walkers[i]) - RESIDENT_HALF for i in near] + [WALKER_SEARCH])
        resident_gap = min([min(body.distance(s), Point(root).distance(p)) for _, p, s in still], default=99.)
        out.update(walker_gap=round(float(walker_gap), 3), resident_gap=round(float(resident_gap), 3))
        if walker_gap < WALKER_MARGIN:
            problems.append('a walking resident passes %.2f m from the sitter' % walker_gap)
        if resident_gap < STILL_MARGIN:
            problems.append('a resident is already here (%.2f m)' % resident_gap)
        # Legs box must clear static obstacles other than this seat's own box.
        hits = [i for i in world.box_tree.query(legs, predicate='intersects') if i != seat['box']]
        if hits:
            problems.append('knees enter obstacle box %d' % hits[0])
    out['seat_height'] = round(float(seat_height), 3)
    if not (SEAT_LOW <= seat_height <= SEAT_HIGH):
        problems.append('seat %.3f m above the stand point, outside %.2f–%.2f' % (seat_height, SEAT_LOW, SEAT_HIGH))
    if not problems:
        approach, _ = walk_to_street(world, stand)
        if approach is None:
            problems.append('no walking route to a road within %.0f m' % STREET_SEARCH[-1][0])
        else:
            out['approach_m'] = round(approach, 2)
    eye = np.asarray(root, float)
    lengths = view(world, eye, yaw, seat['box'])
    out.update(view_median=round(float(np.median(lengths)), 1), view_min=round(float(lengths.min()), 1),
               cover=cover(world, root, seat['top']))
    if problems:
        out.update(status='rejected', reason='; '.join(problems))
    else:
        out.update(status='candidate', reason=describe(out))
    return out


def describe(r):
    covered = {'roof': 'under a roof', 'tree': 'under a tree', '': 'open sky'}[r['cover']]
    parts = [f"{'bench with back' if r['backrest'] == 'yes' else 'backless seat'} {covered},"
             f" nearest drive street {r['street']} (route {r['route_m']:.0f} m)",
             f"slat {r['seat_height']:.2f} m over the {r['stand_surface']} stand point",
             f"{r['approach_m']:.1f} m walk from the road",
             f"plan view {r['view_median']:.0f} m median ahead",
             (f"nearest walking resident path {r['walker_gap']:.2f} m" if r['walker_gap'] < WALKER_SEARCH
              else f"no walking resident path within {WALKER_SEARCH:.0f} m")]
    return '; '.join(parts)


FIELDS = ['id', 'status', 'district', 'street', 'route_m', 'x', 'y', 'z', 'yaw', 'seat_height', 'slat_above_root',
          'stand_x', 'stand_y', 'stand_z', 'stand_gap', 'stand_clearance', 'approach_m',
          'walker_gap', 'resident_gap', 'view_median', 'view_min', 'cover', 'stand_surface', 'backrest',
          'seat_length', 'seat_depth', 'box', 'pack', 'batch', 'reason']


def number(rows):
    counter = {}
    code = {'Anděl': 'AN', 'Ženské domovy': 'ZD', 'Na Knížecí': 'NK', 'Na Konvářce': 'KO'}
    for r in rows:
        k = code[r['district']]
        counter[k] = counter.get(k, 0) + 1
        r['id'] = f'{k}{counter[k]:02d}'
    return rows


def render(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, FIELDS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow(r)
    summary = dict(
        task='140-142 bench study',
        seats_detected=len({r['box'] for r in rows}),
        rows=len(rows),
        candidates=sum(r['status'] == 'candidate' for r in rows),
        by_district={d: dict(detected=len({r['box'] for r in rows if r['district'] == d}),
                             candidates=sum(r['status'] == 'candidate' and r['district'] == d for r in rows))
                     for d in DISTRICTS},
        rejected=dict(sorted(__import__('collections').Counter(
            re.sub(r' -?[0-9.]+ m', ' N m', r['reason'].split(' (')[0]) for r in rows if r['status'] == 'rejected').items())),
    )
    return buf.getvalue(), json.dumps(summary, ensure_ascii=False, indent=1) + '\n'


def runtime(rows):
    # Keep measured and rejected alternatives in the offline survey.
    # Only the seven coordinates and the reference id travel with the game.
    fields = ('id', 'x', 'y', 'z', 'yaw', 'stand_x', 'stand_y', 'stand_z')
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator='\n')
    writer.writerow(fields)
    for r in rows:
        if r['status'] == 'candidate':
            writer.writerow([r[k] for k in fields])
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--check', action='store_true', help='fail if seats.csv or summary.json is stale')
    args = parser.parse_args()
    rows = number(study())
    table, summary = render(rows)
    targets = {HERE / 'seats.csv': table, HERE / 'summary.json': summary,
               SMICHOV / 'Benches.csv': runtime(rows)}
    if args.check:
        stale = [p.name for p, text in targets.items() if not p.exists() or p.read_text(encoding='utf-8') != text]
        if stale:
            sys.exit('Stale: ' + ', '.join(stale))
        print('BenchStudy outputs are current.')
        return
    for p, text in targets.items():
        p.write_text(text, encoding='utf-8')
    print(summary)


if __name__ == '__main__':
    main()
