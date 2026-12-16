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
import study  # noqa: E402

HOSTS = {'commons.wikimedia.org', 'upload.wikimedia.org', 'api.panoramax.xyz',
         'www.openstreetmap.org', 'api.openstreetmap.org', 'www.geoportalpraha.cz'}


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.load()
        cls.refs = {r['id']: r for r in cls.data['references']}
        cls.views_text, cls.evidence_text = study.build()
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
                    self.assertTrue(set(photos) & set(row['proving_refs'].split()))

    def test_radlicka_face_seen_straight_from_the_junction(self):
        """R1 frames the whole Radlická face and the north end."""
        rows = {(v['ref'], v['wall']): v for v in self.views}
        for name in ('west wing, Radlická', 'west wing, north end on Ostrovského'):
            row = rows['R1', str(next(k for k, v in study.NAMES.items() if v == name))]
            self.assertEqual(float(row['seen']), 1.0)
            self.assertEqual(float(row['framed']), 1.0)

    def test_moved_cameras_are_reported(self):
        for row in self.views:
            self.assertLess(float(row['moved_m']), 20., row['ref'])

    def test_shell_values_match_domovy(self):
        """The study reads the present shell, not copied numbers."""
        f2 = next(r for r in self.evidence if r['id'] == 'F2')
        self.assertRegex(f2['ours'], r'^\d+ full window rows at a \d+\.\d+ m storey pitch')
        f7 = next(r for r in self.evidence if r['id'] == 'F7')
        self.assertIn('#' + study.domovy.PLASTER, f7['ours'])


if __name__ == '__main__':
    unittest.main()
