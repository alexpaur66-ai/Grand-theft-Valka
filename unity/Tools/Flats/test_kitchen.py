"""Checks for the kitchen furniture."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from furniture_check import FurnitureChecks, build_rec, manifest, region_hits, coplanar_overlaps
import kitchen  # noqa: E402


class KitchenTests(FurnitureChecks, unittest.TestCase):
    MODULE = kitchen
    GLOW_KEYS = set()

    def test_both_tints_share_geometry(self):
        for key in kitchen.KEYS:
            with self.subTest(key=key):
                a, pa = build_rec(kitchen, key, tint=0)
                b, pb = build_rec(kitchen, key, tint=1)
                self.assertEqual(pa, pb)
                self.assertEqual(a.lo, b.lo)
                self.assertEqual(a.hi, b.hi)
                self.assertEqual(len(a.calls), len(b.calls))
                changed = 0
                for ca, cb in zip(a.calls, b.calls):
                    self.assertEqual(ca[0], cb[0])
                    geo_a = [v for v in ca if not (isinstance(v, str) and v.startswith('#'))]
                    geo_b = [v for v in cb if not (isinstance(v, str) and v.startswith('#'))]
                    self.assertEqual(geo_a, geo_b)
                    changed += ca != cb
                self.assertGreater(changed, 0)
                self.assertEqual(coplanar_overlaps(b), [])

    def test_tints_have_the_same_keys(self):
        self.assertEqual(len(kitchen.TINTS), 2)
        self.assertEqual(set(kitchen.TINTS[0]), set(kitchen.TINTS[1]))

    def test_negative_spaces(self):
        rec, _ = build_rec(kitchen, 'sink')
        self.assertEqual(region_hits(rec, (-0.55, 0.0, -0.30), (0.55, 0.065, -0.255)), [], 'toe kick')
        self.assertEqual(region_hits(rec, (0.06, 0.72, -0.16), (0.49, 0.86, 0.16)), [], 'bowl')
        rec, _ = build_rec(kitchen, 'breakfast')
        self.assertEqual(region_hits(rec, (-0.42, 0.03, -0.24), (0.42, 0.66, 0.24)), [], 'knee space')
        rec, _ = build_rec(kitchen, 'stove')
        self.assertEqual(region_hits(rec, (-0.20, 0.0, -0.18), (0.20, 0.035, 0.22)), [], 'under the feet')
        rec, _ = build_rec(kitchen, 'fridge')
        self.assertEqual(region_hits(rec, (0.226, 1.18, -0.2925), (0.244, 1.42, -0.2755)), [], 'handle grip')

    @staticmethod
    def emitted_bounds(call):
        from mesh import Mesh

        mesh = Mesh()
        getattr(mesh, call[0])(*call[1:])
        return mesh.bounds

    def test_sink_rack_supports_plates_and_tines(self):
        rec, _ = build_rec(kitchen, 'sink')
        rods = [call for call in rec.calls if call[0] == 'rod']
        rails = [call for call in rods if call[1][1] == call[2][1] == 0.906 and call[1][0] != call[2][0]]
        tines = [call for call in rods if call[3] == 0.0025]
        plates = [call for call in rods if call[5] == 'ceramic' and call[6] == 32]
        self.assertEqual(len(tines), 24)
        self.assertEqual(len(plates), 6)
        for item in tines + plates:
            x, _, z = item[1]
            bottom = self.emitted_bounds(item)[0][1]
            self.assertTrue(any(
                rail[1][0] < x < rail[2][0]
                and rail[1][2] == rail[2][2] == z
                and rail[1][1] <= bottom <= self.emitted_bounds(rail)[1][1]
                for rail in rails
            ), item)

    def test_towel_connects_to_its_fold_and_handle(self):
        rec, _ = build_rec(kitchen, 'sink')
        solid = [self.emitted_bounds(call) for call in rec.calls
                 if call[0] == 'box' and call[4] == 'fabric' and call[2][1] >= 0.012]
        self.assertEqual(len(solid), 2)
        (body_lo, body_hi), (fold_lo, fold_hi) = solid
        for axis in range(3):
            self.assertLess(max(body_lo[axis], fold_lo[axis]), min(body_hi[axis], fold_hi[axis]))
        handle = next(call for call in rec.calls if call[0] == 'rod' and call[1] == (-0.04, 0.68, -0.268))
        self.assertTrue(all(lo < p < hi for lo, p, hi in zip(fold_lo, handle[1], fold_hi)))

    def test_breakfast_drinkware_touches_its_support(self):
        rec, anchors = build_rec(kitchen, 'breakfast')
        points = [(anchors[name][0], anchors[name][2]) for name in ('mug_a', 'mug_b')]
        points += [(-0.36, 0.15), (0.40, -0.14)]  # jug and vase
        tops = [self.emitted_bounds(call) for call in rec.calls if call[0] == 'box' and call[1][1] >= 0.745]
        for x, z in points:
            feet = [call for call in rec.calls if call[0] == 'rod' and (call[1][0], call[1][2]) == (x, z)]
            bottom = min(self.emitted_bounds(call)[0][1] for call in feet)
            support = max(hi[1] for lo, hi in tops if lo[0] <= x <= hi[0] and lo[2] <= z <= hi[2])
            self.assertAlmostEqual(bottom, support, places=9)

    def test_contacts(self):
        rec, a = build_rec(kitchen, 'stove')
        pots = [c for c in rec.calls if c[0] == 'rod' and c[3] == 0.07]
        self.assertEqual(len(pots), 1)
        self.assertAlmostEqual(pots[0][1][1], 0.931)  # kettle base sits on the pan supports
        rec, a = build_rec(kitchen, 'sink')
        self.assertLess(a['tap_outlet'][1], 1.10)
        self.assertTrue(0.05 < a['tap_outlet'][0] < 0.50 and -0.17 < a['tap_outlet'][2] < 0.17)


if __name__ == '__main__':
    if '--manifest' in sys.argv:
        manifest(kitchen)
    else:
        unittest.main()
