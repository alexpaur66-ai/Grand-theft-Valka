"""Tests for the synagogue shell (tasks 179–181).

    python3 -I -m unittest discover -s unity/Tools/Architecture/PlzenskaLandmark -p 'test_*.py'

They need the Smíchov generator's dependencies (numpy, shapely 2.2, Pillow)
and read only files already in the repository.
"""
from __future__ import annotations

import json
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
sys.path.insert(0, str(HERE))

import buildings as B  # noqa: E402
import check_synagogue  # noqa: E402
import synagogue  # noqa: E402


class Spec(unittest.TestCase):
    def test_heights_ordered(self):
        S = synagogue.SPEC
        self.assertLess(S['wings'], S['hall_eave'])
        self.assertLess(S['hall_eave'], S['hall_ridge'])
        self.assertLess(S['hall_ridge'], S['block_eave'])
        self.assertLess(S['block_eave'], S['block_top'])

    def test_other_buildings_untouched(self):
        class Fake:
            pass
        self.assertIsNone(synagogue.fit(Fake(), '35184402724387'))   # Palác Anděl


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.house, cls.shape = check_synagogue.house()
        cls.house.bake()
        cls.added = cls.city.stats['synagogue triangles']
        cls.spec = cls.house.landmark

    def test_fit_clears_parts_and_arcade(self):
        self.assertEqual(self.house.parts, [])
        self.assertFalse(self.house.arcade)
        self.assertAlmostEqual(self.house.eaves - self.house.base, synagogue.SPEC['wings'])

    def test_generator_draws_no_outline_wall(self):
        self.assertEqual(list(self.house.regular_walls()), [])

    def test_no_shop_displays(self):
        for name in check_synagogue.DISPLAY:
            self.assertEqual(len(self.house.batches[name].indices) if name in self.house.batches else 0, 0)

    def test_spans_cover_the_front(self):
        spans = synagogue.front_spans(self.spec)
        self.assertEqual([s[0] for s in spans], ['hall', 'block'])
        self.assertEqual(spans[0][2], spans[1][1])

    def test_windows_inside_their_volume(self):
        S = synagogue.SPEC
        spans = {n: (a, b) for n, a, b in synagogue.front_spans(self.spec)}
        for name, u, w, sill, spring, crown in synagogue.windows(self.spec):
            a, b = spans[name]
            self.assertGreater(u - w/2 - S['surround'], a)
            self.assertLess(u + w/2 + S['surround'], b)
            self.assertLess(crown + S['surround'], S['hall_eave'])
            self.assertGreater(spring - sill, 2.0)

    def test_teeth_fill_the_hall_front(self):
        teeth = synagogue.teeth(self.spec)
        hall = [s for s in synagogue.front_spans(self.spec) if s[0] == 'hall'][0]
        self.assertAlmostEqual(teeth[0][0], hall[1])
        self.assertAlmostEqual(teeth[-1][1], hall[2])

    def test_batches_export(self):
        for material, batch in self.house.batches.items():
            batch.export(('synagogue', 0), material)

    def test_deterministic(self):
        city, h, _ = check_synagogue.house()
        h.bake()
        self.assertEqual(city.stats['synagogue triangles'], self.added)
        self.assertEqual(h.landmark['doors'], self.spec['doors'])


class Report(unittest.TestCase):
    def test_report_current(self):
        text = json.dumps(check_synagogue.measure(), ensure_ascii=False, indent=1) + '\n'
        self.assertEqual(text, (HERE / 'synagogue-report.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
