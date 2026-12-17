"""Rebake the original and fitted GT, then measure both against the same poses.

    python3 -I unity/Tools/WheelClearance/Wells/wells.py
    python3 -I unity/Tools/WheelClearance/Wells/wells.py --check

Needs numpy, Playwright, Chromium and the project Node dependencies. Set
GT_NODE_MODULES to a local dependency directory if the checkout lacks one.
Only the GT source and baker are copied to scratch. The installed pack stays
in place and must match the fitted rebake exactly.
"""
import argparse
import csv
import gzip
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import struct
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
from apply_wells import EDITS, apply  # noqa: E402

PACK = 'unity/Assets/PragueDrive/Resources/Car/Vltava.bytes'
DOORS = 'unity/Tools/Car/doors.json'
BASELINE_SHA = '5b780e51a0b55d2019aaf23d29f06790082781e437de90f5a7a2b636ab14fa62'
FULL = 36.5, 43.5          # outer and inner drawn wheel at full lock


def chromium():
    for p in (os.environ.get('CHROMIUM'), shutil.which('chromium'), '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome'):
        if p and Path(p).exists():
            return p
    raise SystemExit('set CHROMIUM to a Chromium binary')


def scratch_bake(tmp, *, baseline):
    """Copy only the GT and its baker, then restore the old geometry if needed."""
    for name in ('src', 'unity/Tools/Car', 'unity/Tools/shared'):
        shutil.copytree(REPO / name, tmp / name)
    for name in ('package.json', 'package-lock.json'):
        shutil.copyfile(REPO / name, tmp / name)
    modules = Path(os.environ.get('GT_NODE_MODULES', REPO / 'node_modules')).resolve()
    if not (modules / 'three/package.json').is_file() or not (modules / 'vite/package.json').is_file():
        raise SystemExit('Set GT_NODE_MODULES to the local project Node dependencies')
    (tmp / 'node_modules').symlink_to(modules, target_is_directory=True)
    if baseline:
        apply(tmp, reverse=True)
    subprocess.run([sys.executable, '-I', 'unity/Tools/Car/bake.py', '--chromium', chromium()], cwd=tmp,
                   check=True, stdout=subprocess.DEVNULL)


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


def _gap(p):
    return _GT.clearance(int(p['wheel']), float(p['steer_deg']), pitch=float(p['pitch_deg']), roll=float(p['roll_deg']),
                         body_height=float(p['body_y']), wheel_height=float(p['hub_y']))[0]


def measure(pack, poses, *, baseline=False):
    global _GT
    gt = cl.Gt(pack, baseline=baseline)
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
    _GT = gt
    jobs = min(4, len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else 1)
    if jobs == 1:
        gaps = list(map(_gap, prod))
    else:
        with multiprocessing.get_context('fork').Pool(jobs) as pool:
            gaps = pool.map(_gap, prod, chunksize=32)
    worst_index = int(np.argmin(gaps))
    ride = prod[worst_index]
    cover = {}
    for label, i, s, r in (('front straight, rest', 0, 0, 0), ('front straight, 5.8 cm', 0, 0, stop),
                           ('front full lock outer, 5.8 cm', 0, -FULL[0], stop), ('front full lock inner, 5.8 cm', 0, FULL[1], stop),
                           ('rear, 5.8 cm', 2, 0, stop)):
        cover[label] = guard(tris, gt, i, s, r)
    return dict(
        rest_overlap=rest,
        grid_worst_gap_cm=round(worst[0] * 100, 1),
        grid_worst_gap_mm=round(worst[0] * 1000, 3),
        grid_worst=dict(wheel=worst[1], steer_deg=worst[2], rise_cm=round(worst[3] * 100, 1), at=worst[4]),
        grid_overlapping_poses=sum(1 for g in grid if g[0] < 0), grid_poses=len(grid),
        production_poses=len(prod), production_worst_gap_mm=round(gaps[worst_index] * 1000, 3),
        production_worst=dict(run=ride['run'], wheel=cl.NAMES[int(ride['wheel'])],
                              steer_deg=float(ride['steer_deg']), body_y=float(ride['body_y']),
                              hub_y=float(ride['hub_y']), pitch_deg=float(ride['pitch_deg']),
                              roll_deg=float(ride['roll_deg'])),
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


def raw_batches(pack):
    """Compare complete drawable batches, including colors and UVs."""
    blob = gzip.decompress(Path(pack).read_bytes())
    magic, length = struct.unpack_from('<4sI', blob)
    if magic != b'PD01':
        raise ValueError(f'Expected PD01 in {pack}')
    offset = 8 + length
    result = {}
    for item in json.loads(blob[8:offset])['batches']:
        size = item['nv'] * (24 + 8 * item['hasUV'] + 4 * item['hasColor']) + 4 * item['ni']
        key = item['part'] + '/' + item['name']
        result[key] = item, blob[offset:offset + size]
        offset += size
    if offset != len(blob):
        raise ValueError(f'Unexpected trailing bytes in {pack}')
    return result


def changed_fields(before, after, path=''):
    if isinstance(before, dict) and isinstance(after, dict):
        for k in sorted(set(before) | set(after)):
            yield from changed_fields(before.get(k), after.get(k), f'{path}/{k}')
    elif before != after:
        yield path.lstrip('/'), [before, after]


def compare(original, fitted, d0, d1, poses):
    before = measure(original, poses, baseline=True)[0]
    after = measure(fitted, poses)[0]
    old, new = raw_batches(original), raw_batches(fitted)
    changed = [k for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)]
    return dict(
        note='Before uses the original bake. Its existing tyre penetrations are reported separately '
             'and their triangles are excluded from the steering sweep. After uses the installed bake '
             'and counts all reachable opaque body triangles.',
        original_pack_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
        installed_pack_sha256=hashlib.sha256(fitted.read_bytes()).hexdigest(),
        edits=[name for _, name, _, _ in EDITS],
        before=before, after=after,
        triangles=dict(before=sum(len(b['I']) for b in batches(original).values()),
                       after=sum(len(b['I']) for b in batches(fitted).values())),
        changed_batches=changed,
        batches=changes(original, fitted),
        doors_json_changes=dict(changed_fields(d0, d1)),
    )


def build():
    with (TOOL / 'poses.csv').open(newline='', encoding='utf8') as f:
        poses = list(csv.DictReader(f))
    with tempfile.TemporaryDirectory(prefix='gt-wheel-wells-') as folder:
        base, fitted = (Path(folder) / name for name in ('before', 'after'))
        scratch_bake(base, baseline=True)
        original = base / PACK
        if hashlib.sha256(original.read_bytes()).hexdigest() != BASELINE_SHA:
            raise SystemExit('The reconstructed original GT differs from the measured stock bake')
        scratch_bake(fitted, baseline=False)
        installed = REPO / PACK
        if (fitted / PACK).read_bytes() != installed.read_bytes():
            raise SystemExit('Rebuild the installed GT pack from the fitted sources')
        d0 = json.loads((base / DOORS).read_text(encoding='utf8'))
        d1 = json.loads((fitted / DOORS).read_text(encoding='utf8'))
        if d1 != json.loads((REPO / DOORS).read_text(encoding='utf8')):
            raise SystemExit('Rebuild the installed GT door report from the fitted sources')
        result = compare(original, installed, d0, d1, poses)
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
