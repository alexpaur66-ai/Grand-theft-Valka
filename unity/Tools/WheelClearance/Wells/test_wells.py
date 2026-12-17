"""python3 -I -m unittest discover -s unity/Tools/WheelClearance/Wells -p 'test_*.py'"""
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


class Recipe(unittest.TestCase):
    def test_anchors_match_the_current_source_once(self):
        self.assertEqual(aw.apply(REPO, check=True), [e[1] for e in aw.EDITS])

    def test_second_application_is_refused(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            for path in {e[0] for e in aw.EDITS}:
                (tmp / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / path, tmp / path)
            aw.apply(tmp)
            with self.assertRaises(SystemExit):
                aw.apply(tmp)
        finally:
            shutil.rmtree(tmp)

    def test_diff_file_is_current(self):
        self.assertEqual((HERE / 'wells.diff').read_text(encoding='utf8'), aw.diff(REPO))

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

    def test_before_matches_report(self):
        res = json.loads((HERE.parent / 'results.json').read_text(encoding='utf8'))
        for n, v in res['rest_overlap'].items():
            self.assertEqual(self.r['before']['rest_overlap'][n]['depth_cm'], v['depth_cm'])
        self.assertEqual(self.r['before']['drawn_lock_clear_deg'], res['corrections']['drawn_lock_clear_today_deg'])

    def test_after_clears_rest_grid_and_lock(self):
        a = self.r['after']
        self.assertTrue(all(v['samples'] == 0 for v in a['rest_overlap'].values()))
        self.assertEqual(a['grid_overlapping_poses'], 0)
        self.assertGreaterEqual(a['grid_worst_gap_cm'], 0)
        self.assertGreaterEqual(min(a['drawn_lock_clear_deg'].values()), 43.5)
        self.assertGreaterEqual(a['production_worst_gap_cm'], -0.05)

    def test_only_trim_changes(self):
        self.assertEqual(set(self.r['batches']), {'body/trim', 'doorL/trim', 'doorR/trim'})
        door_area = {k: v for k, v in self.r['doors_json_changes'].items() if '/door' in k and k.startswith('area')}
        self.assertEqual(door_area, {})


if __name__ == '__main__':
    unittest.main()
