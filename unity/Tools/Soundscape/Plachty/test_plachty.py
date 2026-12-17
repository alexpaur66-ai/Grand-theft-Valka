import importlib.util, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
UNITY = os.path.abspath(os.path.join(HERE, "../../.."))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Geometry(unittest.TestCase):
    def test_outputs_current(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "geometry.py"), "--check"],
                           capture_output=True, text=True)
        if r.returncode != 0 and "fatal" in r.stderr:
            self.skipTest("pinned commits not fetched")
        self.assertEqual(r.stdout.strip(), "current", r.stdout + r.stderr)

    def test_table_shape(self):
        rows = [l.split(",") for l in open(os.path.join(HERE, "stations.csv"), encoding="utf-8").read().splitlines()[2:]]
        self.assertEqual(len(rows), 165)
        for r in rows:
            self.assertTrue(0 < float(r[5]) <= 40 and 0 < float(r[6]) <= 40)
            self.assertTrue(0 <= float(r[7]) <= 1)
            self.assertAlmostEqual(float(r[3]) ** 2 + float(r[4]) ** 2, 1, places=3)


class Installer(unittest.TestCase):
    def copy(self):
        tmp = tempfile.mkdtemp()
        root = os.path.join(tmp, "unity")
        inst = load("install")
        for rel in {e[0] for e in inst.EDITS} | set(inst.PROJECTS):
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            shutil.copyfile(os.path.join(UNITY, rel), os.path.join(root, rel))
        dst = os.path.join(root, "Tools/Soundscape/Plachty")
        os.makedirs(dst)
        for f in ["install.py"] + inst.NEW_FILES:
            shutil.copyfile(os.path.join(HERE, f), os.path.join(dst, f))
        return tmp, root, os.path.join(dst, "install.py")

    def run_inst(self, script, *args):
        return subprocess.run([sys.executable, "-I", script, *args], capture_output=True, text=True)

    def test_dry_run_apply_and_refusals(self):
        tmp, root, script = self.copy()
        try:
            before = open(os.path.join(root, "Assets/PragueDrive/Sound/DriveSynth.cs")).read()
            r = self.run_inst(script)
            self.assertEqual(r.returncode, 0, r.stdout + r.stdout)
            self.assertIn("9 anchored edits, 6 projects, 2 files", r.stdout)
            self.assertEqual(before, open(os.path.join(root, "Assets/PragueDrive/Sound/DriveSynth.cs")).read())
            r = self.run_inst(script, "--apply")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            after = open(os.path.join(root, "Assets/PragueDrive/Sound/DriveSynth.cs")).read()
            self.assertEqual(after.count("plachty"), 9)
            for p in load("install").PROJECTS:
                self.assertEqual(open(os.path.join(root, p)).read().count("Plachty"), 2, p)
            r = self.run_inst(script, "--apply")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("already installed", r.stdout + r.stderr)
        finally:
            shutil.rmtree(tmp)

    def test_crlf_refused(self):
        tmp, root, script = self.copy()
        try:
            p = os.path.join(root, "Assets/PragueDrive/Sound/DriveSound.cs")
            data = open(p, "rb").read().replace(b"\n", b"\r\n")
            open(p, "wb").write(data)
            r = self.run_inst(script)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("CRLF", r.stdout + r.stderr)
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
