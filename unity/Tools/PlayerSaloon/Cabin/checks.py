"""Measured checks for the saloon cabin; writes or compares results.json.

    python3 -B unity/Tools/PlayerSaloon/Cabin/checks.py           # print
    python3 -B unity/Tools/PlayerSaloon/Cabin/checks.py --write   # refresh results.json
    python3 -B unity/Tools/PlayerSaloon/Cabin/checks.py --check   # compare with results.json
"""
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cabin as cb  # noqa: E402
import scene  # noqa: E402

WHEEL_SAMPLES = list(range(-540, 541, 10))     # ten-degree steps over three turns lock to lock
SPEED_SAMPLES = list(range(0, 161, 10))
ROAD_LATERAL = np.linspace(-1.6, 1.6, 9)       # metres either side of the driver's line
ROAD_AHEAD = np.array([8., 10., 15., 20., 30., 50.])
GLANCE_YAW, GLANCE_UP, GLANCE_DOWN = 40.0, 8.0, 5.0   # the GT seat view limits (Cabin/README.md)
ASPECTS = {'tall_4x3': 4/3, 'wide_21x9': 21/9}


def r(v, n=4):
    return round(float(v), n)


def opaque(sc):
    return sc['tri'][sc['kind'] != 1], sc['part'][sc['kind'] != 1]


def road_sightline(sc):
    """Rays from the eye to road points ahead; count those blocked by anything opaque."""
    tri, part = opaque(sc)
    eye = np.array(cb.EYE)
    pts = np.array([(cb.DRIVER_X + dx, 0.0, cb.EYE[2] + d) for d in ROAD_AHEAD for dx in ROAD_LATERAL])
    t, who = scene.first_hits(eye, pts, tri)
    blocked = np.isfinite(t)
    return int(blocked.sum()), len(pts), sorted(set(part[who[blocked]]))


def first_road_ahead(sc):
    """Nearest visible road distance straight ahead of the eye (over bonnet and dash)."""
    tri, _ = opaque(sc)
    eye = np.array(cb.EYE)
    ds = np.arange(2.0, 15.0, .05)
    pts = np.array([(cb.DRIVER_X, 0.0, cb.EYE[2] + d) for d in ds])
    t, _ = scene.first_hits(eye, pts, tri)
    free = np.flatnonzero(~np.isfinite(t))
    return float(ds[free[0]]) if len(free) else None


def dial_points(pivot, radius, n=7):
    g = np.linspace(-1, 1, n)
    X, Y = np.meshgrid(g, g)
    m = X**2 + Y**2 <= .92
    local = np.column_stack((X[m]*radius, Y[m]*radius, np.full(m.sum(), -.0005)))
    return local @ cb.rot_x(cb.DIAL_TILT).T + pivot


def dial_visibility(sc):
    """Fraction of each dial face visible from the eye (lens and needles ignored)."""
    keep = (sc['kind'] != 1) & ~np.isin(sc['part'], ['cabin:needleSpeed', 'cabin:needleFuel', 'cabin:needleTemp',
                                                     'cabin:Markings'])
    tri = sc['tri'][keep]
    out = {}
    for name, pivot, rad in (('speed', cb.SPEED_PIVOT, cb.SPEED_R), ('combi', cb.COMBI_PIVOT, cb.COMBI_R)):
        p = dial_points(np.array(pivot), rad)
        t, _ = scene.first_hits(np.array(cb.EYE), p, tri)
        out[name] = float(np.mean(~np.isfinite(t)))
    return out


def needle_tips():
    """Needle tip positions for each speed and combined-gauge sample (dial frame)."""
    res = {}
    for v in SPEED_SAMPLES:
        a = math.radians(90 + cb.speed_angle(v))
        res[v] = (cb.SPEED_R - .006)*np.array((math.cos(a), math.sin(a)))
    return res


def near_plane(sc):
    """Closest car surface to the eye inside the widest glance frustum, against the near-plane corner."""
    tri = sc['tri']
    d, q = scene.point_triangle_distance(np.array(cb.EYE), tri)
    out = {'closest_any_direction_m': r(d.min()), 'closest_part': str(sc['part'][np.argmin(d)])}
    for name, aspect in ASPECTS.items():
        half_v = cb.VFOV/2
        half_h = math.degrees(math.atan(math.tan(math.radians(half_v))*aspect))
        # Angular test on each triangle's closest point, against the union of glance views.
        v = q - np.array(cb.EYE)
        v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
        yaw = np.degrees(np.arctan2(v[:, 0], v[:, 2]))
        pitch = -np.degrees(np.arcsin(np.clip(v[:, 1], -1, 1)))     # positive = down
        inside = (np.abs(yaw) <= GLANCE_YAW + half_h) & (pitch <= cb.EYE_PITCH + GLANCE_DOWN + half_v) & \
                 (pitch >= cb.EYE_PITCH - GLANCE_UP - half_v) & (v[:, 2] > -.2)
        corner = scene.near_corner_distance(aspect)
        dm = float(d[inside].min())
        out[name] = dict(near_plane=cb.NEAR_PLANE, near_corner_m=r(corner), closest_in_glance_m=r(dm),
                         closest_part=str(sc['part'][inside][np.argmin(d[inside])]), clear=bool(dm > corner))
    return out


def frame_coverage(sc):
    """Share of each rest frame that sees out (through glass or open sky) and of the horizon row."""
    import seat_views as views
    res = {}
    for name, (aw, ah) in (('tall_4x3', (4, 3)), ('wide_21x9', (21, 9))):
        cam = views.camera(aw, ah, .5)
        _, zbuf, _, _ = views.draw_car(cam, sc)
        out = ~np.isfinite(zbuf)
        horizon = int(round((1 - math.tan(math.radians(cb.EYE_PITCH))/cam.t)*cam.h/2))
        road10 = math.degrees(math.atan(cb.EYE[1]/10))
        row10 = int(round((1 - math.tan(math.radians(cb.EYE_PITCH - road10))/cam.t)*cam.h/2))
        res[name] = dict(pixels=[cam.w, cam.h], sees_out=r(out.mean(), 3), horizon_row_open=r(out[horizon].mean(), 3),
                         road_10m_row_open=r(out[row10].mean(), 3))
    return res


def interference(sc_cabin_only):
    """Cabin vertices that lie beyond the body glass or outer paint skin, seen from the eye.

    Inserts (wheelhouse liners, underbody) are left out: they sit inside the cabin volume."""
    body = scene.assemble(include_body=True, cabin_batches=[])
    keep = np.isin(body['part'], ['body:Glass', 'body:Paint'])
    tri = body['tri'][keep]
    pts = sc_cabin_only['tri'][~np.isin(sc_cabin_only['part'], ['cabin:Mirror'])].reshape(-1, 3)
    pts = np.unique(np.round(pts, 4), axis=0)
    t, who = scene.first_hits(np.array(cb.EYE), pts, tri)
    return int(np.isfinite(t).sum()), len(pts)


def pedal_gaps():
    import cabin
    car = cabin.Interior().build()
    out = {}
    pads = {}
    for name, piv in cb.PEDALS.items():
        p = np.concatenate([it[0] for it in car.parts[name].items])
        for pr in (0.0, 1.0):
            pads[(name, pr)] = p @ scene.pedal_matrix(pr).T + piv
    names = list(cb.PEDALS)
    for a, b in zip(names, names[1:]):
        gap = min(float(np.min(np.abs(pads[(b, pa)][:, 0].min() - pads[(a, pb)][:, 0].max())))
                  for pa in (0., 1.) for pb in (0., 1.))
        out[f'{a}-{b}_x_gap_m'] = r(gap)
    out['lowest_pad_y_pressed_m'] = r(min(pads[(n, 1.0)][:, 1].min() for n in names))
    out['floor_y_m'] = .30
    out['most_forward_pad_z_pressed_m'] = r(max(pads[(n, 1.0)][:, 2].max() for n in names))
    out['firewall_z_m'] = .93
    return out


def legibility():
    """Angular and pixel size of the speedometer numerals at the rest view (1080 rows, 68 deg)."""
    p = np.array(cb.SPEED_PIVOT)
    dist = float(np.linalg.norm(p - np.array(cb.EYE)))
    h = cb.NUMERAL_H
    ang = math.degrees(2*math.atan(h/2/dist))
    return dict(numeral_height_mm=h*1000, eye_to_speedometer_m=r(dist, 3), numeral_arcmin=r(ang*60, 1),
                numeral_px_at_1080=r(1080*math.tan(math.radians(ang))/(2*math.tan(math.radians(cb.VFOV/2))), 1))


def run():
    base = scene.assemble()
    wheel = []
    worst_dial = {'speed': 1.0, 'combi': 1.0}
    worst_blocked = 0
    for deg in WHEEL_SAMPLES:
        sc = scene.assemble(wheel_deg=deg)
        blocked, total, parts = road_sightline(sc)
        vis = dial_visibility(sc)
        worst_blocked = max(worst_blocked, blocked)
        for k in vis:
            worst_dial[k] = min(worst_dial[k], vis[k])
        wheel.append(dict(deg=deg, road_rays_blocked=blocked, speed_visible=r(vis['speed'], 3),
                          combi_visible=r(vis['combi'], 3)))
    tips = needle_tips()
    angles = [cb.speed_angle(v) for v in SPEED_SAMPLES]
    blocked, total, parts = road_sightline(base)
    cabin_only = scene.assemble(include_body=False)
    poke, checked = interference(cabin_only)
    eye = np.array(cb.EYE)
    res = dict(
        body_sha256=cb.cs.digest(cb.cs.batches('oat')),
        pinned_body_sha256=cb.PINNED_SALOON['body_sha256'],
        triangles=int(sum(len(b['indices']) for b in cb.batches())),
        road_sightline=dict(rays=total, blocked_at_rest=blocked, blocked_parts=parts,
                            worst_blocked_over_wheel_samples=worst_blocked,
                            first_road_ahead_of_eye_m=r(first_road_ahead(base), 2),
                            note='rays from the eye to road points 8-50 m ahead, 1.6 m either side of the driver line'),
        wheel_samples=dict(count=len(WHEEL_SAMPLES), step_deg=10, min_speed_dial_visible=r(worst_dial['speed'], 3),
                           min_combi_dial_visible=r(worst_dial['combi'], 3), samples=wheel),
        gauges=dict(speed_samples=len(SPEED_SAMPLES), monotonic=bool(np.all(np.diff(angles) < 0)),
                    sweep_deg=r(angles[0] - angles[-1], 1),
                    tips_inside_face=bool(all(np.linalg.norm(t) < cb.SPEED_R for t in tips.values())),
                    clamps_above_max=bool(cb.speed_angle(250) == cb.speed_angle(160)),
                    reverse_reads_absolute=bool(cb.speed_angle(-30) == cb.speed_angle(30)),
                    fuel_sweep_deg=r(cb.combi_angle(0, True) - cb.combi_angle(1, True), 1),
                    temp_sweep_deg=r(cb.combi_angle(1, False) - cb.combi_angle(0, False), 1)),
        legibility=legibility(),
        near_plane=near_plane(base),
        frames=frame_coverage(base),
        head_clearance_m=r(cb.cs.ROOF - .025 - cb.EYE[1], 3),
        rim_top_below_road_10m_line_m=r(
            (cb.EYE[1] - (cb.WHEEL_PIVOT[2] + cb.RIM_R*math.sin(math.radians(cb.WHEEL_TILT)) - cb.EYE[2])*cb.EYE[1]/10)
            - (cb.WHEEL_PIVOT[1] + cb.RIM_R*math.cos(math.radians(cb.WHEEL_TILT)) + cb.RIM_TUBE), 3),
        eye_to_rim_centre_m=r(np.linalg.norm(np.array(cb.WHEEL_PIVOT) - eye), 3),
        cabin_vertices_beyond_body=dict(count=poke, checked=checked),
        pedals=pedal_gaps(),
    )
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    res = run()
    text = json.dumps(res, indent=1, ensure_ascii=False) + '\n'
    path = HERE/'results.json'
    if args.write:
        path.write_text(text, encoding='utf-8')
    if args.check:
        if path.read_text(encoding='utf-8') != text:
            sys.exit('results.json is out of date; run checks.py --write')
        print('results.json is current')
    else:
        summary = {k: v for k, v in res.items() if k != 'wheel_samples'}
        summary['wheel_samples'] = {k: v for k, v in res['wheel_samples'].items() if k != 'samples'}
        print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
