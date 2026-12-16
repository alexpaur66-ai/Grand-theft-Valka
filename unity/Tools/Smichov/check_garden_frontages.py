"""Check the W1 and W3 thresholds and the two local building meshes."""
from collections import defaultdict
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
from shapely import MultiPoint, Polygon, box, union_all

import buildings
from Konvarce.layer import Surface, read_pg01


class GardenFrontageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = buildings.City()
        cls.target = {'35184422304181': 58.480, '35184422304178': 59.720}
        paving, grass, _ = read_pg01()
        cls.ground = Surface(np.concatenate([grass, *paving.values()]),
                             box(-17, -2094, 12, -2047))

    def bake(self, index, enabled=True):
        record, shape = self.city.parcels[index]
        batches = defaultdict(buildings.Batch)
        with patch.object(buildings, 'GARDEN_FRONTAGES',
                          buildings.GARDEN_FRONTAGES if enabled else {}):
            house = buildings.Building(record, shape, self.city.parts[index], self.city, batches)
            house.bake()
        return house, {material: batch.export((0, 0), material)
                       for material, batch in batches.items() if batch.indices}

    def assert_mesh_equal(self, first, second):
        self.assertEqual(first.keys(), second.keys())
        for key in first:
            np.testing.assert_array_equal(first[key], second[key], err_msg=key)

    def test_sills_and_existing_volume(self):
        found = set()
        for index, (record, shape) in enumerate(self.city.parcels):
            key = record['id']
            if key not in self.target:
                continue
            with self.subTest(key=key):
                found.add(key)
                old, before = self.bake(index, enabled=False)
                house, meshes = self.bake(index)
                entry = house.garden_frontage
                self.assertEqual(entry.sill, self.target[key])
                self.assertEqual((house.base, house.eaves, house.top, house.stories),
                                 (old.base, old.eaves, old.top, old.stories))
                self.assertTrue(house.shape.equals_exact(old.shape, 0))
                self.assert_mesh_equal(meshes[buildings.TILE], before[buildings.TILE])
                faces = [(face, entry.along(face), grade, direction)
                         for face, grade, direction in house.descriptors() if entry.along(face) is not None]
                self.assertEqual(len(faces), 1)
                face, center, grade, direction = faces[0]
                bays = list(house.bays(face, grade, direction, house.base, house.eaves))
                self.assertTrue(any(abs(bay.center-center) < .02 for bay in bays))
                self.assertTrue(all(not bay.entry for bay in bays))
                # Ground at the sill cannot hide the door. The porch has no
                # low supports in the approach. Its braces are overhead.
                points = [face.xz(center+u, depth) for u in np.linspace(-.68, .68, 9)
                          for depth in (0, .06, .12, .18)]
                self.assertLess(float(self.ground(points).max()), entry.sill+.002)
                x, y, z = meshes[buildings.LIME]['positions'].T
                dx, dz = x-face.x, z-face.z
                u = dx*face.tx+dz*face.tz
                d = dx*face.tz-dz*face.tx
                near = np.abs(u-center) < .88
                stone = near & np.isclose(d, .18, atol=.001) & np.isclose(y, entry.sill, atol=.001)
                self.assertGreaterEqual(np.count_nonzero(stone), 2)
                over = near & (d > .185)
                self.assertTrue(over.any())
                self.assertGreater(float(y[over].min()), entry.sill+2.22)
                glass = meshes[buildings.PANE]
                d1 = ((glass['positions'][:, 0]-face.x)*face.tz
                      - (glass['positions'][:, 2]-face.z)*face.tx)
                recess = np.isclose(d1, -.11, atol=.001)
                self.assertEqual(np.count_nonzero(recess), 4)
                np.testing.assert_allclose(np.unique(glass['positions'][recess, 1]),
                                           [entry.sill, entry.sill+2.16], atol=.001)
        self.assertEqual(found, self.target.keys())

    def test_window_boxes_seat_on_sills_and_clear_walks(self):
        passable = Path(buildings.__file__).with_name('SouthGardens')/'passable.json'
        pieces = json.loads(passable.read_text(encoding='utf-8'))['soft']
        walks = union_all([Polygon(piece['corners_xz']) for piece in pieces
                           if piece['piece'] in ('W1', 'W3')])
        draw = buildings.garden_window_box
        expected = {'35184422304181': [0, 3], '35184422304178': [0]}

        for index, (record, _) in enumerate(self.city.parcels):
            key = record['id']
            if key not in expected:
                continue
            seen = []

            def record_box(face, middle, sill, fitting):
                count = len(face.lime.points)
                points = np.asarray(face.lime.points)
                indices = np.asarray(face.lime.indices)
                triangles = points[indices]
                top = np.all(np.isclose(triangles[:, :, 1], sill, atol=.0001, rtol=0), axis=1)
                a, b, c = np.moveaxis(triangles[top], 1, 0)
                tops = triangles[top][np.cross(b-a, c-a)[:, 1] > 0]
                stone = union_all([Polygon(triangle[:, [0, 2]]) for triangle in tops])

                draw(face, middle, sill, fitting)
                added = np.asarray(face.lime.points[count:])
                contact = np.isclose(added[:, 1], sill, atol=.0001, rtol=0)
                base = MultiPoint(added[contact][:, [0, 2]]).convex_hull
                plan = MultiPoint(added[:, [0, 2]]).convex_hull
                self.assertGreater(base.area, .06)
                self.assertTrue(stone.buffer(.001).covers(base))
                self.assertGreater(plan.distance(walks), .10)
                self.assertGreater(float(added[:, 1].min()-self.ground(added[:, [0, 2]]).max()), .7)
                seen.append(fitting.bay)

            with self.subTest(key=key):
                with patch.object(buildings, 'garden_window_box', side_effect=record_box):
                    _, decorated = self.bake(index)
                with patch.object(buildings, 'garden_window_box'):
                    _, plain = self.bake(index)
                self.assertEqual(seen, expected[key])
                self.assertEqual(decorated.keys(), plain.keys())
                for material in decorated:
                    if material != buildings.LIME:
                        self.assert_mesh_equal(decorated[material], plain[material])

    def test_neighbour_meshes(self):
        ids = {'35184422304125', '35184422304182', '35184422304417'}
        for i, (record, _) in enumerate(self.city.parcels):
            if record['id'] not in ids:
                continue
            with self.subTest(key=record['id']):
                original, before = self.bake(i, enabled=False)
                current, after = self.bake(i)
                self.assertEqual(before.keys(), after.keys())
                for material in before:
                    self.assert_mesh_equal(before[material], after[material])


if __name__ == '__main__':
    unittest.main()
