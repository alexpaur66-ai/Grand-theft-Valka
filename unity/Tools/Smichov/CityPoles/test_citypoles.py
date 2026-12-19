"""Run from unity/Tools/Smichov: python3 -m unittest discover -s CityPoles -p 'test_*.py'"""
import csv
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from data.projection import xz  # noqa: E402
from surfaces import OUTER  # noqa: E402

D = json.loads((HERE / 'placements.json').read_text())
P = D['placements']
SRC = {int(r['row']): r for r in csv.DictReader(open(HERE / 'ipr-poles-brackets.csv', encoding='utf-8'))}
PLACED = {'wire-anchor', 'tram-pole', 'facade-uplight'}


class CityPoles(unittest.TestCase):
    def test_every_row_matches_its_source(self):
        for p in P:
            r = SRC[int(p['source'].rsplit(' ', 1)[1])]
            self.assertEqual(p['source'].split()[1], r['ctmtp_kod'])
            x, z = xz(float(r['lon']), float(r['lat']))
            self.assertLess(math.hypot(x - p['x'], z - p['z']), .01)

    def test_counts_match_the_csv(self):
        for t, code in (('pole', '606010'), ('bracket', '606031'), ('plinth', '606580')):
            self.assertEqual(sum(p['type'] == t for p in P), sum(r['ctmtp_kod'] == code for r in SRC.values()))
        self.assertEqual(sum(D['counts'].values()), len(P))

    def test_only_defended_classes_are_placed_inside_the_play_area(self):
        for p in P:
            self.assertEqual(p['placed'], p['cls'] in PLACED)
            if p['placed']:
                self.assertTrue(OUTER[0] <= p['x'] <= OUTER[2] and OUTER[1] <= p['z'] <= OUTER[3])

    def test_unknown_use_is_never_placed_or_called_estimated_lamp(self):
        for p in P:
            if p['cls'] in ('unknown', 'wire-anchor-or-lamp'):
                self.assertFalse(p['placed'])

    def test_tram_poles_say_estimated(self):
        for p in P:
            if p['cls'] == 'tram-pole':
                self.assertIn('ESTIMATED', p['basis'])

    def test_triangle_budget(self):
        self.assertLess(153000 + D['triangles_added_estimate'], 200000)


if __name__ == '__main__':
    unittest.main()
