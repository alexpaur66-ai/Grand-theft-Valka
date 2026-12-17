"""Tests for the HillGates cluster (tasks 290-292). About 10 s."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gates as G  # noqa: E402

CTX, OUT, DATA = G.evaluate()
R = DATA['report']
C = R['checks']


class Cluster(unittest.TestCase):
    def test_outputs_current(self):
        text = json.dumps(DATA, ensure_ascii=False, indent=1)+'\n'
        self.assertEqual(G.OUT.read_text(encoding='utf-8'), text)

    def test_inside_window_after_the_parked_pick(self):
        s0, s1 = R['stations_m']
        hatch, _, _ = G.neighbours_on_climb()
        self.assertEqual(hatch['station'], 2363.67)
        np.testing.assert_array_equal(CTX.walls[-45], np.array(hatch['fleet_box'], '<f4'))
        self.assertGreaterEqual(s0, hatch['station'] + 2.5)
        self.assertLessEqual(s1, G.WINDOW[1])
        self.assertGreaterEqual(C['parked_pick_2363_gap_m'], .6)

    def test_contacts(self):
        self.assertTrue(C['all_solids_on_free_lawn_with_passage'])
        self.assertGreaterEqual(C['min_gap_to_installed_solids_m'], C['passage_m'])
        self.assertGreaterEqual(C['min_gap_to_paving_m'], .3)
        self.assertEqual(C['footway_paving_overlap_m2'], 0)

    def test_access(self):
        self.assertGreaterEqual(C['gate_clear_width_m'], C['passage_m'])
        self.assertGreaterEqual(C['walk_line_through_gate_clearance_m'], G.K.BODY/2)
        self.assertGreater(C['door_and_garage_approaches_gap_m'], G.K.APPROACH_GAP)
        self.assertGreater(C['leaf_bottom_rail_over_swing_ground_m'], 0)

    def test_neighbours_and_views(self):
        self.assertGreater(C['porch_209_gap_m'], 5)
        self.assertFalse(C['view_218_house_row_crosses_cluster'])
        self.assertGreater(C['drive_line_gap_m'], 4.5)
        seen, total = C['seen_from_uphill_drive_samples']
        self.assertGreater(total, 0)
        self.assertGreaterEqual(seen/total, .8)

    def test_budget_and_meshes(self):
        # The original wall, metal and hedges keep their own budget.
        self.assertLess(OUT['gate_cost'], 2000)
        self.assertLess(R['garden_triangles'], 1800)
        self.assertEqual(R['triangles_total'], OUT['gate_cost'] + R['garden_triangles'])
        for m in OUT['meshes']:
            self.assertEqual(len(m['indices']) % 3, 0)

    def test_installed_meshes_and_contacts(self):
        rows = np.asarray(DATA['solid'], '<f4')
        self.assertEqual(len(rows), 9)
        np.testing.assert_array_equal(CTX.walls[-9:], rows)
        self.assertEqual(len(G.neighbours(CTX.walls)), len(CTX.walls) - 9)
        tops = np.loadtxt(G.K.RES/'CameraTops.csv', delimiter=',', skiprows=1, dtype='<f4')
        np.testing.assert_array_equal(tops[137:146, :5], rows)
        np.testing.assert_array_equal(tops[137:146, 5], np.asarray(DATA['camera_tops_m'], '<f4'))
        for row in rows:
            self.assertEqual(np.all(CTX.walls == row, axis=1).sum(), 1)
        installed = G.K.read_pack(G.K.PACK)
        self.assertEqual(json.loads(G.K.PASSABLE.read_text(encoding='utf-8'))['soft'][-len(DATA['soft']):], DATA['soft'])
        for baked, new in zip(installed[5:7], OUT['meshes'], strict=True):
            for key in ('name', 'texture', 'positions', 'colors', 'uvs', 'normals', 'indices'):
                expected = np.asarray(new[key], '<f4') if key == 'uvs' else new[key]
                np.testing.assert_array_equal(baked[key], expected)

    def test_camera_coverage_and_support(self):
        """The leaf stands clear, all eight masonry pieces are embedded."""
        mesh = OUT['meshes'][0]
        p = mesh['positions'][:OUT['slab_first']]
        covered = np.zeros(len(p), bool)
        for i, rect in enumerate(G.K.rectangles(CTX.walls[-9:])):
            # Positions and oriented PG01 contacts are independently rounded.
            inside = G.sh.contains_xy(rect.buffer(.0003), p[:, 0], p[:, 2])
            top = DATA['camera_tops_m'][i]
            covered |= inside & (p[:, 1] <= top)
            q = p[inside]
            self.assertTrue(np.any((q[:, 1] <= top) & (q[:, 1] > top-.0011)))
            if i < 8:
                ground = CTX.ground(G.sh.get_coordinates(rect)[:-1])
                self.assertGreaterEqual((q[:, 1] < ground.min()-.07).sum(), 4)
        self.assertTrue(covered.all(), p[~covered][:5])
        leaf = p[OUT['leaf_first']:]
        gap = leaf[:, 1] - CTX.ground(leaf[:, [0, 2]])
        self.assertGreater(float(gap.min()), .04)
        # A top with downward winding vanished at street eye height in the study.
        for top in OUT['pier_tops']:
            vertex = np.abs(p[:, 1]-top) < .0001
            self.assertEqual((mesh['normals'][:len(p)][vertex, 1] > .99).sum(), 4)

    def test_threshold_fit(self):
        mesh = OUT['meshes'][0]
        faces = mesh['indices'].reshape(-1, 3)
        slab = faces[(faces[:, 0] >= OUT['slab_first']) & (faces[:, 0] < OUT['garden']['border_start'])]
        upwards = mesh['normals'][slab[:, 0], 1] > .95
        self.assertGreaterEqual(upwards.sum(), 2*len(OUT['garden']['stones']))
        triangles = mesh['positions'][slab[upwards]].astype(float)
        # Both surfaces are planar per triangle, so all vertical extrema
        # occur at corners of the overlaid triangles, including grade breaks.
        tree = CTX.ground.tree
        tops = G.sh.polygons(triangles[:, :, [0, 2]])
        i, j = tree.query(tops, predicate='intersects')
        xy, k = G.sh.get_coordinates(G.sh.intersection(tops[i], tree.geometries[j]), return_index=True)
        def height(faces):
            a, b, c = faces.transpose(1, 0, 2)
            n = np.cross(b-a, c-a)
            return a[:, 1] - ((xy-a[:, [0, 2]]) * n[:, [0, 2]]).sum(1)/n[:, 1]
        gap = height(triangles[i[k]]) - height(CTX.ground.tri[j[k]])
        self.assertGreater(float(gap.min()), .003)
        self.assertLess(float(gap.max()), .011)
        stones = G.sh.union_all(OUT['garden']['stones'])
        self.assertLess(stones.symmetric_difference(G.sh.union_all(tops)).area, .002)

    def test_bed_extents(self):
        # Check baked leaf tips against the same polygons as passable.json.
        beds = G.sh.union_all([G.sh.Polygon(p['corners_xz']) for p in DATA['soft'] if p['kind'] == 'bed'])
        points = OUT['meshes'][1]['positions'][OUT['garden']['plant_start']:]
        self.assertGreater(len(points), 0)
        self.assertTrue(G.sh.contains_xy(beds, points[:, 0], points[:, 2]).all())
        self.assertLess((points[:, 1]-CTX.ground(points[:, [0, 2]])).max(), .5)

    def test_path_to_beds(self):
        garden = OUT['garden']
        self.assertEqual(len(garden['stones']), 20)
        self.assertEqual(len(garden['beds']), 3)
        path = G.sh.LineString(DATA['garden_path_xz'])
        self.assertGreater(path.length, 6)
        beds = G.sh.union_all(garden['beds'])
        self.assertGreater(path.distance(beds), .45)
        self.assertLess(path.distance(beds), .55)
        occupied = G.sh.union_all(garden['stones'] + garden['beds'])
        self.assertTrue(CTX.residential.covers(occupied))
        self.assertTrue(occupied.disjoint(CTX.paved))
        self.assertGreater(occupied.distance(CTX.buildings), 3)
        self.assertGreater(occupied.distance(CTX.approaches), G.K.APPROACH_GAP)
        flags, fan = garden['stones'][:17], garden['stones'][17:]
        for a, b in zip(flags, flags[1:]):
            self.assertGreater(a.distance(b), .02)
            self.assertLess(a.distance(b), .04)
        for tip in fan:
            self.assertLess(flags[-1].distance(tip), .04)
            self.assertLess(tip.distance(garden['beds'][-1]), .07)
        for i, stone in enumerate(garden['stones']):
            self.assertTrue(stone.disjoint(beds))
            for other in garden['stones'][i+1:]:
                self.assertGreater(stone.distance(other), .01)
        # In the bed the water rim clears the soil and stays below ankle height.
        mesh = OUT['meshes'][0]
        dish = mesh['positions'][garden['dish_start']:]
        rel = dish[:, 1] - CTX.ground(dish[:, [0, 2]])
        self.assertLess(float(rel.min()), -.03)
        self.assertLess(float(rel.max()), .09)
        self.assertTrue(G.sh.contains_xy(beds, dish[:, 0], dish[:, 2]).all())

    def test_gate_visible_from_both_sides(self):
        # The original generic hedge occupied the gate itself. Check the actual
        # low leaf cards, including their outer wings, not just the plant roots.
        face = OUT['face']
        path = G.sh.LineString([face.xz(OUT['gate'], d) for d in (1.18, -1.78)]).buffer(.38)
        solids = G.sh.union_all(G.K.rectangles(DATA['solid']))
        walk = G.sh.LineString(DATA['garden_path_xz']).buffer(.40)
        exclusion = solids.union(path).union(walk)
        for mesh in G.K.read_pack(G.K.RES/'Foliage.bytes') + G.K.read_pack(G.K.PACK)[6:7]:
            tri = mesh['positions'][mesh['indices'].reshape(-1, 3)]
            # The 49-53 m band of the earlier ground, relative to the gate path.
            y = OUT['y_path']
            low = tri[(tri[:, :, 1].min(1) < y+2.126) & (tri[:, :, 1].max(1) > y-1.874)]
            if len(low):
                hits = G.sh.intersects(G.sh.polygons(low[:, :, [0, 2]]), exclusion)
                self.assertFalse(hits.any(), (mesh['name'], low[hits][:2]))


if __name__ == '__main__':
    unittest.main()
