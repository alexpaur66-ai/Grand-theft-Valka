"""Tasks 230-232: GT tyre clearance at kerbs, from the shipped pack and the
recorded 240 Hz poses in poses.csv (written by Poses/, see README.md).

    python3 -I unity/Tools/WheelClearance/report.py           # rewrite results
    python3 -I unity/Tools/WheelClearance/report.py --check   # fail when stale
"""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clearance as cl  # noqa: E402

STEERS = (0, 5, 10, 15, 20, 25, 30, 36.5, 43.5)
RISES = (-.12, -.06, 0, .03, .058, .093)
# Underbody box seen in the pack: |x| <= 0.612, y 0.15-0.246, z +-1.775.
UNDERTRAY = dict(half_width=.612, band=(.15, .246, -1.775, 1.775))
# Inner liner box per arch (coupe.js trim.box at x 0.57, 0.025 wide): its outer face.
LINER = dict(face=.5825, band=(.1065, .7135))
MARGIN = .01


def envelope(gt):
    rows = []
    for i, steers in ((0, STEERS + tuple(-s for s in STEERS[1:])), (2, (0,))):
        for s in steers:
            for r in RISES:
                d, zone, _ = gt.clearance(i, s, r)
                rows.append(dict(wheel=cl.NAMES[i], steer_deg=s, rise_cm=round(r * 100, 1),
                                 gap_cm=round(d * 100, 1), zone=zone))
    return rows


def dynamic(gt, poses):
    """Worst gap per model and lip, from the most squeezed and most steered ticks."""
    out = {}
    groups = {}
    for p in poses:
        key = (p['model'], p['run'].split()[0])
        groups.setdefault(key, []).append(p)
    for key, rows in sorted(groups.items()):
        pick = sorted(rows, key=lambda p: -float(p['squeeze_m']))[:16]
        pick += sorted(rows, key=lambda p: -abs(float(p['steer_deg'])))[:16]
        worst = None
        for p in pick:
            i = int(p['wheel'])
            d, zone, _ = gt.clearance(i, float(p['steer_deg']), pitch=float(p['pitch_deg']), roll=float(p['roll_deg']),
                                      body_height=float(p['body_y']), wheel_height=float(p['hub_y']))
            if worst is None or d < worst[0]:
                worst = (d, zone, p)
        d, zone, p = worst
        out['/'.join(key)] = dict(gap_cm=round(d * 100, 1), zone=zone, wheel=cl.NAMES[int(p['wheel'])], run=p['run'],
                                  steer_deg=round(float(p['steer_deg']), 1), squeeze_cm=round(float(p['squeeze_m']) * 100, 1))
    return out


def corrections(gt, poses):
    """Smallest geometric changes that clear every recorded and grid pose."""
    rises = [r for r in RISES if r <= gt.c['stop']]
    reach = min(cl.inner_reach(gt, i, s, r, UNDERTRAY['band'])
                for i in (0, 1) for s in STEERS + tuple(-s for s in STEERS) for r in rises)
    reach_dyn = min(cl.inner_reach(gt, int(p['wheel']), float(p['steer_deg']),
                                   float(p['hub_y']) - gt.c['tyre'] - float(p['body_y']), UNDERTRAY['band'])
                    for p in poses if p['model'] == 'production' and int(p['wheel']) < 2)
    liner = min(cl.inner_reach(gt, i, s, r, LINER['band'] + (cl.end(i, gt.c) - .37, cl.end(i, gt.c) + .37))
                for i in (0, 1) for s in STEERS + tuple(-s for s in STEERS) for r in rises)
    arch_gap = gt.clearance(0, 0, 0, skip=['undertray', 'inner liner', 'body'])[0]
    proto_travel = max(float(p['squeeze_m']) for p in poses if p['model'] == 'prototype')
    return dict(
        undertray_half_width_m=UNDERTRAY['half_width'],
        undertray_tyre_reach_m=round(min(reach, reach_dyn), 3),
        undertray_suggested_half_width_m=math.floor((min(reach, reach_dyn) - MARGIN) * 100) / 100,
        front_liner_face_m=LINER['face'],
        front_liner_tyre_reach_m=round(liner, 3),
        front_liner_suggested_face_m=math.floor((liner - MARGIN) * 100) / 100,
        arch_gap_at_rest_cm=round(arch_gap * 100, 1),
        production_stop_cm=round(gt.c['stop'] * 100, 1),
        prototype_squeeze_cm=round(proto_travel * 100, 1),
        arch_raise_for_prototype_cm=round(max(0, proto_travel - arch_gap + MARGIN) * 100, 1),
    )


def lock_clear(gt, rise, skip=()):
    """Largest drawn front wheel angle (deg) with no overlap, either direction.
    By default every shell part counts, the undertray included; pass skip only
    for a scenario where those parts are changed."""
    lo, hi = 0.0, 45.0
    for _ in range(14):
        mid = (lo + hi) / 2
        ok = all(gt.clearance(i, s * mid, rise, skip=list(skip))[0] >= 0 for i in (0, 1) for s in (-1, 1))
        lo, hi = (mid, hi) if ok else (lo, mid)
    return round(lo, 1)


def demonstrate(gt, half_width, liner_face, poses):
    """In a copy of the samples, narrow the underbody box and move the two
    front inner liner boxes inboard, then re-run the grid and the poses."""
    import numpy as np
    moved = {}
    for n, pts in gt.body.items():
        y, z = pts[:, 1], pts[:, 2]
        box = (np.abs(np.abs(pts[:, 0]) - UNDERTRAY['half_width']) < 1e-4) & (y >= .149) & (y <= .247)
        top = (np.abs(y - .246) < 1e-4) & (np.abs(pts[:, 0]) <= UNDERTRAY['half_width'] + 1e-4)
        bottom = (np.abs(y - .15) < 1e-4) & (np.abs(pts[:, 0]) <= UNDERTRAY['half_width'] + 1e-4)
        q = pts.copy()
        q[box, 0] = np.sign(q[box, 0]) * half_width
        q[top | bottom, 0] = np.clip(q[top | bottom, 0], -half_width, half_width)
        if n in ('FL', 'FR'):
            ax = np.abs(pts[:, 0])
            liner = (ax >= .557) & (ax <= .583) & (y >= LINER['band'][0] - 1e-3) & (y <= LINER['band'][1] + 1e-3) \
                & (np.abs(np.abs(z) - gt.c['axle']) <= .371)
            q[liner, 0] -= np.sign(q[liner, 0]) * (LINER['face'] - liner_face)
        moved[n] = q
    saved, gt.body = gt.body, moved
    try:
        clamp = lambda s: s
        grid = min((gt.clearance(i, clamp(s), r)[0], cl.NAMES[i], s, r, gt.clearance(i, clamp(s), r)[1])
                   for i in (0, 1, 2, 3) for s in (STEERS + tuple(-s for s in STEERS) if i < 2 else (0,))
                   for r in RISES if r <= gt.c['stop'])
        prod = [p for p in poses if p['model'] == 'production']
        pick = sorted(prod, key=lambda p: -float(p['squeeze_m']))[:24] + sorted(prod, key=lambda p: -abs(float(p['steer_deg'])))[:24]
        ride = min(gt.clearance(int(p['wheel']), clamp(float(p['steer_deg'])), pitch=float(p['pitch_deg']), roll=float(p['roll_deg']),
                                body_height=float(p['body_y']), wheel_height=float(p['hub_y']))[0] for p in pick)
    finally:
        gt.body = saved
    return dict(undertray_half_width_m=half_width, front_liner_face_m=liner_face, grid_worst_gap_cm=round(grid[0] * 100, 1),
                grid_worst=dict(wheel=grid[1], steer_deg=grid[2], rise_cm=round(grid[3] * 100, 1), zone=grid[4]),
                production_poses_worst_gap_cm=round(ride * 100, 1))


def build():
    gt = cl.Gt()
    with open(HERE / 'poses.csv', newline='', encoding='utf8') as f:
        poses = list(csv.DictReader(f))
    rest = {}
    for i, n in enumerate(cl.NAMES):
        count, depth, box = gt.rest_overlap(i)
        rest[n] = dict(samples=count, triangles=len(gt.rest_tris[n]), depth_cm=round(depth * 100, 1),
                       box_min=[round(v, 3) for v in box[0]], box_max=[round(v, 3) for v in box[1]])
    fix = corrections(gt, poses)
    fix['drawn_lock_clear_today_deg'] = {f'{r * 100:.1f}': lock_clear(gt, r) for r in (0, gt.c['stop'])}
    # Only valid once the undertray is narrowed: the inner liner is then the limit.
    fix['drawn_lock_clear_if_undertray_narrowed_deg'] = {f'{r * 100:.1f}': lock_clear(gt, r, skip=('undertray',))
                                                         for r in (0, gt.c['stop'])}
    result = dict(constants={k: round(v, 4) for k, v in gt.c.items()}, rest_overlap=rest,
                  dynamic=dynamic(gt, poses), corrections=fix,
                  demonstration=demonstrate(gt, fix['undertray_suggested_half_width_m'], fix['front_liner_suggested_face_m'], poses))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=['wheel', 'steer_deg', 'rise_cm', 'gap_cm', 'zone'], lineterminator='\n')
    w.writeheader()
    w.writerows(envelope(gt))
    return json.dumps(result, indent=1, ensure_ascii=False) + '\n', buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    text, grid = build()
    files = {HERE / 'results.json': text, HERE / 'envelope.csv': grid}
    if args.check:
        stale = [p.name for p, t in files.items() if not p.exists() or p.read_text(encoding='utf8') != t]
        if stale:
            sys.exit('stale: ' + ', '.join(stale) + ' (run report.py)')
        print('results.json and envelope.csv are current')
        return
    for p, t in files.items():
        p.write_text(t, encoding='utf8')
    print(text)


if __name__ == '__main__':
    main()
