"""Tasks 230-232: GT tyre clearance at kerbs, from the shipped pack and the
recorded 240 Hz poses in poses.csv (written by Poses/, see README.md).

    python3 -I unity/Tools/WheelClearance/report.py           # rewrite results
    python3 -I unity/Tools/WheelClearance/report.py --check   # fail when stale
"""
import argparse
import csv
import io
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clearance as cl  # noqa: E402

STEERS = (0, 5, 10, 15, 20, 25, 30, 36.5, 43.5)
RISES = (-.12, -.06, 0, .03, .058, .093)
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


def build():
    gt = cl.Gt()
    with open(HERE / 'poses.csv', newline='', encoding='utf8') as f:
        poses = list(csv.DictReader(f))
    rest = {}
    for i, n in enumerate(cl.NAMES):
        count, depth, box = gt.rest_overlap(i)
        rest[n] = dict(samples=count, triangles=len(gt.rest_tris[n]), depth_cm=round(depth * 100, 1),
                       box=[list(map(float, bounds.round(3))) for bounds in box] if box else None)
    result = dict(
        note='Installed GT wheel-well fit. The historical source and comparison are in Wells/.',
        pack_sha256=hashlib.sha256(cl.GT_PACK.read_bytes()).hexdigest(),
        constants={k: round(v, 4) for k, v in gt.c.items()},
        rest_overlap=rest,
        dynamic=dynamic(gt, poses),
        drawn_lock_clear_deg={f'{r * 100:.1f}': lock_clear(gt, r) for r in (0, gt.c['stop'])},
    )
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
