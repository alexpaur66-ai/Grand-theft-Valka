"""Focused checks for the Plzeňská 232/4 and 23/2 eatery frontages.

    python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
"""
import sys
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from shapely import Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import buildings as art  # noqa: E402

FOOD = {'BISTRO', 'RESTAURACE'}
OLD = {'GALERIE', 'CUKRÁRNA'}


def parcels():
    city = art.City()
    for i, (record, shape) in enumerate(city.parcels):
        if record['id'] in art.EATERIES:
            yield record, shape, city.parts[i], city


def bake(args, calls=None, plain=False, *, dining=True):
    """Bake one building. plain=True drops the eatery table (the old art)."""
    house = art.Building(*args, defaultdict(art.Batch))
    if plain:
        house.eatery = {}
    original = art.shopfront

    def front(*a, **kw):
        if calls is not None:
            calls.append((a, kw))
        return original(*a, **kw)

    with patch.object(art, 'shopfront', front):
        house.bake(dining=dining)
    return house


class EateryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = list(parcels())

    def test_only_two_buildings(self):
        self.assertEqual(set(art.EATERIES), {'35184401000471', '35184401000472'})
        self.assertEqual(len(self.sites), 2)
        self.assertIn(art.EATERY_CASES, art.EATERIES)

    def test_food_categories_and_no_old_displays(self):
        for record, shape, parts, city in self.sites:
            calls = []
            house = bake((record, shape, parts, city), calls)
            primary = [(a, kw) for a, kw in calls if a[0] is house.primary]
            self.assertEqual(len(primary), len(art.EATERIES[record['id']]))
            signs = {}
            for a, kw in primary:
                self.assertTrue(kw['eatery'])
                tile = art.SHOPS[a[5]][0]
                self.assertIn(tile, FOOD, 'glazing tile must show food service')
                if kw['lettering'] is not None:
                    # The historic entrance occupies bay 2 between the glazing.
                    bay = round((a[1] - primary[0][0][1]) / (a[2] - a[1]))
                    self.assertNotIn(bay, signs)
                    signs[bay] = art.SHOPS[kw['lettering']][0]
            expected = {3: 'BISTRO'} if record['id'] == '35184401000471' else {0: 'RESTAURACE', 4: 'BISTRO'}
            self.assertEqual(signs, expected)
            # No Prague prints in either frontage; the gallery and cakes are gone.
            self.assertFalse(house.batches['Prints'].points)
            self.assertFalse(OLD.intersection(signs.values()))

    def test_room_furniture_reaches_the_floor(self):
        # Inside the room y=0 is the floor. The raised 30 cm glazing sill
        # still lets a standing viewer see below the tabletops and seats.
        args = next(s for s in self.sites if s[0]['id'] == art.EATERY_CASES)
        supports = defaultdict(list)
        draw = art.Eatery.block

        def capture(room, x0, x1, y0, y1, d0, d1, material):
            if material in ('303234', '995731', '35363a', '45403c'):
                supports[material].append(y0)
            return draw(room, x0, x1, y0, y1, d0, d1, material)

        with patch.object(art.Eatery, 'block', capture):
            bake(args, dining=False)  # Count only the original front.
        # Two stools, four chairs, two pedestals, one window counter.
        self.assertEqual(dict(supports), {'303234': [0]*2, '995731': [0]*16,
                                          '35363a': [0]*2, '45403c': [0]})

    def test_cases_replace_the_three_windows(self):
        record, shape, parts, city = next(s for s in self.sites if s[0]['id'] == art.EATERY_CASES)
        house = bake((record, shape, parts, city), dining=False)
        self.assertEqual(len(house.primary.openings), 3)
        glass = house.batches['ShopGlass'].export((0, 0), 'ShopGlass')
        self.assertEqual(len(glass['indices']), 3*6)
        # Rooms stay inside the mapped footprint (render only, no collision).
        room = np.asarray(house.batches['Showcase'].points)
        self.assertGreater(len(room), 1000)
        # The lining meets the glass 5 cm proud of the wall plane, behind the
        # 5.5 cm surround. Nothing else leaves the footprint.
        outside = max(shape.exterior.distance(Point(x, z)) for x, _, z in room
                      if not shape.contains(Point(x, z)))
        self.assertLess(outside, .056)
        self.assertLess(room[:, 1].max(), house.level(1))
        self.assertGreaterEqual(room[:, 1].min(), house.bottom)  # bay ground, never below the plinth

    def test_seeded_layout_entrances_unchanged(self):
        # The eatery table must not move a door, threshold or path.
        for record, shape, parts, city in self.sites:
            args = record, shape, parts, city
            fitted, plain = bake(args), bake(args, plain=True)
            self.assertEqual(plain.eatery, {})
            for stream in ('rng', 'layout', 'details', 'decor'):
                self.assertEqual(getattr(fitted, stream).getstate(), getattr(plain, stream).getstate())
            self.assertEqual(fitted.entrances, plain.entrances)
            for ours, theirs in zip(fitted.descriptors(), plain.descriptors()):
                self.assertEqual(list(fitted.bays(*ours, fitted.base, fitted.eaves)),
                                 list(plain.bays(*theirs, plain.base, plain.eaves)))

    def test_bake_is_reproducible(self):
        import check_plzenska
        for record, shape, parts, city in self.sites:
            args = record, shape, parts, city
            self.assertEqual(check_plzenska.digest(bake(args)), check_plzenska.digest(bake(args)))

    def test_other_buildings_and_atlas_unchanged(self):
        import check_plzenska
        report = check_plzenska.compare()
        self.assertEqual(set(report['changed']), set(art.EATERIES))
        self.assertTrue(all(report['streams'].values()))
        self.assertFalse(report['missing'])
        self.assertTrue(report['atlas_bytes_equal'])
        self.assertFalse(report['atlas_cells_changed'])


if __name__ == '__main__':
    unittest.main()
