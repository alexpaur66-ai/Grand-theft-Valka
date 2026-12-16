"""Bake the optional Smichov/Domovy layer: facade and public-edge detail for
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
from buildings import rgb, tile_uv, tint  # noqa: E402

PACK = RES / 'Domovy.bytes'
SOURCES = HERE / 'sources.json'
COMPLEX = '35184402714333'      # buildings.json, OSM way 30625501
UPPER = '35184834642831'        # parts.json, OSM way 462553999 (7 levels)

# Depths in metres outside the wall plane. The existing office glazing in
# Houses.bytes sits at 0.039 and its frames and floor bands at 0.10–0.20.
GLASS = .039
PANE = .049
INFILL = .075
HUG = .16                       # deepest wall-hugging element below head height
HEADROOM = 2.5                  # canopies start at least this far above paving
FLUSH = .006                    # ground decals, as Tactile.bytes

# Estimates, not survey values. See README.md.
WINDOW_WIDTH = 1.22
END_WINDOW_WIDTH = 1.0
UPPER_PITCH = 2.1
WINDOW_TILES = tuple(range(20, 28))   # white-framed sashes with curtains
DOOR_TILE = 14                        # glazed door with a dark frame

PLASTER = 'ddd7c9'
REVEAL = 'bdb5a5'
SILL = 'c3baa7'
STRING = 'd2cbbb'
SURROUND = 'aaa293'
CANOPY = 'b6b1a6'
STEEL = '8a8f8d'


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


def box(mesh, face, u0, u1, y0, y1, d0, d1, color, top=None, under=None):
    """Front, top, bottom and both ends of a block standing on the wall."""
    rect(mesh, face, u0, u1, y0, y1, d1, color)
    out = (face.n[0], 0, face.n[1])
    tangent = (face.t[0], 0, face.t[1])
    flat = [(0, 0), (0, 1), (1, 1), (1, 0)]
    for y, tone, up in ((y1, top or tint(color, 1.06), 1), (y0, under or tint(color, .74), -1)):
        mesh.polygon([face.at(u0, y, d0), face.at(u1, y, d0), face.at(u1, y, d1), face.at(u0, y, d1)],
                     tone, flat, facing=(0, up, 0))
    for u, sign in ((u0, -1), (u1, 1)):
        mesh.polygon([face.at(u, y0, d0), face.at(u, y1, d0), face.at(u, y1, d1), face.at(u, y0, d1)],
                     tint(color, .88), flat, facing=tuple(sign*v for v in tangent))
    del out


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


def reveal(mesh, face, u0, u1, y0, y1, back, front, color, outward=False):
    """Four faces lining an opening between two depths, or the rim of a raised panel."""
    flat = [(0, 0), (0, 1), (1, 1), (1, 0)]
    t = (face.t[0], 0, face.t[1])
    k = -1 if outward else 1
    for u, sign in ((u0, k), (u1, -k)):
        mesh.polygon([face.at(u, y0, back), face.at(u, y1, back), face.at(u, y1, front),
                      face.at(u, y0, front)], tint(color, .9), flat, facing=tuple(sign*v for v in t))
    for y, up, tone in ((y0, k, tint(color, 1.05 if k > 0 else .7)),
                        (y1, -k, tint(color, .7 if k > 0 else 1.05))):
        mesh.polygon([face.at(u0, y, back), face.at(u1, y, back), face.at(u1, y, front),
                      face.at(u0, y, front)], tone, flat, facing=(0, up, 0))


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

class Layer:
    def __init__(self):
        self.houses = read_pack(RES / 'Houses.bytes')
        self.ground = Ground()
        self.body = faces_of(outline('buildings.json', COMPLEX))
        self.upper = faces_of(outline('parts.json', UPPER))
        self.bays, self.walls = shell(self.body, self.houses)
        self.upper_walls = shell(self.upper, self.houses)[1]
        self.ends = wing_ends(self.body)
        x = np.array([f.a[0] for f in self.body])
        middle = float(np.median(x))
        self.plaster = {'west': Mesh('Domovy · plaster west', 'Smichov/FacadeLime'),
                        'east': Mesh('Domovy · plaster east', 'Smichov/FacadeLime')}
        self.middle = middle
        self.glazing = Mesh('Domovy · windows and doors', 'Smichov/FacadeBays', .38, .045)
        self.paving = Mesh('Domovy · thresholds', 'Smichov/Setts', .1)
        self.metal = Mesh('Domovy · bollard caps', '', .42, .55)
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
        door = (main_u-1.1, main_u+1.1, -np.inf, ground+2.85)
        rows = {}
        for bay in self.bays:
            rows.setdefault(bay.face, set()).add(bay.y0)
        windows = 0
        for bay in self.bays:
            if bay.kind != 'office':
                continue
            face = self.body[bay.face]
            mesh = self.lime(face)
            end = face.index in self.ends
            width = bay.u1-bay.u0
            count = 1 if end else max(1, round(width/1.95))
            ww = min(END_WINDOW_WIDTH if end else WINDOW_WIDTH, width/count-.5)
            first = bay.y0 == min(rows[face.index])
            sill = bay.y0 + (.78 if first else .6)
            head = bay.y1 - .2
            holes = []
            for i in range(count):
                c = bay.u0 + (i+.5)*width/count
                hole = (c-ww/2, c+ww/2, sill, head)
                if face is main_face and hole[0] < door[1]+.3 and hole[1] > door[0]-.3 and sill < door[3]:
                    continue
                holes.append(hole)
            if face is main_face and bay.u0 < door[1] and bay.u1 > door[0] and bay.y0 < door[3]:
                holes.append(door)
            holed(mesh, face, bay.u0, bay.u1, bay.y0, bay.y1, INFILL, PLASTER, holes)
            # Close the slim step between the old glazing and the infill.
            reveal(mesh, face, bay.u0, bay.u1, bay.y0, bay.y1, GLASS, INFILL, PLASTER, outward=True)
            for a, b, low, high in holes:
                if (a, b, low, high) == door:
                    continue
                windows += 1
                tile = self.rng.choice(WINDOW_TILES)
                rect(self.glazing, face, a, b, low, high, PANE, 'ffffff', list(tile_uv('window', tile)))
                reveal(mesh, face, a, b, low, high, PANE, INFILL, REVEAL)
                reach = INFILL + (.035 if first else .07)
                if not end:
                    box(mesh, face, a-.07, b+.07, low-.065, low, INFILL-.01, reach, SILL)
        self.report['punched windows'] = windows
        for index in sorted(self.ends):
            self.side_elevation(self.body[index], rows[index])
        self.main_door(main_face, main_u, ground)
        for bay in self.bays:
            if bay.kind == 'door':
                self.surround(self.body[bay.face], bay)
        self.attic()

    def side_elevation(self, face, rows):
        """Wing ends: one narrow window per bay, a sill course and corner strips."""
        mesh = self.lime(face)
        bays = [b for b in self.bays if b.face == face.index and b.kind == 'office']
        bottom, top = self.walls[face.index]
        first = min(rows)
        for y0 in sorted(rows):
            sill = y0 + (.78 if y0 == first else .6)
            box(mesh, face, .45, face.length-.45, sill-.09, sill, 0., INFILL+.055, STRING)
        crown = max(b.y1 for b in bays) + .22
        floor = min(self.foot(face, u)[0] for u in (.2, face.length-.2)) - .25
        for u0, u1 in ((0., .45), (face.length-.45, face.length)):
            box(mesh, face, u0, u1, max(bottom, floor), min(top, crown), 0., INFILL+.035, STRING)
        self.report.setdefault('side elevations', []).append(face.index)

    def main_door(self, face, u, ground):
        """Mapped main entrance: glazed door, stone surround and a flat canopy."""
        mesh = self.lime(face)
        sill = ground-.03  # sink the threshold slightly into the paving
        rect(self.glazing, face, u-.85, u+.85, sill, ground+2.55, PANE, 'ffffff',
             list(tile_uv('door', DOOR_TILE)))
        reveal(mesh, face, u-.85, u+.85, sill, ground+2.55, PANE, .11, REVEAL)
        box(mesh, face, u-1.1, u-.85, ground-.05, ground+2.8, 0., .11, SURROUND)
        box(mesh, face, u+.85, u+1.1, ground-.05, ground+2.8, 0., .11, SURROUND)
        box(mesh, face, u-.85, u+.85, ground+2.55, ground+2.8, 0., .11, SURROUND)
        box(mesh, face, u-1.7, u+1.7, ground+3.02, ground+3.22, 0., 1.35, CANOPY,
            under=tint(CANOPY, .62))
        self.mat(face, u-1.6, u+1.6, 2.3)
        self.report['main entrance'] = dict(face=face.index, u=round(u, 2), ground=round(ground, 3))

    def surround(self, face, bay):
        """Existing generator doors keep their position, step and canopy."""
        if face.length < 3:
            return  # a notch return: a surround would cut into the next wall
        mesh = self.lime(face)
        ground, _ = self.foot(face, (bay.u0+bay.u1)/2)
        a, b = max(0., bay.u0-.45), min(face.length, bay.u1+.45)
        low = min(ground, bay.y0)-.05
        box(mesh, face, a, a+.24, low, bay.y1+.15, 0., .13, SURROUND)
        box(mesh, face, b-.24, b, low, bay.y1+.15, 0., .13, SURROUND)
        box(mesh, face, a, b, bay.y1, bay.y1+.15, 0., .13, SURROUND)
        if face.index in self.prominent():
            self.mat(face, a-.3, b+.3, 1.7)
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
                rect(mesh, face, a-.07, b+.07, sill, head+.07, .012, REVEAL)
                rect(self.glazing, face, a, b, sill, head, .022, 'ffffff', list(tile_uv('window', tile)))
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
