"""Fast checks on stop.json (no map rebuild). Run: python3 -I -m unittest discover -s unity/Tools/Crowd/DomovyStop -v"""
import json
import math
from pathlib import Path
import unittest

DATA = json.loads((Path(__file__).resolve().parent / 'stop.json').read_text(encoding='utf-8'))


class StopJson(unittest.TestCase):
    def test_three_people_spaced(self):
        people = DATA['people']
        self.assertEqual(len(people), 3)
        for i, a in enumerate(people):
            for b in people[i+1:]:
                self.assertGreaterEqual(math.hypot(a['x'] - b['x'], a['z'] - b['z']), 1.05)
            self.assertTrue(0 <= a['style'] < 12)

    def test_clear_of_other_residents(self):
        self.assertTrue(all(d > .98 for d in DATA['checks']['nearest_other_resident']))

    def test_lane_stays_open(self):
        empty, group = DATA['checks']['passing_lane_width']
        self.assertGreaterEqual(group, .9)
        self.assertLessEqual(group, empty)

    def test_paths_start_home_and_gates_in_range(self):
        for person, leave in zip(DATA['people'], DATA['leave']):
            self.assertEqual(leave['points'][0], [person['x'], person['z']])
            for direction, at, a, b, mode in leave['gates']:
                self.assertIn(direction, (1, -1))
                self.assertIn(mode, (0, 1))
                self.assertTrue(0 <= a < b < len(leave['points']) and 0 <= at < len(leave['points']))

    def test_mapped_stop_is_not_on_pavement(self):
        # The reason the group stands back: record it so a ground change shows up here.
        self.assertEqual(DATA['survey']['stop_surface'], ['grass'])
        self.assertLess(DATA['survey']['kerb_strip_clear_width'], .9)


if __name__ == '__main__':
    unittest.main()
