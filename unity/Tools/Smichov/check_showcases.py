"""Check the four Anděl display cases and their effect on the seeded street layout."""
from collections import Counter, defaultdict
import unittest
from unittest.mock import patch

import numpy as np

import buildings as art


def bake(args, displays):
    house = art.Building(*args, defaultdict(art.Batch))
    original = art.shopfront

    def front(*args, **kwargs):
        if not displays:
            kwargs.pop('display_case', None)
        original(*args, **kwargs)

    with patch.object(art, 'shopfront', front):
        house.bake(dining=False)  # isolate the original front display cases
    return house


class DisplayTest(unittest.TestCase):
    def test_display_walls(self):
        city = art.City()
        cases = {art.FOTOGRAFIE: 1, art.EATERY_CASES: 3}
        found = set()
        for i, (record, polygon) in enumerate(city.parcels):
            key = record['id']
            if key not in cases:
                continue
            count = cases[key]
            found.add(key)
            args = record, polygon, city.parts[i], city
            flat, fitted = bake(args, False), bake(args, True)
            for stream in ('rng', 'layout', 'details', 'decor'):
                self.assertEqual(getattr(flat, stream).getstate(), getattr(fitted, stream).getstate())
            self.assertEqual(flat.entrances, fitted.entrances)
            # Only the case windows leave the shared opaque atlas batch.
            def panels(house):
                batch = house.batches[art.PANE]
                return Counter(zip(batch.points, batch.uv))
            before, after = panels(flat), panels(fitted)
            self.assertFalse(after-before)
            removed = before-after
            self.assertEqual(removed.total(), count*4)
            self.assertTrue(all(.5 < uv[1] < .75 for _, uv in removed))
            wall = fitted.primary
            self.assertEqual(len(wall.openings), count)
            glass = fitted.batches['ShopGlass'].export((0, 0), 'ShopGlass')
            self.assertEqual(count*6, len(glass['indices']))
            self.assertEqual(glass['mode'], 'glass')
            self.assertTrue((glass['colors'][:, 3] < 128).all())

            # Rebuild just the plaster. No horizontal stone bands or solid
            # backing walls should block the space between glass and displays.
            wall.lime = art.Batch()
            fitted.exterior(wall, 3)
            points = np.asarray(wall.lime.points)[wall.lime.indices]
            x = (points[..., 0]-wall.x)*wall.tx + (points[..., 2]-wall.z)*wall.tz
            y = points[..., 1]
            for a, b, sill, head in wall.openings:
                overlaps = ((x.max(1) > a+.001) & (x.min(1) < b-.001) &
                            (y.max(1) > sill+.001) & (y.min(1) < head-.001))
                self.assertFalse(overlaps.any(), key)
            if key == art.FOTOGRAFIE:
                self.assertEqual(len(fitted.batches['Prints'].indices), 10)
                a, b, _, _ = wall.openings[0]
                np.testing.assert_allclose(wall.xz((a + b)/2), [-.713, 35.279], atol=.006)
        self.assertEqual(found, set(cases))


if __name__ == '__main__':
    unittest.main()
