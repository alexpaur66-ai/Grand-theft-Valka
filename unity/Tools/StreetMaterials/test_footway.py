"""Offline tests for the street material study. No network, no Unity."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import footway  # noqa: E402
import study    # noqa: E402  (MaterialStudy, put on the path by footway)


class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.albedo, cls.height = footway.footway()
        cls.results = json.loads(footway.RESULTS.read_text(encoding='utf-8'))

    def test_deterministic(self):
        a, h = footway.footway()
        self.assertTrue(np.array_equal(a, self.albedo) and np.array_equal(h, self.height))
        c = self.results['candidate_footway']
        self.assertEqual(c['albedo_sha256'], footway.sha(a))
        self.assertEqual(c['height_sha256'], footway.sha(h))

    def test_seed_changes_tile(self):
        a, _ = footway.footway(footway.SEED + 1)
        self.assertFalse(np.array_equal(a, self.albedo))

    def test_seamless(self):
        # The wrap edge sits among the interior neighbour pairs (ratio near 1).
        self.assertLess(study.seam(self.albedo.astype(float))[0], 1.3)
        self.assertLess(study.seam(self.height.astype(float))[0], 1.3)

    def test_period_fades_like_asphalt_not_worse_than_mosaic(self):
        c = self.results['candidate_footway']['visible_period']
        m = self.results['existing_Mosaic']['visible_period']
        self.assertLessEqual(c['share_0_5m'], m['share_0_5m'])
        self.assertLessEqual(c['share_1m'], m['share_1m'])

    def test_no_motif_repeat_inside_tile(self):
        self.assertLess(self.results['candidate_footway']['close_repeat_0_25m_to_half_tile'], .1)

    def test_height_not_a_copy_of_albedo(self):
        self.assertLess(abs(self.results['candidate_footway']['height']['albedo_correlation']), .7)

    def test_normals_unbiased_and_gentle(self):
        n = self.results['candidate_footway']['height']['normals_at_shader_relief']
        self.assertLess(n['mean_tilt_deg'], .01)
        self.assertLess(n['p99_tilt_deg'], 3.0)    # existing Asphalt: 2.21

    def test_mips_fade_monotonically(self):
        kept = [m['contrast_kept'] for m in self.results['candidate_footway']['mips']]
        self.assertEqual(kept, sorted(kept, reverse=True))
        self.assertEqual(len(kept), 5)

    def test_cheaper_than_mosaic(self):
        b = self.results['memory_bytes_full_mip_chain']
        self.assertLess(b['candidate_512_RGBA32'], b['Mosaic_680_RGBA32_as_imported'])

    def test_target_evidence(self):
        rows = (HERE / 'osm-target.csv').read_text(encoding='utf-8').splitlines()[1:]
        footways = [r.split(',') for r in rows if ',footway,' in r]
        self.assertGreaterEqual(sum(r[8] == 'asphalt' for r in footways), 4)
        self.assertEqual(sum(r[9] == 'bad' for r in footways), 2)

    def test_results_current(self):
        self.assertEqual(footway.main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
