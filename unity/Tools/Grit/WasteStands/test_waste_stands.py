import json, math, unittest
import waste_stands as w


class WasteStands(unittest.TestCase):
    def test_origin_is_zero(self):
        x, z = w.xz(w.ORIGIN_LON, w.ORIGIN_LAT)
        self.assertAlmostEqual(x, 0, 6); self.assertAlmostEqual(z, 0, 6)

    def test_matches_route_csv(self):
        import csv
        with open(w.ROUTE, encoding="utf-8") as f:
            for r in list(csv.DictReader(f))[::20]:
                x, z = w.xz(float(r["longitude"]), float(r["latitude"]))
                self.assertLess(math.hypot(x - float(r["x"]), z - float(r["z"])), 0.5)

    def test_counts_and_stored_json(self):
        rows = w.convert()
        self.assertEqual(len(rows), 60)
        self.assertEqual(sum(r["access"] == "volně" for r in rows), 25)
        stored = json.loads(w.OUT.read_text(encoding="utf-8"))
        self.assertEqual(stored, json.loads(json.dumps(rows)))

    def test_inside_flag(self):
        for r in w.convert():
            self.assertEqual(r["inside_play_area"], r["route_m"] <= w.PLAY_MARGIN)


if __name__ == "__main__":
    unittest.main()
