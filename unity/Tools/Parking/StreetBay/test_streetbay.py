"""Offline tests for StreetBay. Run from the repository root:
python3 -I -B -m unittest discover -s unity/Tools/Parking/StreetBay -p 'test_*.py'
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FILES = ["unity/Assets/PragueDrive/Parking/ParkingPlaces.cs",
         "unity/Assets/PragueDrive/Runtime/DriveChallenges.cs",
         "unity/Assets/PragueDrive/Runtime/DrivePanel.Challenges.cs"]


def scratch(tmp):
    for f in FILES:
        (tmp / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, tmp / f)
    shutil.copytree(HERE, tmp / "unity/Tools/Parking/StreetBay", ignore=shutil.ignore_patterns("bin", "obj"))


def install(tmp, *args):
    return subprocess.run([sys.executable, "-I", str(tmp / "unity/Tools/Parking/StreetBay/install.py"), *args],
                          cwd=tmp, capture_output=True, text=True)


class Installer(unittest.TestCase):
    def test_dry_run_apply_second_run(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t); scratch(tmp)
            before = [(tmp / f).read_bytes() for f in FILES]
            r = install(tmp)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertEqual(before, [(tmp / f).read_bytes() for f in FILES])
            self.assertEqual(install(tmp, "--apply").returncode, 0)
            self.assertNotEqual(before, [(tmp / f).read_bytes() for f in FILES])
            text = (tmp / FILES[1]).read_text(encoding="utf-8")
            self.assertIn("park.Fit(DriveModel.HalfWidth, car.ContactHalfLength);", text)
            self.assertIn("if (Available && HillDriving)", text)
            second = install(tmp, "--apply")
            self.assertNotEqual(second.returncode, 0)
            self.assertIn("refused", second.stdout)

    def test_crlf_refused(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t); scratch(tmp)
            p = tmp / FILES[2]
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
            r = install(tmp, "--apply")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("CRLF", r.stdout)

    def test_plachty_needs_return_street(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t); scratch(tmp)
            r = install(tmp, "--apply", "--with-plachty")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("PR #324", r.stdout)
            c = tmp / "unity/Tools/Smichov/AndelReturn/contract.json"
            c.parent.mkdir(parents=True); c.write_text("{}")
            r = install(tmp, "--apply", "--with-plachty")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("9 anchored edits", r.stdout)
            places = (tmp / FILES[0]).read_text(encoding="utf-8")
            self.assertEqual(places.count('new ParkingPlace("plachty-layby"'), 1)
            self.assertIn('"plachty-layby" => "Jindřicha Plachty lay-by"', (tmp / FILES[2]).read_text(encoding="utf-8"))


class Place(unittest.TestCase):
    def setUp(self):
        self.p = json.loads((HERE / "place.json").read_text(encoding="utf-8"))

    def test_all_three_bodies_fit(self):
        for body, slack in self.p["slack_m"].items():
            self.assertGreater(slack["side"], 0.1, body)
            self.assertGreater(slack["end"], 0.8, body)

    def test_clear_of_parked_neighbours(self):
        self.assertGreater(self.p["end_gap_to_parked_m"], 0.5)
        self.assertAlmostEqual(self.p["clear_kerb_m"] - self.p["length"], 2 * self.p["end_gap_to_parked_m"], places=2)

    def test_start_upstream_in_legal_direction(self):
        import math
        a = math.radians(self.p["yaw"])
        sx, sz, syaw = self.p["start"]
        along = (sx - self.p["x"]) * math.sin(a) + (sz - self.p["z"]) * math.cos(a)
        self.assertAlmostEqual(along, -10.0, places=2)
        self.assertEqual(syaw, self.p["yaw"])
        self.assertLess(self.p["yaw"], -90)   # westbound

    def test_place_json_current(self):
        r = subprocess.run(["git", "cat-file", "-e", "f584a5a^{commit}"], cwd=HERE, capture_output=True)
        if r.returncode != 0:
            self.skipTest("pinned PR #342 commit f584a5a not fetched")
        r = subprocess.run([sys.executable, "-I", str(HERE / "streetbay.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
