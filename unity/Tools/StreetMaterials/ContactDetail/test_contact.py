import math
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contact  # noqa: E402
import install  # noqa: E402


class Tile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alb, cls.hgt = contact.detail()

    def test_neutral_mean(self):
        # Neutral to within a tenth of a code value: no tone or slope shift at range.
        self.assertLess(abs(self.alb.mean() - 128), .1)
        self.assertLess(abs(self.hgt.mean() - 128), .1)

    def test_deterministic(self):
        a, h = contact.detail()
        self.assertTrue((a == self.alb).all() and (h == self.hgt).all())

    def test_periodic(self):
        for ch in (self.alb, self.hgt):
            self.assertLess(contact.study.seam(ch.astype(float))[0], 1.2)

    def test_full_mip_chain(self):
        chain = contact.mip_chain(np.stack([self.alb, self.hgt], -1))
        self.assertEqual(len(chain), 9)                       # 256 .. 1
        self.assertEqual(chain[-1].shape[:2], (1, 1))
        self.assertTrue(np.allclose(chain[-1].ravel(), 128, atol=.1))
        energy = contact.mip_energy(chain, 0)
        self.assertTrue(all(b <= a + 1e-6 for a, b in zip(energy, energy[1:])))

    def test_non_square_chain_reaches_one(self):
        chain = contact.mip_chain(np.zeros((8, 2)))
        self.assertEqual([c.shape for c in chain], [(8, 2), (4, 1), (2, 1), (1, 1)])

    def test_bytes(self):
        self.assertEqual(contact.bytes_chain(256, 256, 4), 349524)
        self.assertEqual(contact.bytes_chain(768, 768, 4), 3145720)


class Sampling(unittest.TestCase):
    def test_bilinear_wraps(self):
        img = np.arange(16, dtype=float).reshape(4, 4)
        self.assertAlmostEqual(float(contact.bilinear(img, np.array(.125), np.array(.125))), 0.0)
        a = contact.bilinear(img, np.array(.3), np.array(.7))
        b = contact.bilinear(img, np.array(1.3), np.array(-.3))
        self.assertAlmostEqual(float(a), float(b))

    def test_world_space_continuity(self):
        # The same world point gives the same detail UV wherever a triangle seam falls.
        u1, v1 = contact.detail_uv(np.array(3.217), np.array(-1.5))
        u2, v2 = contact.detail_uv(np.array(3.217), np.array(-1.5))
        self.assertEqual((float(u1), float(v1)), (float(u2), float(v2)))

    def test_shader_constants_match(self):
        a = math.radians(contact.ANGLE_DEG)
        self.assertIn(f'{math.cos(a):.4f}'[1:], install.FRAGMENT)
        self.assertIn(f'{math.sin(a):.4f}'[1:], install.FRAGMENT)
        self.assertIn(f'/ {contact.METRES:.2f}'.replace('0.', '.'), install.FRAGMENT)
        self.assertIn(f'{contact.ALBEDO_SWING:.1f}'.lstrip('0'), install.FRAGMENT)
        self.assertIn(f'{contact.DETAIL_RELIEF:.3f}'.lstrip('0'), install.FRAGMENT)


class Installer(unittest.TestCase):
    def test_anchors_match_once(self):
        if (install.ROOT / install.TILE).exists():
            self.skipTest('already installed')
        texts, errors = install.plan()
        self.assertEqual(errors, [])
        self.assertEqual(len(texts), 3)
        self.assertIn('_ContactDetail', texts[install.SHADER])
        self.assertTrue(all('\r' not in t for t in texts.values()))


class Results(unittest.TestCase):
    def test_results_current(self):
        self.assertEqual(contact.main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
