"""Checks for the hill furniture."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from furniture_check import FurnitureChecks, build_rec, manifest, region_hits
import hill  # noqa: E402


class HillTests(FurnitureChecks, unittest.TestCase):
    MODULE = hill
    GLOW_KEYS = {'floor_lamp'}

    def test_platter_sits_on_the_player(self):
        rec, a = build_rec(hill, 'turntable')
        px, py, pz = a['platter_centre']
        platters = [c for c in rec.calls if c[0] == 'rod' and c[3] == 0.15]
        self.assertEqual(len(platters), 1)
        _, base, top, *_ = platters[0]
        self.assertEqual((top[0], top[2]), (px, pz))
        self.assertAlmostEqual(top[1], py)
        self.assertGreater(py, 0.70)  # above the cabinet top

    def test_bulb_is_inside_the_shade(self):
        rec, a = build_rec(hill, 'floor_lamp')
        bx, by, bz = a['bulb']
        self.assertTrue(1.34 < by < 1.68)
        self.assertLess(math.hypot(bx, bz), 0.13)
        glow = [c for c in rec.calls if 'glow' in c][0]
        self.assertEqual(glow[1], a['bulb'])

    def test_lid_clears_the_wall_and_ceiling(self):
        rec, _ = build_rec(hill, 'turntable')
        lid = [c for c in rec.calls if c[0] == 'face' and c[3] == 'glass']
        self.assertEqual(len(lid), 6)
        top = max(p[1] for c in lid for p in c[1])
        self.assertLess(top, 1.10)

    def test_space_under_the_chair_and_cabinet(self):
        rec, _ = build_rec(hill, 'armchair')
        self.assertEqual(region_hits(rec, (-0.22, 0.02, -0.18), (0.22, 0.19, 0.18)), [])
        rec, _ = build_rec(hill, 'turntable')
        self.assertEqual(region_hits(rec, (-0.50, 0.01, -0.12), (0.50, 0.155, 0.12)), [])

    def test_sleeves_fit_the_open_bay(self):
        rec, _ = build_rec(hill, 'turntable')
        sleeves = [b for b, c in zip(rec.boxes, rec.calls) if c[0] == 'box' and c[2][1] == 0.315]
        self.assertGreater(len(sleeves), 60)
        for lo, hi, label in sleeves:
            self.assertGreaterEqual(lo[0], -0.62 - 1e-9, label)
            self.assertLessEqual(hi[0], -0.1325 + 1e-9, label)
            self.assertLessEqual(hi[1], 0.61 + 1e-9, label)


if __name__ == '__main__':
    if '--manifest' in sys.argv:
        manifest(hill)
    else:
        unittest.main()
