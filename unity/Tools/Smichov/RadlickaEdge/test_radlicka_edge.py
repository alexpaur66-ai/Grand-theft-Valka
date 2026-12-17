"""python3 -I -m unittest discover -s unity/Tools/Smichov/RadlickaEdge -v"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
sys.path.insert(0, str(HERE))
from geometry import write_pack  # noqa: E402
import domovy  # noqa: E402
import radlicka_edge as layer  # noqa: E402
import measure  # noqa: E402

GROUND = domovy.Ground()
BATCHES, INFO = layer.build(GROUND)
FACE = layer.face()


class Layer(unittest.TestCase):
    def test_committed_pack_is_current_and_deterministic(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / 'a.bytes', Path(directory) / 'b.bytes'
            write_pack(a, BATCHES)
            write_pack(b, layer.build(GROUND)[0])
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(a.read_bytes(), layer.PACK.read_bytes(), 'Run radlicka_edge.py')

    def test_report_is_current(self):
        text = json.dumps(measure.measure(), indent=1, ensure_ascii=False) + '\n'
        self.assertEqual(text, measure.REPORT.read_text(encoding='utf-8'), 'Run measure.py')

    def test_winding_matches_normals(self):
        for b in BATCHES:
            tri = b['positions'][b['indices']].astype(float)
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            stored = b['normals'][b['indices'][:, 0]].astype(float)
            self.assertTrue((np.einsum('ij,ij->i', n, stored) > 0).all(), b['name'])

    def test_budget(self):
        self.assertLess(sum(len(b['indices']) for b in BATCHES), 5000)

    def test_hugs_the_wall_or_lies_flush(self):
        for b in BATCHES:
            p = b['positions'].astype(float)
            u, d = FACE.local(p[:, 0], p[:, 2])
            y, kind = GROUND.height(p[:, 0], p[:, 2])
            if 'edging' in b['name']:
                self.assertTrue(np.all((p[:, 1] - y >= layer.FLUSH[0]) & (p[:, 1] - y <= layer.FLUSH[1])))
                self.assertTrue(np.isin(kind, (2, 3)).all())
            else:
                self.assertLessEqual(d.max(), layer.HUG + 1e-4, b["name"])
                self.assertGreaterEqual(d.min(), -1e-4, b["name"])
                self.assertGreaterEqual(u.min(), layer.U_START - layer.SILL_OVER - 1e-4)
                self.assertLessEqual(u.max(), FACE.length - layer.U_END_PAD + 1e-4)

    def test_edging_stays_flush_under_its_whole_area(self):
        report = json.loads(measure.REPORT.read_text(encoding='utf-8'))
        low, high = report['edging_lift_m']
        self.assertGreaterEqual(low, layer.FLUSH[0])
        self.assertLessEqual(high, layer.FLUSH[1])

    def test_socle_stays_under_the_render(self):
        top = layer.render_underside(FACE)
        for b in BATCHES:
            if 'edging' in b['name']:
                continue
            self.assertLessEqual(b['positions'][:, 1].max(), top + 1e-4, b['name'])

    def test_windows_sit_above_ground_below_render_and_apart(self):
        top = layer.render_underside(FACE)
        wins = INFO['windows']
        self.assertGreater(len(wins), 0)
        for u0, u1, sill, head in wins:
            _, y = layer.ground_line(GROUND, FACE, u0 - layer.SILL_OVER, u1 + layer.SILL_OVER, d=.3)
            self.assertGreaterEqual(sill - y.max(), layer.WIN_SILL - 1e-3)
            self.assertLessEqual(head, top - layer.WIN_HEAD_GAP + 1e-3)
            self.assertGreaterEqual(head - sill, layer.WIN_MIN_H)
        for a, b in zip(wins, wins[1:]):
            self.assertGreater(b[0] - a[1], 2*layer.SILL_OVER)

    def test_windows_follow_ground_floor_axes(self):
        axes = layer.ground_low_row(FACE)
        for u0, u1, _, _ in INFO['windows']:
            self.assertLess(min(abs((u0 + u1)/2 - a) for a in axes), 1e-3)

    def test_protected_places_and_door_untouched(self):
        report = json.loads(measure.REPORT.read_text(encoding='utf-8'))
        for name, dist in report['protected_places_m'].items():
            self.assertGreater(dist, 30, name)
        self.assertGreater(report['generator_door_gap_m'], 1.0)
        self.assertEqual(report['walker_routes_within_clearance'], 0)

    def test_sources_have_no_personal_or_brand_fields(self):
        data = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))
        text = json.dumps(data)
        for key in ('"name"', '"brand', '"operator"', '"phone"', '"website"', '"user"', '"image"'):
            self.assertNotIn(key, text)


if __name__ == '__main__':
    unittest.main()
