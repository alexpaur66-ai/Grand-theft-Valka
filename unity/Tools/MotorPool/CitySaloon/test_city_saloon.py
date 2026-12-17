"""python3 -m unittest discover -s unity/Tools/MotorPool/CitySaloon -p 'test_*.py'"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import city_saloon as cs  # noqa: E402
import measure  # noqa: E402

R = measure.measure()


class CitySaloon(unittest.TestCase):
    def test_parts_match_motor_pool_template(self):
        names = {b['name'] for b in cs.batches()}
        self.assertEqual(names, {'Paint', 'Inserts', 'Glass', *cs.LIGHTS, *cs.WHEELS})
        self.assertTrue(all(b['part'] == 'm5' for b in cs.batches()))

    def test_budget_and_normals(self):
        self.assertLess(R['triangles'], 18000)
        self.assertEqual(R['reversed_triangles'], 0)
        self.assertGreater(R['min_normal_length'], .999)
        self.assertEqual(R['paint_outward_fraction'], 1.0)
        self.assertEqual(R['glass_outward_fraction'], 1.0)

    def test_fits_traffic_box_including_steered_wheels(self):
        self.assertTrue(R['fits_traffic_box'])
        self.assertLessEqual(R['width_with_mirrors']/2, .90)
        self.assertLessEqual(R['length']/2, 2.15)

    def test_wheels_pivot_on_their_hubs(self):
        self.assertEqual(R['wheel_pivot_offset'], [0.0, 0.0, 0.0])
        self.assertAlmostEqual(R['tyre_radius_measured'], cs.TYRE_R, places=6)
        for name, (x, y, z) in cs.hubs().items():
            self.assertEqual(abs(x), cs.TRACK)
            self.assertEqual(abs(z), cs.AXLE)
            self.assertEqual(y, cs.TYRE_R)

    def test_arches_clear_tyre_through_travel_and_lock(self):
        self.assertGreaterEqual(R['arch_ceiling_gap_min'], .02)
        self.assertGreaterEqual(R['inner_liner_gap_min'], .03)
        self.assertGreaterEqual(R['ground_clearance_full_bump'], .10)

    def test_lamps_on_correct_ends_and_sides(self):
        lamps = R['lamps']
        self.assertGreater(lamps['front']['z'][0], 0)
        self.assertLess(lamps['stop']['z'][1], 0)
        self.assertLess(lamps['turnL']['x'][1], 0)
        self.assertGreater(lamps['turnR']['x'][0], 0)
        for k in ('turnL', 'turnR'):
            self.assertLess(lamps[k]['z'][0], 0)
            self.assertGreater(lamps[k]['z'][1], 0)

    def test_palette_only_changes_paint(self):
        self.assertTrue(R['palette_changes_only_paint_colour'])
        self.assertGreaterEqual(len(R['palette']), 5)

    def test_deterministic_and_report_current(self):
        self.assertEqual(cs.digest(cs.batches()), cs.digest(cs.batches()))
        stored = json.loads((HERE/'report.json').read_text())
        self.assertEqual(stored, json.loads(json.dumps(R)))


if __name__ == '__main__':
    unittest.main()
