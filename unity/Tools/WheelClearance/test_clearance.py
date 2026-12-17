"""python3 -I -m unittest discover -s unity/Tools/WheelClearance -p 'test_*.py'"""
import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clearance as cl  # noqa: E402


class Conventions(unittest.TestCase):
    def test_unity_rotations(self):
        # Quaternion.Euler(90, 0, 0) * up == forward; Euler(0, 0, 90) * right == up;
        # AngleAxis(90, up) * forward == right.
        np.testing.assert_allclose(cl.rot_x(90) @ [0, 1, 0], [0, 0, 1], atol=1e-12)
        np.testing.assert_allclose(cl.rot_z(90) @ [1, 0, 0], [0, 1, 0], atol=1e-12)
        np.testing.assert_allclose(cl.rot_y(90) @ [0, 0, 1], [1, 0, 0], atol=1e-12)

    def test_positive_pitch_drops_the_nose(self):
        self.assertLess((cl.lean(5, 0) @ [0, 0, 1])[1], 0)

    def test_constants_from_source(self):
        c = cl.constants()
        self.assertEqual((c['axle'], c['track'], c['tyre'], c['stop'], c['pivot']), (1.24, .766, .309, .058, .508))
        self.assertAlmostEqual(c['lock_deg'], math.degrees(.637), places=6)

    def test_solid_distance_sign(self):
        prof = np.array([[-.1, .3], [0, .3], [.1, .3]])
        d = cl.solid_distance(prof, np.array([0, 0, 0, .2]), np.array([.2, .35, .3, .3]))
        np.testing.assert_allclose(d, [-.1, .05, 0, .1], atol=1e-9)


    def test_pruned_distance_matches_the_complete_sample_set(self):
        prof = np.array([[-.105, .215], [-.067, .28], [0., .31], [.08, .285], [.125, .20]])
        rng = np.random.default_rng(470)
        for offset in (0, .13, .45):
            a = rng.uniform(-.25, .25, 2500) + offset
            r = rng.uniform(.08, .62, len(a))
            gap, k = cl.closest_sample(prof, a, r)
            full = cl.solid_distance(prof, a, r)
            self.assertEqual(k, int(np.argmin(full)))
            self.assertAlmostEqual(gap, full.min(), delta=1e-12)


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gt = cl.Gt()

    def test_tyre_profile_matches_rig(self):
        for n in cl.NAMES:
            self.assertAlmostEqual(self.gt.prof[n][:, 1].max(), .309, places=4)

    def test_hub_round_trip_at_rest(self):
        hub, R = self.gt.hub_in_body(0, .309, 0, 0, 0)
        np.testing.assert_allclose(hub, [-.766, .309, 1.24], atol=1e-12)

    def test_production_stop_clears_the_arch_roof(self):
        arch = ['undertray', 'inner liner', 'body']
        rest = self.gt.clearance(0, 0, 0, skip=arch)[0]
        at_stop = self.gt.clearance(0, 0, self.gt.c['stop'], skip=arch)[0]
        self.assertGreater(at_stop, 0)
        self.assertAlmostEqual(rest - at_stop, self.gt.c['stop'], delta=.003)

    def test_prototype_travel_enters_the_arch(self):
        arch = ['undertray', 'inner liner', 'body']
        self.assertLess(self.gt.clearance(2, 0, self.gt.c['stop'] + .035, skip=arch)[0], -.02)

    def test_straight_wheel_clears_everything_at_rest(self):
        for i in range(4):
            self.assertGreater(self.gt.clearance(i, 0, 0)[0], .02)

    def test_installed_wheel_uses_the_production_lock(self):
        for i in (0, 1):
            for angle in (-43.5, 43.5):
                self.assertGreater(self.gt.clearance(i, angle, self.gt.c['stop'])[0], 0)

    def test_mirror_symmetry(self):
        a = self.gt.clearance(0, 20, .03)[0]
        b = self.gt.clearance(1, -20, .03)[0]
        self.assertAlmostEqual(a, b, delta=.002)


if __name__ == '__main__':
    unittest.main()
