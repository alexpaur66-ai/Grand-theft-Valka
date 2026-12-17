import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cabin as cb  # noqa: E402
import checks  # noqa: E402
import scene  # noqa: E402


class Cabin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches = cb.batches()
        cls.rest = scene.assemble()

    def test_body_is_the_pinned_saloon(self):
        self.assertEqual(cb.cs.digest(cb.cs.batches('oat')), cb.PINNED_SALOON['body_sha256'])

    def test_anchor_file_is_current(self):
        saved = json.loads((HERE/'anchors.json').read_text())
        self.assertEqual(saved, json.loads(json.dumps(cb.anchors())))

    def test_contract_values_when_present(self):
        path = HERE.parent/'Coachwork'/'contract.json'
        if not path.exists():
            self.skipTest('Coachwork contract.json is on its own branch')
        c = json.loads(path.read_text())
        self.assertEqual(list(cb.EYE), c['seat_driver']['eye'])
        self.assertEqual(list(cb.H_POINT), c['seat_driver']['h_point'])
        self.assertEqual(list(cb.WHEEL_PIVOT), c['steering']['wheel_centre'])
        self.assertAlmostEqual(cb.RIM_R, c['steering']['rim_radius'])
        towards = -(np.array((0, 0, 1.)) @ cb.rot_x(cb.WHEEL_TILT).T)
        np.testing.assert_allclose(towards, c['steering']['column_dir_towards_driver'], atol=1e-4)

    def test_batches_are_valid(self):
        names = [b['name'] for b in self.batches]
        for need in ('Trim', 'Markings', 'Mirror', 'Glass', 'wheel', 'needleSpeed', 'needleFuel', 'needleTemp',
                     'pedalClutch', 'pedalBrake', 'pedalThrottle'):
            self.assertIn(need, names)
        total = 0
        for b in self.batches:
            n = np.linalg.norm(b['normals'], axis=1)
            self.assertTrue(np.all(np.abs(n - 1) < 1e-3), b['name'])
            self.assertLess(int(b['indices'].max()), len(b['positions']))
            total += len(b['indices'])
        self.assertLess(total, 9000)

    def test_pack_round_trip(self):
        sys.path.insert(0, str(cb.TOOLS/'Smichov'))
        from geometry import write_pack
        import seat_views
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'SaloonCabin.bytes'
            write_pack(str(p), self.batches)
            back = seat_views.read_pack(p)
        self.assertEqual([b['name'] for b, *_ in back], [b['name'] for b in self.batches])

    def test_gauges(self):
        a = [cb.speed_angle(v) for v in range(0, 161, 10)]
        self.assertTrue(np.all(np.diff(a) < 0))
        self.assertEqual(cb.speed_angle(-40), cb.speed_angle(40))
        self.assertEqual(cb.speed_angle(300), cb.speed_angle(160))
        self.assertAlmostEqual(a[0] - a[-1], cb.SPEED_SWEEP)
        self.assertGreater(cb.combi_angle(0, True), cb.combi_angle(1, True))
        self.assertLess(cb.combi_angle(0, False), cb.combi_angle(1, False))

    def test_road_sightline_clear_at_rest_and_turned(self):
        for deg in (0, 90, -180):
            sc = self.rest if deg == 0 else scene.assemble(wheel_deg=deg)
            blocked, total, parts = checks.road_sightline(sc)
            self.assertEqual(blocked, 0, (deg, parts))

    def test_near_plane_both_aspects(self):
        res = checks.near_plane(self.rest)
        for k in checks.ASPECTS:
            self.assertTrue(res[k]['clear'], res[k])

    def test_rim_below_the_road_line(self):
        top_z = cb.WHEEL_PIVOT[2] + cb.RIM_R*math.sin(math.radians(cb.WHEEL_TILT))
        top_y = cb.WHEEL_PIVOT[1] + cb.RIM_R*math.cos(math.radians(cb.WHEEL_TILT)) + cb.RIM_TUBE
        line = cb.EYE[1] - (top_z - cb.EYE[2])*cb.EYE[1]/10
        self.assertLess(top_y, line)

    def test_nothing_pokes_through_the_body(self):
        count, checked = checks.interference(scene.assemble(include_body=False))
        self.assertEqual(count, 0)
        self.assertGreater(checked, 1000)

    def test_dials_visible_at_rest(self):
        vis = checks.dial_visibility(self.rest)
        self.assertGreater(vis['speed'], .95)
        self.assertGreater(vis['combi'], .95)

    def test_results_file_matches_key_numbers(self):
        saved = json.loads((HERE/'results.json').read_text())
        self.assertEqual(saved['triangles'], sum(len(b['indices']) for b in self.batches))
        self.assertEqual(saved['road_sightline']['worst_blocked_over_wheel_samples'], 0)
        self.assertEqual(saved['wheel_samples']['count'], 109)


if __name__ == '__main__':
    unittest.main()
