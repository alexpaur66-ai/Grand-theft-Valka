"""Small, pliable stem groups in the new cut, clear of streets and homes.

These are art placements on the fitted hill, not surveyed mature trees.
Use the district foliage atlas and grade each spray against the actual PG01.
"""
import math
import random

from .corridor import centre
from shapely import Point

# Root group centres in district X/Z and the number of young trees.
# Leave the western approach to the turning apron and the sight line
# across the central bank open. Keep the masonry and the houses readable.
GROUPS = (
    (-59, -1329, 2), (-86, -1311, 1), (-113, -1324, 2),
    (-120, -1350, 2), (-125, -1356, 4), (-137, -1355, 2), (-141, -1364, 3),
    (-157, -1351, 3), (-166, -1358, 4), (-179, -1342, 2),
    (-177, -1315, 4), (-163, -1306, 3), (-146, -1310, 2),
    (-130, -1302, 3), (-121, -1297, 1), (-106, -1292, 2),
    (-86, -1281, 1), (-34, -1252, 2),
)


def plants(ground):
    from foliage import Plant

    line = centre()
    for i, (cx, cz, trees) in enumerate(GROUPS):
        rng = random.Random(25871 + i)
        angle = rng.uniform(0, math.tau)
        for j in range(trees + 4):
            a = angle + j*2.4
            r = 0 if j == 0 else rng.uniform(1.5, 3.2)
            x, z = cx + r*math.cos(a), cz + r*math.sin(a)
            y, kind = ground.sample(x, z)
            if kind != 'grass':
                raise ValueError(f'Check Kesnerkou planting at {x}, {z} ({kind})')
            pt = Point(x, z)
            if j < trees:
                species = rng.choice(('acacia', 'linden'))
                height = rng.uniform(3.45, 5.15)
                width = height*rng.uniform(.23, .32)
                radius = rng.uniform(.020, .025)
            else:
                species = 'shrub'
                height = rng.uniform(.49, 1.32)
                width = rng.uniform(.56, 1.18)
                radius = 0.
            # Sample a one-metre footprint to shear the low vegetation.
            sx = ground.sample(x+.5, z)[0] - ground.sample(x-.5, z)[0]
            sz = ground.sample(x, z+.5)[0] - ground.sample(x, z-.5)[0]
            yield Plant(x, z, line.distance(pt), line.project(pt), species, 'bank',
                        height, width, radius, 1, rng.randrange(1 << 30), y, sx, sz)


def meshes(ground):
    from foliage import meshes as foliage_meshes

    batches = foliage_meshes(list(plants(ground)))
    for mesh in batches:
        mesh['name'] = 'Kesnerkou ' + mesh['name']
    return batches
