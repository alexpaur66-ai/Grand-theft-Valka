"""Generate the low-detail outer neighbourhood, terrain seam and skyline."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import struct
from collections import defaultdict
import math
from pathlib import Path
import random

import numpy as np
import shapely as sh

from distance_map import Clearance, verified, OUTER, RES, PROMOTED
from distance_art import ART, REGIONS, SIZE, paint
import distance_batches
import distance_return
from geometry import elevation, write_pack
from Horizon import south

WALL = 'Architecture/DistanceWalls'
TILE = 'Smichov/RoofTile'
GRASS = 'Smichov/Verge'
PALETTE = ('eee3cf', 'f7e6bc', 'e2c29f', 'c5b8a7', 'eee2df', 'cfcdba',
           'f3f0e9', 'd4c397', 'e4d3bd', 'd2dddb', 'dfb797', 'cab1a4')
COURSE = (131, 135, 127)
SOUTH_HILL_WINDOW_FRONTS = {'35184422304177', '35184422304179'}
# SouthGardens/osm-extract.json, ways 50215343 and 50215353. These two
# footprints are close to the spur despite belonging to the skyline pack.
BANK_GARAGE = '35184422304175'
BANK_HOUSE = '35184422304185'
# Na Konvářce 1/1753 and 2/1732 (house survey of 2026-12-19): roof top and eave
# above the median lidar ground, measured from IPR Praha Budovy 3D by
# HillHeights/street_tops.py. Only the leads of these plots are read.
MEASURED = {'35184422304179', BANK_HOUSE}
TOPS = Path(__file__).resolve().parents[1] / 'HillHeights/street-tops.csv'


def measured_tops(path=TOPS):
    """(top, eave) above the median ground for the MEASURED plots."""
    lines = [line for line in path.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
    rows = {row['target_id']: row for row in csv.DictReader(lines)}
    tops = {}
    for key in MEASURED:
        row = rows[key]
        if row['status'] != 'lead':
            raise ValueError(f'No measured top for {key}')
        top, eave = float(row['top_m']), float(row['eave_m'])
        if not 2.36 < eave <= top < 40:
            raise ValueError(f'Implausible measured top for {key}')
        tops[key] = top, eave
    return tops


def normalize(rows):
    return rows / np.maximum(1e-10, np.linalg.norm(rows, axis=1, keepdims=True))


def fringe(perimeter):
    """Sweep the exact outer PG01 edge outwards. No part of the skirt
    enters the playable rectangle. Honour the existing terrain datum and
    use its edge height at the limit of the smoothed radar samples."""
    x0, z0, x1, z1 = OUTER
    midx, midz = (x0+x1)/2, (z0+z1)/2
    rings = np.array([0, 6, 14, 24, 38, 53, 70, 88, 108, 130, 155, 182,
                      214, 254, 300, 355, 414, 485, 568, 660, 764, 850], dtype=float)
    meshes, triangles = [], []
    for k, (axis, limit) in enumerate([(0, x0), (0, x1), (2, z0), (2, z1)]):
        edge = perimeter[perimeter[:, axis] == limit].astype(float)
        # Each kerb at the map edge has two heights at one XZ. Propagating
        # both columns would create zero-area triangles on every outer ring.
        # Keep the lower contact at the seam, under the raised verge.
        edge = edge[np.lexsort((edge[:, 1], edge[:, 2-axis]))]
        edge = edge[np.r_[True, np.diff(edge[:, 2-axis]) > 1e-5]]
        n = len(edge)
        x = edge[None, :, 0] + rings[:, None] * (edge[None, :, 0]-midx) / ((x1-x0)*.5)
        z = edge[None, :, 2] + rings[:, None] * (edge[None, :, 2]-midz) / ((z1-z0)*.5)
        y = elevation(x, z) + .14
        y[0] = edge[:, 1]
        vertices = np.column_stack((x.ravel(), y.ravel(), z.ravel()))
        x, y, z = vertices.T
        normals = normalize(np.column_stack((elevation(x-.5, z)-elevation(x+.5, z),
                                              np.ones_like(x), elevation(x, z-.5)-elevation(x, z+.5))))
        indices = np.arange(len(vertices)).reshape(-1, n)[:-1, :-1].ravel()
        indices = (indices[:, None] + np.array([0, 1, n+1, 0, n+1, n])).reshape(-1, 3)
        face = vertices[indices]
        if np.cross(face[0, 1]-face[0, 0], face[0, 2]-face[0, 0])[1] < 0:
            indices = indices[:, ::-1]
        if np.any((x > x0) & (x < x1) & (z > z0) & (z < z1)):
            raise ValueError('Horizon extends into the playable world')
        if not np.array_equal(vertices[:n], edge):
            raise ValueError('Terrain perimeter mismatch')
        shade = .964 + .028*np.sin(.58*x+1.6*np.cos(.36*z)) + .023*np.cos(1.11*z)
        color = np.column_stack((np.outer(shade, (187, 198, 168)), np.full(len(x), 255)))
        meshes.append(dict(name=f'Smíchov outer terrain {k}', part='static', texture=GRASS,
                           positions=vertices, normals=normals, uvs=np.column_stack((x, z))/7.60,
                           colors=color, indices=indices, smoothness=.13))
        triangles.append(vertices[indices])
    return meshes, np.concatenate(triangles)


class Ground:
    """Get exact terrain limits under each footprint. The edge elevation
    controls window placement. The extrema control the basement and eaves."""
    def __init__(self, triangles):
        self.tri = triangles
        self.xy = sh.polygons(triangles[:, :, [0, 2]])
        self.search = sh.STRtree(self.xy)

    def profile(self, site):
        choices = self.search.query(site, predicate='intersects')
        if not len(choices):
            raise ValueError('No terrain under ' + str(site.centroid))
        patches = sh.intersection(self.xy[choices], site)
        if abs(sh.area(patches).sum() - site.area) > .005:
            raise ValueError('Incomplete terrain under ' + str(site.centroid))
        xz, y = self.patch_heights(choices, patches)
        edge = {}
        for point in sh.get_coordinates(site):
            i = np.argmin(((xz-point)**2).sum(axis=1))
            edge[tuple(point)] = y[i]
        return y.min(), y.max(), np.median(y), edge

    def patch_heights(self, choices, patches):
        xz, ix = sh.get_coordinates(patches, return_index=True)
        a, b, c = np.moveaxis(self.tri[choices[ix]], 1, 0)
        ax, ay, az = (b-a).T
        bx, by, bz = (c-a).T
        dx, dz = xz.T-a[:, [0, 2]].T
        y = a[:, 1]+(ay*(dx*bz-dz*bx)+by*(dz*ax-dx*az))/(ax*bz-bx*az)
        return xz, y

    def edge_profile(self, a, b):
        """Return the piecewise-linear grade along the wall, including TIN crossings."""
        line = sh.LineString([a, b])
        choices = self.search.query(line, predicate='intersects')
        patches = sh.intersection(self.xy[choices], line)
        xz, y = self.patch_heights(choices, patches)
        direction = np.asarray(b) - a
        fraction = np.clip((xz - a) @ direction / (direction @ direction), 0, 1).round(9)
        order = np.argsort(fraction)
        stations, starts = np.unique(fraction[order], return_index=True)
        if not len(stations) or stations[0] > 1e-6 or stations[-1] < 1-1e-6:
            raise ValueError(f'Incomplete terrain at return frontage {a}–{b}')
        # Prefer the higher sample where adjacent triangles meet.
        return stations, np.maximum.reduceat(y[order], starts)


def tint(rgb, amount):
    return tuple(min(255, max(0, round(c*amount))) for c in rgb)


class Batch:
    def __init__(self, name, texture):
        self.name, self.texture = name, texture
        self.xyz, self.uv, self.n, self.rgb, self.index = [], [], [], [], []
        self.plot_starts = []

    def wall(self, a, b, y0, y1, region, color, u0, u1, floors=1, row=None):
        start, end = REGIONS['flats' if region == 'plaster' else region]
        if region in ('flats', 'plaster'):
            if row is None:
                start = end - 264*floors
            else:
                start += 264*row
                end = start + 264
        if region == 'plaster':
            # Sample the uninterrupted plaster beside the opening in this bay.
            u0, u1 = u0+12/SIZE, u0+52/SIZE
            start, end = start+32, end-32
        v0, v1 = 1-(end-4)/SIZE, 1-(start+4)/SIZE
        x, z = a
        px, pz = b
        dx, dz = px-x, pz-z
        length = math.hypot(dx, dz)
        if length < .001 or y1-y0 < .001:
            return
        i = len(self.xyz)
        self.xyz.extend([(x, y0, z), (x, y1, z), (px, y1, pz), (px, y0, pz)])
        self.n.extend([(dz/length, 0, -dx/length)]*4)
        self.uv.extend([(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
        self.rgb.extend([(*color, 255)]*4)
        self.index.extend([i, i+1, i+2, i, i+2, i+3])

    def triangle(self, xyz, uv, rgb):
        i = len(self.xyz)
        self.xyz.extend(xyz)
        self.uv.extend(uv)
        # Fill flat normals for caps and roof slopes together in finish().
        self.n.extend([(0, 0, 0)]*3)
        self.rgb.extend([(*rgb, 255)]*3)
        self.index.extend([i, i+1, i+2])

    def finish(self):
        points = np.asarray(self.xyz, dtype='<f4')
        normals = np.asarray(self.n, float)
        index = np.reshape(self.index, (-1, 3))
        tri = points[index].astype(float)
        cross = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
        good = np.linalg.norm(cross, axis=1) > 1e-6
        index, cross = index[good], cross[good]
        fill = ~np.any(normals[index[:, 0]], axis=1)
        if fill.any():
            normals[index[fill]] = normalize(cross[fill])[:, None, :]
        keep, inv = np.unique(index.ravel(), return_inverse=True)
        mesh = dict(name=self.name, part='static', texture=self.texture,
                    positions=points[keep], normals=normals[keep], uvs=np.asarray(self.uv)[keep],
                    colors=np.asarray(self.rgb)[keep], indices=inv, smoothness=.19)
        if self.texture == WALL and len(index) >= distance_batches.LARGE_BLOCK:
            # Find the original building even when a degenerate face was discarded.
            starts = np.asarray(self.plot_starts)
            owners = np.searchsorted(starts[:, 0], np.flatnonzero(good), side='right') - 1
            mesh['plots'] = (starts[:, 1:], owners)
        return mesh


def garage_on_bank(tile, a, b, low, high, ground, top, color, u0, u1):
    """Keep the two estimated bays on the short west approach only."""
    dx, dz = b[0]-a[0], b[1]-a[1]
    width = math.hypot(dx, dz)
    tx, tz = dx/width, dz/width

    def trim(x0, x1, base, head, depth, pigment):
        # Closed relief against the plaster, inside the existing 79 mm wall.
        def corner(x, d):
            return (a[0]+tx*x+tz*d, a[1]+tz*x-tx*d)
        p, q = corner(x0, 0), corner(x1, 0)
        r, s = corner(x1, depth), corner(x0, depth)
        for start, end in ((p, s), (s, r), (r, q)):
            tile.wall(start, end, base, head, 'zinc', pigment, 0, .13)
        for y, ring in ((head, (p, q, r, s)), (base, (p, s, r, q))):
            for i in (1, 2):
                points = [(x, y, z) for x, z in (ring[0], ring[i], ring[i+1])]
                tile.triangle(points, [(0, .006), (.1, .006), (.1, .011)], pigment)

    trim(.012, width-.012, top-.072, top+.015, .062, (113, 109, 96))
    if dz / width > -.85:
        # A masonry base is exposed where the terrain drops behind the
        # garage. Keep the side and rear walls clear of false entrances.
        tile.wall(a, b, low-.65, high+.18, 'stone', tint(color, .81), u0, u1)
        tile.wall(a, b, high+.18, top, 'zinc', color, u0, u1)
        for centre in (width*.25, width*.75):
            for i in range(4):
                y = high + 1.94 + i*.079
                trim(centre-.31, centre+.31, y, y+.059, .037, (91, 91, 85))
        return

    mid = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    lintel = high + 2.59
    for i, (start, end) in enumerate(((a, mid), (mid, b))):
        # A door covers 205 of the 240 sampled texels. The bottom nine
        # texels form its sill. Step once at the centre post across the grade.
        sill = ground[a] + (ground[b]-ground[a])*(i+1)/2 - .05
        left, right = u0 + i/8, u0 + (i+1)/8
        tile.wall(start, end, low-.65, sill, 'stone', tint(color, .81), left, right)
        tile.wall(start, end, sill, lintel, 'garage', color, left, right)
    for post in (.083, width*.5, width-.083):
        trim(post-.07, post+.07, high-.16, lintel, .054, tint(color, 1.13))
    tile.wall(a, b, lintel, lintel+.12, 'eave', tint(color, .83), u0, u1)
    tile.wall(a, b, lintel+.12, top, 'zinc', color, u0, u1)


class District:
    """Batch by northing, splitting around the river-facing side of town."""
    def __init__(self, sites, ground):
        self.group = defaultdict(list)
        self.ground = ground
        self.sites = sites
        self.return_area = distance_return.frontage_area()
        self.known = np.array([(site.centroid.x, site.centroid.y, site.area, record['height'])
                               for record, site in sites if record['height'] > 0])
        self.measured = measured_tops()

    def batch(self, tile, point):
        sector = (math.floor((point.y+2420)/520), int(point.x > -22), tile)
        choices = self.group[sector]
        if not choices or len(choices[-1].xyz) > 54800:
            name = ('Roof' if tile else 'Block') + f' {sector[0]} {sector[1]} {len(choices)}'
            choices.append(Batch(name, TILE if tile else WALL))
        batch = choices[-1]
        if not tile:
            batch.plot_starts.append((len(batch.index)//3, point.x, point.y))
        return batch

    def height(self, record, site):
        if record['height'] > 0:
            return record['height']
        # The source records zero if the tile contains no height.
        # Estimate using the seven closest similarly sized neighbours.
        x, z, area, h = self.known.T
        score = np.hypot(x-site.centroid.x, z-site.centroid.y) + 108*np.abs(np.log(area/site.area))
        return float(np.median(h[np.argsort(score)[:7]]))

    def house(self, record, site):
        rng = random.Random(record['id'])
        tile = self.batch(False, site.centroid)
        low, high, grade, ground = self.ground.profile(site)
        near_return = self.return_area.intersects(site)
        measured = self.measured.get(record['id'])
        height = measured[0] if measured else self.height(record, site)
        shed = height < 6.2 or site.area < 46
        ground_floor = 'garage' if shed else 'entry'
        # These two mapped outlines sit above a steep lawn with no mapped
        # drive. Do not infer vehicle access from building size alone.
        if record['id'] in SOUTH_HILL_WINDOW_FRONTS:
            ground_floor = 'flats'
        modern = site.area > 1280 or (site.area > 390 and rng.random() < .32)
        paint = tuple(bytes.fromhex(rng.choice(PALETTE)))
        rect = site.minimum_rotated_rectangle
        corners = np.array(rect.exterior.coords)
        edges = np.diff(corners, axis=0)
        lengths = np.linalg.norm(edges, axis=1)
        along = edges[lengths.argmax()] / max(lengths)
        across = np.array([along[1], -along[0]])
        centre = corners[:-1].mean(axis=0)
        half = min(lengths)*.5
        pitched = (not modern and not site.interiors and site.area/rect.area > .77 and
                   half > 2.4 and rng.random() < (.48 if shed else .81))
        rise = min(3.55, .46*half, .205*height) if pitched else 0
        eave = max(high+2.36, grade+height-rise)
        if measured:
            # The measured eave and roof replace the tile height. The random
            # pitch draw above still runs, so later draws stay the same.
            top, gutter = measured
            pitched, rise = top-gutter > .5, top-gutter
            eave = max(high+2.36, grade+gutter)
            if not pitched:
                rise = 0
        if record['id'] == BANK_GARAGE:
            # There is no source height for this garage. Use a single bay
            # plus lintel and coping on the street side of this falling lot.
            eave = high + 3.19
        if eave <= high or low > grade:
            raise ValueError('Ground intersects a roof')

        def signed(a):
            return (a[0]-centre[0])*across[0]+(a[1]-centre[1])*across[1]

        def ridge(a):
            return eave + rise*max(0, 1-abs(signed(a))/half)

        def meet(a, b):
            da, db = signed(a), signed(b)
            if da*db < -1e-9:
                k = da/(da-db)
                return (a[0]+k*(b[0]-a[0]), a[1]+k*(b[1]-a[1]))
            return None

        def xyz(a, y):
            return (a[0], y, a[1])

        for ring in [site.exterior, *site.interiors]:
            u0 = rng.randrange(8)/8
            points = list(ring.coords)
            for a, b in zip(points, points[1:]):
                width = math.dist(a, b)
                bays = max(1, round(width/3.25))
                u1 = u0+bays/8
                toe = min(eave-2.27, .5*(ground[a]+ground[b])+.105)
                top = eave-.21
                # A continuous masonry foot follows the exposed basement
                # on side streets. Gently shade cross walls for definition.
                shade = .928 + .066*(b[1]-a[1])/width + .016*rng.random()
                color = tint(paint, shade)
                if record['id'] == BANK_GARAGE:
                    garage_on_bank(tile, a, b, low, high, ground, top, color, u0, u1)
                elif record['id'] == BANK_HOUSE and not measured:
                    # The house has one recorded level. Keep the windows on
                    # one datum as the garden falls four metres to the east.
                    tile.wall(a, b, low-.65, high+.12, 'stone', tint(color, .81), u0, u1)
                    tile.wall(a, b, high+.12, top, 'flats', color, u0, u1)
                elif near_return:
                    sill = min(eave-2.27, grade+.14)
                    distance_return.frontage(tile, a, b, self.ground.edge_profile(a, b),
                                             width, bays, sill, top, color, tint(color, .81),
                                             u0, modern, site.area < 46)
                else:
                    tile.wall(a, b, low-.65, toe, 'stone', tint(color, .81), u0, u1)
                    floors = max(1, int(round((top-toe)/3.12)))
                    h = (top-toe)/floors
                    if width < 1.47:
                        tile.wall(a, b, toe, top, 'zinc', color, u0, u1)
                    else:
                        tile.wall(a, b, toe, toe+h, ground_floor, color, u0, u1)
                        floor = 1
                        while floor < floors:
                            count = min(1 if modern else 4, floors-floor)
                            tile.wall(a, b, toe+h*floor, toe+h*(floor+count),
                                      'office' if modern else 'flats', color, u0, u1, count)
                            floor += count
                tile.wall(a, b, top, eave, 'eave', tint(paint, 1.05), u0, u1)
                u0 = u1
                if not pitched:
                    continue
                crossing = meet(a, b)
                segments = [(a, b)] if crossing is None else [(a, crossing), (crossing, b)]
                for p, q in segments:
                    y0, y1 = ridge(p), ridge(q)
                    if y0-eave > .0001:
                        tile.triangle([xyz(p, eave), xyz(p, y0), xyz(q, y1)],
                                      [(0, .009), (0, .013), (.14, .013)], color)
                    if y1-eave > .0001:
                        tile.triangle([xyz(p, eave), xyz(q, y1), xyz(q, eave)],
                                      [(0, .009), (.14, .013), (.14, .009)], color)

        # Constrained triangles leave courtyard openings intact. Cut the
        # roof along its true local ridge, closing both gables above.
        roof = self.batch(True, site.centroid) if pitched else tile
        pigment = tint((236, 214, 195) if pitched else COURSE, rng.uniform(.78, 1.04))

        covered = 0.

        def panel(points):
            nonlocal covered
            if len(points) < 3:
                return
            a = points[0]
            for i in range(1, len(points)-1):
                b, c = points[i:i+2]
                if (b[0]-a[0])*(c[1]-a[1]) > (b[1]-a[1])*(c[0]-a[0]):
                    b, c = c, b
                covered += .5*((b[1]-a[1])*(c[0]-a[0]) - (b[0]-a[0])*(c[1]-a[1]))
                if pitched:
                    vertices = [xyz(v, ridge(v)) for v in (a, b, c)]
                    uv = [((v[0]*along[0]+v[1]*along[1])/3.6, -abs(signed(v))/3.6) for v in (a, b, c)]
                else:
                    vertices = [xyz(v, eave) for v in (a, b, c)]
                    uv = [(0, .008), (.4, .005), (.43, .013)]
                roof.triangle(vertices, uv, pigment)

        for piece in sh.get_parts(sh.constrained_delaunay_triangles(site)):
            points = list(piece.exterior.coords)[:-1]
            if not pitched:
                panel(points)
                continue
            left, right = [], []
            for p, q in zip(points, points[1:]+points[:1]):
                d = signed(p)
                if d <= 1e-7:
                    left.append(p)
                if d >= -1e-7:
                    right.append(p)
                split = meet(p, q)
                if split:
                    left.append(split)
                    right.append(split)
            panel(left)
            panel(right)
        if abs(covered-site.area) > .001:
            raise ValueError('Incomplete roof on ' + record['id'])

    def build(self):
        for record, site in self.sites:
            if record['id'] not in PROMOTED:  # drawn as a full house by Houses.bytes
                self.house(record, site)
        return [batch.finish() for group in self.group.values() for batch in group]


def validate(meshes):
    for mesh in meshes:
        p = np.asarray(mesh['positions'], dtype='<f4')
        n = np.asarray(mesh['normals'], dtype='<f4')
        idx = np.asarray(mesh['indices']).reshape(-1, 3)
        if len(p) > 65535 or not np.allclose(np.linalg.norm(n, axis=1), 1, atol=1e-5):
            raise ValueError('Invalid normals or batch size in ' + mesh['name'])
        face = p[idx].astype(float)
        cross = np.cross(face[:, 1]-face[:, 0], face[:, 2]-face[:, 0])
        if not np.all(np.sum(cross*n[idx[:, 0]], axis=1) > 0):
            raise ValueError('Invalid winding in ' + mesh['name'])


def check_packed(meshes):
    """Match the actual PD01 payload against the regenerated geometry."""
    raw = gzip.decompress((ART / 'Distance.bytes').read_bytes())
    header, size = struct.unpack_from('<4sI', raw)
    if header != b'PD01':
        raise ValueError('Expected PD01')
    offset = 8+size
    manifest = json.loads(raw[8:offset])['batches']
    formats = (('positions', '<f4'), ('normals', '<f4'), ('uvs', '<f4'),
               ('colors', 'u1'), ('indices', '<u4'))
    for mesh, packed in zip(meshes, manifest, strict=True):
        if (packed['name'] != mesh['name'] or packed['part'] != 'static' or
                packed['texture'] != mesh.get('texture', '') or
                packed['mode'] != mesh.get('mode', 'solid') or
                packed['doubleSided'] != bool(mesh.get('doubleSided', False)) or
                packed['smoothness'] != float(mesh.get('smoothness', .24)) or
                packed['metallic'] != float(mesh.get('metallic', 0)) or
                packed['hasUV'] != (mesh.get('uvs') is not None) or
                packed['hasColor'] != (mesh.get('colors') is not None) or
                packed['nv'] != len(mesh['positions']) or packed['ni'] != np.size(mesh['indices'])):
            raise ValueError('Stale PD01 batch ' + mesh['name'])
        if mesh.get('texture'):
            texture = RES.parent / mesh['texture']
            if not any(texture.with_suffix(suffix).is_file() for suffix in ('.png', '.jpg')):
                raise ValueError('Missing texture ' + str(texture))
        for key, dtype in formats:
            if key in ('uvs', 'colors') and mesh.get(key) is None:
                continue
            source = np.asarray(mesh[key], dtype=dtype).ravel()
            target = np.frombuffer(raw, dtype, len(source), offset)
            if not np.array_equal(source, target):
                raise ValueError(f'PD01 {key} mismatch in {mesh["name"]}')
            offset += source.nbytes
    if offset != len(raw):
        raise ValueError('Trailing bytes in Distance.bytes')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--linked', action='store_true', help='Require walls in Ground.bytes')
    cli.add_argument('--check', action='store_true', help='Check sources without writing the pack')
    args = cli.parse_args()
    state = Clearance()
    plots = verified(state, check=True, linked=args.linked)
    meshes, _ = fringe(state.perimeter)
    scenery, cut, _ = south.build(meshes[2], plots)
    sides = [mesh['positions'][mesh['indices']] for i, mesh in enumerate(meshes) if i != 2]
    terrain = Ground(np.concatenate([*sides, cut, state.terrain]))
    meshes.extend(scenery)
    meshes.extend(District(plots, terrain).build())
    meshes = list(distance_batches.batch(meshes))
    validate(meshes)
    if not args.check:
        paint()
        write_pack(ART / 'Distance.bytes', meshes)
    check_packed(meshes)
    print(f'{len(meshes)} batches and {sum(np.size(m["indices"]) for m in meshes)//3:,} valid triangles.')


if __name__ == '__main__':
    main()
