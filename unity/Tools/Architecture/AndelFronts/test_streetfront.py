"""Check the shipping façade, grade and unchanged wall contacts."""

from collections import Counter, defaultdict
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'Smichov'))
import buildings as art
from AndelFronts import streetfront
from NovySmichov.contact import read_ground
from street import wall_boxes


class StreetFront(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        city = art.City()
        i, (cls.record, shape) = next((i, p) for i, p in enumerate(city.parcels)
                                      if p[0]['id'] == streetfront.KEY)
        cls.house = art.Building(cls.record, shape, city.parts[i], city, defaultdict(art.Batch))
        cls.fitted = streetfront.fit(cls.house, art)
        streetfront.build(cls.house, cls.fitted, art)
        batches = [b.export((0, 0), name) for name, b in cls.house.batches.items() if b.indices]
        cls.triangles = np.concatenate([b['positions'][b['indices']].reshape(-1, 3, 3) for b in batches])
        cls.normals = np.concatenate([b['normals'][b['indices'][::3]] for b in batches])

    def test_windows_and_doors_are_surrounded_by_closed_walls(self):
        # Project outward-oriented triangles close to each actual wall.
        # Missing brickwork between panes cannot pass by counting window frames.
        house = self.house
        n = self.normals
        self.assertEqual(len(self.fitted), 5)
        for a, (edge, b, _, _, _) in self.fitted.items():
            with self.subTest(edge=edge):
                face = art.Wall(a, b, house.batches)
                delta = self.triangles[:, :, [0, 2]] - a
                u = delta @ (face.tx, face.tz)
                d = delta @ (face.tz, -face.tx)
                front = ((n @ (face.tz, 0, -face.tx)) > .92) & (d.min(1) > -.42) & (d.max(1) < .08)
                tris = np.stack((u[front], self.triangles[front, :, 1]), axis=2)
                coverage = sh.union_all(sh.polygons(tris), grid_size=.0001)
                wanted = sh.box(.002, house.base+.32, face.length-.002,
                                house.base+streetfront.front.TOP-.003)
                self.assertLess(wanted.difference(coverage).area, .008)

    def test_roof_height_and_outline_respect_the_source(self):
        house = self.house
        verts = self.triangles.reshape(-1, 3)
        self.assertAlmostEqual(verts[:, 1].max(), house.base+streetfront.front.TOP, places=4)
        nearest = sh.distance(sh.points(verts[:, [0, 2]]), house.shape)
        walk_height = verts[:, 1] < house.base+2.50
        # A short return can diverge from its local frame by a few millimetres.
        # The installed wall boxes extend 90 mm from the mapped line.
        self.assertLess(float(nearest[walk_height].max()), .012)
        self.assertLess(float(nearest.max()), .064)
        seams = self.triangles[np.isclose(self.triangles[:, :, 1], house.base+streetfront.DECK+.021).all(1)]
        self.assertGreater(len(seams), 15)

    def test_shipped_ground_keeps_the_mapped_wall_run(self):
        self.assertNotIn(streetfront.KEY, art.ANDEL)
        polygon = np.asarray(self.record['outline']).reshape(-1, 2)
        expected = np.asarray(wall_boxes(polygon), dtype='<f4')
        raw, _, offset = read_ground()
        walls = np.frombuffer(raw, '<f4', offset=offset).reshape(-1, 5)
        self.assertFalse(Counter(map(tuple, expected)) - Counter(map(tuple, walls)))


if __name__ == '__main__':
    unittest.main()
