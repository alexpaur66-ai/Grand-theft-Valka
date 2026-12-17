"""Check the installed connector, separately from the historic gap survey."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from DriveLinks import corridor, link, planting  # noqa: E402
from HillGarage.ground import Ground  # noqa: E402
from Konvarce.layer import read_pack  # noqa: E402
import foliage  # noqa: E402
import grading  # noqa: E402


class Production(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = g = grading.read_ground()
        cls.ground = Ground()
        cls.line = corridor.centre()
        cls.walls = sh.STRtree([link.obstacle_polygon(o) for o in cls.ground.obstacles])
        ids = g.tree.query(cls.line.buffer(10), predicate='intersects')
        cls.road, cls.walk = [sh.union_all(g.tree.geometries[ids[g.kind[ids] == k]]) for k in (0, 2)]

    def test_single_terrain_layer(self):
        """No holes, double faces or unjoined subdivisions across the bank."""
        g = self.g
        region = sh.box(-205, -1385, -6.1, -1225)
        ids = g.tree.query(region, predicate='intersects')
        faces = sh.intersection(g.tree.geometries[ids], region)
        cover = sh.union_all(faces)
        self.assertAlmostEqual(cover.area, region.area, places=6)
        self.assertAlmostEqual(sh.area(faces).sum(), cover.area, places=6)
        p, q = g.faces, np.roll(g.faces, -1, axis=1)
        keys = np.minimum(p, q)*len(g.vertices) + np.maximum(p, q)
        inside = sh.contains_xy(region, *g.vertices[p.ravel()].T)
        _, inverse, counts = np.unique(keys.ravel(), return_inverse=True, return_counts=True)
        self.assertTrue(np.all(counts[inverse[inside]] == 2))

    def test_loaded_carriageway_and_right_footway(self):
        # Test the float32 game surfaces against the complete box table,
        # including the original distant facades and both masonry runs.
        for surface, limit in ((self.road, .40), (self.walk, .15)):
            box = self.walls.geometries[self.walls.nearest(surface)]
            self.assertGreater(surface.distance(box), limit)
        self.assertTrue(self.road.covers(self.line.buffer(2.10, cap_style='flat')))
        # The opposite kerb narrows beside two foundations. The continuous
        # inner route must allow a metre-wide passage even around the apron.
        passage = sh.get_parts(self.walk.buffer(-.50))
        first = sh.Point(-8.43, -1354.11)
        last = sh.Point(-16.31, -1260.92)
        self.assertTrue(any(p.contains(first) and p.contains(last) for p in passage))

    def test_lidar_fit_and_both_wheelbases(self):
        path = np.loadtxt(link.HERE / 'link-path.csv', delimiter=',', skiprows=1)
        s = np.linspace(0., self.line.length, int(np.ceil(self.line.length * 4)) + 1)

        def points(stations):
            return sh.get_coordinates(sh.line_interpolate_point(self.line, stations.clip(0, self.line.length)))

        c = points(s)
        for axle, track in ((grading.AXLE, grading.HALF_TRACK), (1.18584, .712785)):
            fwd = points(s+axle) - points(s-axle)
            fwd /= np.linalg.norm(fwd, axis=1)[:, None]
            right = fwd[:, ::-1] * [1., -1.]
            for shift in (-1.25, 0., 1.25):
                probes = np.stack([c + right*(shift + u) + fwd*v for v, u in
                                   ((axle, -track), (axle, track), (-axle, -track), (-axle, track), (0, 0))])
                face, weights = grading.locate(self.g, probes)
                self.assertTrue(np.all(self.g.kind[face] == 0), (axle, shift))
                fl, fr, rl, rr, y = (weights * self.g.built[face]).sum(axis=1).reshape(5, -1)
                self.assertLess(np.max(abs(fl-rl+fr-rr))/(4*axle), .12)
                self.assertLess(np.max(abs(fr-fl+rr-rl))/(4*track), .06)
                self.assertLess(np.max(abs(fl+rr-fr-rl))*.25, .025)
                if not shift:
                    error = y - np.interp(s, path[:, 0], path[:, 3])
                    self.assertLess(np.max(abs(error)), .05)
                    self.assertLess(np.mean(error**2)**.5, .01)

    def test_planted_bank(self):
        """Inspect whole branch and leaf footprints, including downhill tips."""
        ground = self.ground
        plants = list(planting.plants(ground))
        self.assertEqual((len(plants), sum(bool(p.radius) for p in plants)), (115, 43))
        paving = sh.STRtree(sh.polygons(ground.t[ground.kind != 3][:, :, [0, 2]]))
        sites = json.loads((link.SMICHOV.parent/'Architecture/distance-sites.json').read_text(encoding='utf-8'))
        houses = sh.STRtree([sh.Polygon(np.reshape(p['outline'], (-1, 2))) for p in sites])
        for p in plants:
            self.assertLessEqual(p.radius, .025)
            wood, leaf = foliage.Mesh(0, 'LeafBark'), foliage.Mesh(0, 'LeafCanopy')
            foliage.Tree(p, wood, leaf)
            xyz = np.asarray(wood.positions + leaf.positions, '<f4')
            hull = sh.multipoints(xyz[:, [0, 2]]).convex_hull
            for tree, distance in ((self.walls, 1.4), (paving, 3.5), (houses, 2.6)):
                self.assertGreater(hull.distance(tree.geometries[tree.nearest(hull)]), distance)
            # At least one actual stem or spray base must be buried.
            base = np.array(wood.positions or leaf.positions)
            self.assertTrue(any(y < ground.sample(x, z)[0] - .04 for x, y, z in base if y < p.y))
        actual = {m['name']: m for m in read_pack(link.RES / 'Street.bytes')}
        for mesh in planting.meshes(ground):
            packed = actual[mesh['name']]
            for attr in ('texture', 'mode', 'doubleSided'):
                self.assertEqual(packed[attr], mesh[attr])
            for attr in ('positions', 'normals', 'uvs', 'indices', 'colors'):
                np.testing.assert_array_equal(np.asarray(mesh[attr], packed[attr].dtype), packed[attr])
