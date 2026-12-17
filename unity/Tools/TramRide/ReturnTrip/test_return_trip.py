"""Rebuild the return trip report and compare it with the committed outputs."""
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('return_trip', HERE / 'return_trip.py')
rt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rt)


class ReturnTrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.fixture = rt.analyse()

    def test_outputs_current(self):
        self.assertEqual(rt.render(self.report), (HERE / 'return.json').read_text(encoding='utf8'))
        self.assertEqual(self.fixture, (rt.RES / 'Transit' / 'ReturnTrack.csv').read_text(encoding='utf8'))

    def test_fixture_matches_streettram_rules(self):
        lines = self.fixture.split()
        self.assertEqual(lines[0], 'x,z,wire,limit,andel')
        rows = [[float(v) for v in l.split(',')] for l in lines[1:]]
        self.assertGreaterEqual(len(rows), 80)
        flags = [i for i, r in enumerate(rows) if r[4] == 1]
        self.assertEqual(len(flags), 1)
        self.assertGreaterEqual(flags[0], 20)                 # Start + 10
        self.assertLess(flags[0], len(rows) - 11)             # before the terminus
        for a, b in zip(rows, rows[1:]):
            d2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
            self.assertTrue(.89 < d2 < 1.01, d2)               # StreetTram continuity
            self.assertTrue(0 < b[3] <= 15)

    def test_stops_are_usable_on_the_right(self):
        for key in ('boarding', 'alighting'):
            doors = self.report[key]['doors']
            self.assertEqual(len(doors), 3)
            for d in doors:
                self.assertTrue(d['runtime_landing']['ok'], (key, d['door']))
                self.assertEqual(d['runtime_landing']['kind'], rt.KERB_SIDEWALK)
                self.assertEqual(sorted(d['escapes']), ['back', 'forward', 'outward'])

    def test_no_contact_with_current_service_or_scenery(self):
        track = self.report['return_track']
        self.assertGreater(track['versus_current_service']['min_envelope_gap_m'], 0)
        self.assertGreater(track['clearance']['min_static_gap'], 0)


if __name__ == '__main__':
    unittest.main()
