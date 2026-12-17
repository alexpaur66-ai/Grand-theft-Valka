"""Tasks 350-352 checks. Run from the repository root:

    python3 -B -m unittest discover -s unity/Tools/Architecture/HouseEntries
"""
import csv
import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import house_entries as E  # noqa: E402

DATA = json.loads(E.DATA.read_text(encoding='utf-8'))


class Current(unittest.TestCase):
    def test_outputs_are_current(self):
        data, obj = E.build()
        self.assertEqual(E.dump(data), E.DATA.read_text(encoding='utf-8'))
        self.assertEqual(obj, E.OBJ.read_text(encoding='utf-8'))


class Entrances(unittest.TestCase):
    def test_selected_ways_are_mapped_houses(self):
        # A building's generated style alone cannot identify its use.
        evidence = HERE.parents[1]/'Survey/Evidence/building-evidence.csv'
        with evidence.open(encoding='utf-8') as file:
            tags = {int(r['way_id']): r for r in csv.DictReader(file)
                    if r['way_id'].isdigit()}
        self.assertEqual({e['way'] for e in DATA['entrances']}, {50215591, 50215594})
        for entry in DATA['entrances']:
            record = tags[entry['way']]
            self.assertEqual(record['target_id'], entry['id'])
            self.assertEqual((record['status'], record['building']), ('alive', 'house'))

    def test_chosen_walls_had_no_seeded_door(self):
        lacking = {(r['way'], r['wall']) for r in DATA['survey']['walls'] if r['seeded_doors'] == 0}
        for rec in DATA['entrances']:
            self.assertIn((rec['way'], rec['wall']), lacking)

    def test_avoids_other_packets(self):
        for rec in DATA['entrances']:
            self.assertNotIn(rec['way'], E.AVOID_WAYS)
            st = rec['checks']['drive_line_station_m']
            self.assertFalse(E.AVOID_STATIONS[0] <= st <= E.AVOID_STATIONS[1])

    def test_clear_of_printed_openings_and_corners(self):
        for rec in DATA['entrances']:
            c = rec['checks']
            self.assertEqual(c['door_window_overlap_m'], 0)
            self.assertEqual(c['canopy_window_overlap_m'], 0)
            self.assertGreaterEqual(c['corner_clearance_m'], E.CORNER_CLEAR)
            self.assertGreater(c['canopy_top_below_eaves_m'], .3)

    def test_walkable_path(self):
        for rec in DATA['entrances']:
            c = rec['checks']
            self.assertLessEqual(c['path_largest_rise_m'], E.RISER)
            self.assertLessEqual(abs(c['path_end_minus_public_surface_0_3m_beyond_m']), .225)  # WalkModel MAX_RISE
            self.assertGreater(c['path_top_minus_highest_ground_min_m'], .017)
            self.assertEqual(c['path_crosses_other_footprints'], [])
            self.assertEqual(c['path_crosses_existing_solids'], 0)
            self.assertIn(c['path_end_surface'], ('pavement', 'asphalt', 'setts'))
            self.assertGreater(c['player_clearance_m'], 0)

    def test_walk_rows_match_pieces(self):
        rows = E.walk_rows(DATA)
        self.assertEqual(len(rows), sum(1 + len(r['path']['pieces']) for r in DATA['entrances']))
        for row in rows:
            self.assertEqual(len(row), 6)


class Geometry(unittest.TestCase):
    def test_budget_and_outward_winding(self):
        records, _ = E.meshes(DATA)
        total = sum(len(r['indices'])//3 for r in records)
        self.assertLess(total, 1500)
        from collections import defaultdict
        from buildings import Batch
        for rec in DATA['entrances']:
            b = defaultdict(Batch)
            E.cuboid(b['x'], E.Local(rec), -.5, .5, 0, 1, 0, 1, 'ffffff', 'lrtbf')
            p, ids = np.array(b['x'].points), np.array(b['x'].indices)
            c = p.mean(0)
            out = [np.dot(np.cross(p[j]-p[i], p[k]-p[i]), p[[i, j, k]].mean(0)-c) for i, j, k in ids]
            self.assertTrue(all(o > 0 for o in out))

    def test_door_in_front_of_wall(self):
        # The leaf face, frame and surround never sit behind the wall plane.
        _, batches = E.meshes(DATA)
        for rec in DATA['entrances']:
            o, n = np.array(rec['door_xz']), np.array(rec['normal'])
            for b in batches.values():
                p = np.array(b.points)[:, [0, 2]]
                near = np.linalg.norm(p - o, axis=1) < 1.0
                self.assertGreaterEqual(float(((p[near] - o) @ n).min()), -1e-3)


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from Konvarce.layer import read_pack
        cls.scene = E.Scene()
        cls.res = E.UNITY/'Assets/PragueDrive/Resources/Smichov'
        cls.pack = read_pack(cls.res/'Konvarce.bytes')
        cls.rows = np.loadtxt(cls.res/'WalkSteps.csv', delimiter=',', skiprows=1)

    def test_installed_tail(self):
        expected, _ = E.meshes(DATA)
        self.assertEqual(len(expected), 3)
        for a, b in zip(self.pack[7:10], expected, strict=True):
            for key in ('name', 'mode', 'texture', 'positions', 'normals', 'colors', 'uvs', 'indices'):
                np.testing.assert_array_equal(a[key], b[key])
        self.assertEqual(self.pack[9]['mode'], 'unlit')
        self.assertEqual(self.pack[9]['nv'], 8)
        np.testing.assert_array_equal(self.rows[74:92], E.walk_rows(DATA))
        roofs = np.loadtxt(self.res/'Overhangs.csv', delimiter=',', skiprows=1)
        np.testing.assert_allclose(roofs[12:14], E.roofs(DATA), atol=1e-6, rtol=0)
        # Original Radlická display still shelters the same public pavement.
        np.testing.assert_array_equal(roofs[11],
            [-189.099938, -62.771908, .6, 2.199274, 171.179441, 5.918654])

    def test_mesh_and_support_match_at_every_tread_and_soffit(self):
        # Test top and underside coverage, not just centre samples. The initial
        # doorstep study drew slabs at a different angle from its walk rows.
        blocks = self.pack[7]
        tri = blocks['positions'][blocks['indices'].reshape(-1, 3)].astype(float)
        ny = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])[:, 1]
        def plate(row, up):
            expected = self.scene.H.box_polygons(np.array(row[:5]))[0]
            match = (abs(tri[:, :, 1]-row[5]).max(1) < .0001) & (ny*up > 0)
            faces = E.sh.polygons(tri[match][:, :, [0, 2]])
            chosen = E.sh.intersects(faces, expected)
            self.assertTrue(chosen.any(), row)
            shape = E.sh.union_all(faces[chosen])
            self.assertLess(shape.symmetric_difference(expected).area, .0003, row)
            return expected
        for row in self.rows[74:92]:
            shape = plate(row, 1)
            low, high = E.ground_range(self.scene, shape)
            self.assertGreater(row[5]-high, .017, row)
            self.assertLess(row[5]-low, .18, row)
            # Every raised block ends before the public pavement.
            grass = sum(E.sh.Polygon(xy).area for xy, _ in E.clips(self.scene, shape, 3))
            self.assertAlmostEqual(grass, shape.area, places=5)
            for line in self.scene.world.walks:
                self.assertGreater(shape.distance(line), .43)
        for row in E.roofs(DATA):
            plate(row, -1)

    def test_apron_follows_the_ground_to_the_pavement(self):
        for rec in DATA['entrances']:
            apron = rec['path']['apron']
            self.assertTrue(apron)
            for patch in apron:
                pts = np.array(patch)
                xy = pts[:, [0, 2]]
                ground = self.scene.terrain(*xy.T)
                np.testing.assert_allclose(pts[:, 1]-ground, .006, rtol=0, atol=.0001)
            reach = E.sh.union_all([E.sh.Polygon(np.array(p)[:, [0, 2]]) for p in apron])
            self.assertLess(reach.distance(E.sh.Point(rec['path']['to'])), .006)
            self.assertEqual(rec['checks']['path_end_surface'], 'pavement')

    def test_only_one_window_and_trim_removed(self):
        # Bake the same house twice. A skip before the seeded material draws
        # changed other window tiles and the roof of this house in the study.
        scene = self.scene
        door = DATA['entrances'][0]
        index = next(i for i, (r, _) in enumerate(scene.world.city.parcels) if r['id'] == door['id'])
        before, after = scene.house(index), scene.house(index)
        self.assertTrue(after.stair_entry)
        before.stair_entry = False
        before.bake()
        after.bake()
        expected = {scene.B.PANE: 4, scene.B.LIME: 8}
        self.assertEqual(before.batches.keys(), after.batches.keys())
        for name, prior in before.batches.items():
            if not prior.indices:
                continue
            x, y, z = np.asarray(prior.points).T
            drop = (abs(x+10.497) < 1) & (abs(z+1936.794) < .06) & (y > 54) & (y < 57)
            self.assertEqual(drop.sum(), expected.get(name, 0))
            now = after.batches[name]
            for key in ('points', 'colors', 'uv'):
                np.testing.assert_array_equal(np.asarray(getattr(prior, key))[~drop], getattr(now, key))
            tri = np.asarray(prior.indices)
            keep = ~drop[tri].any(1)
            np.testing.assert_array_equal((np.cumsum(~drop)-1)[tri[keep]], now.indices)

    def test_sills_and_panes_clear_the_actual_door(self):
        # Project the baked house back into the door frame. Printed pane
        # bounds alone miss the ledges projecting across the green jambs.
        for rec in DATA['entrances']:
            frame = E.Local(rec)
            i = next(i for i, (r, _) in enumerate(self.scene.world.city.parcels) if r['id'] == rec['id'])
            house = self.scene.house(i)
            house.bake()
            for name in (self.scene.B.PANE, self.scene.B.LIME):
                batch = house.batches[name]
                p = np.asarray(batch.points)
                rel = p[:, [0, 2]]-frame.o
                u, d, y = rel @ frame.t, rel @ frame.n, p[:, 1]-frame.y0
                for tri in np.asarray(batch.indices):
                    if d[tri].max() < .015 or d[tri].min() > .25 or y[tri].min() > E.CANOPY_Y+.15:
                        continue
                    if y[tri].max() < .4:
                        continue
                    half = E.SURROUND_HALF if y[tri].max() < E.HEAD_Y else rec['canopy_width']/2
                    self.assertTrue(u[tri].max() < -half or u[tri].min() > half, (rec['way'], name, p[tri]))


if __name__ == '__main__':
    unittest.main()
