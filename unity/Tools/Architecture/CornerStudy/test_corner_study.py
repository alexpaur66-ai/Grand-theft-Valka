"""Tests for the Anděl corner study (tasks 131–133).

    python3 -I -m unittest discover -s unity/Tools/Architecture/CornerStudy -p 'test_*.py'

They need the Smíchov generator's Python dependencies (numpy, shapely 2.2,
Pillow) and read only files already in the repository.
"""
from __future__ import annotations

import csv
import json
import math
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
sys.path.insert(0, str(HERE))

import buildings as B  # noqa: E402
import check_palace  # noqa: E402
import integration  # noqa: E402
import palace  # noqa: E402
import visibility  # noqa: E402


def batch_tris(building):
    return sum(len(b.indices) for b in building.batches.values())


class Layout(unittest.TestCase):
    def test_rows_fill_the_generator_height(self):
        rows = palace.rows(None)
        self.assertEqual(len(rows), 5)
        self.assertAlmostEqual(rows[0][0], palace.SPEC['ground'])
        self.assertAlmostEqual(rows[-1][1], 20.0, places=6)

    def test_mullion_module(self):
        for length in (palace.math.dist(*palace.FRONT), palace.math.dist(*palace.RETURN)):
            ms = palace.mullions(length)
            self.assertAlmostEqual(ms[0], 0)
            self.assertAlmostEqual(ms[-1], length)
            gaps = {round(b - a, 6) for a, b in zip(ms, ms[1:])}
            self.assertEqual(len(gaps), 1)
            self.assertTrue(1.2 <= gaps.pop() <= 1.5)

    def test_columns_inside_the_front(self):
        cols = palace.columns(palace.math.dist(*palace.FRONT))
        self.assertEqual(len(cols), palace.SPEC['columns'] + 1)
        r = palace.SPEC['column_radius']
        self.assertGreater(cols[0] - r, 0)

    def test_other_buildings_are_untouched(self):
        class Fake:
            pass
        self.assertIsNone(palace.fit(Fake(), '35184402724386'))


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.new = integration.house()
        cls.report = check_palace.measure()

    def test_hooks_skip_only_the_two_street_walls(self):
        spec = self.new.palace
        owned = [f for f, *_ in B.Building.descriptors(self.new) if palace.owns(spec, f)]
        self.assertEqual(len(owned), 2)
        self.assertEqual(len(list(self.new.regular_walls())), len(self.new.descriptors()) - 2)

    def test_whole_building_exports_like_the_bake(self):
        for material, batch in self.new.batches.items():
            batch.export(('test', 0), material)
        self.assertNotIn(B.TILE, {m for m, b in self.new.batches.items() if b.indices})

    def test_neighbours_bake_identically(self):
        """Wiring palace.py changes no other footprint and no random stream elsewhere."""
        for key in ('35184402724386', '35184380200009'):
            _, plain = integration.house(key, integrated=False)
            _, wired = integration.house(key, integrated=True)
            self.assertIsNone(wired.palace)
            for material in set(plain.batches) | set(wired.batches):
                self.assertEqual(plain.batches[material].points, wired.batches[material].points)
                self.assertEqual(plain.batches[material].colors, wired.batches[material].colors)

    def test_envelope_and_clearances(self):
        r = self.report
        self.assertLessEqual(r['max_outside_footprint_m'], palace.SPEC['mullion_out'] + .02)
        self.assertEqual(r['max_inside_neighbour_m'], 0)
        self.assertGreater(min(c[0] for c in r['collision_clearance_m']), 1.0)
        # The nearest fixture is 1.431 m from the wall, measured to its
        # collision circle. The projecting mullions reduce that clearance.
        self.assertAlmostEqual(r['collision_clearance_m'][0][0], 1.431 - palace.SPEC['mullion_out'], places=3)
        self.assertGreater(r['nearest_sidewalk_line_m'][0][0], 1.0)
        self.assertLess(r['triangles_added'], 4000)

    def test_anchors_match_the_mapped_outline(self):
        a = self.report['anchors']['front']
        self.assertAlmostEqual(a['length_m'], 47.116, places=2)
        self.assertEqual(len(a['columns']), palace.SPEC['columns'] + 1)
        x0, _, z0 = a['start']
        self.assertAlmostEqual(math.dist((x0, z0), palace.FRONT[0]), 0, places=2)

    def test_committed_outputs_are_current(self):
        text = json.dumps(self.report, ensure_ascii=False, indent=1) + '\n'
        self.assertEqual((HERE / 'palace-anchors.json').read_text(encoding='utf-8'), text)


class Visibility(unittest.TestCase):
    def test_committed_table_is_current(self):
        result = visibility.measure()
        text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
        self.assertEqual((HERE / 'visibility.json').read_text(encoding='utf-8'), text)
        ranked = [row['osm'] for row in result['buildings']]
        self.assertLess(ranked.index('way/30635555'), 4)


class Evidence(unittest.TestCase):
    def test_every_row_has_a_decision_and_sources(self):
        with (HERE / 'evidence.csv').open(encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        for row in rows:
            self.assertIn(row['decision'], ('change', 'hold', 'not reviewed'))
            self.assertTrue(row['osm'].startswith(('way/', 'relation/')))
            self.assertTrue(row['sources'])
        self.assertEqual([r['osm'] for r in rows if r['decision'] == 'change'], ['way/30635555'])


if __name__ == '__main__':
    unittest.main()
