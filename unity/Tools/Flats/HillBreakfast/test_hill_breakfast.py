"""Tests for the Na Konvářce kettle (tasks 497-499). Run from the repository root:

    python3 -B -m unittest discover -s unity/Tools/Flats/HillBreakfast
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import install  # noqa: E402
import kettle as k  # noqa: E402

ROOT = HERE.parents[3]


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = checks.run(False)

    def test_seated_on_the_worktop(self):
        self.assertEqual(self.report["kettle_base_above_worktop_m"], 0)
        self.assertEqual(self.report["cup_above_worktop_m"], 0)
        self.assertTrue(self.report["kettle_and_cup_within_worktop"])

    def test_clear_of_the_room(self):
        self.assertGreater(self.report["kettle"]["min_clearance_m"], .1)
        self.assertGreater(self.report["cup"]["min_clearance_m"], .1)
        self.assertGreater(self.report["steam"]["oval_clearance_m"], .1)
        self.assertGreater(self.report["cup_to_kettle_plan_gap_m"], .05)

    def test_reach_and_other_prompts(self):
        r = self.report["reach"]
        self.assertLess(r["shoulder_to_switch_m"], r["assumed_reach_m"])
        self.assertGreater(min(r["distance_to_other_use_points_m"].values()), 2 * .85)

    def test_report_current(self):
        stored = json.loads((HERE / "report.json").read_text())
        fresh = dict(self.report)
        stored.pop("kettle_and_cup_pixels_visible", None)
        self.assertEqual(stored, json.loads(json.dumps(fresh)))

    def test_anchors_match_runtime(self):
        a = json.loads((HERE / "anchors.json").read_text())
        src = (HERE / "Runtime/HillKettle.cs").read_text()
        const = {m[0]: float(m[1]) for m in re.findall(r"(\w+) = (-?\.?\d[\d.]*)f", src)}
        self.assertAlmostEqual(const["UseX"], a["use"][0], places=3)
        self.assertAlmostEqual(const["UseZ"], a["use"][1], places=3)
        self.assertAlmostEqual(const["SwitchY"], a["switch"][1], places=3)
        self.assertAlmostEqual(const["HingeY"], a["switch_hinge_yz"][0], places=3)
        self.assertAlmostEqual(const["SteamY"], a["steam_root"][1], places=3)
        self.assertAlmostEqual(const["SteamZ"], a["steam_root"][2], places=3)

    def test_outward_steam_alpha_and_budget(self):
        _, alpha = k.steam_mesh()
        self.assertTrue(0 < min(alpha) and max(alpha) <= 80)
        tris = self.report["triangles"]
        self.assertLess(sum(tris.values()), 6000)


class Pack(unittest.TestCase):
    def test_deterministic_and_readable(self):
        with tempfile.TemporaryDirectory() as t:
            batches, _ = k.encode()
            one = k.vent.write_pack(Path(t) / "a.bytes", batches)
            two = k.vent.write_pack(Path(t) / "b.bytes", k.encode()[0])
            self.assertEqual(one.read_bytes(), two.read_bytes())
            parts = [b["part"] for b in k.vent.read_pack(one)]
            self.assertEqual(parts, ["kettle", "cup", "switch", "lit", "steam"])


class Installer(unittest.TestCase):
    def scratch(self, t):
        root = Path(t)
        for rel, *_ in install.EDITS:
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dest)
        return root

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            root = self.scratch(t)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            out = subprocess.run([sys.executable, "-B", str(HERE / "install.py"), "--root", t],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            self.assertEqual(out.stdout.count("matches 1"), len(install.EDITS))

    def test_crlf_refused(self):
        with tempfile.TemporaryDirectory() as t:
            root = self.scratch(t)
            f = root / install.EDITS[0][0]
            f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
            out = subprocess.run([sys.executable, "-B", str(HERE / "install.py"), "--root", t, "--apply"],
                                 capture_output=True, text=True)
            self.assertNotEqual(out.returncode, 0)
            self.assertIn("CRLF", out.stdout)

    def test_second_run_refused(self):
        with tempfile.TemporaryDirectory() as t:
            root = self.scratch(t)
            for rel, anchor, new in install.EDITS:
                f = root / rel
                f.write_text(f.read_text().replace(anchor, new, 1))
            out = subprocess.run([sys.executable, "-B", str(HERE / "install.py"), "--root", t],
                                 capture_output=True, text=True)
            self.assertNotEqual(out.returncode, 0)
            self.assertIn("already installed", out.stdout)


if __name__ == "__main__":
    unittest.main()
