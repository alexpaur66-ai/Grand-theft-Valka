"""Tasks 260-262: measure the wheel-well edit (apply_wells.py) on a scratch
re-bake of the GT, against the shipped pack, on the same poses.

    python3 -I unity/Tools/WheelClearance/Wells/wells.py            # bake in scratch, rewrite wells.json
    python3 -I unity/Tools/WheelClearance/Wells/wells.py --check    # fail when wells.json is stale

Needs numpy, Python Playwright, Chromium and `npm ci` in this checkout (the
scratch copy links its node_modules). Nothing outside a temporary directory is
re-baked: the shipped pack, generator and doors.json stay as they are.
"""
import argparse
import csv
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent
REPO = TOOL.parents[2]
sys.path.insert(0, str(TOOL))
sys.path.insert(0, str(HERE))
import clearance as cl  # noqa: E402
import report  # noqa: E402
from apply_wells import apply  # noqa: E402

PACK = 'unity/Assets/PragueDrive/Resources/Car/Vltava.bytes'
DOORS = 'unity/Tools/Car/doors.json'
FULL = 36.5, 43.5          # outer and inner drawn wheel at full lock


def chromium():
    for p in (os.environ.get('CHROMIUM'), shutil.which('chromium'), '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome'):
        if p and Path(p).exists():
            return p
    raise SystemExit('set CHROMIUM to a Chromium binary')


def scratch_bake(edit=True):
    """Export HEAD to a temporary tree, apply the edit, re-bake there."""
    tmp = Path(tempfile.mkdtemp(prefix='wells-'))
    tree = subprocess.run(['git', 'archive', 'HEAD'], cwd=REPO, stdout=subprocess.PIPE, check=True).stdout
    subprocess.run(['tar', '-x', '-C', str(tmp)], input=tree, check=True)
    (tmp / 'node_modules').symlink_to(REPO / 'node_modules')
    if edit:
        apply(tmp)
    subprocess.run([sys.executable, '-I', 'unity/Tools/Car/bake.py', '--chromium', chromium()], cwd=tmp,
                   check=True, stdout=subprocess.DEVNULL)
    return tmp


def guard(tris, gt, i, steer, rise):
    """Share of the upper tread (top 120 degrees) with bodywork straight above it."""
    n = cl.NAMES[i]
    prof = gt.prof[n]
    tread = prof[prof[:, 1] > prof[:, 1].max() - .02]
    pts = cl.tyre_points(tread, 72)
    up = (pts[:, 1] > .5 * np.hypot(pts[:, 1], pts[:, 2]))
    hub = np.array([cl.side(i, gt.c), gt.c['tyre'] + rise, cl.end(i, gt.c)])
    p = pts[up] @ cl.rot_y(steer).T + hub
    near = tris[((tris.max(1)[:, [0, 2]] >= p[:, [0, 2]].min(0) - .01) & (tris.min(1)[:, [0, 2]] <= p[:, [0, 2]].max(0) + .01)).all(1)
                & (tris.max(1)[:, 1] > p[:, 1].min())]
    a, b, c = near[:, 0], near[:, 1], near[:, 2]
    covered = np.zeros(len(p), bool)
    for k in range(0, len(p), 256):
        q = p[k:k + 256, None, :]
        # Barycentric test in the XZ plane, then the hit must be above the point.
        v0, v1, v2 = (c - a)[None], (b - a)[None], q - a[None]
        d00 = (v0[..., [0, 2]] ** 2).sum(-1); d01 = (v0[..., [0, 2]] * v1[..., [0, 2]]).sum(-1)
        d11 = (v1[..., [0, 2]] ** 2).sum(-1); d02 = (v0[..., [0, 2]] * v2[..., [0, 2]]).sum(-1)
        d12 = (v1[..., [0, 2]] * v2[..., [0, 2]]).sum(-1)
        den = d00 * d11 - d01 * d01
        ok = np.abs(den) > 1e-12
        den = np.where(ok, den, 1)
        u = (d11 * d02 - d01 * d12) / den
        v = (d00 * d12 - d01 * d02) / den
        inside = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
        y = a[None, :, 1] + u * v0[..., 1] + v * v1[..., 1]
        covered[k:k + 256] = (inside & (y > q[..., 1] + .001)).any(1)
    return round(float(covered.mean()) * 100, 1)


_GT = None


def _init(pack):
    global _GT
    _GT = cl.Gt(Path(pack))


def _gap(p):
    return _GT.clearance(int(p['wheel']), float(p['steer_deg']), pitch=float(p['pitch_deg']), roll=float(p['roll_deg']),
                         body_height=float(p['body_y']), wheel_height=float(p['hub_y']))[0]


def measure(pack, poses):
    gt = cl.Gt(pack)
    _, tris = cl.load(pack)
    stop = gt.c['stop']
    rest = {}
    for i, n in enumerate(cl.NAMES):
        count, depth, _ = gt.rest_overlap(i)
        rest[n] = dict(samples=count, depth_cm=round(depth * 100, 1))
    grid = []
    for i in range(4):
        steers = report.STEERS + tuple(-s for s in report.STEERS[1:]) if i < 2 else (0,)
        for s in steers:
            for r in report.RISES:
                if r <= stop:
                    d, zone, at = gt.clearance(i, s, r)
                    grid.append((d, cl.NAMES[i], s, r, [round(v, 3) for v in at]))
    worst = min(grid)
    prod = [p for p in poses if p['model'] == 'production']
    with multiprocessing.get_context('fork').Pool(min(4, os.cpu_count() or 1), _init, (str(pack),)) as pool:
        gaps = pool.map(_gap, prod, chunksize=32)
    ride = min((g, p['run'], int(p['wheel'])) for g, p in zip(gaps, prod))
    cover = {}
    for label, i, s, r in (('front straight, rest', 0, 0, 0), ('front straight, 5.8 cm', 0, 0, stop),
                           ('front full lock outer, 5.8 cm', 0, -FULL[0], stop), ('front full lock inner, 5.8 cm', 0, FULL[1], stop),
                           ('rear, 5.8 cm', 2, 0, stop)):
        cover[label] = guard(tris, gt, i, s, r)
    return dict(
        rest_overlap=rest,
        grid_worst_gap_cm=round(worst[0] * 100, 1),
        grid_worst=dict(wheel=worst[1], steer_deg=worst[2], rise_cm=round(worst[3] * 100, 1), at=worst[4]),
        grid_overlapping_poses=sum(1 for g in grid if g[0] < 0), grid_poses=len(grid),
        production_poses=len(prod), production_worst_gap_cm=round(ride[0] * 100, 1),
        production_worst=dict(run=ride[1], wheel=cl.NAMES[ride[2]]),
        production_overlapping_poses=sum(1 for g in gaps if g < 0),
        drawn_lock_clear_deg={f'{r * 100:.1f}': report.lock_clear(gt, r, skip=()) for r in (0, stop)},
        tread_under_bodywork_pct=cover,
    ), gt


def batches(pack):
    from playercar import read_pack
    out = {}
    for b in read_pack(pack):
        key = f"{b['part']}/{b['name']}"
        out[key] = b
    return out


def changes(before, after):
    """Triangle deltas per batch, and where the changed vertices are."""
    a, b = batches(before), batches(after)
    rows = {}
    for k in sorted(set(a) | set(b)):
        ta = len(a[k]['I']) if k in a else 0
        tb = len(b[k]['I']) if k in b else 0
        pa = {tuple(v) for v in np.round(a[k]['P'], 4)} if k in a else set()
        pb = np.round(b[k]['P'], 4) if k in b else np.zeros((0, 3))
        new = np.array([v for v in pb if tuple(v) not in pa])
        if ta == tb and not len(new):
            continue
        rows[k] = dict(triangles_before=ta, triangles_after=tb,
                       new_vertices=len(new),
                       new_vertex_box=[[round(float(v), 3) for v in new.min(0)], [round(float(v), 3) for v in new.max(0)]] if len(new) else None)
    return rows


def build():
    with open(TOOL / 'poses.csv', newline='', encoding='utf8') as f:
        poses = list(csv.DictReader(f))
    base = scratch_bake(edit=False)
    edited = scratch_bake(edit=True)
    try:
        shipped = REPO / PACK
        same = (base / PACK).read_bytes() == shipped.read_bytes()
        if not same:
            raise SystemExit('the unedited scratch bake differs from the shipped pack; the comparison would be meaningless')
        before, gt0 = measure(shipped, poses)
        after, gt1 = measure(edited / PACK, poses)
        d0 = json.loads((base / DOORS).read_text()); d1 = json.loads((edited / DOORS).read_text())
        doors = {}
        def walk(x, y, path=''):
            if isinstance(x, dict):
                for k in x:
                    walk(x[k], y.get(k), f'{path}/{k}')
            elif x != y:
                doors[path.lstrip('/')] = [x, y]
        walk(d0, d1)
        result = dict(
            note='before = shipped pack (byte-identical to an unedited scratch bake); after = scratch bake with apply_wells.py. '
                 'Gaps include every opaque shell triangle; nothing is skipped and no at-rest triangles are excluded after the edit.',
            edits=[name for _, name, _, _ in __import__('apply_wells').EDITS],
            before=before, after=after,
            triangles=dict(before=sum(len(b['I']) for b in batches(shipped).values()),
                           after=sum(len(b['I']) for b in batches(edited / PACK).values())),
            batches=changes(shipped, edited / PACK),
            doors_json_changes=doors,
        )
    finally:
        shutil.rmtree(base, ignore_errors=True)
        shutil.rmtree(edited, ignore_errors=True)
    return json.dumps(result, indent=1, ensure_ascii=False) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    text = build()
    out = HERE / 'wells.json'
    if args.check:
        if not out.exists() or out.read_text(encoding='utf8') != text:
            sys.exit('stale: wells.json (run wells.py)')
        print('wells.json is current')
        return
    out.write_text(text, encoding='utf8')
    print(text)


if __name__ == '__main__':
    main()
