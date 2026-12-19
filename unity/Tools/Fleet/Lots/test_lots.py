"""Rule checks on Lots/bays.json that do not use the placer's own code paths.

    python3 -B -m unittest discover -s unity/Tools/Fleet/Lots

Loads the district layers (about 10 s). Set LOTS_REPLAY=1 to also rerun the
placer (about 80 s) and require the same bays.json.
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "Smichov"))
import lot_pad  # noqa: E402
from parking import SHAPES, footprint  # noqa: E402
from surfaces import layer, make_layers, polygon  # noqa: E402


class Lots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE / "bays.json").read_text(encoding="utf-8"))["lots"]
        cls.lots = {lot["id"]: lot for lot in lot_pad.load()}
        cls.bays = [(lot, b) for lot in cls.data for b in lot["bays"]]
        cls.outlines = [footprint(*b["box"]) for _, b in cls.bays]
        cls.padded = lot_pad.extend(make_layers())

    def test_all_five_ways_are_present(self):
        self.assertEqual(sorted(self.lots), [237686866, 691407480, 931718299, 1361268404, 1477394989])
        self.assertEqual([lot["id"] for lot in self.data], [lot["id"] for lot in lot_pad.load()])

    def test_provenance_on_every_lot(self):
        for lot in lot_pad.load():
            self.assertEqual(lot["tags"]["amenity"], "parking")
            self.assertTrue(lot["plan"]["layout_source"].split(":")[0] in ("measured", "estimated", "design"))
            self.assertEqual(lot["nodes"][0], lot["nodes"][-1])

    def test_cars_stay_inside_their_lot_and_on_paving(self):
        asphalt = self.padded["asphalt"]
        for (lot, b), area in zip(self.bays, self.outlines):
            self.assertTrue(lot_pad.outline(self.lots[lot["id"]]).buffer(1e-6).contains(area), b["box"])
            self.assertTrue(asphalt.contains(area.buffer(.04)), b["box"])

    def test_box_matches_model_envelope(self):
        models = {m.style: m for m in SHAPES}
        for _, b in self.bays:
            w, d = models[b["model"]].envelope
            self.assertAlmostEqual(b["box"][2], round(w, 3), places=3)
            self.assertAlmostEqual(b["box"][3], round(d, 3), places=3)
            self.assertEqual(b["box"][:2], [b["x"], b["z"]])

    def test_spacing(self):
        # check.py: no overlap. parking.py: .94 end to end. south court: .70 side by side.
        for i, a in enumerate(self.outlines):
            for j in range(i):
                self.assertGreaterEqual(a.distance(self.outlines[j]), .70, (self.bays[i][1]["box"], self.bays[j][1]["box"]))

    def test_gaps_to_route_rail_and_street_cars(self):
        from parking import samples
        route = sh.LineString(samples()[:, [1, 3]])
        rail = sh.union_all([sh.LineString(r["xz"]) for r in layer("roads")["features"] if r["detail"] == "tram"])
        street = [footprint(*row) for row in layer("fleet-collisions")
                  if not any(row[:2] == b["box"][:2] for _, b in self.bays)]
        for a, (_, b) in zip(self.outlines, self.bays):
            self.assertGreaterEqual(a.distance(route), 1.30, b["box"])
            self.assertGreaterEqual(a.distance(rail), 2.35, b["box"])
            self.assertTrue(all(a.distance(o) >= .94 for o in street), b["box"])

    def test_clear_of_buildings_and_fixed_obstacles(self):
        solid = [polygon(x) for x in layer("buildings") + layer("parts")]
        solid += [footprint(*row) for name in ("foliage-collisions", "distance-collisions", "fixture-collisions")
                  for row in layer(name)]
        tree = sh.STRtree(solid)
        for a, (_, b) in zip(self.outlines, self.bays):
            self.assertEqual(len(tree.query(a, predicate="intersects")), 0, b["box"])

    def test_pavement_replaces_grass_without_overlap(self):
        base = make_layers()
        pad = self.padded["asphalt"].difference(base["asphalt"])
        self.assertGreater(pad.area, 400)
        for name in ("sidewalk", "grass", "gravel"):
            self.assertLess(self.padded[name].intersection(pad).area, 1e-3, name)
        self.assertTrue(self.padded["asphalt"].is_valid and self.padded["road"].is_valid)

    def test_unplaced_lot_is_explained(self):
        for lot in self.data:
            if lot["count"] == 0:
                self.assertGreater(lot["ground_slope"]["gradient_percent"], 9.7)

    @unittest.skipUnless(os.environ.get("LOTS_REPLAY"), "set LOTS_REPLAY=1 to rerun the placer")
    def test_replay(self):
        out = subprocess.run([sys.executable, "-B", str(HERE / "lots.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)


if __name__ == "__main__":
    unittest.main()
