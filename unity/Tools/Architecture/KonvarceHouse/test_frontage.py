"""Check the production roof, frontage winding and wall run."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'Smichov'))
import buildings as art
from KonvarceHouse import frontage
from NovySmichov.contact import read_ground
from street import wall_boxes


class ProductionHouse(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        city = art.City()
        i, (cls.record, shape) = next((i, p) for i, p in enumerate(city.parcels)
                                      if p[0]['id'] == frontage.KEY)
        cls.house = art.Building(cls.record, shape, city.parts[i], city, defaultdict(art.Batch))
        cls.house.bake()
        cls.batches = {name: b.export((0, 0), name)
                       for name, b in cls.house.batches.items() if b.indices}
        cls.tri = np.concatenate([b['positions'][b['indices']].reshape(-1, 3, 3)
                                  for b in cls.batches.values()])
        cls.normals = np.concatenate([b['normals'][b['indices'][::3]] for b in cls.batches.values()])

    def test_roof_covers_the_footprint_and_winds_upward(self):
        roof = frontage.roof_mesh(self.house.shape)
        plans = sh.polygons(np.array([points for points, _, _ in roof]))
        joined = sh.union_all(plans)
        self.assertLess(joined.symmetric_difference(self.house.shape).area, .001)
        self.assertAlmostEqual(joined.area, float(sh.area(plans).sum()), places=4)
        source = json.loads(frontage.ROOF.read_text(encoding='utf-8'))
        highest = self.tri[:, :, 1].max()-self.house.base
        self.assertAlmostEqual(highest, source['top_m'], places=2)
        tile = self.batches[art.TILE]
        self.assertTrue(np.all(tile['normals'][:, 1] > .6))

    def test_walls_wind_outward_and_close_the_openings(self):
        for a, b in art.edges(self.house.shape):
            with self.subTest(edge=a):
                face = art.Wall(a, b, self.house.batches)
                delta = self.tri[:, :, [0, 2]]-a
                u = delta @ (face.tx, face.tz)
                d = delta @ (face.tz, -face.tx)
                facing = self.normals @ (face.tz, 0, -face.tx)
                wall = (np.abs(d).max(1) < 1e-5) & (u.min(1) >= -.001) & (u.max(1) <= face.length+.001)
                self.assertFalse(np.any(wall & (facing < -.95)))
                outward = (d.min(1) > -.15) & (d.max(1) < .17) & (facing > .95)
                skin = sh.union_all(sh.polygons(np.stack((u[outward], self.tri[outward, :, 1]), axis=-1)),
                                    grid_size=.0001)
                desired = sh.box(.003, self.house.base+.325, face.length-.003, self.house.base+9.70)
                self.assertLess(desired.difference(skin).area, .008)

    def test_shipped_ground_retains_the_mapped_wall_run(self):
        self.assertNotIn(frontage.KEY, art.ANDEL)
        expected = np.asarray(wall_boxes(np.asarray(self.record['outline']).reshape(-1, 2)), dtype='<f4')
        raw, _, offset = read_ground()
        contacts = np.frombuffer(raw, '<f4', offset=offset).reshape(-1, 5)
        self.assertFalse(Counter(map(tuple, expected)) - Counter(map(tuple, contacts)))

    def test_door_matches_the_existing_approach(self):
        import csv

        with (art.DATA.parent/'HillHomes/survey.csv').open(encoding='utf-8') as f:
            [entry] = [row for row in csv.DictReader(f) if row['id'] == frontage.KEY]
        glass = self.batches[art.PANE]
        reference_v = np.array(art.tile_uv('door', 4))[:, 1]
        uv = glass['uvs']
        select = (uv[:, 1] >= reference_v.min()-1e-6) & (uv[:, 1] <= reference_v.max()+1e-6)
        center = glass['positions'][select][:, [0, 2]].mean(axis=0)
        # The published approach is on the wall line, the decorative leaf is
        # hung 137 mm behind it.
        self.assertLess(np.linalg.norm(center - [float(entry['x']), float(entry['z'])]), .145)
        self.assertGreater(np.linalg.norm(center - [float(entry['x']), float(entry['z'])]), .129)

if __name__ == '__main__':
    unittest.main()
