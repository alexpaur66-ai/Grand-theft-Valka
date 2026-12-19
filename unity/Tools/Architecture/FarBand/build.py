"""Bake the far-band skyline (far-band.json) into Architecture/FarBand.bytes.

Scenery only: every outline lies outside the playable rectangle, so the pack
adds no collisions, paths or drivable ground. Each measured roof piece is a
prism from below the game terrain up to its Budovy 3D roof plane. Outlines
without a measured roof become one flat prism at the recorded height.
Read README.md for sources and limits.
"""
import argparse
from collections import defaultdict
import gzip
import json
import math
from pathlib import Path
import random
import struct
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from distance import Batch, Ground, PALETTE, COURSE, TILE, WALL, tint, validate  # noqa: E402
from distance_art import ART, REGIONS, SIZE  # noqa: E402
import distance_batches  # noqa: E402
from geometry import write_pack  # noqa: E402

SOURCE = HERE / 'far-band.json'
PACK = ART / 'FarBand.bytes'
TERRAIN = 'Smíchov outer terrain'
FLAT = 0.176          # tan 10°, as HillHeights: flatter roof pieces use the flat roof finish
SLIVER = 0.75         # drop uncovered strips narrower than twice this inside an outline
FOOT = 0.65           # walls start this far below the lowest terrain under the footprint
CLEAR = 2.36          # lowest eave above the highest terrain, as distance.py
STOREY = 3.12
CAP = 54800           # vertices per batch before a new one starts, as distance.py


def read_pack(path):
    raw = gzip.decompress(path.read_bytes())
    header, size = struct.unpack_from('<4sI', raw)
    if header != b'PD01':
        raise ValueError('Expected PD01 in ' + path.name)
    offset, batches = 8 + size, []
    for entry in json.loads(raw[8:8 + size])['batches']:
        def take(dtype, count):
            nonlocal offset
            values = np.frombuffer(raw, dtype, count, offset)
            offset += values.nbytes
            return values
        positions = take('<f4', entry['nv'] * 3).reshape(-1, 3)
        normals = take('<f4', entry['nv'] * 3).reshape(-1, 3)
        uvs = take('<f4', entry['nv'] * 2).reshape(-1, 2) if entry['hasUV'] else None
        colors = take('u1', entry['nv'] * 4).reshape(-1, 4) if entry['hasColor'] else None
        indices = take('<u4', entry['ni']).reshape(-1, 3)
        batches.append(dict(entry, positions=positions, normals=normals, uvs=uvs, colors=colors, indices=indices))
    if offset != len(raw):
        raise ValueError('Trailing bytes in ' + path.name)
    return batches


def terrain():
    """The outer terrain exactly as Distance.bytes draws it."""
    parts = [b['positions'][b['indices']].astype(float) for b in read_pack(ART / 'Distance.bytes')
             if b['name'].startswith(TERRAIN)]
    if not parts:
        raise ValueError('No outer terrain in Distance.bytes')
    return Ground(np.concatenate(parts))


class Piece:
    """One roof piece: plan polygon and the plane y = a x + b z + c above the model base."""

    def __init__(self, plan, plane):
        self.plan = sh.orient_polygons(plan)
        self.plane = np.asarray(plane, dtype=float)
        self.slope = float(np.hypot(*self.plane[:2]))

    @classmethod
    def measured(cls, rings):
        outer, *holes = rings
        points = np.vstack(rings)
        matrix = np.column_stack((points[:, :2], np.ones(len(points))))
        plane = np.linalg.lstsq(matrix, points[:, 2], rcond=None)[0]
        return cls(sh.make_valid(sh.Polygon(outer[:, :2], [h[:, :2] for h in holes])), plane)

    def height(self, x, z):
        return float(self.plane[0] * x + self.plane[1] * z + self.plane[2])


def pieces(record):
    """Measured roof pieces plus any uncovered part of the outline at the eave height."""
    outline = sh.orient_polygons(sh.make_valid(sh.Polygon(
        np.reshape(record['outline'], (-1, 2)), [np.reshape(h, (-1, 2)) for h in record['holes']])))
    flat = (0., 0., record['eave'])
    if not record.get('roof'):
        return outline, [Piece(part, flat) for part in sh.get_parts(outline) if part.geom_type == 'Polygon']
    found, rings = [], []
    for ring in record['roof']:
        if not ring['hole'] and rings:
            found.append(Piece.measured(rings))
            rings = []
        rings.append(np.reshape(ring['xzh'], (-1, 3)))
    found.append(Piece.measured(rings))
    found = [p for p in found if p.plan.geom_type == 'Polygon' and p.plan.area > .05]
    covered = sh.union_all([p.plan for p in found])
    # Keep uncovered parts of the outline wider than a narrow strip. The
    # pieces' own walls close the volume where a strip is dropped.
    rest = outline.difference(covered).buffer(-SLIVER, join_style='mitre').buffer(SLIVER, join_style='mitre')
    rest = rest.intersection(outline).difference(covered)
    found += [Piece(part, flat) for part in sh.get_parts(rest) if part.geom_type == 'Polygon' and part.area > 1]
    return outline, found


class Skyline:
    def __init__(self, ground):
        self.ground = ground
        self.group = defaultdict(list)

    def batch(self, roof, point):
        sector = (math.floor((point.y + 2420) / 520), int(point.x > -22), roof)
        choices = self.group[sector]
        if not choices or len(choices[-1].xyz) > CAP:
            name = ('Far roof' if roof else 'Far block') + f' {sector[0]} {sector[1]} {len(choices)}'
            choices.append(Batch(name, TILE if roof else WALL))
        batch = choices[-1]
        if not roof:
            batch.plot_starts.append((len(batch.index) // 3, point.x, point.y))
        return batch

    @staticmethod
    def quad(batch, a, b, ya0, ya1, yb0, yb1, color, uv):
        """A wall between heights that change linearly from a to b, facing right of a→b."""
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dz)
        if length < .001 or max(ya1 - ya0, yb1 - yb0) < .001:
            return
        i = len(batch.xyz)
        batch.xyz.extend([(a[0], ya0, a[1]), (a[0], ya1, a[1]), (b[0], yb1, b[1]), (b[0], yb0, b[1])])
        batch.n.extend([(dz / length, 0, -dx / length)] * 4)
        batch.uv.extend(uv)
        batch.rgb.extend([(*color, 255)] * 4)
        if ya1 - ya0 < .001:
            batch.index.extend([i, i + 2, i + 3])
        elif yb1 - yb0 < .001:
            batch.index.extend([i, i + 1, i + 2])
        else:
            batch.index.extend([i, i + 1, i + 2, i, i + 2, i + 3])

    @staticmethod
    def plaster(u0):
        start, end = REGIONS['flats']
        start = end - 264 + 32
        end -= 32
        v0, v1 = 1 - (end - 4) / SIZE, 1 - (start + 4) / SIZE
        u1 = u0 + 52 / SIZE
        u0 += 12 / SIZE
        return [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]

    def house(self, record):
        rng = random.Random(record['id'])
        outline, found = pieces(record)
        low, high, grade, _ = self.ground.profile(outline)
        lift = grade + max(0., high + CLEAR - (grade + record['eave']))
        walls = self.batch(False, outline.centroid)
        paint = tuple(bytes.fromhex(rng.choice(PALETTE)))
        modern = outline.area > 1280 or (outline.area > 390 and rng.random() < .32)
        foot = low - FOOT
        toe = grade + .105
        u0 = rng.randrange(8) / 8
        plans = [p.plan for p in found]
        tree = sh.STRtree(plans)

        def neighbour(x, z, own):
            point = sh.Point(x, z)
            for i in tree.query(point, predicate='intersects'):
                if found[i] is not own:
                    return True
            return False

        for piece in found:
            for ring in [piece.plan.exterior, *piece.plan.interiors]:
                points = list(ring.coords)
                for a, b in zip(points, points[1:]):
                    width = math.dist(a, b)
                    if width < .01:
                        continue
                    ya, yb = lift + piece.height(*a), lift + piece.height(*b)
                    if max(ya, yb) <= foot + .05:
                        continue
                    nx, nz = (b[1] - a[1]) / width, -(b[0] - a[0]) / width
                    mid = ((a[0] + b[0]) / 2 + .2 * nx, (a[1] + b[1]) / 2 + .2 * nz)
                    shade = .928 + .066 * (b[1] - a[1]) / width + .016 * rng.random()
                    color = tint(paint, shade)
                    bays = max(1, round(width / 3.25))
                    u1 = u0 + bays / 8
                    if neighbour(*mid, piece):
                        # A step between two roof pieces of one building.
                        self.quad(walls, a, b, foot, ya, foot, yb, tint(color, .97), self.plaster(u0))
                        continue
                    top = min(ya, yb) - .21
                    if top - toe < 2.27:
                        self.quad(walls, a, b, foot, ya, foot, yb, color, self.plaster(u0))
                        u0 = u1
                        continue
                    walls.wall(a, b, foot, toe, 'stone', tint(color, .81), u0, u1)
                    floors = max(1, int(round((top - toe) / STOREY)))
                    h = (top - toe) / floors
                    walls.wall(a, b, toe, toe + h, 'office' if modern else 'entry', color, u0, u1)
                    floor = 1
                    while floor < floors:
                        count = min(1 if modern else 4, floors - floor)
                        walls.wall(a, b, toe + h * floor, toe + h * (floor + count),
                                   'office' if modern else 'flats', color, u0, u1, count)
                        floor += count
                    walls.wall(a, b, top, top + .21, 'eave', tint(paint, 1.05), u0, u1)
                    self.quad(walls, a, b, top + .21, ya, top + .21, yb, color, self.plaster(u0))
                    u0 = u1
            pitched = piece.slope >= FLAT
            roof = self.batch(True, outline.centroid) if pitched else walls
            pigment = tint((236, 214, 195) if pitched else COURSE, rng.uniform(.78, 1.04))
            along = np.array([-piece.plane[1], piece.plane[0]]) / max(piece.slope, 1e-9)
            for tri in sh.get_parts(sh.constrained_delaunay_triangles(piece.plan)):
                a, b, c = list(tri.exterior.coords)[:3]
                if (b[0] - a[0]) * (c[1] - a[1]) > (b[1] - a[1]) * (c[0] - a[0]):
                    b, c = c, b
                vertices = [(v[0], lift + piece.height(*v), v[1]) for v in (a, b, c)]
                if pitched:
                    uv = [((v[0] * along[0] + v[1] * along[1]) / 3.6,
                           -(v[0] * piece.plane[0] + v[1] * piece.plane[1]) / piece.slope / 3.6) for v in (a, b, c)]
                else:
                    uv = [(0, .008), (.4, .005), (.43, .013)]
                roof.triangle(vertices, uv, pigment)

    def build(self, records):
        for record in records:
            self.house(record)
        return [batch.finish() for key in sorted(self.group) for batch in self.group[key]]


def check_packed(meshes):
    """The committed pack must hold exactly the regenerated geometry."""
    packed = read_pack(PACK)
    keys = ('positions', 'normals', 'uvs', 'colors', 'indices')
    formats = ('<f4', '<f4', '<f4', 'u1', '<u4')
    if [b['name'] for b in packed] != [m['name'] for m in meshes]:
        raise ValueError('Stale FarBand.bytes: batch list differs')
    for mesh, batch in zip(meshes, packed):
        for key, dtype in zip(keys, formats):
            if not np.array_equal(np.asarray(mesh[key], dtype=dtype).reshape(batch[key].shape), batch[key]):
                raise ValueError(f'Stale FarBand.bytes: {key} in {mesh["name"]}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true', help='compare with FarBand.bytes instead of writing it')
    args = cli.parse_args()
    records = json.loads(SOURCE.read_text(encoding='utf-8'))['buildings']
    meshes = list(distance_batches.batch(Skyline(terrain()).build(records)))
    validate(meshes)
    if not args.check:
        write_pack(PACK, meshes)
    check_packed(meshes)
    print(f'{len(records)} outlines, {len(meshes)} batches, '
          f'{sum(np.size(m["indices"]) for m in meshes) // 3:,} triangles')


if __name__ == '__main__':
    main()
