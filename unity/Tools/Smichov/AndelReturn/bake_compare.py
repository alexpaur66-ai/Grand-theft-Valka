"""Compare two street bakes (Street.bytes PD01, Ground.bytes PG01) made in scratch copies.

  python3 -B bake_compare.py BASE_RESOURCES INSTALLED_RESOURCES [--tiles contract.json]

BASE/INSTALLED are the Resources folders the two `street.py` runs wrote to
(scratch copies of the repository, one without and one with install.py).
Prints which Street batches changed, were added or removed, how many Ground
triangles changed, and the open (single-use) edges and the largest vertical
step between coincident open-edge vertices inside the return's street tiles.
"""
import argparse
import gzip
import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

CURB = .14   # surfaces.CURB


def read_pd01(path):
    raw = gzip.decompress(Path(path).read_bytes())
    magic, n = struct.unpack_from('<4sI', raw)
    assert magic == b'PD01'
    head = json.loads(raw[8:8 + n])['batches']
    off, out = 8 + n, {}
    for b in head:
        size = b['nv'] * 24 + (b['nv'] * 8 if b['hasUV'] else 0) + (b['nv'] * 4 if b['hasColor'] else 0) + b['ni'] * 4
        key = b['name']
        while key in out:
            key += "'"
        nv, o = b['nv'], off
        cols = [np.frombuffer(raw, '<f4', nv * 3, o).reshape(nv, 3), np.frombuffer(raw, '<f4', nv * 3, o + nv * 12).reshape(nv, 3)]
        o += nv * 24
        if b['hasUV']:
            cols.append(np.frombuffer(raw, '<f4', nv * 2, o).reshape(nv, 2))
            o += nv * 8
        if b['hasColor']:
            cols.append(np.frombuffer(raw, 'u1', nv * 4, o).reshape(nv, 4).astype('<f4'))
            o += nv * 4
        idx = np.frombuffer(raw, '<u4', b['ni'], o).reshape(-1, 3)
        tri = np.hstack(cols)[idx]                        # (n, 3, k)
        # Same triangles in any order and any starting corner give the same 'set' digest.
        rows = []
        for t in tri.tolist():
            i = t.index(min(t))
            rows.append(t[i:] + t[:i])
        rows.sort()
        flat = np.asarray(rows, '<f8')
        meta = {k: v for k, v in b.items() if k not in ('nv', 'ni')}
        out[key] = (hashlib.sha256(json.dumps(b, sort_keys=True).encode() + raw[off:off + size]).hexdigest(),
                    hashlib.sha256(json.dumps(meta, sort_keys=True).encode() + flat.tobytes()).hexdigest())
        off += size
    return out


def read_pg01(path):
    raw = gzip.decompress(Path(path).read_bytes())
    magic, groups, walls = struct.unpack_from('<4sII', raw)
    assert magic == b'PG01'
    off, out = 12, []
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', raw, off)
        off += 5
        tri = np.frombuffer(raw, '<f4', n * 9, off).reshape(n, 3, 3)
        off += n * 36
        out.append((kind, tri))
    return out, raw[off:]


def seams(groups, boxes, outer):
    tri = np.concatenate([t for _, t in groups])
    xz = tri[:, :, [0, 2]].mean(axis=1)
    keep = np.zeros(len(tri), bool)
    for x0, z0, x1, z1 in boxes:
        keep |= (xz[:, 0] >= x0 - 1) & (xz[:, 0] <= x1 + 1) & (xz[:, 1] >= z0 - 1) & (xz[:, 1] <= z1 + 1)
    tri = tri[keep]
    q = np.round(tri.astype(float) * 1000).astype(np.int64)
    e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 0]]])
    e = np.sort(e.view([('x', '<i8'), ('y', '<i8'), ('z', '<i8')]).reshape(-1, 2), axis=1)
    keys, count = np.unique(e, return_counts=True, axis=0)
    open_e = keys[count == 1]
    v = np.array(open_e.tolist()).reshape(-1, 3)
    x0, z0, x1, z1 = [c * 1000 for c in outer]
    inside = ~((v[:, 0] <= x0) | (v[:, 0] >= x1) | (v[:, 2] <= z0) | (v[:, 2] >= z1))
    v = v[inside]
    worst, at, kerb = 0.0, None, 0
    if len(v):
        v = np.unique(v, axis=0)
        order = np.lexsort((v[:, 1], v[:, 2], v[:, 0]))
        v = v[order]
        same = np.all(v[1:, [0, 2]] == v[:-1, [0, 2]], axis=1)
        if same.any():
            d = (v[1:, 1] - v[:-1, 1])[same] / 1000
            at_kerb = np.abs(d - CURB) <= .002       # road edge under a raised footway: the kerb rise
            kerb = int(at_kerb.sum())
            d = np.where(at_kerb, 0, d)
            i = int(np.argmax(d))
            worst, at = float(d[i]), (v[1:][same][i, [0, 2]] / 1000).tolist()
    return {'triangles': int(len(tri)), 'open_edges': int(len(open_e)), 'kerb_steps': kerb,
            'worst_vertical_step_m_excluding_kerb': round(worst, 4), 'at_xz': at}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('base')
    ap.add_argument('installed')
    ap.add_argument('--tiles', default=str(Path(__file__).with_name('contract.json')))
    a = ap.parse_args()
    c = json.loads(Path(a.tiles).read_text(encoding='utf-8'))
    outer = c['bake_envelope']['outer']
    boxes = [(x, z, min(x + 192, outer[2]), min(z + 192, outer[3])) for x, z in c['street_tiles']]
    sb, si = read_pd01(Path(a.base) / 'Street.bytes'), read_pd01(Path(a.installed) / 'Street.bytes')
    gb, wb = read_pg01(Path(a.base) / 'Ground.bytes')
    gi, wi = read_pg01(Path(a.installed) / 'Ground.bytes')
    hb = {hashlib.sha256(t.tobytes()).hexdigest() for _, t in gb}
    hi = {hashlib.sha256(t.tobytes()).hexdigest() for _, t in gi}
    r = {
        'street_batches': [len(sb), len(si)],
        'street_reordered_only': sorted(k for k in sb if k in si and sb[k][0] != si[k][0] and sb[k][1] == si[k][1]),
        'street_changed': sorted(k for k in sb if k in si and sb[k][1] != si[k][1]),
        'street_added': sorted(k for k in si if k not in sb),
        'street_removed': sorted(k for k in sb if k not in si),
        'ground_groups': [len(gb), len(gi)],
        'ground_groups_unchanged': len(hb & hi),
        'ground_triangles': [int(sum(len(t) for _, t in gb)), int(sum(len(t) for _, t in gi))],
        'ground_obstacles_identical': wb == wi,
        'seams_base': seams(gb, boxes, outer),
        'seams_installed': seams(gi, boxes, outer),
    }
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
