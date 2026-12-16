"""Bake the Smíchov tree and shrub layer. The source points are OpenStreetMap
contributors' work (ODbL), via Protomaps. See data/SURROUNDINGS.md for provenance.
Species, planting between recorded trees and all materials are procedural.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import argparse
import json
from math import cos, sin, sqrt, pi, tau, floor, hypot
import random

import numpy as np
import shapely as sh

from geometry import DATA, RES, elevation, samples, write_pack
from surfaces import make_layers, CURB, layer, polygon
from street import tiles, triangles


@dataclass
class Plant:
    x: float
    z: float
    distance: float
    station: float
    species: str
    zone: str
    height: float
    width: float
    radius: float
    tier: int
    seed: int
    y: float = 0
    slope_x: float = 0
    slope_z: float = 0


class TreeGrid:
    """Reject closely spaced trunks before generating any triangles."""
    def __init__(self):
        self.bins = defaultdict(list)

    def place(self, x, z, spacing):
        i, j = floor(x / 8), floor(z / 8)
        for u in range(i - 1, i + 2):
            for v in range(j - 1, j + 2):
                for a, b, d in self.bins.get((u, v), ()):
                    if hypot(x - a, z - b) < (spacing + d) * .5:
                        return False
        self.bins[i, j].append((x, z, spacing))
        return True


# Average *candidate* spacing area in square metres before rejecting overlaps.
# Grass within a residential block is mostly kept open. Dense scrub and forest
# have a middle layer of lower branches and understorey.
DENSITIES = {
    'forest': (32, 85), 'park': (70, 165), 'scrub': (155, 32),
    'garden': (106, 52), 'grass': (195, 205), 'meadow': (245, 300),
    'grassland': (275, 93), 'allotments': (141, 54),
    'village_green': (102, 91), 'residential': (246, 165),
    'verge': (1150, 425),
}


def siting():
    layers = make_layers()
    path = sh.LineString(samples()[:, [1, 3]])
    furniture = layer('furniture')
    mapped = [p for p in furniture if p['kind'] == 'tree']
    structures = [polygon(p) for p in layer('buildings') + layer('parts')]
    walls = sh.STRtree(structures)
    fixtures = sh.MultiPoint([(p['x'], p['z']) for p in furniture if p['kind'] != 'tree'])
    blocked = [layers['road'].buffer(.38, quad_segs=3), layers['gravel'].buffer(.32),
               sh.union_all(structures).buffer(1.1, quad_segs=3), fixtures.buffer(1., quad_segs=4),
               path.buffer(3.9)]
    valid = sh.union(layers['sidewalk'], layers['grass'])
    grass = layers['grass'].buffer(-.42, quad_segs=3)
    # Restrict scattering to the mapped corridor. Rail yards, sports grounds,
    # tram platforms and the entrance to Zlatý Anděl are deliberately kept clear.
    corridor = path.buffer(140, quad_segs=8)
    zones = defaultdict(list)
    for region in layer('landuse'):
        zones[region['kind']].append(polygon(region))
    no_fill = sh.union_all([p for k in ('platform', 'playground', 'railway', 'commercial',
                                         'pedestrian', 'industrial', 'school') for p in zones[k]])
    for geometry in [*blocked, valid, grass, corridor, no_fill]:
        sh.prepare(geometry)

    def safe(x, z):
        return sh.contains_xy(valid, x, z) and not any(sh.intersects_xy(p, x, z) for p in blocked)

    grid = TreeGrid()
    rng = random.Random(490620)
    plants = []
    moves = []
    missed = []

    def add(x, z, zone, shrub=False):
        pos = sh.Point(x, z)
        distance = path.distance(pos)
        station = path.project(pos)
        wall = structures[walls.nearest(pos)].distance(pos)
        if shrub:
            species = 'shrub'
            height = rng.uniform(.53, 1.8) * (1 if zone == 'scrub' else .80)
            width = min(height * rng.uniform(.72, 1.25), wall * .81)
            radius, tier = 0, int(distance < 38)
        else:
            wood = zone in ('forest', 'park')
            dense = zone in ('garden', 'scrub', 'allotments', 'residential')
            needle = .19 if wood else .24 if dense else 0
            chance = rng.random()
            species = 'spruce' if chance < needle else 'acacia' if chance < .53 else 'linden'
            if zone == 'mapped':
                # The aligned trees in front of the shops have high crowns and
                # narrow trunks. Their species and age are estimates.
                species = 'linden' if station < 270 or rng.random() < .72 else 'acacia'
                height = rng.uniform(7.5, 11.7)
            elif wood:
                height = rng.uniform(9.4, 17.8)
            else:
                height = rng.uniform(5.2, 10.2) if dense else rng.uniform(6.6, 12.6)
            if species == 'spruce':
                height *= 1.14
            width = height * (rng.uniform(.14, .21) if species == 'spruce' else rng.uniform(.246, .355))
            width = min(width, .82 * wall, 2.85 if zone == 'mapped' else 5.25)
            height = min(height, width * (7.5 if species == 'spruce' else 4.7))
            if height < 4.2:
                return
            radius = min(.30, max(.096, height * rng.uniform(.014, .022)))
            tier = 2 if distance < 20 else 1 if distance < 53 else 0
        plants.append(Plant(float(x), float(z), distance, station, species, zone,
                            height, width, radius, tier, rng.getrandbits(32)))

    def shifts():
        yield 0., 0.
        for n in range(1, 10):
            for j in range(16):
                yield .2*n*cos(tau*j/16), .2*n*sin(tau*j/16)

    # Guard the modelled road first. The carriageway widths are approximated,
    # so a few mapped points sit in the asphalt. Move an affected point only
    # onto a safe verge nearby, otherwise leave it out.
    for p in mapped:
        for dx, dz in shifts():
            x, z = p['x'] + dx, p['z'] + dz
            if safe(x, z) and grid.place(x, z, 1.95):
                add(x, z, 'mapped')
                moves.append(hypot(dx, dz))
                break
        else:
            missed.append(p['id'])

    # Seed points without a visible grid. Ground cover comes from the tiles.
    # A planting candidate never uses the roadway or a walking surface.
    random_points = np.random.default_rng(374221)
    xmin, zmin, xmax, zmax = corridor.bounds
    area = (xmax - xmin) * (zmax - zmin)
    count = int(area / 14)
    x, z = random_points.uniform([xmin, zmin], [xmax, zmax], (count, 2)).T
    free = sh.contains_xy(corridor, x, z) & sh.contains_xy(grass, x, z) & ~sh.intersects_xy(no_fill, x, z)
    for mask in blocked:
        free &= ~sh.intersects_xy(mask, x, z)
    x, z = x[free], z[free]
    names = np.full(len(x), 'verge', dtype='U18')
    for zone in reversed(DENSITIES):
        if not zones[zone]:
            continue
        shape = sh.union_all(zones[zone])
        sh.prepare(shape)
        names[sh.contains_xy(shape, x, z)] = zone
    probability = random_points.random(len(x))
    for shrub in (False, True):
        for cx, cz, key, probability_value in zip(x, z, names, probability):
            zone = str(key)
            tree_density, shrub_density = DENSITIES[zone]
            t = area / (tree_density * count)
            if shrub:
                if not t < probability_value <= t + area / (shrub_density * count):
                    continue
                if grid.place(cx, cz, 1.3):
                    add(cx, cz, zone, True)
            elif probability_value <= t:
                spacing = 4.1 if zone == 'forest' else 4.9 if zone in ('park', 'scrub') else 5.7
                if grid.place(cx, cz, spacing):
                    add(cx, cz, zone)
    hedge_rows(plants, grid, layers, path, walls, blocked, no_fill)
    ground_roots(plants, layers, path)
    if sum(p.zone == 'mapped' for p in plants) != len(moves):
        raise ValueError('Mapped point lost')
    print(f'Mapped {len(mapped)}, exact {moves.count(0)}, nudged {len(moves) - moves.count(0)}, '
          f'largest displacement {max(moves):.2f} m, omitted {missed}', flush=True)
    print('Species', dict(Counter(p.species for p in plants)))
    print('Trees by distance tier', dict(Counter(p.tier for p in plants if p.radius)))
    print('Hedge plants', sum(p.zone == 'hedge' for p in plants))
    print('Trees by land cover', dict(Counter(p.zone for p in plants if p.radius)))
    return plants


def hedge_rows(plants, grid, layers, path, walls, blocked, no_fill):
    """Short runs of shrubs along residential lawns, clear of driveways.

    Sample the inward grass contour. The same polygon contains gaps cut
    for each door, garage and path. Vary hedge height by nearby house.
    """
    rings = sh.get_rings(sh.get_parts(layers['grass'].buffer(-.89, quad_segs=3)))
    positions = []
    for ring in rings:
        if ring.length < 4 or path.distance(ring) > 27:
            continue
        coords = sh.get_coordinates(ring)
        delta = np.diff(coords, axis=0)
        along = np.r_[0, np.cumsum(np.hypot(*delta.T))]
        interval = np.arange(.45, along[-1]-.31, .79)
        positions.append(np.array([np.interp(interval, along, u) for u in coords.T]))
    if not positions:
        return
    x, z = np.hstack(positions)
    band = path.buffer(27)
    sh.prepare(band)
    free = sh.contains_xy(band,x,z) & ~sh.intersects_xy(no_fill,x,z)
    for mask in blocked:
        free &= ~sh.intersects_xy(mask,x,z)
    points = sh.points(x[free], z[free])
    nearest = walls.nearest(points)
    setbacks = sh.distance(walls.geometries[nearest], points)
    along = sh.line_locate_point(path, points)
    for point, owner, setback, station in zip(points, nearest, setbacks, along):
        if station < 640 or setback > 11.2:
            continue
        x, z = point.x, point.y
        # Leave some gardens unenclosed. Gaps follow the paving and a slow
        # spatial variation so a single yard does not get a continuous wall.
        phase = int(owner)*2.399963
        if sin(phase) < -.27 or sin(.45*x+.46*z+phase) < -.55:
            continue
        if not grid.place(x,z,.62):
            continue
        height = .93 + .22*cos(phase) + .075*sin(1.02*z-1.6*x)
        width = .77 + .05*sin(x+z)
        seed = (round(x*100)*61343 + round(z*100)*35971) & 0xffffffff
        plants.append(Plant(x,z,path.distance(point),float(station),'shrub','hedge',
                            height,width,0,1,seed))


def ground_roots(plants, layers, path):
    """Anchor roots to each rendered triangle on the graded hillside.

    Sampling the source height field alone can leave a shrub hovering between
    the six-metre grid vertices. Repeat the two relevant triangulations from
    street.py here so this bake can run before Ground.bytes is assembled.
    """
    faces = []
    for tile in tiles():
        near = sh.distance(path, sh.box(*tile)) < 170
        for key in ('sidewalk', 'grass'):
            xz = triangles(layers[key], tile, near)
            if xz is not None:
                faces.append(xz)
    xz = np.vstack(faces).astype(float)
    i, y, slope_x, slope_z = root_samples(plants, xz)
    for k, height, gx, gz in zip(i, y, slope_x, slope_z):
        plants[k].y = float(height)
        plants[k].slope_x = float(gx)
        plants[k].slope_z = float(gz)


def root_samples(plants, xz, heights=None):
    index = sh.STRtree(sh.polygons(xz))
    coords = np.array([(p.x,p.z) for p in plants],dtype='<f4').astype(float)
    i, j = index.query(sh.points(coords), predicate='intersects')
    if len(np.unique(i)) != len(plants):
        raise ValueError('Plant root outside the rendered ground')
    tri = xz[j]
    if heights is None:
        h = (elevation(tri[:,:,0],tri[:,:,1])+CURB).astype('<f4').astype(float)
    else:
        h = heights[j]
    x, z = (coords[i]-tri[:,0]).T
    ax, az = (tri[:,1]-tri[:,0]).T
    bx, bz = (tri[:,2]-tri[:,0]).T
    ay, by = h[:,1]-h[:,0], h[:,2]-h[:,0]
    det = ax*bz - az*bx
    slope_x = (ay*bz-az*by)/det
    slope_z = (ax*by-ay*bx)/det
    y = h[:,0] + x*slope_x + z*slope_z
    if not np.all(np.isfinite(y)):
        raise ValueError('Invalid surface height')
    return i, y, slope_x, slope_z


def trunk_boxes(plants):
    trunks = [[round(p.x, 3), round(p.z, 3), round(p.radius, 4), round(p.radius, 4), 0]
              for p in plants if p.radius]
    x, z, w, d, _ = np.asarray(trunks).T
    boxes = sh.box(x-w, z-d, x+w, z+d)
    layers = make_layers()
    path = sh.LineString(samples()[:, [1, 3]])
    clearance = np.min(sh.distance(boxes, path))
    if sh.intersects(layers['road'], boxes).any() or clearance < 3.5:
        raise ValueError('Trunk inside a road')
    walls = sh.union_all([polygon(p) for p in layer('buildings') + layer('parts')])
    if sh.intersects(walls, boxes).any():
        raise ValueError('Trunk inside a building')
    print(f'Minimum trunk clearance to route {clearance:.2f} m')
    return trunks


def check_ground(plants, trunks):
    """Verify the installed PG01 after the street and fixture passes."""
    import gzip
    import struct

    if layer('foliage-collisions') != trunks:
        raise ValueError('Trunk placements changed. Rebuild foliage, fixtures and street.')
    faces = []
    with gzip.open(RES/'Ground.bytes') as fp:
        magic, groups, count = struct.unpack('<4sII',fp.read(12))
        if magic != b'PG01':
            raise ValueError('Unexpected ground format')
        for _ in range(groups):
            surface, n = struct.unpack('<BI',fp.read(5))
            vertices = np.frombuffer(fp.read(n*36), dtype='<f4').reshape(n,3,3)
            if surface in (2,3):
                faces.append(vertices)
        obstacles = np.frombuffer(fp.read(),dtype='<f4').reshape(count,5)
    # Other producers can append obstacles after the tree layer.
    all_boxes = Counter(tuple(box) for box in obstacles)
    expected = Counter(tuple(box) for box in np.asarray(trunks,dtype='<f4'))
    if expected - all_boxes:
        raise ValueError('Ground.bytes is missing the current trunk boxes. Rebuild the street.')
    xyz = np.vstack(faces).astype(float)
    i, y, _, _ = root_samples(plants, xyz[:,:,[0,2]], xyz[:,:,1])
    error = np.max(np.abs(np.array([p.y for p in plants])[i]-y))
    print(f'Checked {len(plants)} roots and {len(trunks)} boxes, maximum height error {error:.6f} m')
    if error > .001:
        raise ValueError('Plant root heights disagree with Ground.bytes')


def shade(rgb, value):
    return tuple(min(255, max(0, int(c * value))) for c in rgb)


class Sprays:
    """Paint individual leaves on branching stems in a 4 × 4 cutout sheet.
    Each cell has its own architecture, lighting variation and mip-safe inset.
    """
    def __init__(self, tile):
        from PIL import Image, ImageDraw
        self.tile = tile
        self.r = random.Random(8903 + 2027 * tile)
        self.image = Image.new('RGBA', (1408, 1408))
        self.draw = ImageDraw.Draw(self.image)

    @staticmethod
    def p(x, y):
        return 2*x + 192, 2*y + 192

    def twig(self, a, b, width, tint):
        self.draw.line([self.p(*a), self.p(*b)], tint, width=max(1, round(2*width)))

    def leaf(self, x, y, theta, length, medium, lime):
        # The two sides of the leaf catch slightly different amounts of light.
        rng = self.r
        v, w = cos(theta) * length, sin(theta) * length
        aspect = rng.uniform(.26, .49) if lime else rng.uniform(.19, .29)
        u, t = -w * aspect, v * aspect
        a, b = self.p(x, y), self.p(x+v, y+w)
        span = rng.uniform(.78, 1.13)
        pigment = shade(medium, rng.uniform(.67, 1.32))
        for sign in (-1, 1):
            ux, uy = sign * u, sign * t
            inner = .045 if lime else .28
            ratio = .82 if lime else .76
            self.draw.polygon([a, self.p(x+inner*v+.75*ux, y+inner*w+.75*uy),
                               self.p(x+.43*v+ux, y+.43*w+uy),
                               self.p(x+ratio*v+.52*ux, y+ratio*w+.52*uy), b],
                              pigment if sign < 0 else shade(pigment, span))
        if length > 14:
            self.draw.line([a, self.p(x+.79*v, y+.79*w)], fill=shade(pigment, 1.19))

    def clump(self, x, y, size, tint, lime, scale, flowers):
        r = self.r
        base = (x*.93+18, y+size*.61)
        for k in range(12 if lime else 10):
            a = k * 2.4 + r.uniform(-.35, .35)
            b = a + r.uniform(-.35, .35)
            px, py = x+size*cos(a)*r.uniform(.35, .95), y+size*sin(a)*r.uniform(.4, 1.)
            end = (px, py)
            self.twig(base, end, .83*scale, (101, 96, 53))
            if lime:
                for j in range(11):
                    angle = b + j*2.39
                    radial = r.uniform(0, size*.36)
                    self.leaf(px + radial*cos(angle), py + radial*sin(angle),
                              angle, scale*r.uniform(9, 20), tint, True)
            else:
                # A black locust leaf is a pair of rows of small oval leaflets.
                anchor = px-.57*size*cos(b), py-.57*size*sin(b)
                self.twig(anchor, end, .86*scale, (101, 113, 48))
                for j in range(7):
                    tx, ty = px-.10*size*j*cos(b), py-.10*size*j*sin(b)
                    for sign in (-1,1):
                        self.leaf(tx, ty, b+sign*r.uniform(.94,1.45), scale*r.uniform(11,22), tint, False)
                self.leaf(px,py,b,16*scale,tint,False)
            if flowers and r.random() < .16:
                for h in range(14):
                    cx = px + r.uniform(-4,4) + sin(h*.5)*2
                    cy = py + h*scale + r.uniform(-2,2)
                    self.draw.ellipse([self.p(cx-1.6,cy-1.6),self.p(cx+1.6,cy+1.6)],
                                      fill=shade((230,225,171),r.uniform(.74,1.09)))

    def broadleaf(self):
        r, tile = self.r, self.tile
        lime = tile in (0,1,4,5,12,15)
        shrub = tile in (12,13)
        whole = 4 <= tile < 8
        scale = .69 if whole else 1.25 if shrub else 1.
        color = ((119,149,58) if lime else (132,158,78))
        if shrub:
            color = (97,133,66) if tile==12 else (142,154,69)
        count = 62 if whole else 27 if shrub else 37
        cells = []
        # Golden-angle lobes avoid a radial ring or an obvious rectangular edge.
        for i in range(count):
            angle = i * 2.399963 + r.uniform(-.22,.22)
            reach = sqrt(i/count) * r.uniform(.81, 1.09)
            x = 256 + 188*cos(angle)*reach
            y = 247 + 154*sin(angle)*reach
            if tile == 15:
                y = 256 + 188*sin(angle)*reach
            elif not whole and not shrub:
                y += .002 * (x-256)**2
            span = r.uniform(42,64) * scale
            # Darker lower and interior clusters suggest occlusion. The
            # directional highlights on individual leaves survive up close.
            depth = r.uniform(.74, 1.15) - (y-255)*.00072
            base = (256,490) if not shrub else (256+(x-256)*.74,475)
            joint = (256+(x-256)*r.uniform(.24,.56), 215+.56*y)
            if tile != 15:
                self.twig(base,joint,3.8*scale,(92,74,50))
                self.twig(joint,(x,y+.6*span),2*scale,(116,100,66))
            cells.append((depth,x,y,span))
        for depth,x,y,span in sorted(cells):
            self.clump(x,y,span,shade(color,depth),lime,scale,tile in (3,7,13))

    def spruce(self):
        r, whole = self.r, self.tile in (10,11)
        base = (69,103,63) if self.tile % 2 == 0 else (88,121,84)
        self.twig((256,30),(256,490),4,(87,74,58))
        count = 24 if whole else 10
        for row in reversed(range(count)):
            v = row / count
            y = 40 + 365*v
            for sign in (-1,1):
                reach = (34 + 181*(v if whole else sin(2.4*v))) * r.uniform(.8,1.08)
                previous = (256,y)
                for i in range(1,25):
                    t = i/24
                    x = 256 + reach*sign*t
                    z = y + (250 if whole else -165)*t*(1.15-t)*r.uniform(.80,1.1)
                    self.twig(previous,(x,z),3*(1-t)+.9,(80,80,54))
                    previous = (x,z)
                    # Arching boughs carry little fans of downturned needles.
                    length = (r.uniform(29,60) if whole else r.uniform(54,85))*(1-.45*t)
                    d = r.uniform(-.8, .97) * length
                    tint = shade(base, r.uniform(.62,1.17) + .21*t)
                    for k in range(12):
                        pos = k/11
                        tx, ty = x + sign*length*pos, z + d*pos - pos*pos*length*.37
                        extent = (8 if whole else 16)*(1.2-.5*pos)
                        tip = tx + sign * extent
                        for q in (-1,1):
                            self.draw.polygon([self.p(tx,ty),self.p(tx,ty+q*extent*.35),
                                               self.p(tip,ty+q*r.uniform(.4,1.25)*extent)],
                                              shade(tint,r.uniform(.79,1.42)))
        for k in range(5):
            self.twig((256,55),(256+r.uniform(-11,11),15),2,(115,147,72))

    def tuft(self):
        r = self.r
        for i in range(255):
            x = r.gauss(256,65)
            y = r.uniform(415,478)
            dx = .75*(x-256) + r.uniform(-165,165)
            h = r.uniform(130,364)
            tone = shade((133,159,61),r.uniform(.55,1.22))
            root = (x,y)
            for k in range(1,7):
                t = k/6
                end = x + dx*t*t, y-h*t
                self.twig(root,end,6.1*(1.06-t),shade(tone,.53+.66*t))
                root = end
            if r.random() < .13:
                self.twig(root,(root[0]+dx*.12,root[1]-36),3.7,(205,181,104))

    def paint(self):
        from PIL import Image
        if self.tile in (8,9,10,11):
            self.spruce()
        elif self.tile == 14:
            self.tuft()
        else:
            self.broadleaf()
        # Generate the antialiased cell from a supersampled procedural canvas.
        cell = self.image.crop(self.image.getbbox()).resize((486,486),Image.Resampling.LANCZOS)
        ink = np.array(cell)
        ink[ink[:,:,3] == 0,:3] = (96,120,52)
        return Image.fromarray(ink)


def bark():
    """Seamless, vertically split bark with occasional blue-grey lichen."""
    from PIL import Image
    rng = np.random.default_rng(11621)
    y,x = np.mgrid[0:1024,0:512]
    x = x/512.
    y = y/1024.

    def noise(nx,ny,u=x,v=y):
        values = rng.random((ny,nx))
        i,j = np.floor(u*nx).astype('i'),np.floor(v*ny).astype('i')
        a,b = u*nx-i,v*ny-j
        a,b = a*a*(3-2*a),b*b*(3-2*b)
        def row(k):
            return values[k%ny,i%nx]*(1-a) + values[k%ny,(i+1)%nx]*a
        return row(j)*(1-b) + row(j+1)*b

    warped = x + .08*noise(6,5)+.028*noise(17,11)+.010*noise(65,49)+.004*noise(199,174)
    clefts = noise(32,12,warped) * .56 + noise(56,21,warped)*.28 + noise(130,63,warped)*.16
    ridges = (1 - np.exp(-100*(clefts-.47)**2))
    texture = .69 + .33*(ridges-.5) + .35*clefts + .38*(noise(263,130,warped)-.5)
    texture += .58 * (np.roll(ridges,1,axis=1)-np.roll(ridges,-1,axis=1))
    texture += rng.normal(0,.067,x.shape)
    moss = np.clip((noise(13,16)*.5+noise(47,76)*.32+noise(150,267)*.18-.68)*8,0,1)
    color = texture[...,None] * np.array([146,125,104])
    color += moss[...,None] * np.array([15,40,25])
    return Image.fromarray(np.uint8(np.clip(color,0,255)))


def textures():
    from PIL import Image
    RES.mkdir(parents=True, exist_ok=True)
    atlas = Image.new('RGBA',(2048,2048),(96,120,52,0))
    coverage = []
    for i in range(16):
        tile = Sprays(i).paint()
        coverage.append(round(float(np.mean(np.asarray(tile)[...,3] >= .47*255)),3))
        atlas.paste(tile, ((i % 4)*512+13, (i//4)*512+13))
    print('Cutout coverage', coverage)
    atlas.save(RES/'LeafCanopy.png', compress_level=8)
    bark().save(RES/'LeafBark.png', compress_level=8)


UP = (0., 1., 0.)


def add(a, b, weight=1.):
    return a[0]+b[0]*weight, a[1]+b[1]*weight, a[2]+b[2]*weight


def scale(a, weight):
    return a[0]*weight, a[1]*weight, a[2]*weight


def cross(a, b):
    return a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]


def length(a):
    return sqrt(a[0]*a[0] + a[1]*a[1] + a[2]*a[2])


def unit(a):
    return scale(a, 1/length(a))


def direction(angle):
    return cos(angle), 0., sin(angle)


def basis(t):
    # The cross product of these two radial vectors points along the branch.
    ref = UP if abs(t[1]) < .91 else (0., 0., 1.)
    u = unit(cross(ref, t))
    return u, cross(t, u)


class Mesh:
    def __init__(self, station, leaves):
        self.positions, self.normals, self.uvs, self.colors, self.indices = [], [], [], [], []
        label = 'LeafCanopy' if leaves else 'LeafBark'
        self.info = dict(name=f'{label}_{station:04d}', texture=f'Smichov/{label}',
                         mode='cutout' if leaves else 'solid', doubleSided=leaves,
                         smoothness=.15 if leaves else .085)

    def vertex(self, point, normal, uv, color):
        self.positions.append(point)
        self.normals.append(normal)
        self.uvs.append(uv)
        self.colors.append((*color, 255))

    def quad(self, k, stride):
        self.indices.extend((k, k+1, k+stride, k+1, k+stride+1, k+stride))

    def checked(self):
        # Check the final single-precision positions. A valid twig in double
        # precision can still collapse after quantisation at the edge of town.
        p = np.asarray(self.positions, dtype='<f4')
        n = np.asarray(self.normals, dtype='<f4')
        a, b, c = np.reshape(self.indices, (-1, 3)).T
        face = np.cross(p[b]-p[a], p[c]-p[a])
        if not (np.allclose(np.linalg.norm(n, axis=1), 1.) and
                np.all((face * (n[a]+n[b]+n[c])).sum(axis=1) > 1e-8)):
            raise ValueError(f'Bad winding, normal or area in {self.info["name"]}')
        return dict(**self.info, positions=p, normals=n, uvs=self.uvs,
                    colors=self.colors, indices=self.indices)


def timber(mesh, path, radii, sides, pigment, phase, root=False):
    """Sweep a tube through all joints with one UV seam and a continuous grain."""
    axis = add(path[-1], path[0], -1)
    distance = length(axis)
    axis = unit(axis)
    taper = (radii[0]-radii[-1])/distance
    u, v = basis(axis)
    vertical = phase
    for i, (centre, radius) in enumerate(zip(path, radii)):
        if i:
            vertical += length(add(path[i-1],centre,-1))/2.17
        start = len(mesh.positions)
        shade_factor = .56 if root and not i else .82 + .18*i/(len(path)-1)
        for j in range(sides+1):
            t = j/sides
            theta = tau*(t+phase)
            out = add(scale(u,cos(theta)), v,sin(theta))
            # The root flare comes out of the ground, ending at ankle height.
            width = radius * (1 + (.20*cos(3*theta) if root and i < 2 else 0))
            normal = unit(add(out, axis, taper))
            mesh.vertex(add(centre,out,width), normal, (phase+t,vertical),
                        shade(pigment, shade_factor*(.93+.07*cos(3*theta))))
        if i:
            for j in range(sides):
                mesh.quad(start-sides-1+j, sides+1)


def spray(mesh, tile, anchor, rise, width, twist, pigment, curved=False):
    """One leaf cluster grown from its base, optionally folded along its stem.

    Roll a transverse vector around the actual growth direction. Giving each
    leaf card a different plane keeps it visible in a turn or from below.
    """
    t = unit(rise)
    u, v = basis(t)
    right = add(scale(u, cos(twist)), v, sin(twist))
    out = cross(right, t)
    stride = 3 if curved else 2
    start = len(mesh.positions)
    for row in (0,1):
        for j in range(stride):
            a = j/(stride-1)
            x = a-.5
            point = add(add(anchor, rise, row), right, x*width)
            if curved:
                point = add(point, out, -abs(x)*width*.36)
            # Round the crown lighting across the card, darkest at the stem.
            normal = unit(add(add(out, right, x*1.35), t, row*.94-.31))
            uv = ((tile % 4 + .018 + .964*a)*.25, 1-(tile//4 + .982 - .964*row)*.25)
            mesh.vertex(point, normal, uv, shade(pigment, .71 + .33*row))
    for j in range(stride-1):
        mesh.quad(start+j, stride)


class Tree:
    def __init__(self, plant, wood, leaves):
        self.p, self.wood, self.leaves = plant, wood, leaves
        self.r = r = random.Random(plant.seed)
        self.root = plant.x, plant.y, plant.z
        self.start = r.uniform(0, tau)
        self.height, self.width = plant.height, plant.width
        self.tier = plant.tier
        self.bark = shade((219,215,211),r.uniform(.82,1.08))
        # Hues are multipliers on the leaf pigments in the sRGB atlas.
        palette = [(241,236,202), (230,240,229), (214,226,217), (252,225,172),
                   (216,247,231), (233,235,240), (250,247,218)]
        self.tint = shade(r.choice(palette[:3] if plant.species == 'spruce' else palette),
                          r.uniform(.86,1.06))
        if plant.species == 'shrub':
            self.shrub()
        elif plant.species == 'spruce':
            self.conifer()
        else:
            self.broadleaf()

    def trunk(self, height, fork):
        # Keep the trunk centred on its collision volume below the windscreen.
        r, w = self.r, self.p.radius
        lean = scale(direction(self.start), min(self.width*.13, .33))
        end = add(add(self.root,UP,height),lean)
        ground = add(self.root, UP, -.56)
        neck = add(self.root, UP, fork)
        if self.tier == 2:
            path = [ground, add(self.root,UP,.12), add(self.root,UP,.53), neck, end]
            radii = [w*1.51, w*1.32, w, w*.85, w*.19]
            sides = 9
        elif self.tier:
            path = [ground,add(self.root,UP,.57),neck,end]
            radii = [w*1.35, w, w*.85, w*.23]
            sides = 6
        else:
            path = [ground, neck, end]
            radii = [w*1.13, w*.85, w*.29]
            sides = 4
        timber(self.wood, path, radii, sides, self.bark, r.random(), True)

        def at(y):
            return add(add(self.root,UP,y),lean,max(0.,(y-fork)/(height-fork)))
        return at

    def fan(self, tile, base, rise, width, count, twist, tint, curved):
        for j in range(count):
            angle = twist + pi*j/count + self.r.uniform(-.12,.12)
            spray(self.leaves, tile+self.r.randrange(2), base,
                  scale(rise,self.r.uniform(.95,1.04)), width*self.r.uniform(.89,1.03),
                  angle, shade(tint,self.r.uniform(.89,1.04)), curved)

    def broadleaf(self):
        r, h, w, tier = self.r, self.height, self.width, self.tier
        lime = self.p.species == 'linden'
        tile = 0 if lime else 2
        # High clearance for the pruned street lindens. Garden trees fork lower.
        trimmed = self.p.zone == 'mapped' or self.p.distance < 10
        fork = max(2.43 if trimmed else 1.34, h*r.uniform(.265,.37))
        stem = self.trunk(.72*h, fork)
        core = stem(fork)
        tip = add(stem(h),direction(self.start+1),.065*w)
        self.fan(4+tile, core, add(tip,core,-1), w*(1.60 if tier else 2.08),
                 3 if not tier else 2, self.start, shade(self.tint,.91), tier==2)

        # A broad shoulder viewed from under the canopy. This layer also
        # closes the silhouette when the sun is nearly directly overhead.
        radial = direction(self.start)
        reach = (1.66 if tier else 1.82)*w
        shoulder = add(stem(.635*h),radial,-.5*reach)
        spray(self.leaves,15,shoulder,add(scale(radial,reach),UP,.31*w),
              reach, 0, self.tint, tier!=0)
        if not tier:
            return

        branches = 8 if tier == 2 else 5
        for j in range(branches):
            ratio = j/(branches-1)
            theta = self.start + 2.399963*j + r.uniform(-.22,.22)
            radial = direction(theta)
            tangent = direction(theta + .5*pi)
            start_y = fork + ratio * (.62*h-fork)
            a = stem(start_y)
            spread = w * (.57 + .25*sin(pi*ratio) - .22*ratio) * r.uniform(.91,1.11)
            rise = min((.87*h-start_y), (.14+.14*ratio)*h) * r.uniform(.82,1.08)
            b = add(add(add(a,UP,rise*.46),radial,.62*spread),tangent,r.uniform(-.10,.10)*w)
            c = add(add(a,UP,rise),radial,spread)
            width = self.p.radius * (.51-.22*ratio) * r.uniform(.83,1.07)
            timber(self.wood,[a,b,c],[width,width*.66,.016], 5 if tier==2 else 4,
                   self.bark, r.random())

            sprig = add(add(c,radial,.22*w),UP,min(.17*h,.98*h-c[1]+self.root[1]))
            tint = shade(self.tint,.89+.12*ratio)
            self.fan(tile,b,add(sprig,b,-1),w*r.uniform(.82,1.15),3 if tier==2 else 2,
                     theta,tint,tier==2)

            # A second leader breaks up the evenly spaced outer boughs.
            side = add(add(add(b,tangent,r.choice((-1,1))*.29*w),UP,.41*rise),radial,.11*w)
            timber(self.wood,[b,side],[width*.62,.014], 4 if tier==2 else 3,self.bark,r.random())
            top = add(add(side,UP,r.uniform(.11,.18)*h),tangent,r.uniform(-.15,.15)*w)
            self.fan(tile,b,add(top,b,-1),.80*w,2,theta+1.6,tint,tier==2)

    def conifer(self):
        r, w, h, tier = self.r, self.width, self.height, self.tier
        fork = h*r.uniform(.14,.21)
        stem = self.trunk(.955*h, fork)
        base = stem(fork*.42)
        self.fan(10, base, add(stem(1.025*h),base,-1), w*(1.85 if tier else 2.19),
                 3,self.start,self.tint,tier==2)
        if not tier:
            return

        # Spruce leaders carry whorls of hanging boughs. Offset the levels
        # and hang a second fan behind each outer tip to hide the flat seams.
        steps, count = (8,6) if tier==2 else (6,4)
        for i in range(steps):
            for j in range(count):
                t = (i+r.uniform(-.35,.35))/steps
                theta = self.start + i*2.39 + j*tau/count + r.uniform(-.24,.24)
                a = stem(fork + h*.81*t)
                span = w * r.uniform(.86,1.14) * (1.-.84*t)
                ray = direction(theta)
                b = add(add(a,ray,span*.78),UP,-.23*span)
                if tier==2 or i < 2:
                    timber(self.wood,[a,b],[self.p.radius*(.32-.19*t),.013],3,self.bark,r.random())
                vec = add(scale(ray,span),UP,r.uniform(-.35,-.10)*span)
                tint = shade(self.tint,.91+.15*t)
                spray(self.leaves,8+r.randrange(2),a,vec,1.20*span,
                      r.uniform(-.4,.4),tint,tier==2)
                droop = add(scale(ray,.89*span),UP,-.48*span)
                spray(self.leaves,8+r.randrange(2),a,droop,.96*span,
                      r.uniform(1.02,1.96),tint,tier==2)

    def shrub(self):
        r, w, h, tier = self.r, self.width, self.height, self.tier
        start = len(self.leaves.positions)
        base = add(self.root,UP,-.14)
        rise = add(scale(UP,h+.13),direction(self.start),.10*w)
        hedge = self.p.zone == 'hedge'
        if hedge:
            # Mature evergreens grow together into a darker, even hedge.
            tint = shade((219,236,227),r.uniform(.85,1.04))
            for j in range(3):
                spray(self.leaves,12,base,rise,w*1.95,self.start+j*pi/3,tint,True)
        else:
            self.fan(12,base,rise,w*1.92,3,self.start,self.tint,bool(tier))
        if tier and not hedge:
            for j in range(3):
                radial = direction(self.start+2.39*j)
                point = add(base,radial,w*r.uniform(.50,.75))
                vec = add(scale(UP,r.uniform(.26,.56)),radial,.12)
                spray(self.leaves,14,point,vec,r.uniform(.43,.64),self.start+j,self.tint)

        # Shear the lower plants along the grade so individual grass tufts
        # stay rooted even where a verge falls away from the pavement.
        gx, gz = self.p.slope_x, self.p.slope_z
        for j in range(start, len(self.leaves.positions)):
            x,y,z = self.leaves.positions[j]
            nx,ny,nz = self.leaves.normals[j]
            self.leaves.positions[j] = x, y+(x-self.p.x)*gx+(z-self.p.z)*gz, z
            self.leaves.normals[j] = unit((nx-ny*gx,ny,nz-ny*gz))


def meshes(plants):
    # Bound the individual draw calls in space so the trees far behind the car
    # are not sent to the GPU along with the street ahead.
    bands = defaultdict(list)
    for plant in plants:
        bands[int(plant.station/80)*80].append(plant)
    batches = []
    for station in sorted(bands):
        wood, leaves = Mesh(station,False), Mesh(station,True)
        for plant in bands[station]:
            Tree(plant,wood,leaves)
        for batch in (wood,leaves):
            if batch.indices:
                batches.append(batch.checked())
    return batches


def bake(plants):
    batches = meshes(plants)
    count = sum(len(mesh['indices'])//3 for mesh in batches)
    largest = max(len(mesh['positions']) for mesh in batches)
    if count > 320000 or largest > 65535:
        raise ValueError(f'Vegetation budget exceeded, {count} triangles, {largest} verts in one batch')
    print(f'Largest batch {largest:,} vertices')
    write_pack(RES / 'Foliage.bytes', batches)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    modes = args.add_mutually_exclusive_group()
    modes.add_argument('--geometry-only',action='store_true',help='Reuse existing procedural PNGs')
    modes.add_argument('--check-ground',action='store_true',help='Check installed roots and trunks without writing')
    options = args.parse_args()
    stock = siting()
    solids = trunk_boxes(stock)
    if options.check_ground:
        check_ground(stock, solids)
    else:
        if not options.geometry_only:
            textures()
        bake(stock)
        data = json.dumps(solids, separators=(',', ':'))
        (DATA / 'foliage-collisions.json').write_text(data + '\n', encoding='utf-8')
