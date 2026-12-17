"""Regression tests for the Radlická corner shell (tasks 203–205).

    python3 -I -m unittest discover -s unity/Tools/Architecture/RadlickaCorner -p 'test_*.py'

No network and no open-data archive is needed. measure.py's archive run is
checked separately with --check when the archives are present.
"""
from __future__ import annotations

import json
import math
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_corner as C  # noqa: E402
import corner  # noqa: E402
import measure  # noqa: E402

B = C.B


class Levels(unittest.TestCase):
    def test_measured_levels(self):
        data = json.loads((HERE / 'roof-levels.json').read_text(encoding='utf-8'))
        self.assertEqual(data['target_id'], corner.KEY)
        self.assertEqual(int(corner.KEY) - 2**45, data['osm_way'])
        self.assertEqual([lv['level_m'] for lv in data['levels']], [21.27, 25.17, 28.47])
        self.assertGreater(data['roof_cover'], .9)
        self.assertLess(abs(data['model_base_gap_m']), 1.0)

    def test_grouping(self):
        square = [[0, 0], [1, 0], [1, 1]]
        got = measure.group_levels([(10, 21.0, square), (20, 21.5, square), (3, 30, square), (40, 25, square)])
        self.assertEqual([g['level_m'] for g in got], [21.33, 25.0])
        self.assertEqual(got[0]['area_m2'], 30)

    def test_rows_fit_under_levels(self):
        for level in (21.27, 25.17, 28.47):
            rows = corner.rows(level)
            self.assertTrue(rows)
            self.assertLessEqual(rows[-1][1], level - corner.SPEC['parapet_min'] + 1e-9)
        self.assertEqual(len(corner.rows(25.17)), 6)   # seven mapped levels with the shop floor


class Fit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.house, cls.shape = C.city_house()

    def test_only_this_building(self):
        for record, shape in self.city.parcels[:40]:
            if record['id'] != corner.KEY:
                self.assertIsNone(corner.fit(object(), record['id']))

    def test_flat_low_roof(self):
        h = self.house
        self.assertEqual(h.rise, 0)
        self.assertAlmostEqual(h.top - h.base, 21.27)
        self.assertEqual(h.top, h.eaves)

    def test_street_edges_on_outline(self):
        spec = self.house.radlicka
        self.assertEqual(len(spec['edges']), sum(len(p) - 1 for p in corner.STREET.values()))
        line = self.shape.exterior
        for _, a, b in spec['edges']:
            for p in (a, b):
                self.assertLess(line.distance(B.Point(*p)), 1e-6)

    def test_street_faces_face_streets(self):
        roads = json.loads((C.DATA / 'roads.json').read_text(encoding='utf-8'))['features']
        named = {f['name']: B.LineString(f['xz']) for f in roads if f['name'] in ('Plzeňská', 'Radlická')}
        lines = {}
        for f in roads:
            if f['name'] in ('Plzeňská', 'Radlická') and len(f['xz']) > 1:
                lines.setdefault(f['name'], []).append(B.LineString(f['xz']))
        self.assertTrue(named)
        for name, street in (('plzenska', 'Plzeňská'), ('radlicka', 'Radlická')):
            a, b = max(((p, q) for n, p, q in self.house.radlicka['edges'] if n == name),
                       key=lambda e: math.dist(*e))
            face = B.Wall(a, b, defaultdict(B.Batch))
            mid = B.Point(*face.xz(face.length/2, 6))      # 6 m outward
            inner = B.Point(*face.xz(face.length/2, -6))   # 6 m inward
            near = min(l.distance(mid) for l in lines[street])
            far = min(l.distance(inner) for l in lines[street])
            self.assertLess(near, far, f'{name} does not face {street}')


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = C.measure()

    def test_report_current(self):
        stored = json.loads((HERE / 'corner-anchors.json').read_text(encoding='utf-8'))
        self.assertEqual(stored, json.loads(json.dumps(self.report, ensure_ascii=False)))

    def test_envelope(self):
        r = self.report
        self.assertLessEqual(r['max_outside_footprint_m'], .1)
        self.assertEqual(r['max_inside_neighbour_m'], 0.0)
        self.assertGreaterEqual(r['wall_cover_min'], .97)
        for level in (21.27, 25.17, 28.47):
            self.assertIn(level, r['flat_roof_levels_m'])

    def test_palace_neighbour_listed(self):
        self.assertIn(corner.NEIGHBOUR, self.report['neighbours'])

    def test_deterministic(self):
        a = self._arrays()
        b = self._arrays()
        self.assertEqual(a.keys(), b.keys())
        for k in a:
            self.assertTrue((a[k] == b[k]).all(), k)

    @staticmethod
    def _arrays():
        _, house, _, _, _ = C.drawn()
        return {m: C.triangles(b) for m, b in house.batches.items()}


if __name__ == '__main__':
    unittest.main()
