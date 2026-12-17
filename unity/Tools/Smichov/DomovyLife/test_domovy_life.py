"""Tests for the Ženské domovy on-foot survey and recycling layer (251–253).

    python3 -I -m unittest discover -s unity/Tools/Smichov/DomovyLife -v
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'SouthCourt'))
import domovy_life as life  # noqa: E402
from domovy_life import RES, domovy  # noqa: E402
from geometry import write_pack  # noqa: E402
import court  # noqa: E402


def box_polygon(row):
    x, z, hw, hl, yaw = row
    a = np.radians(yaw)
    axis = np.array([np.sin(a), np.cos(a)])
    across = np.array([axis[1], -axis[0]])
    c = np.array([x, z])
    return sh.Polygon([c + s*hl*axis + t*hw*across for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


class DomovyLifeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ground = domovy.Ground()
        cls.batches, cls.rows, cls.pad, cls.report = life.build(cls.ground)
        cls.survey = json.loads(life.SURVEY.read_text(encoding='utf-8'))
        cls.committed = json.loads(life.ROWS.read_text(encoding='utf-8'))['recycling']

    def test_outputs_current_and_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / 'a.bytes', Path(d) / 'b.bytes'
            write_pack(a, self.batches)
            write_pack(b, life.build(self.ground)[0])
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(a.read_bytes(), life.PACK.read_bytes(), 'Run domovy_life.py')
        self.assertEqual(self.rows, self.committed, 'Run domovy_life.py')

    def test_pack_decodes_with_unity_winding(self):
        packed = domovy.read_pack(life.PACK)
        self.assertEqual([b['name'] for b in packed],
                         ['DomovyLife · recycling pad', 'DomovyLife · recycling containers'])
        for batch in packed:
            t = batch['positions'][batch['indices']].astype(float)
            cross = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
            normal = batch['normals'][batch['indices']].sum(1)
            self.assertTrue((np.einsum('ij,ij->i', cross, normal) > 0).all(), batch['name'])
            if batch['texture']:
                self.assertTrue((RES / (batch['texture'].split('/')[1] + '.png')).is_file())

    def test_budget(self):
        self.assertLessEqual(self.report['triangles'], 1500)
        self.assertEqual(self.report['batches'], 2)

    def test_largest_dead_patch_and_viewpoints(self):
        largest = self.survey['patches'][0]
        self.assertEqual(largest, max(self.survey['patches'], key=lambda p: p['area_m2']))
        point = sh.Point(life.node('recycling')['xz'])
        box = sh.box(*largest['min'], *largest['max'])
        self.assertTrue(box.buffer(.5).contains(point), 'the mapped recycling point lies in the largest patch')
        views = self.survey['viewpoints']
        self.assertEqual(len(views), 2)
        gap = abs((views[0]['bearing'] - views[1]['bearing'] + 180) % 360 - 180)
        self.assertGreaterEqual(gap, 60)
        walls = life.buildings_near(sh.box(*largest['min'], *largest['max']).buffer(40).bounds)
        for v in views:
            self.assertGreaterEqual(v['distance'], life.VIEW_MIN)
            _, kind = self.ground.height([v['x']], [v['z']])
            self.assertIn(int(kind[0]), (1, 2), 'viewpoints stand on paving')
            sight = sh.LineString([(v['x'], v['z']), tuple(point.coords[0])])
            self.assertFalse(sight.intersects(walls), 'each viewpoint sees the new group')
        self.assertGreater(self.survey['revived_in_largest'], 0)

    def test_sources_support_the_layer(self):
        tags = life.node('recycling')['tags']
        self.assertEqual(tags['amenity'], 'recycling')
        self.assertEqual(tags['recycling_type'], 'container')
        self.assertEqual(tags['location'], 'overground')
        for key, label in (('recycling:paper', 'paper'), ('recycling:plastic', 'plastic'),
                           ('recycling:glass', 'glass'), ('recycling:cans', 'cans and cartons'),
                           ('recycling:beverage_cartons', 'cans and cartons')):
            self.assertEqual(tags[key], 'yes')
            self.assertIn(label, self.report['containers'])

    def test_rows_tight_and_separate(self):
        bins = self.batches[1]['positions'][self.batches[1]['indices']].astype(float).reshape(-1, 3)
        boxes = [box_polygon(r) for r in self.rows]
        union = sh.union_all(boxes)
        self.assertTrue(union.buffer(1e-3).contains(sh.MultiPoint(bins[:, [0, 2]])))
        for a, b in zip(boxes, boxes[1:]):
            self.assertFalse(a.intersects(b), 'a walker-wide gap is not required, but boxes must not merge')
            self.assertGreater(a.distance(b), .1)

    def test_ground_fit(self):
        pad = self.batches[0]['positions'].astype(float)
        y, kind = self.ground.height(pad[:, 0], pad[:, 2])
        lift = pad[:, 1] - y
        self.assertTrue(((lift > .003) & (lift < .007)).all(), (lift.min(), lift.max()))
        bins = self.batches[1]['positions'].astype(float)
        y, _ = self.ground.height(bins[:, 0], bins[:, 2])
        self.assertLessEqual((bins[:, 1] - y).min(), .0, 'feet start at or below the paving')
        self.assertLess((bins[:, 1] - y).max(), 1.6)

    def test_pavement_and_road_stay_clear(self):
        """Containers sit on the verge; the existing pavement east of them keeps its full width."""
        for r in self.rows:
            poly = box_polygon(r)
            x0, z0, x1, z1 = poly.bounds
            xs, zs = np.meshgrid(np.arange(x0, x1, .1), np.arange(z0, z1, .1))
            inside = sh.contains_xy(poly, xs.ravel(), zs.ravel())
            _, kind = self.ground.height(xs.ravel()[inside], zs.ravel()[inside])
            self.assertTrue(np.isin(kind, (3,)).all(), 'containers stand on the grass verge, not on paths or road')
            # walk east from the box front across the pavement to the road
            z = r[1]
            x = x1
            xs = np.arange(x, x + 6, .05)
            _, k = self.ground.height(xs, np.full(len(xs), z))
            paved = xs[k == 2]
            road = xs[k == 0]
            self.assertTrue(len(road))
            width = ((paved > x) & (paved < road.min())).sum() * .05
            self.assertGreaterEqual(width, life.MIN_PATH - .15, 'baked pavement here is about 1.4 m; none of it is taken')

    def test_walkers_trees_and_obstacles_clear(self):
        boxes = sh.union_all([box_polygon(r) for r in self.rows])
        for a, b in life.promenade_segments():
            self.assertGreater(sh.LineString([a, b]).distance(boxes), life.WALKER)
        trunks = json.loads((life.DATA / 'foliage-collisions.json').read_text(encoding='utf-8'))
        for t in trunks:
            if abs(t[0] - self.rows[0][0]) < 30 and abs(t[1] - self.rows[0][1]) < 30:
                self.assertGreater(box_polygon(t).distance(boxes), .5)
        for row in court.read_obstacles():
            if abs(row[0] - self.rows[0][0]) < 30 and abs(row[1] - self.rows[0][1]) < 30:
                self.assertGreater(box_polygon(row).distance(boxes), .5)
        edge = json.loads((HERE.parent / 'DomovyEdge' / 'proposed-collisions.json').read_text(encoding='utf-8'))
        for key, rows in edge.items():
            if not isinstance(rows, list):
                continue
            for row in rows:
                self.assertGreater(box_polygon(row).distance(boxes), 3.0)

    def test_pad_touches_pavement(self):
        x0, z0, x1, z1 = self.pad.bounds
        _, k = self.ground.height([x1 - .02], [(z0 + z1)/2])
        self.assertEqual(int(k[0]), 2, 'the pad meets the pavement so the group is reachable on paving')


if __name__ == '__main__':
    unittest.main()
