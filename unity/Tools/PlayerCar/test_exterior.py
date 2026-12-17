"""Offline checks for the crossover's hinged bodywork and exterior lights."""
import math
from pathlib import Path
import tempfile
import unittest

import numpy as np

import adapter
import cockpit
import exterior as ext
import playercar as pc


def mesh_triangles(batches):
    return np.concatenate([b['positions'][b['indices']] for b in batches])


def segments_cut_faces(edges, targets):
    """True when any edge of the paired triangles crosses a target face."""
    direction = np.roll(edges, -1, axis=1) - edges
    e1, e2 = targets[:, 1] - targets[:, 0], targets[:, 2] - targets[:, 0]
    crossed = np.cross(direction, e2[:, None])
    det = np.sum(e1[:, None] * crossed, axis=2)
    inverse = np.divide(1, det, out=np.zeros_like(det), where=np.abs(det) > 1e-10)
    delta = edges - targets[:, None, 0]
    u = np.sum(delta * crossed, axis=2) * inverse
    q = np.cross(delta, e1[:, None])
    v = np.sum(direction * q, axis=2) * inverse
    t = np.sum(e2[:, None] * q, axis=2) * inverse
    # An endpoint touching a shared boundary is not a penetration.
    end = .0002 / np.maximum(np.linalg.norm(direction, axis=2), .0002)
    return bool(np.any((u > 1e-5) & (v > 1e-5) & (u + v < 1 - 1e-5) &
                       (t > end) & (t < 1 - end)))


def intersects(moving, fixed):
    """AABB broad phase, followed by both directions of the edge/face test."""
    fixed_lo, fixed_hi = fixed.min(axis=1), fixed.max(axis=1)
    for row in range(0, len(moving), 128):
        group = moving[row:row + 128]
        meet = (group.min(axis=1)[:, None] <= fixed_hi[None]).all(2)
        meet &= (group.max(axis=1)[:, None] >= fixed_lo[None]).all(2)
        a, b = np.nonzero(meet)
        if segments_cut_faces(group[a], fixed[b]) or segments_cut_faces(fixed[b], group[a]):
            return True
    return False


class ExteriorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.car, cls.source, _ = adapter.adapt()
        cls.finished = ext.finish(cls.car, cls.source)
        cls.by = {(b['part'], b['name']): b for b in cls.finished}

    def door(self, side):
        part = 'doorR' if side == 1 else 'doorL'
        return [b for b in self.finished if b['part'] == part]

    def test_parts_lenses_and_materials(self):
        self.assertEqual(len(self.by), len(self.finished))
        self.assertFalse(any(b['part'] in {'windowL', 'windowR'} for b in self.finished))
        source = {(b['part'], b['name']): b for b in self.source}
        for side, letter in ((-1, 'L'), (1, 'R')):
            door = {b['name']: b for b in self.door(side)}
            self.assertEqual(set(door), {'Paint', 'Trim', 'Glass', 'Fittings', 'Mirror', 'Repeater'})
            window = source[('window' + letter, 'window' + letter)]
            glass = door['Glass']
            np.testing.assert_allclose(ext.swing(glass['positions'], side, 0), window['positions'], atol=1e-7)
            for attribute in ('colors', 'normals', 'indices'):
                np.testing.assert_array_equal(glass[attribute], window[attribute])
            self.assertEqual(glass['mode'], 'glass')
            self.assertTrue(glass['doubleSided'])
            self.assertEqual(door['Repeater']['mode'], 'unlit')
            self.assertLess(door['Mirror']['normals'][:, 2].mean(), -.95)
            self.assertEqual(door['Trim']['texture'], source['body', 'Inserts']['texture'])
            self.assertEqual(door['Paint']['smoothness'], source['body', 'Paint']['smoothness'])
            self.assertEqual(door['Fittings']['metallic'], source['body', 'Fittings']['metallic'])
            self.assertIsNotNone(door['Trim']['uvs'])

    def test_reverse_and_stance_shadow(self):
        reverse = self.by['reverse', 'reverse']
        self.assertEqual(reverse['mode'], 'unlit')
        self.assertLess(reverse['positions'][:, 2].max(), -1.90)
        self.assertTrue(np.all(reverse['normals'][:, 2] < -.55))
        for side in (-1, 1):
            self.assertGreater(np.count_nonzero(side * reverse['positions'][:, 0] > .3), 10)
        original = pc.bake.contact()
        shadow = self.by['shadow', 'contact']
        x, z = self.car.hub(1)
        np.testing.assert_allclose(shadow['positions'], original['positions'] * [x, 1, z], atol=2e-7)
        for attribute in ('indices', 'colors', 'normals', 'uvs'):
            np.testing.assert_array_equal(shadow[attribute], original[attribute])
        self.assertEqual(shadow['texture'], 'Car/Contact')

    def test_triangle_winding_and_closed_fit(self):
        limits = pc.gt_constants()
        for b in self.finished:
            p, ix, n = b['positions'], b['indices'], b['normals']
            f = p[ix]
            area = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0])
            self.assertTrue(np.all(np.einsum('ij,ij->i', area, n[ix].sum(1)) > 0), b['name'])
            self.assertTrue(np.isfinite(p).all(), b['name'])
            if b['part'].startswith('door'):
                side = 1 if b['part'] == 'doorR' else -1
                p = ext.swing(p, side, 0)
            if b['part'] != 'shadow':
                self.assertLessEqual(np.abs(p[:, 0]).max(), limits['half_width'], b['name'])
                self.assertLessEqual(np.abs(p[:, 2]).max(), limits['half_length'], b['name'])

    def test_real_opening_at_the_belt_and_lower_panel(self):
        fixed = mesh_triangles([b for b in self.finished if b['part'] in {'body', 'innerShell'}])
        for side in (-1, 1):
            door = mesh_triangles(self.door(side))
            for y in (.53, .878):
                origin = np.array([side * 1.5, y, .245])
                inward = np.array([-side, 0., 0.])
                self.assertGreater(pc.first_hit(origin, inward, fixed), .8)
                self.assertLess(pc.first_hit(origin, inward, ext.swing(door, side, 0)), .8)
            self.assertGreater(np.abs(ext.swing(door, side, ext.MAX_OPEN)[:, :, 0]).max(), 1.65)

    def test_sweep_clears_apertures_and_wheels(self):
        fitted = cockpit.finish(self.car, self.finished)
        body = mesh_triangles([b for b in fitted if b['part'] in {'body', 'cabin', 'innerShell'}])
        tyre = self.car.m.wheel * self.car.scale
        for side, wheel in ((-1, 0), (1, 1)):
            door = mesh_triangles(self.door(side))
            fore = self.by[pc.bake.WHEELS[wheel], pc.bake.WHEELS[wheel]]
            aft = self.by[pc.bake.WHEELS[wheel + 2], pc.bake.WHEELS[wheel + 2]]
            front_tire = fore['positions'][fore['indices']]
            front_turns = []
            for lock in (-44, 0, 44):
                a = math.radians(lock)
                c, s = math.cos(a), math.sin(a)
                steer = np.array([[c, 0., -s], [0., 1., 0.], [s, 0., c]])
                x, z = self.car.hub(wheel)
                front_turns.append(front_tire @ steer + [x, tyre, z])
            x, z = self.car.hub(wheel + 2)
            rear_tire = aft['positions'][aft['indices']] + [x, tyre, z]
            nearby = body[(side * body[:, :, 0]).max(1) > .55]
            fixed = np.concatenate((nearby, *front_turns, rear_tire))
            angles = (0, 1, 2, 4, 6, 8, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60)
            for angle in angles:
                self.assertFalse(intersects(ext.swing(door, side, angle), fixed),
                                 f'door {side:+} at {angle} degrees')

    def test_pack_is_repeatable_and_inputs_stay_reusable(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            before, after = out / 'source.bytes', out / 'source-after.bytes'
            first, second = out / 'exterior.bytes', out / 'exterior-again.bytes'
            car, stock, _ = adapter.adapt()
            pc.bake.write_pack(before, stock)
            candidate = ext.finish(car, stock)
            pc.bake.write_pack(after, stock)
            pc.bake.write_pack(first, candidate)
            new_car, new_stock, _ = adapter.adapt()
            pc.bake.write_pack(second, ext.finish(new_car, new_stock))
            self.assertEqual(before.read_bytes(), after.read_bytes())
            self.assertEqual(first.read_bytes(), second.read_bytes())


if __name__ == '__main__':
    unittest.main()
