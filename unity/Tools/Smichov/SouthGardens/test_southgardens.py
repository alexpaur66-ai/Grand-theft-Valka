"""Tests for the south gardens of Na Konvářce (tasks 59-61).

    python3 -I -B -m unittest discover -s unity/Tools/Smichov/SouthGardens
"""
import gzip
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402

import evidence  # noqa: E402
from SouthGardens import build, context as C  # noqa: E402
from HillHomes import draw as homes  # noqa: E402
from BankPath import bank_path  # noqa: E402
from Konvarce.layer import read_pack, read_pg01, rectangles  # noqa: E402

STATE = {}


def setUpModule():
    site, parts, boxes, meshes = build.build()
    STATE.update(site=site, parts=parts, boxes=boxes, meshes=meshes)


def committed():
    rows = json.loads(build.PROPOSED.read_text(encoding='utf-8'))
    passable = json.loads(build.PASSABLE.read_text(encoding='utf-8'))
    return rows, passable


class Reproducible(unittest.TestCase):
    def test_outputs_match_a_fresh_build(self):
        s = STATE
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            build.outputs(s['site'], s['parts'], s['boxes'], s['meshes'], folder, folder/build.PACK.name)
            self.assertEqual(gzip.decompress((folder/build.PACK.name).read_bytes()),
                             gzip.decompress(build.PACK.read_bytes()), 'Rebuild SouthGardens.bytes')
            for path in (build.PROPOSED, build.PASSABLE, build.CAMERA_TOPS, build.WALK_STEPS):
                self.assertEqual((folder/path.name).read_bytes(), path.read_bytes(), f'Rebuild {path.name}')

    def test_evidence_csv_is_current(self):
        text = evidence.table(STATE['site'], read_pack(build.PACK))
        self.assertEqual(text, evidence.CSV.read_text(encoding='utf-8'))

    def test_installed_shapes_and_camera_limits_match(self):
        rows, tops = build.contacts()
        walls = read_pg01()[2]
        installed = np.loadtxt(build.RES/'CameraTops.csv', delimiter=',', skiprows=1)
        self.assertEqual(len(rows), 38)
        for box, top in zip(rows, tops, strict=True):
            # PG01 stores floats. The camera table stores five decimal places.
            self.assertEqual(int(np.all(walls == np.asarray(box, dtype='<f4'), axis=1).sum()), 1)
            self.assertEqual(int(np.all(installed == top, axis=1).sum()), 1)
            np.testing.assert_array_equal(box, top[:5])


class Pack(unittest.TestCase):
    def test_pd01_winding_normals_and_budget(self):
        meshes = read_pack(build.PACK)
        total = 0
        for m in meshes:
            p, n = m['positions'].astype(float), m['normals'].astype(float)
            a, b, c = m['indices'].reshape(-1, 3).T
            face = np.cross(p[b]-p[a], p[c]-p[a])
            self.assertTrue(np.all((face*(n[a]+n[b]+n[c])).sum(1) > 0), m['name'])
            self.assertTrue(np.allclose(np.linalg.norm(n, axis=1), 1, atol=1e-4), m['name'])
            self.assertEqual(m['mode'], 'solid')
            self.assertEqual(m['texture'], 'Smichov/FacadeLime')
            total += len(a)
        self.assertLessEqual(total, build.BUDGET)
        self.assertEqual(len(meshes), 9)

    def test_log_store_posts_meet_plates_rafters_and_soffit(self):
        # Cast vertical rays through the front and back edges of each support.
        # Compare actual mesh faces so missing undersides also fail this test.
        piece = next(p for p in STATE['parts'] if p.key == 'W5')
        mesh = next(m for m in read_pack(build.PACK) if m['name'].endswith('W5'))
        tri = mesh['positions'][mesh['indices'].reshape(-1, 3)].astype(float)
        self.assertLessEqual(len(tri), 932 + 1800)
        n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
        roof = (np.abs(n[:, 1]) > 1e-8) & (tri[:, :, 1].min(1) > tri[:, :, 1].max()-1)
        n, tri = n[roof], tri[roof]
        faces = sh.polygons(tri[:, :, [0, 2]])
        for u in (-1.045, 1.045):
            for v in (.015, .095, .705, .785):
                x, z = piece.frame.xz(u, v)
                hit = sh.contains_xy(faces, x, z)
                a, b, c = n[hit].T
                x0, y0, z0 = tri[hit, 0].T
                heights = y0 - ((x-x0)*a + (z-z0)*c)/b
                tops, bottoms = np.sort(heights[b > 0]), np.sort(heights[b < 0])
                self.assertEqual((len(tops), len(bottoms)), (4, 3), (u, v))
                np.testing.assert_allclose(tops[:-1], bottoms, atol=.001, rtol=0)

    def test_inside_the_task_boundary(self):
        for m in read_pack(build.PACK):
            z = m['positions'][:, 2]
            self.assertLess(z.max(), C.NORTH_Z, m['name'])
            self.assertGreater(z.min(), C.SOUTH_Z, m['name'])

    def test_every_vertex_is_declared_solid_or_passable(self):
        rows, passable = committed()
        shapes = list(rectangles(rows['stone'] + rows['garden']))
        shapes += [sh.Polygon(s['corners_xz']) for s in passable['soft']]
        shell = sh.union_all(shapes).buffer(.003)
        for m in read_pack(build.PACK):
            v = m['positions'].astype(float)
            self.assertTrue(sh.contains_xy(shell, v[:, 0], v[:, 2]).all(), m['name'])


class Collisions(unittest.TestCase):
    def test_row_convention(self):
        rows, _ = committed()
        self.assertEqual(set(rows), {'note', 'stone', 'garden'})
        for group in ('stone', 'garden'):
            for row in rows[group]:
                self.assertEqual(len(row), 5)
                x, z, w, d, yaw = row
                self.assertTrue(0 < w <= 1.25 and 0 < d <= 5.2, row)
                self.assertTrue(-180 <= yaw <= 180, row)
                self.assertTrue(C.SOUTH_Z < z < C.NORTH_Z, row)

    def test_rows_are_tight_and_grounded(self):
        """Mesh fills most of every row, and every row reaches down to the ground."""
        rows, _ = committed()
        site = STATE['site']
        verts = np.concatenate([m['positions'] for m in read_pack(build.PACK)]).astype(float)
        for row in rows['stone'] + rows['garden']:
            shape = rectangles([row])[0]
            inside = verts[sh.contains_xy(shape.buffer(.003), verts[:, 0], verts[:, 2])]
            self.assertGreater(len(inside), 3, row)
            hull = sh.MultiPoint(inside[:, [0, 2]]).convex_hull
            self.assertGreater(hull.intersection(shape).area/shape.area, .7, row)
            lowest = (inside[:, 1] - site.ground(inside[:, [0, 2]])).min()
            self.assertLess(lowest, .07, row)

    def test_soft_parts_have_no_rows(self):
        """Treads, sills, overhangs and gate swings are passable, not solid."""
        rows, passable = committed()
        kinds = {s['kind'] for s in passable['soft']}
        self.assertTrue({'stair', 'landing', 'sill', 'roof overhang', 'gate swing'} <= kinds)
        solid = sh.union_all(rectangles(rows['stone'] + rows['garden']))
        for s in passable['soft']:
            if s['kind'] in ('stair', 'landing', 'sill', 'pavement steps', 'garden steps', 'door landing'):
                walk = sh.Polygon(s['corners_xz']).buffer(-.05)
                self.assertLess(walk.intersection(solid).area, 1e-6, s)

    def test_clear_of_installed_contacts_people_and_cars(self):
        rows, passable = committed()
        site = STATE['site']
        solid = sh.union_all(rectangles(rows['stone'] + rows['garden']))
        every = sh.union_all([solid] + [sh.Polygon(s['corners_xz']) for s in passable['soft']])
        cars, walkers, _ = site.movement
        self.assertGreaterEqual(solid.distance(site.installed), C.PASSAGE)
        for s in passable['soft']:
            slab = sh.Polygon(s['corners_xz'])
            approach = s['kind'] in ('garden steps', 'door landing')
            self.assertGreaterEqual(slab.distance(site.installed), .045 if approach else C.OBSTACLE_GAP, s)
            self.assertGreaterEqual(slab.distance(site.buildings), .135 if approach else C.HOUSE_GAP, s)
            if s['kind'] == 'pavement steps':
                self.assertGreater(slab.distance(site.paving), 0)
                if s['piece'] != 'BP':
                    self.assertLess(slab.distance(site.paving), .01)
            else:
                self.assertGreaterEqual(slab.distance(site.paving), C.CLEAR - 1e-6, s)
        self.assertGreaterEqual(solid.distance(site.paving), C.CLEAR - 1e-6)
        self.assertGreaterEqual(solid.distance(site.buildings), C.HOUSE_GAP)
        self.assertGreaterEqual(every.distance(walkers), C.WALKER_GAP)
        self.assertGreaterEqual(every.distance(cars), C.LANE_GAP)
        self.assertGreaterEqual(every.distance(site.links), C.APPROACH_GAP)
        self.assertGreaterEqual(every.distance(site.slab_walks), C.APPROACH_GAP)
        self.assertFalse(every.intersects(site.keep_clear))
        parts = STATE['parts']
        bank = next(p for p in parts if p.key == 'BP')
        other = sh.union_all([build.footprint(p) for p in parts if p is not bank])
        self.assertEqual(site.foreign_inside(other, doors=build.DOORS.values()), 0)
        self.assertEqual(site.foreign_inside(build.footprint(bank), canopy_limit=bank.steps[-1][5] + bank_path.HEAD), 0)

    def test_door_clearance_rejects_low_overhangs_and_foreign_props(self):
        site = C.Site()
        # Synthetic wall at Z=0, projected threshold at .18, landing Y=0.
        v = np.array([[.68, .025, .18], [.54, 2.5, .55], [.54, 1.8, .55],
                      [0, .35, .18], [.68, .025, .18]])
        site.foreign = v, np.array([True, True, True, True, False]), np.zeros(len(v), bool)
        door = ((0, 0), (0, 1), 0)
        landing = sh.box(-.64, .14, .64, 1.03)
        self.assertEqual(site.foreign_inside(landing), 5)
        self.assertEqual(site.foreign_inside(landing, doors=[door]), 3)

    def test_lamp_posts_and_trunks_keep_a_passage(self):
        """Each installed pole or trunk near a piece keeps 0.9 m to every new solid."""
        rows, _ = committed()
        solid = sh.union_all(rectangles(rows['stone'] + rows['garden']))
        walls, shapes = STATE['site'].walls
        small = [s for w, s in zip(walls, shapes) if max(w[2], w[3]) < .25]
        self.assertGreater(len(small), 10)
        self.assertGreaterEqual(min(solid.distance(s) for s in small), C.PASSAGE)


class Passability(unittest.TestCase):
    def test_walk_supports_match_treads_and_meet_ground(self):
        site = STATE['site']
        rows = np.loadtxt(build.WALK_STEPS, delimiter=',', skiprows=1)
        meshes = read_pack(build.PACK)
        bank = np.loadtxt(bank_path.STEPS, delimiter=',', skiprows=1)
        from HouseEntries import house_entries
        entries = house_entries.walk_rows()
        porch = homes.walk_rows()
        self.assertEqual((len(porch), len(entries)), (2, 18))
        # Porch and house-entry rows close the file (51 + bank rows on the earlier ground).
        porch_start = len(rows) - len(entries) - len(porch)
        entry_start = porch_start + len(porch)
        np.testing.assert_array_equal(rows[porch_start:entry_start], porch)
        np.testing.assert_array_equal(rows[entry_start:entry_start+len(entries)], entries)
        for expected in (*porch, *entries):
            self.assertEqual(np.count_nonzero((rows == expected).all(axis=1)), 1)
        rows = rows[:porch_start]
        # W1 rows lead (31 on the earlier ground; its pavement steps follow the
        # pavement height), then the bank path, then W3's 20 rows.
        w1 = len(rows) - len(bank) - 20
        np.testing.assert_array_equal(rows[w1:w1+len(bank)], bank)
        self.assertEqual(rows[w1-1+len(bank), 5], rows[w1+len(bank), 5])
        self.assertEqual(sum(m['name'].endswith(' · BP') for m in meshes), 1)
        for key, path in [('W1', rows[:w1]), ('W3', rows[w1+len(bank):])]:
            tops = path[:, 5]
            self.assertTrue(np.all((np.diff(tops) > 0) & (np.diff(tops) <= .18)), key)
            mesh = next(m for m in meshes if m['name'].endswith(key))
            v = mesh['positions'].astype(float)
            stones = rectangles(path[:, :5])
            quads = sh.get_coordinates(stones).reshape(-1, 5, 2)[:, :4]
            for i, (corners, y) in enumerate(zip(quads, tops)):
                if i and path[i-1, 4] == path[i, 4]:
                    np.testing.assert_allclose(quads[i-1, [3, 2]], corners[:2], atol=.0002, rtol=0)
                elif i:
                    self.assertGreater(stones[i-1].intersection(stones[i]).area, .04, key)
                self.assertGreater(float((y - site.ground(corners)).min()), 0)
                for x, z in corners:
                    self.assertLess(float(np.linalg.norm(v - [x, y, z], axis=1).min()), .00025)
            self.assertLess(float((tops[0]-site.ground(quads[0, :2])).max()), .225)
            wall, _, height = build.DOORS[key]
            self.assertAlmostEqual(tops[-1], height)
            self.assertAlmostEqual(float(np.linalg.norm(quads[-1, 2:].mean(axis=0)-wall)), .14, places=4)

    def test_threshold_and_overhead_clearance(self):
        site = STATE['site']
        parts = {p.key: p for p in STATE['parts']}
        house = parts['W2']
        gap = house.floor-site.ground(house.sill)
        self.assertGreater(float(gap.min()), 0)
        self.assertLess(float(gap.max()), .18)
        # Outside the T-posts, washing lines and projecting bars clear a walker.
        mesh = next(m for m in read_pack(build.PACK) if m['name'].endswith('W4'))
        v = mesh['positions'].astype(float)
        f = parts['W4'].frame
        overhead = v[np.abs((v[:, [0, 2]]-f.o) @ f.w) > .05]
        self.assertGreater(float((overhead[:, 1]-site.ground(overhead[:, [0, 2]])).min()), 1.90)

    def test_walking_targets_and_no_pockets(self):
        _, passable = committed()
        walking = passable['walking']
        self.assertEqual(walking['cells_cut_off'], 0)
        for t in walking['targets']:
            self.assertTrue(t['after'], t)
            if t['before']:
                self.assertTrue(t['after'], t)

    def test_gates_and_openings_are_wide_enough(self):
        _, passable = committed()
        for gate in passable['gates']:
            self.assertGreaterEqual(gate['width_m'], gate['clear_m'], gate)
            self.assertGreaterEqual(gate['clear_m'], C.PASSAGE, gate)
        for opening in passable['openings']:
            self.assertGreaterEqual(opening['length_m'], C.PASSAGE, opening)
            if opening['clear_m'] is not None:
                self.assertGreaterEqual(opening['clear_m'], C.PASSAGE, opening)
        sides = {o['side'] for o in passable['openings']}
        self.assertEqual(sides, {'east', 'west'})

    def test_garage_and_111_approaches_stay_open(self):
        _, passable = committed()
        labels = {t['label']: t['after'] for t in passable['walking']['targets']}
        for key in ('#111 garage apron', '#111 villa walk north', '#111 villa walk south',
                    'garage 35184422304182 apron'):
            self.assertTrue(labels[key], key)


class Evidence(unittest.TestCase):
    def test_pieces_stay_in_mapped_residential_land(self):
        residential, scrub = STATE['site'].osm
        for p in STATE['parts']:
            fp = build.footprint(p)
            self.assertTrue(residential.contains(fp), p.key)
            self.assertGreater(fp.distance(scrub), 20, p.key)

    def test_extract_has_no_addresses(self):
        text = evidence.EXTRACT.read_text(encoding='utf-8')
        self.assertNotIn('addr:', text)

    def test_built_eye_height_frontage_improves_on_both_sides(self):
        before = build.coverage(STATE['site'])
        after = build.coverage(STATE['site'], STATE['meshes'])
        for side in C.WINDOWS:
            self.assertGreater(after[side]['built_eye'], before[side]['built_eye'] + 10, side)

    def test_not_one_continuous_wall(self):
        """No piece runs more than 12 m along the road, and each side keeps long openings."""
        site = STATE['site']
        for p in STATE['parts']:
            st = site.station_offset(sh.get_coordinates(build.footprint(p)))[:, 0]
            self.assertLessEqual(st.max()-st.min(), 12.0, p.key)
        _, passable = committed()
        for side in ('east', 'west'):
            longest = max(o['length_m'] for o in passable['openings'] if o['side'] == side)
            self.assertGreater(longest, 9, side)


class Geometry(unittest.TestCase):
    def test_frame_rows_follow_the_garden_collision_convention(self):
        from shapes import Frame
        f = Frame((10, -2000), (0, -1), (-1, 0))   # along south, away west
        x, z, w, d, yaw = f.row(0, 4, 0, .5)
        self.assertAlmostEqual(yaw, 180)
        self.assertAlmostEqual(d, 2)
        self.assertAlmostEqual(w, .25)
        self.assertAlmostEqual(x, 9.75)
        self.assertAlmostEqual(z, -2002)
        shape = rectangles([[x, z, w, d, yaw]])[0]
        self.assertTrue(shape.equals_exact(sh.Polygon(f.corners(0, 4, 0, .5)).normalize(), 1e-6)
                        or math.isclose(shape.symmetric_difference(sh.Polygon(f.corners(0, 4, 0, .5))).area, 0,
                                        abs_tol=1e-9))


if __name__ == '__main__':
    unittest.main()
