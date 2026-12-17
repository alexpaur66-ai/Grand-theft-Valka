"""Kinematic replay of both car envelopes through both old ends.

Not the production DriveModel: a rear-axle bicycle model with pure-pursuit
steering, the DriveModel wheelbases and its speed-dependent full lock
(0.637 rad / (1 + 0.0049 v^2), DriveModel.cs:187), and the conservative
2.04 m x 4.24 m body with mirrors used by DriveLinks/Replay. It checks that
the body stays on the new paving joined to the shipped street, how close it
comes to building boxes and how much of the available steering it needs.

  python3 -B replay.py            # prints and writes replay.json
  python3 -B replay.py --check
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from AndelLoop import loop  # noqa: E402
from DriveLinks.link import fillet, load_ground  # noqa: E402

CARS = {'gt': 2 * 1.24, 'crossover': 2 * 1.18584}   # wheelbase, DriveModel.cs:13 and :20
HALF_W, HALF_L = 1.02, 2.12                          # DriveLinks/Replay mirrors envelope, DriveModel.HalfLength
RATES = (30, 60, 144)
CRUISE = 30 / 3.6                                    # m/s, OSM maxspeed=30 on every leg used
LATERAL = 3.0                                        # m/s^2 comfort limit for the speed plan (design)
KEEP_RIGHT = 1.5                                     # m right of a two-way centreline (design)
RUN_IN = 12.0                                        # m driven on shipped street before the old end


def coords(line, reverse=False, right=0.0):
    if right:
        line = line.offset_curve(-right if not reverse else right)
    c = [tuple(p) for p in sh.get_coordinates(line)]
    return c[::-1] if reverse else c


def shipped_lead(end, direction):
    end, direction = np.array(end), np.array(direction, float)
    direction /= np.linalg.norm(direction)
    return [tuple(end - RUN_IN * direction)]


def routes():
    L = loop.legs()
    bel, star = L['na_belidle'][0], L['staropramenna'][0]
    eb, wb = L['lidicka_eastbound'][0], L['lidicka_westbound'][0]
    b, s = coords(bel), coords(star, right=KEEP_RIGHT)
    w = coords(wb)
    # A: in at Na Bělidle (legal eastbound), Staropramenná north (two-way),
    #    then west on the Lidická busway (access=no; the game already drives
    #    the busway west of the old end) to the old westbound end.
    a = shipped_lead(b[0], np.subtract(b[1], b[0])) + b + s[1:] + w[1:]
    w_end = np.subtract(w[-1], w[-2])
    a = a + [tuple(np.array(w[-1]) + RUN_IN * w_end / np.linalg.norm(w_end))]
    # B: in at Lidická eastbound (legal, destination), Staropramenná south,
    #    then west on Na Bělidle AGAINST its oneway=yes to the old end.
    e = coords(eb)
    s2 = coords(star, reverse=True, right=KEEP_RIGHT)
    bb = coords(bel, reverse=True)
    bwd = np.subtract(bb[-1], bb[-2])
    r = shipped_lead(e[0], np.subtract(e[1], e[0])) + e + s2[1:] + bb[1:] + \
        [tuple(np.array(bb[-1]) + RUN_IN * bwd / np.linalg.norm(bwd))]
    return {'A_belidle_in_lidicka_out': LineString(fillet(a, radius=7.0)),
            'B_lidicka_in_belidle_out': LineString(fillet(r, radius=7.0))}


def body(x, z, yaw):
    f = np.array([math.sin(yaw), math.cos(yaw)])
    rt = np.array([math.cos(yaw), -math.sin(yaw)])
    c = np.array([x, z])
    return Polygon([c + sx * HALF_W * rt + sz * HALF_L * f for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def paved_union():
    """New paving plus the shipped asphalt/cobble triangles near the two ends."""
    road, _, _ = loop.paving()
    layers, obstacles = load_ground()
    window = road.buffer(25)
    tris = []
    for kind, t in layers:
        if kind not in (0, 1):
            continue
        xy = t[:, :, [0, 2]].astype(float)
        keep = (xy[:, :, 0].max(1) > 110) & (xy[:, :, 0].min(1) < 260) & (xy[:, :, 1].max(1) > -70) & (xy[:, :, 1].min(1) < 60)
        tris += [Polygon(p) for p in xy[keep]]
    shipped = sh.union_all([p.buffer(1e-4) for p in tris if p.area > 1e-6]).intersection(window)
    return sh.union(road, shipped), obstacles


def run(path, wheelbase, rate):
    paved, _ = PAVED
    boxes = [loop_box(b) for b in loop.obstacle_boxes()]
    walls = sh.union_all(boxes)
    dt = 1.0 / rate
    pts = sh.get_coordinates(path)
    s_all = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    # Curvature-limited speed plan along the path.
    kappa = np.zeros(len(pts))
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        cross = (b - a)[0] * (c - a)[1] - (b - a)[1] * (c - a)[0]
        den = np.linalg.norm(b - a) * np.linalg.norm(c - b) * np.linalg.norm(a - c)
        kappa[i] = 0 if den < 1e-9 else 2 * abs(cross) / den
    vmax = np.minimum(CRUISE, np.sqrt(LATERAL / np.maximum(kappa, 1e-6)))
    for i in range(len(vmax) - 2, -1, -1):       # braking at 2 m/s^2 before corners
        vmax[i] = min(vmax[i], math.sqrt(vmax[i + 1] ** 2 + 2 * 2.0 * (s_all[i + 1] - s_all[i])))
    d0 = pts[1] - pts[0]
    yaw = math.atan2(d0[0], d0[1])
    rear = pts[0] - (wheelbase / 2) * np.array([math.sin(yaw), math.cos(yaw)])
    v, t = 2.0, 0.0
    worst = dict(off_paved_m2=0.0, min_edge_clear_m=math.inf, min_wall_clear_m=math.inf,
                 max_lock_use=0.0, max_track_err_m=0.0, top_kmh=0.0)
    while True:
        centre = rear + (wheelbase / 2) * np.array([math.sin(yaw), math.cos(yaw)])
        s_here = path.project(Point(centre))
        if s_here >= path.length - 1.0 or t > 120:
            break
        look = max(4.0, .8 * v)
        target = sh.get_coordinates(path.interpolate(min(path.length, s_here + look)))[0]
        dx, dz = target - rear
        alpha = math.atan2(dx, dz) - yaw
        alpha = (alpha + math.pi) % (2 * math.pi) - math.pi
        ld = math.hypot(dx, dz)
        steer = math.atan2(2 * wheelbase * math.sin(alpha), ld)
        lock = .637 / (1 + .0049 * v * v)
        worst['max_lock_use'] = max(worst['max_lock_use'], abs(steer) / lock)
        steer = max(-lock, min(lock, steer))
        vt = float(np.interp(s_here, s_all, vmax))
        v += max(-2.5 * dt, min(1.5 * dt, vt - v))
        yaw += v / wheelbase * math.tan(steer) * dt
        rear = rear + v * dt * np.array([math.sin(yaw), math.cos(yaw)])
        t += dt
        centre = rear + (wheelbase / 2) * np.array([math.sin(yaw), math.cos(yaw)])
        b = body(centre[0], centre[1], yaw)
        worst['off_paved_m2'] = max(worst['off_paved_m2'], b.difference(paved).area)
        worst['min_edge_clear_m'] = min(worst['min_edge_clear_m'],
                                        paved.boundary.distance(b) if paved.covers(b) else -b.difference(paved).area)
        worst['min_wall_clear_m'] = min(worst['min_wall_clear_m'], walls.distance(b))
        worst['max_track_err_m'] = max(worst['max_track_err_m'], path.distance(Point(centre)))
        worst['top_kmh'] = max(worst['top_kmh'], v * 3.6)
    worst['finished'] = bool(path.project(Point(centre)) >= path.length - 1.5)
    worst['seconds'] = round(t, 3)
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in worst.items()}


def loop_box(b):
    _, x, z, a, l, yaw = b
    r = math.radians(yaw)
    right, fwd = (math.cos(r), -math.sin(r)), (math.sin(r), math.cos(r))
    return Polygon([(x + sx * a * right[0] + sz * l * fwd[0], z + sx * a * right[1] + sz * l * fwd[1])
                    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def main():
    global PAVED
    PAVED = paved_union()
    out = {}
    for name, path in routes().items():
        out[name] = {'length_m': round(path.length, 2)}
        for car, wb in CARS.items():
            for rate in RATES:
                out[name][f'{car}_{rate}hz'] = run(path, wb, rate)
    text = json.dumps(out, indent=1) + '\n'
    if '--check' in sys.argv:
        if (HERE / 'replay.json').read_text(encoding='utf-8') != text:
            sys.exit('replay.json is stale')
        print('replay.json current')
        return
    (HERE / 'replay.json').write_text(text, encoding='utf-8')
    print(text)


PAVED = None
if __name__ == '__main__':
    main()
