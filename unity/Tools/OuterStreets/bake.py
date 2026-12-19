"""Bake outer-streets.json into Architecture/Outer.bytes.

Scenery only, outside surfaces.OUTER: the pack adds no collisions, paths or
drivable ground and never overlaps the Ground tiles of Smichov/Street.bytes.
Street, pavement, path and square surfaces are cut along the triangles of the
outer terrain that Distance.bytes draws and laid a few centimetres above it.
Trees are low-detail: a three-sided trunk and six leafy cards.
Read README.md for sources, estimates and limits.

python3 -I unity/Tools/OuterStreets/bake.py [--check]
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(TOOLS / 'Architecture' / 'FarBand'), str(TOOLS / 'Architecture')]
from build import read_pack, terrain  # noqa: E402  FarBand: PD01 reader and the outer terrain
from distance import ART, validate  # noqa: E402
from geometry import write_pack  # noqa: E402

SOURCE = HERE / 'outer-streets.json'
PACK = ART / 'Outer.bytes'
CELL = 512.0           # batch cells, metres: few draw calls, still culled by quarter
CUT = 96.0             # surfaces are cut into squares this wide before draping
CAP = 60000            # vertices per batch, below the 16-bit index limit validate() enforces
TRIANGLE_BUDGET = 260_000
SIMPLIFY = .05

# Surfaces in drawing order. Lift above the terrain plane keeps them clear of
# depth fighting at 150–780 m; pavements sit a little higher, like a kerb.
SURFACES = {
    'asphalt': dict(texture='Smichov/Asphalt', scale=.2128, lift=.10, smoothness=.22,
                    rgb=(226, 226, 227), spread=13),
    'pavement': dict(texture='Smichov/Mosaic', scale=.3509, lift=.16, smoothness=.13,
                     rgb=(210, 207, 203), spread=11),
    'path': dict(texture='Smichov/Footway', scale=.3509, lift=.08, smoothness=.13,
                 rgb=(208, 205, 201), spread=9),
}
# Tree sizes are design estimates: the city register has no height or crown.
STREET_TREE = (7.5, 14.0)       # height range, metres, for register and OSM trees
WOOD_TREE = (9.0, 18.0)         # height range for the scatter inside mapped woods
CROWN = (.27, .36)              # crown radius as a share of height
CARDS = 6


def polygon(record):
    return sh.Polygon(np.reshape(record['outline'], (-1, 2)), [np.reshape(h, (-1, 2)) for h in record['holes']])


def areas(data):
    zone = sh.union_all([polygon(p) for p in data['zone']])
    busy = sh.union_all([polygon(p) for p in data['occupied']]) if data['occupied'] else sh.Polygon()
    return zone, busy


def surfaces(data):
    """Plan polygons for asphalt, pavement and paths, each clipped to the zone."""
    zone, busy = areas(data)
    road, side, path = [], [], []
    for r in data['roads']:
        line = sh.LineString(np.reshape(r['xz'], (-1, 2)))
        if r['kind'] == 'path':
            path.append(line.buffer(r['width'] / 2, quad_segs=3))
            continue
        road.append(line.buffer(r['width'] / 2, quad_segs=3))
        if r['pavement'] > 0:
            side.append(line.buffer(r['width'] / 2 + r['pavement'], quad_segs=3))
    path += [polygon(s) for s in data['squares']]
    road = sh.union_all(road, grid_size=.01)
    side = sh.union_all(side, grid_size=.01).difference(road)
    path = sh.union_all(path, grid_size=.01).difference(road).difference(side)
    free = zone.difference(busy)
    result = {}
    for name, shape in (('asphalt', road), ('pavement', side), ('path', path)):
        shape = sh.set_precision(shape.intersection(free).simplify(SIMPLIFY), .01)
        result[name] = sh.make_valid(shape)
    return result


class Batches:
    def __init__(self):
        self.items = defaultdict(list)

    def get(self, kind, x, z, info):
        key = (kind, math.floor(x / CELL), math.floor(z / CELL))
        found = self.items[key]
        if not found or len(found[-1]['positions']) > CAP:
            i, j = key[1], key[2]
            name = f'Outer {kind} {i} {j}' + (f' · {len(found) + 1}' if found else '')
            found.append(dict(info, name=name, part='static', positions=[], normals=[], uvs=[], colors=[],
                              indices=[]))
        return found[-1]

    def meshes(self):
        out = []
        for key in sorted(self.items, key=lambda k: (list(SURFACES) + ['trunks', 'crowns']).index(k[0]) * 1e6
                          + (k[1] + 100) * 1e3 + k[2] + 100):
            for mesh in self.items[key]:
                if mesh['indices']:
                    out.append(mesh)
        return out


def shade(rgb, value):
    return tuple(min(255, max(0, round(c * value))) for c in rgb) + (255,)


def drape(batches, ground, kind, shape):
    """Cut a surface along the terrain triangles and lay it on their planes."""
    style = SURFACES[kind]
    info = dict(texture=style['texture'], mode='solid', smoothness=style['smoothness'], metallic=0.,
                doubleSided=False)
    tri = ground.tri
    flat = ground.xy
    if shape.is_empty:
        return
    x0, z0, x1, z1 = shape.bounds
    cells = [sh.box(i * CUT, j * CUT, (i + 1) * CUT, (j + 1) * CUT)
             for i in range(math.floor(x0 / CUT), math.ceil(x1 / CUT))
             for j in range(math.floor(z0 / CUT), math.ceil(z1 / CUT))]
    sh.prepare(shape)
    parts = [p for cell in cells if shape.intersects(cell)
             for p in sh.get_parts(sh.intersection(shape, cell, grid_size=.001))]
    for poly in parts:
        if poly.geom_type != 'Polygon' or poly.area < .05:
            continue
        choices = ground.search.query(poly, predicate='intersects')
        if not len(choices):
            raise ValueError(f'No terrain under the {kind} at {poly.representative_point()}')
        pieces = sh.intersection(flat[choices], poly, grid_size=.001)
        covered = sh.area(pieces).sum()
        if abs(covered - poly.area) > max(.01, .002 * poly.length):
            raise ValueError(f'Incomplete terrain under the {kind} at {poly.representative_point()}')
        for t, piece in zip(choices, pieces):
            a, b, c = tri[t]
            normal = np.cross(c - a, b - a)
            if normal[1] < 0:
                normal = -normal
            normal = normal / np.linalg.norm(normal)
            for part in sh.get_parts(piece):
                if part.geom_type != 'Polygon' or part.area < 1e-3:
                    continue
                centre = part.representative_point()
                mesh = batches.get(kind, centre.x, centre.y, info)
                rng = random.Random(f'{kind} {round(centre.x)} {round(centre.y)}')
                tint = shade(style['rgb'], 1 - style['spread'] / 255 * rng.random())
                shared = {}
                for small in sh.get_parts(sh.constrained_delaunay_triangles(part)):
                    if abs(sh.area(small)) < 1e-4:
                        continue
                    corners = []
                    for x, z in np.asarray(small.exterior.coords)[:3]:
                        key = (round(x, 3), round(z, 3))
                        if key not in shared:
                            shared[key] = len(mesh['positions'])
                            y = a[1] - (normal[0] * (x - a[0]) + normal[2] * (z - a[2])) / normal[1] + style['lift']
                            mesh['positions'].append((x, y, z))
                            mesh['normals'].append(tuple(normal))
                            mesh['uvs'].append((x * style['scale'], z * style['scale']))
                            mesh['colors'].append(tint)
                        corners.append(shared[key])
                    face(mesh, *corners)


def face(mesh, i, j, k):
    """Add a triangle wound as distance.validate expects: its right-handed
    cross product agrees with the vertex normals."""
    p = np.asarray([mesh['positions'][v] for v in (i, j, k)], dtype=float)
    n = np.asarray([mesh['normals'][v] for v in (i, j, k)], dtype=float).sum(axis=0)
    if np.cross(p[1] - p[0], p[2] - p[0]) @ n < 0:
        j, k = k, j
    mesh['indices'].extend((i, j, k))


def height_at(ground, x, z):
    point = sh.Point(x, z)
    for t in ground.search.query(point, predicate='intersects'):
        a, b, c = ground.tri[t]
        normal = np.cross(c - a, b - a)
        return float(a[1] - (normal[0] * (x - a[0]) + normal[2] * (z - a[2])) / normal[1])
    raise ValueError(f'No terrain under the tree at {x:.1f}, {z:.1f}')


def tree(batches, ground, record):
    seed = int(hashlib.sha256(f"{record['source']} {record['ref']} {record['x']} {record['z']}".encode())
               .hexdigest()[:12], 16)
    rng = random.Random(seed)
    x, z = record['x'], record['z']
    base = height_at(ground, x, z) - .15
    low, high = WOOD_TREE if record['source'] == 'scatter' else STREET_TREE
    h = rng.uniform(low, high)
    radius = h * rng.uniform(*CROWN)
    stem = h - 1.45 * radius
    girth = .08 + .012 * h

    wood = batches.get('trunks', x, z, dict(texture='Smichov/LeafBark', mode='solid', smoothness=.085,
                                           metallic=0., doubleSided=False))
    bark = shade((214, 210, 204), rng.uniform(.62, .86))
    k = len(wood['positions'])
    turn = rng.uniform(0, math.tau)
    for i in range(3):
        angle = turn + i * math.tau / 3
        out = (math.cos(angle), 0., math.sin(angle))
        for level, r, v in ((base, girth, 0.), (base + stem + .6 * radius, girth * .55, (stem + .6 * radius) / 2.1)):
            wood['positions'].append((x + r * out[0], level, z + r * out[2]))
            wood['normals'].append(out)
            wood['uvs'].append((i / 3, v))
            wood['colors'].append(bark)
    for i in range(3):
        a0, a1 = k + 2 * i, k + 2 * i + 1
        b0, b1 = k + 2 * ((i + 1) % 3), k + 2 * ((i + 1) % 3) + 1
        face(wood, a0, b1, b0)
        face(wood, a0, a1, b1)

    leaves = batches.get('crowns', x, z, dict(texture='Smichov/LeafCanopy', mode='cutout', smoothness=.15,
                                             metallic=0., doubleSided=True))
    pigment = (rng.randint(104, 122), rng.randint(126, 146), rng.randint(112, 134))
    centre = np.array((x, base + stem + radius, z))
    for i in range(CARDS):
        top = i >= CARDS - 2
        angle = turn + (i + rng.uniform(-.2, .2)) * math.tau / (CARDS - 2 if not top else 2) + (.7 if top else 0)
        out = np.array((math.cos(angle), 0., math.sin(angle)))
        side = np.array((-out[2], 0., out[0]))
        lean = .55 if top else .15
        up = np.array((0., 1., 0.))
        rise = (up * (1 - lean) + out * lean)
        rise /= np.linalg.norm(rise)
        anchor = centre + out * radius * (.15 if top else .2) - rise * radius * (.15 if top else .95)
        width = radius * (1.55 if top else 1.75)
        length = radius * (1.4 if top else 1.9)
        facing = np.cross(side, rise)
        facing /= np.linalg.norm(facing)
        if facing @ out < 0:
            facing = -facing
        tile = rng.randrange(16)
        k = len(leaves['positions'])
        for row in (0, 1):
            for col in (0, 1):
                p = anchor + rise * length * row + side * width * (col - .5)
                n = facing * .7 + (p - centre) / max(radius, 1e-6) * .5 + up * .2
                n /= np.linalg.norm(n)
                leaves['positions'].append(tuple(p))
                leaves['normals'].append(tuple(n))
                leaves['uvs'].append(((tile % 4 + .018 + .964 * col) * .25, 1 - (tile // 4 + .982 - .964 * row) * .25))
                leaves['colors'].append(shade(pigment, .8 + .2 * row))
        face(leaves, k, k + 1, k + 3)
        face(leaves, k, k + 3, k + 2)


def build(data, ground):
    batches = Batches()
    for kind, shape in surfaces(data).items():
        drape(batches, ground, kind, shape)
    for record in data['trees']:
        tree(batches, ground, record)
    meshes = []
    for mesh in batches.meshes():
        mesh['positions'] = np.asarray(mesh['positions'], dtype='<f4')
        mesh['normals'] = np.asarray(mesh['normals'], dtype='<f4')
        meshes.append(mesh)
    return meshes


def check_packed(meshes):
    packed = read_pack(PACK)
    keys = ('positions', 'normals', 'uvs', 'colors', 'indices')
    formats = ('<f4', '<f4', '<f4', 'u1', '<u4')
    if [b['name'] for b in packed] != [m['name'] for m in meshes]:
        raise ValueError('Stale Outer.bytes: batch list differs')
    for mesh, batch in zip(meshes, packed):
        for key, dtype in zip(keys, formats):
            if not np.array_equal(np.asarray(mesh[key], dtype=dtype).reshape(batch[key].shape), batch[key]):
                raise ValueError(f'Stale Outer.bytes: {key} in {mesh["name"]}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true', help='compare with Outer.bytes instead of writing it')
    args = cli.parse_args()
    data = json.loads(SOURCE.read_text(encoding='utf-8'))
    meshes = build(data, terrain())
    validate(meshes)
    triangles = sum(len(m['indices']) for m in meshes) // 3
    if triangles > TRIANGLE_BUDGET:
        raise ValueError(f'{triangles:,} triangles exceed the budget of {TRIANGLE_BUDGET:,}')
    if not args.check:
        write_pack(PACK, meshes)
    check_packed(meshes)
    counts = defaultdict(int)
    for m in meshes:
        counts[m['name'].split()[1]] += len(m['indices']) // 3
    print(f"{len(data['roads'])} road lines, {len(data['squares'])} squares, {len(data['trees'])} trees, "
          f'{len(meshes)} batches, {triangles:,} triangles '
          + ', '.join(f'{k} {v:,}' for k, v in counts.items()))


if __name__ == '__main__':
    main()
