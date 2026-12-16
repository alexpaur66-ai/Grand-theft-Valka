"""Lay out pavement activity on the actual district in metres.

Requires the existing Smichov map dependencies. Run after rebuilding Ground.
The source maps and resulting coordinates retain the same attribution as
Tools/Smichov/data (OpenStreetMap contributors via Protomaps, ODbL).
"""
import gzip
import math
from pathlib import Path
import random
import struct
import sys

import numpy as np
import shapely as sh
from shapely import LineString, Point

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Smichov'))
from geometry import RES, samples
from surfaces import layer, make_layers, polygon


def colliders():
    with gzip.open(RES / 'Ground.bytes', 'rb') as f:
        magic, groups, count = struct.unpack('<4sII', f.read(12))
        assert magic == b'PG01'
        for _ in range(groups):
            _, n = struct.unpack('<BI', f.read(5))
            f.seek(36 * n, 1)
        boxes = np.frombuffer(f.read(), dtype='<f4').reshape(count, 5).astype(float)
    x, z, w, h, yaw = (c[:, None] for c in boxes.T)
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    u, v = w * [-1, 1, 1, -1], h * [-1, -1, 1, 1]
    return sh.polygons(np.stack((x + c*u + s*v, z - s*u + c*v), axis=-1))


def surroundings():
    ground = make_layers()
    road = LineString(samples()[:, [1, 3]])
    pavement = ground['sidewalk'].intersection(road.buffer(49, quad_segs=8))
    structures = np.array([polygon(site) for site in layer('buildings')])
    blocks = np.concatenate((structures, colliders()))
    sh.prepare(pavement)
    near = blocks[sh.intersects(pavement, blocks)]
    # Leave space for a swinging satchel, shoe tips, and building trim.
    keepout = sh.union_all(sh.buffer(near, .67, quad_segs=4))
    clear = pavement.buffer(-.48, quad_segs=4).difference(keepout)
    sh.prepare(clear)
    return road, clear


def place(road, clear):
    rng = random.Random(1483)
    rows, space = [], []
    sizes = [1.04, .966, 1.057, .989, 1.012, .95, 1.046, 1.002, 1.037, .974, 1.017, .966]

    def add(style, role, a, b, heading, start, speed=0):
        size = sizes[style] + rng.uniform(-.019, .019)
        build = (.932 if style % 2 else 1.03) + rng.uniform(-.034, .034)
        line = LineString([a, b]) if a != b else Point(a)
        assert clear.covers(line), f'Outside footway {a} {b}'
        assert all(box.distance(line) > .98 for box in space), f'Occupied footway {a} {b}'
        space.append(line)
        rows.append([style, role, size, build, speed, start, *a, *b, heading, rng.random()])

    def walk(style, a, b, start, speed):
        add(style, 0, a, b, 0, start, speed)

    def pause(style, a, heading):
        add(style, 1, a, a, heading, 0)

    def chat(first, second, a, b):
        heading = math.degrees(math.atan2(b[0]-a[0], b[1]-a[1]))
        add(first, 2, a, a, heading + 7, 0)
        add(second, 3, b, b, heading + 173, 0)

    # Anděl stop and the shops along Plzeňská. The camera can look either
    # way. Vary depth, orientation and pace instead of lining the kerb.
    walk(3, (-32.8,6.28), (-53,4.15), .119, 1.32)
    rows[-1][-1] = .527  # Near shopper at heel strike in the opening view.
    walk(6, (-65,8.3), (-6,14.45), .404, 1.52)
    walk(11, (-23,14.64), (-46,12.4), .136, 1.18)
    chat(0,7, (-18.3,10.74), (-17.1,11.22))
    chat(9,10, (-51.6,11.2), (-50.4,11.33))
    pause(2, (-37.6,8.15), 5)
    walk(8, (-68,5.31), (-54.4,6.8), .748, 1.22)
    walk(5, (2,8.45), (-7,9.33), .521, 1.07)
    walk(2, (-1.3,10.8), (-.74,30.2), .41, 1.48)
    pause(10, (1.04,6.79), 130)
    walk(1, (-50,-13.62), (-6,-8.86), .568, 1.38)
    walk(0, (-11,-11.19), (-53,-15.44), .821, 1.45)
    walk(4, (-54,-16.68), (-7,-12.18), .47, 1.05)
    chat(2,11, (-19.6,-15.55), (-18.48,-15.76))
    pause(8, (-32,-10.47), 18)
    walk(6, (-36.9,-18.73), (-33.17,-39.92), .157, 1.4)
    walk(7, (1.93,-16.65), (-2,-10.38), .193, 1.32)
    chat(4,1, (-3.84,-9.28), (-3.31,-10.47))
    walk(10, (-59.3,-15.48), (-79,-17.83), .312, 1.28)
    walk(3, (-78,-19.4), (-61,-17.04), .814, 1.34)
    walk(2, (-109,-3.14), (-83,.17), .67, 1.46)
    walk(5, (-68,8.22), (-103,3.96), .183, 1.17)
    walk(8, (-99,7.25), (-70,9.89), .871, 1.52)
    chat(9,6, (-78.19,1.62), (-77.07,1.88))
    pause(1, (-86.31,1.5), 162)

    # Build additional stretches from the mapped footways and the projected
    # edges of the main street. Reject spans through kiosk walls, trees, cars,
    # or other pedestrians. The suburbs thin out after the busy shopping area.
    proposals = []
    for obj in layer('roads')['features']:
        if not obj['tunnel'] and obj['detail'] in ('footway', 'sidewalk', 'pedestrian'):
            proposals.append(LineString(obj['xz']))
    for side in [-1, 1]:
        for width in [3.78, 4.32, 4.85, 5.4, 6.1, 7.3, 8.2, 9.5, 10.5, 12]:
            proposals.append(road.offset_curve(width * side))
    routes = []
    for trail in proposals:
        for part in sh.get_parts(clear.intersection(trail)):
            if not isinstance(part, LineString) or part.length < 3:
                continue
            # Straighten only spans that remain on the footway.
            for i in range(math.ceil(part.length / 28)):
                a = part.interpolate(i*28 + .19)
                b = part.interpolate(min((i+1)*28, part.length) - .19)
                line = LineString([a, b])
                if line.length < 2 or not clear.covers(line):
                    continue
                focus = line.interpolate(.5, normalized=True)
                if road.distance(focus) < 23:
                    routes.append((road.project(focus), line))

    random_stations = [124, 158, 218, 300, 358, 371, 490, 640, 870, 1230,
                       1438, 1530, 1910, 2153, 2514, 2690, 2920, 3171]
    random_stations += list(np.arange(104, 550, 11)) + list(np.arange(567, 1600, 29))
    random_stations += list(np.arange(1635, road.length, 47))
    for station in random_stations:
        available = []
        for distance, line in routes:
            if abs(distance-station) > 34:
                continue
            if any(box.distance(line) < 1.8 for box in space):
                continue
            weight = abs(distance-station) + 4*rng.random() + .45*road.distance(line)
            available.append((weight - .55*line.length, line))
        if not available:
            continue
        line = min(available, key=lambda p:p[0])[1]
        a, b = line.coords
        if rng.random() < .5:
            a, b = b, a
        style = rng.randrange(len(sizes))
        if line.length > 7 and rng.random() < .83:
            walk(style, a, b, rng.uniform(.09,.91), rng.uniform(1.1,1.54))
        elif station < 570 and rng.random() < .48:
            u = line.interpolate(.5*line.length - .62)
            v = line.interpolate(.5*line.length + .62)
            chat(style, (style+rng.randrange(1,12)) % 12, u.coords[0], v.coords[0])
        else:
            p = line.interpolate(.5, normalized=True)
            q = road.interpolate(road.project(p))
            heading = math.degrees(math.atan2(q.x-p.x, q.y-p.y)) + rng.uniform(-25,25)
            pause(style, p.coords[0], heading)

    return rows


if __name__ == '__main__':
    network = surroundings()
    people = place(*network)
    output = RES.parent / 'Crowd/Promenades.csv'
    output.parent.mkdir(exist_ok=True)
    with output.open('w', encoding='ascii', newline='') as f:
        f.write('style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase\n')
        for row in people:
            f.write(','.join(f'{v:.4f}'.rstrip('0').rstrip('.') for v in row)+'\n')
    print(f'Baked {len(people)} residents, {sum(p[1]==0 for p in people)} walking routes.')
