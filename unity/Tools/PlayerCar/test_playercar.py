"""Offline tests for the player car adapter (task 166).

    python3 -m unittest discover -s unity/Tools/PlayerCar -p 'test_*.py'
"""
import gzip
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adapter  # noqa: E402
import playercar as pc  # noqa: E402

PARTS = {'body', 'windowL', 'windowR', 'cabin', 'driver', 'innerShell',
         'front', 'stop', 'turnL', 'turnR', 'wheelFL', 'wheelFR', 'wheelRL', 'wheelRR'}


class PlayerCarTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gt = pc.gt_constants()
        cls.lock = math.degrees(cls.gt['lock_rad'])
        cls.car, cls.batches, cls.liner = adapter.adapt()
        cls.by = {}
        for b in cls.batches:
            cls.by.setdefault(b['part'], {})[b['name']] = b

    def test_gt_reference_is_read_from_game_code(self):
        self.assertEqual((self.gt['axle'], self.gt['track'], self.gt['radius']), (1.24, .766, .309))
        self.assertEqual(self.gt['eye'], [-.361, 1.085, -.09])
        self.assertAlmostEqual(self.lock, 36.497, places=2)

    def test_part_contract(self):
        self.assertEqual(set(self.by), PARTS)
        self.assertEqual(set(self.by['body']), {'Paint', 'Fittings', 'Inserts', 'Glass'})
        self.assertEqual(self.by['body']['Glass']['mode'], 'glass')
        for name in ('windowL', 'windowR'):
            self.assertEqual(self.by[name][name]['mode'], 'glass')
        for name in ('front', 'stop', 'turnL', 'turnR'):
            self.assertEqual(self.by[name][name]['mode'], 'unlit')
        total = sum(len(b['indices']) for b in self.batches)
        self.assertLessEqual(total, 9000)   # the MotorPool per-car budget

    def test_winding(self):
        for b in self.batches:
            face = b['positions'][b['indices']]
            a, c, d = face.transpose(1, 0, 2)
            area = np.cross(c - a, d - a)
            align = np.sum(area * b['normals'][b['indices']].sum(axis=1), axis=1)
            self.assertTrue(np.all(align > 0), b['part'] + ' ' + b['name'])

    def test_deterministic_pack(self):
        with tempfile.TemporaryDirectory() as d:
            one, two = Path(d) / 'a.bytes', Path(d) / 'b.bytes'
            pc.bake.write_pack(one, self.batches)
            _, again, _ = adapter.adapt()
            pc.bake.write_pack(two, again)
            self.assertEqual(gzip.decompress(one.read_bytes()), gzip.decompress(two.read_bytes()))
            names = [(b['part'], b['name']) for b in pc.read_pack(one)]
            self.assertEqual(len(names), len(set(names)))

    def test_paintable_body(self):
        # Panel colours are white times the baked shading, so a material tint paints them.
        c = self.by['body']['Paint']['colors'][:, :3].astype(int)
        grey = np.abs(c[:, 0] - c[:, 1]) + np.abs(c[:, 1] - c[:, 2])
        self.assertTrue(np.all(grey < 3))
        self.assertGreater(len(self.by['body']['Paint']['indices']),
                           5 * len(self.by['body']['Fittings']['indices']))

    def test_driver_is_separate(self):
        skin = np.rint(self.car.driver_skin).astype(int)
        for part, names in self.by.items():
            for b in names.values():
                found = np.any(np.all(b['colors'][:, :3].astype(int) == skin, axis=1))
                self.assertEqual(bool(found), part == 'driver', part)

    def test_body_fits_gt_contact_box(self):
        hw, hl = self.gt['half_width'], self.gt['half_length']
        for b in self.batches:
            if b['part'].startswith('wheel'):
                continue
            p = b['positions']
            self.assertLessEqual(np.abs(p[:, 0]).max(), hw, b['part'])
            self.assertLessEqual(np.abs(p[:, 2]).max(), hl, b['part'])

    def test_wheel_stance_and_lock(self):
        tyre = pc.SHAPES[self.car.index].wheel * pc.SCALE[self.car.index]
        for i, key in enumerate(pc.bake.WHEELS):
            p = self.by[key][key]['positions']
            r = np.linalg.norm(p[:, 1:], axis=1)
            self.assertAlmostEqual(r.max(), tyre, places=5)
            centre = (p.max(axis=0) + p.min(axis=0)) / 2
            self.assertLess(np.abs(centre[1:]).max(), 1e-5)
        # At full lock the inside front wheel turns farther than the
        # bicycle angle. Test that case with the whole rolling cylinder.
        old, new, moved = self.liner
        hub_x = self.car.hub(1)[0]
        half_tread = np.abs(self.by['wheelFR']['wheelFR']['positions'][:, 0]).max()
        a = math.radians(self.lock)
        a = math.atan2(math.tan(a), 1 - hub_x * math.tan(a) / (2 * self.car.hub(1)[1]))
        inner = hub_x - (half_tread * math.cos(a) + tyre * math.sin(a))
        self.assertGreaterEqual(inner - new, .00999)
        self.assertLess(new, old)
        ins = self.by['body']['Inserts']['positions']
        front = ins[ins[:, 2] > 0]
        self.assertFalse(np.any(np.abs(np.abs(front[:, 0]) - old) < 2e-4))
        # The arch opening is long enough for the turned tyre.
        arch = self.car.arch * self.car.scale
        self.assertLess(half_tread * math.sin(a) + tyre * math.cos(a), arch)

    def test_sight_line(self):
        tris = pc.triangles(self.batches)
        eye = np.asarray(self.car.eye())
        # Straight ahead is clear through the windscreen.
        self.assertEqual(pc.first_hit(eye, np.array([0., 0, 1]), tris), math.inf)
        # The road shows at least as close to the nose as from the GT.
        gt = pc.gt_model()
        _, gt_see = pc.road_visible_from(gt['eye'], gt['triangles'])
        _, see = pc.road_visible_from(eye, tris)
        front = max(np.abs(b['positions'][:, 2]).max() for b in self.batches)
        self.assertLess(see + eye[2] - front, gt_see + gt['eye'][2] - gt['half_length'])
        # Head room above the eye and the inner shell blinds the driver if left in.
        self.assertGreater(pc.first_hit(eye, np.array([0., 1, 0]), tris), .1)
        shell = pc.triangles([b for b in self.batches if b['part'] == 'innerShell'], skip=(), skip_modes=())
        self.assertLess(pc.first_hit(eye, np.array([0., 0, 1]), shell), 1.5)

    def test_door_windows_drop_into_the_door(self):
        for name, s in (('windowL', -1), ('windowR', 1)):
            p = self.by[name][name]['positions']
            self.assertTrue(np.all(np.sign(p[:, 0]) == s))
            # A whole pane in Coach.cabin has seven rows of three quads.
            # Its rear upper corner leans beyond the base of the B-pillar.
            tri = self.by[name][name]['indices']
            self.assertEqual(len(tri), 42)
            self.assertLess(p[:, 2].min(), -.25)
            fixed = self.by['body']['Glass']['positions']
            self.assertFalse(set(map(tuple, p)) & set(map(tuple, fixed)))
            height = p[:, 1].max() - p[:, 1].min()
            belt = self.car.belt * self.car.scale
            # Lowered by its own height, the pane top sits at or below the belt.
            self.assertLessEqual(p[:, 1].max() - height, belt + .05)
            # ... and its bottom stays above the sill and the arch along its length.
            sc = self.car.scale
            floor = max(self.car.side_base(z / sc) for z in np.linspace(p[:, 2].min(), p[:, 2].max(), 40)) * sc
            self.assertGreater(p[:, 1].min() - height, floor)


if __name__ == '__main__':
    unittest.main()
