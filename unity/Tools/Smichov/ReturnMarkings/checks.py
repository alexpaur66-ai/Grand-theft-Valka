"""Offline checks for layout.json (tasks 461-463). Writes results.json.

  python3 -B checks.py           # recompute and write results.json
  python3 -B checks.py --check   # recompute and compare

All geometry is in plan (+X east, +Z north) except the slope fit, which uses
the pinned DMR 5G profile of #324. Nothing here runs the game's DriveModel;
the corner test is a kinematic bicycle model with the saloon's traffic box.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely import affinity
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import return_markings as rm  # noqa: E402

# Saloon numbers from #280 / #308 (pinned d56b3c5 / 2cbda45) and the brief.
HALF_WIDTH, HALF_LENGTH = .90, 2.15   # traffic box about the mid-axle origin
WHEELBASE, MAX_STEER = 2.42, 24.0      # m, degrees (inner lock)
EYE_LEFT, EYE_HEIGHT = .361, 1.085     # driver eye: left of centre, above ground (#311 / contract)
SPEED, LOOKAHEAD, DT = 4.0, 4.5, .01   # design values for the corner sweep
POST_CLEAR_MIN = .5                    # post to carriageway edge, design minimum
VIEW_DISTANCES = (30.0, 20.0, 10.0)
MAX_INCIDENCE = 75.0                   # beyond this a face is read edge-on


def luminance(hexcolor):
    c = [int(hexcolor.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + .05) / (lb + .05)


def zebra_shape(r):
    a, b = rm.polar(r['yaw'])
    right = np.array([b, -a])
    c = np.array([r['x'], r['z']])
    p0, p1 = c - right * r['span_left'], c + right * r['span_right']
    line = LineString([tuple(p0), tuple(p1)])
    return line.buffer(rm.ZEBRA_LENGTH / 2, cap_style=2)


def simulate(route):
    """Pure pursuit on the pinned centreline; returns poses (x, z, yaw, steer, s)."""
    line = route.line
    s0 = 2.0
    p = line.interpolate(s0)
    yaw = math.radians(route.direction(s0))
    # rear axle position from the mid-axle origin
    rx, rz = p.x - math.sin(yaw) * WHEELBASE / 2, p.y - math.cos(yaw) * WHEELBASE / 2
    poses = []
    for _ in range(400000):
        mx, mz = rx + math.sin(yaw) * WHEELBASE / 2, rz + math.cos(yaw) * WHEELBASE / 2
        s = line.project(Point(mx, mz))
        if s >= line.length - 3:
            break
        t = line.interpolate(min(s + LOOKAHEAD, line.length))
        alpha = math.atan2(t.x - rx, t.y - rz) - yaw
        alpha = (alpha + math.pi) % (2 * math.pi) - math.pi
        ld = math.hypot(t.x - rx, t.y - rz)
        steer = math.atan2(2 * WHEELBASE * math.sin(alpha), ld)
        steer = max(-math.radians(MAX_STEER), min(math.radians(MAX_STEER), steer))
        rx += math.sin(yaw) * SPEED * DT
        rz += math.cos(yaw) * SPEED * DT
        yaw += SPEED / WHEELBASE * math.tan(steer) * DT
        poses.append((mx, mz, yaw, math.degrees(steer), s))
    return poses


def car_box(x, z, yaw):
    b = box(-HALF_WIDTH, -HALF_LENGTH, HALF_WIDTH, HALF_LENGTH)
    return affinity.translate(affinity.rotate(b, -math.degrees(yaw), origin=(0, 0)), x, z)


def results():
    route = rm.Route()
    doc = json.loads((HERE / 'layout.json').read_text(encoding='utf-8'))
    ev = json.loads((HERE / 'osm-evidence.json').read_text(encoding='utf-8'))
    items = doc['items']
    posts = [r for r in items if r['kind'] != 'zebra']
    zebras = [r for r in items if r['kind'] == 'zebra']
    buildings = [Polygon(b['xz']) for b in ev['buildings']]
    buildings = [b if b.is_valid else b.buffer(0) for b in buildings]
    rails = [Point(n['xz']) for n in ev['nodes'] if n['tags'].get('railway') in
             ('tram_level_crossing', 'level_crossing')]
    zshapes = [zebra_shape(r) for r in zebras]
    # Pedestrian landing: the zebra extended 1.5 m onto each footway.
    landings = [zebra_shape(dict(r, span_left=r['span_left'] + 1.5, span_right=r['span_right'] + 1.5))
                for r in zebras]
    out = {'route_pin': doc['route_pin'], 'items': {}, 'zebras': {}, 'summary': {}}

    # --- conflicts and placement -------------------------------------------------
    fails = []
    for i, r in enumerate(posts):
        p = Point(r['x'], r['z'])
        row = {'kind': r['kind'], 'label': r.get('label', ''), 's_m': r['s_m'],
               'regulatory': bool(r.get('regulatory'))}
        row['on_footway'] = bool(route.footway.buffer(.05).contains(p))
        row['in_carriageway'] = bool(route.road.contains(p))
        row['to_carriageway_m'] = round(p.distance(route.road.boundary) if not row['in_carriageway'] else 0, 3)
        row['in_building'] = any(b.contains(p) for b in buildings)
        others = [Point(o['x'], o['z']).distance(p) for j, o in enumerate(posts) if j != i]
        row['nearest_post_m'] = round(min(others), 3)
        row['nearest_zebra_landing_m'] = round(min(l.distance(p) for l in landings), 3)
        ok = (row['on_footway'] and not row['in_carriageway'] and not row['in_building']
              and row['to_carriageway_m'] >= POST_CLEAR_MIN and row['nearest_post_m'] >= 1.0
              and row['nearest_zebra_landing_m'] > 0)
        row['placement_ok'] = ok
        if not ok and not r.get('regulatory'):
            fails.append(f"{r['kind']} {r.get('label')} placement")
        out['items'][f"{r['kind']} {r.get('label', '')} {r['s_m']}"] = row
    for k, (r, z) in enumerate(zip(zebras, zshapes)):
        inside = z.intersection(route.road).area / z.area
        overlap = max([z.intersection(o).area for j, o in enumerate(zshapes) if j != k] or [0])
        rail = min(pt.distance(z) for pt in rails) if rails else None
        on_stone = z.intersection(route.stone).area / z.area
        g = np.gradient(route.prof_h, route.prof_s)
        grade = float(np.interp(r['s_m'], route.prof_s, g))
        # A straight 3.6 m bar along the road against the lidar profile: chord sag.
        ss = np.linspace(r['s_m'] - rm.ZEBRA_LENGTH / 2, r['s_m'] + rm.ZEBRA_LENGTH / 2, 15)
        h = np.interp(ss, route.prof_s, route.prof_h)
        chord = np.interp(ss, [ss[0], ss[-1]], [h[0], h[-1]])
        row = {'osm_node': r['osm_node'], 's_m': r['s_m'], 'width_m': round(r['span_left'] + r['span_right'], 3),
               'inside_carriageway': round(inside, 4), 'max_overlap_m2': round(overlap, 4),
               'nearest_tram_crossing_m': None if rail is None else round(rail, 2),
               'on_sett_share': round(on_stone, 3), 'grade_pct': round(100 * grade, 2),
               'bar_chord_sag_mm': round(1000 * float(np.max(np.abs(h - chord))), 2)}
        row['ok'] = inside >= .95 and overlap == 0 and (rail is None or rail >= 2.0)
        if not row['ok']:
            fails.append(f"zebra {r['osm_node']}")
        out['zebras'][str(r['osm_node'])] = row

    # --- front face and occlusion from the approach ------------------------------
    for r in posts:
        key = f"{r['kind']} {r.get('label', '')} {r['s_m']}"
        fx, fz = rm.polar(r['yaw'])  # face normal (the side the sign is read from)
        views = []
        for d in VIEW_DISTANCES:
            # driver approaching along the route; the plate is read before the turn
            if r['kind'] == 'no_entry':
                # A wrong-way driver about to enter: on the leg's own line, d/3 m
                # beyond the sign, heading against the one-way.
                s_eye = r['s_m']
                ty, tz = rm.polar(r['travel_yaw'])  # wrong-way travel direction
                c0 = route.line.interpolate(r['s_m'])
                c = Point(c0.x - ty * d / 3, c0.y - tz * d / 3)
                t = (ty, tz)
            else:
                s_eye = max(0.0, r['s_m'] - d)
                t = rm.polar(route.direction(s_eye))
                c = route.line.interpolate(s_eye)
            ex, ez = c.x - t[1] * EYE_LEFT, c.y + t[0] * EYE_LEFT  # left of travel
            vx, vz = ex - r['x'], ez - r['z']
            dist = math.hypot(vx, vz)
            inc = math.degrees(math.acos(max(-1, min(1, (vx * fx + vz * fz) / dist))))
            ray = LineString([(ex, ez), (r['x'], r['z'])])
            blocked = any(ray.crosses(b) or ray.within(b) for b in buildings)
            views.append({'eye_s_m': round(s_eye, 1), 'eye_xz': [round(ex, 2), round(ez, 2)], 'distance_m': round(dist, 2),
                          'incidence_deg': round(inc, 1), 'readable': inc <= MAX_INCIDENCE,
                          'building_blocks': blocked})
        out['items'][key]['views'] = views
        out['items'][key]['readable_unblocked_views'] = sum(v['readable'] and not v['building_blocks']
                                                            for v in views)

    # --- night contrast (relative luminance ratio, WCAG formula) -----------------
    out['contrast'] = {
        'street_plate white on red b52d29': round(contrast('ffffff', 'b52d29'), 2),
        'IP 4b white on blue 1f4fa0': round(contrast('ffffff', '1f4fa0'), 2),
        'B 2 white bar on red c1272d': round(contrast('ffffff', 'c1272d'), 2),
        'note': 'Ratio of linear luminances; headlight or lamp light scales both '
                'colours equally, so the ratio holds at night. Retroreflection is not modelled.'}
    lit = {}
    for start, end, leg in route.legs:
        tags = [next(w for w in ev['ways'] if w['id'] == wid)['tags'] for wid in leg['ways']]
        lit[leg['name']] = sorted({t.get('lit', 'not mapped') for t in tags})
    out['leg_lit_tags'] = lit

    # --- saloon sweep at the corners --------------------------------------------
    poses = simulate(route)
    post_pts = [(f"{r['kind']} {r.get('label', '')} {r['s_m']}", Point(r['x'], r['z']).buffer(rm.POST_RADIUS))
                for r in posts]
    clear = {k: (1e9, None) for k, _ in post_pts}
    worst_out, worst_out_s, max_steer = 0.0, None, 0.0
    for x, z, yaw, steer, s in poses[::5]:
        b = car_box(x, z, yaw)
        max_steer = max(max_steer, abs(steer))
        outside = b.difference(route.road)
        if outside.area > 1e-4:
            reach = max(Point(c).distance(route.road) for c in b.exterior.coords)
            if reach > worst_out:
                worst_out, worst_out_s = reach, s
        for k, pp in post_pts:
            d = b.distance(pp)
            if d < clear[k][0]:
                clear[k] = (d, s)
    out['saloon_sweep'] = {
        'model': 'kinematic bicycle, pure pursuit on the pinned centreline; not DriveModel',
        'speed_mps': SPEED, 'lookahead_m': LOOKAHEAD, 'max_steer_deg_used': round(max_steer, 2),
        'steer_limit_deg': MAX_STEER, 'poses': len(poses),
        'box_beyond_carriageway_max_m': round(worst_out, 3),
        'box_beyond_carriageway_at_s_m': None if worst_out_s is None else round(worst_out_s, 1),
        'post_clearance_m': {k: {'min_m': round(v[0], 3), 'at_s_m': round(v[1], 1)} for k, v in clear.items()}}
    plates = [v[0] for k, v in clear.items() if k.startswith('street_plate')]
    regs = [v[0] for k, v in clear.items() if not k.startswith('street_plate')]
    out['summary'] = {
        'items': {k: sum(r['kind'] == k for r in items) for k in sorted({r['kind'] for r in items})},
        'stop_lines': 0,
        'failures_default_layer': fails,
        'min_plate_post_clearance_m': round(min(plates), 3),
        'min_regulatory_post_clearance_m': round(min(regs), 3) if regs else None,
        'zebras_ok': sum(z['ok'] for z in out['zebras'].values()),
        'max_bar_chord_sag_mm': max(z['bar_chord_sag_mm'] for z in out['zebras'].values()),
        'max_zebra_grade_pct': max(abs(z['grade_pct']) for z in out['zebras'].values()),
    }
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    text = json.dumps(results(), ensure_ascii=False, indent=1) + '\n'
    path = HERE / 'results.json'
    if args.check:
        if path.read_text(encoding='utf-8') != text:
            raise SystemExit('results.json is stale; run checks.py')
        print('results.json current')
    else:
        path.write_text(text, encoding='utf-8')
    print(json.dumps(json.loads(text)['summary'], ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
