"""Tests for the saloon finish. The source-dependent tests need the pinned Cabin
and Coachwork folders (beside this one after integration, or GTV_SALOON_SRC)."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import finish as fn  # noqa: E402

HAVE = fn.source_root() is not None


class Atlas(unittest.TestCase):
    def test_size_and_neutral(self):
        img = fn.atlas()
        self.assertEqual(img.shape, (fn.H, fn.W, 3))
        self.assertTrue((img[:fn.TILE, :fn.TILE] == 255).all())

    def test_tiles_repeat_with_period(self):
        img = fn.atlas().astype(int)
        for k in range(len(fn.TILES)):
            r, c = divmod(k, fn.COLS)
            t = img[r*fn.TILE:(r+1)*fn.TILE, c*fn.TILE:(c+1)*fn.TILE]
            self.assertTrue((t == np.roll(t, fn.PERIOD, 0)).all())
            self.assertTrue((t == np.roll(t, fn.PERIOD, 1)).all())

    def test_deterministic(self):
        self.assertTrue((fn.atlas() == fn.atlas()).all())

    def test_low_mips_do_not_bleed(self):
        import measure
        for row in measure.bleed():
            if row['texel_footprint'] <= 2*fn.GUTTER:
                self.assertLess(row['max_abs_linear'], 1e-6, row)


class UV(unittest.TestCase):
    def tri(self, size):
        return dict(name='t', positions=np.array([[0, 0, 0], [size, 0, 0], [0, size, 0]], '<f4'),
                    normals=np.tile([0, 0, 1.], (3, 1)).astype('<f4'),
                    colors=np.array([[90, 70, 54, 255]]*3, 'u1'), indices=np.array([[0, 1, 2]]))

    def test_large_triangle_is_split_and_keeps_area(self):
        import measure
        b = self.tri(1.0)
        out, s = fn.finish(b)
        self.assertGreater(s['splits'], 0)
        self.assertAlmostEqual(measure.area(out), .5, places=6)

    def test_uvs_stay_inside_tile_with_gutter(self):
        out, _ = fn.finish(self.tri(.6))
        px = out['uvs'].astype(float)*[fn.W, fn.H]
        k = fn.TILES.index('weave')
        r, c = divmod(k, fn.COLS)
        x = px[:, 0]-c*fn.TILE
        y = (fn.H-px[:, 1])-r*fn.TILE
        self.assertTrue((x >= fn.GUTTER-1e-3).all() and (x <= fn.TILE-fn.GUTTER+1e-3).all())
        self.assertTrue((y >= fn.GUTTER-1e-3).all() and (y <= fn.TILE-fn.GUTTER+1e-3).all())

    def test_neutral_uv_is_white(self):
        u, v = fn.NEUTRAL_UV[0]
        img = fn.atlas()
        self.assertEqual(img[int((1-v)*fn.H), int(u*fn.W)].tolist(), [255, 255, 255])


@unittest.skipUnless(HAVE, 'pinned Cabin/Coachwork sources not present (set GTV_SALOON_SRC)')
class Pinned(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import measure
        cls.res = measure.results()

    def test_cabin_source_is_pinned_build(self):
        self.assertTrue(self.res['cabin_source_matches_pin'])

    def test_passed_through_batches_identical(self):
        self.assertTrue(all(self.res['passed_through_identical'].values()))
        self.assertEqual(set(self.res['passed_through_identical']), fn.SKIP)

    def test_geometry_unchanged(self):
        for name, g in self.res['geometry'].items():
            self.assertLess(g['area_rel_change'], 1e-6, name)
            self.assertLess(g['bounds_max_shift_m'], 1e-6, name)

    def test_mean_colour_kept(self):
        for name, v in self.res['mean_colour_max_rel_change'].items():
            self.assertLess(v, .02, name)

    def test_no_clipping_and_paints(self):
        self.assertEqual(self.res['stats']['Trim']['clipped_vertices'], 0)
        self.assertTrue(self.res['wheels_same_for_both_paints'])
        self.assertTrue(self.res['paint_batches_untouched'])

    def test_vertex_limit(self):
        cb, _ = fn.load_sources()
        out, _ = fn.finish_cabin(cb.batches())
        self.assertTrue(all(len(b['positions']) <= 65535 for b in out))

    def test_results_current(self):
        import measure
        text = json.dumps(self.res, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else int(o))+'\n'
        self.assertEqual(text, (HERE/'results.json').read_text())

    def test_installer_on_scratch_copy(self):
        root = fn.source_root()/'unity'
        with tempfile.TemporaryDirectory() as d:
            u = Path(d)/'unity'
            for sub in ('Tools/PlayerSaloon/Cabin', 'Tools/PlayerSaloon/Coachwork'):
                shutil.copytree(root/sub, u/sub)
            run = lambda *a: subprocess.run([sys.executable, '-B', str(HERE/'install.py'), '--root', str(u), *a],  # noqa: E731
                                            capture_output=True, text=True)
            self.assertEqual(run().returncode, 0)
            self.assertFalse((u/'Assets').exists())
            self.assertEqual(run('--apply').returncode, 0)
            self.assertTrue((u/'Assets/PragueDrive/Resources/PlayerSaloon/Finish.png').is_file())
            self.assertNotEqual(run('--apply').returncode, 0)


if __name__ == '__main__':
    unittest.main()
