"""Check the complete hillside join and rendered volumes without a network or editor."""
import csv
import json
import re
import unittest
from collections import Counter, defaultdict
from unittest.mock import patch

import numpy as np

import buildings
import massing
import survey


def plan(house):
    entries = [(face.xz(bay.center), bay) for face, grade, direction in house.descriptors()
               for bay in house.bays(face, grade, direction, house.base, house.eaves) if bay.entry]
    return (house.base, house.bottom, house.eaves, house.garage, house.mapped_garage,
            house.portal_pitch, entries)


class MassingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (survey.SURVEY / 'Evidence' / 'building-evidence.csv').open(
                encoding='utf-8', newline='') as f:
            cls.rows = list(csv.DictReader(f))
        cls.city = buildings.City()

    def test_previous_surveys(self):
        mapped = massing.load()
        self.assertEqual(len(mapped), 48)
        self.assertEqual(Counter(h.roof_levels for h in mapped.values()),
                         {None: 39, 0: 2, 1: 5, 2: 2})
        self.assertEqual(Counter(h.roof_shape for h in mapped.values()),
                         {None: 19, 'flat': 16, 'hip': 8, 'gable': 1, 'pyramidal': 3, 'mansard': 1})
        notes = (survey.SURVEY / 'NOTES.md').read_text(encoding='utf-8')
        doubtful = set(re.findall(r'way (\d+), [3-9] flats', notes))
        self.assertEqual(doubtful, massing.DOUBTFUL)
        for row in self.rows:
            key = row['target_id']
            if row['status'] == 'deleted' or row['way_id'] in doubtful or key in survey.garages():
                self.assertNotIn(key, mapped)
            if key in mapped:
                self.assertEqual(int(row['levels']), mapped[key].levels)
        for key, style in survey.load().items():
            self.assertEqual(mapped[key].roof_shape, style['roof_shape'])

    def test_invalid_join(self):
        for rows in (self.rows[:-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                massing.parse(rows)
        first = next(i for i, r in enumerate(self.rows) if r['roof_levels'] == '1')
        for field, value in [('status', 'unknown'), ('source_url', ''), ('way_id', '0'),
                             ('building', 'garage'), ('levels', '0'), ('roof_levels', '-1'),
                             ('roof_shape', 'flat'), ('roof_shape', 'ring')]:
            rows = self.rows.copy()
            rows[first] = dict(rows[first], **{field: value})
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                massing.parse(rows)

    def test_hillside_geometry(self):
        city = self.city
        targets = survey.targets()
        seen = Counter()
        changed = 0
        for i, (record, footprint) in enumerate(city.parcels):
            key = record['id']
            if key not in targets:
                continue
            seen[key] += 1
            with self.subTest(key=key):
                args = record, footprint, city.parts[i], city
                # Compare the hints on the tile heights. check_model_heights.py covers the
                # measured tops and eaves in data/model-heights.csv and the aerial roof shapes
                # in data/model-roofs.csv.
                with patch.object(buildings, 'model_heights', return_value={}), \
                        patch.object(buildings, 'model_roofs', return_value={}):
                    with patch.object(buildings, 'hillside_massing', return_value={}):
                        old = buildings.Building(*args, defaultdict(buildings.Batch))
                    current = buildings.Building(*args, defaultdict(buildings.Batch))
                self.assertEqual(plan(current), plan(old))
                changed += current.stories != old.stories
                # The layout RNG was consumed by plan(). Bake with a fresh instance.
                batches = defaultdict(buildings.Batch)
                house = buildings.Building(*args, batches)
                before = city.stats.copy()
                house.bake()
                delta = city.stats - before
                hint = massing.load().get(key)
                eave = buildings.model_heights().get(key, (None, None))[1] if house.retopped else None
                if not hint:
                    if not house.retopped:
                        self.assertEqual((old.stories, old.rise), (house.stories, house.rise))
                    continue
                if eave is None:
                    # With a measured eave the storeys follow it, not the mapped level count.
                    self.assertEqual(house.stories, hint.levels)
                self.assertEqual(house.roof_shape, buildings.model_roofs().get(key, hint.roof_shape))
                self.assertGreaterEqual(house.pitch, 2.35)
                for material, batch in batches.items():
                    if batch.indices:
                        batch.export((0, 0), material)
                if house.konvarce_terrace:
                    measured = json.loads(buildings.hill_frontage.ROOF.read_text(encoding='utf-8'))
                    # This measured roof has both sloping clay and flat deck
                    # faces. Check the entire rendered cover above its eave.
                    patches = []
                    for material in (buildings.LIME, buildings.TILE):
                        batch = batches[material]
                        tri = np.asarray(batch.points)[batch.indices]
                        n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
                        mask = (n[:, 1] > 1e-8) & (tri[:, :, 1].min(1) >= house.base+measured['eave_m']-.015)
                        patches.append((tri[mask], n[mask, 1]))
                    self.assertAlmostEqual(sum(areas.sum() for _, areas in patches)/2, footprint.area, places=3)
                    self.assertAlmostEqual(max(tri[:, :, 1].max() for tri, _ in patches)-house.base,
                                           measured['top_m'], places=2)
                    continue
                if hint.roof_levels is not None:
                    self.assertEqual(delta['dormers'] > 0, hint.roof_levels > 0)
                    self.assertEqual(delta['rooflights'] > 0, hint.roof_levels == 2)
                if hint.roof_shape == 'flat':
                    self.assertEqual(house.rise, 0)
                elif hint.roof_shape:
                    tile = batches[buildings.TILE]
                    points = np.asarray(tile.points)
                    a, b, c = points[tile.indices].transpose(1, 0, 2)
                    normals = np.cross(b-a, c-a)
                    self.assertTrue((normals[:, 1] > 0).all())
                    self.assertAlmostEqual(normals[:, 1].sum()/2, footprint.area, places=3)
                    if hint.roof_shape == 'pyramidal':
                        apex = points[np.isclose(points[:, 1], house.top)]
                        self.assertEqual(len(np.unique(apex.round(4), axis=0)), 1)
                    if hint.roof_shape == 'mansard':
                        slope = normals[:, 1]/np.linalg.norm(normals, axis=1)
                        self.assertLess(slope.min(), .55)
                        self.assertGreater(slope.max(), .92)
        self.assertEqual(seen, Counter(targets.keys()))
        self.assertEqual(changed, 11)

    def test_survey_priority(self):
        key = next(k for k, v in massing.load().items() if v.roof_levels == 2)
        i, (record, shape) = next((i, p) for i, p in enumerate(self.city.parcels) if p[0]['id'] == key)
        front = {'floors': 3, 'height_m': 10, 'roof_shape': 'flat'}
        with patch.object(buildings, 'style_for', return_value=front):
            h = buildings.Building(record, shape, self.city.parts[i], self.city,
                                   defaultdict(buildings.Batch))
            self.assertEqual((h.stories, h.height, h.rise, h.attic), (3, 10, 0, None))


if __name__ == '__main__':
    unittest.main()
