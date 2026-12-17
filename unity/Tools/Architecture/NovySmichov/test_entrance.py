"""Tests for the Nový Smíchov entrance layer (tasks 176–178).

    python3 -I -m unittest discover -s unity/Tools/Architecture/NovySmichov -p 'test_*.py'

They need the Smíchov generator's Python dependencies (numpy, shapely 2.2,
Pillow) and read only files already in the repository.
"""
from __future__ import annotations

import json
import math
import sys
import unittest
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
sys.path.insert(0, str(HERE))

import buildings as B  # noqa: E402
import check_entrance  # noqa: E402
from NovySmichov import contact, entrance  # noqa: E402


def building(key):
    city = B.City()
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] == key:
            return B.Building(record, shape, city.parts[index], city, defaultdict(B.Batch)), record
    raise KeyError(key)


class Fit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.house, cls.record = building(entrance.KEY)
        cls.spec = cls.house.entrance

    def test_only_the_mall(self):
        other, record = building('35184402724387')   # Palác Anděl
        self.assertIsNone(entrance.fit(other, record['id']))

    def test_fit_leaves_the_building_alone(self):
        fresh, record = building(entrance.KEY)
        before = (fresh.base, fresh.eaves, fresh.top, fresh.rise, fresh.style, fresh.stories)
        entrance.fit(fresh, record['id'])
        self.assertEqual(before, (fresh.base, fresh.eaves, fresh.top, fresh.rise, fresh.style, fresh.stories))

    def test_owns_exactly_two_walls(self):
        owned = [f for f, _, _ in self.house.descriptors() if entrance.owns(self.spec, f)]
        self.assertEqual(len(owned), 2)

    def test_mapped_node_is_on_the_shared_corner(self):
        corner = self.spec['edges']['west'][1]
        self.assertLess(math.dist(corner, entrance.DOOR_NODE), .06)

    def test_outline_change_is_refused(self):
        fresh, record = building(entrance.KEY)
        saved = entrance.SPEC['faces']['west']
        try:
            entrance.SPEC['faces']['west'] = ((-98.0, 14.0), saved[1])
            with self.assertRaises(ValueError):
                entrance.fit(fresh, record['id'])
        finally:
            entrance.SPEC['faces']['west'] = saved


class Layout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        house, _ = building(entrance.KEY)
        cls.spec = house.entrance
        cls.items = entrance.layout(cls.spec)

    def test_rows_stop_under_the_sloping_glass(self):
        rows = entrance.rows(self.spec)
        top = self.spec['top'] - self.spec['base'] - entrance.SPEC['canopy_drop']
        self.assertAlmostEqual(rows[0][0], entrance.SPEC['fascia_top'])
        self.assertAlmostEqual(rows[-1][1], top)
        self.assertTrue(all(high - low > .49 for low, high in rows))

    def test_faces_meet_on_the_bisector_at_every_depth(self):
        for depth in (-entrance.SPEC['recess'], 0, entrance.SPEC['wall_out'], entrance.SPEC['canopy_depth']):
            w0, w1 = entrance.span(self.spec, 'west', depth)
            e0, e1 = entrance.span(self.spec, 'east', depth)
            a = B.Wall(*self.spec['edges']['west'], defaultdict(B.Batch)).xz(w1, depth)
            b = B.Wall(*self.spec['edges']['east'], defaultdict(B.Batch)).xz(e0, depth)
            self.assertLess(math.dist(a, b), 1e-6, depth)

    def test_one_corner_bar(self):
        corners = [e for e in self.items if e[1] == 'corner']
        self.assertEqual(len(corners), 1)

    def test_only_the_glass_top_leaves_the_footprint(self):
        for side, kind, u0, u1, low, high, d0, d1 in self.items:
            if kind != 'canopy':
                self.assertLessEqual(max(d0, d1), entrance.SPEC['mullion_out'] + .05 + 1e-9, kind)

    def test_vestibule_sits_on_the_pavement(self):
        g = self.spec['ground'] - self.spec['base']
        for side, kind, *_, low, high, d0, d1 in self.items:
            if kind == 'vestibule':
                self.assertAlmostEqual(low, g + entrance.SPEC['threshold'])

    def test_sloping_canopy_reflects_without_office_rooms(self):
        from PIL import Image

        house, _ = building(entrance.KEY)
        entrance.build(house, B)
        pane = house.batches[B.PANE]
        start = house.entrance['top'] - entrance.SPEC['canopy_drop']
        sides = []
        for i in range(0, len(pane.points), 4):
            low = min(p[1] for p in pane.points[i:i+4])
            uv = pane.uv[i:i+4]
            if low >= start - .021:  # both top and underside on both spans
                self.assertTrue(all(.125 < v < .25 for u, v in uv))
                sides.append(uv)
            elif low >= house.base + entrance.SPEC['fascia_top']:
                self.assertTrue(all(v < .125 for u, v in uv))  # office wall
        self.assertEqual(len(sides), 4)
        with Image.open(B.RES/'FacadeBays.png') as atlas:
            for sample in sides:
                x, y = zip(*[(round(u*atlas.width), round((1-v)*atlas.height)) for u, v in sample])
                patch = atlas.crop((min(x), min(y), max(x), max(y)))
                self.assertEqual(patch.getchannel('A').getextrema(), (38, 38))

    def test_no_sign_or_lettering_tile(self):
        layer = defaultdict(B.Batch)
        house, record = building(entrance.KEY)
        house.entrance = entrance.fit(house, record['id'])
        house.batches = layer
        entrance.build(house, B)
        signs = {tuple(map(tuple, B.tile_uv('sign', i))) for i in range(B.TILES['sign'][3])}
        uv = layer[B.PANE].uv
        quads = {tuple(map(tuple, uv[q:q+4])) for q in range(0, len(uv), 4)}
        self.assertFalse(quads & signs)


class Report(unittest.TestCase):
    def test_full_street_bake_uses_the_recess(self):
        from street import obstacles

        rows = obstacles()
        front, recess = contact.contact_rows()
        self.assertIsNone(contact.run_location(rows, front))
        self.assertIsNotNone(contact.run_location(rows, recess))

    def test_check_runs_and_json_is_current(self):
        report = check_entrance.measure()
        text = json.dumps(report, ensure_ascii=False, indent=1) + '\n'
        self.assertEqual((HERE / 'entrance-anchors.json').read_text(encoding='utf-8'), text)
        self.assertEqual(report['leaf_meeting_gap_m'], 0)
        self.assertEqual(report['max_inside_neighbour_m'], 0)
        self.assertGreater(report['triangles_added'], 0)


if __name__ == '__main__':
    unittest.main()
