"""Bake the Smichov/Domovy layer for the façades and entrances of
Ženské domovy, the block between Radlická, Ostrovského, Stroupežnického and
Za Ženskými domovy.

Render-only. Every façade element hugs a wall that already exists in
Houses.bytes and every ground element lies flush on Ground.bytes. The layer
adds no collision, moves no door and changes no outline or height.

    python3 unity/Tools/Smichov/Domovy/domovy.py           # write Domovy.bytes
    python3 unity/Tools/Smichov/Domovy/domovy.py --check   # rebuild and compare

Footprints: © OpenStreetMap contributors via Protomaps, ODbL 1.0 (data/).
Entrance, bollards and storey counts: © OpenStreetMap contributors, ODbL 1.0
(sources.json). Window spacing, sizes and colours are estimates. See README.md.
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import gzip
import json
import math
from pathlib import Path
import random
import struct
import sys
import tempfile

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from geometry import DATA, RES, write_pack  # noqa: E402
from buildings import Batch, Building, City, DOMOVY, DOMOVY_RENDER, rgb, tile_uv, tint  # noqa: E402

PACK = RES / 'Domovy.bytes'
SOURCES = HERE / 'sources.json'
COMPLEX = DOMOVY      # buildings.json, OSM way 30625501
UPPER = '35184834642831'        # parts.json, OSM way 462553999 (7 levels)

# Depths in metres outside the wall plane. Retained doors and return
# windows in Houses.bytes and the extra storey panes sit at 0.039.
GLASS = .039
PANE = .075
INFILL = .101
HUG = .16                       # deepest wall-hugging element below head height
HEADROOM = 2.5                  # canopies start at least this far above paving
FLUSH = .006                    # ground decals, as Tactile.bytes

# Estimates, not survey values. See README.md.
WINDOW_WIDTH = 1.22
END_WINDOW_WIDTH = 1.0
UPPER_PITCH = 2.1
WINDOW_TILES = tuple(range(20, 28))   # white-framed sashes with curtains (attic only)
# #127 F7: white multi-pane sashes in dark outer frames (R1, R3, P1). These
# three atlas tiles are the light six-pane sashes with a transom; the dark
# tile rim reads as the outer frame. Choice of tile is an inference.
SASH_TILES = (0, 4, 8)
DOOR_TILE = 14                        # glazed door with a dark frame

# #127 F3/F9: on the upper rows a multi-pane window alternates with an opaque
# dark blue panel of about the same width. Faces are indices into the
# buildings.json ring. 17 is the Radlická front (F3, R1). 16 is the west
# wing's north end on Ostrovského, the only wing end that a reference shows
# (F9, R1 and R3). The other three wing ends (0, 6, 18) and the court walls
# keep plain sashes: P1 shows panels on the west wing's court side, but no
# view proves the rhythm there, so it is not extended.
PANELLED = {17: 'alternate', 16: 'paired'}
PANEL_PIER = .2         # inferred plaster pier between a paired window and panel

# #127 F7 colours are approximate, read by eye from photographs whose white
# balance is unknown. The render is the shell's own value from buildings.py.
PLASTER = DOMOVY_RENDER  # cool pale grey-white mineral render
REVEAL = 'b8bdbc'
SILL = 'c1c5c3'
STRING = 'cfd3d1'
SURROUND = 'a7acab'      # cool artificial stone
CANOPY = 'b3b7b5'
STEEL = '8a8f8d'
PANEL = '2e4b70'         # dark blue opaque panel; P1's small tiles are not modelled


# ---------------------------------------------------------------- inputs

def read_pack(path):
    data = gzip.decompress(Path(path).read_bytes())
    magic, length = struct.unpack_from('<4sI', data)
    if magic != b'PD01':
        raise ValueError(f'{path} is not PD01')
    offset = 8 + length
    out = []
    for item in json.loads(data[8:offset])['batches']:
        nv, ni = item['nv'], item['ni']
        p = np.frombuffer(data, '<f4', nv*3, offset).reshape(-1, 3); offset += nv*12
        n = np.frombuffer(data, '<f4', nv*3, offset).reshape(-1, 3); offset += nv*12
        uv = color = None
        if item['hasUV']:
            uv = np.frombuffer(data, '<f4', nv*2, offset).reshape(-1, 2); offset += nv*8
        if item['hasColor']:
            color = np.frombuffer(data, 'u1', nv*4, offset).reshape(-1, 4); offset += nv*4
        idx = np.frombuffer(data, '<u4', ni, offset).reshape(-1, 3); offset += ni*4
        out.append(dict(item, positions=p, normals=n, uvs=uv, colors=color, indices=idx))
    if offset != len(data):
        raise ValueError(f'Trailing data in {path}')
    return out


class Ground:
    """Baked PG01 surface. Kinds: 0 asphalt, 1 setts, 2 pavement, 3 grass, 4 gravel."""

    def __init__(self, path=RES / 'Ground.bytes'):
        data = gzip.decompress(Path(path).read_bytes())
        magic, groups, _ = struct.unpack_from('<4sII', data)
        if magic != b'PG01':
            raise ValueError('Expected PG01')
        offset, tris, kinds = 12, [], []
        for _ in range(groups):
            kind, n = struct.unpack_from('<BI', data, offset)
            offset += 5
            tris.append(np.frombuffer(data, '<f4', n*9, offset).reshape(-1, 3, 3))
            kinds.append(np.full(n, kind))
            offset += 36*n
        self.tris = np.concatenate(tris).astype(float)
        self.kinds = np.concatenate(kinds)
        self.shapes = sh.polygons(self.tris[:, :, [0, 2]])
        self.tree = sh.STRtree(self.shapes)

    def height(self, x, z):
        """Highest baked surface under each point, and its kind (-1 if none)."""
        x, z = np.atleast_1d(x).astype(float), np.atleast_1d(z).astype(float)
        hit, tri = self.tree.query(sh.points(x, z), predicate='intersects')
        y = np.full(len(x), -np.inf)
        kind = np.full(len(x), -1)
        a, b, c = (self.tris[tri, i] for i in range(3))
        n = np.cross(b-a, c-a)
        level = a[:, 1] - (n[:, 0]*(x[hit]-a[:, 0]) + n[:, 2]*(z[hit]-a[:, 2]))/n[:, 1]
        order = np.lexsort((level, hit))
        y[hit[order]] = level[order]
        kind[hit[order]] = self.kinds[tri[order]]
        return y, kind


def outline(name, ident):
    for record in json.loads((DATA / name).read_text(encoding='utf-8')):
        if record['id'] == ident:
            return np.reshape(record['outline'], (-1, 2)).astype(float)
    raise KeyError(ident)


def sources():
    return json.loads(SOURCES.read_text(encoding='utf-8'))


def feature(role):
    data = sources()
    return [f for f in data['ways'] + data['nodes'] if f['role'] == role]


# ---------------------------------------------------------------- geometry

class Face:
    """One wall of a CCW outline. U runs along the ring, depth points outwards."""

    def __init__(self, index, a, b):
        self.index = index
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        self.length = float(np.linalg.norm(self.b-self.a))
        self.t = (self.b-self.a)/self.length
        self.n = np.array([self.t[1], -self.t[0]])

    def at(self, u, y, d=0.):
        x, z = self.a + u*self.t + d*self.n
        return (float(x), float(y), float(z))

    def xz(self, u, d=0.):
        return self.a + u*self.t + d*self.n

    def local(self, x, z):
        rel = np.stack([x, z], -1) - self.a
        return rel @ self.t, rel @ self.n


class Mesh:
    def __init__(self, name, texture='', smoothness=.13, metallic=0.):
        self.name, self.texture = name, texture
        self.smoothness, self.metallic = smoothness, metallic
        self.points, self.colors, self.uvs, self.normals, self.indices = [], [], [], [], []

    def polygon(self, points, color, uvs=None, facing=None):
        """Convex planar polygon. `facing` fixes the winding to that normal."""
        p = np.asarray(points, float)
        n = np.cross(p[1]-p[0], p[2]-p[0])
        if facing is not None and n @ np.asarray(facing, float) < 0:
            p = p[::-1]
            uvs = None if uvs is None else list(uvs)[::-1]
            n = -n
        area = np.linalg.norm(n)
        if area < 1e-6:
            return
        start = len(self.points)
        self.points.extend(map(tuple, p))
        self.normals.extend([tuple(n/area)]*len(p))
        self.colors.extend([(*rgb(color), 255)]*len(p))
        self.uvs.extend(uvs if uvs is not None else [(0., 0.)]*len(p))
        for i in range(1, len(p)-1):
            self.indices.append((start, start+i, start+i+1))

    def triangles(self):
        return len(self.indices)

    def export(self):
        return dict(name=self.name, part='static', texture=self.texture, mode='solid',
                    smoothness=self.smoothness, metallic=self.metallic,
                    positions=np.asarray(self.points, np.float32),
                    normals=np.asarray(self.normals, np.float32),
                    uvs=np.asarray(self.uvs, np.float32),
                    colors=np.asarray(self.colors, np.uint8),
                    indices=np.asarray(self.indices, np.uint32))


def lime_uv(u0, u1, y0, y1):
    return [(u0/4, y0/4), (u0/4, y1/4), (u1/4, y1/4), (u1/4, y0/4)]


def rect(mesh, face, u0, u1, y0, y1, d, color, uvs=None):
    """Front-facing rectangle on the wall plane offset by d."""
    if u1-u0 < 1e-4 or y1-y0 < 1e-4:
        return
    pts = [face.at(u0, y0, d), face.at(u0, y1, d), face.at(u1, y1, d), face.at(u1, y0, d)]
    mesh.polygon(pts, color, uvs if uvs is not None else lime_uv(u0, u1, y0, y1),
                 facing=(face.n[0], 0, face.n[1]))


def box(mesh, face, u0, u1, y0, y1, d0, d1, color, top=None, under=None, *, cap=True):
    """Front, top, bottom and both ends of a block standing on the wall."""
    rect(mesh, face, u0, u1, y0, y1, d1, color)
    tangent = (face.t[0], 0, face.t[1])
    flat = [(0, 0), (0, 1), (1, 1), (1, 0)]
    for y, tone, up in ((y1, top or tint(color, 1.06), 1), (y0, under or tint(color, .74), -1)):
        if up == 1 and not cap:
            continue
        mesh.polygon([face.at(u0, y, d0), face.at(u1, y, d0), face.at(u1, y, d1), face.at(u0, y, d1)],
                     tone, flat, facing=(0, up, 0))
    for u, sign in ((u0, -1), (u1, 1)):
        mesh.polygon([face.at(u, y0, d0), face.at(u, y1, d0), face.at(u, y1, d1), face.at(u, y0, d1)],
                     tint(color, .88), flat, facing=tuple(sign*v for v in tangent))


def holed(mesh, face, u0, u1, y0, y1, d, color, holes):
    """Rectangle minus axis-aligned holes, merged into horizontal runs."""
    holes = [(max(a, u0), min(b, u1), max(c, y0), min(e, y1)) for a, b, c, e in holes
             if a < u1 and b > u0 and c < y1 and e > y0]
    ys = sorted({y0, y1, *[h[2] for h in holes], *[h[3] for h in holes]})
    for low, high in zip(ys, ys[1:]):
        gaps = sorted((a, b) for a, b, c, e in holes if c <= low and e >= high)
        u = u0
        for a, b in gaps:
            rect(mesh, face, u, a, low, high, d, color)
            u = max(u, b)
        rect(mesh, face, u, u1, low, high, d, color)


def reveal(mesh, face, u0, u1, y0, y1, back, front, color, outward=False, doorway=None):
    """Line the sides and head of a window, or the full rim of a raised panel."""
    flat = [(0, 0), (0, 1), (1, 1), (1, 0)]
    t = (face.t[0], 0, face.t[1])
    k = -1 if outward else 1
    for u, sign in ((u0, k), (u1, -k)):
        mesh.polygon([face.at(u, y0, back), face.at(u, y1, back), face.at(u, y1, front),
                      face.at(u, y0, front)], tint(color, .9), flat, facing=tuple(sign*v for v in t))
    for y, up, tone in ((y0, k, tint(color, 1.05 if k > 0 else .7)),
                        (y1, -k, tint(color, .7 if k > 0 else 1.05))):
        if not outward and y == y0:
            continue  # the sill already covers the bottom of the opening
        spans = [(u0, doorway[0]), (doorway[1], u1)] if y == y0 and doorway else [(u0, u1)]
        for a, b in spans:
            mesh.polygon([face.at(a, y, back), face.at(b, y, back), face.at(b, y, front),
                          face.at(a, y, front)], tone, flat, facing=(0, up, 0))


# ---------------------------------------------------------------- survey of the shell

@dataclass(frozen=True)
class Bay:
    face: int
    u0: float
    u1: float
    y0: float
    y1: float
    kind: str


def faces_of(points):
    ring = sh.Polygon(points)
    if not ring.exterior.is_ccw:
        raise ValueError('Expected a CCW outline')
    return [Face(i, points[i], points[(i+1) % len(points)]) for i in range(len(points))]


def atlas_kind(v):
    y = (1-v)*4096
    return ('window' if y < 1024 else 'shop' if y < 2048 else 'sign' if y < 2304 else
            'accent' if y < 2560 else 'garage' if y < 3072 else 'door' if y < 3584 else 'office')


def shell(faces, houses):
    """Bays and plain-wall height ranges that Houses.bytes draws on each face."""
    bays, walls = [], {}
    for batch in houses:
        if batch['texture'] not in ('Smichov/FacadeBays', 'Smichov/FacadeLime'):
            continue
        tri = batch['positions'][batch['indices']].astype(float)
        centre = tri.mean(1)
        x0, z0 = np.min([f.a for f in faces], 0) - 2
        x1, z1 = np.max([f.a for f in faces], 0) + 2
        near = (centre[:, 0] > x0) & (centre[:, 0] < x1) & (centre[:, 2] > z0) & (centre[:, 2] < z1)
        for face in faces:
            sel = np.flatnonzero(near)
            u, d = face.local(tri[sel, :, 0], tri[sel, :, 2])
            on = ((u.min(1) > -.05) & (u.max(1) < face.length+.05)
                  & (np.abs(d).max(1) < .002 if batch['texture'].endswith('Lime')
                     else (d.min(1) > GLASS-.004) & (d.max(1) < GLASS+.004)))
            if not on.any():
                continue
            y = tri[sel[on], :, 1]
            if batch['texture'].endswith('Lime'):
                low, high = walls.get(face.index, (np.inf, -np.inf))
                walls[face.index] = (min(low, y.min()), max(high, y.max()))
                continue
            v = batch['uvs'][batch['indices'][sel[on]]][:, :, 1].mean(1)
            for uu, yy, vv in zip(u[on], y, v):
                bays.append(Bay(face.index, round(float(uu.min()), 3), round(float(uu.max()), 3),
                                round(float(yy.min()), 3), round(float(yy.max()), 3), atlas_kind(vv)))
    return sorted(set(bays), key=lambda b: (b.face, b.y0, b.u0)), walls


def sash_layout(faces):
    """Reuse the generator's seeded spacing without drawing office windows."""
    city = City()
    i, (record, shape) = next((i, item) for i, item in enumerate(city.parcels)
                               if item[0]['id'] == COMPLEX)
    block = Building(record, shape, city.parts[i], city, defaultdict(Batch))
    block.bake()
    by_start = {tuple(f.a): f for f in faces}
    for wall, a, b, low, high in block.domovy_bays:
        face = by_start[wall.x, wall.z]
        # Match the original PD01 float32 projection before millimetre rounding.
        p = np.asarray([wall.at(a, low, GLASS), wall.at(b, high, GLASS)], np.float32).astype(float)
        u, _ = face.local(p[:, 0], p[:, 2])
        yield Bay(face.index, *[round(float(x), 3) for x in (*u, *p[:, 1])], 'sash')


def wing_ends(faces):
    """Short walls between two long walls with convex corners at both ends."""
    out = set()
    for f in faces:
        before, after = faces[f.index-1], faces[(f.index+1) % len(faces)]
        convex = all(p.t[0]*q.t[1]-p.t[1]*q.t[0] > .5 for p, q in ((before, f), (f, after)))
        if f.length < 17 and before.length > 20 and after.length > 20 and convex:
            out.add(f.index)
    return out


# ---------------------------------------------------------------- layer

# Original geometric capitals on a ten-unit grid, including the caron and acute.
# The lettering follows the CCW wall tangent, left to right from the courtyard.
CAPITALS = {
    'Ž': [[(0, 10), (6.6, 10), (0, 0), (6.6, 0)], [(1, 13.5), (3.3, 12), (5.6, 13.5)]],
    'E': [[(6, 10), (0, 10), (0, 0), (6, 0)], [(0, 5), (5, 5)]],
    'N': [[(0, 0), (0, 10), (6.6, 0), (6.6, 10)]],
    'S': [[(6.4, 8.3), (5.7, 9.5), (4.4, 10), (2, 10), (.6, 9.3), (0, 8),
           (.3, 6.6), (1.3, 5.8), (5.2, 4.3), (6.2, 3.4), (6.6, 2), (6, .7),
           (4.5, 0), (2, 0), (.6, .6), (-.1, 1.8)]],
    'K': [[(0, 0), (0, 10)], [(0, 3.7), (6.1, 10)], [(2.1, 5.9), (6.5, 0)]],
    'D': [[(0, 0), (0, 10), (3.1, 10), (5.1, 9.3), (6.4, 7.6), (6.8, 5),
           (6.4, 2.4), (5.1, .7), (3.1, 0), (0, 0)]],
    'O': [[(3.6+3.8*math.cos(i*math.pi/8), 5+5*math.sin(i*math.pi/8))
           for i in range(16)] + [(7.4, 5)]],
    'M': [[(0, 0), (0, 10), (4, 3), (8, 10), (8, 0)]],
    'V': [[(0, 10), (3.5, 0), (7, 10)]],
    'Y': [[(0, 10), (3.5, 5), (7, 10)], [(3.5, 5), (3.5, 0)]],
}
CAPITALS['É'] = CAPITALS['E'] + [[(2.2, 12), (4.7, 13.6)]]


def canopy_letters(mesh, face, u, ground):
    """Raised ivory faces with bronze returns. No added font or texture."""
    name = feature('complex')[0]['tags']['name'].upper()
    step, unit = .296, .026
    for i, letter in enumerate(name):
        if letter == ' ':
            continue
        paths = sh.MultiLineString(CAPITALS[letter])
        ink = paths.buffer(.64, join_style='mitre', cap_style='flat', mitre_limit=1.6)
        center = u + (i-(len(name)-1)/2)*step
        left = center - unit*(ink.bounds[0]+ink.bounds[2])/2

        def point(pair, depth):
            return face.at(left + pair[0]*unit, ground+3.275 + pair[1]*unit, depth)

        for piece in sh.get_parts(sh.orient_polygons(ink)):
            for tri in sh.get_parts(sh.constrained_delaunay_triangles(piece)):
                mesh.polygon([point(p, 1.344) for p in list(tri.exterior.coords)[:3]],
                             'fff5d5', facing=(face.n[0], 0, face.n[1]))
            for ring in [piece.exterior, *piece.interiors]:
                for a, b in zip(ring.coords, list(ring.coords)[1:]):
                    mesh.polygon([point(a, 1.32), point(a, 1.344),
                                  point(b, 1.344), point(b, 1.32)], 'b5935f')


class Layer:
    def __init__(self):
        self.houses = read_pack(RES / 'Houses.bytes')
        self.ground = Ground()
        self.body = faces_of(outline('buildings.json', COMPLEX))
        self.upper = faces_of(outline('parts.json', UPPER))
        self.bays, self.walls = shell(self.body, self.houses)
        if any(b.kind == 'office' for b in self.bays):
            raise ValueError('Rebuild Houses.bytes before Domovy to remove the old office glass')
        self.bays.extend(sash_layout(self.body))
        self.bays.sort(key=lambda b: (b.face, b.y0, b.u0))
        self.upper_walls = shell(self.upper, self.houses)[1]
        self.ends = wing_ends(self.body)
        x = np.array([f.a[0] for f in self.body])
        middle = float(np.median(x))
        self.plaster = {'west': Mesh('Domovy · plaster west', 'Smichov/FacadeLime'),
                        'east': Mesh('Domovy · plaster east', 'Smichov/FacadeLime')}
        self.middle = middle
        self.glazing = Mesh('Domovy · windows and doors', 'Smichov/FacadeBays', .38, .045)
        self.paving = Mesh('Domovy · thresholds', 'Smichov/Setts', .1)
        self.metal = Mesh('Domovy · metalwork', '', .42, .55)
        self.rng = random.Random(39_42)
        self.report = {}

    def lime(self, face):
        return self.plaster['west' if face.a[0] < self.middle else 'east']

    def foot(self, face, u):
        x, z = face.xz(u, .35)
        y, kind = self.ground.height([x], [z])
        return float(y[0]), int(kind[0])

    # -- façades

    def entrance(self):
        node, = feature('main entrance')
        p = sh.Point(node['xz'])
        face = min(self.body, key=lambda f: sh.LineString([f.a, f.b]).distance(p))
        u, d = face.local(np.array([node['xz'][0]]), np.array([node['xz'][1]]))
        if abs(d[0]) > .3:
            raise ValueError('Mapped entrance is not on the mapped wall')
        return face, float(u[0])

    def facades(self):
        main_face, main_u = self.entrance()
        ground, _ = self.foot(main_face, main_u)
        # A sloping street changes individual bay bottoms. Group the sash
        # windows by their common head, ignoring independent door heights.
        rows = {}
        for bay in self.bays:
            if bay.kind == 'sash':
                row = rows.setdefault(bay.face, {})
                row[bay.y1] = max(row.get(bay.y1, bay.y0), bay.y0)
        # One courtyard return has only a door at street level.
        first_head = min(min(row) for row in rows.values())
        sills = {i: {head: bottom + (.78 if head == first_head else .6)
                     for head, bottom in row.items()} for i, row in rows.items()}
        windows = panels = 0
        openings = defaultdict(list)
        for bay in self.bays:
            if bay.kind != 'sash':
                continue
            face = self.body[bay.face]
            mesh = self.lime(face)
            end = face.index in self.ends
            width = bay.u1-bay.u0
            count = 1 if end else max(1, round(width/1.95))
            ww = min(END_WINDOW_WIDTH if end else WINDOW_WIDTH, width/count-.5)
            first = bay.y1 == first_head
            sill = sills[face.index][bay.y1]
            head = bay.y1 - .2
            slots = [(bay.u0 + (i+.5)*width/count, False) for i in range(count)]
            # F3: the ground row (the lowest head on this wall) has no panels.
            pattern = PANELLED.get(face.index) if bay.y1 != min(rows[face.index]) else None
            if pattern == 'alternate':
                # Window then panel in each bay, so the row alternates along U,
                # which runs north to south on Radlická, left to right in R1.
                slots = [(c, i % 2 == 1) for i, (c, _) in enumerate(slots)]
            elif pattern == 'paired':
                # F9: the window is grouped with one panel. The pair is centred
                # on the old single window; the side order is an inference.
                c, step = (bay.u0+bay.u1)/2, (ww+PANEL_PIER)/2
                slots = [(c-step, False), (c+step, True)]
            holes = []
            for c, panel in slots:
                hole = (c-ww/2, c+ww/2, sill, head)
                if face is main_face and first and abs(c-main_u) < 1.4+ww/2:
                    continue
                holes.append((hole, panel))
            openings[face.index].extend(hole for hole, _ in holes)
            for (a, b, low, high), panel in holes:
                tile = self.rng.choice(SASH_TILES)
                if panel:
                    # Opaque, set in the same reveal as the glass beside it.
                    panels += 1
                    rect(mesh, face, a, b, low, high, PANE, PANEL)
                else:
                    windows += 1
                    rect(self.glazing, face, a, b, low, high, PANE, 'ffffff',
                         list(tile_uv('window', tile)))
                reveal(mesh, face, a, b, low, high, PANE, INFILL, REVEAL)
                reach = INFILL + (.035 if first else .07)
                if not end:
                    box(mesh, face, a-.07, b+.07, low-.065, low, PANE, reach, SILL)
        # One continuous rendered surface per elevation. End the plaster
        # inside each stone door surround, leaving the fittings exposed.
        openings[main_face.index].append((main_u-1.15, main_u+1.15, 0., ground+3.1))
        for bay in self.bays:
            if bay.kind == 'door' and bay.face in openings:
                margin = .47 if bay.face in self.prominent() else .33
                openings[bay.face].append((bay.u0-margin, bay.u1+margin, 0., bay.y1+.09))
        foot = min(b.y0 for b in self.bays if b.kind == 'sash')-.05
        for index, cuts in openings.items():
            face = self.body[index]
            mesh = self.lime(face)
            crown = self.walls[index][1]-.27
            holed(mesh, face, .18, face.length-.18, foot, crown, INFILL, PLASTER, cuts)
            door = next(((a, b) for a, b, low, _ in cuts if low < foot), None)
            reveal(mesh, face, .18, face.length-.18, foot, crown, 0., INFILL, PLASTER,
                   outward=True, doorway=door)
        self.report['punched windows'] = windows
        self.report['blue panels'] = panels
        for index in sorted(self.ends):
            self.side_elevation(self.body[index], sills[index])
        self.main_door(main_face, main_u, ground)
        for bay in self.bays:
            if bay.kind == 'door':
                self.surround(self.body[bay.face], bay)
        self.attic()

    def side_elevation(self, face, sills):
        """Wing ends: one narrow window per bay, a sill course and corner strips."""
        mesh = self.lime(face)
        bays = [b for b in self.bays if b.face == face.index and b.kind == 'sash']
        bottom, top = self.walls[face.index]
        for sill in sorted(sills.values()):
            box(mesh, face, .45, face.length-.45, sill-.09, sill, 0., INFILL+.055, STRING)
        crown = max(b.y1 for b in bays) + .22
        floor = min(self.foot(face, u)[0] for u in (.2, face.length-.2)) - .25
        for u0, u1 in ((0., .45), (face.length-.45, face.length)):
            box(mesh, face, u0, u1, max(bottom, floor), min(top, crown), 0., INFILL+.035, STRING)
        self.report.setdefault('side elevations', []).append(face.index)

    def main_door(self, face, u, ground):
        """A closed twin entrance with a glazed transom and stone jambs."""
        mesh = self.lime(face)
        metal = self.metal
        steel, brass = '243e3f', 'e9bf76'

        def fitting(a, b, low, high, back, front, color, *, closed=False, **tones):
            box(metal, face, u+a, u+b, ground+low, ground+high, back, front, color, **tones)
            if closed:
                metal.polygon([face.at(u+x, ground+y, back)
                               for x, y in ((a, low), (b, low), (b, high), (a, high))],
                              tint(color, .75), facing=(-face.n[0], 0, -face.n[1]))

        # The clear centre of the existing glazed door, excluding its painted
        # pull, rails and notice. Real mullions divide this into the two leaves.
        (l, low), (_, high), (r, _), _ = tile_uv('door', DOOR_TILE)
        l, r = l+.09*(r-l), r-.14*(r-l)
        low, high = low+.11*(high-low), high-.17*(high-low)
        rect(self.glazing, face, u-.98, u+.98, ground-.03, ground+2.86, .115, 'ffffff',
             [(l, low), (l, high), (r, high), (r, low)])

        for a, b in ((-1.34, -.98), (.98, 1.34)):
            box(mesh, face, u+a, u+b, ground-.05, ground+3.28, 0., .131, SURROUND, cap=False)
            x = math.copysign(1.295, a)
            fitting(x-.012, x+.012, .02, 3.27, .131, .14, 'd5c9b0')
        box(mesh, face, u-.98, u+.98, ground+2.86, ground+3.28, 0., .131, SURROUND, cap=False)
        for a, b in ((-.98, -.90), (-.044, .044), (.90, .98)):
            fitting(a, b, -.025, 2.86, .115, .142, steel)
        fitting(-.013, .013, .01, 2.23, .142, .15, '142226')
        for side in (-1, 1):
            x = side*.472
            for y0, y1 in ((-.025, .19), (2.23, 2.32), (2.79, 2.86)):
                fitting(x-.428, x+.428, y0, y1, .115, .142, steel)
            fitting(x-.428, x+.428, 2.24, 2.255, .142, .151, brass)
            fitting(x-.018, x+.018, 2.32, 2.79, .115, .137, steel)
            fitting(x-.397, x+.397, .036, .153, .142, .15, '9d855e')
            # Paired pulls on the meeting edges, bolted through the glass.
            x = side*.135
            for y in (.91, 1.38):
                fitting(x-.023, x+.023, y-.021, y+.021, .115, .14, '9e7546')
            fitting(x-.017, x+.017, .85, 1.44, .14, .156, brass, closed=True)
            fitting(x-.012, x-.005, .86, 1.43, .156, HUG, 'fff3c4')

        # Right jamb call station, speaker slots and brass call button.
        fitting(1.065, 1.255, .97, 1.38, .131, .144, steel)
        for y in (1.28, 1.303, 1.326):
            fitting(1.10, 1.22, y, y+.009, .144, .151, '131e1e')
        fitting(1.09, 1.23, 1.15, 1.22, .144, .151, 'eee1c2')
        fitting(1.127, 1.193, 1.025, 1.091, .144, HUG, brass)

        # A thin concrete slab with a folded metal fascia and a drip edge.
        box(mesh, face, u-2., u+2., ground+3.28, ground+3.56, 0., 1.24, CANOPY,
            under=tint(CANOPY, .76))
        fitting(-2., 2., 3.205, 3.69, 1.24, 1.32, '173534')
        # Close only the portions of the fascia exposed above and below the slab.
        for low, high in ((3.205, 3.28), (3.56, 3.69)):
            metal.polygon([face.at(u+x, ground+y, 1.24)
                           for x, y in ((-2., low), (2., low), (2., high), (-2., high))],
                          '173534', facing=(-face.n[0], 0, -face.n[1]))
        fitting(-2.01, 2.01, 3.69, 3.723, 1.225, 1.35, '69746a', closed=True)
        fitting(-2., 2., 3.206, 3.225, 1.32, 1.34, 'c1ab79')
        canopy_letters(metal, face, u, ground)
        for x in (-.68, .68):
            fitting(x-.23, x+.23, 3.245, 3.28, .63, .82, steel, closed=True)
            fitting(x-.20, x+.20, 3.215, 3.245, .657, .793, 'efdfad', under='fff5ce', closed=True)

        self.mat(face, u-1.6, u+1.6, 2.3)
        self.report['main entrance'] = dict(face=face.index, u=round(u, 2), ground=round(ground, 3))

    def surround(self, face, bay):
        """Existing generator doors keep their position, step and canopy."""
        if face.length < 3:
            return  # a notch return: a surround would cut into the next wall
        mesh = self.lime(face)
        ground, _ = self.foot(face, (bay.u0+bay.u1)/2)
        # Keep the existing intercom and lamp clear of the Radlická posts.
        margin = .59 if face.index in self.prominent() else .45
        a, b = max(0., bay.u0-margin), min(face.length, bay.u1+margin)
        low = min(ground, bay.y0)-.05
        box(mesh, face, a, a+.24, low, bay.y1+.15, 0., .13, SURROUND)
        box(mesh, face, b-.24, b, low, bay.y1+.15, 0., .13, SURROUND)
        box(mesh, face, a+.24, b-.24, bay.y1, bay.y1+.15, 0., .13, SURROUND)
        if face.index in self.prominent():
            self.mat(face, bay.u0-.75, bay.u1+.75, 1.7)
        self.report.setdefault('door surrounds', []).append(face.index)

    def prominent(self):
        return {max(self.body, key=lambda f: f.length).index}

    def attic(self):
        """OSM maps seven levels on the set-back part; the shell draws six rows."""
        count = 0
        for face in self.upper:
            if face.index not in self.upper_walls or face.length < 2.2:
                continue
            bottom, top = self.upper_walls[face.index]
            n = int((face.length-.6)//UPPER_PITCH)
            if n < 1 or top-bottom < 2.6:
                continue
            mesh = self.lime(face)
            sill = bottom+.85
            head = min(sill+1.45, top-.35)
            for i in range(n):
                c = face.length/2 + (i-(n-1)/2)*UPPER_PITCH
                a, b = c-.6, c+.6
                tile = self.rng.choice(WINDOW_TILES)
                # Three solid strips leave the glass clear, with the sill below.
                for left, right in ((a-.07, a), (b, b+.07)):
                    box(mesh, face, left, right, sill, head, 0., PANE, REVEAL)
                box(mesh, face, a-.07, b+.07, head, head+.07, 0., PANE, REVEAL)
                rect(self.glazing, face, a, b, sill, head, GLASS, 'ffffff', list(tile_uv('window', tile)))
                box(mesh, face, a-.1, b+.1, sill-.06, sill, 0., .09, SILL)
                count += 1
        self.report['attic windows'] = count

    # -- public edge

    def mat(self, face, u0, u1, reach):
        """Sett threshold laid flush on the baked pavement in front of a door."""
        area = sh.Polygon([face.xz(u0, .02), face.xz(u1, .02), face.xz(u1, reach), face.xz(u0, reach)])
        hits = self.ground.tree.query(area, predicate='intersects')
        laid = 0.
        for i in sorted(hits):
            if self.ground.kinds[i] != 2:
                continue
            piece = self.ground.shapes[i].intersection(area)
            a, b, c = self.ground.tris[i]
            n = np.cross(b-a, c-a)
            for part in getattr(piece, 'geoms', [piece]):
                if part.geom_type != 'Polygon' or part.area < 1e-4:
                    continue
                xz = np.asarray(sh.orient_polygons(part).exterior.coords)[:-1]
                y = a[1] - (n[0]*(xz[:, 0]-a[0]) + n[2]*(xz[:, 1]-a[2]))/n[1] + FLUSH
                pts = np.column_stack([xz[:, 0], y, xz[:, 1]])
                self.paving.polygon(pts, (226, 221, 212), xz/2.85, facing=(0, 1, 0))
                laid += part.area
        self.report.setdefault('threshold m²', []).append(round(laid, 2))

    def bollards(self):
        """Mapped rising bollards, shown lowered: flush steel caps, no obstacle."""
        for node in feature('rising bollard'):
            x, z = node['xz']
            y, kind = self.ground.height([x], [z])
            if kind[0] not in (0, 1, 2):
                continue
            ring = [(x+.14*math.cos(a), z+.14*math.sin(a)) for a in np.linspace(0, 2*math.pi, 9)[:-1]]
            inner = [(x+.09*math.cos(a), z+.09*math.sin(a)) for a in np.linspace(0, 2*math.pi, 9)[:-1]]
            hy, _ = self.ground.height(*np.array(ring).T)
            self.metal.polygon([(p[0], h+FLUSH, p[1]) for p, h in zip(ring, hy)], STEEL,
                               facing=(0, 1, 0))
            hy, _ = self.ground.height(*np.array(inner).T)
            self.metal.polygon([(p[0], h+FLUSH+.001, p[1]) for p, h in zip(inner, hy)],
                               tint(STEEL, .7), facing=(0, 1, 0))
            self.report['bollard caps'] = self.report.get('bollard caps', 0) + 1

    def build(self):
        self.facades()
        self.portal_vertices = len(self.metal.points)
        self.bollards()
        meshes = [*self.plaster.values(), self.glazing, self.paving, self.metal]
        batches = [m.export() for m in meshes if m.triangles()]
        self.report['triangles'] = sum(m.triangles() for m in meshes)
        self.report['batches'] = len(batches)
        return batches


def generate():
    layer = Layer()
    return layer.build(), layer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    batches, layer = generate()
    if args.check:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PACK.name
            write_pack(path, batches)
            if path.read_bytes() != PACK.read_bytes():
                raise SystemExit('Rebuild ' + str(PACK))
    else:
        write_pack(PACK, batches)
    print(json.dumps(layer.report, ensure_ascii=False))


if __name__ == '__main__':
    main()
