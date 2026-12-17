"""Draw the driver's view of both dials, before and after, at given speeds.

A flat-shaded painter's-algorithm sketch from the crossover eye using the
packs' own vertex colours. No lighting, textures or Unity shaders, so it shows
layout and occlusion, not the final look.

    python3 -B unity/Tools/MotorPool/CrossoverCluster/preview.py --out /tmp/cluster.png
"""
import argparse
import gzip
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / 'unity/Tools/PlayerCar'))
sys.path.insert(0, str(REPO / 'unity/Tools/Cabin'))
sys.path.insert(0, str(HERE))
import cockpit as cp  # noqa: E402
from forms import turn  # noqa: E402
import apply_cluster  # noqa: E402
from cluster import PACK, dial_angle  # noqa: E402

EYE = np.array([-.37065, 1.1982, .24705])


def read_coloured(path):
    data = gzip.decompress(Path(path).read_bytes())
    size = struct.unpack_from('<I', data, 4)[0]
    manifest = json.loads(data[8:8 + size])
    offset, out = 8 + size, []
    for b in manifest['batches']:
        nv, ni = b['nv'], b['ni']
        P = np.frombuffer(data, '<f4', 3 * nv, offset).reshape(-1, 3).astype(float)
        offset += 24 * nv + (8 * nv if b['hasUV'] else 0)
        C = (np.frombuffer(data, 'u1', 4 * nv, offset).reshape(-1, 4) if b['hasColor']
             else np.full((nv, 4), 128, 'u1'))
        offset += 4 * nv if b['hasColor'] else 0
        I = np.frombuffer(data, '<u4', ni, offset).reshape(-1, 3).astype(np.int64)
        offset += 4 * ni
        out.append(dict(part=b['part'], mode=b['mode'], P=P, C=C, I=I))
    return out


def render(pack, kph, rpm, lit, size=(900, 420)):
    pivots = {'cabinTach': (cp.TACH_PIVOT, dial_angle(rpm, 7000)),
              'cabinSpeed': (cp.SPEED_PIVOT, dial_angle(kph, pack_limit(pack))),
              'cabinWheel': (cp.WHEEL_PIVOT, 0)}
    centre = (np.array(cp.TACH_PIVOT) + np.array(cp.SPEED_PIVOT)) / 2
    forward = centre - EYE
    forward /= np.linalg.norm(forward)
    right = np.cross([0, 1, 0], forward)
    right /= np.linalg.norm(right)
    up = np.cross(forward, right)
    focal = size[0] / (2 * np.tan(np.radians(14)))
    tris, cols, depth = [], [], []
    for b in pack:
        part = b['part']
        if b['mode'] == 'glass' or part in ('driver', 'shadow') or part.startswith('wheel'):
            continue
        if part in ('telltaleL', 'telltaleR', 'telltaleBrake', 'telltaleLights', 'gearR', 'gear1',
                    'gear2', 'gear3', 'gear4') and part not in lit:
            continue
        p = b['P']
        if part in pivots:
            origin, angle = pivots[part]
            tilt = cp.WHEEL_TILT if part == 'cabinWheel' else cp.DIAL_TILT
            p = p @ turn(x=tilt, z=angle).T + origin
        rel = p - EYE
        z = rel @ forward
        xy = np.column_stack((rel @ right, rel @ up)) / np.maximum(z, 1e-3)[:, None] * focal
        for t in b['I']:
            if np.any(z[t] < .05):
                continue
            tris.append(xy[t])
            cols.append(tuple(int(c) for c in b['C'][t].mean(axis=0)[:3]))
            depth.append(z[t])
    # Z-buffer raster with perspective-correct depth (1/z interpolation).
    w, h = size
    color = np.zeros((h, w, 3), np.uint8)
    color[:] = (12, 14, 18)
    zbuf = np.full((h, w), np.inf)
    for (a, b, c), col, (za, zb, zc) in zip(tris, cols, depth):
        pts = np.array([a, b, c]) * [1, -1] + [w / 2, h / 2]
        x0, y0 = np.floor(pts.min(axis=0)).astype(int)
        x1, y1 = np.ceil(pts.max(axis=0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w - 1), min(y1, h - 1)
        if x0 > x1 or y0 > y1:
            continue
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1] + .5
        (ax, ay), (bx, by), (cx, cy) = pts
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        wa = ((bx - xs) * (cy - ys) - (by - ys) * (cx - xs)) / area
        wb = ((cx - xs) * (ay - ys) - (cy - ys) * (ax - xs)) / area
        wc = 1 - wa - wb
        inside = (wa >= 0) & (wb >= 0) & (wc >= 0)
        z = 1 / (wa / za + wb / zb + wc / zc)
        region = zbuf[y0:y1 + 1, x0:x1 + 1]
        win = inside & (z < region)
        region[win] = z[win]
        color[y0:y1 + 1, x0:x1 + 1][win] = col
    return Image.fromarray(color)


def pack_limit(pack):
    return 120 if any(b['part'] == 'gear1' for b in pack) else 160


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    before = read_coloured(REPO / PACK)
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder) / 'tree'
        subprocess.run(['git', 'worktree', 'add', '-q', '--detach', str(scratch), 'HEAD'], cwd=REPO, check=True)
        try:
            apply_cluster.apply(scratch)
            subprocess.run([sys.executable, '-B', 'unity/Tools/PlayerCar/build.py'], cwd=scratch, check=True,
                           capture_output=True)
            after = read_coloured(scratch / PACK)
        finally:
            subprocess.run(['git', 'worktree', 'remove', '--force', str(scratch)], cwd=REPO, check=True)
    rows = [
        render(before, 50, 2600, ()),
        render(after, 50, 2600, ('gear3', 'telltaleL', 'telltaleLights')),
        render(after, 8, 1400, ('gearR', 'telltaleBrake')),
    ]
    sheet = Image.new('RGB', (rows[0].width, sum(r.height for r in rows)))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(args.out)
    print('Wrote', args.out)


if __name__ == '__main__':
    main()
