"""python3 -I -m unittest discover -s unity/Tools/WheelClearance/Wells -p 'test_*.py'"""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import apply_wells as aw  # noqa: E402
import wells  # noqa: E402


class Recipe(unittest.TestCase):
    def test_reverse_anchors_match_the_installed_source(self):
        self.assertEqual(aw.apply(REPO, check=True, reverse=True), [e[1] for e in aw.EDITS])

    def test_round_trip_and_second_application(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            paths = {e[0] for e in aw.EDITS}
            for path in paths:
                (tmp / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / path, tmp / path)
            with self.assertRaises(SystemExit):
                aw.apply(tmp)
            aw.apply(tmp, reverse=True)
            with self.assertRaises(SystemExit):
                aw.apply(tmp, reverse=True)
            aw.apply(tmp)
            for path in paths:
                self.assertEqual((REPO / path).read_bytes(), (tmp / path).read_bytes())

    def test_zero_context_diff_is_current(self):
        patch = (HERE / 'wells.diff').read_text(encoding='utf8')
        self.assertEqual(patch, aw.diff(REPO, fitted=True))
        self.assertTrue(patch)
        self.assertTrue(all(line == line.rstrip() for line in patch.splitlines()))

    def test_outer_silhouette_lines_are_untouched(self):
        # The lip, fender roll and side panels keep CUTOUT and lowerX.
        for _, _, old, new in aw.EDITS:
            for line in new.splitlines():
                self.assertNotIn('paint.', line)
        self.assertIn('lip+side*.008', aw.EDITS[1][3])


class Measured(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads((HERE / 'wells.json').read_text(encoding='utf8'))

    def test_baseline_includes_undertray_in_steering_limit(self):
        original = self.r['before']
        self.assertEqual(self.r['original_pack_sha256'], wells.BASELINE_SHA)
        self.assertEqual(original['drawn_lock_clear_deg'], {'0.0': 10.9, '5.8': 12.5})
        self.assertTrue(all(v['samples'] > 0 for v in original['rest_overlap'].values()))
        self.assertLess(original['production_worst_gap_mm'], -50)

    def test_report_identifies_the_installed_pack(self):
        packed = (REPO / wells.PACK).read_bytes()
        digest = hashlib.sha256(packed).hexdigest()
        report = json.loads((HERE.parent / 'results.json').read_text(encoding='utf8'))
        self.assertEqual(self.r['installed_pack_sha256'], digest)
        self.assertEqual(report['pack_sha256'], digest)
        self.assertEqual(self.r['after']['drawn_lock_clear_deg'], report['drawn_lock_clear_deg'])

    def test_after_clears_rest_grid_and_lock(self):
        a = self.r['after']
        self.assertTrue(all(v['samples'] == 0 for v in a['rest_overlap'].values()))
        self.assertEqual(a['grid_overlapping_poses'], 0)
        self.assertGreaterEqual(a['grid_worst_gap_cm'], 0)
        self.assertGreaterEqual(min(a['drawn_lock_clear_deg'].values()), 43.5)
        self.assertGreaterEqual(a['production_worst_gap_mm'], -.5)

    def test_only_trim_changes(self):
        trims = {'body/trim', 'doorL/trim', 'doorR/trim'}
        self.assertEqual(set(self.r['batches']), trims)
        self.assertEqual(set(self.r['changed_batches']), trims)
        door_area = {k: v for k, v in self.r['doors_json_changes'].items() if '/door' in k and k.startswith('area')}
        self.assertEqual(door_area, {})


if __name__ == '__main__':
    unittest.main()
