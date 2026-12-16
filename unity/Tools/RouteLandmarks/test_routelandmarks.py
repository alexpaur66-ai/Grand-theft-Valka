import copy
import math
import os
import unittest

import routelandmarks as rl


class LandmarkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.route = rl.build()

    def test_count_and_valid(self):
        self.assertTrue(6 <= len(self.rows) <= 12)
        self.assertEqual(rl.validate(self.rows, self.route), [])

    def test_projection_origin_and_end(self):
        proj = rl.load_projection()
        x, z = proj.xz(proj.ORIGIN_LON, proj.ORIGIN_LAT)
        self.assertAlmostEqual(x, 0, 6)
        self.assertAlmostEqual(z, 0, 6)
        end = self.route[-1]
        ex, ez = proj.xz(14.401554, 50.057914)
        self.assertAlmostEqual(ex, end["x"], 1)
        self.assertAlmostEqual(ez, end["z"], 1)
        self.assertLess(ez, -1500)  # south of Anděl, +Z is north

    def test_detects_bad_data(self):
        bad = copy.deepcopy(self.rows)
        bad[0]["sx"] += 1
        self.assertTrue(rl.validate(bad, self.route))
        bad = copy.deepcopy(self.rows)
        bad[1]["x"] += 5000
        self.assertTrue(any("bounds" in e for e in rl.validate(bad, self.route)))
        bad = copy.deepcopy(self.rows) + [copy.deepcopy(self.rows[0])]
        self.assertTrue(rl.validate(bad, self.route))

    def test_nearest_station(self):
        for e in self.rows:
            self.assertLess(e["dist"], 30, e["id"])
            self.assertIn(e["near"]["index"], range(len(self.route)))

    def test_offset_is_distance_to_route_line(self):
        stop = next(e for e in self.rows if e["id"] == "stop-sprava-socialniho-zabezpeceni")
        self.assertEqual(stop["near"]["index"], 77)
        self.assertGreater(math.hypot(stop["x"] - stop["near"]["x"], stop["z"] - stop["near"]["z"]), 12)
        self.assertAlmostEqual(stop["dist"], 0.47)

    def test_detects_wrong_junction_node(self):
        bad = copy.deepcopy(self.rows)
        junction = next(e for e in bad if "junction_index" in e)
        junction["osm_node_id"] = -1
        self.assertTrue(any("does not match its route node" in e for e in rl.validate(bad, self.route)))

    def test_generated_files_current(self):
        for name, text in (("index.csv", rl.csv_text(self.rows)),
                           (rl.PLACES, rl.places_text(self.rows)),
                           ("INDEX.md", rl.markdown_text(self.rows))):
            with open(os.path.join(rl.HERE, name), encoding="utf-8") as f:
                self.assertEqual(f.read(), text, name + " is stale; run routelandmarks.py")

    def test_no_personal_text(self):
        text = rl.csv_text(self.rows).lower()
        for word in ("resident", "@", "http://"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
