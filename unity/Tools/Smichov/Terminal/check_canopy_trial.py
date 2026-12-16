"""Compare the canopy trial with the installed Na Knížecí canopies.

Both sides are generated from the same footprints and walk surface that
build.py uses, so the result does not depend on a bake. The check fails if
the trial adds an obstacle, moves a box, adds a batch, costs more triangles,
lowers headroom, enters the space over a parked bus or blocks a sight line
that the installed canopies leave open. Run from the repository root:

    python3 unity/Tools/Smichov/Terminal/check_canopy_trial.py
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures import rectangle
from surfaces import layer, polygon
from tactile import ground
from Terminal import canopy_trial, shelters
from Terminal.build import Surface, parked

# Waiting positions from unity/Tools/Crowd/routes.py (Na Knížecí section) and
# the seated passenger on the north island. Read them, never move them.
WAITING = [(49.58, -390.44), (55.05, -386.07), (56.2, -385.56), (62.87, -379.83),
           (39.11, -377.41), (44.6, -373.06), (52.44, -366.85), (53.54, -366.25),
           (30.07, -365.94), (35.55, -361.59), (36.32, -360.52), (48.86, -351.01),
           (57.48, -344.17), (42.0078, -353.0768)]
# The two parked buses in build.hub, as (lane start, lane end, stop).
PARKED = [((82.93, -337.76), (10.94, -379.97), 39., 'b5272d', 'SMÍCHOV'),
          ((76.40, -373.76), (28.20, -411.10), 17., '405c73', 'PŘESTÁVKA')]
EYE, SEATED, DRIVER = 1.60, 1.20, 1.20
BUS_TOP, MIRROR = 3.32, 1.55
MARGIN = .02
# Headroom counts overhead structure only, above any seat, bin or windbreak rail.
HEAD = 2.0


def triangles(meshes, names=None):
    out = []
    for m in meshes:
        if names and not any(m['name'].startswith(n) for n in names):
            continue
        p = np.asarray(m['positions'], float)
        out.append(p[np.asarray(m['indices']).reshape(-1, 3)])
    return np.concatenate(out)


def hits(tris, origin, target):
    """Möller–Trumbore: does the open segment origin→target cross a triangle?"""
    o, d = np.asarray(origin, float), np.asarray(target, float) - origin
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = b - a, c - a
    p = np.cross(d, e2)
    det = (e1 * p).sum(1)
    ok = abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = o - a
    u = (s * p).sum(1) * inv
    q = np.cross(s, e1)
    v = (q * d).sum(1) * inv
    t = (e2 * q).sum(1) * inv
    return bool((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4) & (t < 1 - 1e-4)).any())


def lowest_above(tris, x, z, y0):
    """Height above y0 of the lowest triangle directly over (x, z)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    v0, v1 = (b - a)[:, [0, 2]], (c - a)[:, [0, 2]]
    v2 = np.array([x, z]) - a[:, [0, 2]]
    den = v0[:, 0]*v1[:, 1] - v1[:, 0]*v0[:, 1]
    ok = abs(den) > 1e-12
    den = np.where(ok, den, 1)
    u = (v2[:, 0]*v1[:, 1] - v1[:, 0]*v2[:, 1]) / den
    v = (v0[:, 0]*v2[:, 1] - v2[:, 0]*v0[:, 1]) / den
    inside = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
    y = a[:, 1] + u*(b - a)[:, 1] + v*(c - a)[:, 1]
    y = y[inside & (y > y0 + HEAD)]
    return float(y.min() - y0) if len(y) else math.inf


def digest(meshes, boxes):
    h = hashlib.sha256()
    for m in meshes:
        h.update(m['name'].encode())
        for k in ('positions', 'indices', 'colors'):
            h.update(np.asarray(m[k], dtype='<f8' if k != 'indices' else '<i8').tobytes())
    h.update(np.asarray(boxes, '<f8').tobytes())
    return h.hexdigest()[:16]


def main():
    data = layer('terminal')
    sites = {r['id']: polygon(r) for r in data['bus'] + data['metro']}
    groups, _ = ground({'station': sh.box(-35, -480, 190, -250)})
    walk, road = Surface(groups, 2), Surface(groups, 0)

    base_meshes, base_boxes = shelters.build(sites, walk)
    trial_meshes, trial_boxes = canopy_trial.build(sites, walk)
    again = canopy_trial.build(sites, walk)
    report = {}
    errors = []

    def need(ok, message):
        if not ok:
            errors.append(message)

    # Positions and obstacles: identical rows, nothing added.
    need(np.array_equal(np.round(base_boxes, 6), np.round(trial_boxes, 6)), 'Obstacle rows differ')
    report['obstacles'] = len(trial_boxes)
    boxes = [rectangle(*b) for b in trial_boxes]
    inside = [sum(p.contains(sh.Point(w)) for p in boxes) for w in WAITING]
    # Standing passengers stand clear. The seated one sits inside the bench box.
    need(inside[:-1] == [0]*(len(WAITING)-1) and inside[-1] == 1,
         'A waiting position moved relative to the obstacles')
    report['waiting_positions'] = len(WAITING)

    # Determinism.
    d1, d2 = digest(trial_meshes, trial_boxes), digest(*again)
    need(d1 == d2, 'Trial is not deterministic')
    report['digest'] = d1

    # Triangle cost and batches.
    count = lambda ms: {m['name']: len(m['indices']) // 3 for m in ms}
    cb, ct = count(base_meshes), count(trial_meshes)
    need(set(cb) == set(ct), 'Batch names differ')
    report['batches'] = len(ct)
    report['triangles_installed'] = sum(cb.values())
    report['triangles_trial'] = sum(ct.values())
    report['triangles_by_batch'] = {k: [cb[k], ct[k]] for k in sorted(cb)}
    need(sum(ct.values()) <= sum(cb.values()), 'Trial costs more triangles')

    # Station geometry only (both packs also hold the unchanged stairheads).
    names = ('Na Knížecí canopies', 'Terminal edge Furniture bay lights')
    tb, tt = triangles(base_meshes, names), triangles(trial_meshes, names)

    # Plan extent: the trial must stay inside the installed outline.
    def outline(t):
        return sh.MultiPoint(t.reshape(-1, 3)[:, [0, 2]]).convex_hull
    extra = outline(tt).difference(outline(tb).buffer(MARGIN)).area
    report['plan_area_outside_installed_m2'] = round(extra, 4)
    need(extra == 0, 'Trial canopy extends beyond the installed outline')

    # Headroom over every waiting position and a 1 m grid on each bus island.
    def headroom(t):
        values = []
        points = list(WAITING)
        for key in shelters.BUS:
            poly = sites[key].buffer(-.3)
            x0, z0, x1, z1 = poly.bounds
            for x in np.arange(math.floor(x0), x1, 1.):
                for z in np.arange(math.floor(z0), z1, 1.):
                    if poly.contains(sh.Point(x, z)):
                        points.append((x, z))
        for x, z in points:
            values.append(lowest_above(t, x, z, walk(x, z)))
        return np.array(values), len(points)
    hb, n = headroom(tb)
    ht, _ = headroom(tt)
    report['headroom_points'] = n
    report['headroom_min_installed_m'] = round(float(hb[np.isfinite(hb)].min()), 3)
    report['headroom_min_trial_m'] = round(float(ht[np.isfinite(ht)].min()), 3)
    worse = (ht < hb - 1e-6)
    report['headroom_points_lower'] = int(worse.sum())
    report['headroom_lowest_new_m'] = round(float(ht[worse].min()), 3) if worse.any() else None
    need(not worse.any() or ht[worse].min() >= 2.5, 'Trial lowers headroom below 2.5 m')

    # Bus clearance: nothing below roof height + 0.25 m over a parked bus,
    # including the mirror allowance on both sides.
    clear = []
    for start, end, stop, paint, panel in PARKED:
        lane, = [f for f in data['yard'] if tuple(f['xz'][0]) == start and tuple(f['xz'][-1]) == end]
        _, box = parked(lane, stop, road, paint, panel)
        x, z, hw, hl, yaw = box
        zone = rectangle(x, z, hw + MIRROR, hl, yaw)
        y = road(x, z)
        v = tt.reshape(-1, 3)
        inside = sh.contains_xy(zone, v[:, 0], v[:, 2])
        low = (v[inside, 1] - y).min() if inside.any() else math.inf
        clear.append(round(float(low - BUS_TOP), 3) if np.isfinite(low) else None)
        need(not inside.any() or low > BUS_TOP + .25, 'Trial enters the space over a parked bus')
    report['bus_clearance_over_roof_m'] = clear

    # Sight lines. Standing and seated passengers to each parked bus's front
    # display, and drivers on both approach lanes to every hanging bay sign.
    rays = []
    fronts = []
    for start, end, stop, paint, panel in PARKED:
        lane, = [f for f in data['yard'] if tuple(f['xz'][0]) == start and tuple(f['xz'][-1]) == end]
        _, (x, z, hw, hl, yaw) = parked(lane, stop, road, paint, panel)
        f = np.array([x, z]) + (hl - .15) * np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))])
        fronts.append((f[0], road(*f) + 2.75, f[1]))
    for w in WAITING:
        for h in (EYE, SEATED):
            eye = (w[0], walk(*w) + h, w[1])
            for f in fronts:
                rays.append(('passenger', eye, f))
    signs = _bay_signs(sites, walk)
    for start, end, stop, paint, panel in PARKED:
        eye = (start[0], road(*start) + DRIVER, start[1])
        for s in signs:
            # Stop just short of the sign so its own box does not count.
            s = np.asarray(s) - .25 * (np.asarray(s) - eye) / np.linalg.norm(np.asarray(s) - eye)
            rays.append(('driver', eye, s))
    blocked = {'passenger': [0, 0, 0], 'driver': [0, 0, 0]}
    for kind, a, b in rays:
        before, after = hits(tb, a, b), hits(tt, a, b)
        blocked[kind][0] += 1
        blocked[kind][1] += before
        blocked[kind][2] += after
        need(not after or before, f'Trial blocks a {kind} sight line {np.round(a, 2)} -> {np.round(b, 2)}')
    report['sight_lines'] = {k: dict(rays=v[0], blocked_installed=v[1], blocked_trial=v[2])
                             for k, v in blocked.items()}

    print(json.dumps(report, indent=1, ensure_ascii=False))
    if errors:
        raise SystemExit('FAIL: ' + '; '.join(errors))
    print('PASS')


def _bay_signs(sites, walk):
    """Centres of the hanging bay signs, from the unchanged layout code."""
    centres = []

    class Probe(shelters.Station):
        def sign(self, x, y, z, w, h, d, key, color, sides=2):
            if key == 'bus':
                centres.append(self.point(x, y, z))
            super().sign(x, y, z, w, h, d, key, color, sides)

    probe = Probe(walk)
    for key in shelters.BUS:
        probe.site(sites[key], False)
        probe.bus(3 if key == shelters.BUS[-1] else 2)
    return centres


if __name__ == '__main__':
    main()
