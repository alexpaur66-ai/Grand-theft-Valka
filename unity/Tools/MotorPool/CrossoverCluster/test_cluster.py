"""Offline checks for the crossover cluster study.

    python3 -B -m unittest discover -s unity/Tools/MotorPool/CrossoverCluster -p 'test_*.py'
"""
import json
from pathlib import Path
import re
import shutil
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_cluster  # noqa: E402
import cluster  # noqa: E402


class ClusterStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stored = json.loads((HERE / 'results.json').read_text(encoding='utf8'))
        cls.fresh = cluster.measure()

    def test_results_are_current(self):
        self.assertEqual(self.stored, self.fresh)

    def test_archived_diff_is_zero_context(self):
        apply_cluster.check_archive()
        diff = (HERE / 'cluster.diff').read_text(encoding='utf8')
        hunks = re.findall(r'^@@ -\d+(?:,(\d+))? \+\d+(?:,\d+)? @@', diff, re.M)
        self.assertTrue(hunks)
        for line in diff.splitlines():
            self.assertFalse(line.startswith(' '), 'context line in stored patch')
            if line.startswith('+') and not line.startswith('+++'):
                self.assertEqual(line, line.rstrip(), 'trailing whitespace')

    @unittest.skipUnless(shutil.which('git'), 'Git is needed only to regenerate the historical diff')
    def test_git_reproduces_archived_diff(self):
        self.assertEqual((HERE / 'cluster.diff').read_text(encoding='utf8'), apply_cluster.zero_context_diff())

    def test_dial_and_runtime_agree_on_full_scale(self):
        generator = int(re.search(r'SPEED_LIMIT = (\d+)',
                                  (apply_cluster.REPO / apply_cluster.COCKPIT).read_text()).group(1))
        runtime = float(re.search(r'CrossoverSpeedLimit = ([\d.]+)f',
                                  (apply_cluster.REPO / apply_cluster.READINGS).read_text()).group(1))
        self.assertEqual(generator, runtime)
        self.assertEqual(self.fresh['after']['scale']['full_scale_kph'], generator)
        # The crossover's top speed must stay on the scale.
        self.assertLess(self.fresh['drive_model']['forward_cap_kph'], generator)
        self.assertEqual(self.fresh['after']['scale']['needle_degrees']['131'], -132)

    def test_telltales_stay_readable(self):
        after = self.fresh['after']
        self.assertTrue(after['telltales_mounted'])
        self.assertFalse(self.fresh['before']['telltales_mounted'])
        vis = after['visibility']
        self.assertEqual(vis['rim_blocked_pairs'], 0)
        self.assertEqual(vis['lit_vertex_rim_blocked_pairs'], {})
        self.assertEqual(vis['lit_vertices_blocked_by_fixed_trim'], {})
        self.assertEqual(vis['blocked_by_fixed_trim_or_idle_needles'], [])
        self.assertEqual(vis['blocked_by_wet_screen'], [])
        for name, lamp in after['telltales'].items():
            with self.subTest(lamp=name):
                self.assertEqual(lamp['needle_sweep_overlap_mm2'], 0)
                self.assertGreaterEqual(lamp['min_gap_to_face_behind_mm'], .5)
                self.assertGreaterEqual(lamp['clearance_to_dial_markings_mm'], .65)
                self.assertLess(lamp['max_radius_mm'], 47.9)

    def test_unit_labels_clear_the_needle(self):
        for name, mark in self.fresh['after']['units'].items():
            with self.subTest(label=name):
                self.assertGreater(mark['triangles'], 10)
                self.assertEqual(mark['needle_overlap_mm2'], 0)

    def test_gt_mirror_uses_its_own_cabin(self):
        assets = apply_cluster.REPO / 'unity/Assets/PragueDrive'
        game = (assets / 'Runtime/PragueGame.cs').read_text()
        self.assertIn('vltava?.UpdateMirror(lens, capture && !Car.IsCrossover)', game)
        self.assertIn('crossover?.UpdateMirror(lens, capture && Car.IsCrossover)', game)
        gt = cluster.pc.read_pack(assets / 'Resources/Car/Vltava.bytes')
        cross = cluster.pc.read_pack(assets / 'Resources/Car/Crossover.bytes')
        self.assertFalse({b['part'] for b in gt} & {'clusterScale', *cluster.LAMPS, *cluster.GEARS})
        self.assertFalse(any(b['part'] == 'rearGlass' for b in cross))

    def test_only_the_instruments_change(self):
        pack = self.fresh['pack']
        self.assertEqual(pack['changed'], ['cabin/bulb', 'cabin/ebonite'])
        self.assertEqual(pack['removed'], [])
        self.assertLessEqual(pack['new_cabin_vertices_max_radius_from_a_dial_mm'], 58)
        self.assertEqual(set(pack['added']), {f'{part}/bulb' for part in
                         ('clusterScale', *cluster.LAMPS, *cluster.GEARS)})


if __name__ == '__main__':
    unittest.main()
