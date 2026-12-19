"""Tests for edge_houses.py. Offline; no Unity, no Ground.bytes, no BD3 or lidar downloads.

    python3 -I -m unittest discover -s unity/Tools/Smichov/EdgeHouses -p 'test_*.py'
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import edge_houses as eh


class DataTests(unittest.TestCase):
    def test_every_rule_in_check(self):
        self.assertEqual(eh.problems(), [])

    def test_records_are_rebuilt_byte_for_byte_from_the_snapshot(self):
        self.assertEqual(eh.RECORDS.read_text(encoding='utf-8'), eh.dump_records(eh.build_records()))

    def test_targets_and_snapshot_list_the_same_ways(self):
        snapshot = json.loads(eh.SNAPSHOT.read_text(encoding='utf-8'))
        self.assertEqual(set(snapshot['ways']), {row['way'] for row in eh.read_targets()})
        self.assertEqual(len(snapshot['ways']), 18)

    def test_the_two_approved_houses_are_promoted_with_their_addresses(self):
        rows = {row['way']: row for row in eh.read_targets()}
        self.assertEqual((rows['50215347']['action'], rows['50215347']['address']), ('promote', 'Na Konvářce 1/1753'))
        self.assertEqual((rows['50215353']['action'], rows['50215353']['address']), ('promote', 'Na Konvářce 2/1732'))
        self.assertEqual({r['id'] for r in json.loads(eh.RECORDS.read_text(encoding='utf-8'))} >= {
            '35184422304179', '35184422304185'}, True)

    def test_promoted_json_lists_the_promote_rows(self):
        ids = json.loads(eh.PROMOTED.read_text(encoding='utf-8'))
        self.assertEqual(ids, eh.promoted_ids())
        self.assertEqual(len(ids), 5)
        self.assertLessEqual(set(ids), {r['id'] for r in json.loads(eh.RECORDS.read_text(encoding='utf-8'))})

    def test_holds_and_stays_are_not_records(self):
        ids = {r['id'] for r in json.loads(eh.RECORDS.read_text(encoding='utf-8'))}
        for row in eh.read_targets():
            if row['action'] in ('hold', 'stay'):
                self.assertNotIn(eh.game_id(row['way']), ids)
            self.assertTrue(row['note'], f'way {row["way"]} needs a reason')

    def test_buildings_json_holds_none_or_all_of_the_records(self):
        present = {r['id'] for r in json.loads(eh.BUILDINGS.read_text(encoding='utf-8'))}
        wanted = {r['id'] for r in json.loads(eh.RECORDS.read_text(encoding='utf-8'))}
        self.assertIn(len(present & wanted), (0, len(wanted)))


class RuleTests(unittest.TestCase):
    def test_tile_height_rule(self):
        self.assertEqual(eh.tile_height({'building:levels': '1'}), 5.0)
        self.assertEqual(eh.tile_height({'building:levels': '4'}), 14.0)
        self.assertEqual(eh.tile_height({}), 0)
        self.assertEqual(eh.tile_height({'building:levels': 'x'}), 0)

    def test_outline_is_open_ccw_and_rounded(self):
        # A 10 m by 8 m rectangle near the first OSM point at Anděl, written clockwise.
        lat, lon = 50.072006, 14.403841
        dlat, dlon = 8 / 111200, 10 / 71500
        ring = [[lat, lon], [lat + dlat, lon], [lat + dlat, lon + dlon], [lat, lon + dlon], [lat, lon]]
        flat = eh.outline(ring)
        self.assertEqual(len(flat), 8)
        self.assertTrue(eh.shape({'outline': flat}).exterior.is_ccw)
        self.assertAlmostEqual(eh.shape({'outline': flat}).area, 80, delta=1.5)
        self.assertTrue(all(round(v, 3) == v for v in flat))

    def test_open_or_tiny_rings_are_refused(self):
        with self.assertRaises(SystemExit):
            eh.outline([[50.0, 14.4], [50.0001, 14.4], [50.0001, 14.4001]])

    def test_garage_with_top_skip_gets_no_model_row(self):
        rows = eh.model_rows()
        ids = {row[0] for row in rows}
        self.assertNotIn('35184422304175', ids)
        self.assertEqual(len(ids), 3)
        for _id, top, eave, source in rows:
            self.assertGreaterEqual(float(top), 2.0)
            if eave:
                self.assertLess(float(eave), float(top))


class ApplyTests(unittest.TestCase):
    def test_apply_on_a_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            copies = {}
            for name, source in (('buildings', eh.BUILDINGS), ('sites', eh.SITES), ('heights', eh.MODEL_HEIGHTS)):
                copies[name] = tmp / source.name
                shutil.copy(source, copies[name])
            # Work from the state before the bake even when the tree is already baked.
            ours = {r['id'] for r in json.loads(eh.RECORDS.read_text(encoding='utf-8'))}
            kept = [r for r in json.loads(copies['buildings'].read_text(encoding='utf-8')) if r['id'] not in ours]
            copies['buildings'].write_text(eh.dump_records(kept), encoding='utf-8')
            lines = [l for l in copies['heights'].read_text(encoding='utf-8').splitlines(True)
                     if not l.endswith('EdgeHouses/edge-tops.csv\n')]
            copies['heights'].write_text(''.join(lines), encoding='utf-8')
            before = {r['id'] for r in json.loads(copies['buildings'].read_text(encoding='utf-8'))}
            sites_before = len(json.loads(copies['sites'].read_text(encoding='utf-8')))
            with mock.patch.object(eh, 'BUILDINGS', copies['buildings']), \
                    mock.patch.object(eh, 'SITES', copies['sites']), \
                    mock.patch.object(eh, 'MODEL_HEIGHTS', copies['heights']):
                eh.apply()
            after = json.loads(copies['buildings'].read_text(encoding='utf-8'))
            self.assertEqual(len(after), len(before) + 8)
            self.assertEqual([r['id'] for r in after], sorted(r['id'] for r in after))
            self.assertTrue(all(r['kind'] == 'building' and r['minHeight'] == 0 for r in after))
            # The promoted blocks stay in the site list: removing them would renumber later Ground rows.
            self.assertEqual(len(json.loads(copies['sites'].read_text(encoding='utf-8'))), sites_before)
            rows = [line for line in copies['heights'].read_text(encoding='utf-8').splitlines()
                    if line.endswith('EdgeHouses/edge-tops.csv')]
            self.assertEqual(len(rows), 3)
            with mock.patch.object(eh, 'BUILDINGS', copies['buildings']), \
                    mock.patch.object(eh, 'SITES', copies['sites']):
                self.assertEqual(eh.problems(), [])   # the folder stays valid as provenance after the bake
            # A second run on the changed copy must refuse: the ids are already there.
            with mock.patch.object(eh, 'BUILDINGS', copies['buildings']), \
                    mock.patch.object(eh, 'SITES', copies['sites']), \
                    mock.patch.object(eh, 'MODEL_HEIGHTS', copies['heights']):
                with self.assertRaises(SystemExit):
                    eh.apply()


if __name__ == '__main__':
    unittest.main()
