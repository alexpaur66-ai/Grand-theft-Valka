"""ReverseView: the shape check, the audit and the stored results agree.

    python3 -B -m unittest discover -s unity/Tools/Cabin/ReverseView -p 'test_*.py'
Needs .NET 8 on PATH (skips otherwise), NumPy and the repository's packs.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reverse_view as rv  # noqa: E402


@unittest.skipUnless(shutil.which('dotnet'), '.NET 8 not on PATH')
class ReverseViewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        dump = tmp / 'shape.json'
        subprocess.run(['dotnet', 'run', '-c', 'Release', '--project', str(HERE / 'check'), '--', '--dump', str(dump)],
                       check=True, capture_output=True, env=dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT='1'))
        cls.shape = json.loads(dump.read_text())
        cls.result = rv.audit(cls.shape)
        cls.stored = json.loads((HERE / 'results.json').read_text())

    def test_results_current(self):
        self.assertEqual(json.loads(json.dumps(self.result)), self.stored)

    def test_fits_the_cabin(self):
        r = self.result
        self.assertEqual(r['wet_pane_in_front_of_mirror'], 0)
        self.assertGreater(r['glass_and_housing_to_wet_pane_min_m'], .004)
        lo, hi = r['mount_glass_face_to_wet_pane_m']
        self.assertGreater(lo, -.001)
        self.assertLess(hi, .003)

    def test_instruments_and_view(self):
        r = self.result
        self.assertEqual(r['cluster_points_hidden_by_mirror'], 0)
        self.assertLess(r['seat_view_blocked_by_mirror_pct'], 8)
        self.assertEqual(r['glass_on_screen_pct_by_look_yaw']['20'], 100.0)

    def test_image(self):
        r = self.result
        self.assertLess(r['uv_mapping_worst_px'], .5)
        self.assertGreater(r['width_seen_10m_behind_m'], 5)
        self.assertLess(r['rays_above_horizon_pct'], 15)
        self.assertLessEqual(self.shape['width'] * self.shape['height'], 384 * 140)


if __name__ == '__main__':
    unittest.main()
