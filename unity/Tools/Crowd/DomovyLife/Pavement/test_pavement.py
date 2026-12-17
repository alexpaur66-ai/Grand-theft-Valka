"""Offline tests for the Ženské domovy bench conversation (tasks 506–508).

    python3 -I -B -m unittest discover -s unity/Tools/Crowd/DomovyLife/Pavement -p 'test_*.py'
"""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REPO = HERE.parents[4]


def tree(tmp):
    """Copy the files the installer touches into a scratch tree."""
    import install
    for path in {e[0] for e in install.EDITS} | {install.PROMENADES}:
        dst = Path(tmp) / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes((REPO / path).read_bytes())
    (Path(tmp) / install.TARGET).parent.mkdir(parents=True, exist_ok=True)
    return Path(tmp)


class Rows(unittest.TestCase):
    def test_rows_are_a_talking_pair(self):
        rows = list(csv.reader(io.StringIO((HERE / 'rows.csv').read_text())))
        self.assertEqual(','.join(rows[0]), 'style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase')
        self.assertEqual([r[1] for r in rows[1:]], ['2', '3'])
        for r in rows[1:]:
            self.assertEqual((r[6], r[7]), (r[8], r[9]))
            self.assertEqual(r[4], '0')

    def test_report_limits(self):
        rep = json.loads((HERE / 'report.json').read_text())
        self.assertEqual(rep['listener_row'], 209)
        self.assertGreater(rep['nearest_other_resident_m'], .98)
        self.assertTrue(all(d < 3.4 for d in rep['pair_to_listener_m']))
        self.assertGreater(min(rep['other_seated_to_pair_m']), 4.4)
        self.assertGreater(rep['nearest_player_seat_m'], 10)
        self.assertGreater(rep['locker_m'], 8)

    def test_shipped_table_unchanged(self):
        import install
        import hashlib
        self.assertEqual(hashlib.sha256((REPO / install.PROMENADES).read_bytes()).hexdigest(),
                         install.PROMENADES_SHA)


class Installer(unittest.TestCase):
    def run_install(self, root, *extra):
        return subprocess.run([sys.executable, '-I', str(HERE / 'install.py'), '--root', str(root), *extra],
                              capture_output=True, text=True)

    def test_dry_run_writes_nothing_then_apply_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = tree(tmp)
            before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
            r = self.run_install(root)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob('*') if p.is_file()})
            r = self.run_install(root, '--apply')
            self.assertEqual(r.returncode, 0, r.stderr)
            import install
            lines = (root / install.PROMENADES).read_text().splitlines()
            self.assertEqual(len(lines), 224)
            self.assertEqual(lines[-2:], (HERE / 'rows.csv').read_text().splitlines()[1:])
            stride = (root / 'unity/Assets/PragueDrive/Crowd/Stride.cs').read_text()
            self.assertEqual(stride.count('BenchConversation.'), 2)
            self.assertTrue((root / install.TARGET).exists())
            r = self.run_install(root, '--apply')
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('refused', r.stdout + r.stderr)

    def test_crlf_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = tree(tmp)
            p = root / 'unity/Assets/PragueDrive/Crowd/Stride.cs'
            p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
            r = self.run_install(root)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('CRLF', r.stdout + r.stderr)


if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
    unittest.main()
