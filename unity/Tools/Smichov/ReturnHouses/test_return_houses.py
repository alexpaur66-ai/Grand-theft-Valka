"""Offline tests for ReturnHouses (tasks 455–457). Run from the repository root:

  python3 -B -m unittest discover -s unity/Tools/Smichov/ReturnHouses -p 'test_*.py'
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_facades  # noqa: E402
import frontage  # noqa: E402
import install  # noqa: E402
import ledger  # noqa: E402


class LedgerTests(unittest.TestCase):
    def test_pinned_path_and_ledger_are_current(self):
        ledger.pinned_path()
        self.assertEqual(ledger.main(['--check']), 0)

    def test_route_order_and_counts(self):
        doc = json.loads((HERE / 'ledger.json').read_text(encoding='utf-8'))
        stations = [r['station_m'] for r in doc['rows']]
        self.assertEqual(stations, sorted(stations))
        self.assertEqual(doc['summary']['promote'], 49)
        self.assertTrue(all(r['pack'] != 'Houses' for r in doc['rows'] if r['action'] == 'promote'))

    def test_corner_left_to_plachty_corner(self):
        rows = {r['id']: r for r in json.loads((HERE / 'ledger.json').read_text(encoding='utf-8'))['rows']}
        self.assertTrue(rows['35184421442819']['action'].startswith('leave'))
        self.assertEqual(frontage.measured_height('35184421442819', 14.0), 14.0)

    def test_measured_height_only_for_promoted_leads(self):
        tops = frontage.measured_tops()
        promoted = {r['id'] for r in json.loads((HERE / 'ledger.json').read_text(encoding='utf-8'))['rows']
                    if r['action'] == 'promote'}
        self.assertTrue(set(tops) <= promoted)
        self.assertEqual(len(tops), 45)
        self.assertEqual(frontage.measured_height('no-such-plot', 7.5), 7.5)

    def test_no_personal_or_address_tags(self):
        doc = json.loads((HERE / 'osm-buildings.json').read_text(encoding='utf-8'))
        keys = {k for w in doc['ways'] for k in w['tags']} | {k for w in doc['ways'] for k in w}
        self.assertFalse({k for k in keys if k.startswith('addr') or k in ('user', 'uid', 'changeset', 'name')})


class FacadeTests(unittest.TestCase):
    def test_promoted_facades_clear_the_real_terrain(self):
        stats = check_facades.run()
        self.assertEqual(stats['plots'], 49)
        self.assertGreaterEqual(stats['worst_sill_margin'], 0)
        self.assertGreater(stats['worst_foot_margin'], 0)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.target = self.tmp / 'distance.py'
        shutil.copy(install.ARCH / 'distance.py', self.target)
        self.saved = install.EDITS
        install.EDITS = tuple((self.target, a, t) for _, a, t in self.saved)

    def tearDown(self):
        install.EDITS = self.saved
        shutil.rmtree(self.tmp)

    def test_dry_run_apply_and_second_run(self):
        before = self.target.read_bytes()
        changes = install.plan()
        self.assertEqual(self.target.read_bytes(), before)
        (path, text), = changes
        self.assertEqual(text.count(install.MARK), 2)
        path.write_text(text, encoding='utf-8')
        with self.assertRaises(SystemExit):
            install.plan()

    def test_crlf_refused(self):
        self.target.write_bytes(self.target.read_bytes().replace(b'\n', b'\r\n'))
        with self.assertRaises(SystemExit):
            install.plan()

    def test_missing_anchor_refused(self):
        self.target.write_text(self.target.read_text(encoding='utf-8').replace('self.height(record, site)', 'h'),
                               encoding='utf-8')
        with self.assertRaises(SystemExit):
            install.plan()


if __name__ == '__main__':
    unittest.main()
