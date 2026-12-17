"""Offline tests for the Anděl desk contact sheet (tasks 500–502).

    python3 -I -B -m unittest discover -s unity/Tools/Flats/CityDesk -p 'test_*.py'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, HERE)

import install  # noqa: E402
import desk_layout as layout  # noqa: E402


def py(*args, cwd=ROOT):
    return subprocess.run([sys.executable, '-B', *args], cwd=cwd, capture_output=True, text=True)


class Layout(unittest.TestCase):
    def test_outputs_current(self):
        for script in ('desk_layout.py', 'proof_strip.py'):
            r = py(os.path.join(HERE, script), '--check')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_desk_call_still_in_dressing(self):
        text = open(os.path.join(HERE, '..', 'dressing.py'), encoding='utf-8').read()
        self.assertEqual(text.count(layout.DESK_CALL), 1)

    def test_sheet_free_and_reachable(self):
        m = json.load(open(os.path.join(HERE, 'layout.json'), encoding='utf-8'))['measured']
        self.assertEqual(m['objects_on_sheet_area'], 0)
        self.assertGreater(m['sheet_inside_desk_margin_x_m'], 0)
        self.assertGreater(m['sheet_inside_desk_margin_z_m'], 0)
        self.assertGreater(m['stand_clearance_m'], 0)
        near = m['stand_to_use_points_m']
        self.assertLess(near['desk'], layout.REACH)
        self.assertTrue(all(v > near['desk'] for k, v in near.items() if k != 'desk'))

    def test_slots_inside_sheet(self):
        for s in layout.slots():
            self.assertLessEqual(abs(s['x'] - layout.SHEET_X) + layout.SLOT / 2, layout.SHEET_W / 2)
            self.assertLessEqual(abs(s['z'] - layout.SHEET_Z) + layout.SLOT / 2, layout.SHEET_D / 2)


class Installer(unittest.TestCase):
    def scratch(self):
        d = tempfile.mkdtemp(prefix='citydesk-test-')
        self.addCleanup(shutil.rmtree, d, True)
        for rel in {e[0] for e in install.EDITS}:
            os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
            shutil.copyfile(os.path.join(ROOT, rel), os.path.join(d, rel))
        for _, dst in install.COPIES:
            os.makedirs(os.path.dirname(os.path.join(d, dst)), exist_ok=True)
        return d

    def test_dry_run_on_repository_writes_nothing(self):
        before = {e[0]: open(os.path.join(ROOT, e[0]), 'rb').read() for e in install.EDITS}
        r = py(os.path.join(HERE, 'install.py'))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn('13 anchored edits in 7 files, 5 new files', r.stdout)
        for rel, data in before.items():
            self.assertEqual(open(os.path.join(ROOT, rel), 'rb').read(), data)

    def test_apply_once_then_refuse(self):
        d = self.scratch()
        self.assertEqual(py(os.path.join(HERE, 'install.py'), '--root', d, '--apply').returncode, 0)
        plan = open(os.path.join(d, install.G + 'Resources/Flats/CityPlan.csv'), encoding='utf-8').read()
        self.assertEqual(plan.count('use,desk,'), 1)
        r = py(os.path.join(HERE, 'install.py'), '--root', d, '--apply')
        self.assertEqual(r.returncode, 1)
        self.assertIn('REFUSED', r.stdout)

    def test_refuses_crlf(self):
        d = self.scratch()
        p = os.path.join(d, install.G + 'Resources/Flats/CityPlan.csv')
        data = open(p, 'rb').read().replace(b'\n', b'\r\n')
        open(p, 'wb').write(data)
        r = py(os.path.join(HERE, 'install.py'), '--root', d, '--apply')
        self.assertEqual(r.returncode, 1)
        self.assertIn('CRLF', r.stdout)
        self.assertEqual(open(p, 'rb').read(), data)


if __name__ == '__main__':
    unittest.main()
