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
