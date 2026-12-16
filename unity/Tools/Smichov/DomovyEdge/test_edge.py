"""Checks for the Smichov/DomovyEdge pass.

    python3 -m unittest discover -s unity/Tools/Smichov/DomovyEdge -v
"""
import csv
import gzip
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import edge  # noqa: E402
import domovy  # noqa: E402
import surfaces  # noqa: E402
from geometry import RES, write_pack  # noqa: E402

WALKER = .28        # half the player's 0.56 m body


def rect(row):
    x, z, w, d, yaw = row
    a = np.radians(yaw)
    sn, cs = np.sin(a), np.cos(a)
    return sh.Polygon([(x+i*cs+j*sn, z-i*sn+j*cs) for i, j in [(-w, -d), (w, -d), (w, d), (-w, d)]])


def triangles(batch):
    return batch['positions'][batch['indices'].reshape(-1, 3)].astype(float)


class DomovyEdge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches, cls.edge = edge.generate()
        cls.rows = json.loads(edge.ROWS.read_text(encoding='utf-8'))
        cls.placed = [r for k in (*edge.STAIRHEADS, 'lift_gate', 'bicycle_parking') for r in cls.rows[k]]
        cls.solid = sh.union_all([rect(r) for r in cls.placed])
        cls.ground = cls.edge.ground

    def test_committed_pack_and_rows_are_current(self):
        again, other = edge.generate()
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / 'a.bytes', Path(directory) / 'b.bytes'
            write_pack(a, self.batches)
            write_pack(b, again)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(gzip.decompress(a.read_bytes()), gzip.decompress(edge.PACK.read_bytes()),
                             'Run edge.py')
        self.assertEqual(other.rows_json(), edge.ROWS.read_text(encoding='utf-8'), 'Run edge.py')

    def test_pack_decodes_with_unity_winding(self):
        packed = domovy.read_pack(edge.PACK)
        self.assertEqual([b['name'] for b in packed], [b['name'] for b in self.batches])
        for batch in packed:
            t = batch['positions'][batch['indices']].astype(float)
            cross = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
            normal = batch['normals'][batch['indices']].sum(1)
            self.assertTrue((np.einsum('ij,ij->i', cross, normal) > 0).all(), batch['name'])
            if batch['texture']:
                self.assertTrue(any((RES.parent / (batch['texture'] + ext)).is_file()
                                    for ext in ('.png', '.jpg')), batch['texture'])

    def test_budget(self):
        count = sum(b['indices'].size // 3 for b in self.batches)
        self.assertLessEqual(len(self.batches), 5)
        self.assertLess(count, 6000)
        for batch in self.batches:
            self.assertLess(len(batch['positions']), 65535)

    def test_rows_documented_and_tight(self):
        self.assertIn('metres', self.rows['units'])
        self.assertEqual(len(self.placed), 10)
        for row in self.placed:
            self.assertEqual(len(row), 5)
            self.assertTrue(0 < row[2] < 1 and 0 < row[3] < 5, row)
        # Every part that would stop a walker lies inside a proposed row.
        parts = sh.union_all(self.edge.metal.solid + self.edge.lime.solid)
        self.assertLess(parts.difference(self.solid.buffer(.005)).area, 1e-4)
        # ... and the rows add little beyond those parts.
        self.assertLess(self.solid.area - parts.area, .25 * self.solid.area)

    @staticmethod
    def ground_rows():
        data = gzip.decompress((RES / 'Ground.bytes').read_bytes())
        count, = struct.unpack_from('<I', data, 8)
        return np.frombuffer(data, '<f4', offset=len(data)-20*count).reshape(-1, 5)

    def test_active_ground_obstacles(self):
        # PG01 ends with count oriented float32 boxes. Match one occurrence
        # of every active row so a repeated bake cannot mask a duplicate.
        rows = self.ground_rows()
        active = set()
        for row in self.placed:
            matches = np.flatnonzero(np.all(np.abs(rows-np.asarray(row, '<f4')) < 2e-5, axis=1))
            self.assertEqual(len(matches), 1, row)
            active.add(int(matches[0]))
        self.assertEqual(len(active), len(self.placed))
        near = sh.distance(sh.points(rows[:, :2]), self.solid) <= rows[:, 2]+rows[:, 3]
        for i in np.flatnonzero(near):
            if i not in active:
                self.assertFalse(rect(rows[i]).intersects(self.solid), rows[i])

    def test_coping_corners(self):
        cap, = [b for b in self.batches if b['name'].endswith('coping')]
        t = triangles(cap)
        tops = sh.polygons(t[np.ptp(t[:, :, 1], axis=1) < .001][:, :, [0, 2]])
        self.assertGreater(sh.area(tops).sum(), 12.)
        self.assertAlmostEqual(sh.area(tops).sum(), sh.union_all(tops).area, places=5)

    def test_ground_fit(self):
        for batch in self.batches:
            t = triangles(batch)
            y, kind = self.ground.height(t[:, :, 0].ravel(), t[:, :, 2].ravel())
            self.assertTrue((kind >= 0).all(), batch['name'])
            lift = t[:, :, 1].ravel() - y
            flat = np.all(abs(t[:, :, 1] - t[:, :1, 1]) < .05, axis=1).repeat(3) & (lift < .05)
            if batch['name'].endswith('pavers'):
                self.assertTrue(((lift > .003) & (lift < .006)).all(), batch['name'])
            if batch['name'].endswith('well'):
                # Well and nosings, excluding the stand and gate parts.
                for ident in edge.STAIRHEADS.values():
                    well = sh.Polygon(edge.feature(ident)['xz']).buffer(-edge.WALL_HALF)
                    inside = sh.contains_xy(well, t[:, :, 0].ravel(), t[:, :, 2].ravel())
                    sel = flat & inside
                    self.assertGreater(sel.sum(), 50)
                    self.assertTrue(((lift[sel] > .006) & (lift[sel] < .013)).all(), ident)
        # Walls, posts and the gate housing start at or below the paving.
        p = np.concatenate([np.asarray(m.points) for m in (self.edge.lime, self.edge.metal)])
        for row in self.placed:
            footprint = rect(row)
            inside = sh.intersects(footprint.buffer(.01), sh.points(p[:, [0, 2]]))
            q = p[inside]
            y, _ = self.ground.height(q[:, 0], q[:, 2])
            self.assertLessEqual((q[:, 1] - y).min(), 0., row)

    def test_walkers_and_paths_stay_clear(self):
        with (RES.parent / 'Crowd/Promenades.csv').open(encoding='utf-8') as f:
            walks = [sh.LineString([(float(r['x0']), float(r['z0'])), (float(r['x1']), float(r['z1']))])
                     if (r['x0'], r['z0']) != (r['x1'], r['z1']) else sh.Point(float(r['x0']), float(r['z0']))
                     for r in csv.DictReader(f)]
        near = [w for w in walks if w.distance(self.solid) < 20]
        self.assertTrue(near)
        # Allow lateral room for residents walking past the E1 west wall.
        for walk in near:
            self.assertGreater(walk.distance(self.solid), .67, walk.wkt)
        # Mapped court paths, the SideStreets walk to the entrance and #107's joins.
        sources = edge.sources()
        paths = [sh.LineString(w['xz']) for w in sources['ways'] if w['role'] == 'courtyard path']
        for path in paths:
            self.assertGreater(path.distance(self.solid), 1.3)
        walk = sh.LineString([(-81.44, -347.2), (-80.91, -349.77), (-80.28, -353.31), (-76.67, -373.34)])
        self.assertGreater(walk.distance(self.solid), 3)
        for join in surfaces.courtyard_links():
            self.assertGreater(join.distance(self.solid), 3)
        # Nothing in the pass reaches the transit area east of Stroupežnického.
        street = sh.LineString(edge.feature(97540686)['xz'])
        p = np.concatenate([np.asarray(b['positions'], float) for b in self.batches])
        east = np.array([street.interpolate(street.project(sh.Point(x, z))).x for x, z in p[:, [0, 2]]])
        self.assertTrue((p[:, 0] < east - 4).all())

    def test_e1_keeps_the_through_pavement(self):
        rows = [rect(r) for r in self.rows['stairhead_e1']]
        west = rows[2]
        sidewalk = sh.LineString(edge.feature(141693320)['xz'])
        self.assertGreater(sidewalk.distance(west), .45)  # mapped centreline, 0.50 m
        # Sample across the pavement west of the wall at 0.5 m intervals.
        for z in np.arange(-362.5, -371, -.5):
            xs = np.arange(-40, -35, .02)
            y, kind = self.ground.height(xs, np.full(len(xs), z))
            free = (kind == 2) & ~sh.intersects(west, sh.points(np.column_stack([xs, np.full(len(xs), z)])))
            free &= xs < min(sh.get_coordinates(west.exterior)[:, 0])
            run = longest(free) * .02
            self.assertGreater(run, 1.5, z)

    def test_e2_keeps_the_through_pavement(self):
        walls = sh.union_all([rect(r) for r in self.rows['stairhead_e2']])
        walk = sh.LineString(edge.feature(141693320)['xz'][-3:])
        self.assertGreater(walk.distance(walls), 1.5)
        p = sh.get_coordinates(sh.segmentize(walk, .10))
        for dx, dz in ((0, 0), (-WALKER, 0), (WALKER, 0), (0, -WALKER), (0, WALKER)):
            _, kind = self.ground.height(p[:, 0]+dx, p[:, 1]+dz)
            self.assertTrue((kind == 2).all(), p[kind != 2][:3])

    def test_metro_posts_clear_both_mouths(self):
        # Existing fixtures.py metro() posts run along the stair axis.
        # Check the feet, not just the mapped point between them.
        rows = self.ground_rows()
        for key, node in [('stairhead_e1', 1119424644), ('stairhead_e2', 1119424623)]:
            walls = sh.union_all([rect(r) for r in self.rows[key]])
            pos = np.asarray(edge.feature(node)['xz'])
            nearby = np.linalg.norm(rows[:, :2]-pos, axis=1) < .4
            sign, = rows[nearby & np.isclose(rows[:, 2], .482)]
            self.assertGreater(rect(sign).distance(walls), 1.3, key)
            yaw = np.radians(sign[4])
            for side in (-1, 1):
                foot = sign[:2] + side*.424*np.array([np.cos(yaw), -np.sin(yaw)])
                self.assertEqual(self.ground.height([foot[0]], [foot[1]])[1][0], 2, key)

    def test_paired_rails_stay_in_the_side_walls(self):
        p = np.asarray(self.edge.metal.points)
        y, _ = self.ground.height(p[:, 0], p[:, 2])
        for key, ident in edge.STAIRHEADS.items():
            pts = np.asarray(edge.feature(ident)['xz'])
            near = sh.contains_xy(sh.Polygon(pts).buffer(.6), p[:, 0], p[:, 2])
            rails = p[near & (p[:, 1]-y > .04)]
            self.assertGreater(len(rails), 0)
            for i, j in ((0, 1), (3, 2)):
                wall = rect(self.rows[key][0 if i == 0 else 2])
                inside = sh.contains_xy(wall, rails[:, 0], rails[:, 2])
                r = rails[inside]
                along = (r[:, [0, 2]]-pts[i]) @ edge.unit(pts[j]-pts[i])
                self.assertGreater(len(r), 0)
                self.assertGreater(along.min(), .10)
                self.assertLess(along.max(), 2.1)
                self.assertGreater(r[along < .4, 1].min()-r[along > 1.8, 1].max(), .4)
                y0, _ = self.ground.height(r[:, 0], r[:, 2])
                self.assertGreater((r[:, 1]-y0).min(), .10)
                rails = rails[~inside]
            self.assertEqual(len(rails), 0, key)

    def test_tactile_tiles_on_paved_approaches(self):
        tiles, = [b for b in self.batches if b['texture'] == 'Smichov/TactilePaving']
        p = tiles['positions'].astype(float)
        y, kind = self.ground.height(p[:, 0], p[:, 2])
        self.assertTrue((kind == 2).all())
        np.testing.assert_allclose(p[:, 1]-y, .006, atol=.0001)
        uvs = tiles['uvs']
        t = triangles(tiles)
        area = sh.union_all(sh.polygons(t[:, :, [0, 2]]))
        self.assertEqual(len(sh.get_parts(area)), 2)
        for ident in edge.STAIRHEADS.values():
            pts = np.asarray(edge.feature(ident)['xz'])
            mouth = (pts[0]+pts[-1])/2
            axis = edge.unit((pts[1]+pts[2])/2-mouth)
            delta = p[:, [0, 2]]-mouth
            take = np.linalg.norm(delta, axis=1) < 2
            setback = -delta[take] @ axis
            np.testing.assert_allclose([setback.min(), setback.max()], [.72, 1.20], atol=.0001)
            np.testing.assert_allclose(np.ptp(uvs[take], axis=0), [1, 3], atol=.0001)
            self.assertAlmostEqual(area.intersection(sh.Point(mouth).buffer(2)).area, 3*.48**2, places=4)
            rows = self.ground_rows()
            near = np.linalg.norm(rows[:, :2]-mouth, axis=1) < rows[:, 2]+rows[:, 3]+2
            for row in rows[near]:
                self.assertGreater(area.distance(rect(row)), .10, row)

    def test_lift_gate_leaves_drive_and_pavement_open(self):
        row = rect(self.rows['lift_gate'][0])
        hits = self.ground.tree.query(row, predicate='intersects')
        kinds = {int(self.ground.kinds[i]) for i in hits if self.ground.shapes[i].intersection(row).area > 1e-5}
        self.assertEqual(kinds, {3}, 'Housing must stand on the verge, off the pavement and drive')
        report = self.edge.report['lift gate']
        self.assertGreater(report['drive_asphalt_left'] + report['drive_asphalt_right'], 4)

    def test_cycle_stands_clear_of_the_entrance(self):
        main = edge.feature(3808331000)['xz']
        for r in self.rows['bicycle_parking']:
            self.assertGreater(rect(r).distance(sh.Point(main)), 7)
            kinds = {int(k) for k in self.ground.height(*sh.get_coordinates(rect(r).exterior).T)[1]}
            self.assertEqual(kinds, {2})
        mapped = sh.Point(edge.feature(2499135997)['xz'])
        self.assertLess(mapped.distance(self.solid), 2)

    def test_pavers_avoid_domovy(self):
        low = []
        for batch in domovy.read_pack(domovy.PACK):
            t = triangles(batch)
            y, _ = self.ground.height(t[:, :, 0].ravel(), t[:, :, 2].ravel())
            keep = np.all(t[:, :, 1] - y.reshape(-1, 3) < .03, axis=1)
            low.extend(sh.polygons(t[keep][:, :, [0, 2]]))
        domovy_floor = sh.union_all([p for p in low if p.area > 1e-8])
        pavers = [b for b in self.batches if b['name'].endswith('pavers')][0]
        tiles = sh.union_all(sh.polygons(triangles(pavers)[:, :, [0, 2]]))
        self.assertGreater(tiles.area, 250)
        self.assertLess(tiles.intersection(domovy_floor).area, 1e-4)
        green = sh.Polygon(edge.feature(318903039)['xz'])
        self.assertLess(tiles.difference(green).area, 1e-4)


def longest(mask):
    best = run = 0
    for v in mask:
        run = run + 1 if v else 0
        best = max(best, run)
    return best


if __name__ == '__main__':
    unittest.main()
