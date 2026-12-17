"""Offline tests for the print locker packet. Run from the repository root:

    python3 -I -B -m unittest discover -s unity/Tools/Photo/PrintLocker -p 'test_*.py'
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import locker_site  # noqa: E402


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = locker_site.survey()

    def test_current(self):
        self.assertEqual(json.loads((HERE / 'locker.json').read_text(encoding='utf-8')), json.loads(
            json.dumps(self.report)))
        self.assertEqual((HERE / 'Runtime/PrintLockerSite.g.cs').read_text(encoding='utf-8'),
                         locker_site.csharp(self.report))

    def test_real_walker_square(self):
        self.assertEqual(locker_site.walker_half(), .28)

    def test_three_placed_lockers(self):
        self.assertEqual([s['variant'] for s in self.report['sites']], [0, 1, 2])

    def test_use_point_clear_for_world_square(self):
        for s in self.report['sites']:
            self.assertGreaterEqual(s['use_clearance_m'], locker_site.MARGIN - 1e-3, s['variant'])

    def test_chosen_has_room(self):
        s = self.report['sites'][self.report['chosen_variant']]
        self.assertGreater(s['accepted_area_m2'], .5)

    def test_cannot_use_from_behind(self):
        s = self.report['sites'][self.report['chosen_variant']]
        (fx, fz), (nx, nz) = s['panel'], s['normal']
        self.assertFalse(locker_site.accepts(s, fx - nx * .4, fz - nz * .4, s['yaw']))
        self.assertTrue(locker_site.accepts(s, *s['use'], s['yaw'] + 180))
        self.assertFalse(locker_site.accepts(s, *s['use'], s['yaw']))


class Installer(unittest.TestCase):
    def scratch(self):
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root)
        dest = root / install.TARGET
        dest.parent.mkdir(parents=True)
        shutil.copyfile(REPO / install.TARGET, dest)
        (root / 'unity/Assets/PragueDrive/Flats').mkdir(parents=True)
        return root

    def run_install(self, root, *extra):
        return subprocess.run([sys.executable, '-I', '-B', str(HERE / 'install.py'), '--root', str(root), *extra],
                              capture_output=True, text=True)

    def test_dry_run_on_repo_writes_nothing(self):
        before = (REPO / install.TARGET).read_bytes()
        out = self.run_install(REPO)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual((REPO / install.TARGET).read_bytes(), before)

    def test_apply_once(self):
        root = self.scratch()
        self.assertEqual(self.run_install(root, '--apply').returncode, 0)
        text = (root / install.TARGET).read_text(encoding='utf-8')
        for _, new in install.EDITS:
            self.assertEqual(text.count(new), 1)
        for _, dest in install.COPIES:
            self.assertTrue((root / dest).exists())
        self.assertNotEqual(self.run_install(root, '--apply').returncode, 0)

    def test_crlf_refused(self):
        root = self.scratch()
        path = root / install.TARGET
        path.write_bytes(path.read_bytes().replace(b'\n', b'\r\n'))
        self.assertNotEqual(self.run_install(root, '--apply').returncode, 0)
        self.assertFalse((root / install.COPIES[0][1]).exists())


if __name__ == '__main__':
    unittest.main()
