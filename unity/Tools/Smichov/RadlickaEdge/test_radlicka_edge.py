"""python3 -B -m unittest discover -s unity/Tools/Smichov/RadlickaEdge -v"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh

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

    def test_installed_edge_does_not_count_towards_its_own_baseline(self):
        # Compare the live survey with the exact pre-install geometry.
        life = measure.life
        self.assertIn(layer.PACK, life.RES.glob('*.bytes'))
        bounds = life.complex_polygon().buffer(life.REACH + life.DEAD + life.SIGHT).bounds
        names = sorted(p.name for p in life.RES.glob('*.bytes') if p != layer.PACK)
        old = life.uprights(GROUND, bounds, packs=names)
        np.testing.assert_array_equal(old, measure.baseline(GROUND))
        live = life.uprights(GROUND, bounds)
        added = measure.layer_uprights(GROUND, BATCHES)
        self.assertEqual(len(live), len(old)+len(added))
        before = measure.dead_cells(GROUND, old)
        after = measure.dead_cells(GROUND, live)
        self.assertEqual(after, measure.dead_cells(GROUND, np.vstack([old, added])))
        self.assertLess(after[1], before[1])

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

    def test_masonry_stays_inside_existing_wall_contact(self):
        from tactile import ground as obstacles
        axis = sh.LineString([FACE.xz(u, 0) for u in (4., 63.)])
        _, boxes = obstacles({'Radlická': axis})
        wall, = [box for box in boxes if box.covers(axis)]
        for batch in BATCHES:
            if 'edging' in batch['name']:
                continue
            xz = batch['positions'][:, [0, 2]]
            self.assertTrue(wall.contains(sh.MultiPoint(xz)), batch['name'])

    def test_recesses_clear_the_shell_plinth(self):
        # A 108 mm strip in Houses originally ran through the glass at the
        # same depth. Intersect actual projected faces, including trim whose
        # endpoints are well outside the semi-basement windows.
        glass, = [b for b in BATCHES if b['texture'] == 'Architecture/AndelGlass']
        self.assertEqual(glass['mode'], 'solid')
        self.assertEqual(len(glass['indices']), 4*len(INFO['windows']))
        self.assertTrue((glass['uvs'][:, 1] > .60).all())
        x, y, z = glass['positions'].astype(float).T
        u, depth = FACE.local(x, z)
        panes = sh.union_all(sh.polygons(np.column_stack((u, y))[glass['indices']]))
        left, low, right, high = panes.bounds
        trim = []
        for batch in domovy.read_pack(domovy.RES/'Houses.bytes'):
            if batch['texture'] != 'Smichov/FacadeLime':
                continue
            x, y, z = batch['positions'].astype(float).T
            u, d = FACE.local(x, z)
            tri = batch['indices']
            match = ((u[tri].min(1) < right) & (u[tri].max(1) > left)
                     & (y[tri].min(1) < high) & (y[tri].max(1) > low)
                     & (d[tri].min(1) < layer.HUG) & (d[tri].max(1) > 0))
            for t in tri[match]:
                profile = sh.Polygon(np.column_stack((u[t], y[t])))
                if profile.area and panes.intersection(profile).area > 1e-6:
                    trim.append(d[t].max())
        self.assertGreater(max(trim), .01)
        self.assertGreater(depth.min()-max(trim), .01)

    def test_corrected_glass_keeps_east_sashes_and_doors(self):
        # A separate opaque reflection finish leaves the district's lit
        # windows in Domovy and Houses. No additional room or lamp triggers.
        self.assertNotIn('Smichov/FacadeBays', [b['texture'] for b in BATCHES])
        self.assertTrue(all(b['mode'] == 'solid' for b in BATCHES))
        expected, old = domovy.generate()
        self.assertEqual(old.report['Stroupežnického sashes'], {'detailed': 59, 'interiors': 33})
        installed = domovy.read_pack(domovy.PACK)
        for batch, packed in zip(expected, installed, strict=True):
            self.assertEqual(batch['name'], packed['name'])
            for field in ('positions', 'normals', 'indices', 'uvs', 'colors'):
                np.testing.assert_array_equal(batch[field], packed[field], err_msg=batch['name'])

    def test_strip_uses_the_lawn_and_skips_benches(self):
        # The second grass strip in the roadway (a 10 cm seam) must
        # never get the outside kerb, even if it appears farther west.
        edge, = [b for b in BATCHES if 'edging' in b['name']]
        tri = edge['positions'][edge['indices']].astype(float)
        profile = sh.union_all(sh.polygons(tri[:, :, [0,2]]))
        for u in (30, 40, 58):
            ray = sh.LineString([FACE.xz(u, d) for d in (0, layer.EDGE_REACH)])
            parts = list(sh.get_parts(profile.intersection(ray)))
            self.assertEqual(len(parts), 2)
            for piece in parts:
                x, z = np.array(piece.coords).T
                _, kind = GROUND.height(x[[0,-1]], z[[0,-1]])
                self.assertEqual(set(kind), {2, 3})
        result = measure.edging_fit(GROUND, tri)
        self.assertAlmostEqual(result['edging_grass_share'], .5, delta=.005)
        self.assertGreater(result['edging_to_contacts_m'], .02)

    def test_socle_stays_under_the_render(self):
        top = layer.render_underside(FACE)
        for b in BATCHES:
            if 'edging' in b['name']:
                continue
            self.assertLessEqual(b['positions'][:, 1].max(), top + 1e-4, b['name'])

    def test_windows_sit_above_ground_below_render_and_apart(self):
        top = layer.render_underside(FACE)
        wins = INFO['windows']
        self.assertEqual(len(wins), 8)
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
