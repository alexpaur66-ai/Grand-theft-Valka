"""Check the baked resource against the suspension and the moving view in Unity."""
from pathlib import Path
import re
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adapter  # noqa: E402
import cockpit  # noqa: E402
import exterior  # noqa: E402
import playercar as pc  # noqa: E402
from forms import turn  # noqa: E402
from test_exterior import intersects  # noqa: E402


def source(relative):
    return (pc.ASSETS / relative).read_text(encoding='utf8')


class PlayerResource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = pc.read_pack(pc.ASSETS / 'Resources/Car/Crossover.bytes')
        cls.model = source('Simulation/DriveModel.cs')
        cls.cabin = source('Cabin/CrossoverCabin.cs')
        cls.car = pc.Player(adapter.CHOSEN, pc.cells())

    def test_animated_parts(self):
        meshes = {(b['part'], b['name']): b['mode'] for b in self.pack}
        self.assertEqual(len(meshes), len(self.pack))
        parts = {part for part, _ in meshes}
        fixed = {'body', 'driver', 'shadow', 'cabin', 'cabinWheel', 'cabinSpeed', 'cabinTach'}
        fixed |= {'clusterScale', 'telltaleL', 'telltaleR', 'telltaleBrake', 'telltaleLights',
                  'gearR', 'gear1', 'gear2', 'gear3', 'gear4'}
        lights = {'front', 'stop', 'turnL', 'turnR', 'reverse'}
        windscreen = {'spindleL', 'spindleR', 'bladeL', 'bladeR', 'wetScreen'}
        self.assertEqual(parts, fixed | lights | windscreen | {'doorL', 'doorR'} | set(pc.bake.WHEELS))
        self.assertEqual(meshes['wetScreen', 'Glass'], 'glass')
        for arm in sorted(windscreen - {'wetScreen'}):
            self.assertEqual(meshes[arm, 'ebonite'], 'solid')
        for lamp in lights:
            self.assertEqual(meshes[lamp, lamp], 'unlit')
        self.assertEqual(meshes['driver', 'driver'], 'solid')
        for part in ('doorL', 'doorR', 'body'):
            self.assertEqual(meshes[part, 'Paint'], 'solid')
            self.assertEqual(meshes[part, 'Glass'], 'glass')
            if part != 'body':
                self.assertEqual(meshes[part, 'Repeater'], 'unlit')
        self.assertIn('"Car/Crossover"', source('Packs/MeshPack.cs'))

    def test_suspension(self):
        x, z = self.car.hub(1)
        r = self.car.m.wheel * self.car.scale
        for key, expected in [('HalfWheelbase', z), ('HalfTrack', x), ('WheelRadius', r)]:
            if key == 'WheelRadius':
                self.assertIn('WheelRadius => IsCrossover ? CrossoverTyreRadius :', self.model)
                value, = pc._floats(self.model, r'CrossoverTyreRadius = ([\d.]+f)')
            else:
                value, = pc._floats(self.model, key + r' => IsCrossover \? ([\d.]+f)')
            self.assertAlmostEqual(value, expected, places=6)
        for b in self.pack:
            if b['part'].startswith('wheel'):
                radius = np.linalg.norm(b['P'][:, 1:], axis=1)
                self.assertAlmostEqual(radius.max(), r, places=6)
            if b['part'] == 'front':
                lens = b['P'][b['P'][:, 0] > 0].mean(axis=0)
                np.testing.assert_allclose(lens, [.512, .592, 1.95], atol=.003)

    def test_door_sweep_and_body_envelope(self):
        hx, hz = pc._floats(self.model, r'CrossHingeX = ([.\d]+f), CrossHingeZ = ([.\d]+f)')
        self.assertEqual((hx, hz), (exterior.HINGE_X, exterior.HINGE_Z))
        outline = source('Walking/WalkDoors.cs').split('Vector2[] CrossOutline =')[1].split('};')[0]
        corners = np.array(re.findall(r'new\(([-.\d]+)f, ([-.\d]+)f\)', outline), float)
        body = []
        for b in self.pack:
            part = b['part']
            if part == 'shadow' or part.startswith(('wheel', 'cabin')):
                continue  # Shadow is wider. Wheels and instruments use local origins.
            p = b['P'].copy()
            if part.startswith('door'):
                sign = -1 if part == 'doorL' else 1
                local = p[:, [0, 2]] * [sign, 1]
                for a, edge in zip(corners, np.roll(corners, -1, axis=0) - corners):
                    side = (local[:, 1] - a[1]) * edge[0] - (local[:, 0] - a[0]) * edge[1]
                    self.assertGreaterEqual(side.min(), 0, b['name'])
                self.assertLess(np.abs(p[:, 1] - .508).max(), .94)
                p += [hx * sign, 0, hz]
            body.append(p)
        points = np.concatenate(body)
        hw, hl = pc.gt_model()['contact']
        maximum = np.abs(points).max(axis=0)
        np.testing.assert_allclose(maximum, [.8821, 1.5381, 1.97575], atol=.001)
        self.assertLess(maximum[0], hw)
        self.assertLess(maximum[2], hl)

    def test_complete_interior_clearance(self):
        # The street-car placeholder is gone. Exercise the finished door
        # trim against the cockpit, and tyres against the new cabin floor,
        # on both sides and through full suspension compression.
        def triangles(part):
            return np.concatenate([b['P'][b['I']] for b in self.pack if b['part'] == part])

        cabin = triangles('cabin')
        for side, letter in ((-1, 'L'), (1, 'R')):
            nearby = cabin[(side * cabin[:, :, 0]).max(axis=1) > .59]
            door = triangles('door' + letter)
            for angle in (0, 2, 5, 10, 30, 60):
                self.assertFalse(intersects(exterior.swing(door, side, angle), nearby), (letter, angle))
        shell = np.concatenate([cabin, triangles('body')])
        radius = self.car.m.wheel * self.car.scale
        for i, part in enumerate(pc.bake.WHEELS):
            x, z = self.car.hub(i)
            tyre = triangles(part)
            for angle in ((-43.58, -20, 0, 20, 43.58) if i < 2 else (0,)):
                for lift in (0, .032):
                    wheel = tyre @ turn(y=angle).T + [x, radius + lift, z]
                    near = (shell.max(axis=1) >= wheel.min(axis=(0, 1))).all(axis=1)
                    near &= (shell.min(axis=1) <= wheel.max(axis=(0, 1))).all(axis=1)
                    self.assertFalse(intersects(wheel, shell[near]), (part, angle, lift))

    def test_downhill_braking(self):
        # Wet return, frame 5683 at 60 Hz (894 m). At this pitch the
        # suspension pivot moves the top of the wheel well forward as
        # well as down. The stock lip touched the turning left tyre.
        def triangles(part):
            return np.concatenate([b['P'][b['I']] for b in self.pack if b['part'] == part])

        wheel = triangles('wheelFL')
        hub = [-.712785, 44.5584 - 44.331146 - .508, 1.18584]
        inverse = turn(x=6.135395) @ turn(z=.14288)
        for spin in range(0, 180, 10):
            posed = wheel @ (turn(y=13.410455) @ turn(x=spin)).T + hub
            local = posed @ inverse + [0, .508, 0]
            arch = triangles('body')
            near = (arch.max(axis=1) >= local.min(axis=(0, 1))).all(axis=1)
            near &= (arch.min(axis=1) <= local.max(axis=(0, 1))).all(axis=1)
            self.assertFalse(intersects(local, arch[near]), spin)

    def test_drivers_view(self):
        vector = r'new Vector3\(([-.\d]+f), ([-.\d]+f), ([-.\d]+f)\)'
        eye = np.array(pc._floats(self.cabin, 'Eye = ' + vector))
        np.testing.assert_allclose(eye, self.car.eye(), atol=.0001)
        for part, pivot in [('cabinWheel', cockpit.WHEEL_PIVOT), ('cabinSpeed', cockpit.SPEED_PIVOT),
                            ('cabinTach', cockpit.TACH_PIVOT)]:
            position = pc._floats(self.cabin, r'Mount\("' + part + '", ' + vector)
            np.testing.assert_allclose(position, pivot, atol=.00001)
        for key, tilt in [('Column', cockpit.WHEEL_TILT), ('Dials', cockpit.DIAL_TILT)]:
            angle, = pc._floats(self.cabin, key + r' = Quaternion.Euler\(([-.\d]+f?), 0, 0\)')
            self.assertAlmostEqual(angle, tilt)
        # A bonnet camera is fully ahead of the windscreen even at the top
        # of the frame. Check all glazing, including the off-axis corners.
        hood = pc._floats(source('Runtime/DriveCamera.cs'), r'car.IsCrossover\s+\? ' + vector)
        windscreen = next(b['P'] for b in self.pack if b['name'] == 'Glass' and b['part'] == 'body')
        self.assertGreater(hood[2] - windscreen[:, 2].max(), .10)
        self.assertGreater(hood[1], eye[1])


if __name__ == '__main__':
    unittest.main()
