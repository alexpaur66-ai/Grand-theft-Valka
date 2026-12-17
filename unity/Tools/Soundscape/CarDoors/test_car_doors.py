"""Installer tests for CarDoors (tasks 446-448). Run from the repository root:
python3 -I -B -m unittest discover -s unity/Tools/Soundscape/CarDoors -p 'test_*.py'
"""
import importlib.util
import pathlib
import shutil
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
spec = importlib.util.spec_from_file_location("cardoors_install", HERE / "install.py")
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)


def scratch():
    d = pathlib.Path(tempfile.mkdtemp(prefix="cardoors-"))
    for path in {p for p, _, _ in install.EDITS}:
        (d / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, d / path)
    (d / install.TARGET).parent.mkdir(parents=True, exist_ok=True)
    return d


class InstallerTest(unittest.TestCase):
    def test_every_anchor_once_on_this_checkout(self):
        texts = install.plan(ROOT)
        self.assertEqual(len(install.EDITS), 11)
        self.assertEqual(len(texts), 8)

    def test_dry_run_writes_nothing(self):
        d = scratch()
        before = {p: (d / p).read_bytes() for p, _, _ in install.EDITS}
        install.main(["--root", str(d)])
        self.assertEqual(before, {p: (d / p).read_bytes() for p in before})
        self.assertFalse((d / install.TARGET).exists())

    def test_apply_once_then_refuse(self):
        d = scratch()
        install.main(["--root", str(d), "--apply"])
        self.assertEqual((d / install.TARGET).read_bytes(), (HERE / "CarDoorSound.cs").read_bytes())
        synth = (d / "unity/Assets/PragueDrive/Sound/DriveSynth.cs").read_text()
        self.assertIn("readonly CarDoorSound gtDoors;", synth)
        self.assertIn("frame.DoorBody, gain * 1.65f", synth)
        with self.assertRaises(SystemExit):
            install.main(["--root", str(d), "--apply"])

    def test_refuses_crlf(self):
        d = scratch()
        p = d / "unity/Assets/PragueDrive/Sound/DriveSound.cs"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        with self.assertRaises(SystemExit):
            install.plan(d)

    def test_refuses_missing_anchor(self):
        d = scratch()
        p = d / "unity/Assets/PragueDrive/Sound/DriveSynth.cs"
        p.write_text(p.read_text().replace("readonly GtDoorSound gtDoors;", "readonly GtDoorSound doors;"))
        with self.assertRaises(SystemExit):
            install.plan(d)

    def test_diff_check_clean(self):
        d = scratch()
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        subprocess.run(["git", "-C", str(d), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"], check=True)
        install.main(["--root", str(d), "--apply"])
        subprocess.run(["git", "-C", str(d), "add", "-A"], check=True)
        r = subprocess.run(["git", "-C", str(d), "diff", "--cached", "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_gt_voicing_repeats_production_constants(self):
        gt = (ROOT / "unity/Assets/PragueDrive/Sound/GtDoorSound.cs").read_text()
        for c in ["CatchGap = .034f, UnlatchDelay = .028f", "d.ClickHigh.Tune(2160, .0014f", "d.Body.Tune(84, .033f",
                  ".40f * d.Metal.Next(clack) + .58f * d.MetalLow.Next(clack)", "HingeX = .87f, HingeZ = .881f, MaxAngle = 60, EdgeX = .039f, EdgeZ = -1.447f"]:
            self.assertIn(c, gt)
        mine = (HERE / "CarDoorSound.cs").read_text()
        for c in ["HingeX = .87f, HingeZ = .881f, EdgeX = .039f, EdgeZ = -1.447f, MaxAngle = 60",
                  "ClickHighHz = 2160, ClickHighS = .0014f", "BodyHz = 84, BodyS = .033f", "UnlatchDelay = .028f, CatchGap = .034f",
                  "MetalA = .40f, MetalB = .58f"]:
            self.assertIn(c, mine)

    def test_clips_small(self):
        clips = sorted((HERE / "clips").glob("*.mp3"))
        self.assertEqual(len(clips), 6)
        self.assertLess(sum(p.stat().st_size for p in clips), 1_000_000)


if __name__ == "__main__":
    unittest.main()
