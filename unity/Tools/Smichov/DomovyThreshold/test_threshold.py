"""Checks for the installed Ženské domovy secondary entrance."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import threshold as T  # noqa: E402
from side_door import GLASS_D, HALF, LAMP_BATCH, WARM  # noqa: E402

D = T.D


def by_name(batches):
    return {b['name']: b for b in batches}


def by_triangle(batch, trim=0):
    """Index by triangle corners, keeping the lighting seed and atlas UVs."""
    triangles = batch['indices']
    if trim:
        triangles = triangles[:-trim]
    return {tuple(batch['positions'][idx].ravel()):
            (tuple(batch['colors'][idx].ravel()), tuple(batch['uvs'][idx].ravel()))
            for idx in triangles}


class SideEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.layer = T.generate()
        cls.door = cls.layer.side_door
        cls.installed = by_name(D.read_pack(D.PACK))
        # Isolate the doorway cut and cost from the later sash finish. The
        # surrounding windows have their own placement and lighting checks.
        cls.entry = by_name(D.generate(fit_street_sashes=False)[0])
        cls.baseline = by_name(D.generate(side_entry=False, fit_street_sashes=False)[0])

    def test_fit_report_is_current(self):
        self.assertEqual(json.dumps(self.report, ensure_ascii=False, indent=1) + '\n',
                         T.CLUSTER.read_text(encoding='utf-8'))

    def test_street_address_and_selected_bay(self):
        report = self.report
        survey = report['survey']
        self.assertEqual(self.door.face.index, 1)
        self.assertEqual(survey['weakest']['faces'], [1, 2, 3, 4, 5])
        self.assertEqual(survey['weakest'], max((r for r in survey['runs'] if not r['door']),
                                                key=lambda r: r['length']))
        self.assertEqual(T.sources()['complex']['entrances'], [3808331000])
        nodes = {n['id']: n['xz'] for n in T.sources()['nodes']}
        self.assertLess(np.linalg.norm(self.door.face.a - nodes[338726937]), .3)
        self.assertLess(np.linalg.norm(self.door.face.b - nodes[338726939]), .3)
        self.assertTrue(report['address']['inside_outline'])
        self.assertEqual(report['address']['street_walls_with_door'], [])
        pick = report['chosen']
        self.assertGreaterEqual(pick['to_group'], T.GROUP_CLEAR)
        self.assertEqual([], [r for r in report['candidates'] if r['ok'] and r['stop_cos'] > pick['stop_cos']])

    def test_wall_and_pavement_fit(self):
        c = self.report['checks']
        self.assertLessEqual(c['max_depth_below_2_5m'], D.HUG)
        self.assertGreaterEqual(c['min_depth'], -.001)
        self.assertGreaterEqual(c['nearest_pane_gap'], T.PANE_GAP)
        self.assertGreater(c['gap_to_sill_above'], .5)
        lo, hi = c['threshold_lift_mm']
        self.assertTrue(4 <= lo <= hi <= 12)
        self.assertTrue(c['threshold_on_pavement'] and c['sill_on_pavement'])
        self.assertEqual(c['threshold_coverage_pct'], 100)
        self.assertTrue(c['jamb_foot_below_ground'])
        self.assertLess(c['sill_line_fall_mm'], 25)
        self.assertLess(c['sill_above_paving_mm'], 12)

    def test_walkers_and_group_keep_clear(self):
        c = self.report['checks']
        self.assertGreater(c['min_walker_clearance'], T.WALK_CLEAR)
        self.assertGreater(c['group_to_solids'], 1.)
        self.assertGreater(c['group_to_threshold'], 1.)

    def test_paved_routes_and_lowered_kerbs(self):
        for name, route in self.report['access'].items():
            self.assertIsNotNone(route, name)
            self.assertGreaterEqual(route['widest_route_clear_width'], .9, name)
            self.assertLess(route['steepest_grade_pct'], 5., name)
            self.assertLess(route['max_rise_per_cell_mm'], 25., name)
            self.assertLess(route['target_snap_m'], .6, name)
        self.assertGreater(self.report['nearest_lowered_kerb']['distance_m'], 150.)

    def test_plaster_really_clears_the_recessed_glass(self):
        door = self.door
        name = self.layer.lime(door.face).name
        inside = sh.box(door.u - HALF + .02, door.ground + .04,
                        door.u + HALF - .02, door.head - .02)
        overlaps = []
        for batch in (self.baseline[name], self.installed[name]):
            p = batch['positions'][batch['indices']]
            u, d = door.face.local(p[:, :, 0], p[:, :, 2])
            wall = (np.abs(d - D.INFILL) < .001).all(1)
            rects = sh.polygons(np.stack((u[wall], p[wall, :, 1]), axis=-1))
            overlaps.append(sh.union_all(rects).intersection(inside).area)
        self.assertGreater(overlaps[0], 1.)
        self.assertLess(overlaps[1], 1e-6)
        self.assertLess(GLASS_D, D.INFILL)

    def test_existing_batches_and_neighbouring_fabric(self):
        self.assertEqual(set(self.installed) - set(self.baseline), {LAMP_BATCH})
        for batch in self.baseline.values():
            live = self.installed[batch['name']]
            for field in ('texture', 'mode', 'smoothness', 'metallic'):
                self.assertEqual(live[field], batch[field], (batch['name'], field))
            self.assertFalse(live['doubleSided'], batch['name'])
        for name in ('Domovy · plaster west', 'Domovy · thresholds', 'Domovy · metalwork'):
            old, new = self.baseline[name], self.installed[name]
            for field in ('positions', 'normals', 'indices', 'uvs', 'colors'):
                np.testing.assert_array_equal(old[field], new[field][:len(old[field])], err_msg=name)
        door = self.door
        for mesh in (door.stone, door.glass):
            name = self.layer.lime(door.face).name if mesh is door.stone else self.layer.glazing.name
            old = by_triangle(self.baseline[name])
            new = by_triangle(self.entry[name], mesh.triangles())
            changed = old.keys() ^ new.keys()
            recoloured = [tri for tri in old.keys() & new.keys() if old[tri] != new[tri]]
            p = np.array(list(changed)).reshape(-1, 3)
            u, d = door.face.local(p[:, 0], p[:, 2])
            self.assertTrue(((u >= -.001) & (u <= door.face.length + .001)).all(), name)
            self.assertTrue(((d >= -.001) & (d <= .16)).all(), name)
            if mesh is door.glass:
                self.assertEqual((len(old) - len(new), len(changed)), (2, 2))
                self.assertLessEqual(len(recoloured), 2)
                for key in recoloured:
                    self.assertEqual(old[key][1], new[key][1], 'A curtain tile changed')
                    p = np.array(key).reshape(-1, 3)
                    u, _ = door.face.local(p[:, 0], p[:, 2])
                    self.assertLess(abs(u.mean() - door.u), 3.)
            else:
                self.assertEqual(recoloured, [])

    def test_one_compact_diffuser_and_small_pack(self):
        lamp = self.installed[LAMP_BATCH]
        self.assertEqual(lamp['mode'], 'unlit')
        self.assertEqual(lamp['texture'], '')
        self.assertEqual(lamp['smoothness'], .4)
        self.assertEqual(lamp['positions'].shape, (4, 3))
        np.testing.assert_allclose(lamp['positions'].mean(0), self.door.anchor, atol=1e-4)
        self.assertLess(np.linalg.norm(np.ptp(lamp['positions'], axis=0)), 1.)
        np.testing.assert_array_equal(lamp['colors'], np.tile((*D.rgb(WARM), 255), (4, 1)))
        added = sum(len(b['indices']) for b in self.entry.values()) - sum(
            len(b['indices']) for b in self.baseline.values())
        self.assertLessEqual(added, 240)


if __name__ == '__main__':
    unittest.main()
