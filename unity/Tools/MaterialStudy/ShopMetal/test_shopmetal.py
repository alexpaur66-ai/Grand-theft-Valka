"""Offline tests for the shop metal study. No network, no Unity."""
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shopmetal as m  # noqa: E402


class Tiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alu = m.brushed_aluminium()
        cls.steel = m.painted_steel()

    def test_deterministic(self):
        again = m.brushed_aluminium()
        self.assertTrue(np.array_equal(again['normal'], self.alu['normal']))

    def test_unit_normals_facing_out(self):
        for t in (self.alu, self.steel):
            n = t['normal']
            self.assertLess(abs(np.linalg.norm(n, axis=-1) - 1).max(), 1e-9)
            self.assertGreater(n[..., 2].min(), .8)

    def test_brushing_runs_along_v(self):
        across = np.std(self.alu['normal'][..., 0])
        along = np.std(self.alu['normal'][..., 1])
        self.assertGreater(across, 5 * along)

    def test_aluminium_wraps(self):
        # The last column and row continue into the first as smoothly as inside the tile.
        n = self.alu['normal'][..., 0]
        inner = np.abs(np.diff(n, axis=1)).mean()
        edge = np.abs(n[:, 0] - n[:, -1]).mean()
        self.assertLess(edge, 1.5 * inner)

    def test_scuffs_sit_low(self):
        s = self.steel['scuff']
        self.assertGreater(s[:30].mean(), 10 * s[128:].mean())


class Shading(unittest.TestCase):
    def test_ggx_matches_urp_formula_by_hand(self):
        n, l, v = np.array([0, 0, 1.0]), m.direction(30, 20), m.direction(-30, 20)
        s = .6
        a = (1 - s) ** 2
        h = (l + v) / np.linalg.norm(l + v)
        d = h[2] ** 2 * (a * a - 1) + 1.00001
        expected = a * a / (d * d * max(.1, float(np.dot(l, h)) ** 2) * (a * 4 + 2))
        self.assertAlmostEqual(float(m.ggx_spec(n, l, v, s)), expected, places=9)

    def test_srgb_round_trip(self):
        self.assertEqual(m.hex_of_linear(m.hex_linear(0x2b3134)), '2b3134')

    def test_paint_f0_from_ior(self):
        self.assertAlmostEqual(((m.PAINT_IOR - 1) / (m.PAINT_IOR + 1)) ** 2, .04)

    def test_mip_normal_shortens(self):
        chain = m.mip_chain(m.brushed_aluminium()['normal'])
        lengths = [np.linalg.norm(c, axis=-1).mean() for c in chain]
        self.assertTrue(all(b <= a + 1e-12 for a, b in zip(lengths, lengths[1:])))


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads(m.RESULTS.read_text())

    def test_mips_remove_most_shimmer(self):
        for row in self.r['shimmer']['aluminium']:
            self.assertLess(row['toksvig_fitted_k']['flicker'], .25 * row['nomip']['flicker'])
            self.assertLess(abs(row['toksvig_fitted_k']['bias']), .05)

    def test_isotropic_toksvig_overbrightens_brushing(self):
        self.assertTrue(all(row['toksvig_k1']['bias'] > .3 for row in self.r['shimmer']['aluminium']))

    def test_scale(self):
        self.assertEqual(self.r['scale']['mullion_face_texels'], 120)
        self.assertEqual(self.r['storage']['bc7_with_mips_bytes'], 87381)


if __name__ == '__main__':
    unittest.main()
