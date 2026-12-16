"""Check garage materials and the survey handoff to the mesh baker."""
import unittest
from collections import Counter, defaultdict
from unittest.mock import patch

import numpy as np
import shapely
from PIL import Image

import buildings
from survey import garages


def plan(house):
    # Same site classification and entrance descriptors used for garden and path generation.
    bays = [(face.xz(bay.center), bay) for face, grade, direction in house.descriptors()
            for bay in house.bays(face, grade, direction, house.base, house.eaves) if bay.entry]
    return house.garage, house.top, house.eaves, house.bottom, bays


class GarageTest(unittest.TestCase):
    def test_garage_glazing(self):
        # The solid material interprets alpha 38 as glass. Even the atlas
        # padding and rubber gaskets need to stay matte to avoid a bright rim.
        with Image.open(buildings.RES / 'FacadeBays.png') as atlas:
            pad = buildings.PAD
            for i, count in enumerate((0, 4, 0, 0, 0, 3, 0, 5)):
                with self.subTest(tile=i):
                    x, y, w, h = buildings.tile_box('garage', i)
                    tile = atlas.crop((x, y, x+w, y+h))
                    expected = np.full((h, w), 255, dtype=np.uint8)
                    panes = list(buildings.garage_panes(i, w-2*pad))
                    self.assertEqual(len(panes), count)
                    for a, top, b, bottom in panes:
                        expected[pad+top:pad+bottom+1, pad+a:pad+b+1] = 38
                    np.testing.assert_array_equal(tile.getchannel('A'), expected)

    def test_tagged_fronts(self):
        city = buildings.City()
        seen = Counter()
        for i, (record, shape) in enumerate(city.parcels):
            key = record['id']
            if key not in garages():
                continue
            seen[key] += 1
            with self.subTest(key=key):
                args = record, shape, city.parts[i], city
                with patch.object(buildings, 'garages', return_value=frozenset()):
                    old_plan = plan(buildings.Building(*args, defaultdict(buildings.Batch)))
                self.assertEqual(plan(buildings.Building(*args, defaultdict(buildings.Batch))), old_plan)
                stats = city.stats.copy()
                batches = defaultdict(buildings.Batch)
                buildings.Building(*args, batches).bake()
                generated = city.stats - stats
                self.assertGreater(generated['mapped garage doors'], 0)
                for item in ('windows', 'planters', 'balconies', 'shop bays'):
                    self.assertEqual(generated[item], 0)
                # Limit decorative relief to the old garage sill depth. Walls and
                # thresholds remain closed. No new colliders are generated here.
                for batch in batches.values():
                    points = shapely.points([(x, z) for x, _, z in batch.points])
                    self.assertLessEqual(max(shapely.distance(shape, points)), .22501)
        self.assertEqual(seen, Counter(garages()))


if __name__ == '__main__':
    unittest.main()
