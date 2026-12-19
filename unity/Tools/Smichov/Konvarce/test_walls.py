"""Tests for the street walls (walls.py). Rebuilds once, about 6 s."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402

from Konvarce import layer, walls  # noqa: E402


class WallsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site, cls.meshes, cls.report = walls.build()

    def test_all_styles_are_drawn_and_have_contacts(self):
        for style in ('stucco', 'buff', 'retaining', 'palisade', 'infill', 'log', 'osm-retaining'):
            self.assertGreater(self.site.styles[style], 0, style)
        self.assertEqual(len(self.site.boxes), len(self.site.tops))
        self.assertEqual(len(self.site.boxes), self.report['boxes'])

    def test_one_opaque_lime_batch_within_budget(self):
        (mesh,) = self.meshes
        self.assertEqual((mesh['part'], mesh['mode'], mesh['texture']),
                         ('static', 'solid', 'Smichov/FacadeLime'))
        self.assertLessEqual(len(mesh['indices'])//3, walls.BUDGET)

    def test_contacts_are_thin_and_clear_of_obstacles_and_buildings(self):
        rects = layer.rectangles(self.site.boxes)
        for row, rect in zip(self.site.boxes, rects, strict=True):
            self.assertEqual(len(row), 5)
            self.assertLessEqual(min(row[2], row[3]), .5)
            self.assertFalse(len(self.site.obstacle_tree.query(rect, predicate='dwithin',
                                                               distance=walls.OBSTACLE_GAP-.01)))
            self.assertFalse(len(self.site.building_tree.query(rect, predicate='dwithin',
                                                               distance=walls.HOUSE_GAP-.01)))
            self.assertFalse(len(self.site.paving_tree.query(rect, predicate='dwithin',
                                                             distance=walls.PAVING_GAP-.01)))

    def test_tops_are_above_the_grass_under_each_contact(self):
        for row, top, rect in zip(self.site.boxes, self.site.tops,
                                  layer.rectangles(self.site.boxes), strict=True):
            ground = self.site.surface([(row[0], row[1])])[0]
            self.assertGreater(top, ground+.4)
            self.assertLess(top, ground+4.5)

    def test_osm_retaining_wall_follows_the_mapped_line(self):
        way = self.site.ways[walls.RETAINING['way']]
        # The wall is mapped at 411 m, cut to the stretch near the drive line.
        self.assertAlmostEqual(way.length, 411, delta=3)
        built = [r for r, s in zip(self.site.boxes, self.site.tops)]
        near = [sh.Point(r[0], r[1]).distance(way) for r in built[-self.site.styles['osm-retaining']:]]
        self.assertLess(max(near), .3)

    def test_nothing_in_the_konvarce_garden_windows(self):
        taken = sh.union_all(layer.rectangles(json.loads(layer.PROPOSED.read_text())['stone'] +
                                              json.loads(layer.PROPOSED.read_text())['garden']))
        for rect in layer.rectangles(self.site.boxes):
            self.assertGreater(rect.distance(taken), .3)


if __name__ == '__main__':
    unittest.main()
