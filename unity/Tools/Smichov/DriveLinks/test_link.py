"""Offline tests for link.py. Run: python3 -m unittest discover -s unity/Tools/Smichov/DriveLinks"""
import csv
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link  # noqa: E402


class Link(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Args:
            lidar = None
        cls.report, cls.scratch, cls.ends, cls.path = link.build(Args)

    def test_outputs_current(self):
        self.assertEqual((link.HERE / 'link-path.csv').read_text(encoding='utf-8'), self.path)

    def test_legal_and_unobstructed(self):
        r = self.report
        for w in r['ways']:
            self.assertEqual(w['tags']['oneway'], 'yes')
            self.assertIn(w['tags']['highway'], ('residential',))
        self.assertEqual(r['barrier_nodes'], [])
        self.assertEqual(set(r['tags_absent_on_link']), {'layer', 'bridge', 'tunnel', 'access', 'barrier'})
        self.assertEqual(r['obstacles_within_clearance'], [])
        self.assertGreaterEqual(r['closest_obstacle_to_edge_m'], link.CLEAR)
        self.assertEqual(r['building_outlines_crossed'], [])

    def test_profile_meets_pavement_and_grade(self):
        rows = list(csv.DictReader(self.path.splitlines()))
        self.assertAlmostEqual(float(rows[0]['y']), self.report['end_heights_game_m'][0], places=2)
        self.assertAlmostEqual(float(rows[-1]['y']), self.report['end_heights_game_m'][1], places=2)
        self.assertLess(self.report['profiles']['lidar']['max_grade'], .12)
        self.assertGreater(self.report['profiles']['draped']['max_grade'], .18)   # why lidar is used

    def test_gap_is_real(self):
        self.assertGreater(self.report['unpaved_in_shipped_ground_m'], 300)

    def test_fillet_rounds_a_right_angle(self):
        pts = np.array(link.fillet([(0, 0), (20, 0), (20, 20)], radius=6))
        self.assertTrue(np.allclose(pts[0], (0, 0)) and np.allclose(pts[-1], (20, 20)))
        centre = np.array((14, 6))
        arc = pts[1:-1]
        self.assertTrue(np.allclose(np.linalg.norm(arc - centre, axis=1), 6, atol=1e-6))

    def test_design_pins_ends(self):
        s = np.arange(0, 101.0)
        y, _ = link.design(s, np.sin(s / 7) * 3, 10.0, 4.0)
        self.assertAlmostEqual(y[0], 10.0, places=6)
        self.assertAlmostEqual(y[-1], 4.0, places=6)

    def test_scratch_round_trip(self):
        tris, layers, obstacles, drop = self.scratch
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'g.bytes'
            link.write_scratch(p, tris, layers, obstacles, drop)
            new_layers, new_obstacles = link.load_ground(p)
        self.assertEqual(len(new_layers), len(layers) + 1)
        self.assertEqual(len(new_layers[0][1]), len(tris))
        self.assertEqual(len(new_obstacles), len(obstacles))
        g = link.Ground(new_layers)
        mid = link.centreline(link.snapshot()).interpolate(.5, normalized=True)
        self.assertEqual(g.sample(mid.x, mid.y)[1], 0)

    def test_dead_end_survey(self):
        self.assertEqual({r['cause'] for r in self.ends}, {'corridor_cut', 'inside_corridor'})
        kes = [r for r in self.ends if r['name'] in ('Franty Kocourka', 'Pod Kesnerkou') and r['cause'] == 'corridor_cut']
        self.assertTrue(any(math.isclose(r['x'], link.START[0]) for r in kes))


if __name__ == '__main__':
    unittest.main()
