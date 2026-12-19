import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import install  # noqa: E402


def pinned_available():
    r = subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', 'f3c67f2^{commit}'], capture_output=True)
    s = subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', '9d8869c^{commit}'], capture_output=True)
    return r.returncode == 0 and s.returncode == 0


class Site(unittest.TestCase):
    site = json.loads((HERE / 'site.json').read_text(encoding='utf-8'))

    def test_crossing_is_uncontrolled_zebra(self):
        tags = self.site['osm_tags']
        self.assertEqual(self.site['osm_node'], 1511563738)
        self.assertEqual(tags['crossing'], 'uncontrolled')
        self.assertEqual(tags['crossing:markings'], 'zebra')
        self.assertNotIn('crossing:signals', tags)

    def test_station_and_stripes(self):
        a, b = self.site['stripes_station_m']
        self.assertAlmostEqual(b - a, 3.6, places=2)
        self.assertAlmostEqual((a + b) / 2, self.site['station_m'], places=2)

    def test_clear_of_buildings_and_trams(self):
        ev = self.site['evidence']
        self.assertEqual(ev['samples_inside_buildings'], 0)
        self.assertGreater(ev['min_building_clearance_m'], 0.3)
        self.assertGreater(ev['tram_track_distance_m'], 50)
        self.assertLess(ev['node_projected_offset_m'], 0.05)

    def test_wait_points_on_pavement(self):
        for s in self.site['sides']:
            k, d, w, o = (abs(s[x]) for x in ('kerb_across', 'wait_across_dry', 'wait_across_wet', 'pavement_outer_across'))
            self.assertGreaterEqual(d - 0.28, k)            # body behind the kerb
            self.assertGreaterEqual(w - 0.55, k + 0.149)     # umbrella edge behind the kerb
            self.assertLessEqual(w + 0.28, o + 1e-6)         # body stays on the footway

    @unittest.skipUnless(pinned_available(), 'pinned commits f3c67f2 / 9d8869c not fetched')
    def test_site_current(self):
        r = subprocess.run([sys.executable, '-I', str(HERE / 'site.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_check_output_has_no_failures(self):
        text = (HERE / 'check-output.txt').read_text(encoding='utf-8')
        self.assertNotIn('FAIL', text)
        self.assertIn('18 passed, 0 failed', text)


class Installer(unittest.TestCase):
    def scratch(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for rel in install.EDITS:
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, tmp / rel)
        (tmp / 'unity/Assets/PragueDrive/Crowd').mkdir(parents=True, exist_ok=True)
        return tmp

    def test_dry_run_writes_nothing(self):
        tmp = self.scratch()
        before = {p: p.read_bytes() for p in tmp.rglob('*') if p.is_file()}
        self.assertEqual(install.main(['--root', str(tmp)]), 0)
        after = {p: p.read_bytes() for p in tmp.rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_apply_once_then_refuse(self):
        tmp = self.scratch()
        self.assertEqual(install.main(['--root', str(tmp), '--apply']), 0)
        proj = (tmp / 'unity/Checks/Crowd/Crowd.csproj').read_text(encoding='utf-8')
        self.assertEqual(proj.count('ZebraWalkers.cs'), 1)
        self.assertTrue((tmp / 'unity/Assets/PragueDrive/Crowd/ZebraWalkers.cs').exists())
        with self.assertRaises(SystemExit):
            install.main(['--root', str(tmp), '--apply'])

    def test_refuses_crlf(self):
        tmp = self.scratch()
        p = tmp / 'unity/Checks/Crowd/Crowd.csproj'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        with self.assertRaises(SystemExit):
            install.main(['--root', str(tmp)])


if __name__ == '__main__':
    unittest.main()
