"""Short-arm lamps along the southern continuation of Na Konvářce.

The centreline follows Protomaps feature 35184408235286 (OpenStreetMap
contributors, ODbL 1.0, 2026-10-07). See Smichov/data/ROADS.md. The
October extract has no furniture points along this frontage. The lamps
and plaque are illustrative, with the turn based on the mapped junction.
"""
import csv

import numpy as np
import shapely as sh

import fixtures
import foliage
from geometry import RES
from konvarce_grade import SPUR
from surfaces import layer
from tactile import ground


STATIONS = (22., 55., 85., 121., 153., 191.)
LAMP_OFFSET = 5.45
SIGN_STATION = 30.
SIGN_OFFSET = 5.55


class Signs:
    # Pixel interior of the Pod Děvínem plaque already used at the junction
    # in Fixtures.bytes. Same atlas convention as Terminal/shelters.py.
    regions = {'pod-devinem': (956.5 / 2048, 1 - 1315.5 / 2048,
                              1403.5 / 2048, 1 - 1164.5 / 2048)}


def centreline():
    road, = [f for f in layer('roads')['features'] if f['id'] == 35184408235286]
    return sh.LineString([*road['xz'], *SPUR[1:]])


def placement(line, station, offset, radius, turn):
    p = line.interpolate(station)
    bearing = fixtures.bearing(line, station)
    east, north = fixtures.polar(bearing + 90)
    return (p.x + offset * east, p.y + offset * north,
            radius, radius, bearing + turn)


def movement_paths():
    lanes = []
    with (RES.parent / 'Traffic/Lanes.csv').open(encoding='utf-8', newline='') as f:
        reader = csv.reader(f)
        next(reader)
        for x, z, *_ in reader:
            if x.startswith('@'):
                lanes.append([])
            else:
                lanes[-1].append((float(x), float(z)))
    walks = []
    with (RES.parent / 'Crowd/Promenades.csv').open(encoding='ascii', newline='') as f:
        for row in csv.DictReader(f):
            a = float(row['x0']), float(row['z0'])
            b = float(row['x1']), float(row['z1'])
            walks.append(sh.Point(a) if a == b else sh.LineString([a, b]))
    return sh.MultiLineString(lanes), sh.GeometryCollection(walks)


def direction_plaque(scene):
    # On a northbound approach, Pod Děvínem branches west from OSM junction
    # node 26730724. Its mapped one-way segment leaves the junction westward.
    # With the sign facing the approaching driver, local +X is screen left.
    scene.post(2.56)
    scene.box(0, 2.45, 0, 1.42, .38, .060, fixtures.RED)
    scene.face([(-.687, 2.264, .032), (.401, 2.264, .032),
                (.401, 2.636, .032), (-.687, 2.636, .032)], 'ffffff', label='pod-devinem')
    scene.box(.469, 2.45, .032, .124, .033, .004, 'fff4dc')
    scene.face([(.531, 2.384, .034), (.647, 2.45, .034),
                (.531, 2.516, .034)], 'fff4dc')


def build():
    """Return PD01 batches and PG01 rectangles from the current ground bake."""
    line = centreline()
    lamps = [placement(line, s, LAMP_OFFSET, .173, -90) for s in STATIONS]
    sign = placement(line, SIGN_STATION, SIGN_OFFSET, .076, 0)
    rows = [*lamps, sign]
    sites = {'south hill': sh.box(-35, -2148, 56, -1972)}
    groups, boxes = ground(sites)
    terrain = np.concatenate([xyz for kind, xyz in groups if kind == 3])
    grass = sh.union_all(sh.polygons(terrain[:, :, [0, 2]]))
    paving = sh.union_all([sh.union_all(sh.polygons(xyz[:, :, [0, 2]]))
                           for kind, xyz in groups if kind < 3])
    cars, walkers = movement_paths()
    roots = [(x, z) for x, z, *_ in rows]
    sample = foliage.surface_samples(roots, terrain[:, :, [0, 2]], terrain[:, :, 1])
    heights = dict(zip(sample[0], sample[1]))
    scene = fixtures.Scene(Signs())
    for i, row in enumerate(rows):
        x, z, _, _, yaw = row
        footprint = fixtures.rectangle(*row)
        # Round-to-float32 PG01 rows for the same post can differ by up to
        # 0.13 mm. Retain all other nearby obstacles, including plot gates.
        close = boxes[sh.dwithin(boxes, footprint, .80)]
        if (not -2146 <= z <= -1972 or i not in heights or not grass.covers(footprint)
                or paving.distance(footprint) < .40
                or cars.distance(footprint) < 2.40 or walkers.distance(footprint) < .70
                or np.any(sh.hausdorff_distance(close, footprint) > .0002)):
            raise ValueError(f'Check Na Konvářce verge clearance at {x:.2f}, {z:.2f}')
        scene.origin(x, heights[i], z, yaw, line.project(sh.Point(x, z)))
        if i < len(lamps):
            scene.lamp(hill=True)
        else:
            direction_plaque(scene)

    batches = list(scene.batches.values())
    for mesh in batches:
        mesh['name'] = 'South hill ' + mesh['name']
    return batches, rows
