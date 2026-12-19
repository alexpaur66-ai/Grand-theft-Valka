"""Checks for the far-band skyline data and its baked pack. Offline.

python3 -I -B -m unittest discover -s unity/Tools/Architecture/FarBand -p 'test_*.py'
"""
import csv
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402

DATA = json.loads((HERE / 'far-band.json').read_text(encoding='utf-8'))
SOURCES = {'budovy3d', 'map tile', 'estimate'}
ROUTE = HERE.parents[2] / 'Assets/PragueDrive/Resources/Smichov/Route.csv'


def route():
    with ROUTE.open(encoding='utf-8-sig', newline='') as source:
        return sh.LineString([(float(r['x']), float(r['z'])) for r in csv.DictReader(source)])


def outline(record):
    return sh.Polygon(np.reshape(record['outline'], (-1, 2)), [np.reshape(h, (-1, 2)) for h in record['holes']])


class FarBandData(unittest.TestCase):
    def test_outlines_stay_outside_the_playable_rectangle(self):
        outer = sh.box(*DATA['outer'])
        self.assertEqual(tuple(DATA['outer']), (-432.0, -2160.0, 336.0, 192.0))
        for record in DATA['buildings']:
            self.assertFalse(outline(record).intersects(outer), record['id'])

    def test_outlines_are_within_the_camera_reach(self):
        line = route()
        for record in DATA['buildings']:
            self.assertLessEqual(outline(record).distance(line), DATA['reach_m'] + .1, record['id'])
            self.assertAlmostEqual(outline(record).distance(line), record['distance'], delta=.06)

    def test_every_height_names_its_source(self):
        ids = [r['id'] for r in DATA['buildings']]
        self.assertEqual(len(ids), len(set(ids)))
        for record in DATA['buildings']:
            self.assertIn(record['source'], SOURCES)
            self.assertGreater(record['eave'], 0, record['id'])
            self.assertGreaterEqual(record['top'], 2, record['id'])
            if record['source'] == 'budovy3d':
                self.assertGreaterEqual(record['top'] + .01, record['eave'])
                self.assertGreaterEqual(record['cover'], .6)
                self.assertTrue(record['roof'] and record['month'])
            else:
                self.assertNotIn('roof', record)

    def test_roof_pieces_stay_inside_their_outline(self):
        for record in DATA['buildings']:
            shape = outline(record).buffer(.05)
            for ring in record.get('roof', []):
                points = np.reshape(ring['xzh'], (-1, 3))
                self.assertTrue(all(shape.covers(sh.Point(x, z)) for x, z, _ in points), record['id'])
                self.assertLessEqual(points[:, 2].max(), record['top'] + .011, record['id'])

    def test_credit_lines_are_recorded(self):
        self.assertIn('Datový podklad © IPR Praha', DATA['model_source'])
        self.assertIn('OpenStreetMap', DATA['map_source'])


class FarBandPack(unittest.TestCase):
    def test_pack_matches_the_generator(self):
        records = DATA['buildings']
        meshes = list(build.distance_batches.batch(build.Skyline(build.terrain()).build(records)))
        build.validate(meshes)
        build.check_packed(meshes)


if __name__ == '__main__':
    unittest.main()
