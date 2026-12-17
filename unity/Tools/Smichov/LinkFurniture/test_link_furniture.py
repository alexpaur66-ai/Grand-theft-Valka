import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import link_furniture as lf  # noqa: E402


class Flat:
    def __init__(self, slope=0.0):
        self.slope = slope

    def sample(self, x, z):
        return self.slope * x


def straight(length=100.0):
    s = np.arange(0, length + 1, 1.0)
    return np.column_stack([s, np.zeros_like(s), s, np.zeros_like(s)])


JUNCTION = {'node': 1, 'x': 0.0, 'z': -50.0, 'radius_m': 1.0}
EMPTY = {'nodes': [], 'ways': []}


class Production(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.planner, cls.doc = lf.build()

    def test_outputs_current(self):
        r = subprocess.run([sys.executable, str(HERE / 'link_furniture.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_footprints_clear_every_zone(self):
        p = self.planner
        self.assertTrue(p.placed)
        for item in p.placed:
            foot = item['footprint']
            self.assertTrue(p.strip.buffer(1e-6).contains(foot), item['id'])
            for kind, ident, zone in p.zones:
                self.assertFalse(zone.intersects(foot), f"{item['id']} hits {kind} {ident}")
            self.assertGreaterEqual(p.carriageway.distance(foot), lf.WALK - 1e-3)

    def test_lamp_rules(self):
        lamps = [(q['x'], q['z']) for q in self.planner.placed if q['kind'] == 'hill_lamp']
        for i, a in enumerate(lamps):
            for b in lamps[i + 1:]:
                self.assertGreaterEqual(math.dist(a, b), lf.LAMP_MIN_GAP)
            for u in self.planner.unlit:
                self.assertGreaterEqual(math.dist(a, u), lf.UNLIT_GAP)

    def test_bin_beside_mapped_stop(self):
        ev = json.loads((HERE / 'evidence.json').read_text(encoding='utf-8'))
        stop = next(n for n in ev['nodes'] if n['tags'].get('highway') == 'bus_stop')
        bins = [q for q in self.planner.placed if q['kind'] == 'stop_bin']
        self.assertEqual(len(bins), 1)
        self.assertLessEqual(math.dist((bins[0]['x'], bins[0]['z']), (stop['x'], stop['z'])), 4.0)

    def test_evidence_has_no_addresses(self):
        text = (HERE / 'evidence.json').read_text(encoding='utf-8')
        self.assertNotIn('addr:', text)
        self.assertNotIn('"user"', text)

    def test_deterministic(self):
        _, again = lf.build()
        self.assertEqual(lf.text(again), lf.text(self.doc))


class AnyGround(unittest.TestCase):
    def test_flat_straight_street_places_lamps(self):
        p = lf.plan(straight(), JUNCTION, Flat(), [], EMPTY)
        self.assertEqual(sum(q['kind'] == 'hill_lamp' for q in p.placed), 3)

    def test_steep_verge_is_rejected(self):
        p = lf.plan(straight(), JUNCTION, Flat(slope=.8), [], EMPTY)
        self.assertFalse(p.placed)
        self.assertTrue(all(any(r.startswith('footing') for r in x['reasons']) for x in p.rejected))

    def test_exclusion_list_wins(self):
        block = LineString([(0, 0), (0, 100)]).buffer(20)
        p = lf.plan(straight(), JUNCTION, Flat(), [('verge_wall', 7, block)], EMPTY)
        self.assertFalse(p.placed)
        self.assertIn('verge_wall:7', p.rejected[0]['reasons'])

    def test_road_and_walking_line_are_clipped(self):
        p = lf.Planner(straight(), JUNCTION, Flat(), [])
        on_road = lf.rectangle(1.0, 20.0, .2, .2, 0)
        on_walk = lf.rectangle(3.2, 20.0, .2, .2, 0)
        self.assertIn('carriageway', p.reasons(on_road))
        self.assertIn('walking_line', p.reasons(on_walk))
        self.assertEqual(p.reasons(lf.rectangle(4.4, 20.0, .182, .182, 0)), [])

    def test_no_ground_is_rejected(self):
        class Hole:
            def sample(self, x, z):
                return None
        p = lf.Planner(straight(), JUNCTION, Hole(), [])
        self.assertIn('no_ground', p.reasons(lf.rectangle(4.4, 20.0, .182, .182, 0)))


if __name__ == '__main__':
    unittest.main()
