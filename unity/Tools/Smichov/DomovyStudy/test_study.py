"""Checks for the Ženské domovy west elevation study.

    python3 -m unittest discover -s unity/Tools/Smichov/DomovyStudy -v
"""
import csv
from datetime import date
import io
from pathlib import Path
import sys
import unittest
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
import shapely as sh

import study  # noqa: E402
import surfaces  # noqa: E402

HOSTS = {'commons.wikimedia.org', 'upload.wikimedia.org', 'api.panoramax.xyz',
         'www.openstreetmap.org', 'api.openstreetmap.org', 'www.geoportalpraha.cz'}


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.load()
        cls.refs = {r['id']: r for r in cls.data['references']}
        _, cls.layer = study.domovy.generate()
        views = study.sight(cls.layer)
        cls.views_text = study.table(views)
        cls.evidence_text = study.table(study.evidence(views, study.shell(cls.layer)))
        cls.views = list(csv.DictReader(io.StringIO(cls.views_text)))
        cls.evidence = list(csv.DictReader(io.StringIO(cls.evidence_text)))

    def test_outputs_current(self):
        self.assertEqual(study.VIEWS.read_text(encoding='utf-8'), self.views_text)
        self.assertEqual(study.EVIDENCE.read_text(encoding='utf-8'), self.evidence_text)

    def test_references_traceable(self):
        for ref in self.data['references']:
            with self.subTest(ref=ref['id']):
                self.assertIn(ref['licence'], study.LICENCES)
                self.assertTrue(ref['author'])
                for key in ('page', 'file'):
                    if ref[key]:
                        self.assertEqual(urlparse(ref[key]).scheme, 'https')
                        self.assertIn(urlparse(ref[key]).hostname, HOSTS)
                year, month, *day = map(int, ref['date'].split('-'))
                self.assertLessEqual(date(year, month, day[0] if day else 1), date(2026, 12, 16))
                if ref['kind'] == 'photo':
                    self.assertTrue(0 <= ref['heading'] < 360)

    def test_no_images_committed(self):
        found = [p.name for p in HERE.iterdir()
                 if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff')]
        self.assertEqual(found, [])

    def test_findings_cited_and_classified(self):
        ids = [f['id'] for f in self.data['findings']]
        self.assertEqual(len(ids), len(set(ids)))
        for f in self.data['findings']:
            with self.subTest(finding=f['id']):
                self.assertIn(f['status'], study.STATUSES)
                self.assertTrue(f['refs'])
                self.assertTrue(set(f['refs']) <= set(self.refs))
                self.assertTrue(f['wall'] is None or f['wall'] in study.WALLS)

    def test_each_wall_finding_has_a_view_that_sees_the_wall(self):
        for row in self.evidence:
            with self.subTest(finding=row['id']):
                self.assertTrue(row['proving_refs'], 'no cited reference sees this wall')
                photos = [r for r in row['refs'].split() if self.refs[r]['kind'] == 'photo']
                if row['wall'] and photos:
                    cited = set(photos) & set(row['proving_refs'].split())
                    self.assertTrue(cited)
                    for ref in cited:
                        view, = [v for v in self.views if v['ref'] == ref and v['name'] == row['wall']]
                        self.assertGreater(float(view['framed']), 0., ref)

    def test_out_of_frame_wall_cannot_support_a_photo_finding(self):
        # Simulate two clear sight lines outside the cameras’ fields of view.
        views = study.sight(self.layer)
        for v in views:
            if v['wall'] == 16:
                v['framed'] = 0.
        row, = [r for r in study.evidence(views, study.shell(self.layer)) if r['id'] == 'F9']
        self.assertEqual(row['proving_refs'], '')

    def test_radlicka_face_seen_straight_from_the_junction(self):
        """R1 frames the whole Radlická face and the north end."""
        rows = {(v['ref'], v['wall']): v for v in self.views}
        for name in ('west wing, Radlická', 'west wing, north end on Ostrovského'):
            row = rows['R1', str(next(k for k, v in study.NAMES.items() if v == name))]
            self.assertEqual(float(row['seen']), 1.0)
            self.assertEqual(float(row['framed']), 1.0)

    def test_p1_frames_the_court_wall_only(self):
        views = {int(v['wall']): float(v['framed']) for v in self.views if v['ref'] == 'P1'}
        self.assertEqual(views, {17: 0., 16: 0., 15: 1., 10: 0.})
        court, = [r for r in self.evidence if r['id'] == 'F13']
        self.assertEqual(court['wall'], study.NAMES[15])
        self.assertEqual(court['proving_refs'], 'P1')

    def test_door_bearings_after_camera_shifts(self):
        cameras = {r['id']: (r['heading'], eye) for r, eye, _ in study.cameras(self.data)}

        def angle(ref, point):
            heading, eye = cameras[ref]
            return study.offset(study.bearing(np.asarray(point)-eye), heading)

        node, = study.domovy.feature('main entrance')
        self.assertAlmostEqual(angle('R3', node['xz']), -25.54, delta=.01)
        self.assertAlmostEqual(angle('R4', node['xz']), 29.50, delta=.01)
        face, u = self.layer.entrance()
        edges = [angle('R4', face.xz(u+d, study.portal.DOOR_D))
                 for d in (-study.portal.DOOR_HALF, study.portal.DOOR_HALF)]
        self.assertLess(min(edges), study.HALF_ANGLE)
        self.assertGreater(max(edges), study.HALF_ANGLE)
        door, = [b for b in self.layer.bays if b.face == 17 and b.kind == 'door']
        for d in (door.u0, door.u1):
            self.assertLess(abs(angle('R1', self.layer.body[17].xz(d, .05))), study.HALF_ANGLE)

    def test_lawn_against_installed_ground(self):
        lawn = sh.Polygon(self.refs['O1']['outline'])
        ground = self.layer.ground
        hit = ground.tree.query(lawn, predicate='intersects')
        paved = ground.shapes[hit[ground.kinds[hit] == 2]]
        pavement = sh.intersection(lawn, sh.union_all(paved))
        self.assertAlmostEqual(pavement.area, 125.28, delta=.02)
        grass = ground.shapes[hit[ground.kinds[hit] == 3]]
        self.assertAlmostEqual(sh.intersection(lawn, sh.union_all(grass)).area, 456.39, delta=.02)
        body = sh.Polygon([face.a for face in self.layer.body])
        route = surfaces.samples()
        urban = sh.LineString(route[route[:, 0] <= 590][:, [1, 3]])
        self.assertLess(body.distance(urban), 52)
        buffer = body.buffer(2.85, quad_segs=2, join_style='mitre')
        self.assertAlmostEqual(pavement.intersection(buffer).area, 124.65, delta=.02)
        self.assertLess(lawn.intersection(surfaces.radlicka_apron()).area, .04)

    def test_moved_cameras_are_reported(self):
        for row in self.views:
            self.assertLess(float(row['moved_m']), 20., row['ref'])

    def test_shell_values_match_domovy(self):
        """The study reads the present shell, not copied numbers."""
        f2 = next(r for r in self.evidence if r['id'] == 'F2')
        self.assertRegex(f2['ours'], r'^\d+ full window rows at a \d+\.\d+ m storey pitch')
        f7 = next(r for r in self.evidence if r['id'] == 'F7')
        self.assertIn('#' + study.domovy.PLASTER, f7['ours'])
        self.assertIn('#' + study.domovy.PANEL, f7['ours'])

    def test_findings_describe_the_installed_west_wing(self):
        findings = {row['id']: row['ours'] for row in self.evidence}
        self.assertIn('window and one panel', findings['F3'])
        self.assertIn('4 and 3', findings['F4'])
        self.assertIn('57 ribbon panes', findings['F5'])
        self.assertIn('3.0 m', findings['F12'])
        self.assertIn('205 mm', findings['F12'])
        self.assertNotIn('canopy', findings['F12'])


if __name__ == '__main__':
    unittest.main()
