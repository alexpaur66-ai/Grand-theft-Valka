import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import lens as L  # noqa: E402


class LensTwin(unittest.TestCase):
    def test_python_matches_csharp_dump(self):
        cs = json.loads((HERE / 'lens_cs.json').read_text())
        py = L.aimed()
        for key, val in (('normal', py.normal), ('virtual_eye', py.virtual_eye), ('forward', py.forward)):
            np.testing.assert_allclose(cs[key], val, atol=2e-6, err_msg=key)
        self.assertAlmostEqual(cs['horizontal_fov'], py.horizontal_fov, places=3)
        self.assertAlmostEqual(cs['vertical_fov'], py.vertical_fov, places=3)
        self.assertAlmostEqual(cs['near'], py.near, places=5)
        self.assertEqual(cs['pixels'], [py.pixel_width, py.pixel_height])
        np.testing.assert_allclose(cs['clip_plane'], py.clip_plane, atol=2e-6)
        np.testing.assert_allclose(cs['glass_uv'], py.uv(py.glass_grid()), atol=2e-6)

    def test_glass_faces_driver_and_maps_inside_image(self):
        lens = L.aimed()
        self.assertGreater((np.asarray(L.EYE) - lens.centre) @ lens.normal, 0)
        uv = lens.uv(lens.glass_grid())
        self.assertTrue(((uv > 0) & (uv < 1)).all())

    def test_not_flipped(self):
        lens = L.aimed()
        left = lens.uv(np.array((-1.5, .9, -12.0)))
        right = lens.uv(np.array((1.5, .9, -12.0)))
        grid = lens.glass_grid()
        uvs = lens.uv(grid)
        # The glass vertex nearest each object's image position is on that object's side.
        k_left = np.argmin(np.linalg.norm(uvs - left, axis=1))
        k_right = np.argmin(np.linalg.norm(uvs - right, axis=1))
        self.assertLess(grid[k_left, 0], 0)
        self.assertGreater(grid[k_right, 0], 0)

    def test_aim_looks_back(self):
        lens = L.aimed()
        self.assertLess(lens.forward[2], -.99)
        self.assertGreater(L.as_built().forward[0], .5)   # #311 as committed looks across the cabin


class Results(unittest.TestCase):
    def test_results_current(self):
        import pinned
        try:
            pinned.load()
        except pinned.Unavailable as e:
            self.skipTest(str(e))
        import rear_view
        self.assertEqual(json.dumps(rear_view.run(), indent=1) + '\n', (HERE / 'results.json').read_text())

    def test_recorded_outcomes(self):
        r = json.loads((HERE / 'results.json').read_text())
        self.assertEqual(r['as_built']['image']['outside'], 0.0)
        a = r['aimed']
        self.assertEqual(a['image']['car'], 0.0)
        self.assertGreater(a['image']['sky'], .1)
        self.assertGreaterEqual(a['head_clearance']['case_to_body_m'], .01)
        self.assertTrue(a['garage_wall']['beyond_near'])
        self.assertEqual(a['garage_wall']['image_share'], 1.0)
        self.assertLess(a['uv_error_px'], .25)
        self.assertGreater(a['seat']['21:9']['0'], .9)
        self.assertEqual(a['seat']['16:9']['10'], 1.0)


class Installer(unittest.TestCase):
    def scratch(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        for rel in install.EDITS:
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(install.ROOT / rel, d / rel)
        return d

    def run_install(self, root, *extra):
        return subprocess.run([sys.executable, '-B', str(HERE / 'install.py'), '--root', str(root), *extra],
                              capture_output=True, text=True)

    def test_dry_run_writes_nothing(self):
        d = self.scratch()
        before = {rel: (d / rel).read_bytes() for rel in install.EDITS}
        p = self.run_install(d)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(before, {rel: (d / rel).read_bytes() for rel in install.EDITS})

    def test_apply_once(self):
        d = self.scratch()
        self.assertEqual(self.run_install(d, '--apply').returncode, 0)
        text = (d / install.TARGET).read_text()
        self.assertIn('internal void ConfigureLens', text)
        self.assertEqual(text.count('else if (Crossover)'), 1)
        for name in install.COPIES:
            self.assertTrue((d / install.CABIN / name).exists())
        again = self.run_install(d, '--apply')
        self.assertNotEqual(again.returncode, 0)

    def test_crlf_refused(self):
        d = self.scratch()
        p = d / install.TARGET
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        self.assertNotEqual(self.run_install(d).returncode, 0)


if __name__ == '__main__':
    unittest.main()
