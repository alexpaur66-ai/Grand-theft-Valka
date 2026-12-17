import json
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
        for token in ('Valley(floor(row), float(column))',
                      'return _PragueWeather == 2 || _PragueWeather == 3;',
                      'float fadeStart = .88;',
                      'if (_PragueWeather == 2) fadeStart = .40;',
                      'else if (_PragueWeather == 3) fadeStart = .70;',
                      'smoothstep(fadeStart, 1.015, -ray.y*775/clamp(above, 12, 94))',
                      'float4(2018.7, -1041.5, 11.3, 124.3)', 'BankSlope(7u, 4974.9561, eye, ray)',
                      'pigment = fog*(.34*c.a + .38*paint)'):
            self.assertIn(token, src)

    def test_atlas_reads_columns_and_rows_with_independent_bilinear_weights(self):
        with vv.Image.open(vv.ATLAS) as image:
            raw = np.asarray(image.convert('RGBA'))
        row, col = 385, 2196
        wanted = (raw[row, col] * .1875 + raw[row, col+1] * .0625
                  + raw[row+1, col] * .5625 + raw[row+1, col+1] * .1875) / 255.
        np.testing.assert_allclose(self.atlas.sample(col+.25, row+.75), wanted, atol=1e-12)
        np.testing.assert_allclose(self.atlas.sample(-4, 700), raw[-1, 0] / 255., atol=1e-12)

    def test_section_slopes_against_the_radar_posts(self):
        radar = np.loadtxt(HERE.parent / 'Horizon' / 'ridge.csv', delimiter=',')
        posts = np.array((-7, 0, .38, 6.5, 22.63, 82.28, 140.52, 170.75, 171, 177))
        eye = np.array((12., 62., -2090.))
        zs = (.927994 - (posts + 1015.)/1200.)*111230.
        for row, east in enumerate(vv.BANK):
            t = east-eye[0]
            rays = np.column_stack((np.ones(len(posts)), np.zeros(len(posts)), (zs-eye[2])/t))
            # The atlas stores metres above the 128 m offset. The game uses
            # the original metres relative to the 195.6539727 m world datum.
            y = np.interp(posts, np.arange(172), radar[row])-195.6539727
            np.testing.assert_allclose(vv.bank_slope(self.atlas, row, east, eye, rays),
                                       (y-eye[1])/t, rtol=0, atol=1e-12)

    def test_edge_change_only_at_dusk(self):
        eye = np.array((3.25, 62.1, -2085.26))
        ray = vv.rays_for(np.full(60, 62.), np.linspace(-4.9, -1, 60))
        sky = np.full((60, 3), .2)
        looks = {**vv.LOOKS, 'future_morning': {**vv.LOOKS['afternoon'], 'weather': 4}}
        for look, state in looks.items():
            same = look not in ('blue_hour', 'night')
            a, _ = vv.east_bank(self.atlas, sky, ray, eye, state, vv.EDGE_STOCK)
            e = vv.fade_start(state['weather'])
            b, _ = vv.east_bank(self.atlas, sky, ray, eye, state, e)
            self.assertEqual(np.allclose(a, b), same, look)

    def test_skyline_untouched_above_crest(self):
        views = [
            ('Prague Towers', (3.25, 62.1, -2085.26), 62., .3, 1.2),
            ('Pankrác', (34.2, 54.157, -2108.19), 97.5, 1.4, 3.0),
        ]
        sky = np.full((30, 3), .2)
        for name, eye, bearing, bottom, top in views:
            ray = vv.rays_for(np.full(30, bearing), np.linspace(bottom, top, 30))
            for look in ('blue_hour', 'night'):
                a, before = vv.east_bank(self.atlas, sky, ray, eye, vv.LOOKS[look], vv.EDGE_STOCK)
                b, after = vv.east_bank(self.atlas, sky, ray, eye, vv.LOOKS[look], vv.fade_start(vv.LOOKS[look]['weather']))
                self.assertTrue((before == 2).any(), name)
                np.testing.assert_array_equal(before, after)
                np.testing.assert_array_equal(a, b)

    def test_fog_full_at_far_clip(self):
        look = vv.LOOKS['blue_hour']
        ray = vv.rays_for(np.array([62.]), np.array([-5.]))
        c, inten = vv.surface_fog(look, np.array([775.]), ray, np.array((3, 62, -2085)), np.zeros((1, 3)))
        self.assertLess(float(inten[0]), .001)

    def test_results_recorded(self):
        r = json.loads((HERE / 'results.json').read_text(encoding='utf-8'))
        for s in r['max_seam_step'].values():
            for look in ('blue_hour', 'night'):
                self.assertLess(s[look]['fitted'], s[look]['stock'])
            for look in ('afternoon', 'overcast'):
                self.assertEqual(s[look]['fitted'], s[look]['stock'])


class HistoricalProposal(unittest.TestCase):
    def test_original_fixture_is_previewed_without_writes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            dst = root / install.SHADER.relative_to(install.ROOT)
            dst.parent.mkdir(parents=True)
            before = f'// original anchor\n{install.OLD}}}\n'
            dst.write_bytes(before.encode('utf-8'))
            self.assertEqual(install.plan(root), [(dst, before.replace(install.OLD, install.NEW))])
            self.assertEqual(0, install.main(['--root', str(root)]))
            self.assertEqual(before.encode('utf-8'), dst.read_bytes())
            dst.write_bytes(before.replace('\n', '\r\n').encode('utf-8'))
            with self.assertRaisesRegex(SystemExit, 'CRLF'):
                install.main(['--root', str(root)])

    def test_current_shader_is_ineligible_for_the_old_proposal(self):
        before = install.SHADER.read_bytes()
        with self.assertRaisesRegex(SystemExit, 'anchor matched 0 times'):
            install.main([])
        self.assertEqual(before, install.SHADER.read_bytes())


if __name__ == '__main__':
    unittest.main()
