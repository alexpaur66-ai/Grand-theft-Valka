"""Checks for the lowered-kerb study. Run from the repository root:

    python3 -m unittest unity/Tools/Smichov/KerbRamps/test_kerb_ramps.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import kerb_ramps as kr  # noqa: E402
import tactile  # noqa: E402
from geometry import elevation  # noqa: E402


class KerbRamps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence, cls.text = kr.build()
        cls.doc = json.loads(cls.text)
        cls.ramps = [r for s in cls.doc['sites'] if s['chosen'] for r in s['ramps'] if r['usable']]
        cls.nodes = {n['id']: n for n in kr.load()['nodes']}

    def test_outputs_current(self):
        self.assertEqual((HERE / 'evidence.csv').read_text(encoding='utf-8'), self.evidence)
        self.assertEqual((HERE / 'ramps.json').read_text(encoding='utf-8'), self.text)

    def test_a_few_examples_each_from_a_tagged_node(self):
        chosen = [s for s in self.doc['sites'] if s['chosen']]
        self.assertTrue(2 <= len(chosen) <= 4)
        for r in self.ramps:
            node = self.nodes[r['node']]
            self.assertEqual(node['tags'].get('barrier'), 'kerb')
            self.assertEqual(node['tags']['kerb'], r['kind'])
            self.assertIn(r['kind'], kr.LIP)

    def test_no_curb_cut_without_a_tag(self):
        # Na Konvářce service roads have no kerb tag, so nothing is built there.
        self.assertTrue(self.doc['konvarce_service_roads_not_built'])
        for r in self.ramps:
            self.assertGreater(r['z'], -100, 'only the Anděl stretch has tagged kerbs')

    def test_grade_and_landing(self):
        for r in self.ramps:
            self.assertLessEqual(r['grade'], kr.GRADE + 1e-6)
            self.assertLessEqual(r['depth_m'] + kr.LANDING, r['available_m'] + 1e-6)
            self.assertLessEqual(r['cross_fall'], .05, 'kerb line falls steeply across the opening')

    def test_kerb_tape_seams(self):
        for lip in kr.LIP.values():
            along = np.arange(-4, 4.0001, .01)
            fascia, cap = kr.kerb_heights(along, lip)
            outside = np.abs(along) >= kr.WIDTH / 2 + kr.TAPER
            np.testing.assert_allclose(cap[outside], kr.CAP)
            np.testing.assert_allclose(fascia[outside], kr.FASCIA)
            self.assertLess(np.abs(np.diff(cap)).max(), .002, 'step inside the taper')
            self.assertAlmostEqual(float(cap[np.argmin(np.abs(along))]), lip)
            self.assertTrue((fascia <= cap).all())

    def test_pavement_meets_production_heights(self):
        for r in self.ramps:
            t, n, p = np.array(r['tangent']), np.array(r['normal']), np.array([r['x'], r['z']])
            span = kr.WIDTH / 2 + kr.TAPER
            for a in np.linspace(-span, span, 41):
                q = p + a * t + r['depth_m'] * n
                self.assertAlmostEqual(kr.pavement_height(r, *q), kr.CURB, places=4)  # 0.1 mm after rounding the stored frame
            for b in np.linspace(0, r['depth_m'], 21):
                for s in (-1, 1):
                    q = p + s * span * t + b * n
                    self.assertAlmostEqual(kr.pavement_height(r, *q), kr.CURB, places=4)  # 0.1 mm after rounding the stored frame
            # Centre line rises monotonically at no more than the stated grade.
            b = np.linspace(kr.CAP_WIDTH, r['depth_m'], 50)
            h = np.array([kr.pavement_height(r, *(p + v * n)) for v in b])
            self.assertTrue((np.diff(h) >= -1e-9).all())
            self.assertLessEqual(np.diff(h).max() / (b[1] - b[0]), kr.GRADE + 1e-4)

    def test_gt_and_walking(self):
        for r in self.ramps:
            self.assertLess(r['lip_m'], kr.RIGID_STOP, 'lip above the GT rigid stop')
            self.assertLessEqual(r['lip_m'], .03, 'lip too high for a wheel or a cane')

    def test_drainage_and_tactile(self):
        strips = list(tactile.platforms().values())
        for r in self.ramps:
            self.assertFalse(r['ponding'], f"opening at node {r['node']} is a low point")
            foot = sh.Polygon(r['footprint'])
            for s in strips:
                self.assertGreater(foot.distance(s), .5, 'overlaps a tram platform tactile strip')

    def test_opening_clear_of_baked_walls(self):
        sites = {i: sh.Polygon(r['footprint']) for i, r in enumerate(self.ramps)}
        _, walls = tactile.ground(sites)
        for i, r in enumerate(self.ramps):
            t, n, p = np.array(r['tangent']), np.array(r['normal']), np.array([r['x'], r['z']])
            h = kr.WIDTH / 2
            opening = sh.Polygon([p - h * t, p + h * t, p + h * t + r['depth_m'] * n, p - h * t + r['depth_m'] * n])
            self.assertFalse(sh.intersects(opening, walls).any(), f"baked wall in opening at node {r['node']}")

    def test_far_from_hill_garage(self):
        # The #204 garage and its driveway are on Pod Děvínem, z < -1500.
        for r in self.ramps:
            self.assertGreater(r['z'], -1500)

    def test_pavement_starts_at_cap_height(self):
        # Review follow-up: the pavement used to begin 15.8 mm above the cap.
        for r in self.ramps:
            t, n, p = np.array(r['tangent']), np.array(r['normal']), np.array([r['x'], r['z']])
            for a in np.linspace(-kr.WIDTH / 2 - kr.TAPER, kr.WIDTH / 2 + kr.TAPER, 41):
                _, cap = kr.kerb_heights(a, r['lip_m'])
                q = p + a * t + (kr.CAP_WIDTH + 1e-6) * n
                self.assertAlmostEqual(kr.pavement_height(r, *q), min(kr.CURB, float(cap)), places=4)

    def test_scratch_bake_shared_heights(self):
        # All four openings: the cap's back row and the first pavement row share
        # x, z and height; the far row and both wings sit on production pavement.
        with tempfile.TemporaryDirectory() as d:
            meshes = kr.bake(d)
        report = kr.seams(meshes)
        self.assertEqual(len(report), 4)
        for s in report:
            self.assertLess(s['xz_mismatch_m'], 1e-9)
            self.assertLess(s['opening_gap_m'], 1e-4, f"cap/pavement step at node {s['node']}")
            # Beside the opening only the production cap upstand (14.8 - 14 cm) remains.
            self.assertLessEqual(s['upstand_m'], kr.CAP - kr.CURB + 1e-4)
        for m in meshes:
            g = np.array(m['pavement'])
            for row in (g[-1], g[:, 0], g[:, -1]):
                ground = np.array([elevation(x, z) for x, z in row[:, :2]])
                np.testing.assert_allclose(row[:, 2] - ground, kr.CURB, atol=1e-4)

    def test_scratch_bake(self):
        with tempfile.TemporaryDirectory() as d:
            meshes = kr.bake(d)
            self.assertEqual(len(meshes), len(self.ramps))
            for m in meshes:
                k = np.array(m['kerb'])
                for end in (0, -1):
                    x, z = k[end, 2, 0], k[end, 2, 1]
                    self.assertAlmostEqual(k[end, 2, 2] - elevation(x, z), kr.CAP, places=4)
                    x, z = k[end, 0, 0], k[end, 0, 1]
                    self.assertAlmostEqual(k[end, 0, 2] - elevation(x, z), kr.FASCIA, places=4)
                g = np.array(m['pavement'])
                self.assertTrue(np.isfinite(g).all())


if __name__ == '__main__':
    unittest.main()
