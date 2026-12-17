"""Check every ground tile seam for cracks.

    python3 -B unity/Tools/Smichov/check_ground_seams.py [Ground.bytes]

street.py bakes the ground in 192 m tiles anchored at the south-west corner of
surfaces.OUTER. Tiles near the route use 6 m cells, the rest 12 m, and the
DriveLinks corridor tile follows its own contours. Where two tiles meet, a
vertex on one side can fall in the middle of an edge on the other side
(a T-junction). If its height differs from the height of that edge at the same
point, a thin crack opens and the sky shows through as a light line.

For every triangle edge lying on an interior tile line, each vertex is paired
with the edge of the same surface kind on the other side and the vertical gap
is measured. The check fails when any gap is 1 mm or more, or when a vertex has
no ground at all across the seam. Where the other side has a different surface
at that point (both sides snap a paving edge to the 5 mm plan grid on their
own), it is listed as a note with the height step, which is a kerb, not a crack.
"""
import gzip
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from geometry import RES  # noqa: E402
from surfaces import OUTER  # noqa: E402

LIMIT = .001
TILE = 192
NAMES = {0: 'asphalt', 1: 'setts', 2: 'mosaic', 3: 'grass', 4: 'gravel'}


def read_ground(path):
    raw = gzip.decompress(Path(path).read_bytes())
    magic, groups, _ = struct.unpack_from('<4sII', raw)
    if magic != b'PG01':
        raise ValueError(f'{path}: not PG01')
    off, tris, kinds = 12, [], []
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', raw, off)
        off += 5
        tris.append(np.frombuffer(raw, '<f4', n * 9, off).reshape(n, 3, 3).astype(float))
        kinds.append(np.full(n, kind))
        off += n * 36
    return np.concatenate(tris), np.concatenate(kinds)


def seam_lines():
    """Interior tile lines as (axis, value); axis 0 is x = value, 2 is z = value."""
    x0, z0, x1, z1 = OUTER
    return [(0, x) for x in range(x0 + TILE, x1, TILE)] + [(2, z) for z in range(z0 + TILE, z1, TILE)]


def seam_edges(tris, kinds, axis, value):
    """{(side, kind): array of (t0, y0, t1, y1)} for edges lying on the line."""
    along = 2 if axis == 0 else 0
    out = {}
    centre = tris[:, :, axis].mean(axis=1)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = tris[:, i], tris[:, j]
        on = (np.abs(a[:, axis] - value) < 1e-3) & (np.abs(b[:, axis] - value) < 1e-3)
        for p, q, c, k in zip(a[on], b[on], centre[on], kinds[on]):
            side = 0 if c < value else 1
            out.setdefault((side, int(k)), []).append((p[along], p[1], q[along], q[1]))
    return {key: np.array(v) for key, v in out.items()}


def heights_on(edges, t):
    """Height of the edges at each station t (NaN where no edge covers it)."""
    lo = np.minimum(edges[:, 0], edges[:, 2])
    hi = np.maximum(edges[:, 0], edges[:, 2])
    out = np.full(len(t), np.nan)
    order = np.argsort(lo)
    lo, hi, edges = lo[order], hi[order], edges[order]
    start = np.searchsorted(lo, t - 1e-3, side='right') - 1
    for n, (s, z) in enumerate(zip(start, t)):
        # Edges on a line do not overlap, so look at a few neighbours only.
        for k in range(max(s - 2, 0), min(s + 3, len(edges))):
            if lo[k] - 1e-4 <= z <= hi[k] + 1e-4:
                t0, y0, t1, y1 = edges[k]
                out[n] = y0 if t1 == t0 else y0 + (z - t0) / (t1 - t0) * (y1 - y0)
                break
    return out


def measure(tris, kinds):
    """Yield (gap metres, x, z, kind) for every seam vertex, and orphan problems."""
    gaps, problems, notes = [], [], []
    for axis, value in seam_lines():
        edges = seam_edges(tris, kinds, axis, value)
        for (side, kind), own in edges.items():
            other = edges.get((1 - side, kind))
            t = np.unique(np.round(np.concatenate((own[:, 0], own[:, 2])), 4))
            y = heights_on(own, t)
            h = heights_on(other, t) if other is not None else np.full(len(t), np.nan)
            for ti, yi, hi in zip(t, y, h):
                x, z = (value, ti) if axis == 0 else (ti, value)
                if not np.isnan(hi):
                    gaps.append((abs(hi - yi), x, z, kind))
                    continue
                across = [(k, heights_on(e, np.array([ti]))[0]) for (s, k), e in edges.items() if s != side]
                across = [(k, a) for k, a in across if not np.isnan(a)]
                if across:
                    k, a = across[0]
                    notes.append(f'{NAMES[kind]} meets {NAMES[k]} at ({x:.3f}, {z:.3f}), step {abs(a - yi) * 1000:.0f} mm')
                else:
                    problems.append(f'{NAMES[kind]} vertex at ({x:.3f}, {z:.3f}) has no ground across the seam')
    return gaps, problems, notes


def check(path):
    tris, kinds = read_ground(path)
    gaps, problems, notes = measure(tris, kinds)
    gaps.sort(key=lambda g: -g[0])
    worst = gaps[0] if gaps else (0., None, None, None)
    over = [g for g in gaps if g[0] >= LIMIT]
    print(f'{len(seam_lines())} tile lines, {len(gaps)} seam vertices checked, '
          f'largest gap {worst[0] * 1000:.3f} mm' + (f' at ({worst[1]:.1f}, {worst[2]:.1f}) {NAMES[worst[3]]}' if worst[1] is not None else ''))
    for g, x, z, k in over[:20]:
        print(f'FAIL  gap {g * 1000:.1f} mm at ({x:.1f}, {z:.1f}) {NAMES[k]}')
    if len(over) > 20:
        print(f'FAIL  ... {len(over) - 20} more gaps of 1 mm or more')
    for p in problems[:20]:
        print('FAIL ', p)
    if len(problems) > 20:
        print(f'FAIL  ... {len(problems) - 20} more vertices without a partner')
    for n in notes:
        print('NOTE ', n)
    ok = not over and not problems
    print('PASS  ground seams' if ok else f'{len(over)} gap(s), {len(problems)} orphan vertex(es)')
    return ok


if __name__ == '__main__':
    sys.exit(0 if check(sys.argv[1] if len(sys.argv) > 1 else RES / 'Ground.bytes') else 1)
