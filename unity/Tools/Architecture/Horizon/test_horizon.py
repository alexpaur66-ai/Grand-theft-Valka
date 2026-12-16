"""Game seam, visual surface and source checks for the southern view."""
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import distance  # noqa: E402
from Horizon import south  # noqa: E402
from surfaces import layer  # noqa: E402


def triangles(mesh):
    return np.asarray(mesh['positions'])[np.asarray(mesh['indices']).reshape(-1, 3)]


def surface(mesh):
    return sh.union_all(sh.polygons(triangles(mesh)[:, :, [0, 2]]))


class JunctionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = distance.Clearance()
        cls.sites = distance.verified(state, check=True, linked=True)
        meshes, _ = distance.fringe(state.perimeter)
        original = triangles(meshes[2])
        cls.previous_area = cls.area(original)
        cls.scenery, cls.terrain, cls.layout = south.build(meshes[2], cls.sites)
        cls.road, cls.walk, cls.trail = cls.scenery[:3]
        cls.edge = state.perimeter[state.perimeter[:, 2] == south.EDGE]
        cls.grass = meshes[2]

    @staticmethod
    def area(tri):
        a, b, c = tri.transpose(1, 0, 2)
        return np.cross(b-a, c-a)[:, 1].sum() / 2

    def test_scenery_stays_past_the_boundary(self):
        distance.validate([self.grass, *self.scenery])
        self.assertAlmostEqual(self.area(self.terrain), self.previous_area, delta=.002)
        for mesh in [self.grass, *self.scenery]:
            self.assertLessEqual(np.asarray(mesh['positions'])[:, 2].max(), south.EDGE, mesh['name'])
        self.assertLessEqual(sum(np.size(m['indices'])//3 for m in self.scenery), 15000)

    def test_no_ridge_at_the_last_playable_row(self):
        # The asphalt and sidewalk share two kerb X coordinates at different
        # heights. Check both profiles against their own edge, in metres.
        edge = self.edge[(self.edge[:, 0] > 42.8) & (self.edge[:, 0] < 52.3)]
        self.assertGreaterEqual(len(edge), 7)
        for mesh, lo, hi in [(self.road, 44.44, 50.74), (self.walk, 43.06, 52.12)]:
            p = np.asarray(mesh['positions'])
            seam = p[np.isclose(p[:, 2], south.EDGE, rtol=0, atol=.0005)]
            self.assertAlmostEqual(float(seam[:, 0].min()), lo, delta=.01)
            self.assertAlmostEqual(float(seam[:, 0].max()), hi, delta=.01)
            for x, y, _ in edge:
                if x < lo-.01 or x > hi+.01:
                    continue
                close = seam[abs(seam[:, 0]-x) < .01]
                if not len(close):
                    self.assertIs(mesh, self.walk)
                    self.assertTrue(44.45 < x < 50.72)
                    continue
                heights = edge[abs(edge[:, 0]-x) < .01, 1]
                target = heights.min() if mesh is self.road else heights.max()
                self.assertLess(abs(close[:, 1]-target).min(), .005, (x, y))

    def test_mapped_roads_meet_and_keep_the_path(self):
        self.assertEqual([f for f in south.FEATURES if f['id'] == 35184408235286],
                         layer('terminal')['south'])
        road, trail = surface(self.road), surface(self.trail)
        self.assertEqual(road.geom_type, 'Polygon')
        self.assertAlmostEqual(road.intersection(trail).area, 0., places=6)
        self.assertTrue(road.contains(sh.Point(47.23, -2172.41)))
        path, = [sh.LineString(f['xz']) for f in south.FEATURES
                 if f['kind'] == 'path' and f['xz'][0] == [123.68, -2185.43]]
        self.assertAlmostEqual(path.length, 47.48, delta=.02)
        self.assertGreater(path.intersection(trail).length, 43)
        self.assertLess(path.intersection(road).length, 3)
        for segment in (self.layout.west, self.layout.east):
            self.assertLess(segment.difference(road).length, .001)
        for record, shape in self.sites:
            self.assertLess(road.intersection(shape).area, .01, record['id'])

    def test_bridge_cut_and_approach(self):
        track = self.layout.rail
        ground = south.Heights(self.terrain.astype('<f4').astype(float))
        along, across = np.meshgrid(np.linspace(-2.01, 2.01, 81), np.linspace(-3.15, 3.15, 159))
        forward = np.array([-track.road_normal[1], track.road_normal[0]])
        xz = (track.crossing + along[..., None]*forward + across[..., None]*track.road_normal)
        floor = ground.samples(xz[..., 0], xz[..., 1])
        self.assertGreaterEqual(south.railbridge.SOFFIT_Y - floor.max(), 4.20)
        inside = xz[abs(across) <= 2.65]
        self.assertTrue(sh.contains_xy(surface(self.road), *inside.T).all())

        # Both running rails must remain clear of the slope right to the
        # last sleeper. Sample the centre of each railhead at 10 cm steps.
        rail = south.railbridge.Track(track, ground.at)
        gauge = south.railbridge.GAUGE + south.railbridge.HEAD_WIDTH
        for side in (-.5, .5):
            samples = [track.track(s, side*gauge, rail.top(s)) for s in
                       track.cross_station + np.arange(-32.9, 33, .1)]
            x, head, z = np.array(samples).T
            self.assertGreater((head-ground.samples(x, z)).min(), .10)


if __name__ == '__main__':
    unittest.main()
