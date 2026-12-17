"""Player clearance at the saloon's driver door, in the car's plan (XZ) frame.

    python3 unity/Tools/PlayerSaloon/Coachwork/clearance.py           # print
    python3 unity/Tools/PlayerSaloon/Coachwork/clearance.py --write   # refresh contract.json 'entry' and swept bounds

The walking player is the stock WalkModel footprint: a square of half-size
0.28 m that stays aligned with the world axes (WalkContacts.cs, `Half`, at main
a845ffa). A parked car can have any yaw, so in the car frame the square turns
by the car's yaw. The union of a square turned through every angle is the disc
of radius 0.28 * sqrt(2) = 0.396 m about its centre, so a point whose distance
to an obstacle is at least that radius is clear at every parking angle. The
square itself is also tested at 0, 45 and 90 degrees relative yaw.

Obstacles, all in plan:
- `box`: the stock parked-car box the walker collides with (DriveModel.HalfWidth
  0.915, HalfLength 2.12 at a845ffa; WalkModel.TryExit builds it).
- `body`: footprint of the closed coachwork mesh without the door.
- `door(a)`: footprint of the door mesh at a degrees, padded by the stock
  DoorSweepPad 0.032 m (WalkDoors.cs); `swept` is its union over 0..68 degrees
  in 1-degree steps.

Points (design choices made by this search, not measurements of a real car):
- `waiting`: where the player stands while the door opens or closes. Clear of
  box, body and the swept door at every yaw.
- `exit`: where the player appears after leaving the seat and where the
  discrete seat transfer starts on entry. Clear of box, body and the door held
  open at 68 degrees, at every yaw; nearest such point to the driver's H-point.
- The walk between them is checked as a swept disc against box, body and the
  open door.
"""
import json
import math
from pathlib import Path
import sys

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box as rect
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coachwork as cw  # noqa: E402

HALF = 0.28                       # WalkContacts.cs `Half` (a845ffa)
DISC = HALF*math.sqrt(2)          # every relative yaw
RESERVE = 0.02                    # positive clearance kept everywhere (design)
DOOR_PAD = 0.032                  # WalkDoors.cs DoorSweepPad (a845ffa)
BOX_HALF = (0.915, 2.12)          # DriveModel.HalfWidth / HalfLength (a845ffa)
STOCK_EXIT = (-(0.915+0.72), 0.)  # WalkModel.TryExit: door point + 0.72 m outward
STOCK_DOOR = (-0.915, 0.)         # WalkModel.CanEnterFrom door point
REACH = 1.35                      # WalkContacts.cs `Reach`
OPEN = cw.OPEN_DEG
STEP = 0.01                       # search grid (m)
YAWS = (0., 45., 90.)


def plan(T):
    polys = []
    for t in T:
        pg = Polygon(t[:, [0, 2]])
        polys.append(pg if pg.area > 1e-10 else LineString(t[:, [0, 2]]).buffer(1e-4))
    return unary_union(polys)


def tris(bs):
    out = []
    for b in bs:
        p = b['positions'].astype(float)
        if b['name'] in cw.cs.WHEELS:
            p = p+np.array(cw.cs.hubs()[b['name']])
        out.append(p[b['indices']])
    return np.concatenate(out)


class Scene:
    def __init__(self, batches=None):
        body, door = cw.build('pine') if batches is None else batches
        self.door_batches = door
        self.body = plan(tris(body)).buffer(0)
        self.box = rect(-BOX_HALF[0], -BOX_HALF[1], BOX_HALF[0], BOX_HALF[1])
        self._door = {}
        self.swept = unary_union([self.door(a) for a in np.arange(0, OPEN+1e-9, 1.)])

    def door(self, deg):
        """Padded plan footprint of the door at deg."""
        key = round(float(deg), 3)
        if key not in self._door:
            self._door[key] = plan(tris(cw.door_world(self.door_batches, deg))).buffer(DOOR_PAD)
        return self._door[key]


def square(c, yaw):
    a = math.radians(yaw)
    ca, sa = math.cos(a), math.sin(a)
    pts = [(c[0]+ca*u-sa*v, c[1]+sa*u+ca*v) for u, v in ((-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF))]
    return Polygon(pts)


def margins(c, obstacle):
    """Clearance of the square at 0/45/90 deg and of the all-yaw disc (m)."""
    out = {f'square_{int(y)}deg': round(square(c, y).distance(obstacle), 4) for y in YAWS}
    out['any_yaw'] = round(Point(c).distance(obstacle)-DISC, 4)
    out['sweep_min'] = round(min(square(c, y).distance(obstacle) for y in np.arange(0, 90, 5.)), 4)
    return out


def free_region(obstacle, window):
    """Centres in `window` whose all-yaw disc keeps RESERVE from `obstacle`."""
    return window.difference(obstacle.buffer(DISC+RESERVE, quad_segs=32))


def nearest_grid(region, target):
    """Grid points (STEP) inside region, sorted by distance to target, ties by position."""
    import shapely
    x0, z0, x1, z1 = region.bounds
    xs = np.round(np.arange(math.ceil(x0/STEP)*STEP, x1, STEP), 4)
    zs = np.round(np.arange(math.ceil(z0/STEP)*STEP, z1, STEP), 4)
    X, Z = np.meshgrid(xs, zs, indexing='ij')
    X, Z = X.ravel(), Z.ravel()
    keep = shapely.contains_xy(region, X, Z)
    X, Z = X[keep], Z[keep]
    order = np.lexsort((Z, X, np.hypot(X-target[0], Z-target[1])))
    return [(float(X[k]), float(Z[k])) for k in order]


def path_clear(a, b, obstacle):
    return round(LineString([a, b]).distance(obstacle)-DISC, 4)


def solve(scene, wall_x=None):
    """Exit point, waiting point and path for the given scene (optional wall at x = wall_x, extending outward)."""
    wall = rect(wall_x-5, -6, wall_x, 6) if wall_x is not None else Polygon()
    # largest door angle (2-degree steps, like WalkDoors) that keeps the padded door off the wall
    max_deg = 0.
    for a in np.arange(2, OPEN+1e-9, 2.):
        if wall_x is not None and scene.door(a).intersects(wall):
            break
        max_deg = float(a)
    swept = unary_union([scene.door(a) for a in np.arange(0, max_deg+1e-9, 1.)])
    fixed = unary_union([scene.box, scene.body, wall])
    # the stock CanEnterFrom only lets the player enter within Reach of the door point
    window = Point(STOCK_DOOR).buffer(REACH, quad_segs=64).intersection(rect(-3.0, -3.0, 0., 3.0))
    h = cw.CONTRACT['seat_driver']['h_point']
    open_obs = unary_union([fixed, scene.door(max_deg)])
    pocket = free_region(open_obs, window)
    if pocket.is_empty:
        return dict(max_door_deg=max_deg, pocket=None, exit=None, waiting=None, swept=swept, fixed=fixed)
    exit_pts = nearest_grid(pocket, (h[0], h[2]))
    exit_pt = exit_pts[0]
    wait_region = free_region(unary_union([fixed, swept]), window)
    wait_pt = None
    for p in nearest_grid(wait_region, exit_pt):
        if path_clear(exit_pt, p, open_obs) >= RESERVE:
            wait_pt = p
            break
    return dict(max_door_deg=max_deg, pocket=pocket, exit=exit_pt, waiting=wait_pt,
                open_obs=open_obs, swept_obs=unary_union([fixed, swept]), fixed=fixed, swept=swept)


def pt(p):
    return [round(float(p[0]), 3), 0.0, round(float(p[1]), 3)]


def analyse():
    sc = Scene()
    s = solve(sc)
    exit_pt, wait_pt = s['exit'], s['waiting']
    hull = sc.swept.convex_hull.simplify(0.005)
    raw = unary_union([plan(tris(cw.door_world(sc.door_batches, a))) for a in np.arange(0, OPEN+1e-9, 1.)])
    pocket = s['pocket']
    pocket_bounds = [round(v, 3) for v in pocket.bounds]
    seq = {
        'before_entry_waiting': dict(point=pt(wait_pt), door_deg=[0, OPEN],
                                     vs_swept_door_and_car=margins(wait_pt, s['swept_obs'])),
        'entry_transfer_start': dict(point=pt(exit_pt), door_deg=OPEN, vs_open_door_and_car=margins(exit_pt, s['open_obs'])),
        'after_exit_appear': dict(point=pt(exit_pt), door_deg=OPEN, vs_open_door_and_car=margins(exit_pt, s['open_obs'])),
        'after_exit_step_back': dict(point=pt(wait_pt), door_deg=[OPEN, 0],
                                     vs_swept_door_and_car=margins(wait_pt, s['swept_obs'])),
        'walk_between_any_yaw_m': path_clear(exit_pt, wait_pt, s['open_obs']),
    }
    # waiting player vs the door at every animation step (closing and opening are the same set)
    door_vs_waiting = min(square(wait_pt, y).distance(sc.door(a)) for a in np.arange(0, OPEN+1e-9, 1.)
                          for y in np.arange(0, 90, 5.))
    stock_exit = margins(STOCK_EXIT, s['open_obs'])
    stock_reach = dict(exit_to_door_point=round(math.dist(exit_pt, STOCK_DOOR), 3),
                       waiting_to_door_point=round(math.dist(wait_pt, STOCK_DOOR), 3), reach=REACH)
    # blocked door: a wall (kerb wall, fence or a car alongside) parallel to the left side
    blocked = []
    for gap in (0.30, 0.50, 0.70, 0.90, 1.10, 1.30):      # gap from the stock box side to the wall
        b = solve(sc, wall_x=-(BOX_HALF[0]+gap))
        row = dict(gap_from_box_m=gap, wall_x=round(-(BOX_HALF[0]+gap), 3), max_door_deg=b['max_door_deg'])
        if b['pocket'] is None or b['waiting'] is None:
            row.update(exit=pt(b['exit']) if b['exit'] else None, waiting=None, use_fallback=True)
        else:
            row.update(exit=pt(b['exit']), waiting=pt(b['waiting']) if b['waiting'] else None,
                       exit_any_yaw=round(Point(b['exit']).distance(b['open_obs'])-DISC, 4), use_fallback=False)
        blocked.append(row)
    full = [r['gap_from_box_m'] for r in blocked if r['max_door_deg'] == OPEN and r['exit'] and r['waiting']]
    # fallback when the driver's side has no exit pocket: the right side, whose door does not open
    fb = (BOX_HALF[0]+DISC+RESERVE, 0.)
    fallback = dict(point=pt(fb), note='right side, door closed; mirror of the stock passenger-side exit',
                    vs_box_and_body=margins(fb, unary_union([sc.box, sc.body])),
                    stock_passenger_exit=pt((-STOCK_EXIT[0], 0.)),
                    stock_passenger_exit_vs_box_and_body=margins((-STOCK_EXIT[0], 0.), unary_union([sc.box, sc.body])))
    # ducking proxy, kept apart from the plan check: door aperture height at the sill
    duck = dict(sill_top_y=round(cw.BOTTOM_Y, 3), roof_edge_y=1.375,
                aperture_clear_height_m=round(1.375-cw.BOTTOM_Y, 3),
                note='design measurement only; the walk model has no height test at the door')
    return dict(
        player=dict(shape='world-aligned square', half=HALF, any_yaw_radius=round(DISC, 4), reserve=RESERVE,
                    source='unity/Assets/PragueDrive/Walking/WalkContacts.cs Half at a845ffa'),
        stock=dict(box_half=list(BOX_HALF), door_pad=DOOR_PAD, exit_point=pt(STOCK_EXIT), door_point=pt(STOCK_DOOR),
                   stock_exit_vs_open_saloon_door=stock_exit, reach=stock_reach),
        swept_door=dict(
            raw_aabb=[round(v, 3) for v in raw.bounds], padded_aabb=[round(v, 3) for v in sc.swept.bounds],
            padded_hull_xz=[[round(x, 3), round(z, 3)] for x, z in list(hull.exterior.coords)[:-1]],
            note='plan bounds (x_min, z_min, x_max, z_max) over 0..68 deg; padded by DoorSweepPad'),
        exit_pocket=dict(aabb=pocket_bounds, area_m2=round(pocket.area, 3),
                         note='centres within Reach 1.35 m of the stock door point, clear of box, body and the door at 68 deg for every yaw'),
        sequence=seq, door_vs_waiting_square_min_m=round(door_vs_waiting, 4),
        blocked_door=blocked, full_flow_min_gap_m=min(full) if full else None,
        fallback=fallback, ducking_proxy=duck)


def dumps(obj):
    """Indented JSON with lists of numbers kept on one line."""
    import re
    text = json.dumps(obj, indent=1, ensure_ascii=False)
    num = r'-?\d+(?:\.\d+)?(?:e-?\d+)?'
    pat = re.compile(r'\[\s*(' + num + r'(?:,\s*' + num + r')*)\s*\]')
    for _ in range(2):
        text = pat.sub(lambda m: '[' + ', '.join(x.strip() for x in m.group(1).split(',')) + ']', text)
        text = re.sub(r'\[\s*((?:\[[^\[\]]*\],?\s*)+)\]',
                      lambda m: '[' + ', '.join(re.findall(r'\[[^\[\]]*\]', m.group(1))) + ']', text)
    return text+'\n'


def contract_entry(r):
    return {
        'player': r['player'],
        'waiting_point_left': r['sequence']['before_entry_waiting']['point'],
        'exit_point_left': r['sequence']['after_exit_appear']['point'],
        'exit_pocket_aabb_xz': r['exit_pocket']['aabb'],
        'fallback_point_right': r['fallback']['point'],
        'sequence': 'enter: walk to waiting point, door opens 0-68, step to exit point, discrete seat change, door closes; '
                    'exit: door opens, appear at exit point, step to waiting point, door closes',
        'derived_by': 'clearance.py --write',
    }


if __name__ == '__main__':
    r = analyse()
    print(json.dumps(r, indent=1))
    if '--write' in sys.argv:
        c = json.loads((HERE/'contract.json').read_text())
        c['version'] = 3
        c['entry'] = contract_entry(r)
        c['door_front_left']['swept_bounds'] = {k: r['swept_door'][k] for k in ('raw_aabb', 'padded_aabb', 'padded_hull_xz')}
        (HERE/'contract.json').write_text(dumps(c))
        (HERE/'clearance.json').write_text(dumps(r))
