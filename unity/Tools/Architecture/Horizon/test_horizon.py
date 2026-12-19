"""Game seam, visual surface and source checks for the southern view."""
import json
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
        cls.bank = distance.Ground(state.terrain)
        survey = Path(__file__).resolve().parents[2] / 'Smichov/SouthGardens/osm-extract.json'
        cls.buildings = {way['id']: way for way in json.loads(survey.read_text(encoding='utf-8'))['ways']
                         if 'building' in way['tags']}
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

    def bank_frontage(self, way, kind):
        source = self.buildings[way]
        self.assertEqual(source['tags']['building'], kind)
        record, site = next((r, s) for r, s in self.sites if int(r['id'].split('-')[0]) == way + 2**45)
        outline = sh.Polygon(source['xz'])
        self.assertGreater(site.intersection(outline).area / site.union(outline).area, .84)
        district = distance.District(self.sites, self.bank)
        district.house(record, site)
        mesh = district.batch(False, site.centroid).finish()
        distance.validate([mesh])
        return site, mesh

    @staticmethod
    def panels(mesh, region):
        start, end = distance.REGIONS[region]
        v = (1-mesh['uvs'][:, 1])*distance.SIZE
        indices = np.flatnonzero((v > start) & (v < end))
        return mesh['positions'][indices].reshape(-1, 4, 3)

    def test_measured_house_has_window_rows_and_no_garage(self):
        # Na Konvářce 2/1732: OSM maps one level, but the measured eave and the
        # house survey show several storeys above the falling garden.
        site, mesh = self.bank_frontage(50215353, 'house')
        self.assertEqual(self.buildings[50215353]['tags']['building:levels'], '1')
        self.assertEqual(len(self.panels(mesh, 'garage')), 0)
        self.assertEqual(len(self.panels(mesh, 'entry')), 4)
        upper = self.panels(mesh, 'flats')
        self.assertEqual(len(upper), 4)
        # One panel per wall carries the upper rows: two storeys or more.
        self.assertTrue((np.ptp(upper[:, :, 1], axis=1) > 5.5).all())
        _, high, grade, _ = self.bank.profile(site)
        top, eave = distance.measured_tops()[distance.BANK_HOUSE]
        # The gable ends reach the measured top above the measured eave.
        self.assertAlmostEqual(mesh['positions'][:, 1].max(), max(grade+eave, high+2.36)+top-eave, places=3)

    def test_closed_garage_only_faces_the_road(self):
        site, mesh = self.bank_frontage(50215343, 'garage')
        doors = self.panels(mesh, 'garage')
        self.assertEqual(len(doors), 2)
        self.assertEqual(len(self.panels(mesh, 'flats')), 0)
        _, high, _, _ = self.bank.profile(site)
        self.assertAlmostEqual(mesh['positions'][:, 1].max()-high, 3.19, places=3)
        a, b = doors[0, 0, [0, 2]], doors[1, 3, [0, 2]]
        self.assertAlmostEqual(np.linalg.norm(b-a), 5.70, places=2)
        self.assertLess((b-a)[1], -5)
        for panel in doors:
            row = panel[1, 1] - panel[0, 1]
            self.assertTrue(2.2 < row*205/240 < 2.4)
            # Compare the first visible texel with the actual bank under each jamb.
            threshold = panel[0, 1] + row*9/240
            for x, _, z in panel[[0, 3]]:
                patch = sh.box(x-.001, z-.001, x+.001, z+.001)
                level = self.bank.profile(patch)[2]
                self.assertTrue(.02 < threshold-level < .14)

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
