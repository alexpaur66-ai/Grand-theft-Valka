"""Tests for views.py: determinism, coverage and coordinate conventions."""
import csv
import io
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import views as v  # noqa: E402


def square(cx, cz, half):
    # Counterclockwise in X-Z, like the exterior rings in buildings.json.
    return [(cx - half, cz - half), (cx + half, cz - half), (cx + half, cz + half), (cx - half, cz + half)]


class Conventions(unittest.TestCase):
    def test_bearing_is_compass(self):
        self.assertAlmostEqual(v.bearing(0, 1), 0)      # +Z north
        self.assertAlmostEqual(v.bearing(1, 0), 90)     # +X east
        self.assertAlmostEqual(v.bearing(0, -1), 180)
        self.assertAlmostEqual(v.bearing(-1, 0), 270)

    def test_route_heading_matches_route_table(self):
        rows = v.read_csv(v.ROUTE)
        route = v.Route(rows)
        checked = 0
        for i in range(len(rows) - 1):
            if route.s[i + 1] - route.s[i] < 1:
                continue
            *_, heading = route.pose((route.s[i] + route.s[i + 1]) / 2)
            self.assertLess(abs(v.signed(heading - float(rows[i]["heading_deg"]))), 1.0, i)
            checked += 1
        self.assertGreater(checked, 100)

    def test_driver_eye_is_left_of_the_line_and_above_it(self):
        route = v.Route([{"x": 0, "y": 10, "z": 0}, {"x": 0, "y": 10, "z": 100}])
        (x, y, z), heading = route.eye(50)
        self.assertAlmostEqual(heading, 0)
        self.assertAlmostEqual(x, -v.EYE_LEFT_M)        # driving north, left is west
        self.assertAlmostEqual(y, 10 + v.EYE_UP_M)
        self.assertAlmostEqual(z, 50)
        route = v.Route([{"x": 0, "y": 0, "z": 0}, {"x": 100, "y": 0, "z": 0}])
        (x, _, z), heading = route.eye(50)
        self.assertAlmostEqual(heading, 90)
        self.assertAlmostEqual(z, v.EYE_LEFT_M)         # driving east, left is north

    def test_seat_field_of_view(self):
        self.assertAlmostEqual(v.SEAT_HFOV, 100.3, delta=.1)


class Geometry(unittest.TestCase):
    def test_only_walls_facing_the_eye_are_sampled(self):
        samples = v.facing_samples(square(0, 10, 2), (0, 0))
        self.assertTrue(samples)
        self.assertTrue(all(abs(z - 8) < 1e-9 for _, z in samples))

    def test_building_in_between_hides_the_target(self):
        scene = v.Scene([
            {"id": "t", "kind": "building", "outline": sum(square(0, 20, 2), ())},
            {"id": "wall", "kind": "building", "outline": sum(square(0, 10, 4), ())},
        ], [])
        visible, total, by = scene.look((0, 0), "t")
        self.assertGreater(total, 0)
        self.assertEqual(visible, [])
        self.assertEqual(by, {"wall"})

    def test_concave_target_hides_its_own_wall(self):
        # A U opening south; the eye looks into the notch from the south-east.
        u = [(0, 0), (6, 0), (6, 6), (4, 6), (4, 2), (2, 2), (2, 6), (0, 6)]
        u = [(x, -z) for x, z in u][::-1]   # flip to keep the ring counterclockwise
        scene = v.Scene([{"id": "u", "kind": "building", "outline": [c for p in u for c in p]}], [])
        visible, total, by = scene.look((10, -9), "u")
        self.assertLess(len(visible), total)
        self.assertEqual(by, {"u"})

    def test_extent_crosses_north(self):
        centre, span = v.angular_extent((0, 0), [(-1, 10), (1, 10)])
        self.assertLess(abs(v.signed(centre)), 1e-9)
        self.assertAlmostEqual(span, 2 * math.degrees(math.atan(.1)))

    def test_tree_near_sight_line(self):
        scene = v.Scene([], [(0, 5), (5, 5)])
        self.assertEqual(scene.trees_near((0, 0), [(0, 10)]), 1)


class Output(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.shared = v.build()

    def test_deterministic_and_current(self):
        again = v.build()
        self.assertEqual((self.rows, self.shared), again)
        self.assertEqual(v.render(self.rows, v.VIEW_COLUMNS), v.VIEWS.read_text(encoding="utf-8"))
        self.assertEqual(v.render(self.shared, v.SHARED_COLUMNS), v.SHARED.read_text(encoding="utf-8"))

    def test_covers_the_top_twenty(self):
        ranked = [r for r in v.read_csv(v.COVERAGE) if r["rank"]]
        self.assertEqual([r["rank"] for r in self.rows], [str(i) for i in range(1, 21)])
        self.assertEqual({r["target_id"] for r in self.rows}, {r["target_id"] for r in ranked})
        closest = {r["target_id"]: float(r["s_m"]) for r in ranked}
        for row in self.rows:
            self.assertIn(row["confidence"], {"high", "medium", "low"})
            self.assertLessEqual(abs(float(row["station_m"]) - closest[row["target_id"]]), v.SEARCH_M)
            self.assertLessEqual(float(row["hfov_deg"]), v.MAX_FOV)
            self.assertTrue(0 < float(row["visible_fraction"]) <= 1)

    def test_camera_points_at_the_target(self):
        scene = v.Scene(__import__("json").loads(v.BUILDINGS.read_text(encoding="utf-8")), [])
        for row in self.rows:
            ring = scene.outlines[row["target_id"]]
            cx = sum(p[0] for p in ring) / len(ring)
            cz = sum(p[1] for p in ring) / len(ring)
            to_target = v.bearing(cx - float(row["eye_x"]), cz - float(row["eye_z"]))
            self.assertLessEqual(abs(v.signed(to_target - float(row["yaw_deg"]))), float(row["hfov_deg"]) / 2,
                                 row["rank"])

    def test_reachable_flag_matches_relative_yaw(self):
        for row in self.rows + self.shared:
            reachable = abs(float(row["relative_yaw_deg"])) <= v.LOOK_LIMIT
            self.assertEqual(row["look_reachable"], "yes" if reachable else "no")

    def test_shared_views_fit_and_are_distinct_pairs(self):
        pairs = set()
        for row in self.shared:
            self.assertLessEqual(float(row["hfov_deg"]), v.MAX_FOV)
            self.assertGreaterEqual(min(float(row["visible_a"]), float(row["visible_b"])), v.SHARE_VISIBLE)
            pair = (row["target_a"], row["target_b"])
            self.assertLess(int(row["rank_a"]), int(row["rank_b"]))
            self.assertNotIn(pair, pairs)
            pairs.add(pair)

    def test_no_addresses_or_photos(self):
        text = v.VIEWS.read_text(encoding="utf-8") + v.SHARED.read_text(encoding="utf-8")
        header = next(csv.reader(io.StringIO(text)))
        self.assertFalse({"address", "street", "photo", "url"} & set(header))
        self.assertNotIn("http", text)


if __name__ == "__main__":
    unittest.main()
