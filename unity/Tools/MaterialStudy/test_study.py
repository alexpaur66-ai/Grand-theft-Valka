"""Offline tests for the material study. No network, no Unity."""
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study  # noqa: E402


def texture_relief(n, dpdx, dpdy, dhdx, dhdy):
    """numpy copy of TextureRelief() in PragueSurface.shader, for one pixel."""
    n, dpdx, dpdy = map(np.asarray, (n, dpdx, dpdy))
    r, s = np.cross(dpdy, n), np.cross(n, dpdx)
    det = float(np.dot(dpdx, r))
    slope = (dhdx * r + dhdy * s) * math.copysign(1, det) / max(abs(det), 1e-6)
    out = n - slope / math.sqrt(1 + 9 * float(np.dot(slope, slope)))
    return out / np.linalg.norm(out)


class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.albedo, cls.height = study.plaster(study.SEED, 256)

    def test_deterministic(self):
        a, h = study.plaster(study.SEED, 256)
        self.assertTrue(np.array_equal(a, self.albedo))
        self.assertTrue(np.array_equal(h, self.height))
        b, _ = study.plaster(study.SEED + 1, 256)
        self.assertFalse(np.array_equal(a, b))

    def test_formats(self):
        self.assertEqual(self.albedo.dtype, np.uint8)
        self.assertEqual(self.height.dtype, np.uint8)
        self.assertEqual(self.height.min(), 0)
        self.assertEqual(self.height.max(), 255)
        # Limewash stays light; FacadeLime clips at 98 too.
        self.assertGreaterEqual(int(self.albedo.min()), 98)
        self.assertGreater(float(self.albedo.mean()), 215)

    def test_tiles_without_seam(self):
        for channel in (self.albedo, self.height):
            ratio, rank = study.seam(channel)
            self.assertGreater(rank, .05, 'wrap edge stands out from interior pairs')

    def test_octaves_do_not_draw_a_grid(self):
        # Mean |row difference| should not peak on the lattice rows.
        rng = np.random.default_rng(3)
        f = study.fbm(rng, 256, 8, 4)
        rows = np.abs(np.diff(f, axis=0)).mean(axis=1)
        self.assertLess(rows.max() / np.median(rows), 3)


class Measures(unittest.TestCase):
    def test_seam_detects_a_seam(self):
        rng = np.random.default_rng(1)
        smooth = study.value_noise(rng, 128, 8)
        ramp = np.tile(np.linspace(0, 1, 128), (128, 1))
        ratio, rank = study.seam(ramp * 50)
        self.assertGreater(ratio, 50)
        self.assertEqual(rank, 0)
        ratio, rank = study.seam(smooth)
        self.assertGreater(rank, .05)

    def test_close_repeat_sees_a_repeated_motif(self):
        rng = np.random.default_rng(2)
        motif = rng.standard_normal((64, 64))
        repeated = np.tile(motif, (4, 4))          # repeats every 1 m in a 4 m tile
        noise = rng.standard_normal((256, 256))
        self.assertGreater(study.close_repeat(repeated), .9)
        self.assertLess(study.close_repeat(noise), .1)

    def test_distant_contrast(self):
        flat = np.full((256, 256), 200.0)
        self.assertEqual(study.distant_contrast(flat), 0)
        half = flat.copy()
        half[:, :128] = 180
        self.assertGreater(study.distant_contrast(half), .04)

    def test_lowfreq_share(self):
        x = np.arange(256) / 256
        coarse = np.tile(np.sin(2 * math.pi * 2 * x), (256, 1))     # 2 m wavelength
        fine = np.tile(np.sin(2 * math.pi * 64 * x), (256, 1))      # 6 cm
        self.assertAlmostEqual(study.lowfreq_share(coarse), 1, places=6)
        self.assertAlmostEqual(study.lowfreq_share(fine), 0, places=6)

    def test_mip_bytes(self):
        self.assertEqual(study.mip_bytes(4, 4), (16 + 4 + 1) * 4)
        self.assertEqual(study.mip_bytes(1024, 3), sum(3 * (1024 >> k) ** 2 for k in range(11)))

    def test_mip_contrast_falls_for_noise(self):
        rng = np.random.default_rng(4)
        c = study.mip_contrast(rng.standard_normal((64, 64)))
        self.assertEqual(c[0], 1)
        self.assertTrue(all(a >= b for a, b in zip(c, c[1:])))


class Normals(unittest.TestCase):
    def ramp(self):
        # Height rising to the right (+U) and to the top of the image (+V).
        n = 64
        rows, cols = np.indices((n, n))
        return cols, (n - 1 - rows)

    def test_flat_is_straight_out(self):
        n = study.normals(np.full((32, 32), 128, np.uint8))
        self.assertTrue(np.allclose(n[..., 2], 1))

    def test_bump_flanks_face_outward(self):
        # A single raised bump: the right flank faces +X, the top flank +Y (+V).
        n = 64
        rows, cols = np.indices((n, n))
        bump = np.exp(-((cols - 32) ** 2 + (rows - 32) ** 2) / 60.0)
        h = np.round(bump * 255).astype(np.uint8)
        nm = study.normals(h, metres=.25)
        self.assertGreater(nm[32, 38, 0], .05)   # right of the peak
        self.assertLess(nm[32, 26, 0], -.05)     # left
        self.assertGreater(nm[26, 32, 1], .05)   # above (smaller row = +V)
        self.assertLess(nm[38, 32, 1], -.05)

    def test_matches_shader_texture_relief(self):
        # On a wall facing +Z with +U to world +X and +V to world +Y, the
        # shader's screen-space relief and our tangent normals agree in sign.
        for dhdx, dhdy in ((.02, 0), (0, .02), (-.01, .015)):
            shader = texture_relief((0, 0, 1), (1, 0, 0), (0, 1, 0), dhdx, dhdy)
            ours = np.array([-dhdx, -dhdy, 1.0])
            ours /= np.linalg.norm(ours)
            self.assertGreater(float(np.dot(shader, ours)), .99999)

    def test_normals_wrap(self):
        _, h = study.plaster(study.SEED, 256)
        n = study.normals(h)
        self.assertGreater(study.seam(n[..., 0])[1], .05)
        self.assertGreater(study.seam(n[..., 1])[1], .05)


class Results(unittest.TestCase):
    def test_results_current(self):
        self.assertTrue(study.RESULTS.is_file())
        self.assertEqual(study.main(['--check']), 0)

    def test_results_match_the_readme(self):
        r = json.loads(study.RESULTS.read_text())
        readme = (study.HERE / 'README.md').read_text()
        old, new = r['existing_FacadeLime'], r['candidate_plaster']
        for value in (old['distant_share_0_5m'], new['distant_share_0_5m'],
                      old['std_luminance'], new['std_luminance']):
            self.assertIn(str(value), readme)

    def test_repos_table(self):
        import csv
        with open(study.HERE / 'repos.csv', newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 3)
        for row in rows:
            self.assertRegex(row['pinned_commit'], r'^[0-9a-f]{40}$')
            self.assertTrue(row['url'].startswith('https://github.com/'))
            self.assertIn(row['decision'], {'hold', 'reference', 'exclude'})


if __name__ == '__main__':
    unittest.main()
