"""Offline tests for the return-loop QA (no .NET needed)."""
import json
import pathlib
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def pinned_available():
    import pinned
    return all(subprocess.run(["git", "cat-file", "-e", sha + "^{commit}"], cwd=pinned.ROOT,
                              capture_output=True).returncode == 0
               for sha in (pinned.ROUTE_SHA, pinned.SALOON_SHA))


class LoopData(unittest.TestCase):
    def setUp(self):
        self.loop = json.loads((HERE / "loop.json").read_text(encoding="utf-8"))
        self.pred = json.loads((HERE / "predicted.json").read_text(encoding="utf-8"))

    def test_loop_passes_both_joins_in_order(self):
        self.assertLess(self.loop["s_cut"], self.loop["s_join"])
        self.assertGreater(self.loop["s_cut"], 50)                       # entry on shipped streets first
        self.assertGreater(self.loop["length"] - self.loop["s_join"], 40)  # then departs along Nádražní
        self.assertAlmostEqual(self.loop["s_join"] - self.loop["s_cut"], 652.3, delta=1.0)

    def test_legs_cover_route_one_in_order(self):
        names = [l["name"] for l in self.loop["legs"] if l["part"] == "new"]
        self.assertEqual(names, ["Na Bělidle", "Staropramenná", "Vrázova", "Svornosti",
                                 "Jindřicha Plachty", "Nádražní", "Nádražní"])

    def test_one_left_turn_and_its_station(self):
        lefts = [t for t in self.loop["turns"] if t["side"] == "left"]
        self.assertEqual(len(lefts), 1)
        self.assertEqual(lefts[0]["street"], "Staropramenná")

    def test_saloon_lock_is_24_degrees_inner(self):
        import math
        d = math.radians(self.pred["saloon_bicycle_lock_deg"])
        inner = math.degrees(math.atan(2.42 / (2.42 / math.tan(d) - .68)))
        self.assertAlmostEqual(inner, 24.0, places=3)
        self.assertEqual(self.pred["cars"]["saloon"]["half_length"], 2.15)

    def test_predictions_complete_at_three_rates(self):
        for car, runs in self.pred["runs"].items():
            self.assertEqual(sorted({r["hz"] for r in runs}), [30, 60, 144])
            for r in runs:
                self.assertTrue(r["completed"], (car, r["line"], r["hz"]))

    def test_compiled_report_gates(self):
        report = json.loads((HERE / "compiled.json").read_text(encoding="utf-8"))
        self.assertEqual(report["gate_failures"], 0)
        self.assertFalse(report["negative"]["idle"]["Completed"])
        self.assertGreater(report["negative"]["reverse"]["WrongWayFrames"], 0)
        self.assertGreaterEqual(report["negative"]["barrier"]["MaxImpact"], .05)
        self.assertEqual(len(report["runs"]), 42)

    @unittest.skipUnless(pinned_available(), "pinned commits not fetched")
    def test_outputs_current(self):
        run = subprocess.run([sys.executable, "-B", str(HERE / "loop.py"), "--check"], capture_output=True)
        self.assertEqual(run.returncode, 0, run.stdout)


if __name__ == "__main__":
    unittest.main()
