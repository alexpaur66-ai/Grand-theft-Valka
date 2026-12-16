import csv
import io
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontage as F  # noqa: E402


class Geometry(unittest.TestCase):
    def east(self, blocking, parked=()):
        line = [(0, 0, 0, None), (1, 0, 1, None)]
        return F.survey(line, 0, 0, (blocking, parked, []))[1]

    def test_thin_rotated_box_beats_farther_hit_in_either_order(self):
        wall = F.Box([5.25, 0, 0.05, 2, 45], "garden")
        pole = F.Box([5.5, 0, 0.15, 0.15, 0], "fixture")
        for objects in ([pole, wall], [wall, pole]):
            row = self.east(objects)
            self.assertEqual(row["hit"], "garden")
            self.assertAlmostEqual(row["hit_d"], 5.25 - math.sqrt(2) * 0.05)

    def test_parking_beyond_first_hit(self):
        wall = F.Box([5, 0, 0.2, 2, 0], "garden")
        car = F.Box([7, 0, 0.9, 2, 0], "parked_car")
        self.assertTrue(self.east([wall], [car])["car"])

    def test_grazing_and_band_endpoints(self):
        for x, expected in ((3.25, F.NEAR), (3.5, F.NEAR), (15.25, F.FAR),
                            (3.24, None), (15.26, None)):
            box = F.Box([x, 1, 0.25, 1, 0], "fixture")
            self.assertEqual(self.east([box])["hit_d"], expected)
        edge = F.Polygon(dict(id=1, kind="building", outline=[6.2, 0, 6.3, 0, 7, 1]))
        self.assertAlmostEqual(self.east([edge])["hit_d"], 6.2)
        corner = F.Polygon(dict(id=2, kind="building", outline=[6, 1, 6.2, 0, 7, 1]))
        self.assertAlmostEqual(self.east([corner])["hit_d"], 6.2)

    def test_ray_from_inside_courtyard_or_building(self):
        for end, expected in ((3, F.NEAR), (6.2, 6.2), (16, None)):
            shell = F.Polygon(dict(id=1, kind="building", outline=[0, -2, 17, -2, 17, 2, 0, 2],
                                   holes=[[1, -1, 1, 1, end, 1, end, -1]]))
            self.assertEqual(self.east([shell])["hit_d"], expected)

    def test_minimum_gap_counts_both_endpoints(self):
        line = [(0, 0, 0, None), (4, 0, 4, None)]
        self.assertFalse(F.gaps(F.survey(line, 0, 2, ([], [], [])), "test"))
        gaps = F.gaps(F.survey(line, 0, 3.8, ([], [], [])), "test")
        self.assertEqual([(g["s_from"], g["s_to"], g["length_m"]) for g in gaps],
                         [(0, 3, 4), (0, 3, 4)])

    def test_box_long_axis_follows_compass_yaw(self):
        east = F.Box([0, 0, 0.2, 3.0, 90.0], "garden")   # long axis east-west
        self.assertTrue(east.contains(2.9, 0.0))
        self.assertFalse(east.contains(0.0, 2.9))
        north = F.Box([0, 0, 0.2, 3.0, 0.0], "garden")
        self.assertTrue(north.contains(0.0, -2.9))
        self.assertTrue(north.contains(0.2, 3.0))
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
        rows = list(csv.DictReader(io.StringIO(self.first[1])))
        for stretch, stations in (("route", range(2068, 2428)), ("south", range(151))):
            for side in ("left", "right"):
                samples = [r for r in rows if r["stretch"] == stretch and r["side"] == side]
                self.assertEqual([float(r["s"]) for r in samples], list(stations))
        self.assertTrue(all(-120 < float(r["x"]) < 120 and -2000 < float(r["z"]) < -1780
                            for r in rows if r["stretch"] == "route"))

    def test_leading_runs_use_current_route_grades(self):
        gaps = csv.DictReader(io.StringIO(self.first[0]))
        leaders = {g["side"]: (float(g["s_from"]), float(g["s_to"]), float(g["grade_pct"]))
                   for g in gaps if g["stretch"] == "route" and g["rank"] == "1"}
        self.assertEqual(leaders, {"left": (2145, 2200, 8.9), "right": (2333, 2363, 9.5)})

    def test_gaps_are_bare_and_ranked(self):
        samples = {(r["stretch"], r["side"], float(r["s"])): r["hit"]
                   for r in csv.DictReader(io.StringIO(self.first[1]))}
        gaps = list(csv.DictReader(io.StringIO(self.first[0])))
        self.assertTrue(gaps)
        for g in gaps:
            s = float(g["s_from"])
            self.assertEqual(float(g["length_m"]), float(g["s_to"]) - s + 1)
            self.assertGreaterEqual(float(g["length_m"]), 4)
            while s <= float(g["s_to"]) + 1e-9:
                self.assertEqual(samples[(g["stretch"], g["side"], s)], "bare")
                s += 1.0
        for key in {(g["stretch"], g["side"]) for g in gaps}:
            lens = [float(g["length_m"]) for g in gaps if (g["stretch"], g["side"]) == key]
            self.assertEqual(lens, sorted(lens, reverse=True))


if __name__ == "__main__":
    unittest.main()
