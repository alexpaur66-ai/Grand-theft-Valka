"""python3 -I -m unittest discover -s unity/Tools/Cabin/DriverPose -p 'test_*.py'"""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import pose  # noqa: E402

RES = pose.residents()
BUILT = {car.name: build.build(car, RES) for car in pose.CARS}


class DriverPose(unittest.TestCase):
    def test_eye_on_seat_camera(self):
        for car in pose.CARS:
            self.assertLess(BUILT[car.name][3]['eye_error_m'], 1e-6, car.name)

    def test_rig_stays_rigid(self):
        for car in pose.CARS:
            p = BUILT[car.name][0]
            J = p.joints
            for _, R in J:
                self.assertLess(np.abs(R @ R.T - np.eye(3)).max(), 1e-9)
                self.assertAlmostEqual(np.linalg.det(R), 1, places=9)
            for a, b, length in ((6, 7, pose.UPPER), (7, 8, pose.FORE), (12, 13, pose.UPPER), (13, 14, pose.FORE),
                                 (9, 10, pose.LEG), (10, 11, pose.LEG), (15, 16, pose.LEG), (16, 17, pose.LEG)):
                self.assertAlmostEqual(np.linalg.norm(J[a][0] - J[b][0]), length, places=6, msg=(car.name, a, b))

    def test_fists_close_on_the_rim(self):
        for car in pose.CARS:
            m = BUILT[car.name][3]
            self.assertLess(m['grip_error_m'], 1e-6)
            self.assertLess(m['shoulder_to_wrist_m'], m['arm_limit_m'] - .05, 'arms not locked straight')
            for bend in m['elbow_bend_deg']:
                self.assertTrue(30 < bend < 120, bend)
            for d in m['hand_to_rim_surface_m']:
                self.assertTrue(-.012 < d < .002, d)   # fingers wrap the rim, palm not through it
            self.assertGreater(m['non_hand_rim_clearance_m'], -.002)
            self.assertEqual(m['far_non_hand_inside_rim_tube'], 0)

    def test_clearances(self):
        for car in pose.CARS:
            m = BUILT[car.name][3]
            self.assertGreater(m['head_clearance_m'], .02, car.name)
            self.assertGreater(m['arm_to_door_m'], 0, car.name)
            self.assertGreater(m['above_sill_vertices_tested'], 400)
            self.assertEqual(m['above_sill_outside_cabin'], 0, car.name)

    def test_known_seat_mismatch_is_reported(self):
        # The pelvis sinks into each cushion because the seat cameras are only
        # about 0.46 m above it. Fail if that changes so the README is revisited.
        for car in pose.CARS:
            m = BUILT[car.name][3]
            self.assertTrue(.25 < m['pelvis_sink_into_cushion_m'] < .35, m['pelvis_sink_into_cushion_m'])
            self.assertTrue(.44 < m['eye_above_cushion_m'] < .48, m['eye_above_cushion_m'])

    def test_budget_and_determinism(self):
        for car in pose.CARS:
            m = BUILT[car.name][3]
            self.assertLess(m['triangles_near'], 18000)
            self.assertLess(m['triangles_far'], 2000)
        again = build.build(pose.GT, RES)
        np.testing.assert_array_equal(again[1][1][0], BUILT['gt'][1][1][0])
        data = build.pd01([build.static_batch(BUILT['gt'][1][0], BUILT['gt'][1][1], 'gt', 'Driver near')])
        self.assertEqual(data[:4], b'PD01')
        self.assertEqual(data, build.pd01([build.static_batch(again[1][0], again[1][1], 'gt', 'Driver near')]))

    def test_static_batch_drops_skinning(self):
        info, P, N, UV, C, I = build.static_batch(BUILT['crossover'][1][0], BUILT['crossover'][1][1], 'x', 'y')
        self.assertTrue(((UV >= 0) & (UV < 1)).all())
        self.assertTrue((C[:, 3] == 255).all())
        self.assertEqual(info['texture'], 'Crowd/Cloth')
        self.assertTrue(np.allclose(np.linalg.norm(N, axis=1), 1, atol=1e-5))


if __name__ == '__main__':
    unittest.main()
