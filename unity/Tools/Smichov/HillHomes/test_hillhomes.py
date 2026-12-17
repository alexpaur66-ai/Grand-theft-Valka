"""Checks for the Na Konvářce HillHomes layer (tasks 206-208)."""
import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import LineString

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hillhomes as H  # noqa: E402


class FlatWorld:
    """A level plot 0.5 m below a door sill, one fence across the walk."""

    def __init__(self, fence=True, level=0.0):
        self.level = level
        self.boxes = np.zeros((0, 5))
        self.box_tree = sh.STRtree([])
        self.footprints = [sh.box(-5, -6, 5, 0)]
        self.foot_tree = sh.STRtree(self.footprints)
        rows = [[0.0, 4.0, 2.0, .05, 0.0]] if fence else []
        self.dress = [('garden-collisions.json', r) for r in rows]
        self.dress_polys = list(H.box_polygons(np.array(rows, float))) if rows else []
        self.dress_tree = sh.STRtree(self.dress_polys)
        self.road = LineString(((-30, 8), (30, 8)))

    def support(self, x, z):
        return self.level

    def terrain_at(self, xs, zs):
        return np.full(len(np.atleast_1d(xs)), self.level)


DOOR = {'_door': {'x': 0.0, 'z': 0.0, 'nx': 0.0, 'nz': 1.0, 'sill': .5, 'width': 1.6, 'direction': 1.0},
        'id': 'test', 'way': 0, 'door': 0, 'station': 0.0, 'x': 0.0, 'z': 0.0}


class Synthetic(unittest.TestCase):
    def test_flight_has_equal_risers_within_walk_limit(self):
        f = H.fit_door(FlatWorld(), DOOR)
        self.assertEqual(f['risers'], 3)
        self.assertAlmostEqual(f['riser_m'], .5/3, places=3)
        tops = [it['top'] for it in f['items'] if it['kind'] in ('landing', 'tread')]
        steps = np.diff(tops + [0.0])
        self.assertTrue(np.all(np.abs(steps) <= H.RISER + 1e-6))
        self.assertLessEqual(H.RISER, H.MAX_RISE)

    def test_gate_where_walk_crosses_fence(self):
        f = H.fit_door(FlatWorld(), DOOR)
        gates = [it for it in f['items'] if it['kind'] == 'garden_gate']
        self.assertEqual(len(gates), 1)
        self.assertAlmostEqual(gates[0]['z'], 4.0, places=2)
        self.assertFalse(any(it['kind'] == 'garden_gate' for it in H.fit_door(FlatWorld(False), DOOR)['items']))

    def test_landing_starts_off_the_wall_row(self):
        f = H.fit_door(FlatWorld(), DOOR)
        land = H.footprint(f['items'][0])
        self.assertGreaterEqual(land.bounds[1], H.WALL - 1e-3)

    def test_flush_sill_and_tall_drop(self):
        low = dict(DOOR, _door=dict(DOOR['_door'], sill=.05))
        self.assertEqual(H.fit_door(FlatWorld(), low)['risers'], 0)
        tall = dict(DOOR, _door=dict(DOOR['_door'], sill=2.0))
        self.assertIn('drop over', H.fit_door(FlatWorld(), tall)['skip'])

    def test_door_below_the_ground_is_skipped_not_buried(self):
        # Review on #209: the ground 0.3 m above the sill would bury a landing.
        f = H.fit_door(FlatWorld(level=.8), DOOR)
        self.assertIn('excavation', f['skip'])

    def test_small_cover_lifts_the_landing_within_the_threshold(self):
        f = H.fit_door(FlatWorld(level=.52), dict(DOOR, _door=dict(DOOR['_door'], sill=1.0)))
        land = f['items'][0]
        self.assertEqual(land['kind'], 'landing')
        self.assertAlmostEqual(land['threshold_lift_m'], 0.0, places=3)
        f = H.fit_door(FlatWorld(level=.5), dict(DOOR, _door=dict(DOOR['_door'], sill=.43)))
        self.assertNotIn('skip', f)          # flush door: no slab, details only
        self.assertFalse([it for it in f['items'] if it['kind'] in ('landing', 'sill', 'tread')])


class Baked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world, cls.rows, cls.layer, cls.table, cls.text = H.build()

    def test_committed_outputs_are_current(self):
        self.assertEqual((HERE / 'survey.csv').read_text(encoding='utf-8'), self.table)
        self.assertEqual((HERE / 'layer.json').read_text(encoding='utf-8'), self.text)

    def test_group_is_small_coherent_and_clear_of_other_jobs(self):
        doors = self.layer['doors']
        self.assertTrue(2 <= len(self.layer['houses']) <= H.GROUP_SIZE)
        for a in doors:
            self.assertEqual(H.excluded(a['door_x'], a['door_z']), [])
            for b in doors:
                self.assertLessEqual(math.hypot(a['door_x']-b['door_x'], a['door_z']-b['door_z']),
                                     2*H.GROUP_RADIUS)
        by_id = {r['id']: r for r in self.rows}
        for hid in self.layer['houses']:
            self.assertEqual(by_id[hid]['residential'], 1)

    def test_every_solid_is_clear(self):
        for f in self.layer['doors']:
            c = f['clearance']
            self.assertEqual((c['buildings'], c['obstacles'], c['walk_steps'], c['promenades'], c['asphalt'],
                              c['other_porches'], c['excluded']), ([], 0, 0, 0, 0, [], []), f['id'])

    def test_flights_meet_the_baked_ground(self):
        for f in self.layer['doors']:
            tops = [it['top'] for it in f['items'] if it['kind'] in ('landing', 'tread', 'sill')]
            if not tops:
                continue        # flush door: the ground meets it, details only
            self.assertTrue(np.all(np.abs(np.diff(tops)) <= H.RISER + 1e-3))
            last = tops[-1]
            self.assertLessEqual(abs(last - f['ground_at_foot']), H.RISER + .05, f)

    def test_walk_rows_follow_walksteps_format(self):
        for f in self.layer['doors']:
            for row in f['walk_steps']:
                self.assertEqual(len(row), 6)
                self.assertTrue(row[2] > H.PLAYER_HALF and row[3] > 0)

    def test_no_walkable_top_below_the_baked_terrain(self):
        for f in self.layer['doors']:
            for it in f['items']:
                if it['kind'] in ('landing', 'tread', 'sill'):
                    self.assertGreaterEqual(H.terrain_clearance(self.world, it), -H.BURIED, (f['id'], it))
                    self.assertLessEqual(it.get('threshold_lift_m', 0), H.MAX_LIFT + 1e-9)

    def terrain_peak(self, box):
        # A crest between grid samples can hide part of a step. Each PG01
        # triangle is planar, so its clipped maximum occurs at a vertex.
        area = H.box_polygons(box)[0]
        ground = self.world.ground
        patches, heights = [], []
        for i in ground.tree.query(area, predicate='intersects'):
            tri = ground.tris[i]
            xz = tri[:, [0, 2]]
            patch = area.intersection(sh.Polygon(xz))
            if patch.area == 0:
                continue
            patches.append(patch)
            slope = np.linalg.solve(xz[1:] - xz[0], tri[1:, 1] - tri[0, 1])
            heights.extend(tri[0, 1] + (sh.get_coordinates(patch) - xz[0]) @ slope)
        self.assertLess(area.difference(sh.union_all(patches)).area, 1e-8, box)
        return max(heights)

    def test_entire_walk_step_clears_the_ground(self):
        steps = [row for door in self.layer['doors'] for row in door['walk_steps']]
        self.assertTrue(steps)
        for row in steps:
            self.assertGreater(row[-1], self.terrain_peak(row[:5]), row)

    def test_buried_landings_require_excavation(self):
        # These two doors originally received steps below the hillside.
        skipped = {(r['way'], r['door']): r['reason'] for r in self.layer['skipped']}
        fitted = {(r['way'], r['door']) for r in self.layer['doors']}
        distance = H.WALL + H.LANDING/2
        for way in (50215602, 50215477):
            key = (way, 2)
            door = next(r['_door'] for r in self.rows if (r['way'], r['door']) == key)
            nx, nz = door['nx'], door['nz']
            box = H.oriented(door['x'] + nx*distance, door['z'] + nz*distance,
                             H.PORCH_HALF, H.LANDING/2, math.degrees(math.atan2(nx, nz)))
            self.assertGreater(self.terrain_peak(box), door['sill'] + H.MAX_LIFT, key)
            self.assertNotIn(key, fitted)
            self.assertIn('excavation', skipped[key])

    def test_skips_are_explained(self):
        for s in self.layer['skipped']:
            self.assertTrue(s['reason'])

    def test_cheeks_retain_real_differences(self):
        for f in self.layer['doors']:
            for it in f['items']:
                if it['kind'] == 'cheek':
                    self.assertGreaterEqual(it['retains_m'], H.CHEEK_MIN)
                    self.assertGreater(it['top'], it['bottom'])


if __name__ == '__main__':
    unittest.main()
