"""Illustrative plants and short-arm lamps outside the Na Konvářce play area.

The road geometry used for lamp orientation comes from the ODbL horizon
extract. Plant species, planting positions and the two lamps are art estimates.
Use the Smichov tools on the Python path, as distance.py does.
"""
from math import hypot
import random

from shapely import LineString, Point

import banks
import fixtures
import foliage
from Terminal.verge import scrub


NORTH = -2160.5
SOUTH = -2199.0
BRIDGE_VIEW = LineString([(47, -2145), (27, -2203)])
VIEW_CLEARANCE = 4.5
BREEZE = .05

# Loose drifts across the open grass either side of the junction. The bridge
# approach remains open between them. Widths are standard deviations in X/Z.
DRIFTS = (
    (30, -2167, 3.1, 3.6, 55),
    (30, -2176, 2.4, 3.5, 48),
    (56, -2165, 2.1, 2.4, 34),
    (70, -2163, 5.2, 1.0, 40),
    (80, -2164, 6.4, 1.6, 37),
    (55, -2180, 4.8, 3.1, 52),
    (69, -2183, 5.6, 3.0, 61),
    (86, -2180, 7.2, 2.6, 44),
)

# Small broadleaf crowns and optional nearby alternates within each drift.
TREES = (
    ('linden', 4.4, 1.05, ((72.0, -2163.5), (78.5, -2163.2))),
    ('acacia', 4.8, 1.12, ((60.0, -2183.6), (62.0, -2182.2))),
    ('acacia', 5.9, 1.46, ((78.6, -2183.1), (82.4, -2182.7))),
)

# First light on the approach and second beyond the turn on Nový Zlíchov.
LAMPS = (
    (35184408235286, ((53.5, -2164.1), (53.5, -2165.1), (53.9, -2166.2))),
    (35184394180290, ((74.0, -2177.0), (74.0, -2178.0), (78.0, -2177.1))),
)


def build(features, height, blocked):
    """Return scenery-only PD01 batches; height and blocked take world X/Z."""
    existing_scrub = scrub()
    rng = random.Random(60891)
    roots = []

    def clear(x, z, radius):
        if z + radius > NORTH or z - radius < SOUTH:
            return False
        point = Point(x, z)
        return (BRIDGE_VIEW.distance(point) >= VIEW_CLEARANCE + radius
                and existing_scrub.distance(point) > radius
                and not blocked(x, z, radius)
                and all(hypot(x - u, z - v) > radius + r + .12 for u, v, r in roots))

    def grounded(x, z):
        # A local slope keeps grass fans against the skirt on the steep verge.
        d = .24
        return (height(x, z),
                (height(x + d, z) - height(x - d, z)) / (2 * d),
                (height(x, z + d) - height(x, z - d)) / (2 * d))

    wood = foliage.Mesh(0, 'LeafBark')
    leaves = foliage.Mesh(0, 'LeafCanopy')
    scene = fixtures.Scene(None)
    for road_id, positions in LAMPS:
        lines = [LineString(f['xz']) for f in features
                 if f['id'] == road_id and f['kind'] == 'minor_road']
        if not lines:
            continue
        radius = 1.62  # Covers the lens and arm as well as the pole.
        for x, z in positions:
            if not clear(x, z, radius):
                continue
            point = Point(x, z)
            line = min(lines, key=lambda road: road.distance(point))
            if not 4.7 <= line.distance(point) <= 8:
                continue
            toward = line.interpolate(line.project(point))
            scene.origin(x, height(x, z), z, fixtures.heading(toward.x - x, toward.y - z), 0)
            scene.lamp(hill=True)
            roots.append((x, z, radius))
            break

    for species, size, width, positions in TREES:
        radius = 1.72 * width + BREEZE
        for x, z in positions:
            if not clear(x, z, radius):
                continue
            first_leaf, first_wood = len(leaves.positions), len(wood.positions)
            foliage.Tree(foliage.Plant(x, z, 15, 0, species, 'scrub', size, width,
                                      .019 * size, 1, rng.getrandbits(32), height(x, z)),
                         wood, leaves)
            crown = leaves.positions[first_leaf:] + wood.positions[first_wood:]
            check_radius(x, z, radius - BREEZE, crown)
            roots.append((x, z, radius))
            break

    # Plant the low brush first and finish with finer stems in the gaps.
    for grass in (False, True):
        for cx, cz, wx, wz, count in DRIFTS:
            for _ in range(count if grass else count // 4):
                x, z = rng.gauss(cx, wx), rng.gauss(cz, wz)
                size = rng.uniform(.14, .43) if grass else rng.uniform(.47, .98)
                width = size * rng.uniform(.66, 1.02)
                radius = 1.36 * width + BREEZE
                if not clear(x, z, radius):
                    continue
                y, gx, gz = grounded(x, z)
                reach = banks.thicket(leaves, rng, (x, y, z), gx, gz, size, width, grass)
                if reach + BREEZE > radius:
                    raise ValueError(f'Verge foliage exceeds its clearance at {x:.2f}, {z:.2f}')
                roots.append((x, z, radius))

    batches = []
    for mesh, name in ((wood, 'Outer junction · young trunks'), (leaves, 'Outer junction · grasses and scrub')):
        if mesh.indices:
            mesh.info.update(part='static', name=name)
            batches.append(mesh.checked())
    for mesh in scene.batches.values():
        mesh.update(part='static', texture='')
        if mesh['mode'] == 'solid':
            mesh['name'] = 'Outer junction · grey lamps'
            mesh['colors'] = [lamp_grey(rgb) for rgb in mesh['colors']]
        else:
            mesh['name'] = 'Outer junction · lamp lenses'
        batches.append(mesh)
    if len(batches) > 6 or sum(len(m['indices']) for m in batches) > 30_000:
        raise ValueError('Outer junction scenery exceeds its mesh budget')
    if any(not SOUTH <= z <= NORTH for mesh in batches for _, _, z in mesh['positions']):
        raise ValueError('Outer junction scenery crosses its bounds')
    return batches


def check_radius(x, z, radius, vertices):
    if any(hypot(a - x, b - z) > radius for a, _, b in vertices):
        raise ValueError(f'Verge crown exceeds its clearance at {x:.2f}, {z:.2f}')


def lamp_grey(rgb):
    if rgb == fixtures.rgba(fixtures.GOLD):
        return 81, 84, 83, 255
    r, g, b, a = rgb
    value = round(.25 * r + .6 * g + .15 * b)
    return value, value + 1, value + 2, a
