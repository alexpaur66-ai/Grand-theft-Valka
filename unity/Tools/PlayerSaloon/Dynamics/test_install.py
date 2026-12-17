"""Offline tests for the anchored installer. No .NET needed.

    python3 -m unittest discover -s unity/Tools/PlayerSaloon/Dynamics -p 'test_*.py'
"""
import pathlib
import shutil
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import saloon_baseline  # noqa: E402


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        saloon_baseline.restore(self.tmp / install.SIM)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_frozen_sources_and_installer_agree(self):
        self.assertTrue(saloon_baseline.BASE.startswith(install.BASE))
        self.assertEqual(len(saloon_baseline.DIGESTS), 3)
        for name in saloon_baseline.DIGESTS:
            self.assertTrue((self.tmp / install.SIM / name).is_file())

    def test_every_anchor_once_on_frozen_inputs(self):
        files = install.plan(self.tmp)
        self.assertEqual(len(files), 3)
        self.assertEqual(sum(len(e) for _, e in install.PLAN), 20)

    def test_patched_files_keep_gt_literals(self):
        text = install.plan(self.tmp)[self.tmp / install.SIM / "DriveModel.cs"]
        for literal in ("5.65f", "90f", "6.1f", "94f", "1.65f", "9.6f", "5.79f", "5.1f"):
            self.assertIn(literal, text)
        self.assertNotIn("IsCrossover = !IsCrossover", text)

    def test_refuses_second_install(self):
        self.assertEqual(install.main(["--root", str(self.tmp), "--write"]), 0)
        self.assertEqual(install.main(["--root", str(self.tmp), "--write"]), 1)

    def test_refuses_missing_or_duplicate_anchor(self):
        path = self.tmp / install.SIM / "DriveRide.cs"
        text = path.read_text()
        old = install.RIDE[0][0]
        path.write_text(text.replace(old, old + "\n" + old))
        with self.assertRaisesRegex(ValueError, "found 2 times"):
            install.plan(self.tmp)
        path.write_text(text.replace(old, ""))
        with self.assertRaisesRegex(ValueError, "found 0 times"):
            install.plan(self.tmp)

    def test_refuses_crlf(self):
        path = self.tmp / install.SIM / "DriveModel.cs"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        with self.assertRaisesRegex(ValueError, "CRLF"):
            install.plan(self.tmp)

    def test_dry_run_writes_nothing(self):
        before = (self.tmp / install.SIM / "DriveModel.cs").read_bytes()
        self.assertEqual(install.main(["--root", str(self.tmp)]), 0)
        self.assertEqual((self.tmp / install.SIM / "DriveModel.cs").read_bytes(), before)
        self.assertFalse((self.tmp / install.SIM / install.NEW).exists())

    def test_historical_report(self):
        import json
        report = json.loads((HERE / "report.json").read_text())
        self.assertTrue(report["gt_crossover_traces_identical"])
        self.assertEqual(report["anchored_edits"], 20)
        self.assertEqual(report["gt_crossover_traces"], 18)


if __name__ == "__main__":
    unittest.main()
