"""Offline checks for the hill inflow generators. The dotnet suite is Checks/HillInflow."""
import math
import unittest

import lanes
import walks


class Walks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes = walks.build()

    def test_installed_source_is_current(self):
        self.assertEqual(walks.OUTPUT.read_text(encoding='utf-8'), walks.source(self.routes))

    def test_routes_are_continuous_and_long_enough(self):
        for name, walkers, gap, track, length in self.routes:
            steps = [math.dist(a[:2], b[:2]) for a, b in zip(track, track[1:])]
            self.assertTrue(all(0.2 < s <= 1.2 for s in steps), name)
            self.assertGreater(length, 200, name)
            self.assertGreaterEqual(gap, 300, name)
            self.assertTrue(1 <= walkers <= 2, name)

    def test_the_stair_and_the_footway_chain_are_used(self):
        graph = walks.Graph()
        stair = next(f for f in graph.features if f['detail'] == 'steps' and
                     any(abs(x + 82.05) < .1 and abs(z + 1821.1) < .1 for x, z in f['xz']))
        self.assertGreater(len(stair['xz']), 3)
        by_name = {r[0]: r[3] for r in self.routes}
        near = lambda track, x, z, r=1.0: min(math.dist(p[:2], (x, z)) for p in track) < r
        self.assertTrue(near(by_name['Stair'], -82.05, -1821.1, 2.0))  # top of the 70 steps
        self.assertTrue(near(by_name['Stair'], -77.25, -1848.87))          # foot of the stair
        self.assertTrue(near(by_name['Footway chain'], 20.14, -1933.54))  # long steps of the chain
        self.assertTrue(near(by_name['Konvářka'], -75.33, -1956.33, 4.5))  # Pod Závěrkou junction, corner rounded
        self.assertTrue(near(by_name['Climb'], 97.0, -1808.0))            # Pod Konvářkou stop side


class Lanes(unittest.TestCase):
    def test_installed_lanes_are_current(self):
        data, report = lanes.build()
        self.assertEqual(lanes.OUTPUT.read_bytes(), data)
        self.assertEqual(len(report), 3)

    def test_lane_format(self):
        rows = lanes.OUTPUT.read_text(encoding='utf-8').splitlines()
        self.assertEqual(rows[0], 'x,z,limit,signal,crossing')
        heads = [r for r in rows if r.startswith('@')]
        self.assertEqual([h.split(',')[0] for h in heads],
                         ['@Na Konvářce climb', '@Pod Závěrkou in', '@Pod Závěrkou out'])
        self.assertTrue(all(h.split(',')[2] == '0' for h in heads))


if __name__ == '__main__':
    unittest.main()
