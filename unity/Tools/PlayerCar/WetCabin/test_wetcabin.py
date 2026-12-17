"""Clearance and contract checks for the crossover wipers and wet screen."""
import json
import math
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wetcabin as wc  # noqa: E402

pc = wc.pc
SWEEPS = np.linspace(0, 1, wc.SAMPLES)


def hits(origins, direction, tris):
    return np.array([pc.first_hit(o, direction, tris) for o in origins])


class WetCabin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = pc.read_pack(wc.PACK)
        cls.grid, cls.front = wc.windscreen(cls.pack)
        cls.pane = wc.Pane(cls.grid)
        cls.data = json.loads(wc.LAYOUT.read_text(encoding='utf8'))
        cls.layout = cls.data['layout']
        cls.body = np.concatenate([b['P'][b['I']] for b in cls.pack
                                   if b['part'] == 'body' and b['name'] in wc.OPAQUE_BODY])
        cls.spindle = wc.spindle_parts(cls.layout)[0]
        cls.blade = wc.blade_parts(cls.layout)[0]

    def posed(self, driver, sweep):
        a = wc.arm(self.pane, self.layout, driver, sweep)
        return (wc.transform(self.spindle, a['pivot'], a['spindle']),
                wc.transform(self.blade, a['hinge'], a['blade']))

    def test_glass_contract(self):
        """The fitted grid is the pack's own windscreen, rows x shared column fractions."""
        np.testing.assert_allclose(self.grid, self.data['grid'], atol=1e-5)
        self.assertEqual(self.grid.shape, (6, 9, 3))
        # Every pack windscreen vertex lies on the fitted surface.
        x, s = self.pane.coords(self.front.reshape(-1, 3))
        back = self.pane.point(x, s)[0]
        self.assertLess(np.abs(back - self.front.reshape(-1, 3)).max(), 1e-3)
        # The seat view hides body/Glass, which is why the wet screen is separate.
        cabin = (pc.ASSETS / 'Cabin/CrossoverCabin.cs').read_text(encoding='utf8')
        self.assertIn('glass = body.Find("Glass").GetComponent<MeshRenderer>();', cabin)
        self.assertIn('glass.enabled = !active', cabin)

    def test_blade_lip_rides_the_glass(self):
        """Lip within -3.5 to +28 mm of the triangles at every sample, as the GT check allows."""
        lip = np.stack((np.zeros(21), np.linspace(-self.layout['half'], self.layout['half'], 21), np.zeros(21)), 1)
        worst = [math.inf, -math.inf]
        for driver in (True, False):
            for sweep in SWEEPS[::5]:
                a = wc.arm(self.pane, self.layout, driver, sweep)
                p = wc.transform(lip, a['hinge'], a['blade'])
                gap = hits(p + self.pane.out * .05, -self.pane.out, self.front) - .05
                self.assertTrue(np.isfinite(gap).all(), 'Blade lip off the windscreen')
                worst = [min(worst[0], gap.min()), max(worst[1], gap.max())]
        self.assertGreater(worst[0], -.0035, 'Lip sinks into the glass')
        self.assertLess(worst[1], .028, 'Lip lifts off the glass')

    def test_inside_pillars_and_header(self):
        for driver in (True, False):
            for sweep in SWEEPS:
                for part in self.posed(driver, sweep):
                    x, s = self.pane.coords(part)
                    self.assertGreater(self.pane.edge_margin(x, s).min(), .02, (driver, sweep))

    def test_clear_of_bodywork(self):
        """Nothing sits under the bonnet, pillars or header: no body skin within
        10 cm straight out from any arm or blade vertex."""
        for driver in (True, False):
            for sweep in SWEEPS[::10]:
                for part in self.posed(driver, sweep):
                    near = hits(part, self.pane.out, self.body)
                    self.assertTrue((near > .1).all(), (driver, sweep, near.min()))

    def test_linkages_never_touch(self):
        for sweep in SWEEPS:
            left = np.concatenate(self.posed(True, sweep))
            right = np.concatenate(self.posed(False, sweep))
            gap = np.linalg.norm(left[:, None] - right[None], axis=2).min()
            self.assertGreater(gap, .02, sweep)

    def test_seat_view(self):
        seat = self.data['seat']
        self.assertTrue(seat['sightlineClear'])
        self.assertGreater(seat['sweptShareMin'], .5)
        self.assertEqual(len(seat['poses']), len(seat['rims']) * 3 * 2)
        x, s = self.data['sightline']
        self.assertTrue(wc.swept(np.array([[x, s]]), self.layout['driver'], self.layout['driverLimit'],
                                 self.layout['hinge'], self.layout['half'])[0])

    def test_body_rotation_is_rigid(self):
        """Pitch and roll turn the eye and the wipers together (GtCabin.Aim)."""
        gt = (pc.ASSETS / 'Cabin/GtCabin.cs').read_text(encoding='utf8')
        self.assertIn('centre + rotation * (eye - Pivot)', gt)
        self.assertIn('rotation * Quaternion.Euler(', gt)

    def test_production_screen(self):
        self.assertTrue({'bladeL', 'bladeR', 'spindleL', 'spindleR', 'wetScreen'} <=
                        {b['part'] for b in self.pack})
        pane = next(b for b in wc.batches(self.pane, self.layout) if b['part'] == 'wetScreen')
        self.assertTrue((pane['colors'][:, 3] == 0).all())
        source = self.grid.reshape(-1, 3)
        np.testing.assert_allclose(pane['uvs'], np.stack(self.pane.coords(source), axis=1), atol=1e-6)
        centre = (source[22] + source[31]) * .5
        np.testing.assert_allclose(centre, [0, 1.1825, .7443], atol=2e-5)
        code = (pc.ASSETS / 'Atmosphere/ShowerField.cs').read_text()
        self.assertIn('1.1825f - .508f, .7443f', code)

    def test_scratch_pack(self):
        batches = wc.batches(self.pane, self.layout)
        parts = sorted(b['part'] for b in batches)
        self.assertEqual(parts, ['bladeL', 'bladeR', 'spindleL', 'spindleR', 'wetScreen'])
        screen = next(b for b in batches if b['part'] == 'wetScreen')
        P, N = screen['positions'], screen['normals']
        I = screen['indices'].reshape(-1, 3)
        face = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
        self.assertTrue(((face @ -self.pane.out) > 0).all(), 'Wet screen must face the driver')
        self.assertLess(sum(len(b['indices']) for b in batches) // 3, 400)


if __name__ == '__main__':
    unittest.main()
