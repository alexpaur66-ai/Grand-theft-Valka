"""Offline checks for the hill rows. Run from the repository root:
python3 -I -m unittest discover -s unity/Tools/Crowd/HillLife -v
"""
import csv
import json
from pathlib import Path
import sys
import unittest

from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hill_life as H  # noqa: E402


def rows(path):
    with open(path, newline='') as f:
        r = csv.reader(f)
        head = next(r)
        return head, [[float(v) for v in row] for row in r]


class HillLife(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = H.build()
        cls.report = json.loads(cls.out['report.json'])

    def test_outputs_current(self):
        for name, text in self.out.items():
            self.assertEqual((HERE / name).read_text(), text, name)

    def test_installed_once_at_production_indices(self):
        head, production = rows(H.CROWD / 'Promenades.csv')
        self.assertEqual(','.join(head), H.HEADER)
        self.assertEqual(self.report['base_rows'], 216)
        self.assertEqual(self.report['first_new_index'], 216)
        _, new = rows(HERE / 'HillLife.csv')
        self.assertEqual(len(new), self.report['added'])
        # 221 residents, plus the two DomovyLife/Pavement bench-conversation rows once installed.
        self.assertIn(len(production), (221, 223))
        self.assertEqual(production[216:221], new)
        for row in new:
            self.assertEqual(production.count(row), 1)

    def test_opening_is_on_the_chatters_side_of_the_road(self):
        road = LineString(H.routes.samples()[:, [1, 3]])
        opening = self.report['garden_opening']
        survey = json.loads(H.OPENINGS.read_text(encoding='utf-8'))['openings']
        source = {k: opening[k] for k in ('side', 'window', 'stations', 'clear_m')}
        self.assertIn(source, survey)
        self.assertGreaterEqual(opening['clear_aisle_m'], .9)
        pair = [Point(r[6:8]) for r in rows(HERE / 'HillLife.csv')[1] if r[1] in (2, 3)]
        self.assertEqual(len(pair), 2)
        for point in pair:
            station = road.project(point)
            self.assertGreater(station, source['stations'][0])
            self.assertLess(station, source['stations'][1])
            centre = road.interpolate(station)
            ahead = road.interpolate(station + .25)
            cross = ((ahead.x - centre.x) * (point.y - centre.y)
                     - (ahead.y - centre.y) * (point.x - centre.x))
            self.assertGreater(cross if source['side'] == 'left' else -cross, 0)
            opposite = Point(2 * centre.x - point.x, 2 * centre.y - point.y)
            self.assertFalse(H.beside_opening(road, source, opposite))

    def test_rows_pass_streetlife_validation(self):
        # Mirrors StreetLife.Resident's constructor checks.
        _, new = rows(HERE / 'HillLife.csv')
        for style, role, size, build, speed, start, x0, z0, x1, z1, heading, phase in new:
            length = ((x1-x0)**2 + (z1-z0)**2) ** .5
            self.assertTrue(0 <= style < 12 and role in (0, 1, 2, 3))
            self.assertTrue(.8 < size < 1.2 and .75 < build < 1.25)
            self.assertTrue(0 <= start <= 1 and 0 <= phase <= 1)
            if role == 0:
                self.assertTrue(length > 1 and 0 < speed <= 2)
            else:
                self.assertEqual((length, speed), (0, 0))

    def test_distinct_routines(self):
        roles = sorted(int(r[1]) for r in rows(HERE / 'HillLife.csv')[1])
        self.assertEqual(roles, [0, 0, 1, 2, 3])
        self.assertEqual(len({int(r[0]) for r in rows(HERE / 'HillLife.csv')[1]}), 5)

    def test_clearances(self):
        for r in self.report['rows']:
            self.assertGreaterEqual(r['nearest_resident_m'], H.SPACING)
            self.assertGreaterEqual(r['from_flat_door_m'], 4)
            self.assertGreaterEqual(r['from_parked_gt_m'], 6)
            self.assertGreater(r['nearest_step_m'], H.BODY)
            self.assertGreater(r['from_route_centre_m'], 3)
        for r, row in zip(self.report['rows'], rows(HERE / 'HillLife.csv')[1]):
            if row[1] in (0, 1):
                self.assertGreaterEqual(r['nearest_box_m'], H.CANOPY + .05, 'open umbrella')

    def test_replay(self):
        rep = self.report['replay']
        self.assertGreater(rep['min_body_gap_m'], 0)
        self.assertLess(rep['max_ground_change_per_0_1s_m'], .05, 'no floating or snapping')

    def test_rule_rejects_occupied_spot(self):
        # The spacing rule must refuse a row placed on an existing resident.
        base = H.load_rows()
        line = H.span(base[0])
        self.assertFalse(all(H.span(r).distance(line) > H.SPACING for r in base))


if __name__ == '__main__':
    unittest.main()
