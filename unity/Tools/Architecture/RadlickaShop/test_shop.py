"""Regression tests for the Radlická hi-fi window (tasks 332–334). No network or archive needed."""
from __future__ import annotations

import json
import csv
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent
sys.path.insert(0, str(ARCH / 'RadlickaCorner'))
sys.path.insert(0, str(ARCH))

import numpy as np  # noqa: E402

import check_corner  # noqa: E402,F401  (puts Smichov on the path)
import buildings as B  # noqa: E402
from RadlickaShop import check_shop, evidence, shop  # noqa: E402

PRIVATE = ('name', 'brand', 'operator', 'phone', 'email', 'website', 'addr', 'user', 'uid', 'opening_hours')


def wall():
    a, b = (-193.966, -38.261), (-188.974, -70.431)   # the Radlická run of corner.STREET
    return B.Wall(a, b, defaultdict(B.Batch))


class Scene(unittest.TestCase):
    def test_bay_match(self):
        face = wall()
        self.assertTrue(shop.matches(face, 22.713, 27.221))
        self.assertFalse(shop.matches(face, 22.713 + .06, 27.221))
        self.assertFalse(shop.matches(face, 17.654, 22.163))   # the entrance bay next door
        self.assertEqual(shop.build(face, 0, 4, 3.5, 5.8, -.45), 0)
        self.assertNotIn('Showcase', face.batches)
        self.assertNotIn('ShopGlass', face.batches)

    def test_build_is_deterministic_and_exports(self):
        counts, colours = [], []
        for _ in range(2):
            face = wall()
            n = shop.build(face, 22.713, 27.221, 3.579, 5.919, -.45)
            counts.append(n)
            lit = face.batches['Showcase'].export(('t', 0), 'Showcase')
            glass = face.batches['ShopGlass'].export(('t', 0), 'ShopGlass')
            colours.append(lit['colors'].tobytes())
            self.assertEqual(lit['mode'], 'unlit')
            self.assertEqual(glass['mode'], 'glass')
            self.assertTrue((glass['colors'][:, 3] < 128).all())
            self.assertEqual(len(glass['indices']), 6)
            self.assertEqual(n, (len(lit['indices']) + len(glass['indices']))//3)
        self.assertEqual(counts[0], counts[1])
        self.assertEqual(colours[0], colours[1])

    def test_floor_up_ceiling_down_back_out(self):
        face = wall()
        s = shop.Scene(face, 22.713, 27.221, 3.579, 5.919, -.45)
        s.shell()
        t = check_shop.triangles_of(face.batches['Showcase'])
        n = check_shop.normals(t)
        loc = check_shop.local(face, t)
        out = np.array([face.tz, 0, -face.tx])
        floor = np.isclose(loc[..., 1], 3.579).all(1)
        ceiling = np.isclose(loc[..., 1], 5.919).all(1)
        back = np.isclose(loc[..., 2], -.45 - shop.DEEP).all(1)
        self.assertTrue((n[floor, 1] > .999).all() and floor.any())
        self.assertTrue((n[ceiling, 1] < -.999).all() and ceiling.any())
        self.assertTrue((n[back] @ out > .999).all() and back.any())


class Data(unittest.TestCase):
    def test_snapshot_has_categories_only(self):
        snap = json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))
        for row in snap['nodes'] + snap['history']:
            for key in row['tags']:
                self.assertFalse(key.startswith(PRIVATE), key)
            self.assertFalse(set(row) & {'user', 'uid', 'changeset'})

    def test_hifi_point_is_behind_the_bay(self):
        data = json.loads((HERE / 'evidence.json').read_text(encoding='utf-8'))
        row = next(r for r in data['points'] if r['node'] == 2822797865)
        self.assertEqual(row['category'], {'shop': 'hifi'})
        ends = row['bay']['ends_xz']
        for got, want in zip(ends, shop.BAY):
            self.assertLess(np.hypot(got[0]-want[0], got[1]-want[1]), shop.MATCH)
        self.assertEqual(data['hifi_first_tagged'], '2025-01-25')

    def test_results_current(self):
        stored = json.loads((HERE / 'shop.json').read_text(encoding='utf-8'))
        fresh = json.loads(json.dumps(check_shop.report(), ensure_ascii=False))
        self.assertEqual(stored, fresh)
        self.assertEqual(check_shop.problems(fresh), [])

    def test_evidence_current(self):
        stored = json.loads((HERE / 'evidence.json').read_text(encoding='utf-8'))
        self.assertEqual(stored, json.loads(json.dumps(evidence.report(), ensure_ascii=False)))

    def test_production_dispatch(self):
        _, control, _ = check_shop.bake(False)
        _, current, bay = check_shop.bake(True)
        self.assertEqual(bay.found, 1)
        self.assertEqual(set(current.batches)-set(control.batches), {'Showcase', 'ShopGlass'})
        self.assertEqual(len(control.batches['FacadeBays'].indices)-len(current.batches['FacadeBays'].indices), 2)
        self.assertFalse(control.radlicka['display_roofs'])
        roof, = current.radlicka['display_roofs']
        self.assertAlmostEqual(roof[2], shop.DEEP/2)
        self.assertAlmostEqual(roof[5], bay.transom)
        x, z = bay.face.xz((bay.left+bay.right)/2, bay.recess)
        self.assertAlmostEqual(np.hypot(roof[0]-x, roof[1]-z), shop.DEEP/2)
        with (B.RES/'Overhangs.csv').open(encoding='utf-8') as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows.count([f'{v:.6f}' for v in roof]), 1)


if __name__ == '__main__':
    unittest.main()
