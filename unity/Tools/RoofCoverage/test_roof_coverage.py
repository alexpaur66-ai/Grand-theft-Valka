import csv
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import roof_coverage as rc  # noqa: E402

BIAS = 2 ** 45
SQUARE = [(10.0, -1.0), (12.0, -1.0), (12.0, 1.0), (10.0, 1.0)]


class Geometry(unittest.TestCase):
    def test_subtended_angle_of_a_square(self):
        # Corners at bearings atan2(±1, 10) and atan2(±1, 12): the span is set by the near face.
        self.assertAlmostEqual(rc.subtended_degrees((0, 0), SQUARE), math.degrees(2 * math.atan(1 / 10)), places=6)

    def test_angle_wraps_across_west(self):
        west = [(-12.0, -1.0), (-10.0, -1.0), (-10.0, 1.0), (-12.0, 1.0)]
        self.assertAlmostEqual(rc.subtended_degrees((0, 0), west), math.degrees(2 * math.atan(1 / 10)), places=6)

    def test_inside_is_full_circle(self):
        self.assertEqual(rc.subtended_degrees((11, 0), SQUARE), 360.0)
        self.assertEqual(rc.ring_distance((11, 0), SQUARE), 0.0)

    def test_ring_distance_and_frontage(self):
        self.assertAlmostEqual(rc.ring_distance((0, 0), SQUARE), 10.0)
        pts, s = rc.route_line([{"x": "0", "z": "-50"}, {"x": "0", "z": "50"}])
        self.assertAlmostEqual(rc.frontage(SQUARE, pts, s, 50.0), 2.0)
        angle, alongside, front = rc.measure(SQUARE, pts, s, 50.0)
        self.assertAlmostEqual(front, 2.0)
        # Within 30 m of the square for |z| <= sqrt(30^2 - 10^2) + 1 on a 1 m grid.
        expected = sum(1 for k in range(101) if rc.ring_distance((0, k - 50), SQUARE) <= 30)
        self.assertEqual(alongside, expected)


class Output(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = rc.build()
        with open(rc.OUTPUT, newline="", encoding="utf-8") as f:
            cls.committed = list(csv.DictReader(f))

    def test_committed_file_is_reproducible(self):
        self.assertEqual(rc.OUTPUT.read_text(encoding="utf-8"), rc.render(self.rows))

    def test_every_target_once_with_its_osm_way(self):
        self.assertEqual(len(self.committed), 104)
        self.assertEqual(len({r["target_id"] for r in self.committed}), 104)
        for r in self.committed:
            self.assertEqual(int(r["target_id"]) - BIAS, int(r["way_id"]))
            self.assertEqual(r["source_url"], f"https://www.openstreetmap.org/way/{r['way_id']}")

    def test_shortlist(self):
        ranked = [r for r in self.committed if r["rank"]]
        self.assertEqual([int(r["rank"]) for r in ranked], list(range(1, rc.SHORTLIST + 1)))
        for r in ranked:
            self.assertTrue(r["lacks_height"] == "yes" or r["lacks_roof"] == "yes", r["target_id"])
            self.assertNotIn("deleted", r["reasons"])
            self.assertTrue(r["reasons"])
        angles = [float(r["angle_deg"]) for r in ranked]
        self.assertEqual(angles, sorted(angles, reverse=True))
        unranked = [float(r["angle_deg"]) for r in self.committed
                    if not r["rank"] and "deleted" not in r["reasons"]
                    and (r["lacks_height"] == "yes" or r["lacks_roof"] == "yes")]
        self.assertTrue(all(a <= angles[-1] for a in unranked))

    def test_deleted_ways_are_never_ranked(self):
        deleted = [r for r in self.committed if "deleted" in r["reasons"]]
        self.assertEqual({r["way_id"] for r in deleted}, {"50215492", "50215485"})
        self.assertTrue(all(not r["rank"] for r in deleted))

    def test_no_personal_or_address_fields(self):
        self.assertEqual(list(self.committed[0]), rc.COLUMNS)
        for name in rc.COLUMNS:
            self.assertNotIn("addr", name)
            self.assertNotIn("user", name)

    def test_attribution(self):
        readme = (HERE / "README.md").read_text(encoding="utf-8")
        self.assertIn("OpenStreetMap contributors", readme)
        self.assertIn("ODbL", readme)
        self.assertIn("ODbL", Path(rc.__file__).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
