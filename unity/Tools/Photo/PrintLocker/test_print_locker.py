"""Offline tests for the print locker packet. Run from the repository root:

    python3 -I -B -m unittest discover -s unity/Tools/Photo/PrintLocker -p 'test_*.py'
"""
import gzip
import json
import math
import pathlib
import re
import struct
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import locker_site  # noqa: E402


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = locker_site.survey()

    def test_current(self):
        self.assertEqual(json.loads((HERE / 'locker.json').read_text(encoding='utf-8')), json.loads(
            json.dumps(self.report)))
        self.assertEqual(locker_site.SITE.read_text(encoding='utf-8'),
                         locker_site.csharp(self.report))

    def test_real_walker_square(self):
        self.assertEqual(locker_site.walker_half(), .28)

    def test_three_placed_lockers(self):
        self.assertEqual([s['variant'] for s in self.report['sites']], [0, 1, 2])

    def test_use_point_clear_for_world_square(self):
        for s in self.report['sites']:
            self.assertGreaterEqual(s['use_clearance_m'], locker_site.MARGIN - 1e-3, s['variant'])

    def test_chosen_has_room(self):
        s = self.report['sites'][self.report['chosen_variant']]
        self.assertGreater(s['accepted_area_m2'], .5)

    def test_cannot_use_from_behind(self):
        s = self.report['sites'][self.report['chosen_variant']]
        (fx, fz), (nx, nz) = s['panel'], s['normal']
        self.assertFalse(locker_site.accepts(s, fx - nx * .4, fz - nz * .4, s['yaw']))
        self.assertTrue(locker_site.accepts(s, *s['use'], s['yaw'] + 180))
        self.assertFalse(locker_site.accepts(s, *s['use'], s['yaw']))


class Overlay(unittest.TestCase):
    def test_every_moving_vertex_stays_inside_the_original_collision_box(self):
        info = json.loads((HERE / 'locker.json').read_text(encoding='utf-8'))
        site = info['sites'][info['chosen_variant']]
        pack = locker_site.GROUND.parent.parent / 'Flats/PrintLocker.bytes'
        px, pz = site['panel']
        cx, cz = site['centre']
        yaw = math.radians(site['yaw'])
        dx, dz = px - cx, pz - cz
        offset_x = math.cos(yaw) * dx - math.sin(yaw) * dz
        offset_z = math.sin(yaw) * dx + math.cos(yaw) * dz
        model = locker_site.SITE.with_name('PrintLocker.cs').read_text(encoding='utf-8')

        def value(name):
            return float(re.search(rf'{name} = ([0-9.]+)f', model)[1])

        paper = (value('PaperStartY'), value('PaperStartY') + value('PaperTravel'))
        covers = {'cover': (0, value('CoverTravel')), 'paper': paper, 'image': paper}
        parts = set()
        with gzip.open(pack, 'rb') as source:
            self.assertEqual(source.read(4), b'PD01')
            header = json.loads(source.read(int.from_bytes(source.read(4), 'little')))
            for batch in header['batches']:
                name, size = batch['part'], batch['nv']
                parts.add(name)
                for x, y, z in struct.iter_unpack('<3f', source.read(12 * size)):
                    self.assertLess(abs(offset_x + x), site['half'][0])
                    self.assertLess(abs(offset_z + z), site['half'][1])
                    # The lower lip conceals the paper while it emerges. Even
                    # the raised shutter stays below the existing terminal.
                    for travel in covers.get(name, (0,)):
                        self.assertGreater(y + travel, .77)
                        self.assertLess(y + travel, 1.105)
                source.seek(12 * size + (8 * size if batch['hasUV'] else 0)
                            + (4 * size if batch['hasColor'] else 0) + 4 * batch['ni'], 1)
            self.assertEqual(source.read(1), b'')
        self.assertEqual(parts, {'cover', 'housing', 'image', 'paper', 'status'})


if __name__ == '__main__':
    unittest.main()
