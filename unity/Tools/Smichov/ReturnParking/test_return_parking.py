"""Offline tests for ReturnParking. Run from the repository root:

    python3 -I -B -m unittest discover -s unity/Tools/Smichov/ReturnParking -p 'test_*.py'
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE)]
import install  # noqa: E402
import return_parking as rp  # noqa: E402


class Outputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.P = rp.plan()
        cls.R = rp.checks(cls.P)
        cls.layout = json.loads((HERE / 'layout.json').read_text(encoding='utf-8'))
        cls.results = json.loads((HERE / 'results.json').read_text(encoding='utf-8'))

    def test_outputs_current(self):
        files = rp.outputs(self.P, self.R)
        for name, text in files.items():
            self.assertEqual((HERE / name).read_text(encoding='utf-8'), text, name)

    def test_only_public_parallel_street_side(self):
        osm = json.loads((HERE / 'osm-parking.json').read_text(encoding='utf-8'))
        tags = {w['id']: w['tags'] for w in osm['ways']}
        for car in self.layout['cars']:
            t = tags[car['osm_way']]
            self.assertEqual(t['amenity'], 'parking')
            self.assertEqual(t['parking'], 'street_side')
            self.assertEqual(t['orientation'], 'parallel')
            self.assertNotIn(t.get('access'), ('private', 'no', 'customers'))

    def test_cars_fit(self):
        r = self.results
        self.assertGreater(r['cars'], 0)
        self.assertTrue(r['on_road'])
        self.assertTrue(r['setback_clear'])
        self.assertGreaterEqual(r['min_car_gap_m'], .94)       # Fleet/parking.py spacing rule
        self.assertGreaterEqual(r['min_free_lane_m'], rp.MIN_LANE)

    def test_zebra_setback(self):
        from shapely.geometry import Point
        zebras = [i for i in self.P['marks']['items'] if i['kind'] == 'zebra']
        for car in self.layout['cars']:
            box = rp.car_box(*car['row'])
            for z in zebras:
                self.assertGreater(box.distance(Point(z['x'], z['z'])), rp.ZEBRA_SETBACK, (car['station_m'], z['osm_node']))

    def test_layby_three_cars(self):
        lb = self.results['laybys']
        self.assertEqual(len(lb), 1)
        self.assertEqual(lb[0]['layby']['zone'], 'purple')
        for name, car in lb[0]['cars'].items():
            self.assertTrue(any(e['passage'] and e['escape'] for e in car['exit']), name)
            self.assertTrue(car['walk_back_from_footway']['clear'], name)
            self.assertIsNotNone(car['manoeuvre'], name)
            self.assertGreater(car['manoeuvre']['min_gap_to_parked_m'], .05, name)
            self.assertTrue(car['remember_obstacle_gap_ok'], name)
            self.assertTrue(car['remember_edge_ok_now'] and car['remember_edge_ok_x408'], name)


class Installer(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / install.REL).read_bytes().decode('utf-8')

    def test_applies_once(self):
        out = install.patched(self.text)
        self.assertEqual(out.count('def return_bays('), 1)
        self.assertEqual(out.count('parked.extend(return_bays('), 1)
        with self.assertRaises(SystemExit):
            install.patched(out)

    def test_refuses_crlf_and_missing_anchor(self):
        with self.assertRaises(SystemExit):
            install.patched(self.text.replace('\n', '\r\n'))
        with self.assertRaises(SystemExit):
            install.patched(self.text.replace('def plan():\n', 'def plan2():\n'))

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / install.REL
            target.parent.mkdir(parents=True)
            target.write_bytes(self.text.encode('utf-8'))
            subprocess.run([sys.executable, '-I', str(HERE / 'install.py'), '--repo', d], check=True,
                           capture_output=True)
            self.assertEqual(target.read_bytes().decode('utf-8'), self.text)


class Pins(unittest.TestCase):
    def test_hash_mismatch_refused(self):
        import pinned
        saved = dict(pinned.SHA256)
        try:
            pinned.SHA256['contract.json'] = '0' * 64
            with self.assertRaises(ValueError):
                pinned.pinned_json('contract.json')
        finally:
            pinned.SHA256.clear()
            pinned.SHA256.update(saved)


if __name__ == '__main__':
    unittest.main()
