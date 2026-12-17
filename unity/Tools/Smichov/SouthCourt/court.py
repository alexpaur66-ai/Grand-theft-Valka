"""Plan the Ženské domovy south court: apron, keep-clear aisle, bays and paint.

    python3 unity/Tools/Smichov/SouthCourt/court.py            # write court.json and proposed-collisions.json
    python3 unity/Tools/Smichov/SouthCourt/court.py --check    # rebuild and compare
    python3 unity/Tools/Smichov/SouthCourt/court.py --pack     # bake SouthCourt.bytes (needs the apron in Ground)

Map features: © OpenStreetMap contributors, ODbL 1.0 (sources.json). The
parking outline, aisle loop, grass, drive and lift gate are measured from OSM.
Tree trunks come from data/foliage-collisions.json and the boom housing from
DomovyEdge/proposed-collisions.json. Bay sizes, aisle width, island radius,
paint and wheel stops are estimates. See README.md.

The generator changes no shared surface. `court.json` holds the apron polygon
for surfaces.py, the unpaved islands, the keep-clear polygon and the candidate
bays. The PD01 paint pack is only baked when every paint strip lies on baked
asphalt: until the apron is in Ground.bytes, `--pack` refuses.
"""
import argparse
import csv
import gzip
import json
import math
from pathlib import Path
import struct
import sys
import tempfile

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))
sys.path.insert(0, str(SMICHOV / 'Domovy'))
sys.path.insert(0, str(SMICHOV.parent / 'Fleet'))
from geometry import DATA, RES, write_pack  # noqa: E402
from markings import PavedFaces, Strips  # noqa: E402
import parking  # noqa: E402  (Fleet: parked car envelopes)

SOURCES = HERE / 'sources.json'
PLAN = HERE / 'court.json'
ROWS = HERE / 'proposed-collisions.json'
PACK = RES / 'SouthCourt.bytes'
EDGE_ROWS = SMICHOV / 'DomovyEdge' / 'proposed-collisions.json'
PROMENADES = RES.parent / 'Crowd' / 'Promenades.csv'

PARKING, AISLE, DRIVE, GRASS, GATE = 779837366, 1567064527, 30625498, 1536120648, 338726882

# Estimates. Typical Czech practice (ČSN 73 6056) for 90° bays is 2.5 x 5.0 m
# with a 6.0 m aisle. Parallel bays use 6.0 x 2.3 m. Not measured on site.
AISLE_HALF = 3.0
BAY_W, BAY_L = 2.50, 5.00
PARA_L, PARA_W = 6.00, 2.30
EDGE = .20                          # bays stay this far inside the apron edge
MANOEUVRE = 6.0                     # clear apron in front of a 90° bay
ISLAND_R = 1.0                      # unpaved disc around each trunk
HOUSING_PAD = .30                   # unpaved verge around the boom housing
GATE_RUN = 6.0                      # no bay within 6 m north of the boom
GATE_PAD = .50                      # beyond the housing, across the drive
OBSTACLE_PAD = .30                  # bays keep this from any PG01 box
WALKER = .67                        # Crowd/routes.py clearance
STEP = .1                           # bay search step along each aisle leg
TOUCH = .02                         # m², shared edges after the 5 mm grid

# Paint and wheel stops. Estimates, kept restrained.
LINE_W, LINE_LEN, TICK_LEN = .12, 4.60, 2.00
PAINT_LIFT = .009                   # as markings.py
STOP_LEN, STOP_W, STOP_H, STOP_SETBACK = 1.60, .15, .10, .60
STOP_REACH = 1.5                    # head within this of the unpaved edge
CONCRETE, CONCRETE_SIDE = (185, 182, 174), (160, 157, 150)

# The player's GT, from Simulation/DriveModel.cs: origin midway between the
# axles, half width .915, half length 2.12, half wheelbase 1.24, full lock
# .637 rad at walking pace.
GT = dict(half_width=.915, half_length=2.12, axle=1.24, lock=.637)


# ---------------------------------------------------------------- inputs

def sources():
    return json.loads(SOURCES.read_text(encoding='utf-8'))


def feature(ident):
    data = sources()
    found = [f for f in data['ways'] + data['nodes'] if f['id'] == ident]
    if len(found) != 1:
        raise KeyError(ident)
    return found[0]


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def yaw_of(direction):
    """Degrees clockwise from +Z (north)."""
    return math.degrees(math.atan2(direction[0], direction[1]))


def heading(yaw):
    a = math.radians(yaw)
    return np.array([math.sin(a), math.cos(a)])


def box(x, z, half_width, half_length, yaw):
    """PG01 row as a polygon. The length axis points along yaw."""
    f = heading(yaw)
    r = np.array([f[1], -f[0]])
    c = np.array([x, z])
    return sh.Polygon([c - r*half_width - f*half_length, c + r*half_width - f*half_length,
                       c + r*half_width + f*half_length, c - r*half_width + f*half_length])


def read_obstacles(path=RES / 'Ground.bytes'):
    data = gzip.decompress(Path(path).read_bytes())
    magic, groups, walls = struct.unpack_from('<4sII', data)
    if magic != b'PG01':
        raise ValueError('Expected PG01')
    offset = 12
    for _ in range(groups):
        _, n = struct.unpack_from('<BI', data, offset)
        offset += 5 + 36*n
    rows = np.frombuffer(data, '<f4', walls*5, offset).reshape(-1, 5).astype(float)
    if offset + walls*20 != len(data):
        raise ValueError('Unexpected PG01 length')
    return rows


def without_occupants(rows, fleet_tail, configured):
    """Remove only unambiguous, installed court cars from the static site survey."""
    keep = np.ones(len(rows), dtype=bool)
    for row in configured:
        if row not in fleet_tail:
            continue
        # The ground stores all five numbers as float32. Never clear a nearby
        # obstacle by position alone, or guess which of two identical boxes is ours.
        match = (rows == np.asarray(row, dtype='<f4')).all(axis=1)
        if match.sum() == 1:
            keep[match] = False
    return rows[keep]


def read_ground(path=RES / 'Ground.bytes'):
    """[(kind, float32 triangles)] in the form markings.PavedFaces expects."""
    data = gzip.decompress(Path(path).read_bytes())
    _, groups, _ = struct.unpack_from('<4sII', data)
    offset, out = 12, []
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', data, offset)
        offset += 5
        out.append((kind, np.frombuffer(data, '<f4', n*9, offset).reshape(-1, 3, 3)))
        offset += 36*n
    return out


def trunks(near):
    rows = json.loads((DATA / 'foliage-collisions.json').read_text(encoding='utf-8'))
    return [r for r in rows if near.distance(sh.Point(r[0], r[1])) < ISLAND_R + .5]


def walkers():
    out = []
    with PROMENADES.open(encoding='utf-8') as f:
        for row in csv.DictReader(f):
            a = (float(row['x0']), float(row['z0']))
            b = (float(row['x1']), float(row['z1']))
            out.append(sh.LineString([a, b]) if a != b else sh.Point(a))
    return out


# ---------------------------------------------------------------- vehicles

def fleet_envelope():
    """Largest parked-car envelope in the Fleet (half width, half length)."""
    return (max(s.envelope[0] for s in parking.SHAPES), max(s.envelope[1] for s in parking.SHAPES))


def car(x, z, yaw, half_width, half_length):
    return box(x, z, half_width, half_length, yaw)


def sweep(start, yaw, moves, car_dims=GT, step=.05):
    """Poses of a bicycle model. moves: [(distance, curvature sign)].

    The origin is midway between the axles. Positive distance drives
    forward. Curvature sign +1 turns right (clockwise), -1 left, 0 straight,
    at full lock.
    """
    axle = car_dims['axle']
    radius = 2*axle/math.tan(car_dims['lock'])        # at the rear axle
    rear = np.asarray(start, float) - heading(yaw)*axle
    h = math.radians(yaw)
    poses = [(*(rear + heading(math.degrees(h))*axle), math.degrees(h))]
    for distance, turn in moves:
        n = max(1, int(math.ceil(abs(distance)/step)))
        ds = distance/n
        for _ in range(n):
            mid = h + turn*ds/radius/2
            rear = rear + ds*np.array([math.sin(mid), math.cos(mid)])
            h += turn*ds/radius
            centre = rear + np.array([math.sin(h), math.cos(h)])*axle
            poses.append((float(centre[0]), float(centre[1]), math.degrees(h)))
    return poses


def swept(poses, car_dims=GT):
    return sh.union_all([car(x, z, y, car_dims['half_width'], car_dims['half_length']) for x, z, y in poses])


def angle_between(a, b):
    d = (a - b + 180) % 360 - 180
    return abs(d)


# ---------------------------------------------------------------- plan

class Court:
    def __init__(self):
        park = feature(PARKING)
        self.parking = sh.Polygon(park['xz'])
        self.grass = sh.Polygon(feature(GRASS)['xz'])
        self.aisle_line = sh.LineString(feature(AISLE)['xz'])
        drive = feature(DRIVE)['xz']
        self.gate = np.asarray(feature(GATE)['xz'], float)
        if np.linalg.norm(np.asarray(drive[-1]) - self.gate) > .01:
            raise ValueError('The lift gate is no longer the end of the drive')
        if np.linalg.norm(np.asarray(feature(AISLE)['xz'][0]) - self.gate) > .01:
            raise ValueError('The aisle loop no longer starts at the lift gate')
        self.along = unit(self.gate - np.asarray(drive[-2], float))    # entering car
        self.obstacles = read_obstacles()
        if (HERE / 'fleet.json').exists():
            # The exit search below already occupies every other bay with
            # the largest Fleet envelope. Its own bay must be empty to test it.
            fleet = json.loads(parking.BOXFILE.read_text(encoding='utf-8'))
            self.obstacles = without_occupants(
                self.obstacles, fleet[parking.STREET_FLEET_COUNT:], parking.south_boxes())
        self.report = {}
        self.plan_apron()
        self.plan_keep_clear()
        self.plan_bays()
        self.check_exits()
        self.plan_paint()
        self.plan_stops()

    # -- apron

    def plan_apron(self):
        self.trunks = trunks(self.parking)
        if len(self.trunks) != 2:
            raise ValueError(f'Expected two trunks at the south court, found {len(self.trunks)}')
        # 16-gon around the disc, so every edge keeps ISLAND_R from the trunk centre.
        self.islands = [sh.Point(r[0], r[1]).buffer(ISLAND_R/math.cos(math.pi/16), quad_segs=4) for r in self.trunks]
        rows = json.loads(EDGE_ROWS.read_text(encoding='utf-8'))
        self.housing_row = rows['lift_gate'][0]
        self.housing = box(*self.housing_row)
        housing_keep = self.housing.buffer(HOUSING_PAD, join_style='mitre')
        grass_overlap = self.parking.intersection(self.grass)
        apron = self.parking.difference(self.grass).difference(sh.union_all(self.islands)).difference(housing_keep)
        apron = sh.set_precision(sh.simplify(apron, .01), .005)
        parts = [g for g in sh.get_parts(apron) if g.area > .5]
        if len(parts) != 1:
            raise ValueError('The apron is not one polygon')
        self.apron = sh.orient_polygons(parts[0])
        self.unpaved = dict(
            grass=[sh.orient_polygons(g) for g in sh.get_parts(grass_overlap) if g.area > .5],
            trees=self.islands, housing=[housing_keep])
        self.report['parking m²'] = round(self.parking.area, 2)
        self.report['grass overlap m²'] = round(grass_overlap.area, 2)
        self.report['apron m²'] = round(self.apron.area, 2)
        self.report['trunks'] = [dict(xz=[r[0], r[1]], radius=r[2], inside_parking=bool(self.parking.contains(sh.Point(r[:2]))),
                                      from_parking_edge=round(self.parking.exterior.distance(sh.Point(r[:2])), 2))
                                 for r in self.trunks]

    def plan_keep_clear(self):
        aisle = self.aisle_line.buffer(AISLE_HALF, quad_segs=6)
        left = np.array([-self.along[1], self.along[0]])
        hc = np.asarray(self.housing_row[:2], float) - self.gate
        across = abs(hc @ left) + max(self.housing_row[2], self.housing_row[3]) + GATE_PAD
        g, a = self.gate, self.along
        gate_zone = sh.Polygon([g - left*across, g + a*GATE_RUN - left*across,
                                g + a*GATE_RUN + left*across, g + left*across])
        self.gate_zone = gate_zone
        self.keep_clear = sh.set_precision(sh.union(aisle, gate_zone).intersection(self.apron), .005)
        self.aisle_outside = aisle.difference(self.apron).intersection(self.parking).area
        self.report['keep clear m²'] = round(self.keep_clear.area, 2)
        self.report['gate zone half width'] = round(across, 2)

    # -- bays

    def plan_bays(self):
        inside = self.apron.buffer(-EDGE, join_style='mitre')
        sh.prepare(inside)
        hard = sh.union_all([box(*r) for r in self.obstacles
                             if self.parking.distance(sh.Point(r[:2])) < 10]).buffer(OBSTACLE_PAD)
        legs = list(zip(self.aisle_line.coords[:-1], self.aisle_line.coords[1:]))
        bays, shapes = [], []
        for leg, (a, b) in enumerate(legs):
            a, b = np.asarray(a), np.asarray(b)
            t = unit(b - a)
            n = np.array([t[1], -t[0]])                 # right of the leg
            length = float(np.linalg.norm(b - a))
            for side in (1, -1):
                out = side*n
                for kind, w, depth in (('perpendicular', BAY_W, BAY_L), ('parallel', PARA_L, PARA_W)):
                    s = 0.
                    while s + w <= length + 1e-9:
                        c = a + t*(s + w/2) + out*(AISLE_HALF + depth/2)
                        poly = sh.Polygon([c - t*w/2 - out*depth/2, c + t*w/2 - out*depth/2,
                                           c + t*w/2 + out*depth/2, c - t*w/2 + out*depth/2])
                        ok = inside.contains(poly)
                        ok = ok and all(poly.intersection(q).area < TOUCH for q in shapes)
                        ok = ok and poly.intersection(self.keep_clear).area < TOUCH
                        ok = ok and not poly.intersects(hard)
                        if ok and kind == 'perpendicular':
                            front = sh.Polygon([c - t*w/2 - out*depth/2, c + t*w/2 - out*depth/2,
                                                c + t*w/2 - out*(depth/2 + MANOEUVRE),
                                                c - t*w/2 - out*(depth/2 + MANOEUVRE)])
                            ok = self.apron.buffer(.01).contains(front)
                        if ok:
                            yaw = yaw_of(out) if kind == 'perpendicular' else yaw_of(t)
                            bays.append(dict(kind=kind, leg=leg, side='right' if side > 0 else 'left',
                                             xz=c, yaw=yaw, width=w if kind == 'perpendicular' else depth,
                                             length=depth if kind == 'perpendicular' else w,
                                             aisle=t, out=out))
                            shapes.append(poly)
                            s += w
                        else:
                            s += STEP
        for bay, poly in zip(bays, shapes):
            bay['polygon'] = poly
        self.bays = bays

    def parked(self, bay, dims=None):
        hw, hl = dims or fleet_envelope()
        return car(*bay['xz'], bay['yaw'], hw, hl)

    def exit_path(self, bay, others):
        """Find a full-lock manoeuvre from the bay onto the aisle for the GT."""
        drivable = self.apron
        blocked = sh.union_all([self.parked(o) for o in others] + [self.housing.buffer(.02)]
                               + [box(*r) for r in self.obstacles if self.parking.distance(sh.Point(r[:2])) < 10])
        t = bay['aisle']
        axis_yaws = (yaw_of(t), yaw_of(-t))
        tries = []
        if bay['kind'] == 'perpendicular':
            # Parked nose in. Reverse straight, then reverse at full lock.
            for d in np.arange(0, 3.01, .25):
                for turn in (1, -1):
                    for after in np.arange(0, 1.51, .5):
                        tries.append([(-d, 0), (-math.pi/2*self.radius(), turn), (after, 0)])
        else:
            # Parallel, parked along the aisle. Back up into the free length,
            # then a forward S-curve out of the bay.
            room = (bay['length'] - 2*GT['half_length'])
            for direction in (1, -1):
                for back in np.arange(0, room + .01, .1):
                    for deg in range(20, 91, 5):
                        arc = math.radians(deg)*self.radius()
                        tries.append(([(-back, 0), (arc, None), (arc, 'undo')], direction))
        best = None
        for attempt in tries:
            if bay['kind'] == 'perpendicular':
                moves, yaw = attempt, bay['yaw']
            else:
                plan, direction = attempt
                yaw = bay['yaw'] if direction > 0 else (bay['yaw'] + 180) % 360
                f = heading(yaw)
                towards = 1 if -bay['out'] @ np.array([f[1], -f[0]]) > 0 else -1
                moves = [(plan[0][0], 0), (plan[1][0], towards), (plan[2][0], -towards)]
            poses = sweep(bay['xz'], yaw, moves)
            x, z, h = poses[-1]
            if min(angle_between(h, y) for y in axis_yaws) > 12:
                continue
            body = swept(poses)
            if not drivable.contains(body) or body.intersects(blocked):
                continue
            end = car(x, z, h, GT['half_width'], GT['half_length'])
            if end.intersection(self.keep_clear).area < .9*end.area:
                continue
            clear = min(drivable.exterior.distance(body), *(r.distance(body) for r in drivable.interiors),
                        blocked.distance(body))
            if best is None or clear > best[0] + 1e-9:
                best = (clear, moves, poses, yaw)
        return best

    def radius(self):
        return 2*GT['axle']/math.tan(GT['lock'])

    def check_exits(self):
        # Drop bays the GT cannot leave with all other bays occupied, one at
        # a time from the last, until every remaining bay has an exit.
        while True:
            failed = None
            for i, bay in enumerate(self.bays):
                others = self.bays[:i] + self.bays[i+1:]
                found = self.exit_path(bay, others)
                if found is None:
                    failed = i
                    continue
                bay['exit'] = found
                bay['yaw'] = found[3] % 360
            if failed is None:
                break
            del self.bays[failed]
        for bay in self.bays:
            self.measure(bay)

    def measure(self, bay):
        poly = bay['polygon']
        hw, hl = fleet_envelope()
        hard = [box(*r) for r in self.obstacles if self.parking.distance(sh.Point(r[:2])) < 15]
        others = [o['polygon'] for o in self.bays if o is not bay]
        clear, moves, poses, _ = bay['exit']
        # Clear apron from the aisle side of the bay towards the aisle, across
        # the full bay extent, up to the next bay, island or edge.
        back = -bay['out']
        side = bay['aisle']
        half = (bay['width'] if bay['kind'] == 'perpendicular' else bay['length'])/2
        depth = bay['length'] if bay['kind'] == 'perpendicular' else bay['width']
        mouth = bay['xz'] + back*depth/2
        ahead = 0.
        for k in np.arange(0, 15, .05):
            probe = sh.Polygon([mouth - side*half + back*k, mouth + side*half + back*k,
                                mouth + side*half + back*(k+.05), mouth - side*half + back*(k+.05)])
            if not self.apron.contains(probe) or any(probe.intersection(o).area > 1e-6 for o in others):
                break
            ahead = k + .05
        bay['measured'] = dict(
            fleet_side=round(bay['width']/2 - hw, 3), fleet_end=round(bay['length']/2 - hl, 3),
            apron_edge=round(min([self.apron.exterior.distance(poly)] + [r.distance(poly) for r in self.apron.interiors]), 2),
            trunk=round(min(sh.Point(r[:2]).distance(poly) for r in self.trunks), 2),
            boom_housing=round(self.housing.distance(poly), 2),
            obstacle=round(min(h.distance(poly) for h in hard), 2),
            neighbour=round(min(o.distance(poly) for o in others), 2) if others else None,
            clear_towards_aisle=round(ahead, 2),
            exit_clearance=round(clear, 3),
            exit_moves=[[round(d, 2), t] for d, t in moves])

    # -- paint and stops

    def plan_paint(self):
        lines = []
        for bay in self.bays:
            c, t, out = bay['xz'], bay['aisle'], bay['out']
            front = c - out*((bay['width'] if bay['kind'] == 'parallel' else bay['length'])/2)
            if bay['kind'] == 'perpendicular':
                half, run = bay['width']/2, LINE_LEN
            else:
                half, run = bay['length']/2, TICK_LEN
            for s in (-1, 1):
                a = front + t*s*half
                lines.append((a, a + out*run))
        unique = []
        for a, b in lines:
            if not any(np.linalg.norm(a - p) < .05 and np.linalg.norm(b - q) < .05 for p, q in unique):
                unique.append((a, b))
        self.paint = Strips()
        clip = self.apron.buffer(-.05, join_style='mitre')
        for i, (a, b) in enumerate(unique):
            axis = unit(b - a)
            length = float(np.linalg.norm(b - a))
            centre = (a + b)/2
            self.paint.stripe(centre, axis, LINE_W, length, f'bay line {i}', 0.)
            shape = self.paint.shapes[-1].intersection(clip)
            if abs(shape.area - self.paint.shapes[-1].area) > 1e-6:
                raise ValueError(f'Bay line {i} leaves the apron')
        self.lines = unique

    def plan_stops(self):
        """Wheel stops only where the bay head meets the unpaved edge."""
        self.stops = []
        boundary = sh.union_all([self.apron.exterior, *self.apron.interiors])
        for bay in self.bays:
            bay['wheel_stop'] = None
            if bay['kind'] != 'perpendicular':
                continue
            f = heading(bay['yaw'])
            head = bay['xz'] + f*bay['length']/2
            r = np.array([f[1], -f[0]])
            edge = sh.LineString([head - r*bay['width']/2, head + r*bay['width']/2])
            beyond = sh.Polygon([head - r*bay['width']/2, head + r*bay['width']/2,
                                 head + r*bay['width']/2 + f*STOP_REACH, head - r*bay['width']/2 + f*STOP_REACH])
            if edge.distance(boundary) > STOP_REACH:
                continue                    # the head does not meet the unpaved edge
            if any(o is not bay and o['polygon'].intersection(beyond).area > TOUCH for o in self.bays):
                continue                    # head to head with another bay
            centre = bay['xz'] + f*(bay['length']/2 - STOP_SETBACK)
            # Row convention: half width across the yaw axis, half length along it.
            row = [float(centre[0]), float(centre[1]), STOP_LEN/2, STOP_W/2, bay['yaw'] % 360]
            self.stops.append(row)
            bay['wheel_stop'] = row

    # -- output

    def poses(self):
        out = []
        for i, bay in enumerate(self.bays):
            out.append(dict(
                id=f'SC{i+1:02d}', kind=bay['kind'], leg=bay['leg'], side=bay['side'],
                x=round(float(bay['xz'][0]), 3), z=round(float(bay['xz'][1]), 3),
                yaw=round(bay['yaw'] % 360, 2), width=bay['width'], length=bay['length'],
                corners=[[round(x, 3), round(z, 3)] for x, z in list(bay['polygon'].exterior.coords)[:4]],
                wheel_stop=[round(v, 4) for v in bay['wheel_stop']] if bay['wheel_stop'] else None,
                measured=bay['measured']))
        return out

    def plan_json(self):
        def ring(g):
            return [[round(x, 3), round(z, 3)] for x, z in list(g.coords)[:-1]]

        def poly(g):
            g = sh.orient_polygons(g)
            return dict(outline=ring(g.exterior), holes=[ring(h) for h in g.interiors])

        hw, hl = fleet_envelope()
        doc = {
            'note': ('Ženské domovy south court. Metres from the route origin (data/projection.py), '
                     '+X east, +Z north. Yaw in degrees clockwise from north, along the car nose for a '
                     'nose-in park; add 180 for reverse-in. Map data © OpenStreetMap contributors, ODbL 1.0.'),
            'measured_from': {'parking': PARKING, 'aisle': AISLE, 'drive': DRIVE, 'grass': GRASS, 'lift_gate': GATE,
                              'trunks': 'data/foliage-collisions.json', 'boom_housing': 'DomovyEdge/proposed-collisions.json lift_gate'},
            'estimates': dict(aisle_width=2*AISLE_HALF, bay=[BAY_W, BAY_L], parallel_bay=[PARA_L, PARA_W],
                              island_radius=ISLAND_R, housing_pad=HOUSING_PAD, gate_run=GATE_RUN,
                              bay_edge_margin=EDGE, line_width=LINE_W, line_length=LINE_LEN, tick_length=TICK_LEN,
                              wheel_stop=[STOP_LEN, STOP_W, STOP_H], wheel_stop_setback=STOP_SETBACK),
            'vehicles': dict(fleet_envelope_half=[round(hw, 3), round(hl, 3)],
                             gt_half=[GT['half_width'], GT['half_length']], gt_axle_half=GT['axle'],
                             gt_full_lock_rad=GT['lock'], gt_rear_radius=round(self.radius(), 3)),
            'apron': poly(self.apron),
            'unpaved': {k: [poly(g) for g in v] for k, v in self.unpaved.items()},
            'keep_clear': [poly(g) for g in sh.get_parts(self.keep_clear)],
            'aisle_centreline': [[round(x, 3), round(z, 3)] for x, z in self.aisle_line.coords],
            'bays': self.poses(),
            'paint_lines': [[[round(v, 3) for v in a], [round(v, 3) for v in b]] for a, b in self.lines],
            'report': dict(self.report, bays=len(self.bays), wheel_stops=len(self.stops),
                           paint_lines=len(self.lines),
                           aisle_outside_apron_m2=round(self.aisle_outside, 3)),
        }
        return json.dumps(doc, ensure_ascii=False, indent=1) + '\n'

    def rows_json(self):
        doc = {
            'note': ('Proposals for street.py. Each row is [x, z, half width, half length, yaw]: metres from '
                     'the route origin, yaw in degrees clockwise from +Z along the length axis. Nothing here '
                     'is solid enough for the full-height PG01 table: the wheel stops are 0.10 m high '
                     'and lie under the overhang of a parked car. Keep "solid" empty unless Unity contact '
                     'gains a height test.'),
            'solid': [],
            'low_wheel_stops': [[round(v, 5) for v in r] for r in self.stops],
        }
        return json.dumps(doc, ensure_ascii=False, indent=1) + '\n'


# ---------------------------------------------------------------- pack

def stop_mesh(stops, height_at):
    """Concrete wheel stops with vertex colours, resting on the asphalt."""
    pos, nor, col, idx = [], [], [], []

    def quad(p, n, c):
        k = len(pos)
        pos.extend(p)
        nor.extend([n]*4)
        col.extend([(*c, 255)]*4)
        idx.extend([(k, k+1, k+2), (k, k+2, k+3)])

    for x, z, hw, hl, yaw in stops:
        f = heading(yaw)
        r = np.array([f[1], -f[0]])
        c = np.array([x, z])
        foot = [c + r*sx*hw + f*sz*hl for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        y = height_at(np.asarray(foot))
        y0, y1 = float(y.min()) - .02, float(y.max()) + STOP_H
        top = [(p[0], y1, p[1]) for p in foot]
        quad(top, (0, 1, 0), CONCRETE)
        for i in range(4):
            a, b = foot[i], foot[(i+1) % 4]
            n = unit(np.array([(b - a)[1], -(b - a)[0]]))
            if n @ (a - c) < 0:
                n = -n
            quad([(a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1])],
                 (n[0], 0, n[1]), CONCRETE_SIDE)
    positions = np.asarray(pos, float)
    tri = np.asarray(idx)
    # Same winding as the other Smíchov packs: cross(b-a, c-a) along the normal.
    normals = np.asarray(nor, float)
    for i, (a, b, c) in enumerate(tri):
        n = np.cross(positions[b] - positions[a], positions[c] - positions[a])
        if n @ normals[a] < 0:
            tri[i] = (a, c, b)
    return dict(name='SouthCourt · wheel stops', part='static', texture='', mode='solid',
                smoothness=.12, metallic=0., positions=positions.astype(np.float32),
                normals=normals.astype(np.float32), uvs=(positions[:, [0, 2]]/.5).astype(np.float32),
                colors=np.asarray(col, np.uint8), indices=tri.astype(np.uint32))


def paint_coverage(court, ground):
    """Share of the bay paint area that lies on asphalt (kind 0) triangles."""
    tris = np.concatenate([r for k, r in ground if k == 0]).astype(float)
    faces = sh.polygons(tris[:, :, [0, 2]])
    paint = sh.union_all(court.paint.shapes)
    near = sh.STRtree(faces).query(paint, predicate='intersects')
    laid = sh.union_all(faces[near]).intersection(paint).area if len(near) else 0.
    return laid / paint.area


def marking_asphalt(ground):
    """Use the public asphalt groups in the same order as street.add_markings."""
    # The recycling pad is setts. The garage is a separate asphalt group.
    # Including even a distant group can reorder STRtree hits and paint faces.
    # Identify the garage by its outline, never by dropping the last group
    # blindly. A preview can contain the court apron alone.
    asphalt = [(kind, tri) for kind, tri in ground if kind == 0]
    site = json.loads((SMICHOV / 'HillGarage/site.json').read_text(encoding='utf-8'))
    garage = sh.Polygon(site['outline']).buffer(.001)  # float32 PG01 rounding
    if asphalt and garage.covers(sh.multipoints(asphalt[-1][1][:, :, [0, 2]].reshape(-1, 2))):
        return asphalt[:-1]
    return asphalt


def bake(court, ground):
    """Paint and wheel stops on the asphalt triangles of a PG01 ground list."""
    ground = marking_asphalt(ground)
    coverage = paint_coverage(court, ground)
    if coverage < .999:
        raise SystemExit(f'Only {coverage:.1%} of the bay paint lies on baked asphalt. '
                         'Add the apron from court.json to surfaces.py and rebake Ground first.')
    faces = PavedFaces(ground, kinds=(0,))
    pos, normals, tex = faces.project(court.paint, PAINT_LIFT)
    xyz = pos.reshape(-1, 3)
    attrs = np.column_stack((xyz, np.repeat(normals, 3, axis=0), tex.reshape(-1, 2))).astype('<f4')
    vertices, index = np.unique(attrs, axis=0, return_inverse=True)
    # STRtree can reorder even an unchanged bay when a distant street
    # opens. Keep the projection on live asphalt and sort whole triangles
    # by the stable vertex indices, preserving their winding.
    faces = index.reshape(-1, 3)
    index = faces[np.lexsort(faces.T[::-1])]
    paint = dict(name='SouthCourt · bay lines', part='static', texture='Smichov/Paint', mode='cutout',
                 smoothness=.22, metallic=0., positions=vertices[:, :3], normals=vertices[:, 3:6],
                 uvs=vertices[:, 6:], colors=np.full((len(vertices), 4), 255, np.uint8),
                 indices=index.ravel().astype(np.uint32))
    tris = np.concatenate([r for k, r in ground if k == 0]).astype(float)
    shapes = sh.polygons(tris[:, :, [0, 2]])
    tree = sh.STRtree(shapes)

    def height_at(xz):
        hit, face = tree.query(sh.points(xz), predicate='intersects')
        if len(np.unique(hit)) != len(xz):
            raise SystemExit('A wheel stop corner is off the baked asphalt')
        y = np.empty(len(xz))
        for h, f in zip(hit, face):
            a, b, c = tris[f]
            n = np.cross(b - a, c - a)
            y[h] = a[1] - (n[0]*(xz[h, 0] - a[0]) + n[2]*(xz[h, 1] - a[2]))/n[1]
        return y

    batches = [paint]
    if court.stops:
        batches.append(stop_mesh(court.stops, height_at))
    return batches, dict(paint_triangles=len(pos), paint_coverage=round(coverage, 4),
                         stop_triangles=len(court.stops)*10)


def preview_ground(court):
    """Apron asphalt triangulated as street.py would bake it. Preview and tests only."""
    from geometry import elevation, samples
    from street import tiles, triangles
    route = sh.LineString(samples()[:, [1, 3]])
    out = []
    for tile in tiles():
        if not sh.box(*tile).intersects(court.apron):
            continue
        tri = triangles(court.apron, tile, sh.distance(route, sh.box(*tile)) < 170)
        xz = tri.reshape(-1, 2).astype(float)
        y = elevation(xz[:, 0], xz[:, 1])
        out.append((0, np.column_stack([xz[:, 0], y, xz[:, 1]]).astype('<f4').reshape(-1, 3, 3)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--pack', action='store_true')
    parser.add_argument('--preview', metavar='PATH',
                        help='bake the pack against the apron alone, to PATH outside Resources')
    args = parser.parse_args()
    court = Court()
    plan, rows = court.plan_json(), court.rows_json()
    if args.preview:
        batches, info = bake(court, preview_ground(court))
        write_pack(args.preview, batches)
        court.report.update(info)
    elif args.check:
        if PLAN.read_text(encoding='utf-8') != plan:
            raise SystemExit('Rebuild ' + str(PLAN))
        if ROWS.read_text(encoding='utf-8') != rows:
            raise SystemExit('Rebuild ' + str(ROWS))
        if PACK.exists():
            batches, _ = bake(court, read_ground())
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / PACK.name
                write_pack(path, batches)
                if gzip.decompress(path.read_bytes()) != gzip.decompress(PACK.read_bytes()):
                    raise SystemExit('Rebuild ' + str(PACK))
    else:
        PLAN.write_text(plan, encoding='utf-8')
        ROWS.write_text(rows, encoding='utf-8')
        if args.pack:
            batches, info = bake(court, read_ground())
            write_pack(PACK, batches)
            court.report.update(info)
    print(json.dumps(dict(court.report, bays=len(court.bays), stops=len(court.stops)), ensure_ascii=False))


if __name__ == '__main__':
    main()
