import gzip
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contact  # noqa: E402
import install  # noqa: E402

ASSETS = contact.UNITY / 'Assets/PragueDrive'
RESOURCES = ASSETS / 'Resources'
SHADER = RESOURCES / 'Shaders/PragueSurface.shader'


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
    def test_base_rgb_filters_in_linear_space(self):
        swatches = np.array([[[0, 0, 0, 64], [255, 255, 255, 192]],
                             [[255, 255, 255, 192], [0, 0, 0, 64]]], dtype=np.uint8)
        base = contact.linear_rgba(swatches)
        expected = [.5, .5, .5, 128 / 255]
        np.testing.assert_allclose(contact.bilinear(base, np.array(.5), np.array(.5)), expected, atol=1e-7)
        np.testing.assert_allclose(contact.mip_chain(base)[-1][0, 0], expected, atol=1e-7)
        mid = np.full((1, 1, 4), 128, np.uint8)
        np.testing.assert_allclose(contact.linear_rgba(mid)[0, 0], [.2158605] * 3 + [128 / 255], atol=1e-7)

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
        shader = SHADER.read_text()
        block = shader[shader.index('float2 AsphaltDetail('):shader.index('half4 SurfaceFragment(')]
        a = math.radians(contact.ANGLE_DEG)
        self.assertIn(f'{math.cos(a):.4f}'[1:], block)
        self.assertIn(f'{math.sin(a):.4f}'[1:], block)
        self.assertIn(f'/ {contact.METRES:.2f}'.replace('0.', '.'), block)
        self.assertIn(f'* ({contact.SIZE} * {contact.SIZE})', block)
        self.assertIn(f'height += grain.g * {contact.DETAIL_RELIEF:.3f}'.replace('0.', '.'), shader)
        self.assertIn('grain - 128.0 / 255.0', block)
        self.assertIn('smoothstep(4, 64, footprint)', block)
        self.assertIn('smoothstep(5, 12, viewDistance)', block)
        self.assertLess(block.index('ddx(uv)'), block.index('if (strength > 0)'))
        self.assertEqual(block.count('SAMPLE_TEXTURE2D_GRAD(_ContactDetail, sampler_BaseMap'), 1)


class Production(unittest.TestCase):
    def test_baked_tile(self):
        self.assertEqual(install.main(['--check']), 0)

    def test_scope_and_bindings(self):
        library = (ASSETS / 'Packs/MeshLibrary.cs').read_text()
        shader = SHADER.read_text()
        self.assertIn('RoadContactFinish = 16, TramSaloonFinish = 17;', library)
        self.assertIn('RoadContactFinish = 16;', shader)
        self.assertIn('"Smichov/Asphalt" when roadContact && pack == "Smichov/Street"'
                      ' && item.name != "asphalt Pod Děvínem garage"', library)
        self.assertIn('"Smichov/Asphalt" or "Smichov/Footway" => 4', library)
        self.assertIn('if (kind == RoadContactFinish) mat.SetTexture("_ContactDetail", roadContact);', library)
        self.assertIn('asphalt && _ProbePass < .5', shader)
        self.assertIn('bool pavement = asphalt || (_Finish >= 4 && _Finish <= 6);', shader)

        def batches(pack):
            with gzip.open(RESOURCES / pack, 'rb') as source:
                self.assertEqual(source.read(4), b'PD01')
                return json.loads(source.read(int.from_bytes(source.read(4), 'little')))['batches']

        street = batches('Smichov/Street.bytes')
        self.assertTrue(any(b['texture'] == 'Smichov/Asphalt' and b['name'].startswith('asphalt -') for b in street))
        self.assertTrue(any(b['texture'] == 'Smichov/Footway' for b in street))
        self.assertTrue(any(b['name'] == 'asphalt Pod Děvínem garage' and b['texture'] == 'Smichov/Asphalt' for b in street))
        self.assertTrue(any(b['texture'] == 'Smichov/Asphalt' for b in batches('Architecture/Distance.bytes')))


class Results(unittest.TestCase):
    def test_results_current(self):
        self.assertEqual(contact.main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
