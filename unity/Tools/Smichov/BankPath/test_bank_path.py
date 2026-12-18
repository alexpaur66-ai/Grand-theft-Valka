"""Tests for the Na Konvářce bank path (tasks 137-139).

    python3 -I -B -m unittest discover -s unity/Tools/Smichov/BankPath
"""
import math
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402

import bank_path as B  # noqa: E402

STATE = {}


def setUpModule():
    site = B.Site()
    part = B.piece(site)
    lower, le, _, _ = B.runs(site, B.w3(site)[0].steps[0])
    STATE.update(site=site, part=part, treads=B.layout(site), audit=B.audit(site, part),
                 mesh=part.mesh.export('BP'), lower=lower, apron=B.apron(site, lower, le)[0])


def stones():
    r = B.WIDTH/2
    return [sh.Polygon(f.corners(a, b, -r, r)) for f, a, b, _ in STATE['treads'][0]]


def paved():
    """The apron slabs and the treads."""
    r = B.WIDTH/2
    return [sh.Polygon(STATE['lower'].corners(a, b, -r, r)) for a, b, _, _ in STATE['apron']] + stones()


def triangles(mesh):
    tri = mesh['positions'][mesh['indices'].reshape(-1, 3)].astype(float)
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    return tri, n/np.linalg.norm(n, axis=1)[:, None]


class Reproducible(unittest.TestCase):
    def test_sidecars_are_current(self):
        for path, text in B.sidecars(STATE['site']).items():
            self.assertEqual(text, path.read_text(encoding='utf-8'), f'Rebuild {path.name}')

    def test_build_is_deterministic(self):
        again = B.piece(STATE['site']).mesh.export('BP')
        for key in ('positions', 'indices', 'colors'):
            self.assertTrue(np.array_equal(np.asarray(again[key]), np.asarray(STATE['mesh'][key])), key)


class Grade(unittest.TestCase):
    def test_equal_risers_from_pavement_to_w3(self):
        treads, start, w3_top = STATE['treads']
        tops = [start] + [t[3] for t in treads]
        risers = np.diff(tops)
        # The rounded count, plus a tread or more only where it would break a going limit.
        self.assertIn(len(treads) - round((w3_top - start)/B.RISE), range(4))
        self.assertLessEqual(risers.max(), B.RISER_MAX)
        self.assertLess(risers.max() - risers.min(), .0015)
        # The last tread is a landing level with W3's first tread.
        self.assertEqual(treads[-1][3], w3_top)
        self.assertEqual(w3_top, 56.94)

    def test_every_tread_stands_on_the_grass(self):
        a = STATE['audit']
        self.assertGreaterEqual(a['least_above_grass_m'], B.ABOVE_GRASS)
        self.assertLessEqual(a['most_above_grass_m'], B.FLOAT_MAX)
        self.assertLessEqual(a['vertex_below_grass_m'], .081)
        self.assertGreaterEqual(min(a['going_m']), .18)
        # Every tread keeps the 0.55 m going; the flat verge below the bank
        # toe is the paved apron, not treads.
        self.assertLessEqual(max(a['going_m']), B.GOING_MAX)

    def test_apron_from_the_pavement_to_the_bank_toe(self):
        a = STATE['audit']
        slabs = STATE['apron']
        self.assertEqual(a['apron_slabs'], len(slabs))
        self.assertGreater(len(slabs), 0)
        self.assertLessEqual(a['apron_grade_max'], B.APRON_GRADE)
        self.assertGreaterEqual(a['apron_above_grass_m'][0], B.ABOVE_GRASS - 1e-3)
        self.assertLessEqual(a['apron_above_grass_m'][1], B.FLOAT_MAX)
        for (_, b, _, t1), (a0, _, t0, _) in zip(slabs, slabs[1:]):
            self.assertEqual((b, t1), (a0, t0))
        # The steps rise from the top of the apron at the toe.
        self.assertEqual(STATE['treads'][1], slabs[-1][3])
        self.assertLessEqual(slabs[0][2] - a['pavement_height_m'], .03)

    def test_supports_match_the_visible_tops(self):
        tri, n = triangles(STATE['mesh'])
        up = tri[n[:, 1] > .99]
        centre = up[:, :, [0, 2]].mean(1)
        shapes = stones()
        rows = STATE['part'].steps[len(STATE['apron']):]
        for k, ((x, z, hw, hl, yaw, h), (f, a, b, top)) in enumerate(zip(rows, STATE['treads'][0], strict=True)):
            self.assertEqual(h, top)
            own = sh.contains_xy(shapes[k].buffer(-.01), centre[:, 0], centre[:, 1])
            if k + 1 < len(shapes):
                own &= ~sh.contains_xy(shapes[k+1], centre[:, 0], centre[:, 1])
            self.assertAlmostEqual(float(up[own][:, :, 1].max()), h, places=4)


class Joins(unittest.TestCase):
    def test_one_continuous_surface_meeting_w3_edge_to_edge(self):
        a = STATE['audit']
        self.assertEqual(a['parts'], 1)
        self.assertEqual(a['holes_m2'], 0)
        self.assertEqual(a['largest_seam_m'], 0)
        self.assertLess(a['seam_to_w3_m'], .001)
        self.assertLess(a['overlap_with_w3_m2'], 1e-5)
        self.assertGreater(a['overlap_height_step_m'], .1)

    def test_pavement_join(self):
        a = STATE['audit']
        whole = sh.union_all(paved())
        self.assertFalse(whole.intersects(STATE['site'].paving))
        self.assertGreaterEqual(a['paving_gap_m'], B.GAP - 1e-4)
        self.assertLess(a['paving_gap_m'], .01)
        # The first riser from the pavement is one ordinary riser.
        treads, start, _ = STATE['treads']
        self.assertLess(abs(treads[0][3] - start - a['riser_m']), .002)

    def test_no_coplanar_faces_overlap(self):
        """Same-facing faces in one plane may touch but never overlap (z-fighting),
        within the path and against W3's mesh."""
        w3 = B.w3(STATE['site'])[0].mesh.export('W3')
        ours, n_ours = triangles(STATE['mesh'])
        theirs, n_theirs = triangles(w3)
        tri = np.concatenate([ours, theirs])
        n = np.concatenate([n_ours, n_theirs])
        mine = np.r_[np.ones(len(ours), bool), np.zeros(len(theirs), bool)]
        d = np.einsum('ij,ij->i', n, tri[:, 0])
        key = np.round(np.c_[n*1000, d*1000]).astype(np.int64)
        groups = {}
        for i, k in enumerate(map(tuple, key)):
            groups.setdefault(k, []).append(i)
        clashes = 0
        for idx in groups.values():
            if len(idx) < 2 or not mine[idx].any():
                continue
            normal = n[idx[0]]
            u = np.cross(normal, [0, 1, 0] if abs(normal[1]) < .9 else [1, 0, 0])
            u /= np.linalg.norm(u)
            v = np.cross(normal, u)
            # Shrink by 2 mm: float32 positions near Z = -2075 m round shared edges.
            polys = [sh.Polygon(np.c_[tri[i] @ u, tri[i] @ v]).buffer(-.002) for i in idx]
            # Faces of one solid in one plane are fine; compare solids pairwise.
            for p in range(len(idx)):
                for q in range(p+1, len(idx)):
                    if mine[idx[p]] and mine[idx[q]] and abs(idx[p] - idx[q]) < 2:
                        continue
                    if polys[p].intersection(polys[q]).area > 1e-6:
                        clashes += 1
        self.assertEqual(clashes, 0)


class Clearances(unittest.TestCase):
    def test_no_collision_rows_and_nothing_blocked(self):
        part = STATE['part']
        self.assertEqual(part.rows, {'stone': [], 'garden': []})
        self.assertEqual({k for k, _ in part.soft}, {'pavement steps', 'garden steps'})

    def test_vertices_stay_inside_the_stones(self):
        v = STATE['mesh']['positions'].astype(float)
        whole = sh.union_all([s for _, s in STATE['part'].soft]).buffer(.002)
        self.assertTrue(sh.contains_xy(whole, v[:, 0], v[:, 2]).all())

    def test_scene_clearances(self):
        a = STATE['audit']
        self.assertGreaterEqual(a['installed_box_m'], B.TRUNK_GAP)
        self.assertGreaterEqual(a['car_lanes_m'], 2.40)
        self.assertGreaterEqual(a['walkers_m'], .70)
        self.assertGreaterEqual(a['buildings_m'], .90)
        self.assertGreater(a['kept_clear_m'], 0)
        self.assertTrue(a['osm_residential'])

    def test_installed_foreign_geometry_leaves_the_treads_clear(self):
        a = STATE['audit']
        self.assertEqual(a['foreign_below_head_by_batch'], {})
        self.assertEqual(a['low_leaves_m'], [])
        self.assertEqual(B.southgardens_rules(STATE['site'], STATE['part']), 'pass')

    def test_shared_keepout_follows_the_tread_footprint(self):
        site = STATE['site']
        expected = sh.union_all(paved()).buffer(.25, join_style='mitre')
        shape, ceiling = B.planting_clearance(site)
        self.assertTrue(shape.equals(expected))
        self.assertAlmostEqual(ceiling, STATE['part'].steps[-1][5] + B.HEAD)

    def test_verge_keeps_existing_plants_and_trunk_rows(self):
        result = B.keepout_effect(STATE['site'])
        self.assertEqual(result['tuft_vertices_over_stones'][1], 0)
        self.assertGreater(result['tuft_vertices_over_stones'][0], 0)
        self.assertGreater(result['meadow_vertices_removed'], 0)
        self.assertEqual(result['meadow_vertices_added'], 0)
        self.assertTrue(result['trunks_unchanged'])

    def test_prune_a_low_leaf_card_that_crosses_the_keepout(self):
        from foliage import spray_clip

        clip = spray_clip(sh.box(0, 0, 1, 1), 2.)
        low = [(-1, 1, .2), (2, 1.5, .2), (-1, 1, .8), (2, 1.5, .8)]
        self.assertTrue(clip(low))
        self.assertFalse(clip([(x, y+1, z) for x, y, z in low]))
        self.assertFalse(clip([(x, y, z+1) for x, y, z in low]))


class Walking(unittest.TestCase):
    def test_replay_of_walk_model_footing(self):
        a = STATE['audit']
        self.assertLessEqual(a['walk_largest_support_change_m'], B.WALK_STEP)
        self.assertLessEqual(a['walk_terrain_range_m'], B.GRADE_SPAN)
        self.assertAlmostEqual(a['walk_start_end_m'][1], 59.695, places=3)
        self.assertGreater(a['walk_body_to_boxes_m'], .3)

    def test_support_replica(self):
        rows = [[0, 0, .5, .2, 0, 1.0], [0, .3, .5, .2, 30, 1.2]]
        self.assertEqual(B.support(rows, 0, 0, .5), 1.0)
        self.assertEqual(B.support(rows, 0, .3, .5), 1.2)
        self.assertEqual(B.support(rows, 0, 0, 1.1), 1.1)     # below the grass: ignored
        self.assertEqual(B.support(rows, 2, 2, .5), .5)

    def test_rows_change_nothing_off_the_stones(self):
        site = STATE['site']
        both = np.loadtxt(B.SG.WALK_STEPS, delimiter=',', skiprows=1).tolist()
        bank_rows = {tuple(row) for row in STATE['part'].steps}
        installed = [row for row in both if tuple(row) not in bank_rows]
        self.assertEqual(len(both) - len(installed), len(STATE['part'].steps))
        whole = sh.union_all(paved()).buffer(.01)
        xs, zs = np.meshgrid(np.arange(6, 17, .25), np.arange(-2078, -2066, .25))
        pts = np.c_[xs.ravel(), zs.ravel()]
        pts = pts[~sh.contains_xy(whole, pts[:, 0], pts[:, 1])]
        ground = site.ground(pts)
        for (x, z), g in zip(pts, ground):
            self.assertEqual(B.support(installed, x, z, g), B.support(both, x, z, g))

    def test_lawn_point_of_the_csharp_check_is_off_the_stones(self):
        self.assertGreater(sh.union_all(paved()).distance(sh.Point(10.10, -2075.30)), .3)

    def test_route_file_order(self):
        rows = B.ROUTE.read_text(encoding='utf-8').splitlines()[1:]
        kinds = [r.split(',')[0] for r in rows]
        self.assertEqual(kinds[0], 'park')
        self.assertEqual(kinds.count('bank'), len(STATE['part'].steps))
        self.assertEqual(kinds.count('w3'), 20)
        heights = [float(r.split(',')[3]) for r in rows[1:]]
        self.assertTrue(all(b >= a for a, b in zip(heights, heights[1:])))


class Waypoints(unittest.TestCase):
    def test_task_waypoints(self):
        """The arch, garden and door points already lie on W3's stones; the
        pavement point is within 0.1 m of the new foot."""
        w = STATE['audit']['waypoints_to_path_m']
        self.assertLess(w['west pavement'], .1)
        for key in ('white arch', 'garden', 'red-door landing'):
            self.assertEqual(w[key], 0)

    def test_bend_is_small(self):
        self.assertLess(STATE['audit']['bend_deg'], 8)
        # 3.306 m on the earlier ground; the bank now rises from the lidar-fitted pavement.
        _, start, w3_top = STATE['treads']
        self.assertLess(math.fabs(STATE['audit']['rise_m'] - (w3_top - start)), .01)


if __name__ == '__main__':
    unittest.main()
