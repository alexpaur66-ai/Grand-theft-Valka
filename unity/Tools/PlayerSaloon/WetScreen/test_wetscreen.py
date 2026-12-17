"""Checks for the saloon wet screen (tasks 428–430).

The layout tests read the committed layout.json and SaloonWipers.cs and run
anywhere. Tests that rebuild the glass need the pinned #308/#311 commits in
the clone (pinned.py) and are skipped otherwise."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402

DATA = json.loads((HERE / 'layout.json').read_text(encoding='utf8'))


def pinned_available():
    try:
        import pinned
        pinned.root()
        return True
    except Exception:
        return False


class Layout(unittest.TestCase):
    def test_pinned_heads_and_eye(self):
        p = DATA['pinned']
        self.assertTrue(p['coachwork'].startswith('2cbda45'))
        self.assertTrue(p['cabin'].startswith('4001b7a'))
        self.assertEqual(p['contract_version'], 3)
        self.assertEqual(p['eye'], [-0.38, 1.13, -0.02])

    def test_grid_is_the_built_glass(self):
        self.assertLess(DATA['grid_max_error_m'], 1e-5)

    def test_clearances(self):
        c = DATA['clearance']
        self.assertEqual(c['under_glass'], 0)          # no wiper vertex inside the glass, any sweep
        self.assertEqual(c['lip_cut_max'], 0)          # the lip never cuts the crown
        self.assertLess(c['lip_hover_max'], .028)      # GT check allowance
        for key in ('cowl', 'header', 'pillar'):
            self.assertGreater(c[key], .01, key)
        self.assertGreater(c['cabin'], .01)            # glass between blades and dash
        self.assertGreater(c['linkage_gap_min'], .03)

    def test_coverage_and_seat(self):
        self.assertGreater(DATA['coverage']['union'], .55)
        s = DATA['seat']
        self.assertTrue(s['sightlineClear'])
        self.assertGreater(s['sweptShareMin'], .45)
        self.assertEqual(s['poses'], 3 * 9 * 3 * 2)

    def test_shader_constants_match_layout(self):
        L, S = DATA['layout'], DATA['shader']
        self.assertAlmostEqual(S['RG_SALOON_INNER'], L['hinge'] - L['half'], places=4)
        self.assertAlmostEqual(S['RG_SALOON_OUTER'], L['hinge'] + L['half'], places=4)
        self.assertAlmostEqual(S['RG_SALOON_LIMIT_DRIVER'], np.radians(L['driverLimit']), places=6)

    def test_csharp_table(self):
        code = (HERE / 'SaloonWipers.cs').read_text(encoding='utf8')
        self.assertIn('static class SaloonWipers', code)
        self.assertNotIn('Crossover', code)
        self.assertEqual(len(re.findall(r'new Quaternion', code)), 4 * 101)
        pivot = [float(v) for v in re.search(r'DriverPivot = new Vector3\(([-\d.]+)f, ([-\d.]+)f, ([-\d.]+)f\)', code).groups()]
        self.assertEqual(pivot, DATA['mounts']['L'][0]['pivot'])

    def test_rain_demo(self):
        r = json.loads((HERE / 'rain-demo.json').read_text(encoding='utf8'))
        self.assertTrue(r['dry_rain_zero_all_zero'])
        self.assertLess(r['steady_wet_share_sightline_mean'], r['steady_wet_share_unswept_glass_mean'])
        self.assertLess(r['wet_share_after_first_stroke'], r['wet_share_no_wiper_6s'])


class Installer(unittest.TestCase):
    def scratch(self):
        tmp = Path(tempfile.mkdtemp())
        for rel in (install.SHADER, install.CSPROJ):
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            (tmp / rel).write_bytes((install.UNITY / rel).read_bytes())
        for rel in install.COPIES.values():
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        return tmp

    def test_dry_run_writes_nothing_then_applies_once(self):
        tmp = self.scratch()
        before = (tmp / install.SHADER).read_bytes()
        self.assertEqual(install.main(['--root', str(tmp)]), 0)
        self.assertEqual((tmp / install.SHADER).read_bytes(), before)
        self.assertEqual(install.main(['--root', str(tmp), '--apply']), 0)
        text = (tmp / install.SHADER).read_text(encoding='utf8')
        self.assertEqual(text.count('saloon ? RG_SALOON_'), 7)
        self.assertIn('bool saloon = _PragueRainWipe.w > 1.5;', text)
        self.assertEqual(install.main(['--root', str(tmp), '--apply']), 1)

    def test_refuses_crlf(self):
        tmp = self.scratch()
        p = tmp / install.SHADER
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        self.assertEqual(install.main(['--root', str(tmp), '--apply']), 1)
        self.assertFalse((tmp / install.COPIES['SaloonWipers.cs']).exists())


@unittest.skipUnless(pinned_available(), 'pinned #308/#311 commits not in this clone')
class Rebuild(unittest.TestCase):
    def test_outputs_current(self):
        r = subprocess.run([sys.executable, '-B', str(HERE / 'wetscreen.py'), '--check'],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
