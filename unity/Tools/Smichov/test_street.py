"""Regression test for street.py tile clipping when a layer only touches a tile border.

    python3 -I -B -m unittest discover -s unity/Tools/Smichov -p 'test_street.py'

Needs the Smíchov generator's Python dependencies (numpy, shapely 2.2, scipy)
and reads only files already in the repository. Moving surfaces.OUTER east to
x = 408 while a layer extension still stops at x = 336 left the grass of tile
(144, -240) touching the new strip along x = 336. The clipped layer then held
zero-width lines, and the cell overlay stopped with "Overlay input is
mixed-dimension".
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import street  # noqa: E402

TILE = (144, -240, 336, -48)


def border_layer():
    # One patch inside the tile and one east of it that meets the tile's
    # east edge for 70 m, the shape that grass east of the old bound takes.
    return sh.MultiPolygon([sh.box(200, -200, 260, -100), sh.box(336, -150, 408, -80)])


def area(tri):
    d, v = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    return float(np.sum(np.abs(d[:, 0] * v[:, 1] - d[:, 1] * v[:, 0]), dtype=float)) * .5


class BorderContact(unittest.TestCase):
    def test_raw_clip_is_mixed_dimension(self):
        crop = sh.intersection(border_layer(), sh.box(*TILE), grid_size=street.STEP)
        self.assertEqual(crop.geom_type, 'GeometryCollection')
        self.assertIn('LineString', {p.geom_type for p in sh.get_parts(crop)})
        with self.assertRaises(sh.errors.GEOSException):
            sh.intersection(street.cells(TILE, 12), crop, grid_size=street.STEP)

    def test_triangles_keep_only_the_area_inside(self):
        tri = street.triangles(border_layer(), TILE, False, refine=False)
        self.assertIsNotNone(tri)
        self.assertAlmostEqual(area(tri), 60 * 100, places=3)
        self.assertTrue(np.all(tri[:, :, 0] <= TILE[2]))

    def test_polygon_results_pass_through(self):
        poly = sh.box(0, 0, 1, 1)
        multi = sh.MultiPolygon([poly, sh.box(2, 0, 3, 1)])
        self.assertIs(street.areas_only(poly), poly)
        self.assertIs(street.areas_only(multi), multi)
        empty = sh.intersection(poly, sh.box(5, 5, 6, 6))
        self.assertIs(street.areas_only(empty), empty)

    def test_collection_keeps_every_polygon(self):
        mixed = sh.GeometryCollection([sh.box(0, 0, 1, 1), sh.LineString([(1, 0), (1, 5)]),
                                       sh.MultiPolygon([sh.box(2, 0, 3, 1), sh.box(4, 0, 5, 2)]),
                                       sh.Point(9, 9)])
        out = street.areas_only(mixed)
        self.assertEqual(out.geom_type, 'MultiPolygon')
        self.assertEqual(len(out.geoms), 3)
        self.assertAlmostEqual(out.area, 4)

    def test_collection_without_polygons_is_empty(self):
        # A layer that only meets the tile along its edge and at a corner.
        lines = sh.GeometryCollection([sh.LineString([(336, -150), (336, -80)]), sh.Point(336, -48)])
        out = street.areas_only(lines)
        self.assertTrue(out.is_empty)
        self.assertEqual(out.area, 0)
        touching = sh.MultiPolygon([sh.box(336, -150, 408, -80), sh.box(336, -48, 400, 0)])
        self.assertIsNone(street.triangles(touching, TILE, False, refine=False))


if __name__ == '__main__':
    unittest.main()
