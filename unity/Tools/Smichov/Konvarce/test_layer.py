"""Tests for the Konvářce boundary layer (tasks 36-38, 47-49). Rebuilds once, about 15 s."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402

import layer  # noqa: E402


class LayerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pots = []
        cls.sprays = []
        draw_pot = layer.pot
        draw_spray = layer.planting_spray

        def capture_pot(ctx, bed, face, u, d, radius, color):
            points = face.lime.points
            start = len(points)
            draw_pot(ctx, bed, face, u, d, radius, color)
            vertices = np.asarray(points[start:])
            surface = layer.pot_support(ctx, bed, vertices[:, [0, 2]])
            cls.pots.append((radius, vertices, surface))

        def capture_spray(mesh, surface, face, u, d, tile, angle, height, width, lean, colour):
            start = len(mesh.positions)
            draw_spray(mesh, surface, face, u, d, tile, angle, height, width, lean, colour)
            if len(mesh.positions) > start:
                points = np.asarray(mesh.positions[start:])
                x, y, z = points[1]
                ground = surface.at(x, z)
                cls.sprays.append((tile, y-ground, float(points[:, 1].max()-ground)))

        with patch.object(layer, 'pot', side_effect=capture_pot), \
             patch.object(layer, 'planting_spray', side_effect=capture_spray):
            cls.ctx, cls.runs, cls.boxes, cls.meshes = layer.build()
        cls.report = layer.check_geometry(cls.ctx, cls.runs, cls.boxes, cls.meshes)
        cls.drawn = [r for r in cls.runs if r.boxes or r.soft]

    def opening_at(self, side, station):
        for o in self.report['openings']:
            a, b = o['stations']
            if o['side'] == side and a <= station <= b:
                return o
        self.fail(f'No opening on the {side} at {station} m')

    def test_hard_edges_installed_once(self):
        source = json.loads(layer.PROPOSED.read_text(encoding='utf-8'))
        edges = np.asarray(source['stone'] + source['garden'], dtype='<f4')
        counts = Counter(r.tobytes() for r in self.ctx.walls)
        for edge in edges:
            self.assertEqual(counts[edge.tobytes()], 1, str(edge))
        self.assertEqual(len(layer.neighbours(self.ctx.walls)), len(self.ctx.walls)-len(edges))
        np.testing.assert_array_equal(layer.neighbours(np.vstack([edges, edges[0]])), edges[:1])

    def test_installed_files_match_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            pack, proposed, passable = (Path(folder)/n for n in ('K.bytes', 'p.json', 's.json'))
            layer.write_all(self.meshes, self.boxes, pack, proposed, self.ctx, self.runs, passable)
            self.assertEqual(gzip.decompress(pack.read_bytes()),
                             gzip.decompress(layer.PACK.read_bytes()))
            self.assertEqual(proposed.read_bytes(), layer.PROPOSED.read_bytes())
            self.assertEqual(passable.read_bytes(), layer.PASSABLE.read_bytes())
            self.assertEqual((pack.parent/'CameraTops.csv').read_bytes(),
                             (layer.RES/'CameraTops.csv').read_bytes())

    def test_windows_cover_both_sides_of_the_climb(self):
        spans = sorted((w[0], w[1], round(w[2]), round(w[3])) for w in self.ctx.windows)
        self.assertEqual(spans, [('left', 'mixed', 2108, 2234), ('right', 'garden', 2332, 2364),
                                 ('right', 'garden', 2399, 2428), ('right', 'planting', 2108, 2234)])

    def test_right_of_the_climb_stays_open(self):
        # Forest to about 2162 m, then houses close to the road: nothing to dress.
        self.assertFalse([r for r in self.drawn if r.zone == ('right', 2108)])
        self.assertEqual(self.opening_at('right', 2150)['stations'], [2108.0, 2234.0])

    def test_solid_contacts_and_cutout_plants_use_existing_materials(self):
        packed = layer.read_pack(layer.PACK)
        self.assertEqual([m['name'] for m in packed],
                         ['Konvářce stone frontage', 'Konvářce garden edges',
                          'Konvářce garden planting', 'Konvářce HillHomes entrances',
                          'Konvářce HillHomes metal', 'Konvářce gated frontage', 'HillGates hedge',
                          'Konvářce house entries', 'Konvářce house entries metal', 'Konvářce awning lamps',
                          'Konvářce street walls'])
        for m, texture, triangles in zip(packed[3:5] + packed[7:9], ('FacadeLime', 'Ironwork')*2,
                                         (60, 30, 852, 216), strict=True):
            self.assertEqual((m['part'], m['mode'], m['texture'], m['doubleSided'], m['ni']),
                             ('static', 'solid', 'Smichov/' + texture, False, 3*triangles))
            self.assertTrue((layer.RES / (texture + '.png')).is_file())
        lamps = packed[9]
        self.assertEqual((lamps['part'], lamps['mode'], lamps['texture'], lamps['doubleSided'],
                          lamps['nv'], lamps['ni']), ('static', 'unlit', '', False, 8, 12))
        for m in packed[:2]:
            self.assertEqual((m['part'], m['mode'], m['texture'], m['doubleSided']),
                             ('static', 'solid', 'Smichov/FacadeLime', False))
            self.assertTrue((layer.RES/'FacadeLime.png').is_file())
        plants = packed[2]
        self.assertEqual((plants['part'], plants['mode'], plants['texture'], plants['doubleSided']),
                         ('static', 'cutout', 'Smichov/LeafCanopy', True))
        self.assertTrue((layer.RES/'LeafCanopy.png').is_file())
        self.assertTrue(plants['hasUV'])
        for m in packed:
            self.assertLess(m['nv'], 65536)
        total = sum(m['ni']//3 for m in packed)
        self.assertLessEqual(total, layer.BUDGET)

    def test_leaves_and_flowers_share_grounded_sprays(self):
        tiles, roots, tops = np.asarray(self.sprays).T
        self.assertGreater(len(roots), 100)
        self.assertIn(15, tiles)
        self.assertGreaterEqual(len(np.unique(tiles)), 4)
        np.testing.assert_allclose(roots, -.025, rtol=0, atol=1e-6)
        self.assertGreater(float(tops.min()), .04)
        self.assertLess(float(tops.max()), .95)
        self.assertGreater(float(np.ptp(tops)), .45)

    def test_winding_matches_normals(self):
        # Same rule as unity/Checks/Packs CheckWinding; PragueSurface culls back faces.
        for m in layer.read_pack(layer.PACK):
            p, n = m['positions'].astype(float), m['normals'].astype(float)
            a, b, c = m['indices'].reshape(-1, 3).T
            cross = np.cross(p[b]-p[a], p[c]-p[a])
            self.assertTrue(((cross*(n[a]+n[b]+n[c])).sum(1) > 0).all(), m['name'])

    def test_wire_faces_the_road(self):
        garden = self.meshes[1]
        faces = garden['indices'].reshape(-1, 3)
        wire = (garden['colors'][faces, :3] == [94, 94, 88]).all(axis=(1, 2))
        points = garden['positions'][faces[wire]].astype(float)
        self.assertGreater(len(points), 0)
        centres = points.mean(axis=1)[:, [0, 2]]
        at = sh.line_locate_point(self.ctx.route, sh.points(centres))
        road = sh.get_coordinates(sh.line_interpolate_point(self.ctx.route, at))
        normals = np.cross(points[:, 1]-points[:, 0], points[:, 2]-points[:, 0])
        self.assertTrue((np.einsum('ij,ij->i', normals[:, [0, 2]], road-centres) > 0).all())

    def test_pots_stand_on_the_top_of_the_beds(self):
        self.assertGreater(len(self.pots), 0)
        for radius, points, surface in self.pots:
            y = points[:, 1]
            gap = y-surface
            rim = np.isclose(y, y.max(), rtol=0, atol=1e-5)
            self.assertTrue((gap[rim] > 1.4*radius).all())
            self.assertAlmostEqual(float(gap.min()), -.012, places=4)

    def test_clearances(self):
        r = self.report
        self.assertGreaterEqual(r['paving_clearance_m'], layer.CLEAR)
        self.assertGreaterEqual(r['route_clearance_m'], 4.5)
        self.assertGreaterEqual(r['building_clearance_m'], layer.HOUSE_GAP - .01)
        self.assertGreaterEqual(r['obstacle_clearance_m'], layer.OBSTACLE_GAP - .01)
        self.assertGreaterEqual(r['approach_clearance_m'], layer.APPROACH_GAP)
        self.assertGreater(r['side_road_sight_clear_m'], 4)
        for name in ('gardens', 'bank', 'fixtures', 'houses'):
            self.assertEqual(r[f'{name}_vertices_inside'], 0)

    def test_solids_leave_a_walking_passage(self):
        # Body 0.56 m plus shoulders: no new solid within 0.9 m of an installed one,
        # and none between two plots.
        self.assertAlmostEqual(layer.PASSAGE, .9)
        self.assertGreaterEqual(self.report['solid_to_installed_solid_m'], layer.PASSAGE)
        self.assertGreaterEqual(self.report['solid_between_plots_min_m'], layer.PASSAGE)

    def test_bed_by_the_fence_near_2400(self):
        # The task-37 box left 0.605 m to the garden fence; now only the edging is solid.
        near = [r for r in self.drawn if r.zone == ('right', 2399) and layer.span(self.ctx, r)[0] < 2407]
        self.assertTrue(near)
        for r in near:
            for row in r.boxes:
                shape = layer.rectangles([row])[0]
                self.assertGreaterEqual(shape.distance(self.ctx.hard), layer.PASSAGE)
                self.assertLessEqual(min(row[2], row[3]), .2)     # a thin edge, not a bed

    def test_single_row_at_2113_to_2117(self):
        self.assertEqual(self.report['max_rows_per_station'], 1)
        rows = [r for r in self.drawn if r.zone == ('left', 2108)
                and layer.span(self.ctx, r)[0] < 2125]
        for a in rows:
            for b in rows:
                if a is not b:
                    sa, sb = layer.span(self.ctx, a), layer.span(self.ctx, b)
                    self.assertLess(min(sa[1], sb[1]) - max(sa[0], sb[0]), .5)

    def test_last_bed_stays_on_its_branch(self):
        self.assertLessEqual(self.report['max_beyond_window_m'], .5)
        v = self.meshes[1]['positions'].astype(float)
        near = np.hypot(v[:, 0]+30, v[:, 2]+1960) < 40
        st = [self.ctx.route.project(sh.Point(x, z)) for x, z in v[near][:, [0, 2]]]
        self.assertLess(max(st), 2428.5)

    def test_kept_openings(self):
        for label, side, station, least in layer.KEEP_OPEN:
            o = self.opening_at(side, station)
            if least is None:
                self.assertIsNone(o['clear_m'], label)
            else:
                self.assertGreaterEqual(o['clear_m'], least, label)

    def test_trunks_stand_in_openings(self):
        self.assertEqual(sorted(round(s) for s, _ in self.ctx.trunks), list(layer.TREES))
        for s in layer.TREES:
            a, b = self.opening_at('left', s)['stations']
            self.assertLessEqual(a, s - layer.TREE_OPEN + .1)
            self.assertGreaterEqual(b, s + layer.TREE_OPEN - .1)

    def test_openings_between_plots(self):
        # No continuous barrier: every plot ends at an opening of at least PASSAGE.
        left = [o for o in self.report['openings'] if o['side'] == 'left']
        self.assertGreaterEqual(len(left), 10)
        for o in self.report['openings']:
            self.assertGreaterEqual(o['stations'][1] - o['stations'][0], layer.PASSAGE)

    def test_stone_only_in_short_lengths(self):
        plots = {}
        for r in self.drawn:
            if r.treat == 'wall':
                plots[r.plot] = plots.get(r.plot, 0) + r.length
        self.assertTrue(plots)
        self.assertLessEqual(max(plots.values()), layer.WALL_MAX + .01)
        stone = sum(plots.values())
        planted = sum(r.length for r in self.drawn if r.treat != 'wall')
        self.assertLess(stone, planted / 2)

    def test_gardens_have_their_own_shape(self):
        treats = {r.treat for r in self.drawn}
        self.assertEqual(treats, {'wall', 'bed', 'hedge'})
        beds = {}
        for r in self.drawn:
            for kind, shape in r.soft:
                if kind == 'bed':
                    beds[r.plot] = round(shape.area / max(r.length, 1), 2)
        self.assertGreaterEqual(len(set(beds.values())), 6)
        setbacks = {round(r.setback, 2) for r in self.drawn}
        self.assertGreaterEqual(len(setbacks), 4)

    def test_soft_and_solid_files(self):
        rows = json.loads(layer.PROPOSED.read_text())
        self.assertEqual(sorted(rows), ['garden', 'note', 'stone', 'walls', 'walls_note', 'walls_top_m'])
        self.assertTrue(rows['stone'] and rows['garden'])
        for row in rows['stone'] + rows['garden']:
            self.assertEqual(len(row), 5)
            self.assertLessEqual(min(row[2], row[3]), .3)          # tight, not whole beds
        soft = json.loads(layer.PASSABLE.read_text())
        self.assertEqual({s['kind'] for s in soft['soft']}, {'bed', 'hedge'})
        for s in soft['soft']:
            self.assertGreaterEqual(len(s['corners_xz']), 4)
            self.assertLess(s['stations'][0], s['stations'][1])
        self.assertEqual(soft['openings'], json.loads(json.dumps(self.report['openings'])))

    def test_ground_fit(self):
        ends = self.report['ends']
        self.assertLessEqual(ends['max_end_float_m'], 0)
        self.assertGreater(ends['min_end_height_above_grass_m'], .1)
        for m in self.meshes:
            v = m['positions'].astype(float)
            g = self.ctx.ground(v[:, [0, 2]])
            # Footings sink into the slope but never by more than half a metre.
            self.assertGreater((v[:, 1]-g).min(), -.5)


if __name__ == '__main__':
    unittest.main()
