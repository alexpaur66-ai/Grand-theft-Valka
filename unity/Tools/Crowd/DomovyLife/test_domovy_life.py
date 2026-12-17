import sys
import unittest
from pathlib import Path

from shapely import LineString, Point

sys.path.insert(0, str(Path(__file__).resolve().parent))
import domovy_life as dl  # noqa: E402


class StairKeepout(unittest.TestCase):
    def test_apron_and_well_are_blocked(self):
        for name, mouth in (('stairhead_e1', dl.E1_MOUTH), ('stairhead_e2', dl.E2_MOUTH)):
            area = dl.stair_keepout(name, mouth)
            (mx, mz), _ = mouth
            self.assertTrue(area.contains(Point(mx, mz).buffer(.2)), name)
            self.assertTrue(area.contains(area.convex_hull.centroid), name)

    def test_e2_apron_points_west(self):
        area = dl.stair_keepout('stairhead_e2', dl.E2_MOUTH)
        (mx, mz), _ = dl.E2_MOUTH
        self.assertTrue(area.contains(Point(mx - 1.5, mz)))
        self.assertFalse(area.contains(Point(mx - 2.6, mz)))


class Rows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.extra, cls.before, cls.after, cls.report = dl.build()

    def test_production_untouched_and_rows_current(self):
        self.assertEqual(len(self.rows), dl.BASE)
        production = dl.PRODUCTION.read_text(encoding='ascii').splitlines()
        start = 1 + dl.BASE
        self.assertEqual(production[start:start + dl.COUNT], [dl.fmt(r) for r in self.extra])
        for row in self.extra:
            self.assertEqual(production.count(dl.fmt(row)), 1)
        self.assertEqual((dl.HERE / 'rows.csv').read_text(encoding='ascii'), dl.render(self.extra))

    def test_roles_and_entrance_walk(self):
        self.assertEqual([r[1] for r in self.extra], [0, 0, 1])
        walk = LineString([self.extra[0][6:8], self.extra[0][8:10]])
        self.assertLess(walk.distance(Point(dl.MAIN_ENTRANCE)), 1.2)
        self.assertLess(LineString(dl.way(377460101)).distance(walk), .05)

    def test_underused_places_gain_people(self):
        self.assertEqual(self.before['E2 metro opening'][1], 0)
        self.assertGreater(self.after['E2 metro opening'][1], 0)
        self.assertGreater(self.before['court central path'][0], 10)
        self.assertLess(self.after['court central path'][0], 2)

    def test_spacing(self):
        for name, _, people, stair, seat in self.report:
            self.assertGreater(people, dl.SPACING, name)
            self.assertGreater(stair, 0, name)
            self.assertGreater(seat, dl.SEAT_GAP, name)


if __name__ == '__main__':
    unittest.main()
