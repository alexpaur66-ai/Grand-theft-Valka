"""Unit tests for the garden-flat vent geometry (tasks 383-385)."""
from pathlib import Path
import re
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vent as v  # noqa: E402
import checks  # noqa: E402


def runtime_constants():
    text = (HERE.parents[2] / "Assets/PragueDrive/Flats/GardenVent.cs").read_text()
    return {k: float(x) for k, x in re.findall(r"(\w+) = (-?[\d.]+)f", text)}


class VentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = checks.run()

    def test_runtime_matches_generator(self):
        c = runtime_constants()
        self.assertAlmostEqual(c["UseX"], v.USE[0], places=4)
        self.assertAlmostEqual(c["UseZ"], v.USE[1], places=4)
        self.assertAlmostEqual(c["HingeY"], v.HINGE[0], places=4)
        self.assertAlmostEqual(c["HingeZ"], v.HINGE[1], places=4)
        self.assertAlmostEqual(c["OpenDegrees"], v.OPEN_DEG, places=4)
        self.assertAlmostEqual(c["Travel"], v.TRAVEL, places=4)

    def test_pack_is_deterministic(self):
        with tempfile.TemporaryDirectory() as t:
            a = v.write_pack(Path(t) / "a.bytes", v.encode()[0]).read_bytes()
            path = v.write_pack(Path(t) / "b.bytes", v.encode()[0])
            b = path.read_bytes()
            parts = [batch["part"] for batch in v.read_pack(path)]
        self.assertEqual(a, b)
        self.assertEqual(parts, ["vent", "cord", "fixed"])

    def test_sash_fits_the_existing_top_light(self):
        self.assertGreater(v.SASH_X[0], v.LIGHT_X[0])
        self.assertLess(v.SASH_X[1], v.LIGHT_X[1])
        self.assertGreater(v.SASH_Y[0], v.LIGHT_Y[0])
        self.assertLess(v.SASH_Y[1], v.LIGHT_Y[1])

    def test_sweep_clears_room_by_three_mm(self):
        self.assertGreaterEqual(self.report["sash_sweep_min_clearance_m"], .003)
        self.assertGreater(self.report["sash_to_curtain_min_m"], .1)

    def test_cord_stays_in_guide(self):
        self.assertGreater(v.CORD_TOP - v.TRAVEL, v.GUIDE_Y[0])

    def test_hinge_line_does_not_move(self):
        p = np.array([[v.SASH_X[0], v.HINGE[0], v.HINGE[1]]])
        self.assertTrue(np.allclose(v.posed(p, "vent", 1), p))

    def test_reach_and_window_box(self):
        r = self.report["reach"]
        self.assertLess(r["shoulder_to_grip_closed_m"], r["assumed_reach_m"])
        self.assertGreater(self.report["interior_parts_to_window_box_m"], .3)

    def test_triangle_budget(self):
        self.assertLess(sum(self.report["triangles"].values()), 1200)


if __name__ == "__main__":
    unittest.main()
