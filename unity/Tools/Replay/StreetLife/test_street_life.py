"""Offline checks for the F9 residents packet (no Unity, no .NET needed)."""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, HERE)
import install  # noqa: E402


def scratch():
    tmp = tempfile.mkdtemp()
    for path in (install.CROWD, install.GAME):
        os.makedirs(os.path.join(tmp, os.path.dirname(path)), exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, path), os.path.join(tmp, path))
    os.makedirs(os.path.join(tmp, install.TARGET), exist_ok=True)
    return tmp


class Installer(unittest.TestCase):
    def test_dry_run_matches_every_anchor_once(self):
        _, problems = install.plan(ROOT)
        self.assertEqual(problems, [])

    def test_apply_then_refuse_second_run(self):
        tmp = scratch()
        try:
            self.assertEqual(install.main(["--apply", "--root", tmp]), 0)
            crowd = open(os.path.join(tmp, install.CROWD)).read()
            game = open(os.path.join(tmp, install.GAME)).read()
            self.assertIn("ReplayTape.BeginStage();", crowd)
            self.assertIn("crowd?.ReplayTape.Commit(", game)
            self.assertTrue(os.path.exists(os.path.join(tmp, install.TARGET, "StreetLifeTape.cs")))
            self.assertEqual(install.main(["--root", tmp]), 1)
        finally:
            shutil.rmtree(tmp)

    def test_crlf_refused(self):
        tmp = scratch()
        try:
            p = os.path.join(tmp, install.GAME)
            data = open(p, "rb").read().replace(b"\n", b"\r\n")
            open(p, "wb").write(data)
            self.assertEqual(install.main(["--apply", "--root", tmp]), 1)
            self.assertFalse(os.path.exists(os.path.join(tmp, install.TARGET, "StreetLifeTape.cs")))
        finally:
            shutil.rmtree(tmp)

    def test_git_diff_check_clean(self):
        tmp = scratch()
        try:
            subprocess.run(["git", "init", "-q", tmp], check=True)
            subprocess.run(["git", "-C", tmp, "add", "-A"], check=True)
            install.main(["--apply", "--root", tmp])
            r = subprocess.run(["git", "-C", tmp, "diff", "--check"], capture_output=True, text=True)
            self.assertEqual(r.stdout + r.stderr, "")
        finally:
            shutil.rmtree(tmp)


class Results(unittest.TestCase):
    def test_results_recorded(self):
        with open(os.path.join(HERE, "results.csv"), newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 6)
        for r in rows:
            self.assertEqual(r["identity_mismatches"], "0")
            self.assertLess(float(r["worst_exact_joint_m"]), 0.002)
            self.assertLess(int(r["bytes"]), 1_200_000)
            if r["render_hz"] == r["tape_hz"]:
                self.assertLess(float(r["worst_joint_m"]), 0.002)

    def test_views_pair_live_and_replay(self):
        with open(os.path.join(HERE, "views.csv"), newline="") as f:
            rows = list(csv.DictReader(f))
        live = sum(r["source"] == "live" for r in rows)
        self.assertEqual(live, len(rows) - live)
        self.assertGreater(live, 0)


if __name__ == "__main__":
    unittest.main()
