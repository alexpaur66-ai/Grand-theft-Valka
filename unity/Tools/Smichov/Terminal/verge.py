"""Grass and scrub at the south end of Na Konvářce. Run after Street and Distance.

© OpenStreetMap contributors via Protomaps 2026-10-07, ODbL 1.0.
See ../data/SURROUNDINGS.md for the source, projection and reuse terms.
The land cover guides the clumps. Species, height and planting are estimates.
"""
import gzip
import json
import random
import struct

import numpy as np
import shapely as sh

import banks
import foliage
from geometry import RES
from konvarce_grade import SPUR
from surfaces import layer, polygon
from Terminal import hillposts


# Two residential gardens below the eastern footway. Illustrative planting
# at the scale of the houses, with a separate random stream for each tree.
# X, Z, species, height, crown width parameter, trunk radius, seed.
GARDEN_TREES = (
    (31.63, -2064.27, 'linden', 5.40, 1.37, .109, 52),
    (52.61, -2106.98, 'acacia', 5.65, 1.40, .103, 219),
)


def scrub():
    # Keep both mapped banks of the railway. Two further patches outside the
    # original 140 m selection use the same extract at z15/17695/11105.
    # Clip these to (-45,-2270,126,-2088), simplify 0.8 m, round to 0.1 m.
    shapes = [polygon(b) for b in layer('landuse') if b['id'] in
              ('35185395679214', '35185395679215')]
    # Tile feature 35184746494414, between the street and the valley.
    shapes.append(sh.Polygon([(89.7,-2112.4), (126,-2101.8), (126,-2143), (111.2,-2138.5),
                              (75.5,-2141.8), (67.4,-2161.3), (61.4,-2164.7),
                              (55.3,-2162.8), (50.9,-2127.8)]))
    # Tile feature 52776565861476, above the bend beyond the drive limit.
    shapes.append(sh.Polygon([(67.6,-2270), (35.1,-2207.3), (50.7,-2184.5), (73.2,-2198.7),
                              (85.3,-2232.4), (87.2,-2249), (89.1,-2253.4),
                              (126,-2249.6), (126,-2270)]))
    return sh.union_all(shapes).intersection(sh.box(-37, -2250, 115, -2088))


def south_skirt():
    """Root the distant silhouettes on the actual PD01 horizon triangles."""
    with gzip.open(RES.parent/'Architecture/Distance.bytes') as fp:
        magic, size = struct.unpack('<4sI', fp.read(8))
        if magic != b'PD01':
            raise ValueError('Expected Distance.bytes')
        for item in json.loads(fp.read(size))['batches']:
            n, m = item['nv'], item['ni']
            xyz = np.frombuffer(fp.read(12*n), '<f4').reshape(-1, 3)
            fp.read(n*(12 + 8*item['hasUV'] + 4*item['hasColor']))
            idx = np.frombuffer(fp.read(4*m), '<u4').reshape(-1, 3)
            if item['name'] == 'Smíchov outer terrain 2':
                return xyz[idx]
    raise ValueError('Missing southern skyline')


def clearances():
    paving, _, _, grass = banks.read_ground()
    # Read the base rows rather than blocking a rebake with our own trunks.
    plots = [polygon(b) for b in layer('buildings') + layer('parts')
             + json.loads(banks.SITES.read_text())]
    for key in ('fixture', 'fleet', 'garden', 'foliage'):
        plots.extend(banks.boxes(layer(key+'-collisions')))
    # Reserve the mapped railway (35184376412150) and Nový Zlíchov roads
    # (35184394180290, 35184398371630) beyond the end of the asphalt.
    plots.extend((sh.LineString([(-27,-2098), (29,-2207), (54,-2255)]).buffer(4),
                  sh.LineString([(-45,-2231), (-3,-2217), (34,-2200), (43,-2188),
                                 (47,-2172), (71,-2171), (105,-2174), (124,-2185)]).buffer(6),
                  sh.LineString(SPUR).buffer(4.55)))
    faces = np.concatenate((grass, south_skirt()))
    faces = faces[(faces[:, :, 2].min(axis=1) < -2045) & (faces[:, :, 0].max(axis=1) > -50)]
    return faces.astype(float), (paving, sh.STRtree(plots))


def candidates():
    rng = np.random.default_rng(413827)
    # Sparse islands of high foliage leave gaps toward the valley and railway.
    site = scrub()
    x, z = rng.uniform((-37, -2250), (115, -2088), (6100, 2)).T
    field = .51 + .29*np.cos(.16*x+.22*z) + .27*np.sin(.39*x-.13*z)
    take = sh.contains_xy(site, x, z) & (rng.random(len(x)) < field)
    for i in np.flatnonzero(take):
        yield x[i], z[i], 'scrub', field[i]
    # Small drifts of flowering grasses, with wider intervals near entrances.
    line = sh.LineString([(0.55,-2037.55), *SPUR])
    s = rng.uniform(19, line.length-15, 195)
    along = sh.line_interpolate_point
    tangent = sh.get_coordinates(along(line,s+.5))-sh.get_coordinates(along(line,s-.5))
    side = rng.choice((-1,1), len(s)) * rng.uniform(5.05, 9.4, len(s))
    centres = sh.get_coordinates(along(line,s)) + tangent[:,[1,0]]*[1,-1]*side[:,None]
    for x,z in centres:
        for px,pz in rng.normal((x,z), (.66,.76), (8,2)):
            yield px, pz, 'tuft', .5
    # Coarser stems between the raised footway and the uphill lawns.
    for cx,cz in [(19,-2085),(25,-2101),(29,-2110),(36,-2137),(55,-2147)]:
        for px,pz in rng.normal((cx,cz), (1.45,2.4), (23,2)):
            yield px, pz, 'sucker', rng.uniform(.47,.85)


def build(extra_keepouts=None):
    """Return PD01 batches and PG01 trunks, leaving stairs and other XZ exclusions clear."""
    if extra_keepouts is None:
        from BankPath.bank_path import keepout
        extra_keepouts = (keepout(),)
    exclusions = sh.union_all(tuple(extra_keepouts))
    terrain, obstacles = clearances()
    rng = random.Random(391291)
    # Broad crowns on the high side, narrower accents on the opposite bank.
    stock = [(23.4,-2096.6,'linden',10.8), (30.4,-2111.6,'acacia',8.4),
             (53.5,-2115.8,'linden',10.7), (33.4,-2140.3,'spruce',10.2),
             (57.4,-2148.7,'acacia',7.9), (33.6,-2128.9,'linden',8.8)]
    stock.extend(candidates())
    roots = np.array([a[:2] for a in stock])
    points = sh.points(roots)
    gap = np.minimum.reduce([sh.distance(points, tree.geometries[tree.nearest(points)])
                             for tree in obstacles])
    valid = np.flatnonzero(gap > .35)
    samples = foliage.surface_samples(roots[valid], terrain[:, :, [0,2]], terrain[:, :, 1])
    road = sh.LineString(SPUR)
    wood, leaves = foliage.Mesh(0,'LeafBark'), foliage.Mesh(0,'LeafCanopy')
    trunks, planted = [], []
    for j,y,gx,gz in zip(*samples):
        i = valid[j]
        x,z,kind,size = stock[i]
        room = gap[i]-.16
        distance = road.distance(points[i])
        if kind == 'scrub' and room > 4 and rng.random() < .091:
            kind = rng.choice(('linden','acacia','acacia','spruce'))
            size = rng.uniform(5.8,11.8) * (1.24 if z < -2160 else 1)
        if kind in ('tuft','scrub','sucker'):
            tuft = kind == 'tuft' or room < .86 or size < .39
            h = rng.uniform(.14,.43) if tuft else min(room, rng.uniform(.9,1.65 if kind == 'sucker' else 2.7)*size)
            w = min(.66*room, h*rng.uniform(.66,1.21))
            start = len(leaves.positions), len(leaves.indices)
            radius = banks.thicket(leaves, rng, (x,y,z), gx,gz,h,w,tuft)
            # Consume the original draws and test the full clump radius, so
            # one removed tuft never reshuffles the meadow around the stairs.
            if sh.dwithin(exclusions, points[i], radius):
                leaves.truncate(*start)
            if radius > room:
                raise ValueError('Understorey crosses clearance')
        elif room > 3.2 and abs(z+2160) > .75 and all((x-u)**2+(z-v)**2 > 5.3**2 for u,v in planted):
            tier = 2 if distance < 15 else int(distance < 40)
            radius = min(.23,.017*size)
            width = min(room*.41, size*(.17 if kind=='spruce' else .30))
            plant = foliage.Plant(x,z,distance,0,kind,'scrub',size,width,radius,
                                  tier,rng.getrandbits(32),y,gx,gz)
            start = len(leaves.positions), len(leaves.indices)
            stem = len(wood.positions), len(wood.indices)
            foliage.Tree(plant, wood, leaves)
            crown = np.asarray(leaves.positions[start[0]:])[:,[0,2]]
            if np.linalg.norm(crown-[x,z],axis=1).max() > room:
                raise ValueError('Crown crosses clearance')
            planted.append((x,z))
            if sh.dwithin(exclusions, points[i], radius):
                leaves.truncate(*start)
                wood.truncate(*stem)
            elif z >= -2160:
                trunks.append([round(float(x),3),round(float(z),3),round(radius,4),round(radius,4),0])
    # Append only after the seeded verge pass. Neither its planting order
    # nor its exclusion distances should depend on these two neighbours.
    line = hillposts.centreline()
    roots = np.array([row[:2] for row in GARDEN_TREES])
    samples = foliage.surface_samples(roots, terrain[:, :, [0,2]], terrain[:, :, 1])
    if sorted(samples[0]) != list(range(len(roots))):
        raise ValueError('Expected one ground triangle per garden tree')
    for i, y, gx, gz in zip(*samples):
        x, z, kind, height, width, radius, seed = GARDEN_TREES[i]
        p = sh.Point(x, z)
        gap = min(p.distance(t.geometries[t.nearest(p)]) for t in obstacles)
        if gap < 3 or any((x-u)**2 + (z-v)**2 < 5.3**2 for u, v in planted):
            raise ValueError(f'Obstructed garden tree at {x}, {z}')
        plant = foliage.Plant(x, z, line.distance(p), line.project(p), kind, 'garden',
                              height, width, radius, 2, seed, y, gx, gz)
        if not sh.dwithin(exclusions, p, radius):
            foliage.Tree(plant, wood, leaves)
            trunks.append([x, z, radius, radius, 0])
        planted.append((x, z))

    wood.info['name'] = 'Na Konvářce · trunks'
    leaves.info['name'] = 'Na Konvářce · scrub and meadow'
    if not trunks or max(len(wood.positions),len(leaves.positions)) > 65535:
        raise ValueError('Check verge placement or batch size')
    return [wood.checked(), leaves.checked()], trunks
