"""Offline tests for picks.py. The selection rules use plain values; the last tests read committed files."""
import csv
import importlib.util
import io
import json
import unittest
from pathlib import Path

import picks

HERE = Path(__file__).resolve().parent


def eligible(**change):
    row = dict(status='lead', confidence='high', garage=False, osm_building='house', shared=False,
               touches=False, osm_iou=0.95, mismatch=0.5, diff=4.0)
    row.update(change)
    return row


def table(text):
    return list(csv.DictReader(io.StringIO(''.join(l for l in text.splitlines(True) if not l.startswith('#')))))


class Rules(unittest.TestCase):
    def test_eligible_row_has_no_reason(self):
        self.assertEqual(picks.decide(eligible()), [])
        self.assertEqual(picks.decide(eligible(diff=-3.0)), [])

    def test_each_exclusion(self):
        cases = {
            'shared_block': [dict(shared=True), dict(touches=True)],
            'disputed_footprint': [dict(confidence='medium'), dict(osm_iou=0.79),
                                   dict(osm_iou=None), dict(osm_iou=float('nan'))],
            'ground_mismatch': [dict(mismatch=2.01), dict(mismatch=None)],
            'small_difference': [dict(diff=2.99), dict(diff=-2.99), dict(diff=None)],
            'not_residential': [dict(osm_building='garage'), dict(osm_building='yes')],
            'garage': [dict(garage=True)],
            'held': [dict(status='hold')],
        }
        for reason, changes in cases.items():
            for change in changes:
                with self.subTest(change=change):
                    self.assertIn(reason, picks.decide(eligible(**change)))

    def test_held_garage_and_non_residential_stop_early(self):
        self.assertEqual(picks.decide(eligible(status='hold', mismatch=None, diff=None)), ['held'])
        self.assertEqual(picks.decide(eligible(garage=True, osm_building='garage', diff=0.1)),
                         ['garage', 'not_residential'])

    def test_ground_mismatch_uses_the_street_offset(self):
        scene = (40.0, 42.0, 43.0)
        lidar = (233.6, 235.6, 236.6)          # the same relief, 193.6 m higher
        self.assertAlmostEqual(picks.ground_mismatch(scene, lidar, 193.6), 0.0)
        lidar = (231.6, 235.6, 236.6)          # the lidar's low side is 2 m lower
        self.assertAlmostEqual(picks.ground_mismatch(scene, lidar, 193.6), 2.0)
        self.assertAlmostEqual(picks.ground_mismatch(scene, (234.6, 236.6, 237.6), 193.6), 1.0)

    def test_header_hash_ignores_comment_lines(self):
        body = 'target_id,top_m\n1,2.0\n'
        self.assertEqual(picks.header_hash('# a\n' + body), picks.header_hash('# b\n# c\n' + body))
        self.assertNotEqual(picks.header_hash(body), picks.header_hash(body.replace('2.0', '2.1')))
        with self.assertRaises(ValueError):
            picks.header_hash('# only a comment\n')

    def test_heights_table_needs_104_rows(self):
        text = (HERE / 'heights.csv').read_text(encoding='utf-8')
        self.assertEqual(len(picks.heights_table(text)), 104)
        with self.assertRaises(ValueError):
            picks.heights_table(text.rsplit('\n', 2)[0] + '\n')


class Committed(unittest.TestCase):
    def setUp(self):
        self.text = (HERE / 'picks.csv').read_text(encoding='utf-8')
        self.rows = table(self.text)
        self.heights = {r['target_id']: r for r in table((HERE / 'heights.csv').read_text(encoding='utf-8'))}

    def test_rows_follow_the_zone_and_hash(self):
        with (HERE.parent / 'Survey' / 'targets.csv').open(encoding='utf-8', newline='') as source:
            zone = [r['id'] for r in csv.DictReader(source) if r['zone'] == picks.ZONE]
        self.assertEqual(sorted(r['target_id'] for r in self.rows), sorted(zone))
        digest = picks.header_hash((HERE / 'heights.csv').read_text(encoding='utf-8'))
        self.assertIn(f'from its column header onward: {digest}', self.text)

    def test_picks_obey_the_rules(self):
        chosen = [r for r in self.rows if r['decision'] == 'pick']
        self.assertLessEqual(len(chosen), picks.MOST)
        for row in chosen:
            with self.subTest(row=row['target_id']):
                self.assertEqual(row['reasons'], '')
                self.assertEqual(row['status'], 'lead')
                self.assertEqual(row['confidence'], 'high')
                self.assertGreaterEqual(abs(float(row['diff_m'])), picks.SEVERAL_M)
                self.assertLessEqual(float(row['ground_mismatch_m']), picks.GROUND_M)
                self.assertIn(row['osm_building'], picks.RESIDENTIAL)
                self.assertGreaterEqual(float(row['osm_outline_iou']), picks.OUTLINE_IOU)
                self.assertEqual(row['top_m'], self.heights[row['target_id']]['top_m'])
                self.assertTrue(row['eye_y'])
        for row in self.rows:
            if row['decision'] != 'pick':
                self.assertTrue(row['reasons'], row['target_id'])

    def test_osm_snapshot_keeps_no_people(self):
        snapshot = json.loads((HERE / 'osm-ways.json').read_text(encoding='utf-8'))
        self.assertEqual(set(snapshot), {'source', 'license', 'read', 'ways'})
        for key, way in snapshot['ways'].items():
            self.assertEqual(set(way), {'way_id', 'version', 'timestamp', 'tags', 'nodes'})
            self.assertEqual(int(key), picks.WAY_BASE + way['way_id'])
            self.assertLessEqual(set(way['tags']), set(picks.TAGS))
            self.assertEqual(way['nodes'][0], way['nodes'][-1])


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ('numpy', 'shapely', 'PIL')),
                     'The generator needs NumPy, Shapely and Pillow')
class Current(unittest.TestCase):
    def test_picks_csv_is_current(self):
        lines, summary = picks.audit()
        self.assertEqual(picks.render(lines, summary), (HERE / 'picks.csv').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
