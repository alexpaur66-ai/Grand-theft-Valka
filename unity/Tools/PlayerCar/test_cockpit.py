"""Offline geometry and driver's-eye checks for the crossover interior."""
import math
import unittest

import numpy as np

import adapter
import cockpit as cp
import exterior as ext
import playercar as pc
from forms import turn


PIVOTS = {
    'cabinWheel': (cp.WHEEL_PIVOT, cp.WHEEL_TILT),
    'cabinTach': (cp.TACH_PIVOT, cp.DIAL_TILT),
    'cabinSpeed': (cp.SPEED_PIVOT, cp.DIAL_TILT),
}

LAMPS = {'telltaleL', 'telltaleR', 'telltaleBrake', 'telltaleLights', 'gearR', 'gear1', 'gear2', 'gear3', 'gear4'}
DASH = {'cabin', 'clusterScale', *PIVOTS, *LAMPS}


def place(batch, angle=0):
    points = batch['positions']
    part = batch['part']
    if part in PIVOTS:
        origin, tilt = PIVOTS[part]
        points = points @ turn(x=tilt, z=angle).T + origin
    if part in ('doorL', 'doorR'):
        points = ext.swing(points, -1 if part.endswith('L') else 1, angle)
    return points[batch['indices']]


def visible_from_eye(batch):
    part = batch['part']
    return (part not in ('driver', 'innerShell', 'shadow')
            and not part.startswith('wheel') and batch['mode'] != 'glass')


class CockpitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.car, cls.base, _ = adapter.adapt()
        cls.exterior = ext.finish(cls.car, cls.base)
        cls.finished = cp.finish(cls.car, cls.exterior)
        cls.new = [b for b in cls.finished if b['part'] in DASH]
        cls.eye = np.array(cls.car.eye())
        cls.fixed = np.concatenate([place(b) for b in cls.finished
                                    if b['part'] not in PIVOTS and visible_from_eye(b)])
        cls.wheel = [b for b in cls.new if b['part'] == 'cabinWheel']

    def test_replaces_only_the_adapter_cabin(self):
        self.assertEqual({b['part'] for b in self.new}, DASH)
        self.assertNotIn(('cabin', 'cabin'), {(b['part'], b['name']) for b in self.new})
        self.assertEqual(len({(b['part'], b['name']) for b in self.finished}), len(self.finished))
        old_exterior = [b for b in self.exterior if b['part'] != 'cabin']
        baked_exterior = [b for b in self.finished if b['part'] not in DASH]
        self.assertEqual([id(b) for b in baked_exterior], [id(b) for b in old_exterior])

    def test_faces_are_finite_and_oriented(self):
        for batch in self.new:
            with self.subTest(part=batch['part'], material=batch['name']):
                points = batch['positions']
                normals = batch['normals']
                tris = batch['indices']
                a, b, c = points[tris].transpose(1, 0, 2)
                align = (np.cross(b - a, c - a) * np.sum(normals[tris], axis=1)).sum(axis=1)
                self.assertTrue(np.all(np.isfinite(points)))
                np.testing.assert_allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-6)
                self.assertTrue(np.all(align > 0))

    def test_needles_follow_the_scale_from_zero_to_limit(self):
        # CabinReadings supplies +132° at zero and −132° at full scale.
        # Each red pointer starts upright and remains 0.9 mm inside the
        # major ticks at any reading.
        for part in ('cabinTach', 'cabinSpeed'):
            needle = next(b for b in self.new if b['part'] == part and b['mode'] == 'unlit')
            p = needle['positions']
            edge = p[p[:, 1] == p[:, 1].max()]
            tip = (edge.min(axis=0) + edge.max(axis=0)) / 2
            np.testing.assert_allclose(tip[:2], [0, .047], atol=1e-6)
            self.assertLess(p[:, 2].max(), 0)
            for f in np.linspace(0., 1., 9):
                angle = 132 - 264 * f
                direction = (turn(z=angle) @ tip)[:2]
                displacement = cp.dial_point(f, 47.9) * .001 - direction
                self.assertLess(np.linalg.norm(displacement), .001)

    def test_major_numerals_clear_the_turning_wheel(self):
        # Check the center of each major legend at every quarter-sector of
        # the wheel. This catches a shaft or bezel that hides an entire value.
        points = []
        for part, divisions in (('cabinTach', 7), ('cabinSpeed', cp.SPEED_LIMIT // 20)):
            origin, tilt = PIVOTS[part]
            for f in np.linspace(0., 1., divisions + 1):
                radius = cp.SPEED_NUMERAL_RADIUS if part == 'cabinSpeed' else 38.6
                local = np.array([*cp.dial_point(f, radius), -1]) * .001
                points.append(turn(x=tilt) @ local + origin)
        for angle in range(0, 360, 45):
            wheels = np.concatenate([place(batch, angle) for batch in self.wheel])
            for i, mark in enumerate(points):
                with self.subTest(wheel_degrees=angle, numeral=i):
                    direction = mark - self.eye
                    distance = np.linalg.norm(direction)
                    unit = direction / distance
                    # A raised transfer or adjacent bevel may be a few
                    # millimetres nearer than the center point of the label.
                    self.assertGreater(pc.first_hit(self.eye, unit, self.fixed), distance - .004)
                    self.assertGreater(pc.first_hit(self.eye, unit, wheels), distance)

    def test_forward_sight_and_headroom(self):
        # Both moving needles and the wheel are reposed like the game
        # before including them in the driver's sight line.
        idle = {'cabinTach': 132 - 264 * 900 / 7000, 'cabinSpeed': 132, 'cabinWheel': 0}
        moving = [place(b, idle[b['part']]) for b in self.new if b['part'] in idle]
        geometry = np.concatenate([self.fixed, *moving])
        _, previous = pc.road_visible_from(self.eye, pc.triangles(self.base))
        _, current = pc.road_visible_from(self.eye, geometry)
        self.assertLessEqual(current, previous + .05)
        # Look through the clear central windshield, including uphill and
        # downward rays and the same mild sideways variations at any roll.
        for yaw in (-18, 0, 18):
            for pitch in (-20, 0, 12):
                direction = (turn(y=yaw) @ turn(x=pitch))[:, 2]
                self.assertEqual(pc.first_hit(self.eye, direction, geometry), math.inf)
        ceiling = pc.first_hit(self.eye, np.array([0., 1., 0.]), geometry)
        self.assertGreater(ceiling, .18)
        self.assertLess(ceiling, .33)

    def test_footwells_have_a_floor_and_a_firewall(self):
        trim = np.concatenate([place(b) for b in self.new if b['part'] == 'cabin'])
        for side in (-1, 1):
            origin = np.array([side * .43, .53, .63])
            floor = pc.first_hit(origin, np.array([0., -1., 0.]), trim)
            toe_board = pc.first_hit(origin, np.array([0., 0., 1.]), trim)
            self.assertGreater(floor, .13)
            self.assertLess(floor, .24)
            self.assertGreater(toe_board, .10)
            self.assertLess(toe_board, .34)


if __name__ == '__main__':
    unittest.main()
