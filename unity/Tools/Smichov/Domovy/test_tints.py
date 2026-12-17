"""Checks for the per-window Domovy glass tints (tasks 134–136).

    python3 -I -B -m unittest discover -s unity/Tools/Smichov/Domovy -p 'test_tints.py' -v

Most tests compare the freshly generated layer with the committed
Domovy.bytes. Those hold before and after the rebake, because they ignore
only the colours of the tinted openings.
"""
from collections import Counter, defaultdict
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import domovy  # noqa: E402
import tints  # noqa: E402

EVENING = HERE.parents[1] / 'EveningRooms'
STREET_FACING_ID = '35184402714333'   # buildings.json id of the complex, as EveningRooms reports it


class Tints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches, cls.layer = domovy.generate()
        cls.openings = cls.layer.openings
        cls.glazing = next(b for b in cls.batches if b['texture'] == 'Smichov/FacadeBays')
        cls.pairs = tints.neighbours(cls.openings)

    def test_every_window_counted_once(self):
        kinds = Counter(o.kind for o in self.openings)
        report = self.layer.report
        self.assertEqual(kinds['sash'], report['punched windows'])
        self.assertEqual(kinds['attic'], report['attic windows'])
        self.assertEqual(kinds['ribbon'], report['ribbon panes'])
        spans = sorted((o.start, o.end) for o in self.openings)
        for (a0, a1), (b0, _) in zip(spans, spans[1:]):
            self.assertLessEqual(a1, b0)
        self.assertTrue(all(o.end-o.start == 4 for o in self.openings))

    def test_one_neutral_tint_per_opening(self):
        c = self.glazing['colors'].astype(int)
        for o in self.openings:
            self.assertTrue(tints.LOW <= o.tint <= tints.HIGH)
            expected = tints.colour(o.tint)
            for v in range(o.start, o.end):
                self.assertEqual(tuple(c[v]), expected)
        self.assertEqual(len({o.tint for o in self.openings}), 32)

    def test_neighbours_differ_beside_and_above(self):
        self.assertGreater(len(self.pairs), 2000)
        beside = above = 0
        for a, b in self.pairs:
            self.assertGreaterEqual(abs(self.openings[a].tint-self.openings[b].tint), tints.GAP)
            dy = abs(self.openings[a].centre[1]-self.openings[b].centre[1])
            beside += dy < tints.ROW
            above += dy >= tints.ROW
        self.assertGreater(beside, 500)
        self.assertGreater(above, 500)

    def test_everything_else_matches_the_committed_pack(self):
        committed = domovy.read_pack(domovy.PACK)
        self.assertEqual([b['name'] for b in committed], [b['name'] for b in self.batches])
        tinted = np.zeros(len(self.glazing['colors']), bool)
        for o in self.openings:
            tinted[o.start:o.end] = True
        for old, new in zip(committed, self.batches):
            for key in new:
                if key == 'colors' and new is self.glazing:
                    np.testing.assert_array_equal(old['colors'][~tinted], new['colors'][~tinted])
                    self.assertTrue(set(map(tuple, old['colors'][tinted].tolist())) <=
                                    {(255, 255, 255, 255)} | {tints.colour(t) for t in range(224, 256)})
                elif isinstance(new[key], np.ndarray):
                    np.testing.assert_array_equal(old[key], new[key], f"{new['name']} {key}")
                else:
                    self.assertEqual(old[key], new[key], f"{new['name']} {key}")

    def test_doors_and_stairs_keep_their_glass(self):
        c = self.glazing['colors'].astype(int)
        tinted = np.zeros(len(c), bool)
        for o in self.openings:
            tinted[o.start:o.end] = True
        rest = {tuple(v) for v in c[~tinted]}
        self.assertTrue(rest)
        self.assertTrue(rest <= {(255, 255, 255, 255), (*domovy.rgb('c4d0dc'), 255)}, rest)

    def test_no_daylight_pattern(self):
        """No storey or column reads as a band, and values do not trend along a wall."""
        rows, cols = defaultdict(list), defaultdict(list)
        for o in self.openings:
            plane = tints.plane_key(o)
            rows[plane, round(o.centre[1]/tints.ROW)].append((tints.along(o), o.tint))
            cols[plane, round(tints.along(o)/tints.COLUMN)].append((o.centre[1], o.tint))
        trends = []
        # A storey holds up to about 30 windows, a column at most seven.
        for groups, least in ((rows, 8), (cols, 5)):
            long = [sorted(g) for g in groups.values() if len(g) >= least]
            self.assertTrue(long)
            for g in long:
                t = np.array([v for _, v in g], float)
                # Uniform 224..255 has mean 239.5 and sd 9.23: allow 3.5 standard errors.
                self.assertLess(abs(t.mean()-239.5), 3.5*9.23/np.sqrt(len(t)), t)
                if least == 8:
                    self.assertGreater(t.std(), 4)
                    # A gradient along a storey shows as a long run in one direction.
                    steps = np.sign(np.diff(t))
                    run = longest = 1
                    for a, b in zip(steps, steps[1:]):
                        run = run+1 if a == b else 1
                        longest = max(longest, run)
                    self.assertLessEqual(longest, 5, t)
                    trends.append(np.corrcoef(np.arange(len(t)), t)[0, 1])
                else:
                    self.assertGreaterEqual(len(set(t)), 3)
        # Storeys do not share a direction: the mean trend is near zero.
        self.assertLess(abs(np.mean(trends)), 3/np.sqrt(len(trends))*.35, np.mean(trends))
        t = np.array([o.tint for o in self.openings], float)
        counts = np.bincount(t.astype(int)-224, minlength=32)
        self.assertLess(counts.max(), 3*counts.mean())

    def test_brightness_shift_matches_the_house_windows(self):
        stats = tints.stats(self.openings, self.pairs)
        # buildings.py draws house tints uniformly from 224..255: mean sRGB factor 239.5/255.
        self.assertAlmostEqual(stats['mean_srgb_factor'], 239.5/255, delta=.01)
        self.assertEqual(stats['same_tint_neighbours'], 0)

    def test_deterministic_and_independent_of_the_layout_seed(self):
        again, layer = domovy.generate()
        self.assertEqual([o.tint for o in layer.openings], [o.tint for o in self.openings])
        glazing = next(b for b in again if b['texture'] == 'Smichov/FacadeBays')
        np.testing.assert_array_equal(glazing['colors'], self.glazing['colors'])

    def test_table_is_current(self):
        self.assertEqual(tints.TABLE.read_text(encoding='utf-8'), tints.table(self.openings))

    def test_evening_rooms_no_longer_repeat_on_radlicka(self):
        """The 160 street-facing sashes flagged by EveningRooms, measured on this layer."""
        sys.path.insert(0, str(EVENING))
        import evening_rooms as er
        with tempfile.TemporaryDirectory() as d:
            res = Path(d)
            (res / 'Smichov').mkdir()
            for name in ('Houses.bytes', 'Route.csv'):
                shutil.copy(er.RES / 'Smichov' / name, res / 'Smichov' / name)
            domovy.write_pack(res / 'Smichov' / 'Domovy.bytes', self.batches)
            rows = er.survey(res)
        facing = er.street_facing([r for r in rows if str(r['building']) == STREET_FACING_ID])
        self.assertEqual(len(facing), 160)
        # Every flagged window is one of the tinted openings.
        centres = np.array([o.centre for o in self.openings])
        for r in facing:
            gap = np.min(np.linalg.norm(centres - (r['x'], r['y'], r['z']), axis=1))
            self.assertLess(gap, .05)
        pairs = er.neighbours(facing)
        self.assertGreater(len(pairs), 150)
        self.assertEqual(sum(er.look_new(a) == er.look_new(b) for a, b in pairs), 0)
        looks = Counter(er.look_new(r) for r in facing)
        self.assertGreater(len(looks), 100)
        self.assertLessEqual(looks.most_common(1)[0][1], 6)
        lit = sum(r['level'] == 1 for r in facing)/len(facing)
        self.assertTrue(.2 <= lit <= .4, lit)


if __name__ == '__main__':
    unittest.main()
