"""Checks on outer-heights.csv and its importer. No model sheets needed: run by hand,
python3 -I -B -m unittest discover -s unity/Tools/OuterHeights -p 'test_*.py'"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply  # noqa: E402
import measure  # noqa: E402


class OuterHeights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.records = apply.read_table(), apply.read_records()
        cls.by_id = {r['id']: r for r in cls.rows}

    def test_one_row_per_outline_with_its_tile_height(self):
        self.assertEqual([r['id'] for r in self.rows], sorted(r['id'] for r in self.records))
        for record in self.records:
            self.assertEqual(float(self.by_id[record['id']]['tile_height_m']), float(record['height']))

    def test_sites_file_round_trips(self):
        self.assertEqual(apply.encode(self.records), apply.SITES.read_bytes())

    def test_every_proposal_follows_the_rule(self):
        for r in self.rows:
            if not r['proposed_height_m']:
                continue
            tile, new = float(r['tile_height_m']), float(r['proposed_height_m'])
            self.assertEqual(r['status'], 'lead')
            self.assertIn(r['rule'], ('raise', 'fills a missing tile height'))
            self.assertTrue(tile == 0 or new - tile > 1.0, r['id'])
            self.assertAlmostEqual(new, float(r['bd3_median_top_m']), places=1)
            self.assertLessEqual(new, float(r['bd3_max_top_m']) + 1e-9)
            self.assertTrue(measure.LOWEST <= new <= measure.HIGHEST)

    def test_held_and_surveyed_outlines_stay(self):
        for r in self.rows:
            if r['rule'].startswith('held') or r['id'] in measure.SURVEYED or r['status'] != 'lead':
                self.assertEqual(r['proposed_height_m'], '', r['id'])
        for key in measure.SURVEYED:
            self.assertEqual(self.by_id[key]['status'], 'surveyed elsewhere')

    def test_patch_changes_only_heights(self):
        new = apply.patched(self.records, apply.proposals(self.rows))
        for old, after in zip(self.records, new):
            self.assertEqual({k: v for k, v in old.items() if k != 'height'},
                             {k: v for k, v in after.items() if k != 'height'})
        self.assertEqual(sum(a['height'] != o['height'] for o, a in zip(self.records, new)),
                         len(apply.proposals(self.rows)) - sum(
                             float(self.by_id[k]['tile_height_m']) == v for k, v in apply.proposals(self.rows).items()))

    def test_unknown_proposal_is_refused(self):
        with self.assertRaises(ValueError):
            apply.patched(self.records, {'0': 12.0})

    def test_propose_rule(self):
        found = lambda top: dict(median=top)  # noqa: E731
        self.assertEqual(measure.propose(10, found(18.04), 400), (18.0, 'raise'))
        self.assertEqual(measure.propose(0, found(9.0), 400), (9.0, 'fills a missing tile height'))
        self.assertEqual(measure.propose(10, found(10.9), 400)[0], None)
        self.assertEqual(measure.propose(10, found(5.0), 400), (None, 'held: measured lower than the tile'))
        self.assertEqual(measure.propose(1, found(47.0), 33)[1], 'held: tall roof on a small footprint')
        self.assertEqual(measure.propose(10, None, 400), (None, 'no measurement'))


if __name__ == '__main__':
    unittest.main()
