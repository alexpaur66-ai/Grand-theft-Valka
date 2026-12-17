"""Installer tests on temporary copies; nothing in the repository is written."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, HERE)
import install  # noqa: E402


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for path in {e[0] for e in install.EDITS}:
            dst = os.path.join(self.tmp, path)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(REPO, path), dst)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_installer(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = install.main(["--root", self.tmp, *args])
        return code, out.getvalue(), err.getvalue()

    def snapshot(self):
        result = {}
        for path in {e[0] for e in install.EDITS}:
            with open(os.path.join(self.tmp, path), "rb") as f:
                result[path] = f.read()
        return result

    def test_every_anchor_matches_once_on_main(self):
        texts, problems = install.plan(self.tmp)
        self.assertEqual(problems, [])
        self.assertEqual(len(install.EDITS), 9)

    def test_dry_run_writes_nothing(self):
        before = self.snapshot()
        code, out, _ = self.run_installer()
        self.assertEqual(code, 0)
        self.assertIn("dry run", out)
        self.assertEqual(before, self.snapshot())
        self.assertFalse(os.path.exists(os.path.join(self.tmp, install.TARGET)))

    def test_apply_then_second_run_refused(self):
        code, _, _ = self.run_installer("--apply")
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, install.TARGET)))
        synth = open(os.path.join(self.tmp, "unity/Assets/PragueDrive/Sound/DriveSynth.cs")).read()
        self.assertEqual(synth.count("travel.Mix(roadMix.Value, cabin, sealedCabin, ref l, ref r);"), 1)
        self.assertEqual(synth.count("s.travel.Legacy * joints"), 1)
        after = self.snapshot()
        code, _, err = self.run_installer("--apply")
        self.assertEqual(code, 1)
        self.assertIn("already installed", err)
        self.assertEqual(after, self.snapshot())

    def test_crlf_refused_without_writing(self):
        path = os.path.join(self.tmp, "unity/Assets/PragueDrive/Sound/DriveSynth.cs")
        data = open(path, "rb").read().replace(b"\n", b"\r\n")
        open(path, "wb").write(data)
        before = self.snapshot()
        code, _, err = self.run_installer("--apply")
        self.assertEqual(code, 1)
        self.assertIn("CRLF", err)
        self.assertEqual(before, self.snapshot())

    def test_duplicated_anchor_refused(self):
        path = os.path.join(self.tmp, "unity/Assets/PragueDrive/Sound/DriveSynth.cs")
        with open(path, "a") as f:
            f.write("        readonly RailTyreSound railTyres;\n")
        code, _, err = self.run_installer("--apply")
        self.assertEqual(code, 1)
        self.assertIn("found 2 times", err)


class ResultsTest(unittest.TestCase):
    def test_results_recorded(self):
        import json
        r = json.load(open(os.path.join(HERE, "results.json")))
        self.assertEqual(r["parked_layer_peak"], 0)
        self.assertEqual(r["allocated_bytes_10s"], 0)
        self.assertLess(r["layer_peak_72kph_dbfs"], -12)
        self.assertLess(r["sample_rate_worst_db"], .75)
        self.assertEqual(r["rail_contacts"], 8)
        self.assertGreater(r["rail_joints_skipped"], 0)

    def test_clips_small(self):
        clips = os.path.join(HERE, "clips")
        total = sum(os.path.getsize(os.path.join(clips, f)) for f in os.listdir(clips))
        self.assertLess(total, 1_500_000)


if __name__ == "__main__":
    unittest.main()
