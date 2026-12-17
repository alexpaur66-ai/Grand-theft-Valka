import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import valley_view as vv  # noqa: E402


class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas = vv.Atlas()

    def test_shader_still_matches_port(self):
        src = vv.SKY_SHADER.read_text(encoding='utf-8')
        for token in ('smoothstep(.88, 1.015, -ray.y*775/clamp(above, 12, 94))',
                      'float4(2018.7, -1041.5, 11.3, 124.3)', 'BankSlope(7u, 4974.9561, eye, ray)',
                      'pigment = fog*(.34*c.a + .38*paint)'):
            self.assertIn(token, src)

    def test_edge_change_only_at_dusk(self):
        eye = np.array((3.25, 62.1, -2085.26))
        ray = vv.rays_for(np.full(60, 62.), np.linspace(-4.9, -1, 60))
        sky = np.full((60, 3), .2)
        for look, same in (('afternoon', True), ('overcast', True), ('blue_hour', False)):
            a, _ = vv.east_bank(self.atlas, sky, ray, eye, vv.LOOKS[look], vv.EDGE_STOCK)
            e = vv.EDGE_DUSK if vv.LOOKS[look]['weather'] >= 2 else vv.EDGE_STOCK
            b, _ = vv.east_bank(self.atlas, sky, ray, eye, vv.LOOKS[look], e)
            self.assertEqual(np.allclose(a, b), same, look)

    def test_towers_untouched_above_crest(self):
        eye = np.array((3.25, 62.1, -2085.26))
        ray = vv.rays_for(np.full(30, 62.), np.linspace(.3, 1.2, 30))
        sky = np.full((30, 3), .2)
        a, la = vv.east_bank(self.atlas, sky, ray, eye, vv.LOOKS['blue_hour'], vv.EDGE_STOCK)
        b, lb = vv.east_bank(self.atlas, sky, ray, eye, vv.LOOKS['blue_hour'], vv.EDGE_DUSK)
        self.assertTrue((la == 2).any(), 'Grand Hotel slabs expected on bearing 62')
        np.testing.assert_allclose(a, b)

    def test_fog_full_at_far_clip(self):
        look = vv.LOOKS['blue_hour']
        ray = vv.rays_for(np.array([62.]), np.array([-5.]))
        c, inten = vv.surface_fog(look, np.array([775.]), ray, np.array((3, 62, -2085)), np.zeros((1, 3)))
        self.assertLess(float(inten[0]), .001)

    def test_results_recorded(self):
        r = json.loads((HERE / 'results.json').read_text(encoding='utf-8'))
        s = r['max_seam_step']['flat window']
        self.assertLess(s['blue_hour']['proposed'], s['blue_hour']['stock'])
        self.assertEqual(s['afternoon']['proposed'], s['afternoon']['stock'])


class Installer(unittest.TestCase):
    def test_scratch_apply_once(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            dst = root / install.SHADER.relative_to(install.ROOT)
            dst.parent.mkdir(parents=True)
            shutil.copy(install.SHADER, dst)
            install.main(['--apply', '--root', str(root)])
            text = dst.read_text(encoding='utf-8')
            self.assertEqual(text.count('_PragueWeather >= 2 ? .40 : .88'), 1)
            with self.assertRaises(SystemExit):
                install.main(['--apply', '--root', str(root)])
            dst.write_bytes(install.SHADER.read_bytes().replace(b'\n', b'\r\n'))
            with self.assertRaises(SystemExit):
                install.main(['--root', str(root)])

    def test_dry_run_writes_nothing(self):
        before = install.SHADER.read_bytes()
        install.main([])
        self.assertEqual(before, install.SHADER.read_bytes())


if __name__ == '__main__':
    unittest.main()
