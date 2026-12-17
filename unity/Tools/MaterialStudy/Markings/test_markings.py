import json
import sys
import unittest
from pathlib import Path

import numpy as np

import study

RESULTS = json.loads((Path(__file__).parent / 'results.json').read_text(encoding='utf-8'))


class Markings(unittest.TestCase):
    def test_box_chain_and_preserved_coverage(self):
        rng = np.random.default_rng(1)
        a = rng.random((64, 32))
        chain = study.mips(a)
        self.assertEqual(chain[-1].shape, (1, 1))
        self.assertAlmostEqual(chain[1].mean(), a.mean(), places=12)
        kept, scales = study.preserve(chain)
        target = study.coverage(chain[0])
        for k in kept[1:4]:
            self.assertLess(abs(study.coverage(k) - target), .02)

    def test_long_axis_and_non_power_of_two(self):
        for shape in ((1024, 128), (8, 1), (1, 16), (1, 1), (27, 13)):
            grid = np.arange(np.prod(shape), dtype=float).reshape(shape)
            levels = study.mips(grid)
            self.assertEqual(levels[-1].shape, (1, 1))
            self.assertEqual(len(levels), max(shape).bit_length())
            for level in levels:
                self.assertAlmostEqual(float(level.mean()), float(grid.mean()), places=10)
        self.assertEqual(RESULTS['texture']['texture']['levels'], 11)
        self.assertEqual(RESULTS['texture']['texture']['bytes_rgba_with_mips'], 699068)

    def test_repeat_and_bilinear_blend_at_shared_uv(self):
        # In a 4×4 grid the first sample sits 1/4 texel before the first
        # 2×2 centre on each axis. Repeat wrap includes the opposite corner.
        base = np.zeros((4, 4))
        coarse = np.array([[1., 0.], [0., 0.]])
        chain = [base, coarse, np.array([[.25]])]
        expected = np.outer([.75, .75, .25, .25], [.75, .75, .25, .25])
        np.testing.assert_allclose(study.sample(chain, 1), expected)
        np.testing.assert_allclose(study.sample(chain, 1.75), expected*.25 + .25*.75)
        np.testing.assert_array_equal(study.sample(chain, -1), base)
        np.testing.assert_array_equal(study.sample(chain, 9), .25)
        long_chain = [np.zeros((1024,128))] * 8 + [np.array([[0.], [1.], [0.], [1.]]),
                                                       np.ones((2,1)), np.ones((1,1))]
        distant = study.sample(long_chain, 8.92)
        self.assertGreaterEqual(distant.min(), .92)
        self.assertGreater(distant.max() - distant.min(), .07)

    def test_mip_level_grows_with_distance(self):
        levels = [study.level(d, 1.1, .004) for d in study.DISTANCES]
        self.assertEqual(levels, sorted(levels))
        self.assertLess(study.level(5, 1.65, .004), study.level(5, 1.1, .004) + 1e-9)

    def test_shipped_texture_findings(self):
        cov = RESULTS['texture']['coverage_by_level']
        self.assertGreater(cov['current'][-1], cov['current'][0])          # flakes fill in
        self.assertTrue(all(abs(c - cov['preserved'][0]) < .05 for c in cov['preserved'][:6]))

    def test_bake_checks(self):
        result, mask = study.build()
        _, again = study.build()
        self.assertTrue(np.array_equal(mask, again))
        b = result['bake']
        self.assertEqual(b['tactile_overlap_m2'], 0)
        self.assertEqual(b['platform_overlap_m2'], 0)
        self.assertGreaterEqual(b['weber_contrast']['share'], study.MIN_CONTRAST_SHARE)
        self.assertGreater(b['wheel_paths'], 0)

    def test_installed_wear_keeps_all_paved_bars(self):
        sys.path.insert(0, str(study.SMICHOV))
        sys.path.insert(0, str(study.SMICHOV.parent / 'EveningRooms'))
        import shapely as sh
        from evening_rooms import read_pack
        from markings import ANDEL_PAINT, ANDEL_ZEBRA, andel_zebra, markings
        from surfaces import make_layers
        from tactile import SETBACK, platforms, strip

        paint = [mesh for mesh in read_pack(study.RES / 'Street.bytes') if mesh['texture'] == 'Smichov/Paint']
        [worn] = [mesh for mesh in paint if mesh['name'] == ANDEL_PAINT]
        self.assertEqual(worn['mode'], 'cutout')
        self.assertTrue(np.all(worn['colors'] == 255))
        xyz = worn['positions'][worn['indices']]
        footprint = sh.union_all(sh.polygons(xyz[:, :, [0, 2]]))
        _, strips = markings(make_layers()['road'])
        expected = andel_zebra(strips)
        self.assertLess(footprint.symmetric_difference(expected).area, .0002)
        bars = [shape for label, shape in zip(strips.labels, strips.shapes) if label == ANDEL_ZEBRA]
        self.assertEqual(sum(footprint.intersection(bar).area > .9 for bar in bars), 15)
        decks = platforms()
        for deck in decks.values():
            self.assertLess(footprint.intersection(deck).area, .000001)
        for key, setback in SETBACK.items():
            self.assertLess(footprint.intersection(strip(decks[key], setback)[0]).area, .000001)


if __name__ == '__main__':
    unittest.main()
