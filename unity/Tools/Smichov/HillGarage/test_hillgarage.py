"""Check the open hill garage against the generated resources. Run from this folder:

    python3 -m unittest test_hillgarage
"""
import csv
import json
import sys
import unittest
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from buildings import Batch, Wall  # noqa: E402
from geometry import RES  # noqa: E402
from HillGarage import approach, bay, garage  # noqa: E402
from HillGarage.ground import Ground, box_corners  # noqa: E402

GT_HALF_WIDTH, CROSS_ROOF = .915, 1.539


@lru_cache(maxsize=1)
def ground():
    return Ground(RES/'Ground.bytes')


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ground = ground()
        cls.site = garage.site()

    def test_shelter_tracks_the_inner_walls_and_opening(self):
        stored = (RES/'CoveredLighting.csv').read_text(encoding='utf-8')
        self.assertEqual(stored, garage.lighting_csv())
        row, = csv.DictReader(stored.splitlines())
        door = self.site['door']
        self.assertAlmostEqual(float(row['doorHead']), door['head'], places=5)
        self.assertAlmostEqual(float(row['floorY']), door['sill']+bay.FLOOR, places=5)
        self.assertAlmostEqual(float(row['ceiling']), garage.ceiling_row()[-1], places=5)
        self.assertGreater(float(row['frontHalfWidth']), float(row['doorHalfWidth']))

    def test_committed_site_is_current(self):
        stored = json.loads((HERE/'site.json').read_text(encoding='utf-8'))
        fresh = json.loads(json.dumps(dict(garage.site(), overhang=garage.ceiling_row())))
        self.assertEqual(stored, fresh)

    def test_one_road_facing_door_wide_and_tall_enough(self):
        door = self.site['door']
        self.assertEqual(self.site['house']['style'], 'garage')
        self.assertGreater(2*door['half_width'], 2*GT_HALF_WIDTH+.6)
        self.assertGreater(door['head']-door['sill'], CROSS_ROOF+.6)
        self.assertGreater(self.site['ceiling']['height'], door['head'])
        self.assertLess(self.site['ceiling']['height'], self.site['house']['eaves'])

    def test_baked_piers_replace_one_closed_wall_and_leave_the_opening(self):
        rows = self.ground.obstacles
        (front,) = self.site['collision']['remove']

        def count(row):
            return int(np.all(rows == np.asarray(row, '<f4'), axis=1).sum())

        self.assertEqual(count(front), 0)
        door = self.site['door']
        t, n = np.asarray(self.site['face']['tangent']), np.asarray(self.site['face']['outward'])
        c = np.asarray(door['centre'])
        clear = shapely.Polygon([c+t*u+n*d for u, d in ((-door['half_width']+.09, -1), (door['half_width']-.09, -1),
                                                       (door['half_width']-.09, 1), (-door['half_width']+.09, 1))])
        for row in self.site['collision']['add']:
            self.assertEqual(count(row), 1)
            self.assertFalse(clear.intersects(shapely.Polygon(garage_box(row))))
        # Together the piers cover the old wall except the opening.
        covered = shapely.union_all([shapely.Polygon(garage_box(r)) for r in self.site['collision']['add']])
        old = shapely.Polygon(garage_box(front))
        self.assertAlmostEqual(old.difference(covered).area, 2*door['half_width']*.18, delta=.02)

    def test_ceiling_region_covers_the_interior_only(self):
        row = garage.ceiling_row()
        region = shapely.Polygon(garage_box(row[:5]))
        outline = shapely.Polygon(self.site['outline'])
        self.assertTrue(outline.contains(region))
        self.assertGreater(region.area, .8*outline.area)
        with (RES/'Overhangs.csv').open(encoding='utf-8') as stream:
            self.assertEqual(list(csv.reader(stream)).count([f'{x:.6f}' for x in row]), 1)

    def test_granite_stops_at_piers_and_keeps_neighbour_uv_order(self):
        s = self.site
        c = np.asarray(s['door']['centre'])
        t, n = np.asarray(s['face']['tangent']), np.asarray(s['face']['outward'])
        # A line of kerbstones just behind the facade, with the two cut
        # segments meeting the side walls and two untouched stones outside.
        points = c + np.arange(-3, 4)[:, None]*t - .04*n
        edges = np.stack([points[:-1], points[1:]], axis=1)
        kept, indices = garage.open_kerb(edges.copy())
        np.testing.assert_array_equal(indices, [0, 1, 4, 5])
        np.testing.assert_array_equal(kept[[0, -1]], edges[[0, -1]])
        along = (kept-c) @ t
        self.assertTrue(np.all(np.abs(along) > s['door']['half_width']))
        self.assertTrue(np.all(np.abs(along[[1, 2], [1, 0]]) < 1.76))

    def test_ramp_and_standing_space_are_continuous_asphalt(self):
        s = self.site
        c = np.asarray(s['door']['centre'])
        t, n = np.asarray(s['face']['tangent']), np.asarray(s['face']['outward'])
        for u in np.linspace(-1.39, 1.39, 21):
            samples = [self.ground.sample(*(c+t*u+n*d)) for d in np.arange(-5.8, 1, .04)]
            self.assertEqual({kind for y, kind in samples}, {'asphalt'})
            self.assertLess(np.max(np.abs(np.diff([y for y, kind in samples]))), .002)
        # The opposite wall is close, but the neighbouring kerb still exists.
        self.assertEqual(self.ground.sample(*(c+n*6.25))[1], 'sidewalk')
        self.assertEqual(self.ground.sample(*(c+t*2-n*.35))[1], 'sidewalk')


def area(tri):
    return .5*float(np.linalg.norm(np.cross(tri[1]-tri[0], tri[2]-tri[0])))


def garage_box(row):
    return box_corners(*row[:5])


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = garage.site()
        cls.ground = ground()
        cls.meshes = bay.meshes(bay.build())

    def triangles(self):
        for m in self.meshes:
            p = np.asarray(m['positions'], float)
            yield m, p[np.asarray(m['indices']).reshape(-1, 3)]

    def test_deterministic(self):
        again = bay.meshes(bay.build())
        for a, b in zip(self.meshes, again, strict=True):
            for key in ('positions', 'normals', 'colors', 'uvs', 'indices'):
                np.testing.assert_array_equal(a[key], b[key])

    def test_existing_materials_only(self):
        self.assertEqual({m['texture'] for m in self.meshes}, {'Smichov/FacadeLime', 'Smichov/FacadeBays'})

    def test_lamp_samples_lit_glass_without_a_room(self):
        from PIL import Image

        pane = next(m for m in self.meshes if m['texture'] == 'Smichov/FacadeBays')
        lens = np.all(pane['colors'][:, :3] == (243, 229, 196), axis=1)
        self.assertEqual(lens.sum(), 4)
        points = pane['positions'][lens]
        self.assertAlmostEqual(np.ptp(points[:, 1]), .16, places=4)
        self.assertAlmostEqual(np.linalg.norm(points[0] - points[3]), .07, places=4)
        uv = pane['uvs'][lens]
        # Interior() warms glass in this band on every evening, independent
        # of the random occupancy assigned to apartment and office tiles.
        self.assertTrue(np.all((.5 < uv[:, 1]) & (uv[:, 1] < .75)))
        with Image.open(RES/'FacadeBays.png') as atlas:
            xy = np.floor(uv * (atlas.width, -atlas.height) + (0, atlas.height)).astype(int)
            patch = np.asarray(atlas.crop((*xy.min(0), *(xy.max(0) + 1))))
        self.assertTrue(np.all(patch[:, :, 3] == 38))  # glass mask
        self.assertGreater(patch[:, :, :3].mean(), 185)

    def test_winding_floor_up_ceiling_down_walls_into_the_room(self):
        s = self.site
        inner = shapely.Polygon(garage.inner_ring(np.asarray(s['outline']), bay.WALL))
        ceiling = s['ceiling']['height']
        counts = dict(floor=0, ceiling=0, room=0)
        for _, tri in self.triangles():
            normal = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
            normal /= np.linalg.norm(normal, axis=1)[:, None]
            centre = tri.mean(1)
            for c, nv, tri_ in zip(centre, normal, tri):
                inside = inner.buffer(-.01).contains(shapely.Point(c[0], c[2]))
                if abs(c[1]-ceiling) < 1e-4 and inside and area(tri_) > .2:
                    self.assertLess(nv[1], -.99); counts['ceiling'] += 1
                elif inside and c[1] < s['door']['sill']+.1 and abs(nv[1]) > .9:
                    self.assertGreater(nv[1], .99); counts['floor'] += 1
                elif (abs(nv[1]) < 1e-3 and area(tri_) > .02
                      and inner.exterior.distance(shapely.Point(c[0], c[2])) < 1e-3):
                    # An interior wall face: its normal points from the wall into the room.
                    probe = shapely.Point(c[0]+nv[0]*.05, c[2]+nv[2]*.05)
                    self.assertTrue(inner.contains(probe)); counts['room'] += 1
        self.assertGreater(counts['floor'], 20)
        self.assertGreater(counts['ceiling'], 0)
        self.assertGreater(counts['room'], 8)

    def test_room_bands_project_both_jambs(self):
        # Also cover the 180 mm prototype inset, where simply mirroring
        # around room.length pushed the last plaster panel backwards.
        s, door = self.site, self.site['door']
        outer = np.asarray(s['outline'])
        face = Wall(s['face']['a'], s['face']['b'], defaultdict(Batch))
        left, right = door['along']-door['half_width'], door['along']+door['half_width']
        for depth in (bay.WALL, .18):
            inner = garage.inner_ring(outer, depth)
            room = Wall(inner[0], inner[-1], face.batches)
            lo, hi = bay.project_jambs(face, room, left, right)
            self.assertTrue(0 < lo < hi < room.length)
            np.testing.assert_allclose(room.xz(lo), face.xz(right, -depth), rtol=0, atol=1e-8)
            np.testing.assert_allclose(room.xz(hi), face.xz(left, -depth), rtol=0, atol=1e-8)

    def test_opening_is_clear_through_both_walls(self):
        # Clip entire triangles, including a potential horizontal band or
        # shade whose vertices are all OUTSIDE the opening.
        s, door = self.site, self.site['door']
        t, n = np.asarray(s['face']['tangent']), np.asarray(s['face']['outward'])
        half = door['half_width']-.001
        lo = np.array([-half, -5.8, door['sill']+.13])
        hi = np.array([half, .20, door['head']-.043])
        reveals = [0, 0]
        for m, tri in self.triangles():
            rel = tri[:, :, [0, 2]]-door['centre']
            local = np.stack((rel @ t, rel @ n, tri[:, :, 1]), axis=-1)
            for i, sign in enumerate((-1, 1)):
                jamb = np.max(abs(local[:, :, 0]-sign*door['half_width']), axis=1) < .0002
                jamb &= np.ptp(local[:, :, 1], axis=1) > bay.WALL-.001
                points = tri[jamb]
                normals = np.cross(points[:, 1]-points[:, 0], points[:, 2]-points[:, 0])
                self.assertTrue(np.all(normals[:, [0, 2]] @ t * sign < 0))
                reveals[i] += len(points)
            nearby = np.all((local.max(axis=1) > lo) & (local.min(axis=1) < hi), axis=1)
            for triangle in local[nearby]:
                points = list(triangle)
                for axis in range(3):
                    for bound, sense in ((lo[axis], 1), (hi[axis], -1)):
                        part = []
                        for a, b in zip(points, points[1:]+points[:1]):
                            da, db = (a[axis]-bound)*sense, (b[axis]-bound)*sense
                            if da >= 0:
                                part.append(a)
                            if (da >= 0) != (db >= 0):
                                part.append(a+(b-a)*da/(da-db))
                        points = part
                self.assertFalse(points, f"{m['name']} blocks opening: {triangle}")
        self.assertEqual(reveals, [2, 2])

    def test_floor_follows_the_baked_ground(self):
        g = self.ground
        # Direct check on the floor builder output.
        batches = defaultdict(Batch)
        s = self.site
        face = Wall(np.asarray(s['face']['a']), np.asarray(s['face']['b']), batches)
        bay.floor(batches, garage.inner_ring(np.asarray(s['outline']), bay.WALL), face)
        pts = np.asarray(batches['FacadeLime'].points)
        heights = np.array([g.sample(x, z)[0] for x, _, z in pts])
        np.testing.assert_allclose(pts[:, 1], heights+bay.FLOOR, rtol=0, atol=.001)


class Approach(unittest.TestCase):
    def test_committed_ranking_is_current(self):
        rows, text = approach.ranking(approach.survey(ground()))
        self.assertEqual(text, (HERE/'approach.csv').read_text(encoding='utf-8'))
        self.assertEqual(len(rows), 33)

    def test_chosen_garage_ranks_first(self):
        with (HERE/'approach.csv').open(encoding='utf-8') as f:
            first = next(csv.DictReader(f))
        self.assertEqual(first['id'], garage.TARGET)
        self.assertEqual(first['blocked'], '0')


if __name__ == '__main__':
    unittest.main()
