"""Checks for the outer streets data and its baked pack. Offline.

python3 -I -B -m unittest discover -s unity/Tools/OuterStreets -p 'test_*.py'
"""
import importlib.util
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent


def module(name):
    spec = importlib.util.spec_from_file_location('outer_' + name, HERE / f'{name}.py')
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


bake = module('bake')
extract = module('extract')
DATA = json.loads((HERE / 'outer-streets.json').read_text(encoding='utf-8'))


class Data(unittest.TestCase):
    def test_zone_stays_out_of_the_ground_tiles(self):
        zone, _ = bake.areas(DATA)
        self.assertLess(zone.intersection(sh.box(*extract.OUTER)).area, 1e-3)
        self.assertEqual(tuple(DATA['outer']), extract.OUTER)

    def test_trees_stand_in_the_zone_clear_of_the_rectangle(self):
        zone, busy = bake.areas(DATA)
        edge = sh.box(*extract.OUTER).buffer(extract.TREE_EDGE, join_style='mitre')
        points = sh.points([(t['x'], t['z']) for t in DATA['trees']])
        self.assertTrue(np.all(sh.contains(zone, points)))
        self.assertFalse(np.any(sh.contains(edge, points)))
        self.assertFalse(np.any(sh.contains(busy, points)))
        self.assertEqual({t['source'] for t in DATA['trees']}, {'ipr', 'osm', 'scatter'})

    def test_road_widths_come_from_the_tables(self):
        for r in DATA['roads']:
            table = extract.PATHS if r['kind'] == 'path' else extract.CARRIAGEWAY
            self.assertEqual(r['width'], table[r['detail']], r['id'])
            self.assertGreaterEqual(len(r['xz']), 4)

    def test_inputs_are_pinned(self):
        self.assertEqual(set(extract.pins()), {'prague.pmtiles', 'ipr-trees.csv'})


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes = bake.build(DATA, bake.terrain())

    def test_pack_matches_the_data(self):
        bake.validate(self.meshes)
        bake.check_packed(self.meshes)

    def test_budget_and_ground_tiles(self):
        triangles = sum(len(m['indices']) for m in self.meshes) // 3
        self.assertLessEqual(triangles, bake.TRIANGLE_BUDGET)
        west, south, east, north = extract.OUTER
        for mesh in self.meshes:
            p = np.asarray(mesh['positions'])
            inside = ((p[:, 0] > west + .005) & (p[:, 0] < east - .005) &
                      (p[:, 2] > south + .005) & (p[:, 2] < north - .005))
            self.assertFalse(inside.any(), mesh['name'])
            self.assertLessEqual(len(p), 65535, mesh['name'])

    def test_surfaces_lie_on_the_outer_terrain(self):
        ground = bake.terrain()
        rng = np.random.default_rng(7)
        for mesh in self.meshes:
            kind = mesh['name'].split()[1]
            if kind not in bake.SURFACES:
                continue
            p = np.asarray(mesh['positions'], dtype=float)
            for x, y, z in p[rng.choice(len(p), size=min(40, len(p)), replace=False)]:
                lift = y - bake.height_at(ground, x, z)
                # Vertices on a terrain edge may read the neighbouring triangle.
                self.assertAlmostEqual(lift, bake.SURFACES[kind]['lift'], delta=.02, msg=mesh['name'])


if __name__ == '__main__':
    unittest.main()
