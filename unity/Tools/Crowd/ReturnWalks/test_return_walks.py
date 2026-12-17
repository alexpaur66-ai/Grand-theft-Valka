"""Tests for ReturnWalks (tasks 467–469).

  python3 -I -B -m unittest discover -s unity/Tools/Crowd/ReturnWalks -p 'test_*.py'

The regeneration and trajectory tests need the pinned #324 commit in the local
repository (git fetch origin 9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d); they
are skipped otherwise.
"""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import return_walks as rw  # noqa: E402


def pinned_available():
    try:
        rw.git_show('study.json')
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


class Table(unittest.TestCase):
    def setUp(self):
        with (HERE / 'ReturnWalks.csv').open(encoding='ascii', newline='') as f:
            self.assertEqual(f.readline().strip(), rw.HEADER)
            self.rows = [[float(v) for v in r] for r in csv.reader(f)]
        self.place = json.loads((HERE / 'placement.json').read_text(encoding='utf-8'))

    def test_shape(self):
        self.assertEqual(len(self.rows), 13)
        roles = [int(r[1]) for r in self.rows]
        self.assertEqual(roles, [0] * 10 + [1, 2, 3])
        for r in self.rows:
            self.assertEqual(len(r), 12)
            self.assertTrue(0 <= r[0] < 12)
            if r[1] == 0:
                length = ((r[8] - r[6]) ** 2 + (r[9] - r[7]) ** 2) ** .5
                self.assertTrue(length > 1 and 0 < r[4] <= 2)
            else:
                self.assertEqual((r[6], r[7]), (r[8], r[9]))
                self.assertEqual(r[4], 0)

    def test_rules(self):
        res = self.place['residents']
        self.assertEqual([r['index'] for r in res], list(range(221, 234)))
        for r in res:
            self.assertGreaterEqual(r['kerb_m'], rw.CLEAR + .2, r)
            self.assertGreaterEqual(r['wall_m'], rw.CLEAR, r)
            self.assertGreaterEqual(r['corner_m'], rw.CORNER, r)
            self.assertGreater(r['base_resident_m'], rw.BASE_SPACING, r)
            if r['role'] == 'walk':
                self.assertGreaterEqual(r['door_m'], rw.DOOR, r)
        self.assertGreaterEqual(self.place['min_gap_between_new_m'], rw.SPACING)
        chat = [r for r in res if r['role'] == 'chat']
        self.assertEqual(len(chat), 1)
        self.assertEqual(self.place['pinned_route']['commit'], rw.PIN)

    def test_umbrella_port_matches_csharp(self):
        # check-output.txt records the C# Umbrellas.Eligible result.
        line = [l for l in (HERE / 'check-output.txt').read_text(encoding='utf-8').splitlines()
                if l.startswith('INFO umbrella carriers')][0]
        csharp = [int(v) for v in line.split(':')[1].split()]
        python = [221 + i for i, r in enumerate(self.rows) if rw.umbrella_eligible(r)]
        self.assertEqual(python, csharp)
        self.assertIn(231, python, 'the waiting shopper should be an umbrella carrier')

    def test_check_output_passes(self):
        text = (HERE / 'check-output.txt').read_text(encoding='utf-8')
        self.assertIn('0 failed', text)
        self.assertNotIn('FAIL', text)
        self.assertEqual(text.count('byte-identical'), 4)


class Installer(unittest.TestCase):
    def scratch(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for rel in (install.PROMENADES, 'unity/Tools/Crowd/routes.py', 'unity/Checks/Crowd/Program.cs'):
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(rw.ROOT / rel, tmp / rel)
        return tmp

    def run_install(self, root, *extra):
        return subprocess.run([sys.executable, '-I', str(HERE / 'install.py'), '--root', str(root), *extra],
                              capture_output=True, text=True)

    def test_dry_run_writes_nothing(self):
        root = self.scratch()
        before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
        out = self.run_install(root)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in root.rglob('*') if p.is_file()})

    def test_apply_once_keeps_production_rows(self):
        root = self.scratch()
        before = (root / install.PROMENADES).read_text(encoding='ascii')
        self.assertEqual(self.run_install(root, '--apply').returncode, 0)
        after = (root / install.PROMENADES).read_text(encoding='ascii')
        self.assertTrue(after.startswith(before))
        self.assertEqual(after.count('\n'), 1 + 234)
        self.assertEqual(after[len(before):], (HERE / 'ReturnWalks.csv').read_text(encoding='ascii').split('\n', 1)[1])
        routes = (root / 'unity/Tools/Crowd/routes.py').read_text(encoding='utf-8')
        self.assertEqual(routes.count('RETURN_ROWS'), 4)
        again = self.run_install(root, '--apply')
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('already installed', again.stderr)

    def test_crlf_refused(self):
        root = self.scratch()
        p = root / 'unity/Tools/Crowd/routes.py'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        out = self.run_install(root)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn('CRLF', out.stderr)


@unittest.skipUnless(pinned_available(), 'pinned #324 commit not fetched')
class Regenerate(unittest.TestCase):
    def test_outputs_current(self):
        out = subprocess.run([sys.executable, '-I', str(HERE / 'return_walks.py'), '--check'],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_trajectory_on_footway(self):
        v = rw.verify_trajectory(HERE / 'trajectory.csv')['parked']
        self.assertEqual(v['outside_footway'], 0)
        self.assertGreaterEqual(v['kerb_min_m'], rw.CLEAR + .2)
        self.assertGreaterEqual(v['gap_min_m'], rw.SPACING)


if __name__ == '__main__':
    unittest.main()
