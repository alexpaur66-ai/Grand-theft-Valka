"""Outer approaches to Na Knížecí. See ../data/ROADS.md for the projection.

Positions derived from © OpenStreetMap contributors via Protomaps, 2026-10-07,
ODbL 1.0. Lamp offsets, seating, planting and stop hardware are illustrative.
Keep the 1.38 m through walk open, with stop poles on separate waiting areas.
"""
import numpy as np
import shapely as sh

import fixtures
import foliage
from surfaces import layer, north_stops
from tactile import ground
from Terminal.shelters import Signs


# Roadward-facing yaw in degrees. Place the lamp arms over the kerb.
# Project the source points onto the local verge, about 1.88 m back from
# the asphalt. In source order, OSM tile feature IDs 17597536988075,
# 17605359173670–72, 17605359173674–76 and 17605359173681.
LAMPS = (
    (6.911, -333.871, -11.35), (32.975, -328.638, -11.35),
    (60.258, -323.161, -11.35), (86.435, -317.906, -11.35),
    (149.723, -309.522, -115.05), (163.247, -338.060, -115.48),
    (173.604, -359.797, -115.48), (173.201, -391.895, -14.61),
    # Estimated infill opposite the restricted entrance and along the
    # southern side. The service road occupies the usual southern verge.
    (119.0, -300.0, 168.65), (141.558, -399.849, -11.58),
    (111.232, -406.056, -12.41),
)
# First two mapped trees, POI 17605995278018 and 17605995218516.
# Remaining trees are a loose planting along the outer streets.
TREES = (
    (2.852, -352.118, 'acacia', 6.7, 1.45),
    (23.207, -358.820, 'linden', 7.5, 2.0),
    (17., -318., 'linden', 7.7, 2.17),
    (33., -314., 'linden', 8.3, 2.30),
    (49.7, -310.6, 'linden', 7.5, 1.90),
    (140.4, -335.8, 'acacia', 8.4, 2.31),
    (149.5, -349., 'linden', 9.2, 2.60),
    (156., -361., 'acacia', 7.4, 2.09),
    (99., -413., 'linden', 8.1, 2.22),
    # Inferred planting on the triangle between the platform approaches.
    (88., -379.5, 'acacia', 7.4, 2.09),
    (116., -372.3, 'linden', 9.2, 2.60),
    (95., -353., 'linden', 8.3, 2.30),
)


def build():
    """PD01 batches and PG01 rectangles. Read the current bake without writing."""
    groups, boxes = ground({'edges': sh.box(-2, -424, 186, -280)})
    # Stand clear of the terminal islands. Use the three roadside markers
    # along Ostrovského and crop the generic pictogram as on the shelters.
    anchors = north_stops(layer('terminal'))
    # Bench 17606154455761 and bin 17605437350328, brought 2.4–2.7 m
    # towards the street to sit together at the back of the walk.
    bench, bin_site = (160.089, -395.540), (165.584, -394.108)
    grass = [p[:2] for p in LAMPS + TREES] + [bench, bin_site]
    contact, support = {}, {}
    for surface, roots in ((3, grass), (2, anchors)):
        terrain = np.concatenate([tri for kind, tri in groups if kind == surface])
        xz = terrain[:, :, [0, 2]]
        area = sh.union_all(sh.polygons(xz))
        for i, y, gx, gz in zip(*foliage.surface_samples(roots, xz, terrain[:, :, 1])):
            contact[roots[i]] = y, gx, gz
            support[roots[i]] = area

    scene = fixtures.Scene(Signs())
    rows, plants = [], []

    def fixture(x, z, yaw, w, d):
        scene.origin(x, contact[x, z][0], z, yaw, 0)
        rows.append((x, z, w, d, yaw))

    for x, z, yaw in LAMPS:
        fixture(x, z, yaw, .173, .173)
        scene.lamp()

    for x, z in anchors:
        fixture(x, z, 78.65, .10, .10)
        scene.post(2.42, .055, fixtures.RED)
        scene.tube((0, .73, 0), (0, .93, 0), .057, fixtures.PALE, 8)
        scene.sign(0, 1.40, 0, .396, .674, .107, 'schedule', fixtures.STEEL)
        scene.sign(0, 2.70, 0, .70, .602, .111, 'bus', fixtures.RED)
        scene.box(0, 3.01, 0, .718, .032, .162, '912729')

    fixture(*bench, -14.61, .884, .34)
    scene.bench()
    fixture(*bin_site, -14.61, .247, .247)
    scene.bin()

    for i, (x, z, kind, height, spread) in enumerate(TREES):
        radius = round(.017 * height, 4)
        plants.append(foliage.Plant(x, z, 7, 0, kind, 'mapped', height, spread,
                                    radius, 2, 276113+i, *contact[x, z]))
        rows.append((x, z, radius, radius, 0))

    # Ignore the same obstacle after a rebake, with float32 rounding.
    for row in rows:
        footprint = fixtures.rectangle(*row)
        neighbours = boxes[sh.dwithin(boxes, footprint, .6)]
        if (not support[row[:2]].covers(footprint) or
                np.any(sh.hausdorff_distance(neighbours, footprint) > .0001)):
            raise ValueError(f'Check terminal verge clearance at {row[:2]}')

    batches = list(scene.batches.values()) + foliage.meshes(plants)
    for m in batches:
        m['name'] = 'Terminal edge ' + m['name']
    return batches, rows
