"""Read-only PD01 reader (gzip or raw) keeping UVs and colours.

The crowd stores skinning in the mesh: the integer part of each UV is a joint
index and the colour alpha is the second joint's weight (StreetCrowd.cs
ReadClothing). This reader returns those arrays unchanged.
"""
import gzip
import json
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
RES = ROOT / 'unity/Assets/PragueDrive/Resources'


def read(path):
    data = Path(path).read_bytes()
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
    if data[:4] != b'PD01':
        raise ValueError('Expected a PD01 pack: %s' % path)
    size = struct.unpack_from('<I', data, 4)[0]
    manifest = json.loads(data[8:8 + size])
    offset, out = 8 + size, []
    for b in manifest['batches']:
        nv, ni = b['nv'], b['ni']
        P = np.frombuffer(data, '<f4', 3 * nv, offset).reshape(-1, 3).astype(float)
        N = np.frombuffer(data, '<f4', 3 * nv, offset + 12 * nv).reshape(-1, 3).astype(float)
        offset += 24 * nv
        UV = C = None
        if b.get('hasUV'):
            UV = np.frombuffer(data, '<f4', 2 * nv, offset).reshape(-1, 2).astype(float)
            offset += 8 * nv
        if b.get('hasColor'):
            C = np.frombuffer(data, 'u1', 4 * nv, offset).reshape(-1, 4).copy()
            offset += 4 * nv
        I = np.frombuffer(data, '<u4', ni, offset).reshape(-1, 3).astype(np.int64)
        offset += 4 * ni
        out.append(dict(info=b, P=P, N=N, UV=UV, C=C, I=I))
    if offset != len(data):
        raise ValueError('Trailing pack data in %s' % path)
    return out
