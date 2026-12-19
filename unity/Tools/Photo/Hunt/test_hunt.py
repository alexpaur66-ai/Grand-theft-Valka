"""Cheap checks on the hunt table. The full visibility search is hunt.py --check."""
import csv
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / 'PhotoWalk'))
import photowalk as pw  # noqa: E402
import hunt  # noqa: E402
from spots import SPOTS  # noqa: E402

REPO = HERE.parents[3]


class HuntTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(csv.DictReader(hunt.CSV.read_text(encoding='utf-8').splitlines()))

    def test_twenty_unique_rows_in_spec_order(self):
        self.assertEqual(len(SPOTS), 20)
        self.assertEqual([r['id'] for r in self.rows], [s['id'] for s in SPOTS])
        self.assertEqual(len({s['title'] for s in SPOTS}), 20)

    def test_status_is_seen_or_estimated_and_every_row_names_a_source(self):
        for s in SPOTS:
            self.assertIn(s['status'], ('seen', 'estimated'), s['id'])
            self.assertGreater(len(s['source']), 20, s['id'])
            self.assertGreater(len(s['evidence']), 20, s['id'])
            self.assertTrue(s['batches'] and s['box'], s['id'])

    def test_cited_repository_paths_exist(self):
        for s in SPOTS:
            for path in re.findall(r'unity/[\w./-]+\.(?:md|json|csv|py)', s['evidence']):
                self.assertTrue((REPO / path).exists(), f"{s['id']}: {path}")

    def test_every_detail_is_visible_and_the_eye_is_walkable(self):
        ground = pw.Ground()
        for r in self.rows:
            self.assertGreaterEqual(float(r['visible_fraction']), hunt.MIN_VISIBLE, r['id'])
            eye = (float(r['eye_x']), float(r['eye_y']), float(r['eye_z']))
            w = pw.walkable(ground, eye[0], eye[2])
            self.assertIsNotNone(w, f"{r['id']}: eye is not on walkable ground")
            self.assertAlmostEqual(w[0] + pw.EYE_HEIGHT, eye[1], delta=.002, msg=r['id'])
            self.assertLessEqual(float(r['min_m']), float(r['distance_m']), r['id'])
            self.assertGreaterEqual(float(r['max_m']), float(r['distance_m']), r['id'])

    def test_generated_source_matches_the_table(self):
        self.assertEqual(hunt.CS.read_text(encoding='utf-8'), hunt.source_text(self.rows))
        self.assertEqual(hunt.CSV.read_text(encoding='utf-8'), hunt.table(self.rows))


if __name__ == '__main__':
    unittest.main()
