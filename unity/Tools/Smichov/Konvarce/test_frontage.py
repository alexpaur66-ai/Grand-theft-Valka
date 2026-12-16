import csv
import io
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontage as F  # noqa: E402


class Geometry(unittest.TestCase):
    def test_box_long_axis_follows_compass_yaw(self):
        east = F.Box([0, 0, 0.2, 3.0, 90.0], "garden")   # long axis east-west
        self.assertTrue(east.contains(2.9, 0.0))
        self.assertFalse(east.contains(0.0, 2.9))
        north = F.Box([0, 0, 0.2, 3.0, 0.0], "garden")
        self.assertTrue(north.contains(0.0, -2.9))
        self.assertFalse(north.contains(2.9, 0.0))

    def test_polygon_hole(self):
        p = F.Polygon({"id": 1, "kind": "building", "outline": [0, 0, 10, 0, 10, 10, 0, 10],
                       "holes": [[3, 3, 3, 7, 7, 7, 7, 3]]})
        self.assertTrue(p.contains(1, 1))
        self.assertFalse(p.contains(5, 5))
        self.assertFalse(p.contains(11, 5))

    def test_left_is_west_when_driving_north(self):
        line = [(0.0, 0.0, 0.0, 0.0), (20.0, 0.0, 20.0, 1.0)]
        wall = F.Box([-6.0, 10.0, 0.2, 30.0, 0.0], "garden")  # wall 6 m west, parallel
        rows = F.survey(line, 0.0, 20.0, ([wall], [], []))
        left = [r for r in rows if r["side"] == "left"]
        right = [r for r in rows if r["side"] == "right"]
        self.assertTrue(all(r["hit"] == "garden" for r in left))
        self.assertTrue(all(r["hit"] == "" for r in right))
        self.assertAlmostEqual(left[0]["facing"], 270.0)
        g = F.gaps(rows, "t")
        self.assertEqual([(x["side"], x["length_m"], x["grade_pct"]) for x in g], [("right", 21.0, 5.0)])

    def test_parked_cars_do_not_count_as_frontage(self):
        line = [(0.0, 0.0, 0.0, None), (10.0, 0.0, 10.0, None)]
        car = F.Box([4.5, 5.0, 0.9, 2.3, 0.0], "parked_car")
        rows = F.survey(line, 0.0, 10.0, ([], [car], []))
        right = [r for r in rows if r["side"] == "right"]
        self.assertTrue(all(r["hit"] == "" for r in right))
        self.assertTrue(any(r["car"] for r in right))


class Outputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = F.build()
        cls.second = F.build()

    def test_deterministic(self):
        self.assertEqual(self.first[:2], self.second[:2])

    def test_committed_outputs_current(self):
        self.assertEqual((F.HERE / "gaps.csv").read_text(encoding="utf-8"), self.first[0])
        self.assertEqual((F.HERE / "samples.csv").read_text(encoding="utf-8"), self.first[1])

    def test_route_samples_cover_brief_range(self):
        rows = [r for r in csv.DictReader(io.StringIO(self.first[1])) if r["stretch"] == "route"]
        s = sorted({float(r["s"]) for r in rows})
        self.assertEqual((s[0], s[-1], len(s)), (2068.0, 2427.0, 360))
        self.assertTrue(all(-120 < float(r["x"]) < 120 and -2000 < float(r["z"]) < -1780 for r in rows))

    def test_gaps_are_bare_and_ranked(self):
        samples = {(r["stretch"], r["side"], float(r["s"])): r["hit"]
                   for r in csv.DictReader(io.StringIO(self.first[1]))}
        gaps = list(csv.DictReader(io.StringIO(self.first[0])))
        self.assertTrue(gaps)
        for g in gaps:
            s = float(g["s_from"])
            while s <= float(g["s_to"]) + 1e-9:
                self.assertEqual(samples[(g["stretch"], g["side"], s)], "bare")
                s += 1.0
        for key in {(g["stretch"], g["side"]) for g in gaps}:
            lens = [float(g["length_m"]) for g in gaps if (g["stretch"], g["side"]) == key]
            self.assertEqual(lens, sorted(lens, reverse=True))


if __name__ == "__main__":
    unittest.main()
