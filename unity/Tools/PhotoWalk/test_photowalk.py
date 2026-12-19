"""Tests for the photo-walk table (tasks 143–145).

    python3 -I -B -m unittest discover -s unity/Tools/PhotoWalk

The first group uses synthetic geometry. The second re-measures every
committed view on the actual packs and ground (about 15 s).
"""
import csv
import math
import re
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bake_guide
import photowalk as P  # noqa: E402
import world as Wd  # noqa: E402

PD = Wd.UNITY / 'Assets' / 'PragueDrive'


def source(rel):
    return (PD / rel).read_text(encoding='utf-8')


class Synthetic:
    """A World with hand-made triangles, bypassing the pack loader."""

    def __new__(cls, triangles, soft=()):
        w = object.__new__(Wd.World)
        w.tri = np.asarray(triangles, float)
        w.soft = np.zeros(len(w.tri), bool)
        w.soft[list(soft)] = True
        w.label = np.arange(len(w.tri))
        w.names = [f't{i}' for i in range(len(w.tri))]
        w.centroid = w.tri.mean(1)
        w.extent = np.linalg.norm(w.tri - w.centroid[:, None, :], axis=2).max(1)
        w.v0, w.e1, w.e2 = w.tri[:, 0], w.tri[:, 1] - w.tri[:, 0], w.tri[:, 2] - w.tri[:, 0]
        return w


def wall(z, x0, x1, y0, y1):
    """Two triangles of a vertical wall at z between x0..x1 and y0..y1."""
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return [(a, b, c), (a, c, d)]


class Sampling(unittest.TestCase):
    def test_surface_share_independent_of_triangle_count(self):
        spec = dict(id='panel', target=dict(kind='mesh', batches=['t'],
                    box=[[-1, -1, -1], [11, 2, 2]]))
        for pieces in (1, 3, 9, 180):
            # A 9 m² wall adjoining one square metre of glass. Split only
            # the wall, spanning both sides of the 256-ray budget.
            faces = wall(1, 9, 10, 0, 1)
            for j in range(pieces):
                faces.extend(wall(1, 9 * j / pieces, 9 * (j + 1) / pieces, 0, 1))
            w = Synthetic(faces)
            w.double_sided = np.ones(len(faces), bool)
            w.normal = np.zeros((len(faces), 3))
            w.names[:2] = ['t light'] * 2
            for count in (P.SEARCH_SAMPLES, P.FULL_SAMPLES):
                pts, norms, lamp, _ = P.target_samples(w, spec, count)
                self.assertEqual(len(pts), count)
                self.assertEqual(len(norms), count)
                np.testing.assert_array_equal(lamp, pts[:, 0] >= 9)
                self.assertAlmostEqual(lamp.mean(), .1, delta=1 / count)


class Conventions(unittest.TestCase):
    def test_yaw_is_a_compass_bearing_and_positive_pitch_looks_down(self):
        np.testing.assert_allclose(Wd.forward(0, 0), (0, 0, 1), atol=1e-12)
        np.testing.assert_allclose(Wd.forward(90, 0), (1, 0, 0), atol=1e-12)
        np.testing.assert_allclose(Wd.forward(180, 0), (0, 0, -1), atol=1e-12)
        self.assertLess(Wd.forward(0, 30)[1], 0)
        self.assertAlmostEqual(Wd.forward(0, 30)[1], -.5)

    def test_yaw_pitch_inverts_forward(self):
        for yaw in (0, 37.5, 99, 181, 270, 359):
            for pitch in (-60, -2.5, 0, 12):
                y, p = Wd.yaw_pitch((1, 2, 3), np.array((1, 2, 3)) + 50 * Wd.forward(yaw, pitch))
                self.assertAlmostEqual(y, yaw % 360, places=9)
                self.assertAlmostEqual(p, pitch, places=9)

    def test_lens_matches_photo_camera(self):
        self.assertAlmostEqual(Wd.vfov_for(18), 67.38, places=2)
        self.assertAlmostEqual(Wd.vfov_for(135), 10.16, places=2)
        for f in (18, 35, 50, 135):
            self.assertAlmostEqual(Wd.focal_for(Wd.vfov_for(f)), f, places=9)

    def test_constants_match_the_game_sources(self):
        walk = source('Walking/WalkModel.cs')
        self.assertIn('EyeHeight = 1.65f', walk)
        self.assertIn('Math.Clamp(Pitch + pitchDelta, -82, 82)', walk)
        cam = source('Photo/PhotoCamera.cs')
        self.assertIn('SensorHeight = 24f', cam)
        self.assertIn('MinFocal = 18f, MaxFocal = 135f', cam)
        game = source('Runtime/PragueGame.cs')
        self.assertRegex(game, r'Quaternion\.Euler\(\w+\.Pitch, \w+\.Yaw, 0\)')
        self.assertIn('lens.fieldOfView = 67;', game)
        self.assertIn('sun.transform.rotation = Quaternion.Euler(31, 55, 0);', game)
        atmos = source('Atmosphere/PragueAtmosphere.cs')
        for look, (pitch, yaw) in Wd.LIGHTS.items():
            if look != 'afternoon':
                self.assertIn(f'Quaternion.Euler({pitch:g}, {yaw:g}, 0)', atmos, look)
        self.assertIn('West = -432, East = 336, North = 192, South = -2160', source('Geography/FreeDriveMap.cs'))
        loaded = re.findall(r'art\.Load\("([^"]+)"', game)
        self.assertEqual(tuple(loaded), Wd.PACKS)

    def test_light_direction(self):
        sun = Wd.light_towards_source('afternoon')
        self.assertAlmostEqual(math.degrees(math.asin(sun[1])), 31, places=9)
        self.assertAlmostEqual(math.degrees(math.atan2(sun[0], sun[2])) % 360, 235, places=9)
        self.assertAlmostEqual(P.light_offset(235, 'afternoon'), 0)    # into the sun
        self.assertAlmostEqual(P.light_offset(55, 'afternoon'), 180)   # sun behind


class Rays(unittest.TestCase):
    def test_wall_blocks_and_leaves_are_counted_apart(self):
        w = Synthetic(wall(5, -1, 1, 0, 2) + wall(8, 2, 4, 0, 2), soft=(2, 3))
        eye = (0, 1, 0)
        ends = np.array([(0, 1, 10), (3, 1, 10), (-3, 1, 10)])
        t, which, leaf = w.first_hit(eye, ends, np.arange(4))
        self.assertAlmostEqual(t[0], .5)
        self.assertEqual(int(which[0]) // 2, 0)
        self.assertTrue(math.isinf(t[1]) and leaf[1])       # through the leaf card
        self.assertTrue(math.isinf(t[2]) and not leaf[2])   # clear

    def test_fan_filter_keeps_every_triangle_that_can_hit(self):
        rng = np.random.default_rng(1)
        tris = rng.uniform(-20, 20, (400, 3, 3)) * np.array((1, .3, 1)) + np.array((0, 2, 25))
        w = Synthetic(tris)
        eye = np.array((0, 1.6, 0))
        ends = np.array((0, 2, 30)) + rng.uniform(-6, 6, (50, 3))
        all_ids = np.arange(len(tris))
        kept = w.in_fan(eye, ends, all_ids)
        o = eye
        d = ends - o
        # Brute force: every triangle hit by any ray must survive the filter.
        for k in all_ids:
            sub = Synthetic(tris[[k]])
            hit = np.isfinite(sub.first_hit(o, ends, np.array([0]))[0])
            if hit.any():
                self.assertIn(k, kept)
        self.assertLess(len(kept), len(all_ids))
        self.assertEqual(d.shape, ends.shape)

    def test_framing_and_tolerance(self):
        # Four points at ±10° horizontally and ±5° vertically about +Z.
        tx, ty = math.tan(math.radians(10)), math.tan(math.radians(5))
        pts = np.array([(tx, ty, 1), (-tx, ty, 1), (tx, -ty, 1), (-tx, -ty, 1)]) * 20
        yaw, pitch, xy = P.frame((0, 0, 0), (0, 0, 20), pts)
        self.assertAlmostEqual(yaw, 0)
        self.assertAlmostEqual(pitch, 0)
        vfov = P.recommend_vfov(xy)
        half_v = max(ty, tx / P.ASPECT) / P.FILL
        self.assertAlmostEqual(vfov, 2 * math.degrees(math.atan(half_v)))
        tol = P.tolerance(xy, vfov)
        hh = math.degrees(math.atan(math.tan(math.radians(vfov / 2)) * P.ASPECT))
        self.assertAlmostEqual(tol, min(hh - 10, vfov / 2 - 5))
        self.assertGreater(tol, 0)


class Table(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (HERE / 'views.csv').open(encoding='utf-8') as f:
            cls.rows = list(csv.DictReader(f))
        cls.world = Wd.World()
        cls.ground = Wd.Ground()
        cls.specs = {v['id']: v for v in P.VIEWS}

    def test_brief_requirements(self):
        self.assertTrue(6 <= len(self.rows) <= 10)
        self.assertEqual({r['district'] for r in self.rows},
                         {'Anděl', 'Ženské domovy', 'Na Konvářce', 'Na Knížecí'})
        self.assertTrue(any(r['look'] in ('blue_hour', 'night') for r in self.rows))
        self.assertTrue(any(r['district'] == 'Na Konvářce' for r in self.rows))
        self.assertEqual([r['id'] for r in self.rows], list(self.specs))
        for r in self.rows:
            self.assertLessEqual(len(r['brief']), 140, r['id'])
            self.assertTrue(r['landmark'] and r['detail'], r['id'])

    def test_eye_stands_on_walkable_ground_away_from_traffic(self):
        for r in self.rows:
            x, z = float(r['eye_x']), float(r['eye_z'])
            w = P.walkable(self.ground, x, z)
            self.assertIsNotNone(w, r['id'])
            self.assertAlmostEqual(w[0] + Wd.EYE_HEIGHT, float(r['eye_y']), places=3)
            self.assertEqual(P.SURFACES[w[1]], r['surface'])

    def test_projection_aims_at_the_target_inside_the_lens_range(self):
        for r in self.rows:
            eye = np.array([float(r[k]) for k in ('eye_x', 'eye_y', 'eye_z')])
            aim = np.array([float(r[k]) for k in ('target_x', 'target_y', 'target_z')])
            f = Wd.forward(float(r['yaw_deg']), float(r['pitch_deg']))
            d = (aim - eye) / np.linalg.norm(aim - eye)
            self.assertLess(math.degrees(math.acos(min(1, f @ d))), .01, r['id'])
            self.assertLessEqual(abs(float(r['pitch_deg'])), Wd.WALK_PITCH_LIMIT)
            vfov = float(r['vfov_deg'])
            self.assertTrue(Wd.vfov_for(Wd.MAX_FOCAL) - .01 <= vfov <= Wd.vfov_for(Wd.MIN_FOCAL) + .01)
            self.assertGreater(float(r['angular_tolerance_deg']), 0, r['id'])

    def test_remeasured_visibility_and_frame(self):
        for r in self.rows:
            spec = self.specs[r['id']]
            pts, normals, _, _ = P.target_samples(self.world, spec, P.FULL_SAMPLES)
            eye = tuple(float(r[k]) for k in ('eye_x', 'eye_y', 'eye_z'))
            vis, leaf, _ = P.visibility(self.world, eye, pts, normals)
            self.assertAlmostEqual(vis.mean(), float(r['visible_fraction']), places=3)
            self.assertAlmostEqual(leaf.mean(), float(r['leaf_fraction']), places=3)
            aim = np.array([float(r[k]) for k in ('target_x', 'target_y', 'target_z')])
            vfov, tol = float(r['vfov_deg']), float(r['angular_tolerance_deg'])
            hv = math.radians(vfov) / 2
            hh = math.atan(math.tan(hv) * P.ASPECT)
            # Every visible sample stays in frame when the aim is off by
            # just under the tolerance in any of eight directions.
            for k in range(8):
                a = k * math.pi / 4
                yaw = float(r['yaw_deg']) + (tol - .02) * math.cos(a)
                pitch = float(r['pitch_deg']) + (tol - .02) * math.sin(a)
                fwd = Wd.forward(yaw, pitch)
                right = np.array([math.cos(math.radians(yaw)), 0, -math.sin(math.radians(yaw))])
                up = np.cross(fwd, right)
                d = pts[vis] - np.array(eye)
                z = d @ fwd
                self.assertTrue(np.all(z > 0))
                # Small-angle check of the aim error, plus a margin for the
                # yaw step not being a pure angle away from the horizon.
                self.assertTrue(np.all(np.abs(np.arctan(d @ right / z)) <= hh + math.radians(.3)), r['id'])
                self.assertTrue(np.all(np.abs(np.arctan(d @ up / z)) <= hv + math.radians(.3)), r['id'])
            self.assertTrue(np.isfinite(aim).all())

    def test_andel_marks_see_the_metal_profiles(self):
        for row in self.rows[:2]:
            with self.subTest(mark=row['id']):
                spec = self.specs[row['id']]
                eye = tuple(float(row[k]) for k in ('eye_x', 'eye_y', 'eye_z'))
                self.assertEqual(row['surface'], 'sidewalk')
                self.assertGreaterEqual(float(row['position_radius_m']), 1)
                for batch in P.ANDEL_SHOP_METAL:
                    self.assertIn(batch, spec['target']['batches'])
                    metal = dict(spec, target=dict(spec['target'], batches=(batch,)))
                    points, normals, _, _ = P.target_samples(self.world, metal, P.SEARCH_SAMPLES)
                    visible, _, _ = P.visibility(self.world, eye, points, normals)
                    self.assertTrue(visible.any(), batch)

    def test_documented_vysehrad_sightlines(self):
        """Architecture/Horizon/VYSEHRAD.md: the garage hides both spires from
        (34.2, 54.157, -2108.19). The document's second eye
        (32.697, 54.129, -2104.482) saw both over the hill before the edge
        houses (EdgeHouses/) were added; with them it no longer does (the new
        houses are taller and the padded terrain is higher; which of the two
        decides it was not isolated). The committed view is the mark that
        clears it."""
        spec = self.specs['konvarce-vysehrad']
        pts, _, _, _ = P.target_samples(self.world, spec, 0)
        tops = pts[pts[:, 1] > 90]
        hidden, _, _ = P.visibility(self.world, (34.2, 54.157, -2108.19), tops, None)
        self.assertFalse(hidden.any())
        row = next(r for r in self.rows if r['id'] == 'konvarce-vysehrad')
        eye = tuple(float(row[k]) for k in ('eye_x', 'eye_y', 'eye_z'))
        clear, _, _ = P.visibility(self.world, eye, tops, None)
        self.assertTrue(clear.all())

    def test_domovy_entrance_matches_the_hand_placed_camera(self):
        """Smichov/Domovy/views.py puts its 'entrance' camera at (-77.5, -363.5)
        facing 190°. The search lands within a metre of it."""
        r = next(r for r in self.rows if r['id'] == 'domovy-letters-dusk')
        self.assertLess(math.hypot(float(r['eye_x']) + 77.5, float(r['eye_z']) + 363.5), 1)
        self.assertLess(abs(float(r['yaw_deg']) - 190), 20)

    def test_daylight_views_face_the_lit_side(self):
        for r in self.rows:
            if r['look'] == 'afternoon' and r['lit_fraction']:
                self.assertGreater(float(r['light_offset_deg']), 90, r['id'])

    def test_guide_matches_the_measured_views(self):
        self.assertEqual(bake_guide.extract(), bake_guide.OUT.read_text(encoding="utf-8"))
        self.assertEqual(set(i for i, _ in bake_guide.STOPS.values()), set(range(8)))

    def test_reach_table_covers_every_view(self):
        with (HERE / 'reach.csv').open(encoding='utf-8') as f:
            reach = list(csv.DictReader(f))
        self.assertEqual([r['id'] for r in reach], [r['id'] for r in self.rows])
        for a, b in zip(reach, self.rows):
            self.assertLess(math.hypot(float(a['end_x']) - float(b['eye_x']),
                                       float(a['end_z']) - float(b['eye_z'])), .3, a['id'])
            self.assertLess(abs(float(a['end_eye_y']) - float(b['eye_y'])), .05, a['id'])
            self.assertLessEqual(float(a['walk_m']), 160)


if __name__ == '__main__':
    unittest.main()
