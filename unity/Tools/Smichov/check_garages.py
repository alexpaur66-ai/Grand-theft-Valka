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
    def test_tyre_wear_stays_on_the_verge(self):
        from details import garage_treads, garage_verge_wear
        from Konvarce.layer import Surface, rectangles, read_pg01
        tracks = [shapely.union_all(s.shapes) for s, *_ in garage_treads()]
        self.assertEqual(len(tracks), 4)
        footprint = shapely.union_all(tracks)
        self.assertTrue(footprint.is_valid)
        self.assertEqual(len(shapely.get_parts(footprint)), 4)
        _, grass, rows = read_pg01()
        grade = Surface(grass, footprint.buffer(.3))
        self.assertGreater(min(footprint.distance(box) for box in rectangles(rows)), .12)
        wear = garage_verge_wear()
        p = wear['positions']
        np.testing.assert_allclose(p[:, 1], grade(p[:, [0, 2]]) + .006, rtol=0, atol=1e-5)
        tri = p[wear['indices']].reshape(-1, 3, 3)
        self.assertTrue(np.all(np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])[:, 1] > 0))
        projected = shapely.union_all(shapely.polygons(tri[:, :, [0, 2]]))
        self.assertLess(projected.symmetric_difference(footprint).area, .001)

    def test_sills_follow_the_baked_bank(self):
        from Domovy.domovy import Ground
        city, ground = buildings.City(), Ground()
        seen = []
        for i, (record, shape) in enumerate(city.parcels):
            if record['id'] not in buildings.BANK_SILLS:
                continue
            house = buildings.Building(record, shape, city.parts[i], city,
                                       defaultdict(buildings.Batch))
            self.assertTrue(house.mapped_garage)
            # Inspect the actual openings, including both lateral ends of the
            # sill and its full projection from wall to outer nosing.
            with patch.object(house, 'bank_sill', wraps=house.bank_sill) as sill:
                house.bake()
            for call in sill.call_args_list:
                face, left, right, ends, low, depth = call.args
                self.assertIs(face, house.primary)
                self.assertGreater(low, max(ends))
                self.assertAlmostEqual(depth, .225)
                seen.append(ends)
                for d in (0, .033, .143, depth):
                    points = np.array([face.xz(x, d) for x in np.linspace(left, right, 41)])
                    y, surface = ground.height(*points.T)
                    self.assertTrue(np.all(surface == 3))
                    rise = np.linspace(*ends, len(y)) - y
                    self.assertGreater(rise.min(), .012)
                    self.assertLess(rise.max(), .065)
        self.assertCountEqual(seen, [pair for row in buildings.BANK_SILLS.values() for pair in row])

    def test_outbuilding_keeps_its_shell_without_vehicle_openings(self):
        city = buildings.City()
        index, (record, shape) = next((i, (record, shape))
                                      for i, (record, shape) in enumerate(city.parcels)
                                      if record['id'] == '35185747734294')
        self.assertNotIn(record['id'], garages())
        args = record, shape, city.parts[index], city
        old = buildings.Building(*args, defaultdict(buildings.Batch))
        old.plain_outbuilding = False
        new = buildings.Building(*args, defaultdict(buildings.Batch))
        original, revised = plan(old), plan(new)
        self.assertEqual(original[:4], revised[:4])
        self.assertEqual(old.rise, new.rise)
        self.assertTrue(new.shape.equals_exact(old.shape, 0))
        self.assertEqual([bay.entry for _, bay in original[4]], ['garage', 'garage'])
        self.assertEqual(revised[4], [])
        stats = city.stats.copy()
        new.bake()
        self.assertEqual((city.stats-stats)['garage doors'], 0)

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
