"""Run python3 -B -m unittest discover -s unity/Tools/MotorPool/HillParking."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hill_parking as H  # noqa: E402


class HillParking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.picks, cls.reasons = H.plan()

    def test_picks_respect_limits(self):
        self.assertEqual(len(self.picks), H.MAX_PICKS)
        for rec, bay in self.picks:
            self.assertEqual(rec["result"], "fits")
            self.assertGreaterEqual(rec["gt_room"], H.INPUTS["line_gap_min"] - H.GT["half_width"] - 1e-6)
            self.assertLessEqual(abs(rec["grade"]), .097)
            self.assertLessEqual(abs(rec["camber"]), .058)
            self.assertLessEqual(rec["hub_travel_mm"], 35)
            self.assertGreater(rec["bumper_min"], 0)
            self.assertGreater(rec["sweep_min"], .09)
            for item in H.INPUTS["protect"]:
                self.assertGreaterEqual(bay.outline.distance(sh.Point(item["x"], item["z"])), item["radius"])

    def test_player_envelope(self):
        models = json.loads((H.TOOLS / "PlayerCar/measurements.json").read_text(encoding="utf-8"))
        crossover = next(car for car in models["cars"] if car["name"] == "crossover")
        for axis, key in enumerate(("half_width", "half_length")):
            self.assertGreaterEqual(H.GT[key], max(models["gt"][key], models["gt"]["contact"][axis],
                                                  crossover[key]))

    def test_pick_spacing(self):
        for i, (a, first) in enumerate(self.picks):
            for b, second in self.picks[i + 1:]:
                gap = 10 if a["side"] == b["side"] else 15
                self.assertGreaterEqual(abs(a["station"] - b["station"]), gap)
                self.assertGreaterEqual(first.outline.distance(second.outline), .94)

    def test_installed_picks_are_excluded_only_during_search(self):
        original, added = H.fleet_groups()
        court = H.P.south_boxes()
        self.assertEqual(original[H.P.STREET_FLEET_COUNT:], court)
        self.assertEqual(added[:len(self.picks)], [b.box for _, b in self.picks])
        current = H.P.obstacles()
        keep = np.ones(len(current), dtype=bool)
        for row in np.asarray(original + added, dtype="<f4"):
            match = (current == row).all(axis=1)
            self.assertEqual(match.sum(), 1, row)
            keep[match] = False
        np.testing.assert_array_equal(current[keep], H.P.obstacles(fleet=False))

    def test_kerb_and_full_walking_strip(self):
        from Domovy.domovy import Ground, read_pack

        ground = Ground()
        granite = np.concatenate([b["positions"][b["indices"]][:, :, (0, 2)]
                                  for b in read_pack(H.P.RES / "Street.bytes")
                                  if b["texture"] == "Smichov/Granite"])
        for _, bay in self.picks:
            # The granite includes vertical quads. Project each triangle
            # separately so even a vertical face has a valid linear footprint.
            local = granite[(abs(granite - bay.xz) < 5).all(axis=(1, 2))]
            gap = min(sh.distance(bay.outline, sh.convex_hull(sh.multipoints(local))))
            self.assertGreater(gap, .04)
            self.assertLess(gap, .10)
            nearby = ground.tree.query(bay.outline.buffer(6))
            asphalt, pavement = [sh.union_all(ground.shapes[nearby[ground.kinds[nearby] == k]])
                                 for k in (0, 2)]
            self.assertTrue(asphalt.covers(bay.outline.buffer(.04)))
            self.assertTrue(pavement.covers(self.walk(bay).buffer(.40, cap_style="square")))

    @staticmethod
    def walk(bay):
        return sh.LineString(np.array([[-1.45, -4], [-1.45, 4]]) @ bay.frame + bay.xz)

    def test_walk_clears_fixtures_and_crowd_paths(self):
        # Same straight pavement pass as Check/Program.cs. A world-axis
        # aligned 0.56 m square has a radius of 0.396 m in any direction.
        paths = []
        with (H.P.RES.parent / "Crowd/Promenades.csv").open(encoding="utf-8") as src:
            for row in csv.DictReader(src):
                a, b = [(float(row[f"x{i}"]), float(row[f"z{i}"])) for i in range(2)]
                paths.append(sh.Point(a) if a == b else sh.LineString([a, b]))
        solids = sh.STRtree([H.P.footprint(*r) for r in H.P.obstacles()])
        for _, bay in self.picks:
            walk = self.walk(bay)
            self.assertEqual(len(solids.query(walk, predicate="dwithin", distance=.50)), 0)
            self.assertGreater(min(sh.distance(walk, paths)), .75)
            self.assertGreater(min(sh.distance(bay.outline, paths)), .65)

    def test_outputs_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            H.write(self.rows, self.picks, self.reasons, Path(tmp))
            for name in ("candidates.csv", "picks.csv", "report.json"):
                self.assertEqual((Path(tmp) / name).read_bytes(), (HERE / name).read_bytes(), name)

    def test_every_climb_station_has_a_reason(self):
        with (HERE / "candidates.csv").open(encoding="utf-8") as src:
            rows = list(csv.DictReader(src))
        self.assertTrue(all(r["result"] for r in rows))
        self.assertEqual({r["side"] for r in rows}, {"left", "right"})


class _Bay:
    def __init__(self, x, z, yaw):
        self.model = H.P.SHAPES[0]
        self.xz = np.array([x, z])
        self.frame = H.P.axes(yaw)
        self.outline = H.P.footprint(x, z, *self.model.envelope, yaw)


class Synthetic(unittest.TestCase):
    def test_ray_blocked(self):
        bay = _Bay(0, 0, 0)
        self.assertFalse(H.ray_blocked([-10, 1.6, 0], [10, 1.6, 0], bay, 0))
        self.assertTrue(H.ray_blocked([-10, 1, 0], [10, 1, 0], bay, 0))
        self.assertFalse(H.ray_blocked([-10, 1, 5], [10, 1, 5], bay, 0))

    def test_door_swing_sides(self):
        bay = _Bay(0, 0, 0)
        left, right = H.door_swing(bay, -1), H.door_swing(bay, 1)
        self.assertLess(left.centroid.x, -bay.model.envelope[0])
        self.assertGreater(right.centroid.x, bay.model.envelope[0])
        self.assertFalse(left.intersects(bay.outline.buffer(-.01)))


if __name__ == "__main__":
    unittest.main()
