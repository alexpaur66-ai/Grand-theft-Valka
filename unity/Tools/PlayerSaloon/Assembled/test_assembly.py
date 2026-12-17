"""Fit, winding, lighting and walking regressions for the assembled saloon."""
from pathlib import Path
import sys
import unittest

import numpy as np
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import assembly as art  # noqa: E402
import clearance as walk  # noqa: E402
import measure as coach_check  # noqa: E402
import scene as cabin_scene  # noqa: E402

sys.path.insert(0, str(art.TOOLS/'PlayerCar'))
from test_exterior import intersects  # noqa: E402  existing mesh intersection check


def faces(batches):
    return np.concatenate([b['positions'][b['indices']] for b in batches])


class AssemblyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exterior, cls.cabin = art.batches()
        cls.body = [b for b in cls.exterior if b['part'] == 'body']
        cls.door = [b for b in cls.exterior if b['part'] == 'doorL']
        cls.by = {(b['part'], b['name']): b for b in cls.exterior + cls.cabin}

    def test_transform_groups_tint_and_lamps(self):
        self.assertEqual(len(self.by), len(self.exterior)+len(self.cabin))
        self.assertEqual({b['name'] for b in self.body}, {'Paint', 'Inserts', 'Glass'})
        self.assertEqual({b['name'] for b in self.door}, {'Paint', 'Trim', 'Glass', 'Mirror'})
        for part in ('body','doorL'):
            np.testing.assert_array_equal(self.by[part,'Paint']['colors'], 255)
        self.assertNotIn('doorR', {b['part'] for b in self.exterior})
        self.assertEqual({b['part'] for b in self.cabin}, {'saloonCabin'})
        self.assertEqual({b['name'] for b in self.cabin},
                         {'Trim','Glass','Markings','Mirror','wheel','needleSpeed','needleFuel',
                          'needleTemp','pedalClutch','pedalBrake','pedalThrottle'})
        for tag in art.cw.CONTRACT['wheels']['hubs']:
            positions = self.by[tag,tag]['positions']
            self.assertAlmostEqual(float(positions[:,1].min()), -.285, places=6)
            self.assertAlmostEqual(float(positions[:,1].max()), .285, places=6)

        for tag, sign in (('front',1),('stop',-1),('reverse',-1)):
            batch = self.by[tag,tag]
            self.assertEqual(batch['mode'], 'unlit')
            self.assertTrue(np.all(batch['positions'][:,2]*sign > 2.))
        reverse = self.by['reverse','reverse']
        for side in (-1, 1):
            self.assertGreaterEqual(np.count_nonzero(side*reverse['positions'][:,0] > .29), 6)
        for tag in ('turnL','turnR'):
            pos = self.by[tag,tag]['positions']
            self.assertTrue(np.any(pos[:,2] > 2.) and np.any(pos[:,2] < -2.))

        template = art.contact()
        shadow = self.by['shadow','contact']
        np.testing.assert_allclose(shadow['positions'], template['positions']*[.68,1.,1.21], atol=2e-7)
        for attr in ('uvs','normals','colors','indices'):
            np.testing.assert_array_equal(shadow[attr], template[attr])
        self.assertEqual(shadow['texture'], 'Car/Contact')

    def test_winding_and_stock_envelope(self):
        for b in self.exterior+self.cabin:
            with self.subTest(part=b['part'], name=b['name']):
                a, p, q = b['positions'][b['indices']].transpose(1,0,2)
                normal = b['normals'][b['indices']].sum(1)
                self.assertTrue(np.all(np.sum(np.cross(p-a,q-a)*normal, axis=1) > 0))
        skin = faces(self.body+art.cw.door_world(self.door,0))
        self.assertLessEqual(float(np.abs(skin[:,:,0]).max()), .860)
        self.assertLessEqual(float(np.abs(skin[:,:,2]).max()), 2.132)
        self.assertLessEqual(float(skin[:,:,1].max()), 1.406)

    def test_opening_card_and_glass(self):
        # Exactly one set of the study's inner handle, winder and strap.
        hardware = art.PlayerShell('pine')
        hardware.door_hardware()
        original = hardware.group['Inserts'].export('Trim', 0)
        trim = next(b for b in art.cw.door_world(self.door,0) if b['name'] == 'Trim')

        def triangle_key(triangle):
            return tuple(sorted(map(tuple, np.rint(triangle*100_000).astype(int))))

        installed = [triangle_key(t) for t in faces([trim])]
        for triangle in faces([original]):
            self.assertEqual(installed.count(triangle_key(triangle)), 1)
        side_pane = self.by['doorL','Glass']
        self.assertEqual(side_pane['mode'], 'glass')
        self.assertTrue(side_pane['doubleSided'])
        self.assertTrue(np.all(side_pane['colors'][:,3] == art.WINDOW_ALPHA))
        self.assertEqual(self.by['doorL','Mirror']['mode'], 'solid')
        self.assertEqual(len(self.by['saloonCabin','Mirror']['indices']), 4)

        starts = np.array([[-1.2,y,z] for y in (.42,.62,.91,1.08) for z in (.25,.39,.52)])
        ends = starts.copy()
        ends[:,0] = -.70
        enter, _ = cabin_scene.first_hits(starts, ends, faces(self.body + [self.by['saloonCabin','Trim']]))
        shut, _ = cabin_scene.first_hits(starts, ends, faces(art.cw.door_world(self.door,0)))
        self.assertTrue(np.all(np.isinf(enter)), 'Fixed trim spans the driver opening')
        self.assertTrue(np.all(np.isfinite(shut)), 'Shut door leaves a gap across the opening')

    def test_door_sweep_and_walker_landings(self):
        fixed = faces(self.body + [self.by['saloonCabin','Trim'], self.by['saloonCabin','Mirror']])
        fixed = fixed[fixed[:,:,0].min(1) < -.57]
        moving = faces(self.door)
        for angle in np.r_[np.arange(0, 6, .25), np.arange(6,68.01,1.)]:
            swung = moving @ art.cw.rotation(angle).T + art.cw.HINGE
            self.assertFalse(intersects(swung, fixed), f'door intersects a fixed panel at {angle}°')
        self.assertGreater(coach_check.tyre_vs_door(self.door), .095)

        fixed_shell = [b for b in self.exterior if b['part'] not in ('doorL','shadow')]
        plan = walk.Scene((fixed_shell, self.door))
        envelope = art.cw.CONTRACT['door_front_left']['swept_bounds']['padded_aabb']
        bounds = np.array(plan.swept.bounds)
        # Moving the wing mirror aft shrinks the original v3 envelope.
        self.assertTrue(np.all(bounds[:2] >= np.array(envelope[:2])-.001))
        self.assertTrue(np.all(bounds[2:] <= np.array(envelope[2:])+.001))
        entry = art.cw.CONTRACT['entry']
        waiting = entry['waiting_point_left'][::2]
        exit_point = entry['exit_point_left'][::2]
        right = entry['fallback_point_right'][::2]
        parked = unary_union([plan.body,plan.box])
        shut_move = unary_union([parked,plan.swept])
        open_obs = unary_union([parked,plan.door(walk.OPEN)])
        self.assertGreaterEqual(walk.margins(waiting,shut_move)['any_yaw'], .020)
        self.assertGreaterEqual(walk.margins(exit_point,open_obs)['any_yaw'], .020)
        self.assertGreaterEqual(walk.path_clear(waiting,exit_point,open_obs), .020)
        self.assertGreaterEqual(walk.margins(right,parked)['any_yaw'], .020)

    def test_cabin_stays_out_of_all_four_tyre_envelopes(self):
        trim = faces([self.by['saloonCabin','Trim']])
        wheels = art.cw.CONTRACT['wheels']
        travel = wheels['travel']
        for part, hub in wheels['hubs'].items():
            wheel = faces([self.by[part,part]])
            turns = np.linspace(-wheels['max_steer_deg'], wheels['max_steer_deg'], 9) if part[5] == 'F' else (0.,)
            x_sign = np.sign(hub[0])
            near = trim[((x_sign*trim[:,:,0]).max(1) > .44)
                        & (trim[:,:,2].min(1) < hub[2]+.50)
                        & (trim[:,:,2].max(1) > hub[2]-.50)]
            for steer in turns:
                angle = np.radians(steer)
                rot = np.array([[np.cos(angle),0,np.sin(angle)], [0,1,0], [-np.sin(angle),0,np.cos(angle)]])
                for lift in np.linspace(-travel['droop'],travel['bump'],7):
                    moved = wheel @ rot.T + np.array(hub) + [0,lift,0]
                    self.assertFalse(intersects(moved, near), f'{part} at steer {steer}°, lift {lift:.3f}')

    def test_lens_transmission(self):
        batch = self.by['saloonCabin','Glass']
        self.assertEqual(batch['mode'], 'glass')
        stored = batch['colors'][:,3]/255.
        # PragueSurface's glass blend multiplies vertex opacity by this range
        # over the full grazing interval. Both dials retain most luminance.
        np.testing.assert_array_equal(batch['colors'][:,3], art.cb.DIAL_LENS_ALPHA)
        self.assertGreaterEqual(float((1.-stored*2.18).min()), .84)
        self.assertLess(float((1.-stored*1.30).max()), .93)


if __name__ == '__main__':
    unittest.main()
