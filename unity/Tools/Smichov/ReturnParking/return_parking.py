"""Parked cars and one playable lay-by on the Anděl return (tasks 485–487).

Reads the pinned AndelReturn route (#324 at 9d8869c), the ReturnMarkings
zebras (#334 at f3c67f2) and the OpenStreetMap parking evidence in
osm-parking.json. Writes layout.json, picks.csv and results.json.

    python3 -I unity/Tools/Smichov/ReturnParking/return_parking.py          # write
    python3 -I unity/Tools/Smichov/ReturnParking/return_parking.py --check  # compare

Frame: game metres, +X east, +Z north. Yaw in degrees, clockwise from +Z,
as in Fleet/parking.py rows [x, z, halfWidth, halfLength, yaw].
"""
import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely import affinity
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'data')]
from pinned import pinned_json  # noqa: E402
from projection import xz  # noqa: E402

# Fleet/parking.py SHAPES envelopes (sheet metal + 0.075 m, length + 0.042 m).
FLEET = {
    'hatch': (0.79 + .075, 1.87 + .042),
    'saloon': (0.871 + .075, 2.21 + .042),
    'estate': (0.889 + .075, 2.303 + .042),
    'crossover': (0.89 + .075, 2.13 + .042),
}
# Player cars, DriveModel.ContactBox and wheel geometry on main 6f03d24.
# (half width, half length, half wheelbase, steering lock rad at walking pace)
PLAYER = {
    'gt': (.915, 2.12, 1.24, .637),
    'crossover': (.915, 2.12, 1.18584, .637),
    'saloon': (.915, 2.15, 1.21, None),     # lock from InnerLock 24°, below
}
SALOON_INNER_LOCK = math.radians(24)
SALOON_RACK = math.atan(2 * 1.21 / (.68 + 2 * 1.21 / math.tan(SALOON_INNER_LOCK)))

# Design values (not measurements): see README.
PITCH = 6.15            # bay pitch along the kerb, as in Fleet/parking.py groups
KERB_INSET = .115       # envelope to kerb, as in Fleet/parking.py
JUNCTION_SETBACK = 5.0  # clear of each #324 junction extent
ZEBRA_SETBACK = 5.0     # clear of each #334 zebra stripe area
END_SETBACK = 12.0      # clear of the two joins to the shipped streets
MIN_LANE = 3.0          # free carriageway left beside a parked car
LAYBY_LENGTH = 7.6      # empty kerb run kept for the player's car
WALK_HALF = .28         # WalkContacts.Half, world-aligned square
EXIT_OFFSET = .72       # WalkModel.FindExit door-to-feet distance (GT, crossover)
ESCAPE = .55            # WalkModel.FindExit escape step
EAST_NOW, EAST_AGREED = 336.0, 408.0   # FreeDriveMap.East today / agreed on #7
RECOVERY_INSET = 10.0   # FreeDriveMap.DrivingRecoveryInset
# Staggered occupancy per bay index; '.' = left empty. Fixed so output is stable.
PATTERN = 'x.x'
ROW_STREETS = ('Jindřicha Plachty',)
ROW_ZONES = ('purple',)
MODELS = ['hatch', 'saloon', 'estate', 'crossover']


def load():
    contract = pinned_json('contract.json')
    proto = pinned_json('prototype.geojson')
    marks = pinned_json('markings.json')
    osm = json.loads((HERE / 'osm-parking.json').read_text(encoding='utf-8'))
    kinds = {f['properties']['kind']: shape(f['geometry']) for f in proto['features']}
    return contract, kinds, marks, osm


def area_polys(osm):
    nodes = osm['nodes']
    out = []
    for w in osm['ways']:
        t = w['tags']
        if t.get('amenity') != 'parking':
            continue
        p = Polygon([xz(*nodes[str(n)]) for n in w['nodes']])
        out.append((w, p))
    return out


def frame(line, s):
    a = np.array(line.interpolate(max(0, s - 2.4)).coords[0])
    b = np.array(line.interpolate(min(line.length, s + 2.4)).coords[0])
    f = (b - a) / np.linalg.norm(b - a)
    return np.array(line.interpolate(s).coords[0]), f, np.array([f[1], -f[0]])   # right of travel


def edge_distance(road, p, r, side):
    ray = LineString([p, p + r * side * 8])
    cut = ray.intersection(road)
    parts = [cut] if cut.geom_type == 'LineString' else list(getattr(cut, 'geoms', []))
    best = 0.0
    for g in parts:
        if g.geom_type != 'LineString' or g.is_empty:
            continue
        c = np.array(g.coords)
        if np.min(np.linalg.norm(c - p, axis=1)) < 1e-6:
            best = max(best, float(np.max(np.linalg.norm(c - p, axis=1))))
    return best


def car_box(x, z, hw, hl, yaw):
    r = math.radians(yaw)
    s, c = math.sin(r), math.cos(r)
    pts = [(-hw, hl), (hw, hl), (hw, -hl), (-hw, -hl)]
    return Polygon([(x + px * c + pz * s, z - px * s + pz * c) for px, pz in pts])


def row(x, z, hw, hl, yaw):
    return [round(x, 3), round(z, 3), round(hw, 3), round(hl, 3), round(yaw, 3)]


def plan():
    contract, kinds, marks, osm = load()
    line = LineString(contract['centreline_xz'])
    road, foot = kinds['road'], kinds['footway']
    legs = contract['legs']

    def leg_at(s):
        for leg in legs:
            if leg['station_m'][0] <= s <= leg['station_m'][1]:
                return leg
        return legs[-1]

    blocked = []
    for j in contract['junctions']:
        blocked.append(('junction ' + '/'.join(j['names']), box(*j['extent_xz']).buffer(JUNCTION_SETBACK)))
    for it in marks['items']:
        if it['kind'] == 'zebra':
            p, f, r = frame(line, it['s_m'])
            stripe = LineString([p - r * it['span_left'], p + r * it['span_right']]).buffer(1.5)
            blocked.append((f"zebra {it['osm_node']}", stripe.buffer(ZEBRA_SETBACK)))
    for end in (0, line.length):
        blocked.append(('join', line.interpolate(end).buffer(END_SETBACK)))

    areas = area_polys(osm)
    evidence, cars, laybys, refused = [], [], [], []
    for w, poly in areas:
        t = w['tags']
        d = poly.distance(line)
        if d > 4.5:
            continue
        on_road = poly.intersection(road).area
        near = poly.intersection(line.buffer(8, cap_style='flat'))
        if near.is_empty:
            continue
        near = max(getattr(near, 'geoms', [near]), key=lambda g: g.area)
        s_vals = [line.project(Point(c)) for c in near.exterior.coords]
        s0, s1 = min(s_vals), max(s_vals)
        cp = np.array(line.interpolate(line.project(near.centroid)).coords[0])
        _, f, r = frame(line, line.project(near.centroid))
        side = 1 if np.dot(np.array(near.centroid.coords[0]) - cp, r) > 0 else -1
        leg = leg_at((s0 + s1) / 2)
        rec = {'osm_way': w['id'], 'version': w['version'], 'street': leg['name'], 'side': 'right' if side > 0 else 'left',
               'orientation': t.get('orientation', 'unknown'), 'zone': t.get('parking:zone', 'untagged'),
               'access': t.get('access', 'untagged'), 'fee': t.get('fee', 'untagged'),
               'station_m': [round(s0, 2), round(s1, 2)], 'area_m2': round(poly.area, 1),
               'on_route_road_m2': round(on_road, 1)}
        if t.get('access') in ('private', 'no', 'customers'):
            rec['decision'] = 'refused: access ' + t['access']
        elif t.get('orientation') != 'parallel':
            rec['decision'] = 'refused: ' + rec['orientation'] + ' bays need footway space the route does not have'
        elif on_road < 5:
            rec['decision'] = 'refused: under 5 m2 on the route road'
        elif leg['name'] not in ROW_STREETS or t.get('parking:zone') not in ROW_ZONES:
            rec['decision'] = 'supported, left empty: the row uses only the zone-tagged Jindřicha Plachty kerb'
        else:
            rec['decision'] = 'used'
        evidence.append(rec)
        if rec['decision'] != 'used':
            continue
        # Walk the kerb in PITCH steps inside the area's station span.
        n = int((s1 - s0) // PITCH)
        for k in range(n):
            s = s0 + PITCH * (k + .5) + (s1 - s0 - n * PITCH) / 2
            p, f, r = frame(line, s)
            edge = edge_distance(road, p, r, side)
            item = {'osm_way': w['id'], 'street': leg['name'], 'station_m': round(s, 2), 'side': rec['side'],
                    'zone': rec['zone'], 'edge_m': round(edge, 3)}
            yaw = math.degrees(math.atan2(f[0], f[1]))
            hw, hl = FLEET['estate']
            centre = p + r * side * (edge - hw - KERB_INSET)
            slot = car_box(*centre, hw, hl, yaw)
            why = None
            if edge < 2.0:
                why = 'no kerb within 8 m'
            elif not Point(centre).within(poly.buffer(1.0)):
                why = 'outside mapped parking area'
            elif (2 * edge) - 2 * hw - KERB_INSET < MIN_LANE and leg['carriageway_half_width_m'] * 2 - 2 * hw - KERB_INSET < MIN_LANE:
                why = f'free lane under {MIN_LANE} m'
            elif not road.buffer(.02).contains(slot):
                why = 'leaves the route road'
            else:
                for name, b in blocked:
                    if b.intersects(slot):
                        why = 'setback: ' + name
                        break
            if why:
                item['refused'] = why
                refused.append(item)
                continue
            item.update(x=float(centre[0]), z=float(centre[1]), yaw=yaw)
            cars.append(item)

    # Stagger: occupancy by bay index within each mapped area, never beside a
    # car on the opposite kerb. The lay-by is one empty bay in a zone-tagged
    # (paid, not resident-only) area with occupied bays on both sides.
    cars.sort(key=lambda c: (c['osm_way'], c['station_m']))
    by_area = {}
    for c in cars:
        by_area.setdefault(c['osm_way'], []).append(c)
    layby = None
    for way, run in sorted(by_area.items(), key=lambda kv: kv[1][0]['station_m']):
        if layby is None and run[0]['zone'] not in ('untagged', 'blue') and len(run) >= 3:
            k = len(run) // 2
            layby = (run[k - 1], run[k], run[k + 1])
    picks = []
    for way, run in sorted(by_area.items(), key=lambda kv: kv[1][0]['station_m']):
        for i, c in enumerate(run):
            want = PATTERN[i % len(PATTERN)] == 'x'
            if layby and c is layby[1]:
                continue
            if layby and c in (layby[0], layby[2]):
                want = True
            if not want:
                continue
            if any(o['side'] != c['side'] and abs(o['station_m'] - c['station_m']) < 8 for o in picks):
                continue
            picks.append(c)
    picks.sort(key=lambda c: c['station_m'])
    if layby:
        a, m, b = layby
        laybys.append({'osm_way': m['osm_way'], 'street': m['street'], 'side': m['side'], 'zone': m['zone'],
                       'station_m': [round(m['station_m'] - PITCH / 2, 2), round(m['station_m'] + PITCH / 2, 2)],
                       'centre_station_m': m['station_m'],
                       'neighbour_stations_m': [a['station_m'], b['station_m']]})
    for i, c in enumerate(picks):
        c['model'] = MODELS[i % len(MODELS)]
        hw, hl = FLEET[c['model']]
        p, f, r = frame(line, c['station_m'])
        side = 1 if c['side'] == 'right' else -1
        centre = p + r * side * (c['edge_m'] - hw - KERB_INSET)
        c['x'], c['z'] = round(float(centre[0]), 3), round(float(centre[1]), 3)
        c['yaw'] = round(c['yaw'], 3)
        c['row'] = row(c['x'], c['z'], hw, hl, c['yaw'])
    return dict(line=line, road=road, foot=foot, contract=contract, evidence=evidence, picks=picks,
                laybys=laybys, refused=refused, blocked=blocked, legs=legs, marks=marks)


# ---------------------------------------------------------------- checks

def sweep_square(a, b):
    """World-aligned 0.28 m half-square swept from a to b (WalkContacts)."""
    sq = box(-WALK_HALF, -WALK_HALF, WALK_HALF, WALK_HALF)
    return unary_union([affinity.translate(sq, *a), affinity.translate(sq, *b)]).convex_hull


def exit_check(car, others, ground):
    """Port of WalkModel.FindExit in plan: door → feet passage, then one escape step."""
    name, x, z, yaw = car
    hw, hl = PLAYER[name][:2]
    r = math.radians(yaw)
    right = np.array([math.cos(r), -math.sin(r)])
    fwd = np.array([math.sin(r), math.cos(r)])
    c = np.array([x, z])
    body = car_box(x, z, hw, hl, yaw)
    solids = unary_union([o for o in others])
    out = []
    for side in (-1, 1):
        outward = right * side
        door = c + outward * hw
        if name == 'saloon':
            feet = c - right * 1.34 + fwd * .02 if side < 0 else c + right * 1.331
        else:
            feet = door + outward * EXIT_OFFSET
        leg = sweep_square(door, feet)
        ok_leg = not leg.intersects(solids) and ground.covers(box(*(feet - WALK_HALF), *(feet + WALK_HALF)))
        esc = []
        for step in (fwd * ESCAPE, -fwd * ESCAPE, outward * ESCAPE):
            s = sweep_square(feet, feet + step)
            esc.append(not s.intersects(solids) and not s.intersects(body)
                       and ground.covers(box(*(feet + step - WALK_HALF), *(feet + step + WALK_HALF))))
        gap = solids.distance(box(*(feet - WALK_HALF), *(feet + WALK_HALF))) if not solids.is_empty else 99
        out.append({'side': 'driver' if side < 0 else 'passenger', 'feet': [round(float(v), 3) for v in feet],
                    'passage': bool(ok_leg), 'escape': bool(any(esc)), 'gap_m': round(float(gap), 3)})
    return out


def manoeuvre(name, layby_line, kerb_side, others, road, start_ahead):
    """Reverse into the lay-by: full lock towards the kerb, then full lock away.

    Kinematic bicycle about the rear axle, 0.05 m steps, at walking pace.
    Returns the smallest clearance of the swept contact box to the parked
    boxes and to the kerb (road edge), or None if no start found.
    """
    hw, hl, hwb, lock = PLAYER[name]
    lock = SALOON_RACK if lock is None else lock
    wb = 2 * hwb
    R = wb / math.tan(lock)
    solids = unary_union(others)
    kerb = road.exterior if road.geom_type == 'Polygon' else unary_union([g.exterior for g in road.geoms])
    best = None
    a, b = [np.array(p) for p in layby_line.coords]
    f = (b - a) / np.linalg.norm(b - a)
    r = np.array([f[1], -f[0]]) * kerb_side
    yaw0 = math.degrees(math.atan2(f[0], f[1]))
    import itertools
    for lateral, ahead, turn in itertools.product(np.arange(2.2, 3.21, .1), np.arange(-1.0, 3.01, .5),
                                                  range(20, 61, 5)):
        if True:
            # Start: car alongside the front neighbour, centred `lateral` m further from the kerb.
            centre = np.array(start_ahead) + f * ahead - r * lateral
            rear = centre - f * hwb
            heading = math.atan2(f[0], f[1])
            poses = []
            # phase 1 reverse turning towards the kerb, phase 2 reverse turning away
            for steer_sign, stop in ((1, None), (-1, None)):
                for _ in range(400):
                    poses.append((rear.copy(), heading))
                    d = -.05
                    curv = steer_sign * kerb_side / R
                    heading += d * curv
                    rear = rear + d * np.array([math.sin(heading), math.cos(heading)])
                    rel = math.degrees(heading - math.atan2(f[0], f[1]))
                    if steer_sign == 1 and abs(rel) >= turn:
                        break
                    if steer_sign == -1 and abs(rel) < .5:
                        break
            c_end = rear + np.array([math.sin(heading), math.cos(heading)]) * hwb
            off = float(np.dot(c_end - (a + b) / 2, r))
            along = float(np.dot(c_end - a, f))
            if not (0 <= along <= np.linalg.norm(b - a)) or abs(off) > .3 or \
                    abs(math.degrees(heading) - yaw0) > 3:
                continue
            min_gap, min_kerb = 99.0, 99.0
            for rr, hh in poses[::4]:
                cc = rr + np.array([math.sin(hh), math.cos(hh)]) * hwb
                bx = car_box(cc[0], cc[1], hw, hl, math.degrees(hh))
                min_gap = min(min_gap, bx.distance(solids))
                min_kerb = min(min_kerb, bx.exterior.distance(kerb) if road.contains(bx) else -bx.difference(road).area)
            if min_gap > .05 and min_kerb > 0:
                cand = {'car': name, 'start_lateral_m': round(float(lateral), 2), 'start_ahead_m': round(float(ahead), 2),
                        'final_offset_from_layby_axis_m': round(off, 3), 'final_along_m': round(along, 2),
                        'final_yaw_error_deg': round(math.degrees(heading) - yaw0, 2),
                        'min_gap_to_parked_m': round(min_gap, 3), 'min_gap_to_kerb_m': round(min_kerb, 3),
                        'turn_radius_m': round(R, 3), 'turn_deg': turn}
                if best is None or cand['min_gap_to_parked_m'] > best['min_gap_to_parked_m']:
                    best = cand
    return best


def checks(P):
    line, road, foot = P['line'], P['road'], P['foot']
    ground = unary_union([road, foot]).buffer(.01)
    boxes = [car_box(*c['row']) for c in P['picks']]
    res = {}
    # 1. picks are on the route road, outside setbacks, and apart
    res['cars'] = len(P['picks'])
    res['on_road'] = all(road.buffer(.02).contains(b) for b in boxes)
    res['setback_clear'] = all(not any(bl.intersects(b) for _, bl in P['blocked']) for b in boxes)
    gaps = [boxes[i].distance(boxes[j]) for i in range(len(boxes)) for j in range(i + 1, len(boxes))]
    res['min_car_gap_m'] = round(min(gaps), 3) if gaps else None
    # 2. free lane beside each car: car inner edge to the far kerb
    lanes = []
    for c, b in zip(P['picks'], boxes):
        p, f, r = frame(line, c['station_m'])
        side = 1 if c['side'] == 'right' else -1
        far = edge_distance(road, p, r, -side)
        for o, ob in zip(P['picks'], boxes):
            if o['side'] != c['side'] and abs(o['station_m'] - c['station_m']) < 8:
                far = min(far, float(np.dot(np.array(ob.exterior.coords[:4]) - p, r * -side).min()))
        inner = float(np.dot(np.array(b.exterior.coords[:4]) - p, r * side).min())
        lanes.append(round(far + inner, 3))
        c['free_lane_m'] = lanes[-1]
        c['lane_centre_offset_m'] = round((inner - far) / 2, 3)   # + towards the parked side
    res['min_free_lane_m'] = min(lanes) if lanes else None
    # 3. distance from parked boxes to the route centreline (where #339 drove)
    res['min_box_to_centreline_m'] = round(min(line.distance(b) for b in boxes), 3) if boxes else None
    # 4. lay-by: exit, walk back, manoeuvre, remembered parking, recovery
    out = []
    for lb in P['laybys']:
        s0, s1 = lb['station_m']
        side = 1 if lb['side'] == 'right' else -1
        sm = lb['centre_station_m']
        p, f, r = frame(line, sm)
        edge = edge_distance(road, p, r, side)
        yaw = math.degrees(math.atan2(f[0], f[1]))
        kerb_line = LineString([line.interpolate(s0).coords[0], line.interpolate(s1).coords[0]])
        kerb_line = affinity.translate(kerb_line, *(r * side * (edge - .915 - KERB_INSET)))
        front = [c for c in P['picks'] if c['osm_way'] == lb['osm_way'] and c['station_m'] > sm]
        front = min(front, key=lambda c: c['station_m']) if front else None
        rec = {'layby': lb, 'edge_m': round(edge, 3), 'length_m': round(s1 - s0, 2), 'cars': {}}
        neigh = [b for b in boxes if b.distance(kerb_line) < 6]
        for name in PLAYER:
            hw, hl = PLAYER[name][:2]
            c = p + r * side * (edge - hw - KERB_INSET)
            body = car_box(*c, hw, hl, yaw)
            ex = exit_check((name, *c, yaw), neigh, ground)
            start = (np.array(front['row'][:2]) if front else c + f * 6.2)
            man = manoeuvre(name, kerb_line, side, neigh, road, start + (-r * side) * 0 + r * 0)
            edge_now = min(c[0] - -432, EAST_NOW - c[0], 192 - c[1], c[1] - -2160)
            edge_new = min(c[0] - -432, EAST_AGREED - c[0], 192 - c[1], c[1] - -2160)
            rec['cars'][name] = {
                'pose': [round(float(c[0]), 3), round(float(c[1]), 3), round(yaw, 3)],
                'body_gap_to_parked_m': round(min([body.distance(n) for n in neigh] or [99]), 3),
                'gap_to_kerb_m': round(body.exterior.distance(road.exterior), 3),
                'remember_obstacle_gap_ok': bool(min([body.distance(n) for n in neigh] or [99]) >= .25),
                'exit': ex,
                'walk_back_from_footway': walk_back(c, yaw, hw, neigh, foot, road),
                'manoeuvre': man,
                'map_edge_now_m': round(float(edge_now), 2), 'map_edge_x408_m': round(float(edge_new), 2),
                'remember_edge_ok_now': bool(edge_now >= RECOVERY_INSET),
                'remember_edge_ok_x408': bool(edge_new >= RECOVERY_INSET),
            }
        out.append(rec)
    res['laybys'] = out
    return res


def walk_back(c, yaw, hw, neigh, foot, road):
    """Straight walk from the nearest footway point to the driver's door, 0.28 m square."""
    r = math.radians(yaw)
    right = np.array([math.cos(r), -math.sin(r)])
    best = None
    solids = unary_union(neigh) if neigh else Polygon()
    for side in (-1, 1):
        door = np.array(c) + right * side * (hw + EXIT_OFFSET)
        fp = foot.boundary.interpolate(foot.boundary.project(Point(door)))
        start = np.array(fp.coords[0])
        path = sweep_square(start, door)
        blocked = path.intersects(solids)
        d = float(np.linalg.norm(door - start))
        cand = {'door': 'driver' if side < 0 else 'passenger', 'from_footway_xz': [round(float(v), 3) for v in start],
                'length_m': round(d, 2), 'clear': not blocked}
        if best is None or (cand['clear'] and (not best['clear'] or d < best['length_m'])):
            best = cand
    return best


def outputs(P, R):
    layout = {
        'name': 'ReturnParking layout v1',
        'frame': 'game metres from Anděl: +X east, +Z north; yaw degrees clockwise from +Z',
        'route_pin': {'pr': 324, 'sha': '9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c'},
        'markings_pin': {'pr': 334, 'sha': 'f3c67f2ea44784c10e17d8f91984ce1664ec8988'},
        'osm': {'licence': json.loads((HERE / 'osm-parking.json').read_text(encoding='utf-8'))['licence'],
                'retrieved': json.loads((HERE / 'osm-parking.json').read_text(encoding='utf-8'))['retrieved']},
        'design_values': {'pitch_m': PITCH, 'kerb_inset_m': KERB_INSET, 'junction_setback_m': JUNCTION_SETBACK,
                          'zebra_setback_m': ZEBRA_SETBACK, 'join_setback_m': END_SETBACK,
                          'min_free_lane_m': MIN_LANE, 'pattern': PATTERN},
        'evidence': P['evidence'],
        'cars': [{k: c[k] for k in ('osm_way', 'street', 'station_m', 'side', 'zone', 'model', 'row', 'free_lane_m', 'lane_centre_offset_m')}
                 for c in P['picks']],
        'laybys': P['laybys'],
        'refused_slots': P['refused'],
    }
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['station', 'street', 'side', 'model', 'x', 'z', 'yaw', 'osm_way', 'zone'])
    for c in P['picks']:
        w.writerow([c['station_m'], c['street'], c['side'], c['model'], c['x'], c['z'], c['yaw'], c['osm_way'], c['zone']])
    return {'layout.json': json.dumps(layout, ensure_ascii=False, indent=1) + '\n',
            'picks.csv': buf.getvalue(),
            'results.json': json.dumps(R, ensure_ascii=False, indent=1) + '\n'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    P = plan()
    R = checks(P)
    files = outputs(P, R)
    bad = []
    for name, text in files.items():
        path = HERE / name
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != text:
                bad.append(name)
        else:
            path.write_text(text, encoding='utf-8', newline='\n')
    if bad:
        print('stale:', ', '.join(bad))
        sys.exit(1)
    print(f"{R['cars']} cars, {len(P['laybys'])} lay-by, min free lane {R['min_free_lane_m']} m")


if __name__ == '__main__':
    main()
