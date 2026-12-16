"""Bake the planted banks at Křížová and above the railway below Pod Děvínem.

© OpenStreetMap contributors via Protomaps, ODbL 1.0. See Banks.md.
"""
import argparse
from collections import Counter
import gzip
import json
from math import hypot, pi, sin
from pathlib import Path
import random
import sys
import tempfile

import numpy as np
import shapely as sh

import foliage
from geometry import RES, write_pack
from surfaces import layer, polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Architecture"))
from distance_map import ACTIVE, ROAD, SITES, boxes, read_ground

PACK = RES / 'Bank.bytes'


def sites():
    """Two banks around the railway, and the verge between two streets.
    The unnamed service lane changes feature ID next to the workshops.
    """
    roads = layer('roads')['features']
    main, = [sh.LineString(f['xz']) for f in roads if f['id'] == 35184394180490]
    service, = [sh.LineString(f['xz']) for f in roads if f['id'] == 35184531643380]
    lower, = [sh.LineString(f['xz']) for f in roads if f['id'] == 35184399201600
              and f['xz'][0] == list(service.coords[0])]
    strip = sh.Polygon([*main.coords, *service.coords[::-1], *lower.coords[1:]])
    if not strip.is_valid:
        raise ValueError('Check the Křížová road split')
    # Keep the service yards themselves clear. Fade the ends in the growth mask.
    bank = strip.intersection(main.buffer(21)).intersection(sh.box(0, -1940, 165, -1720))
    scrub = [polygon(f) for f in layer('landuse')
             if f['kind'] == 'scrub' and f['id'] in ('35185395679214', '35185395679215')]
    if len(scrub) != 2:
        raise ValueError('Check the railway land cover')
    return [('Křížová', bank), ('Pod Děvínem', sh.union_all(scrub).intersection(ACTIVE))]


def candidates(site, bank):
    """Irregular colonies, shorter on the road shoulder and at the ends."""
    step = .70 if bank else 1.24
    x0, z0, x1, z1 = site.bounds
    x, z = np.mgrid[x0:x1:step, z0:z1:step]
    rng = np.random.default_rng(735630)
    x, z = (p.ravel() + rng.uniform(.07, .93, p.size)*step for p in (x, z))
    field = (.49 + .27*np.sin(.28*z-.12*x) + .20*np.cos(.82*x+.15*z)
             + .16*np.sin(.76*z+.51*x))
    if bank:
        field *= np.clip(np.minimum(-1720-z, z+1940)/23, 0, 1)
        field *= .79 + .21*np.cos(.161*(1818+z))
    keep = sh.contains_xy(site, x, z) & (rng.random(len(x)) < field*.94)
    return sh.points(x[keep], z[keep]), field[keep]


def thicket(leaves, rng, root, gx, gz, height, half, grass):
    """Pale sun-facing grass, suckering brush and ragged older shoots."""
    x, y, z = root
    start = len(leaves.positions)
    turn = rng.uniform(0, 2*pi)
    if grass:
        warm = sin(.25*x + .16*z) + rng.uniform(-.6, .6) > 0
        tint = (254, 222, 164) if warm else (214, 240, 218)
        tile = 15 if rng.random() < .15 else 14
        count = 2
    else:
        gold = sin(.17*x + .23*z) + rng.uniform(-.63, .63) > .36
        tint = (255, 223, 155) if gold else (220, 224, 216)
        tile = 13 if gold else 12
        count = 4 if height > 1.6 else 3
    tint = foliage.shade(tint, rng.uniform(.79, 1.05))
    # Cross several irregular fans, sinking bare stalks into the graded bank.
    foot = .14*height + .04
    base = foliage.add(root, foliage.UP, -foot)
    for j in range(count):
        ray = foliage.direction(turn + 2.4*j)
        top = height*rng.uniform(.71, 1.09)
        reach = foliage.add((0., top+foot, 0.), ray, rng.uniform(.08, .37)*half)
        angle = turn + pi*j/count + rng.uniform(-.18, .18)
        pigment = foliage.shade(tint, .84 + .2*top/height)
        foliage.spray(leaves, tile, base, reach, half*rng.uniform(1.36, 1.88),
                      angle, pigment)
    if not grass and height > 1.35:
        # A few untrimmed stems catch the light above the darker understory.
        for j in range(2):
            reach = foliage.add((0., 1.53*height, 0.), foliage.direction(turn+2.6*j), .37*half)
            foliage.spray(leaves, 6+j, base, reach, 1.17*half, turn+1.57*j, tint)

    radius = 0.
    for i in range(start, len(leaves.positions)):
        px, py, pz = leaves.positions[i]
        radius = max(radius, hypot(px-x, pz-z))
        nx, ny, nz = leaves.normals[i]
        leaves.positions[i] = px, py+gx*(px-x)+gz*(pz-z), pz
        leaves.normals[i] = foliage.unit((nx-ny*gx, ny, nz-ny*gz))
    return radius


def generate():
    paving, _, walls, terrain = read_ground()
    buildings = [polygon(r) for r in layer('buildings') + layer('parts')
                 + json.loads(SITES.read_text())]
    obstacles = sh.STRtree([*boxes(walls), *buildings])
    batches = []
    triangles = terrain.astype(float)
    for name, site in sites():
        bank = name == 'Křížová'
        points, field = candidates(site, bank)
        clear = np.minimum.reduce([sh.distance(points, tree.geometries[tree.nearest(points)])
                                   for tree in (paving, obstacles)])
        route = sh.distance(points, ROAD)
        good = (clear > .63) & (route > 5.6)
        if not bank:
            good &= route < 80
        roots = sh.get_coordinates(points[good])
        edge, road, field = clear[good], route[good], field[good]
        samples = foliage.surface_samples(roots, triangles[:, :, [0, 2]], triangles[:, :, 1])
        leaves = foliage.Mesh(0, 'LeafCanopy')
        leaves.info['name'] = 'Bank · ' + name
        rng = random.Random(name)
        counts = Counter()
        clearance, setback = float('inf'), float('inf')
        for i, y, gx, gz in zip(*samples):
            x, z = roots[i]
            width = edge[i] - .32
            vigour = min(1, field[i]) * rng.uniform(.64, 1.18)
            if not bank:
                vigour *= min(1, (80-road[i])/23)
            h = min((3.1 if bank else 3.4)*vigour**1.53,
                    .155*(road[i]-5), .97*width+.04)
            tuft = bank and (width < .9 or h < .54 or rng.random() < .21)
            if not bank and road[i] < 25:
                tuft = h < .67 or rng.random() < .11
            if tuft:
                h = .15 + vigour*.6
                w = min(.67*width, h*rng.uniform(.63, 1.27))
            elif h < .6:
                continue
            else:
                w = min(.63*width, h*rng.uniform(.52, .89))
            counts['grass' if tuft else 'shrub'] += 1
            radius = thicket(leaves, rng, (x, y, z), gx, gz, h, w, tuft)
            # Bound the entire projected crown, including edges between vertices.
            clearance = min(clearance, edge[i]-radius)
            setback = min(setback, road[i]-radius)
        if not (counts['shrub'] and counts['grass'] and clearance > .31 and setback > 5):
            raise ValueError(f'Check planting and clearance on {name}')
        print(f'{name} {counts}, clear by {clearance:.3f} m, route setback {setback:.3f} m')
        batches.append(leaves.checked())
    count = sum(len(m['indices']) // 3 for m in batches)
    if count > 15000 or len(batches) != 2 or any(len(m['positions']) > 65535 for m in batches):
        raise ValueError('Vegetation budget exceeded')
    if not (RES / 'LeafCanopy.png').is_file():
        raise ValueError('Missing cutout atlas')
    return batches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    batches = generate()
    if args.check:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PACK.name
            write_pack(path, batches)
            if gzip.decompress(path.read_bytes()) != gzip.decompress(PACK.read_bytes()):
                raise ValueError('Rebuild ' + str(PACK))
    else:
        write_pack(PACK, batches)


if __name__ == '__main__':
    main()
