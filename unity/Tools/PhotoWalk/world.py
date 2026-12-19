"""Read the baked Smíchov world for the photo-walk checks.

Only the files the player loads are read: the PD01 mesh packs that
PragueGame.cs loads into the street, and the PG01 ground that the walker
stands on (Walking/WalkModel.cs). Nothing is written. Metres, +X east,
+Y up, +Z north.
"""
import gzip
import json
import math
import struct
from pathlib import Path

import numpy as np

UNITY = Path(__file__).resolve().parents[2]
RES = UNITY / 'Assets' / 'PragueDrive' / 'Resources'

# The static packs in the order PragueGame.cs loads them (cases 2-8).
PACKS = ('Smichov/Street', 'Smichov/Details', 'Smichov/Tactile', 'Architecture/Andel',
         'Smichov/Houses', 'Smichov/Domovy', 'Smichov/DomovyEdge', 'Smichov/DomovyLife', 'Smichov/RadlickaEdge',
         'Smichov/SouthCourt',
         'Architecture/Distance', 'Architecture/FarBand', 'Smichov/Fixtures', 'Smichov/Gardens', 'Smichov/Konvarce',
         'Smichov/GardenWindow', 'Smichov/SouthGardens', 'Smichov/Terminal', 'Smichov/Foliage', 'Smichov/Bank', 'Fleet/Parked')

# Alpha-cut leaf cards. A ray through them may or may not reach the
# target, so they are counted separately from solid occluders.
SOFT_TEXTURES = ('Smichov/LeafCanopy',)

# Walking/WalkModel.cs: EyeHeight and the pitch clamp. On foot the street
# camera uses Quaternion.Euler(walk.Pitch, walk.Yaw, 0) at a 67° vertical FOV.
EYE_HEIGHT = 1.65
WALK_PITCH_LIMIT = 82.0
WALK_VFOV = 67.0
# Photo/PhotoCamera.cs: 24 mm sensor height, 18-135 mm lens.
SENSOR_HEIGHT = 24.0
MIN_FOCAL, MAX_FOCAL = 18.0, 135.0
# Runtime/PragueGame.cs camera far clip for the street (RIDGE.md: 780 m).
FAR_CLIP = 780.0

# Light presets: Quaternion.Euler(pitch, yaw, 0) of the directional light,
# from PragueGame.cs (afternoon) and Atmosphere/PragueAtmosphere.cs.
LIGHTS = {
    'afternoon': (31.0, 55.0),
    'overcast': (53.0, 63.0),
    'blue_hour': (18.0, 89.0),
    'night': (32.0, -122.0),
}


def focal_for(vfov):
    """Lens in mm that gives this vertical FOV (inverse of FieldOfViewFor)."""
    return SENSOR_HEIGHT * .5 / math.tan(math.radians(vfov) * .5)


def vfov_for(focal):
    return 2 * math.degrees(math.atan(SENSOR_HEIGHT * .5 / focal))


def forward(yaw, pitch):
    """Unity forward of Quaternion.Euler(pitch, yaw, 0): yaw clockwise from
    +Z (north) seen from above, positive pitch looks DOWN."""
    y, p = math.radians(yaw), math.radians(pitch)
    return np.array([math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p)])


def yaw_pitch(eye, target):
    d = np.asarray(target, float) - np.asarray(eye, float)
    yaw = math.degrees(math.atan2(d[0], d[2])) % 360
    pitch = -math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
    return yaw, pitch


def light_towards_source(look):
    """Unit vector from the scene toward the sun or moon of a preset."""
    pitch, yaw = LIGHTS[look]
    return -forward(yaw, pitch)


def read_pack(path):
    data = gzip.decompress(Path(path).read_bytes())
    magic, length = struct.unpack_from('<4sI', data)
    if magic != b'PD01':
        raise ValueError(f'{path} is not PD01')
    offset = 8 + length
    out = []
    for item in json.loads(data[8:offset])['batches']:
        nv, ni = item['nv'], item['ni']
        p = np.frombuffer(data, '<f4', nv * 3, offset).reshape(-1, 3); offset += nv * 12
        n = np.frombuffer(data, '<f4', nv * 3, offset).reshape(-1, 3); offset += nv * 12
        if item['hasUV']:
            offset += nv * 8
        if item['hasColor']:
            offset += nv * 4
        idx = np.frombuffer(data, '<u4', ni, offset).reshape(-1, 3); offset += ni * 4
        out.append(dict(name=item['name'], texture=item.get('texture') or '', positions=p, normals=n,
                        indices=idx, double_sided=bool(item.get('doubleSided'))))
    if offset != len(data):
        raise ValueError(f'Trailing data in {path}')
    return out


class World:
    """All static triangles with a uniform XZ grid for segment queries."""

    CELL = 8.0

    def __init__(self, packs=PACKS, res=RES):
        tris, soft, label, names, normals, double = [], [], [], [], [], []
        for pack in packs:
            for batch in read_pack(res / (pack + '.bytes')):
                t = batch['positions'][batch['indices']].astype(np.float64)
                tris.append(t)
                normals.append(batch['normals'][batch['indices']].astype(np.float64).sum(1))
                double.append(np.full(len(t), batch['double_sided']))
                soft.append(np.full(len(t), batch['texture'] in SOFT_TEXTURES))
                label.append(np.full(len(t), len(names), np.int32))
                names.append(f'{pack}:{batch["name"]}')
        self.tri = np.concatenate(tris)
        self.soft = np.concatenate(soft)
        self.label = np.concatenate(label)
        self.names = names
        n = np.concatenate(normals)
        self.normal = n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]  # authored shading normal
        self.double_sided = np.concatenate(double)
        self.centroid = self.tri.mean(1)
        self.extent = np.linalg.norm(self.tri - self.centroid[:, None, :], axis=2).max(1)
        self.v0 = self.tri[:, 0]
        self.e1 = self.tri[:, 1] - self.v0
        self.e2 = self.tri[:, 2] - self.v0
        lo = self.tri[:, :, [0, 2]].min(1)
        hi = self.tri[:, :, [0, 2]].max(1)
        c0 = np.floor(lo / self.CELL).astype(np.int64)
        c1 = np.floor(hi / self.CELL).astype(np.int64)
        cells = {}
        big = []
        for i in np.flatnonzero(np.any(c1 - c0 > 6, 1)):
            big.append(i)  # far terrain sheets: always tested
        small = np.flatnonzero(~np.any(c1 - c0 > 6, 1))
        for dx in range(7):
            for dz in range(7):
                m = (c0[small, 0] + dx <= c1[small, 0]) & (c0[small, 1] + dz <= c1[small, 1])
                ids = small[m]
                keys = (c0[ids, 0] + dx) * 1000003 + (c0[ids, 1] + dz)
                order = np.argsort(keys, kind='stable')
                keys, ids = keys[order], ids[order]
                split = np.flatnonzero(np.diff(keys)) + 1
                for k, group in zip(keys[np.r_[0, split]] if len(keys) else [], np.split(ids, split)):
                    cells.setdefault(int(k), []).append(group)
        self.cells = {k: np.concatenate(v) for k, v in cells.items()}
        self.big = np.array(big, np.int64)

    def near_segment(self, a, b, pad=1.0):
        """Triangles whose grid cells lie along segment a-b in plan view."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        length = math.hypot(b[0] - a[0], b[2] - a[2])
        n = max(2, int(length / (self.CELL * .5)) + 2)
        keys = set()
        r = int(math.ceil(pad / self.CELL))
        for t in np.linspace(0, 1, n):
            x = a[0] + (b[0] - a[0]) * t
            z = a[2] + (b[2] - a[2]) * t
            cx, cz = math.floor(x / self.CELL), math.floor(z / self.CELL)
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    keys.add((cx + dx) * 1000003 + (cz + dz))
        parts = [self.cells[k] for k in keys if k in self.cells]
        parts.append(self.big)
        return np.unique(np.concatenate(parts)) if parts else np.zeros(0, np.int64)

    def in_fan(self, origin, ends, ids):
        """Keep triangles that can touch a ray from origin to any end:
        inside the cone around the rays and no farther than the longest."""
        o = np.asarray(origin, float)
        d = np.atleast_2d(ends) - o
        length = np.linalg.norm(d, axis=1)
        unit = d / length[:, None]
        axis = unit.mean(0)
        axis /= np.linalg.norm(axis)
        half = math.acos(min(1., float(np.min(unit @ axis))))
        c = self.centroid[ids] - o
        dist = np.linalg.norm(c, axis=1)
        r = self.extent[ids]
        near = dist <= r + 1e-6
        ang = np.arccos(np.clip((c @ axis) / np.maximum(dist, 1e-9), -1, 1))
        spread = np.arcsin(np.clip(r / np.maximum(dist, 1e-9), 0, 1))
        keep = near | ((ang <= half + spread + 1e-3) & (dist - r <= length.max()))
        return ids[keep]

    def first_hit(self, origin, ends, ids):
        """For each ray origin->end: parametric t of the nearest hit in
        (1e-4, 1 - 1e-4) among triangles ids, its index, and whether any
        soft (leaf) triangle was crossed before the first solid one."""
        o = np.asarray(origin, float)
        ends = np.atleast_2d(np.asarray(ends, float))
        d = ends - o
        best = np.full(len(d), np.inf)
        which = np.full(len(d), -1, np.int64)
        soft_t = np.full(len(d), np.inf)
        ids = self.in_fan(o, ends, ids)
        step = max(256, 4000000 // max(1, len(d)))
        for s in range(0, len(ids), step):
            chunk = ids[s:s + step]
            v0, e1, e2 = self.v0[chunk], self.e1[chunk], self.e2[chunk]
            p = np.cross(d[:, None, :], e2[None])
            det = np.einsum('rtk,tk->rt', p, e1)
            ok = np.abs(det) > 1e-12
            inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
            tv = o[None, None, :] - v0[None]
            u = np.einsum('rtk,rtk->rt', tv, p) * inv
            q = np.cross(tv, e1[None])
            v = np.einsum('rk,rtk->rt', d, q) * inv
            t = np.einsum('tk,rtk->rt', e2, q) * inv
            hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4) & (t < 1 - 1e-4)
            tt = np.where(hit, t, np.inf)
            softmask = self.soft[chunk][None, :]
            hard = np.where(softmask, np.inf, tt)
            k = np.argmin(hard, 1)
            m = hard[np.arange(len(d)), k]
            better = m < best
            best[better] = m[better]
            which[better] = chunk[k[better]]
            soft_t = np.minimum(soft_t, np.where(softmask, tt, np.inf).min(1))
        return best, which, soft_t < best


class Ground:
    """PG01 walking surface, sampled like DistrictGround.Sample."""

    CELL = 10.0

    def __init__(self, path=RES / 'Smichov' / 'Ground.bytes'):
        data = gzip.decompress(Path(path).read_bytes())
        magic, groups, count = struct.unpack_from('<Iii', data)
        if magic != 0x31304750:
            raise ValueError('Expected PG01 ground')
        off = 12
        tris, kinds = [], []
        for _ in range(groups):
            kind, n = struct.unpack_from('<Bi', data, off); off += 5
            t = np.frombuffer(data, '<f4', n * 9, off).reshape(n, 3, 3).astype(np.float64); off += n * 36
            tris.append(t); kinds.append(np.full(n, kind, np.int8))
        self.tri = np.concatenate(tris)
        self.kind = np.concatenate(kinds)
        self.obstacles = np.frombuffer(data, '<f4', count * 5, off).reshape(count, 5).astype(np.float64)
        off += count * 20
        if off != len(data):
            raise ValueError('Unexpected ground data')
        t = self.tri
        self.ax, self.az = t[:, 1, 0] - t[:, 0, 0], t[:, 1, 2] - t[:, 0, 2]
        self.bx, self.bz = t[:, 2, 0] - t[:, 0, 0], t[:, 2, 2] - t[:, 0, 2]
        self.area = self.ax * self.bz - self.az * self.bx
        keep = np.abs(self.area) >= 1e-8
        lo = np.floor(t[:, :, [0, 2]].min(1) / self.CELL).astype(int)
        hi = np.floor(t[:, :, [0, 2]].max(1) / self.CELL).astype(int)
        self.grid = {}
        for i in np.flatnonzero(keep):
            for x in range(lo[i, 0], hi[i, 0] + 1):
                for z in range(lo[i, 1], hi[i, 1] + 1):
                    self.grid.setdefault((x, z), []).append(i)

    def sample(self, x, z):
        """(height, surface kind) or (None, None) off the baked ground."""
        cell = self.grid.get((math.floor(x / self.CELL), math.floor(z / self.CELL)))
        if not cell:
            return None, None
        best, result = -math.inf, (None, None)
        for i in cell:
            t = self.tri[i]
            dx, dz = x - t[0, 0], z - t[0, 2]
            u = (dx * self.bz[i] - dz * self.bx[i]) / self.area[i]
            v = (dz * self.ax[i] - dx * self.az[i]) / self.area[i]
            edge = min(1 - u - v, u, v)
            if edge < best:
                continue
            y = t[0, 1] + (t[1, 1] - t[0, 1]) * u + (t[2, 1] - t[0, 1]) * v
            result = (float(y), int(self.kind[i]))
            if edge >= -.00002:
                return result
            best = edge
        return result

    def blocked(self, x, z, half=.28):
        """True if a walker's 0.56 m box at x, z overlaps a PG01 obstacle."""
        o = self.obstacles
        dx, dz = x - o[:, 0], z - o[:, 1]
        yaw = np.radians(o[:, 4])
        c, s = np.abs(np.cos(yaw)), np.abs(np.sin(yaw))
        cc, ss = np.cos(yaw), np.sin(yaw)
        return bool(np.any((np.abs(dx) < half + c * o[:, 2] + s * o[:, 3]) &
                           (np.abs(dz) < half + s * o[:, 2] + c * o[:, 3]) &
                           (np.abs(dx * cc - dz * ss) < o[:, 2] + (c + s) * half) &
                           (np.abs(dx * ss + dz * cc) < o[:, 3] + (c + s) * half)))
