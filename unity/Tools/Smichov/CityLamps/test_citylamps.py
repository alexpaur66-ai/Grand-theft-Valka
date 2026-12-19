"""Run from unity/Tools/Smichov: python3 -m unittest discover -s CityLamps -p 'test_*.py'"""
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
SOURCE = {int(r['row']): r for r in csv.DictReader(open(HERE / 'ipr-lamps-signals.csv', encoding='utf-8'))}
STATUS = {'new', 'duplicate-existing', 'duplicate-pending-384', 'inside-building-outline',
          'merged-second-head', 'outside-play-area'}


class CityLamps(unittest.TestCase):
    def test_every_row_has_a_source_and_matches_it(self):
        for p in P:
            row = int(p['source'].rsplit(' ', 1)[1])
            r = SOURCE[row]
            self.assertEqual(p['source'].split()[1], r['ctmtp_kod'])
            x, z = xz(float(r['lon']), float(r['lat']))
            self.assertLess(math.hypot(x - p['x'], z - p['z']), .01)
            self.assertIn(p['status'], STATUS)

    def test_counts_match_the_csv(self):
        self.assertEqual(sum(p['kind'] == 'lamp' for p in P), sum(r['ctmtp_kod'] == '606560' for r in SOURCE.values()))
        self.assertEqual(sum(p['kind'] == 'signal' for p in P), sum(r['ctmtp_kod'] == '605250' for r in SOURCE.values()))
        self.assertEqual(sum(D['counts'].values()), len(P))

    def test_new_points_are_inside_the_play_area_and_clear_of_existing(self):
        p_new = [p for p in P if p['status'] == 'new']
        self.assertGreater(len(p_new), 600)
        for p in p_new:
            self.assertTrue(OUTER[0] <= p['x'] <= OUTER[2] and OUTER[1] <= p['z'] <= OUTER[3])
            lim = D['params']['LAMP_DUP_M' if p['kind'] == 'lamp' else 'SIGNAL_DUP_M']
            self.assertGreaterEqual(p['nearest_existing_m'], lim)

    def test_new_lamps_are_not_stacked(self):
        lamps = [p for p in P if p['status'] == 'new' and p['kind'] == 'lamp']
        lim = D['params']['MERGE_M']
        for i, a in enumerate(lamps):
            for b in lamps[i + 1:]:
                self.assertGreaterEqual(math.hypot(a['x'] - b['x'], a['z'] - b['z']), lim)

    def test_fit_dry_run_stays_in_triangle_budget(self):
        f = json.loads((HERE / 'fit.json').read_text())
        self.assertEqual(f['lamps_tried'], D['counts']['lamp/new'])
        self.assertLess(124222 + f['triangles_added'], 200000)   # fixtures.py validate() cap


if __name__ == '__main__':
    unittest.main()
