"""Checks for the Smichov/Domovy layer.

    python3 -m unittest discover -s unity/Tools/Smichov/Domovy -v
"""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import domovy  # noqa: E402
from geometry import RES, write_pack  # noqa: E402


def triangles(batch):
    return batch['positions'][batch['indices'].reshape(-1, 3)].astype(float)


class DomovyLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches, cls.layer = domovy.generate()
        cls.body = sh.Polygon([f.a for f in cls.layer.body])
        cls.upper = sh.Polygon([f.a for f in cls.layer.upper])
        cls.facade = [b for b in cls.batches if b['texture'] in ('Smichov/FacadeLime', 'Smichov/FacadeBays')]
        cls.flat = [b for b in cls.batches if b not in cls.facade]

    def test_committed_pack_is_current_and_deterministic(self):
        again, _ = domovy.generate()
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / 'a.bytes', Path(directory) / 'b.bytes'
            write_pack(a, self.batches)
            write_pack(b, again)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(a.read_bytes(), domovy.PACK.read_bytes(), 'Run domovy.py')

    def test_pack_decodes_with_unity_winding(self):
        packed = domovy.read_pack(domovy.PACK)
        self.assertEqual([b['name'] for b in packed], [b['name'] for b in self.batches])
        for batch in packed:
            t = batch['positions'][batch['indices']].astype(float)
            cross = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
            normal = batch['normals'][batch['indices']].sum(1)
            self.assertTrue((np.einsum('ij,ij->i', cross, normal) > 0).all(), batch['name'])
            self.assertGreater(np.linalg.norm(cross, axis=1).min(), 1e-7)
            if batch['texture']:
                self.assertTrue(any((RES.parent / (batch['texture'] + ext)).is_file()
                                    for ext in ('.png', '.jpg')), batch['texture'])

    def test_budget(self):
        count = sum(b['indices'].size // 3 for b in self.batches)
        self.assertLessEqual(len(self.batches), 5)
        self.assertLess(count, 40000)
        for batch in self.batches:
            self.assertLess(len(batch['positions']), 65535, batch['name'])
        print(f'\n{len(self.batches)} batches, {count:,} triangles')

    def test_sources_match_the_mapped_shell(self):
        data = domovy.sources()
        way, = [w for w in data['ways'] if w['role'] == 'complex']
        self.assertEqual(way['tags']['name'], 'Ženské domovy')
        osm = sh.Polygon(way['xz'])
        self.assertLess(sh.hausdorff_distance(osm.exterior, self.body.exterior), .5)
        part, = [w for w in data['ways'] if w['role'] == 'upper storey']
        self.assertLess(sh.hausdorff_distance(sh.Polygon(part['xz']).exterior, self.upper.exterior), .5)
        self.assertEqual(len(data['shared_conscription_streets']), 4)

    def test_facade_hugs_existing_walls(self):
        """No floating trim: façade vertices lie on the mapped walls or close in front."""
        ground = self.layer.ground
        for batch in self.facade:
            p = batch['positions'].astype(float)
            pts = sh.points(p[:, 0], p[:, 2])
            edge = sh.distance(pts, self.body.exterior)
            inside = sh.contains_xy(self.body, p[:, 0], p[:, 2])
            lift = p[:, 1] - ground.height(p[:, 0], p[:, 2])[0]
            low = p[:, 1] < 25.9
            # Below the main roof: on the wall, at most HUG in front of it, or a
            # canopy with headroom. Never inside the building.
            self.assertTrue((~inside | (edge < .002))[low].all(), batch['name'])
            self.assertTrue(((edge <= domovy.HUG + 1e-3) | (lift >= domovy.HEADROOM))[low].all())
            self.assertLessEqual(edge[low].max(), 1.35 + 1e-3)
            # Above it: on the set-back storey that OSM maps with seven levels.
            upper = sh.distance(pts, self.upper.exterior)
            self.assertTrue(((upper <= .1) | (edge <= domovy.HUG))[~low].all(), batch['name'])

    def test_elements_stay_within_drawn_wall_heights(self):
        walls = self.layer.walls
        for name, faces, extent in (('body', self.layer.body, walls),
                                    ('upper', self.layer.upper, self.layer.upper_walls)):
            for face in faces:
                if face.index not in extent:
                    continue
                low, high = extent[face.index]
                for batch in self.facade:
                    p = batch['positions'].astype(float)
                    u, d = face.local(p[:, 0], p[:, 2])
                    on = (u > .01) & (u < face.length-.01) & (d > -.001) & (d < .02)
                    if name == 'upper':
                        on &= p[:, 1] > 25.6
                    else:
                        on &= p[:, 1] < 25.6
                    if on.any():
                        self.assertGreaterEqual(p[on, 1].min(), low - 1e-3, (name, face.index))
                        self.assertLessEqual(p[on, 1].max(), high + 1e-3, (name, face.index))

    def test_ground_fit(self):
        ground = self.layer.ground
        for batch in self.flat:
            p = batch['positions'].astype(float)
            y, kind = ground.height(p[:, 0], p[:, 2])
            lift = p[:, 1] - y
            self.assertTrue(np.isin(kind, (0, 1, 2)).all(), batch['name'])
            self.assertGreater(lift.min(), .004, batch['name'])
            self.assertLess(lift.max(), .012, batch['name'])
        # Surrounds and corner strips start below the paving, not above it.
        for face, u, base in self.footings():
            y, _ = ground.height(*face.xz(u, .3).reshape(2, 1))
            self.assertLessEqual(base, y[0] + 1e-3, (face.index, u))

    def footings(self):
        out = []
        for batch in self.facade:
            if batch['texture'] != 'Smichov/FacadeLime':
                continue
            t = triangles(batch)
            for face in self.layer.body:
                u, d = face.local(t[:, :, 0].ravel(), t[:, :, 2].ravel())
                u, d = u.reshape(-1, 3), d.reshape(-1, 3)
                y = t[:, :, 1]
                along = (u.min(1) > -.01) & (u.max(1) < face.length+.01) & (d.min(1) > -.001) & (d.max(1) < .2)
                floor = along & (np.ptp(y, 1) < 1e-4) & (y[:, 0] < 6.9) & (np.ptp(d, 1) > .05)
                for i in np.flatnonzero(floor):
                    out.append((face, float(u[i].mean()), float(y[i, 0])))
        self.assertTrue(out)
        return out

    def test_accessible_space_stays_clear(self):
        """Nothing solid enters the pavement below head height, walkers keep their routes."""
        ground = self.layer.ground
        for batch in self.facade:
            p = batch['positions'].astype(float)
            out = sh.distance(sh.points(p[:, 0], p[:, 2]), self.body)
            y, _ = ground.height(p[:, 0], p[:, 2])
            self.assertTrue(((out <= domovy.HUG + 1e-3) | (p[:, 1] - y >= domovy.HEADROOM)).all())
        reach = self.body.buffer(domovy.HUG)
        path = RES.parent / 'Crowd/Promenades.csv'
        with path.open(encoding='utf-8') as f:
            rows = [r for r in csv.DictReader(f)]
        walks = [sh.LineString([(float(r['x0']), float(r['z0'])), (float(r['x1']), float(r['z1']))])
                 if (r['x0'], r['z0']) != (r['x1'], r['z1']) else sh.Point(float(r['x0']), float(r['z0']))
                 for r in rows]
        near = [w for w in walks if w.distance(self.body) < 30]
        self.assertGreaterEqual(len(near), 6)
        for walk in near:
            self.assertGreater(walk.distance(reach), .5, walk.wkt)

    def test_mapped_entrance_and_barriers(self):
        report = self.layer.report
        self.assertEqual(report['main entrance']['face'], 10)
        self.assertEqual(report['bollard caps'], 2)
        self.assertEqual(sorted(report['side elevations']), [0, 6, 16, 18])
        # Retaining walls and the lift gate partly sit on baked pavement or a
        # drive. They are reported, not modelled, until a collision plan exists.
        for wall in domovy.feature('retaining wall'):
            _, kind = self.layer.ground.height(*np.array(wall['xz']).T)
            self.assertTrue((kind == 2).any())


    def test_visibility_table_is_current(self):
        import visibility
        self.assertEqual(visibility.text(visibility.survey()),
                         visibility.OUT.read_text(encoding='utf-8'), 'Run visibility.py')


if __name__ == '__main__':
    unittest.main()
