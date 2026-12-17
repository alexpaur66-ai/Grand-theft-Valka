"""Read-only access to the baked game ground (PG01) for the hill garage study.

Heights use the same barycentric rule as DistrictGround.Sample, on the same
10 m grid, so a height reported here is the height a wheel stands on.
"""
from __future__ import annotations

import gzip
import struct
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
GROUND = UNITY/'Assets/PragueDrive/Resources/Smichov/Ground.bytes'
KINDS = ('asphalt', 'cobble', 'sidewalk', 'grass', 'gravel')
CELL = 10.0


class Ground:
    def __init__(self, path=GROUND):
        data = gzip.decompress(Path(path).read_bytes())
        magic, groups, count = struct.unpack_from('<4sII', data)
        if magic != b'PG01':
            raise ValueError('Expected PG01 ground')
        offset, tris, kinds = 12, [], []
        for _ in range(groups):
            kind, n = struct.unpack_from('<BI', data, offset)
            offset += 5
            tris.append(np.frombuffer(data, '<f4', n*9, offset).reshape(n, 3, 3).astype(float))
            kinds.append(np.full(n, kind, np.int8))
            offset += 36*n
        self.obstacles = np.frombuffer(data, '<f4', 5*count, offset).reshape(-1, 5).astype(float)
        if offset + 20*count != len(data):
            raise ValueError('Unexpected ground data')
        t = np.concatenate(tris)
        k = np.concatenate(kinds)
        a = t[:, 1]-t[:, 0]
        b = t[:, 2]-t[:, 0]
        area = a[:, 0]*b[:, 2]-a[:, 2]*b[:, 0]
        keep = np.abs(area) >= 1e-8
        self.t, self.kind, self.a, self.b, self.area = t[keep], k[keep], a[keep], b[keep], area[keep]
        self.grid = defaultdict(list)
        lo = np.floor(self.t[:, :, [0, 2]].min(1)/CELL).astype(int)
        hi = np.floor(self.t[:, :, [0, 2]].max(1)/CELL).astype(int)
        for i, (l, h) in enumerate(zip(lo, hi)):
            for x in range(l[0], h[0]+1):
                for z in range(l[1], h[1]+1):
                    self.grid[x, z].append(i)
        self.grid = {key: np.asarray(v) for key, v in self.grid.items()}

    def sample(self, x, z):
        """(height, kind name) as DistrictGround.Sample; outside the bake: (0, grass)."""
        cell = self.grid.get((int(np.floor(x/CELL)), int(np.floor(z/CELL))))
        if cell is None:
            return 0.0, 'grass'
        dx = x-self.t[cell, 0, 0]
        dz = z-self.t[cell, 0, 2]
        a, b, area = self.a[cell], self.b[cell], self.area[cell]
        u = (dx*b[:, 2]-dz*b[:, 0])/area
        v = (dz*a[:, 0]-dx*a[:, 2])/area
        edge = np.minimum(1-u-v, np.minimum(u, v))
        # DistrictGround returns the first face inside (edge >= -2e-5) in grid order, else the closest.
        inside = np.nonzero(edge >= -.00002)[0]
        j = inside[0] if len(inside) else int(np.argmax(edge))
        i = cell[j]
        return float(self.t[i, 0, 1]+a[j, 1]*u[j]+b[j, 1]*v[j]), KINDS[self.kind[i]]

    def near_obstacles(self, x, z, radius):
        o = self.obstacles
        reach = np.hypot(o[:, 2], o[:, 3])+radius
        return o[np.hypot(o[:, 0]-x, o[:, 1]-z) <= reach]


def box_corners(x, z, hw, hl, yaw):
    """Corners of a DriveObstacle-style box; yaw is clockwise from +Z, width along local X."""
    r = np.radians(yaw)
    s, c = np.sin(r), np.cos(r)
    pts = []
    for lx, lz in ((-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)):
        pts.append((x+lx*c+lz*s, z-lx*s+lz*c))
    return np.asarray(pts)
