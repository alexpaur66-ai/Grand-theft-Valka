"""Walk-up services between the Ženské domovy lawn and Radlická.

© OpenStreetMap contributors via Protomaps, 7 October 2026, ODbL 1.0.
See Terminal/README.md for the source points and estimated dimensions.
"""
import numpy as np
import shapely as sh

import fixtures
import foliage
from surfaces import radlicka_apron
from tactile import ground
from Terminal import hillposts, parcel_art


# X, Z and outward bearing in degrees. Follow the three sides of the
# chamfered lawn. The final row is the vending machine beside the benches.
MACHINES = (
    (-124.655, -362.266, -12.964),
    (-130.608, -371.266, -109.016),
    (-129.264, -366.096, -46.085),
    (-129.840, -374.138, -109.016),
)
LAMP = (-55.525, -344.075, .173, .173, -11.44)
SCREEN_SINK = .0173


def build():
    groups, boxes = ground({'Radlická': sh.box(-137, -380, -50, -339)})
    paved = np.concatenate([xyz for kind, xyz in groups if kind == 2])
    xz, ys = paved[:, :, [0, 2]], paved[:, :, 1]
    walk = sh.union_all(sh.polygons(xz))
    pad = radlicka_apron()
    cars, people = hillposts.movement_paths()
    scene = fixtures.Scene(None)
    rows = [(x, z, width / 2, depth / 2, yaw)
            for (x, z, yaw), (width, depth, _) in zip(MACHINES, parcel_art.DIMENSIONS, strict=True)]
    rows.append(LAMP)
    footprints = [fixtures.rectangle(*r) for r in rows]
    for i, (row, shape) in enumerate(zip(rows, footprints)):
        x, z, _, d, yaw = row
        # Ignore only our own existing PG01 rectangle on subsequent bakes.
        close = boxes[sh.dwithin(boxes, shape, .85)]
        # A customer can reach a control panel from the 68 cm setback.
        if (not walk.covers(shape) or people.distance(shape) < (1. if row == LAMP else .68)
                or cars.distance(shape) < 3. or any(shape.distance(s) < .85 for s in footprints[:i])
                or np.any(sh.hausdorff_distance(close, shape) > .0002)):
            raise ValueError(f'Check pavement and movement at {row}')
        boundary = sh.get_coordinates(sh.segmentize(shape, .1))
        _, heights, *_ = foliage.surface_samples(boundary, xz, ys)
        if np.ptp(heights) > .07:
            raise ValueError(f'Check base on sloping pavement at {row}')
        # The locker the Crowd customer faces (Crowd/routes.py) sits 17 mm into
        # the paving, as it did on the earlier sloping pavement, so the
        # animated fingertips still meet its screen at 1.212 m on the level apron.
        sink = SCREEN_SINK if i == 2 else 0.
        scene.origin(x, float(np.median(heights)) - sink, z, yaw, 0)
        if row == LAMP:
            scene.lamp()
            continue
        # A continuous 1 m wide standing area in front of every machine.
        sn, cs = fixtures.polar(yaw)
        reach = fixtures.rectangle(x+sn*(d+.6), z+cs*(d+.6), .5, .6, yaw)
        if (not pad.covers(shape) or not walk.covers(reach)
                or any(s.intersects(reach) for s in boxes if s.hausdorff_distance(shape) > .0002)
                or any(s.intersects(reach) for s in footprints if s is not shape)):
            raise ValueError(f'Blocked approach at {row}')
        if i < 3:
            parcel_art.locker(scene, i)
        else:
            parcel_art.vending(scene)

    batches = list(scene.batches.values())
    for mesh in batches:
        mesh['name'] = 'Terminal edge Furniture Radlická ' + mesh['mode']
    return batches, rows
