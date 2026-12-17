"""Fast checks for the hill photo stops (no ray casting; run hillstops.py --check for that)."""
import csv
import math
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

UNITY = HERE.parents[2]
STOPS = UNITY / 'Assets/PragueDrive/Resources/Smichov/PhotoStops.csv'
WALK_CS = UNITY / 'Assets/PragueDrive/Photo/PhotoWalk.cs'


def rows(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class HillStops(unittest.TestCase):
    def setUp(self):
        self.views = rows(HERE / 'views.csv')
        self.guide = rows(HERE / 'guide.csv')
        self.reach = rows(HERE / 'reach.csv')
        self.existing = rows(STOPS)

    def test_count_and_ids(self):
        import hillstops
        self.assertTrue(3 <= len(self.views) <= 4)
        self.assertEqual([v['id'] for v in self.views], [v['id'] for v in hillstops.VIEWS])
        self.assertEqual({r['id'] for r in self.reach}, {v['id'] for v in self.views})

    def test_existing_marks_untouched(self):
        # Saved progress is a bit per index; new stops must not reuse 0-7 or a title.
        old_idx = {int(r['index']) for r in self.existing}
        old_titles = {r['title'] for r in self.existing}
        for g in self.guide:
            self.assertNotIn(int(g['index']), old_idx)
            self.assertNotIn(g['title'], old_titles)
        self.assertEqual(sorted(int(g['index']) for g in self.guide), list(range(8, 8 + len(self.guide))))
        self.assertLess(max(int(g['index']) for g in self.guide), 31, 'bit must fit the int album mask')

    def test_guide_matches_game_validation(self):
        # Mirrors PhotoWalk.Stop's constructor checks.
        src = WALK_CS.read_text(encoding='utf-8')
        self.assertIn('Radius >= .5f && Radius <= 3', src)
        for g in self.guide:
            self.assertLessEqual(len(g['title']), 24)
            self.assertIn(g['light'], ('afternoon', 'blue_hour', 'night'))
            self.assertTrue(.5 <= float(g['radius']) <= 3, g)
            self.assertTrue(18 <= float(g['focal']) <= 135, g)
            self.assertTrue(0 < float(g['tolerance']) < 30, g)
            eye = [float(g[k]) for k in 'xyz']
            sub = [float(g[k]) for k in ('tx', 'ty', 'tz')]
            self.assertTrue(1 < math.dist(eye, sub) < 5000)

    def test_hill_locations(self):
        for v in self.views:
            self.assertIn(v['district'], ('Na Konvářce', 'Pod Děvínem'))
            self.assertLess(float(v['eye_z']), -1840)
            self.assertIn(v['surface'], ('sidewalk', 'grass', 'gravel'))
            self.assertLessEqual(abs(float(v['pitch_deg'])), 82)

    def test_reach_from_legal_parking(self):
        import re as _re
        places = set(_re.findall(r'new ParkingPlace\("([a-z0-9-]+)"',
                                 (UNITY / 'Assets/PragueDrive/Parking/ParkingPlaces.cs').read_text(encoding='utf-8')))
        for r in self.reach:
            self.assertIn(r['place'], places)
            self.assertLessEqual(float(r['walk_m']), 450)

    def test_planner_copy_matches_photowalk(self):
        # The footing, planner and follower in Reach/Program.cs are a copy of Checks/PhotoWalk.
        def section(text):
            a = text.index('    // ---- Footing')
            b = text.index('    // ---- Views')
            return text[a:b]
        ours = (HERE / 'Reach/Program.cs').read_text(encoding='utf-8')
        theirs = (UNITY / 'Checks/PhotoWalk/Program.cs').read_text(encoding='utf-8')
        self.assertEqual(section(ours), section(theirs))
        self.assertRegex(ours, re.escape('const float MaxWalk = 450;'))


if __name__ == '__main__':
    unittest.main()
