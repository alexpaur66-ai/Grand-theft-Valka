import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coachwork as cw  # noqa: E402
import clearance  # noqa: E402
import install  # noqa: E402
import measure  # noqa: E402


class PlayerClearance(unittest.TestCase):
    """0.28 m world-aligned player square (WalkContacts.cs) against the saloon door."""
    @classmethod
    def setUpClass(cls):
        cls.r = clearance.analyse()
        cls.stored = json.loads((HERE/'clearance.json').read_text())

    def test_clearance_report_and_contract_are_current(self):
        self.assertEqual(json.loads(json.dumps(self.r)), self.stored)
        self.assertEqual(cw.CONTRACT['version'], 3)
        self.assertEqual(cw.CONTRACT['entry'], json.loads(json.dumps(clearance.contract_entry(self.r))))
        self.assertEqual(cw.CONTRACT['entry']['player']['half'], .28)

    def test_points_clear_at_0_45_90_and_every_yaw(self):
        for key in ('before_entry_waiting', 'entry_transfer_start', 'after_exit_appear', 'after_exit_step_back'):
            m = list(self.r['sequence'][key].values())[-1]
            for k in ('square_0deg', 'square_45deg', 'square_90deg', 'sweep_min', 'any_yaw'):
                self.assertGreaterEqual(m[k], clearance.RESERVE, (key, k))
        self.assertGreaterEqual(self.r['sequence']['walk_between_any_yaw_m'], clearance.RESERVE)

    def test_door_animates_without_clipping_the_waiting_player(self):
        self.assertGreaterEqual(self.r['door_vs_waiting_square_min_m'], clearance.RESERVE)

    def test_points_within_stock_entry_reach(self):
        reach = self.r['stock']['reach']
        self.assertLessEqual(reach['exit_to_door_point'], clearance.REACH)
        self.assertLessEqual(reach['waiting_to_door_point'], clearance.REACH)

    def test_stock_exit_landing_would_clip_the_open_door(self):
        # WalkModel.TryExit lands 0.72 m outside the box; with this door open that touches it at 45 deg
        self.assertLess(self.r['stock']['stock_exit_vs_open_saloon_door']['square_45deg'], clearance.RESERVE)

    def test_blocked_door_uses_fallback(self):
        rows = {b['gap_from_box_m']: b for b in self.r['blocked_door']}
        self.assertTrue(rows[0.3]['use_fallback'])
        self.assertLess(rows[0.3]['max_door_deg'], cw.OPEN_DEG)
        self.assertFalse(rows[1.3]['use_fallback'])
        f = self.r['fallback']['vs_box_and_body']
        self.assertGreaterEqual(min(f.values()), clearance.RESERVE)

    def test_square_geometry(self):
        sq = clearance.square((0., 0.), 45.)
        self.assertAlmostEqual(max(abs(x) for x, z in sq.exterior.coords), clearance.DISC, places=9)


class Coachwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = measure.measure()
        cls.stored = json.loads((HERE/'report.json').read_text())

    def test_report_is_current(self):
        self.assertEqual(self.report, self.stored)

    def test_pinned_study_identity(self):
        self.assertTrue(self.report['study_identity_ok'])
        self.assertEqual(cw.CONTRACT['source']['pinned_head'][:7], 'd56b3c5')

    def test_geometry_is_clean(self):
        self.assertEqual(self.report['reversed_triangles'], 0)
        self.assertGreater(self.report['min_normal_length'], .999)
        self.assertLess(self.report['triangles'], 18000)

    def test_door_opening_and_swing(self):
        d = self.report['door']
        self.assertEqual(d['aperture_rays_blocked'], 0)
        self.assertEqual(d['sweep_intrusion_m'], 0.)
        self.assertGreater(d['front_tyre_min_distance_m'], .05)
        names = {b['name'] for b in cw.build()[1]}
        self.assertEqual(names, {'doorFL', 'doorFLTrim', 'doorFLGlass'})

    def test_door_hardware_on_the_door(self):
        h = self.report['door_hardware']
        self.assertGreaterEqual(h['proud_of_card_triangles'], 96)     # 8 hardware boxes
        self.assertLessEqual(h['max_proud_m'], .04)

    def test_closed_door_restores_silhouette(self):
        body, door = cw.build()
        closed = cw.door_world(door, 0)
        for d, c in zip(door, closed):
            np.testing.assert_allclose(c['positions'], d['positions']+cw.HINGE, atol=1e-6)
        self.assertTrue(self.report['fits_traffic_box_door_closed'])

    def test_hinge_axis_is_unit_and_in_contract(self):
        self.assertAlmostEqual(float(np.linalg.norm(cw.AXIS)), 1., places=9)
        r = cw.rotation(30.)
        np.testing.assert_allclose(r@cw.AXIS, cw.AXIS, atol=1e-12)
        self.assertLess(float((cw.rotation(68.)@[0, 0, -.78])[0]), 0)   # rear edge swings out

    def test_two_paints_change_colour_only(self):
        self.assertEqual(self.report['paints'], ['cream', 'pine'])
        self.assertTrue(self.report['paints_change_only_colour'])

    def test_tyre_contact(self):
        t = self.report['tyre_contact']
        self.assertEqual(t['static_lowest_wheel_y'], 0.)
        self.assertAlmostEqual(t['full_bump'][1], .075)

    def test_split_keeps_area(self):
        body, door = cw.build()
        car = cw.Coachwork('pine').build()
        src = cw.cs.mesh_batches(car, cw.PART)

        def area(bs, name):
            total = 0.
            for b in bs:
                if b['name'] == name:
                    t = b['positions'][b['indices']].astype(float)
                    total += .5*np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1).sum()
            return total
        for name, dn in (('Glass', 'doorFLGlass'), ('Inserts', 'doorFLTrim')):
            whole = area(src, name)
            parts = area(body, name)+area([dict(b, name=name) for b in door if b['name'] == dn], name)
            self.assertAlmostEqual(parts, whole, places=4)

    def test_installer_writes_and_checks_a_scratch_pack(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/'Saloon.bytes'
            self.assertEqual(install.main(['--output', str(out)]), 0)
            self.assertEqual(gzip.decompress(out.read_bytes())[:4], b'PD01')
            self.assertEqual(install.main(['--output', str(out), '--check']), 0)
            with self.assertRaises(SystemExit):
                install.main(['--output', str(out)])


if __name__ == '__main__':
    unittest.main()
