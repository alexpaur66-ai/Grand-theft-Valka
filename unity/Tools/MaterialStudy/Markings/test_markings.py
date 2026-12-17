import json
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
        self.assertEqual(min(chain[-1].shape), 1)
        self.assertAlmostEqual(chain[1].mean(), a.mean(), places=12)
        kept, scales = study.preserve(chain)
        target = study.coverage(chain[0])
        for k in kept[1:4]:
            self.assertLess(abs(study.coverage(k) - target), .02)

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


if __name__ == '__main__':
    unittest.main()
