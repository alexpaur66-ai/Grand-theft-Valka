"""Regression tests for the Anděl shop survey (tasks 263–265).

python3 -I -m unittest discover -s unity/Tools/Architecture/ShopSurvey -p 'test_*.py'
"""
import csv
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import canopy  # noqa: E402
import survey  # noqa: E402


def quiet(fn, *args):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return fn(*args)


class Survey(unittest.TestCase):
    def test_outputs_are_current(self):
        self.assertEqual(quiet(survey.main, ['--check']), 0)
        self.assertEqual(quiet(canopy.main, ['--check']), 0)

    def test_window_is_80_m(self):
        self.assertAlmostEqual(survey.WINDOW[1] - survey.WINDOW[0], 80.0)

    def test_street_walls_only(self):
        data = json.loads((HERE / 'survey.json').read_text(encoding='utf-8'))
        walls = {(f['building'], f['edge']) for f in data['frontages']}
        self.assertIn(('35184401000471', 1), walls)    # 232/4 south front
        self.assertIn(('35184401000472', 7), walls)    # 23/2 south front
        self.assertIn(('andel', 32), walls)            # Zlatý Anděl on Plzeňská
        self.assertNotIn(('35184754932174', 34), walls)  # party wall with the mall
        self.assertTrue(all(f['facing'] >= .3 for f in data['frontages']))

    def test_awning_panels_today(self):
        bays = json.loads((survey.ARCH / 'andel-bays.json').read_text(encoding='utf-8'))
        rows = survey.awning_panels(bays)
        self.assertEqual(sum(r['panels'] for r in rows), 13)
        self.assertEqual({r['edge'] for r in rows}, set(range(26, 33)))

    def test_tenants_land_on_expected_walls(self):
        data = json.loads((HERE / 'survey.json').read_text(encoding='utf-8'))
        by = {t['node']: t for t in data['tenants']}
        self.assertEqual((by[10162084948]['building'], by[10162084948]['edge']), ('andel', 32))
        self.assertEqual(by[317864100]['building'], '35184401000472')
        self.assertTrue(by[282741156].get('outside'))

    def test_osm_snapshot_has_no_names_or_contacts(self):
        pts = json.loads((HERE / 'osm-points.json').read_text(encoding='utf-8'))['points']
        for p in pts:
            for k in p['tags']:
                self.assertFalse(k.startswith(('name', 'brand', 'operator', 'email', 'contact',
                                               'phone', 'website', 'alt_name')), k)


class Canopy(unittest.TestCase):
    def setUp(self):
        self.report, self.mesh = canopy.build()

    def test_checks_pass(self):
        self.assertEqual(canopy.check(self.report), [])
        stripes, _ = canopy.build(True)
        self.assertEqual(canopy.check(stripes), [])

    def test_counts(self):
        p = self.report['proposed']
        self.assertEqual((p['canopies'], p['fascias'], p['triangles']), (1, 5, 22))
        self.assertEqual(self.report['today']['triangles'], 78)

    def test_canopy_west_of_column_only(self):
        col = 4.6
        for r in self.report['canopies']:
            self.assertEqual(r['edge'], 32)
            self.assertGreater(r['u0'], col + .27)
        self.assertEqual({f['edge'] for f in self.report['fascias']}, {28, 29, 30, 31, 32})

    def test_clearances(self):
        for r in self.report['canopies']:
            self.assertGreaterEqual(r['valance_bottom'], canopy.HEADROOM)
            self.assertGreaterEqual(r['behind_footprint'], 1.0)
            self.assertGreaterEqual(r['column_clearance'], .3)
            self.assertGreaterEqual(r['sign_clearance'], 0)

    def test_obj_faces_street_and_closes_both_ends(self):
        def dot_normal(points, indices, outward):
            a, b, c = (points[i] for i in indices)
            x, y, z = (v - u for u, v in zip(a, b))
            p, q, r = (v - u for u, v in zip(a, c))
            normal = (y*r-z*q, z*p-x*r, x*q-y*p)
            return sum(m*n for m, n in zip(normal, outward))

        outlines = canopy.ring()
        for striped in (False, True):
            report, mesh = canopy.build(striped)
            text = canopy.obj(mesh)
            if not striped:
                self.assertEqual((HERE / 'canopy.obj').read_text(encoding='utf8'), text)
            points = [tuple(map(float, line.split()[1:4])) for line in text.splitlines() if line.startswith('v ')]
            tris = [tuple(int(k)-1 for k in line.split()[1:]) for line in text.splitlines() if line.startswith('f ')]
            fascia = report['fascias']
            first = len(tris) - 2*len(fascia)
            for i, strip in enumerate(fascia):
                e = strip['edge']
                outward = canopy.frame(outlines[e], outlines[(e+1) % len(outlines)])['n']
                for tri in tris[first+2*i:first+2*i+2]:
                    self.assertGreater(dot_normal(points, tri, outward), 0, strip)
            e = report['canopies'][0]['edge']
            dx, dz = (b-a for a, b in zip(outlines[e], outlines[(e+1) % len(outlines)]))
            for i, tri in enumerate(tris[first-6:first]):
                self.assertGreater(dot_normal(points, tri, (-dx, 0, -dz) if i < 3 else (dx, 0, dz)), 0)

    def test_seen_on_approach(self):
        r = self.report['canopies'][0]
        self.assertIsNone(r['driver_out_s'])   # behind the driver leaving Anděl
        self.assertIsNotNone(r['driver_in_s'])
        self.assertEqual(len(r['cameras']), 3)

    def test_mesh_is_vertex_coloured_and_closed_in_plan(self):
        self.assertEqual(len(self.mesh.v), len(self.mesh.c))
        self.assertTrue(all(0 <= i < len(self.mesh.v) for t in self.mesh.t for i in t))
        ys = [v[1] for v in self.mesh.v]
        self.assertGreaterEqual(min(ys), canopy.HEADROOM)
        self.assertLessEqual(max(ys), canopy.H)


class Sources(unittest.TestCase):
    def test_every_source_has_rights_and_access_date(self):
        with open(HERE / 'sources.csv', newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 5)
        for r in rows:
            self.assertTrue(r['rights'] and r['accessed'] == '2026-12-17', r['key'])
            self.assertTrue(r['uncertainty'], r['key'])


if __name__ == '__main__':
    unittest.main()
