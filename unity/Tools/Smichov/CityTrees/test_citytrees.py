import csv
import sys
import unittest
from math import hypot
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import citytrees as ct  # noqa: E402


class CityTrees(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.report = ct.build()
        cls.placed = [o for o in cls.out if o['status'] == 'placed']

    def test_files_are_current(self):
        rows = list(csv.DictReader(open(HERE / 'placements.csv', encoding='utf-8')))
        self.assertEqual(len(rows), len(self.out))
        self.assertEqual(sum(r['status'] == 'placed' for r in rows), len(self.placed))

    def test_only_tree_code_is_placed(self):
        src = {f'ipr-{n:04d}': r['kod_vp'] for n, r in enumerate(csv.DictReader(open(ct.SOURCE, encoding='utf-8')))}
        self.assertTrue(all(src[o['id']] == ct.TREE_CODE for o in self.placed))

    def test_spacing(self):
        pts = [(o['x'], o['z']) for o in self.placed]
        for i, (a, b) in enumerate(pts):
            for c, d in pts[i + 1:]:
                self.assertGreaterEqual(hypot(a - c, b - d), ct.SPACING - .02)  # positions are rounded to 1 cm

    def test_no_pair_within_3_m_after_the_merge(self):
        # Dry run of the bake rule: drop the listed procedural trunks, keep every OSM tree.
        import json
        import shapely as sh
        rows = json.loads(ct.BASELINE.read_text())
        drop = {tuple(map(float, t.split(','))) for o in self.placed for t in o['drop_procedural_trunks'].split(';') if t}
        kept = [(r[0], r[1]) for r in rows if (round(r[0], 3), round(r[1], 3)) not in {(round(a, 3), round(b, 3)) for a, b in drop}]
        self.assertEqual(len(rows) - len(kept), self.report['procedural_trunks_to_drop'])
        tree = sh.STRtree([sh.Point(p) for p in kept])
        for o in self.placed:
            near = tree.query(sh.Point(o['x'], o['z']), predicate='dwithin', distance=ct.MERGE)
            self.assertEqual(len(near), 0, o['id'])

    def test_species_and_size_marked_design(self):
        self.assertTrue(all(o['species'].startswith('design') and o['size'].startswith('design') for o in self.placed))

    def test_baked_collisions_match_the_rule(self):
        import json
        baked = {(r[0], r[1]) for r in json.loads((ct.DATA / 'foliage-collisions.json').read_text())}
        base = json.loads(ct.BASELINE.read_text())
        drop = {tuple(round(float(v), 3) for v in t.split(',')) for o in self.placed for t in o['drop_procedural_trunks'].split(';') if t}
        for x, z, zone in base:
            self.assertEqual((x, z) in baked, (x, z) not in drop, (x, z, zone))


if __name__ == '__main__':
    unittest.main()
