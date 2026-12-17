"""Checks for the tram ride feasibility tool. Run from the repository root:

    python3 -I -B -m unittest discover -s unity/Tools/TramRide -p 'test_*.py'
"""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tram_ride as tr  # noqa: E402


class FlatGround:
    """A stub for Ground: height from a function, no obstacles."""

    def __init__(self, height, boxes=()):
        self.height = height
        self.obstacles = np.array(boxes, float).reshape(-1, 5)

    def sample(self, x, z):
        return self.height(x, z), 0


class Geometry(unittest.TestCase):
    def test_point_triangle_distance_matches_dense_sampling(self):
        rng = np.random.default_rng(7)
        tris = rng.normal(size=(40, 3, 3))
        for p in rng.normal(size=(6, 3)) * 2:
            got = tr.point_triangle_distance(p, tris)
            u, v = np.meshgrid(np.linspace(0, 1, 120), np.linspace(0, 1, 120))
            keep = (u + v) <= 1
            u, v = u[keep], v[keep]
            for k, t in enumerate(tris):
                pts = t[0] + np.outer(u, t[1] - t[0]) + np.outer(v, t[2] - t[0])
                ref = np.linalg.norm(pts - p, axis=1).min()
                self.assertLessEqual(got[k], ref + 1e-9)
                self.assertGreater(got[k], ref - .05)

    def test_body_gap_checks_the_full_height_between_samples(self):
        # If sampled every 0.15 m, this fitting appears 0.209 m from the
        # axis. Its horizontal distance is only 0.195 m, inside the body.
        fitting = np.array([[[.195, .075, -.05], [.195, .075, .05], [.24, .075, 0]]])
        body = tr.body_section(fitting, .001, 1.65)
        self.assertAlmostEqual(tr.body_gap((0, 0), body), .195)
        self.assertGreater(tr.body_gap((-.01, 0), body), tr.BODY_RADIUS)

    def test_body_section_clips_before_projecting(self):
        # The bottom of the sloping fitting would overlap the player in
        # plan. Only the part within the body height band counts.
        slope = np.array([[[-1, 0, -.1], [-1, 0, .1], [1, 2, 0]]])
        support = np.array([[[-1, 1.19, -1], [1, 1.19, -1], [0, 1.19, 1]]])
        body = tr.body_section(np.concatenate([slope, support]), 1.2, 1.4)
        self.assertAlmostEqual(tr.body_gap((0, 0), body), .2)
        self.assertAlmostEqual(tr.body_gap((.3, 0), body), 0)

    def test_ranking_excludes_high_scoring_pose_with_body_overlap(self):
        clear = dict(kind='standing', view=.6, body=.22, riders=.5, head=.14)
        cramped = dict(clear, view=.8, body=.122)
        self.assertIs(tr.best([clear, cramped], 'standing'), clear)

    def test_ray_hits_a_floor_square(self):
        tris = np.array([[[0, 0, 0], [1, 0, 0], [1, 0, 1]], [[0, 0, 0], [1, 0, 1], [0, 0, 1]]], float)
        hits = tr.ray_hits(np.array([.3, 2, .6]), np.array([0, -1., 0]), tris)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(float(hits[0]), 2)
        self.assertEqual(len(tr.ray_hits(np.array([1.5, 2, .5]), np.array([0, -1., 0]), tris)), 0)

    def test_box_gap_sign_and_rotation(self):
        a = (0, 0, 1, 2, 0)
        self.assertAlmostEqual(float(tr.box_gap(a, [(3, 0, 1, 1, 0)])[0]), 1)
        self.assertLess(float(tr.box_gap(a, [(1.5, 0, 1, 1, 0)])[0]), 0)
        # A unit square turned 45 degrees reaches 1.414 m from its centre.
        self.assertAlmostEqual(float(tr.box_gap(a, [(3, 0, .5, .5, 45)])[0]), 2 - math.sqrt(.5), places=6)


class Walking(unittest.TestCase):
    def walker(self, height, boxes=(), steps=()):
        return tr.Walker(FlatGround(height, boxes), np.array(steps, float).reshape(-1, 6))

    def test_kerb_rise_limit(self):
        for rise, ok in ((.2, True), (.25, False)):
            w = self.walker(lambda x, z, r=rise: r if x > 1 else 0)
            got = w.passage((0, -100), (2, -100), 0)
            self.assertEqual(got is not None, ok, rise)

    def test_step_regions_bridge_a_high_sill(self):
        flat = lambda x, z: 0.0
        sill = [(2.5, -100, .5, 2, 0, .6)]
        self.assertIsNone(self.walker(flat, steps=sill).passage((0, -100), (2.5, -100), 0))
        tiers = sill + [(1.25, -100, .25, 2, 0, .2), (1.75, -100, .25, 2, 0, .4)]
        self.assertAlmostEqual(self.walker(flat, steps=tiers).passage((0, -100), (2.5, -100), 0), .6)

    def test_obstacle_blocks_the_leg(self):
        w = self.walker(lambda x, z: 0.0, boxes=[(1, -100, .1, .1, 0)])
        self.assertIsNone(w.passage((0, -100), (2, -100), 0))
        self.assertIsNotNone(w.passage((0, -99), (2, -99), 0))

    def test_district_edge(self):
        w = self.walker(lambda x, z: 0.0)
        self.assertIsNone(w.footing(tr.EAST - 1, -100, 0))
        self.assertEqual(w.footing(tr.EAST - 3, -100, 0), 0)


class BakedRide(unittest.TestCase):
    """Uses the committed bakes only; also proves ride.json and doors.csv are current."""

    @classmethod
    def setUpClass(cls):
        cls.report = tr.analyse()

    def test_outputs_are_current(self):
        for name, text in (('ride.json', tr.render(self.report)), ('doors.csv', tr.doors_csv(self.report))):
            committed = (tr.HERE / name).read_text(encoding='utf8')
            self.assertEqual(committed, text, f'{name} is stale: run tram_ride.py')

    def test_coach_treads_and_doorway(self):
        p = self.report['coach']['profile']
        self.assertAlmostEqual(p['floor'], .834, places=2)
        self.assertAlmostEqual(p['tread'], .538, places=2)
        self.assertTrue(all(r <= tr.WALK_RISE for r in p['risers']))
        lo, hi = self.report['coach']['doorway_half']
        self.assertGreater(min(lo, hi), tr.WALK_HALF + .1)

    def test_door_cycle(self):
        t = {(e['station'], e['state']): e['t'] for e in self.report['timeline']}
        andel, end = self.report['stations']['andel'], self.report['stations']['terminus']
        self.assertGreater(t[(andel, 'moving doors')] - t[(andel, 'open')], 0)
        opened = [e for e in self.report['timeline'] if e['state'] == 'open']
        self.assertEqual([e['station'] for e in opened], [andel, end])
        # Doors stay fully open for about 4.9 s at each stop.
        for e in opened:
            close = next(f['t'] for f in self.report['timeline'] if f['t'] > e['t'])
            self.assertAlmostEqual(close - e['t'], 4.86, delta=.05)

    def test_every_right_door_has_a_landing(self):
        doors = self.report['doors']
        self.assertEqual(len(doors), 6)
        for d in doors:
            self.assertTrue(d['usable'], d)
            self.assertTrue(d['footing'])
            self.assertGreater(d['static_gap'], .05)
            self.assertGreater(d['coach_gap'], 0)
            self.assertTrue(d['escapes'])
            self.assertTrue(math.isfinite(d['landing'][1]))
        self.assertTrue(self.report['terminus_usable'])

    def test_rise_needs_a_platform_and_the_platform_works(self):
        for d in self.report['doors']:
            self.assertGreater(d['first_rise'], tr.WALK_RISE, 'the walker cannot climb the bottom tread unaided')
            self.assertFalse(d['pad_test']['without_pad'])
            self.assertTrue(d['pad_test']['passes'], d)
            self.assertAlmostEqual(d['pad_test']['arrive'], d['pad_test']['expected'], delta=.005)
            heights = [d['landing'][1], *d['pad']['heights'], d['sill'][1]]
            self.assertTrue(all(b - a <= tr.WALK_RISE + 1e-6 for a, b in zip(heights, heights[1:])))
            self.assertGreater(d['pad_test']['pad_static_gap'], 0)

    def test_rider_poses(self):
        s, st = self.report['seated'], self.report['standing']
        for kind, pose in (('seated', s), ('standing', st)):
            with self.subTest(kind=kind):
                self.assertIsNotNone(pose)
                self.assertGreaterEqual(pose['body'], tr.BODY_RADIUS)
                self.assertGreaterEqual(pose['riders'], tr.BODY_RADIUS)
                self.assertGreaterEqual(pose['head'], tr.HEAD_CLEAR)
        self.assertGreaterEqual(s['view'], .8)
        self.assertGreater(self.report['free_seats'], 5)
        self.assertGreater(self.report['clear_seats'], 0)

    def test_ride_over_real_ground(self):
        r = self.report['ride']
        lo, hi = r['floor_above_ground']
        self.assertGreater(lo, .6)
        self.assertLess(hi, 1.0)
        self.assertGreater(r['scenery_gap']['gap'], 0)
        self.assertEqual(r['lanes_crossing'], [])
        self.assertLess(r['max_lateral'], 2.0)


if __name__ == '__main__':
    unittest.main()
