"""Offline checks for the hill garage study. Run from this folder:

    python3 -m unittest test_hillgarage
"""
import csv
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import shapely

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.append(str(HERE))

import approach  # noqa: E402
import bay  # noqa: E402
import garage  # noqa: E402
from ground import Ground  # noqa: E402

GT_HALF_WIDTH, GT_ROOF = .915, 1.334


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ground = Ground()
        cls.site = garage.site()

    def test_committed_site_is_current(self):
        stored = json.loads((HERE/'site.json').read_text(encoding='utf-8'))
        fresh = json.loads(json.dumps(dict(garage.site(), overhang=garage.ceiling_row())))
        self.assertEqual(stored, fresh)

    def test_one_road_facing_door_wide_and_tall_enough(self):
        door = self.site['door']
        self.assertEqual(self.site['house']['style'], 'garage')
        self.assertGreater(2*door['half_width'], 2*GT_HALF_WIDTH+.6)
        self.assertGreater(door['head']-door['sill'], GT_ROOF+.6)
        self.assertGreater(self.site['ceiling']['height'], door['head'])
        self.assertLess(self.site['ceiling']['height'], self.site['house']['eaves'])

    def test_front_wall_row_is_in_the_bake_once_and_piers_leave_the_opening(self):
        rows = self.ground.obstacles
        (front,) = self.site['collision']['remove']
        hits = np.all(np.abs(rows-np.asarray(front, '<f4').astype(float)) < 1e-3, axis=1)
        self.assertEqual(int(hits.sum()), 1)
        door = self.site['door']
        t, n = np.asarray(self.site['face']['tangent']), np.asarray(self.site['face']['outward'])
        c = np.asarray(door['centre'])
        clear = shapely.Polygon([c+t*u+n*d for u, d in ((-door['half_width']+.09, -1), (door['half_width']-.09, -1),
                                                       (door['half_width']-.09, 1), (-door['half_width']+.09, 1))])
        for row in self.site['collision']['add']:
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


def area(tri):
    return .5*float(np.linalg.norm(np.cross(tri[1]-tri[0], tri[2]-tri[0])))


def garage_box(row):
    from ground import box_corners
    return box_corners(*row[:5])


class Geometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = garage.site()
        cls.ground = Ground()
        cls.meshes = bay.meshes(bay.build(cls.site, cls.ground))

    def triangles(self):
        for m in self.meshes:
            p = np.asarray(m['positions'], float)
            yield m, p[np.asarray(m['indices']).reshape(-1, 3)]

    def test_deterministic(self):
        again = bay.meshes(bay.build(self.site))
        for a, b in zip(self.meshes, again, strict=True):
            for key in ('positions', 'normals', 'colors', 'uvs', 'indices'):
                np.testing.assert_array_equal(a[key], b[key])

    def test_existing_materials_only(self):
        self.assertEqual({m['texture'] for m in self.meshes}, {'Smichov/FacadeLime', 'Smichov/FacadeBays'})

    def test_winding_floor_up_ceiling_down_walls_into_the_room(self):
        s = self.site
        t, n = np.asarray(s['face']['tangent']), np.asarray(s['face']['outward'])
        a = np.asarray(s['face']['a'])
        inner = shapely.Polygon(bay.inner_ring(np.asarray(s['outline']), bay.WALL))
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

    def test_nothing_in_the_gt_envelope_through_the_opening(self):
        s = self.site
        door = s['door']
        t, n = np.asarray(s['face']['tangent']), np.asarray(s['face']['outward'])
        c = np.asarray(door['centre'])
        half = door['half_width']-.03
        low, high = door['sill']+.03, door['sill']+GT_ROOF+.3
        for m, tri in self.triangles():
            pts = tri.reshape(-1, 3)
            rel = pts[:, [0, 2]]-c
            u, d, y = rel @ t, rel @ n, pts[:, 1]
            # Every vertex either outside the opening's width, on the floor or above the roof band.
            floor = np.array([self.ground.sample(x, z)[0]+bay.FLOOR+1e-4 for x, _, z in pts])
            bad = ((np.abs(u) < half) & (d > -(s['house']['depth']-.2)) & (d < .4) & (y > np.maximum(low, floor))
                   & (y < high))
            self.assertFalse(bad.any(), f'{m["name"]}: {int(bad.sum())} vertices in the GT envelope')

    def test_floor_follows_the_baked_ground(self):
        g = self.ground
        # Direct check on the floor builder output.
        from collections import defaultdict
        from buildings import Batch, Wall
        batches = defaultdict(Batch)
        s = self.site
        face = Wall(np.asarray(s['face']['a']), np.asarray(s['face']['b']), batches)
        bay.floor(batches, g, bay.inner_ring(np.asarray(s['outline']), bay.WALL), s['door'], face)
        pts = np.asarray(batches['FacadeLime'].points)
        heights = np.array([g.sample(x, z)[0] for x, _, z in pts])
        np.testing.assert_allclose(pts[:, 1], heights+bay.FLOOR, atol=1e-6)


class Approach(unittest.TestCase):
    def test_committed_ranking_is_current(self):
        with redirect_stdout(io.StringIO()):
            rows = approach.survey()
        path = HERE/'approach.check.csv'
        try:
            approach.write(rows, path)
            self.assertEqual(path.read_text(encoding='utf-8'), (HERE/'approach.csv').read_text(encoding='utf-8'))
        finally:
            path.unlink(missing_ok=True)

    def test_chosen_garage_ranks_first(self):
        first = next(csv.DictReader((HERE/'approach.csv').open(encoding='utf-8')))
        self.assertEqual(first['id'], garage.TARGET)
        self.assertEqual(first['blocked'], '0')


if __name__ == '__main__':
    unittest.main()
