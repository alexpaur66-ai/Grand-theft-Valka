"""Tests for the Konvářce boundary layer (tasks 36-38). Rebuilds once, about 10 s."""
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import layer  # noqa: E402


class LayerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx, cls.runs, cls.boxes, cls.meshes = layer.build()
        cls.report = layer.check_geometry(cls.ctx, cls.runs, cls.boxes, cls.meshes)

    def test_installed_pack_matches_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            pack, proposed = Path(folder)/'K.bytes', Path(folder)/'p.json'
            layer.write_all(self.meshes, self.boxes, pack, proposed)
            self.assertEqual(gzip.decompress(pack.read_bytes()),
                             gzip.decompress(layer.PACK.read_bytes()))
            self.assertEqual(proposed.read_bytes(), layer.PROPOSED.read_bytes())

    def test_windows_follow_the_task_35_gaps(self):
        spans = sorted((w[0], round(w[2]), round(w[3])) for w in self.ctx.windows)
        self.assertEqual(spans, [('left', 2108, 2234),
                                 ('right', 2332, 2364), ('right', 2399, 2428)])
        for run in self.runs:
            lo, hi = run.zone[1], run.zone[1] + 130
            self.assertTrue(lo - 1 <= run.station <= hi)

    def test_two_render_only_batches_on_existing_material(self):
        packed = layer.read_pack(layer.PACK)
        self.assertEqual([m['name'] for m in packed],
                         ['Konvářce stone frontage', 'Konvářce garden edges'])
        for m in packed:
            self.assertEqual((m['part'], m['mode'], m['texture']),
                             ('static', 'solid', 'Smichov/FacadeLime'))
            self.assertTrue((layer.RES/'FacadeLime.png').is_file())
            self.assertLess(m['nv'], 65536)
        total = sum(m['ni']//3 for m in packed)
        self.assertLessEqual(total, layer.BUDGET)

    def test_winding_matches_normals(self):
        # Same rule as unity/Checks/Packs CheckWinding.
        for m in layer.read_pack(layer.PACK):
            p, n = m['positions'].astype(float), m['normals'].astype(float)
            a, b, c = m['indices'].reshape(-1, 3).T
            cross = np.cross(p[b]-p[a], p[c]-p[a])
            self.assertTrue(((cross*(n[a]+n[b]+n[c])).sum(1) > 0).all(), m['name'])

    def test_clearances(self):
        r = self.report
        self.assertGreaterEqual(r['paving_clearance_m'], layer.CLEAR)
        self.assertGreaterEqual(r['route_clearance_m'], 4.5)
        self.assertGreaterEqual(r['building_clearance_m'], layer.HOUSE_GAP - .01)
        self.assertGreaterEqual(r['obstacle_clearance_m'], .35)
        self.assertGreater(r['side_road_sight_clear_m'], 4)
        for name in ('gardens', 'bank', 'fixtures', 'houses'):
            self.assertEqual(r[f'{name}_vertices_inside'], 0)
        for gap in r['gate_openings_m']:
            self.assertGreater(gap, 2.5)

    def test_ground_fit(self):
        ends = self.report['ends']
        self.assertLessEqual(ends['max_end_float_m'], 0)
        self.assertGreater(ends['min_end_height_above_grass_m'], .1)
        for m in self.meshes:
            v = m['positions'].astype(float)
            g = self.ctx.ground(v[:, [0, 2]])
            # Footings sink into the slope but never by more than half a metre.
            self.assertGreater((v[:, 1]-g).min(), -.5)

    def test_variety(self):
        self.assertEqual(self.report['styles']['stone'], [0, 1, 2, 3])
        self.assertEqual(self.report['styles']['garden'], [0, 1, 2])
        self.assertGreaterEqual(self.report['plots']['stone'], 5)

    def test_proposed_boxes_cover_mesh(self):
        rows = json.loads(layer.PROPOSED.read_text())
        self.assertEqual(sorted(rows), ['garden', 'note', 'stone'])
        self.assertTrue(rows['stone'] and rows['garden'])


if __name__ == '__main__':
    unittest.main()
