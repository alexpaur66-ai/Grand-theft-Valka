import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SMICHOV = HERE.parent


def run(script, *args):
    return subprocess.run([sys.executable, '-I', str(HERE / script), *args],
                          capture_output=True, text=True)


class Installer(unittest.TestCase):
    def scratch(self, with_324=True):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        dst = d / 'unity/Tools/Smichov'
        dst.mkdir(parents=True)
        shutil.copy(SMICHOV / 'geometry.py', dst)
        if with_324:
            (dst / 'AndelReturn').mkdir()
            (dst / 'AndelReturn/profile.csv').write_text('route,s,x,z,lidar_m\n', encoding='utf-8')
        return d

    def test_dry_run_writes_nothing(self):
        d = self.scratch()
        before = (d / 'unity/Tools/Smichov/geometry.py').read_bytes()
        r = run('install.py', '--repo', str(d))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((d / 'unity/Tools/Smichov/geometry.py').read_bytes(), before)

    def test_apply_once(self):
        d = self.scratch()
        self.assertEqual(run('install.py', '--repo', str(d), '--apply').returncode, 0)
        text = (d / 'unity/Tools/Smichov/geometry.py').read_text(encoding='utf-8')
        self.assertEqual(text.count('return_grade('), 1)
        self.assertEqual(text.count('from ReturnGrade.terrain import reshape as return_grade'), 1)
        r = run('install.py', '--repo', str(d), '--apply')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('already installed', r.stderr)

    def test_needs_324(self):
        r = run('install.py', '--repo', str(self.scratch(with_324=False)))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('install #324', r.stderr)

    def test_refuses_crlf(self):
        d = self.scratch()
        p = d / 'unity/Tools/Smichov/geometry.py'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        r = run('install.py', '--repo', str(d))
        self.assertIn('CRLF', r.stderr)


class Rehearsal(unittest.TestCase):
    def test_refuses_git_checkout(self):
        r = run('rehearse.py', '--repo', str(ROOT))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('disposable', r.stderr)

    def test_anchors_on_main_plus_324(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        dst = d / 'unity/Tools/Smichov'
        dst.mkdir(parents=True)
        shutil.copy(SMICHOV / 'street.py', dst)
        s = (SMICHOV / 'surfaces.py').read_text(encoding='utf-8')
        old = '        return corridor.extend(district())\n'
        self.assertEqual(s.count(old), 1)
        (dst / 'surfaces.py').write_text(s.replace(old, '        from AndelReturn import study as andel_return\n'
                                         '        return andel_return.extend(corridor.extend(district()))\n'),
                                         encoding='utf-8')
        r = run('rehearse.py', '--repo', str(d))
        self.assertEqual(r.returncode, 0, r.stderr)


class Outputs(unittest.TestCase):
    def test_report_invariants(self):
        r = json.loads((HERE / 'report.json').read_text(encoding='utf-8'))
        self.assertEqual(r['max_abs_change_shipped_paving_m'], 0.0)
        self.assertLess(r['max_abs_change_outside_mask_m'], .005)
        self.assertEqual(r['covered_stations'], r['centreline_stations'])
        self.assertLess(r['centre_vs_target_max_m'], .06)
        self.assertLess(r['max_grade_pct'], 6.5)

    def test_mask_shape(self):
        m = json.loads((HERE / 'mask.geojson').read_text(encoding='utf-8'))
        kinds = [f['properties']['kind'] for f in m['features']]
        self.assertEqual(kinds, ['influence', 'beyond_ground_east'])

    @unittest.skipUnless((ROOT / 'unity/Tools/Smichov/AndelReturn/profile.csv').is_file()
                         or os.environ.get('RETURN_GRADE_PIN'), 'pinned #324 profile not present')
    def test_mask_current(self):
        sys.path.insert(0, str(SMICHOV))
        try:
            from ReturnGrade import terrain
        except ImportError as e:
            self.skipTest(str(e))
        try:
            text = json.dumps(terrain.mask_geojson(), indent=1) + '\n'
        except ImportError as e:
            self.skipTest(str(e))
        self.assertEqual(text, (HERE / 'mask.geojson').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
