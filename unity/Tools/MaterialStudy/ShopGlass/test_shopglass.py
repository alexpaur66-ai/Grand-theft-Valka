"""Checks for the Anděl shop glass study (tasks 356–358).

    python3 -I -B -m unittest discover -s unity/Tools/MaterialStudy/ShopGlass -p 'test_*.py'
"""
import json
import re
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shopglass as sg  # noqa: E402

RESULTS = json.loads((HERE / 'results.json').read_text(encoding='utf-8'))


class ShopGlassTest(unittest.TestCase):
    def test_results_are_current(self):
        text = json.dumps(sg.study(), indent=1, ensure_ascii=False) + '\n'
        self.assertEqual(text, (HERE / 'results.json').read_text(encoding='utf-8'))

    def test_one_storefront_only(self):
        s = RESULTS['storefront']
        self.assertEqual(s['others_touching_box'], 0)
        self.assertEqual(s['target_samples_inside'], s['samples_per_quad'])
        self.assertEqual(s['quad'], 22)

    def test_bars_match_the_bake(self):
        baked = np.array(RESULTS['storefront']['baked_tall_bar_u'])
        for j in sg.JAMBS[1:]:
            # Both faces of each baked bar lie BAR either side of the centre.
            for face in (j - sg.BAR, j + sg.BAR):
                self.assertLess(float(np.min(np.abs(baked - face))), .003, (j, face))

    def test_fresnel(self):
        c = np.cos(np.radians(np.arange(0, 90, 5.0)))
        reflect, _, transmit = sg.proposed(c)
        self.assertAlmostEqual(float(reflect[0]), 2 * .04 / 1.04, places=4)
        self.assertTrue(.88 < transmit[0] < .92)
        self.assertTrue(np.all(np.diff(reflect) >= 0))
        self.assertTrue(np.all(np.diff(transmit) <= 0))
        self.assertTrue(np.all(reflect + transmit <= 1))

    def test_no_texture_or_pass(self):
        code = re.sub(r'//.*', '', sg.HLSL)
        for word in ('SAMPLE', 'tex2D', 'Texture', 'TEXTURE', 'discard', 'clip('):
            self.assertNotIn(word, code)

    def test_gasket_is_stable(self):
        self.assertLess(RESULTS['far_gasket_flicker'], .05)
        for row in RESULTS['gasket'].values():
            self.assertLess(row['pane_area_mean_cover'], .03)

    def test_integration_diff_is_zero_context(self):
        diff = (HERE / 'integration.diff').read_text(encoding='utf-8')
        for line in diff.splitlines():
            if line.startswith('@@'):
                self.assertRegex(line, r'^@@ -\d+,0 \+\d+(,\d+)? @@')
            elif line.startswith('-') and not line.startswith('---'):
                self.fail('integration only adds lines')
        added = diff.split('+++ b/unity/Assets/PragueDrive/Resources/Shaders/ShopGlass.hlsl\n')[1]
        body = ''.join(l[1:] + '\n' for l in added.splitlines() if l.startswith('+') and not l.startswith('+++'))
        body = body.split('fileFormatVersion')[0]
        self.assertIn(sg.HLSL.rstrip('\n'), body)


if __name__ == '__main__':
    unittest.main()
