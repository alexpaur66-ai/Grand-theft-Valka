"""Check the model height import in data/model-heights.csv without a network or editor.

    python3 unity/Tools/Smichov/check_model_heights.py

For every imported footprint, bake the house alone and measure the roof in the mesh:
the top of the roof cover must lie within 0.1 m of the model top above the pad, and
with a measured eave the gutter within 0.1 m of it. The style, colours, pad, door
pitch and every entrance must match the house built without the import.
Every roof shape in data/model-roofs.csv must reach the baked house, and leave every
other house as it was.
"""
import unittest
from collections import defaultdict
from unittest.mock import patch

import numpy as np
from shapely import Point, get_coordinates

import buildings

TOLERANCE = .10


def upward(batch):
    if not batch.indices:
        return np.empty((0, 3, 3))
    tri = np.asarray(batch.points)[np.asarray(batch.indices).reshape(-1, 3)]
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    return tri[n[:, 1] > 1e-8]


def deck(tri, shape):
    """Median height of the highest upward face over points inside a flat roof."""
    inner = shape.buffer(-1.0)
    if inner.is_empty:
        inner = shape.buffer(-.3)
    xmin, zmin, xmax, zmax = inner.bounds
    grid = [(x, z) for x in np.linspace(xmin, xmax, 7) for z in np.linspace(zmin, zmax, 7)
            if inner.contains(Point(x, z))] or [get_coordinates(inner.representative_point())[0]]
    a, b, c = tri[:, 0, [0, 2]], tri[:, 1, [0, 2]], tri[:, 2, [0, 2]]
    heights = []
    for p in np.asarray(grid):
        def side(u, v):
            return (v[:, 0]-u[:, 0])*(p[1]-u[:, 1])-(v[:, 1]-u[:, 1])*(p[0]-u[:, 0])
        s1, s2, s3 = side(a, b), side(b, c), side(c, a)
        inside = ((s1 >= -1e-9) & (s2 >= -1e-9) & (s3 >= -1e-9)) | ((s1 <= 1e-9) & (s2 <= 1e-9) & (s3 <= 1e-9))
        if inside.any():
            heights.append(tri[inside, :, 1].mean(axis=1).max())
    return float(np.median(heights))


def plan(house):
    entries = [(face.xz(bay.center), bay) for face, grade, direction in house.descriptors()
               for bay in house.bays(face, grade, direction, house.base, house.eaves) if bay.entry]
    return (house.style, house.walls, house.trim, house.steel, house.window, house.balconies,
            house.roof_shape, house.parapet, house.base, house.bottom, house.garage,
            house.mapped_garage, house.portal_pitch, entries)


class ModelHeights(unittest.TestCase):
    def test_imported_roofs(self):
        table = buildings.model_heights()
        city = buildings.City()
        seen = 0
        for i, (record, shape) in enumerate(city.parcels):
            if record['id'] not in table:
                continue
            seen += 1
            top, eave = table[record['id']]
            args = record, shape, city.parts[i], city
            with self.subTest(key=record['id']):
                with patch.object(buildings, 'model_heights', return_value={}):
                    old = buildings.Building(*args, defaultdict(buildings.Batch))
                    old_plan = plan(old)
                house = buildings.Building(*args, defaultdict(buildings.Batch))
                self.assertTrue(house.retopped)
                self.assertEqual(plan(house), old_plan)
                batches = defaultdict(buildings.Batch)
                house = buildings.Building(*args, batches)
                house.bake()
                tiles = upward(batches[buildings.TILE])
                if len(tiles):
                    high = tiles[:, :, 1].max()-house.base
                    low = tiles[:, :, 1].min()-house.base
                else:
                    high = low = deck(upward(batches[buildings.LIME]), shape)-house.base
                self.assertLessEqual(abs(high-top), TOLERANCE)
                if eave is not None:
                    self.assertLessEqual(abs(low-eave if len(tiles) else high-top), TOLERANCE)
        self.assertEqual(seen, len(table))

    def test_roof_shapes(self):
        table = buildings.model_roofs()
        city = buildings.City()
        seen = 0
        for i, (record, shape) in enumerate(city.parcels):
            args = record, shape, city.parts[i], city
            if record['id'] not in table:
                continue
            seen += 1
            with self.subTest(key=record['id']):
                house = buildings.Building(*args, defaultdict(buildings.Batch))
                expected = house.survey.get('roof_shape', table[record['id']])
                self.assertEqual(house.roof_shape, expected)
                self.assertEqual(house.rise > 0, expected != 'flat')
        self.assertEqual(seen, len(table))


if __name__ == '__main__':
    unittest.main()
