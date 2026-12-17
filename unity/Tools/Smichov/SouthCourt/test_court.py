"""Checks for the south court plan. Run from the repository root:

    python3 -m unittest discover -s unity/Tools/Smichov/SouthCourt -v
"""
import csv
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import court as sc  # noqa: E402
import domovy  # noqa: E402  (path set up by court)
import parking  # noqa: E402


class MarkingSurfaces(unittest.TestCase):
    def test_public_asphalt_preserves_order_with_or_without_extra_setts(self):
        groups = sc.read_ground()
        asphalt = [tri for kind, tri in groups if kind == 0]
        # The last asphalt group belongs to the hill garage. A subsequent
        # sett pad cannot change the spatial index used to project the lines.
        self.assertGreater(len(asphalt), 1)
        pad = (1, asphalt[-1].copy())
        for source in (groups, groups + [pad]):
            public = sc.marking_asphalt(source)
            self.assertEqual(len(public), len(asphalt) - 1)
            for (kind, tri), road in zip(public, asphalt[:-1]):
                self.assertEqual(kind, 0)
                self.assertIs(tri, road)

    def test_apron_only_preview_keeps_its_last_asphalt_group(self):
        apron = json.loads(sc.PLAN.read_text(encoding='utf-8'))['apron']['outline']
        triangle = np.zeros((1, 3, 3), dtype='<f4')
        triangle[0][:, [0, 2]] = np.asarray(apron[:3])
        ((kind, tri),) = sc.marking_asphalt([(0, triangle)])
        self.assertEqual(kind, 0)
        self.assertIs(tri, triangle)


class SouthCourt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.court = sc.Court()
        cls.plan = json.loads(sc.PLAN.read_text(encoding='utf-8'))
        cls.rows = json.loads(sc.ROWS.read_text(encoding='utf-8'))
        a = cls.plan['apron']
        cls.apron = sh.Polygon(a['outline'], a['holes'])
        cls.parking = sh.Polygon(sc.feature(sc.PARKING)['xz'])
        cls.bays = [sh.Polygon(b['corners']) for b in cls.plan['bays']]
        cls.stops = [sc.box(*r) for r in cls.rows['low_wheel_stops']]
        hw, hl = sc.fleet_envelope()
        cls.parked = [sc.car(b['x'], b['z'], b['yaw'], hw, hl) for b in cls.plan['bays']]
        cls.ground = domovy.Ground()

    # -- determinism and sources

    def test_outputs_are_current(self):
        self.assertEqual(self.court.plan_json(), sc.PLAN.read_text(encoding='utf-8'), 'Run court.py')
        self.assertEqual(self.court.rows_json(), sc.ROWS.read_text(encoding='utf-8'), 'Run court.py')
        self.assertEqual(sc.Court().plan_json(), self.court.plan_json(), 'Not deterministic')

    def test_installed_court_car_requires_all_five_values(self):
        bay = self.plan['bays'][0]
        car = [bay['x'], bay['z'], .865, 1.912, bay['yaw']]
        other = [car[:i] + [v + .001] + car[i+1:] for i, v in enumerate(car)]
        rows = np.array([car, *other], '<f4').astype(float)
        np.testing.assert_array_equal(sc.without_occupants(rows, [car], [car]), rows[1:])
        np.testing.assert_array_equal(sc.without_occupants(rows, [], [car]), rows)
        np.testing.assert_array_equal(sc.without_occupants(rows, [car], []), rows)
        duplicate = np.vstack((rows, rows[0]))
        np.testing.assert_array_equal(sc.without_occupants(duplicate, [car], [car]), duplicate)

    def test_sources_are_reduced_and_credited(self):
        data = sc.sources()
        self.assertIn('OpenStreetMap contributors', data['source'])
        self.assertIn('odbl', data['license'])
        text = sc.SOURCES.read_text(encoding='utf-8')
        for key in ('"user"', '"uid"', 'changeset', 'addr:', '"name"'):
            self.assertNotIn(key, text)
        self.assertEqual({f['id'] for f in data['ways']},
                         {sc.PARKING, sc.AISLE, sc.DRIVE, sc.GRASS, 141693321, 462553999})
        park = sc.feature(sc.PARKING)
        self.assertEqual(park['tags']['surface'], 'asphalt')
        self.assertEqual(park['tags']['capacity'], '40')
        self.assertEqual(sc.feature(sc.AISLE)['tags']['surface'], 'grass_paver')

    # -- apron

    def test_installed_kerbs_meet_without_slivers_or_overlapping_triangles(self):
        area = sh.box(-96, -438, -49, -386)
        parts = []
        for _, triangles in sc.read_ground():
            x, z = triangles[:, :, 0], triangles[:, :, 2]
            use = ((x.min(axis=1) < -49) & (x.max(axis=1) > -96) &
                   (z.min(axis=1) < -386) & (z.max(axis=1) > -438))
            if use.any():
                parts.extend(sh.intersection(sh.polygons(triangles[use][:, :, [0, 2]]), area))
        self.assertLess(area.difference(sh.union_all(parts)).area, 1.e-6)
        self.assertAlmostEqual(sum(sh.area(parts)), area.area, places=6)

    def test_apron_is_one_valid_polygon_inside_the_mapped_outline(self):
        self.assertTrue(self.apron.is_valid)
        self.assertEqual(self.apron.geom_type, 'Polygon')
        self.assertLess(self.apron.difference(self.parking).area, .03)   # 5 mm grid
        self.assertEqual(len(self.plan['apron']['holes']), 1, 'One interior tree island')
        self.assertGreater(self.apron.area, 700)

    def test_mapped_grass_stays_unpaved(self):
        grass = sh.Polygon(sc.feature(sc.GRASS)['xz'])
        self.assertLess(self.apron.intersection(grass).area, .05)        # 5 mm grid
        self.assertAlmostEqual(self.parking.intersection(grass).area, 86.34, places=1)

    def test_both_trunks_are_unpaved_islands(self):
        trunks = self.court.trunks
        self.assertEqual(len(trunks), 2)
        for x, z, *_ in trunks:
            for want in ((-86.870, -417.792), (-54.861, -409.023)):
                if math.hypot(x - want[0], z - want[1]) < .01:
                    break
            else:
                self.fail(f'Unexpected trunk {x}, {z}')
            self.assertGreater(self.apron.distance(sh.Point(x, z)), sc.ISLAND_R - .01)
            for bay in self.bays + self.stops:
                self.assertGreater(bay.distance(sh.Point(x, z)), sc.ISLAND_R)

    def test_boom_housing_stays_on_its_verge(self):
        housing = self.court.housing
        self.assertEqual(self.apron.intersection(housing).area, 0)
        self.assertGreater(self.apron.distance(housing), sc.HOUSING_PAD - .01)
        for shape in self.bays + self.stops + self.parked:
            self.assertGreater(shape.distance(housing), 5)

    # -- drive, aisle and gate

    def test_keep_clear_has_no_bay_stop_or_parked_car(self):
        clear = sh.union_all([sh.Polygon(g['outline'], g['holes']) for g in self.plan['keep_clear']])
        for shape in self.bays + self.stops + self.parked:
            self.assertLess(shape.intersection(clear).area, sc.TOUCH)
        aisle = sh.LineString(self.plan['aisle_centreline'])
        for shape in self.bays + self.parked:
            self.assertGreater(shape.distance(aisle), sc.AISLE_HALF - .01)

    def test_drive_through_the_gate_and_round_the_aisle(self):
        """Drive the GT along the mapped aisle with every bay occupied."""
        blocked = sh.union_all(self.parked + self.stops + [self.court.housing])
        islands = sh.union_all(self.court.islands)
        line = sh.LineString(self.plan['aisle_centreline'])
        legs = list(zip(line.coords[:-1], line.coords[1:]))
        for a, b in legs:
            a, b = np.asarray(a), np.asarray(b)
            yaw = sc.yaw_of(b - a)
            for s in np.linspace(0, 1, 41):
                p = a + (b - a)*s
                body = sc.car(*p, yaw, sc.GT['half_width'], sc.GT['half_length'])
                self.assertFalse(body.intersects(blocked), f'GT blocked at {p}')
                self.assertFalse(body.intersects(islands), f'GT on an island at {p}')
        # The way in from the drive below the boom: drive asphalt or apron.
        _, kind = self.ground.height(*np.array([[-58.31, -426.66], [-59.35, -418.78]]).T)
        self.assertTrue((kind == 0).all())

    def test_gate_zone_covers_both_pavement_strips(self):
        g = self.court.gate
        left = np.array([-self.court.along[1], self.court.along[0]])
        for side in (-1, 1):
            # DomovyEdge: 4.26 m drive and 1.37 m pavement either side.
            p = g + self.court.along*1 + left*side*(2.13 + 1.37 - .05)
            self.assertTrue(self.court.gate_zone.contains(sh.Point(p)))

    # -- bays

    def test_bays_fit_every_fleet_car(self):
        self.assertGreaterEqual(len(self.plan['bays']), 6)
        for bay in self.plan['bays']:
            for shape in parking.SHAPES:
                hw, hl = shape.envelope
                self.assertGreaterEqual(bay['width']/2 - hw, .14)
                self.assertGreaterEqual(bay['length']/2 - hl, .15)
            self.assertTrue(0 <= bay['yaw'] < 360)

    def test_bays_inside_apron_and_apart(self):
        inside = self.apron.buffer(-sc.EDGE + .01)
        for i, bay in enumerate(self.bays):
            self.assertTrue(inside.contains(bay), self.plan['bays'][i]['id'])
            for other in self.bays[i+1:]:
                self.assertLess(bay.intersection(other).area, sc.TOUCH)
        for i, car in enumerate(self.parked):
            for other in self.parked[i+1:]:
                self.assertGreater(car.distance(other), .25)

    def test_every_bay_has_a_measured_gt_exit(self):
        for bay in self.court.bays:
            clear, moves, poses, _ = bay['exit']
            self.assertGreater(clear, .3)
            body = sc.swept(poses)
            self.assertTrue(self.apron.contains(body))
            others = [self.court.parked(o) for o in self.court.bays if o is not bay]
            # Its own wheel stop sits under the bumper overhang.
            own = sc.box(*bay['wheel_stop']) if bay['wheel_stop'] else sh.Point()
            stops = [s for s in self.stops if not s.equals_exact(own, 1e-3)]
            self.assertFalse(body.intersects(sh.union_all(others + stops)))
        for bay in self.plan['bays']:
            m = bay['measured']
            self.assertGreater(m['exit_clearance'], .3)
            self.assertGreaterEqual(m['clear_towards_aisle'], 2*sc.AISLE_HALF - .05)

    def test_perpendicular_bays_have_manoeuvring_depth(self):
        for bay in self.plan['bays']:
            if bay['kind'] == 'perpendicular':
                self.assertGreaterEqual(bay['measured']['clear_towards_aisle'], sc.MANOEUVRE - .05)

    # -- wheel stops and paint

    def test_wheel_stops_clear_every_tyre(self):
        self.assertEqual(self.rows['solid'], [])
        stops = [b for b in self.plan['bays'] if b['wheel_stop']]
        self.assertEqual([b['wheel_stop'] for b in stops],
                         [[round(v, 4) for v in r] for r in self.rows['low_wheel_stops']])
        for bay in stops:
            inner = bay['length']/2 - sc.STOP_SETBACK - sc.STOP_W/2
            for shape in parking.SHAPES:
                self.assertLess(shape.axle + shape.wheel, inner - .02)
            self.assertLess(sc.GT['axle'] + .309, inner)
            stop = sc.box(*bay['wheel_stop'])
            self.assertTrue(sh.Polygon(bay['corners']).contains(stop))

    def test_paint_on_apron_off_islands_and_cars(self):
        paint = sh.union_all(self.court.paint.shapes)
        self.assertTrue(self.apron.contains(paint))
        hw, hl = sc.fleet_envelope()
        for car in self.parked:
            self.assertGreater(car.distance(paint), .1)
        self.assertLessEqual(len(self.plan['paint_lines']), 2*len(self.plan['bays']))

    # -- neighbours: paths, walkers, doors, lamps, drains

    def test_mapped_footway_and_pavements_untouched(self):
        footway = sh.LineString(sc.feature(141693321)['xz'])
        self.assertGreater(footway.distance(self.apron), 5)
        # The drive's pavement strips below the boom lie outside the apron.
        idx = self.ground.tree.query(self.parking.buffer(3), predicate='intersects')
        walk = sh.union_all([self.ground.shapes[i] for i in idx if self.ground.kinds[i] == 2])
        self.assertLess(walk.difference(self.parking).intersection(self.apron).area, .01)
        self.assertGreater(walk.difference(self.parking).area, 5)

    def test_walkers_keep_their_routes(self):
        with sc.PROMENADES.open(encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        hard = sh.union_all(self.bays + self.stops)
        for row in rows:
            a = (float(row['x0']), float(row['z0']))
            b = (float(row['x1']), float(row['z1']))
            path = sh.LineString([a, b]) if a != b else sh.Point(a)
            self.assertGreater(path.distance(hard), sc.WALKER)

    def test_no_door_faces_the_court(self):
        """Glazing within 6 m starts at window sills, 1.8 m up. No doorway."""
        near = self.apron.buffer(6)
        for name in ('Domovy.bytes', 'Houses.bytes'):
            for batch in domovy.read_pack(sc.RES / name):
                if batch['texture'] not in ('Smichov/FacadeBays', 'Smichov/ShopGlass'):
                    continue
                p = batch['positions'].astype(float)
                inside = sh.contains_xy(near, p[:, 0], p[:, 2])
                if not inside.any():
                    continue
                y, _ = self.ground.height(p[inside, 0], p[inside, 2])
                self.assertGreater((p[inside, 1] - y).min(), 1.0, f'{name} {batch["name"]}')
        walls = [sc.box(*r) for r in self.court.obstacles if abs(r[2] - .09) < 1e-3]
        building = sh.union_all([w for w in walls if w.distance(self.parking) < 10])
        for bay in self.bays:
            self.assertGreater(bay.distance(building), 3)

    def test_lamps_and_fixtures_clear(self):
        fixtures = json.loads((sc.DATA / 'fixture-collisions.json').read_text(encoding='utf-8'))
        furniture = json.loads((sc.DATA / 'furniture.json').read_text(encoding='utf-8'))
        lamps = [sh.Point(p['x'], p['z']) for p in furniture if p['kind'] != 'tree']
        hard = sh.union_all(self.bays + self.stops + [sc.swept(b['exit'][2]) for b in self.court.bays])
        for row in fixtures:
            self.assertGreater(sc.box(*row).distance(hard), 1.0)
        for p in lamps:
            self.assertGreater(p.distance(hard), 1.0)
        for row in self.court.obstacles:
            shape = sc.box(*row)
            if shape.distance(self.parking) < 15:
                self.assertGreater(shape.distance(sh.union_all(self.bays + self.stops)), sc.OBSTACLE_PAD - .01)

    def test_no_drain_or_detail_inside(self):
        for name in ('Details.bytes', 'Tactile.bytes', 'Fixtures.bytes', 'DomovyEdge.bytes'):
            for batch in domovy.read_pack(sc.RES / name):
                p = batch['positions'].astype(float)
                hit = sh.contains_xy(sh.union_all(self.bays + self.stops).buffer(.3), p[:, 0], p[:, 2])
                self.assertFalse(hit.any(), f'{name} {batch["name"]}')

    # -- the pack

    def test_pack_refuses_until_the_apron_is_baked(self):
        coverage = sc.paint_coverage(self.court, sc.read_ground())
        if coverage < .999:
            with self.assertRaises(SystemExit):
                sc.bake(self.court, sc.read_ground())
            self.assertFalse(sc.PACK.exists(), 'SouthCourt.bytes would float above grass')
        else:
            self.assertTrue(sc.PACK.exists(), 'Bake SouthCourt.bytes with --pack')

    def test_paint_is_independent_of_remote_asphalt(self):
        ground = sc.read_ground()
        # A new group changes STRtree traversal even for far-away paint.
        # Exercise the original court against a second, reordered tree.
        expected = sc.bake(self.court, ground)[0][0]
        changed = [(kind, tri[::-1]) for kind, tri in ground]
        actual = sc.bake(self.court, changed)[0][0]
        for key in ('positions', 'normals', 'uvs', 'indices'):
            np.testing.assert_array_equal(actual[key], expected[key], key)

    def test_preview_pack_sits_on_the_apron(self):
        ground = sc.preview_ground(self.court)
        batches, info = sc.bake(self.court, ground)
        self.assertEqual(info['paint_coverage'], 1.0)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'SouthCourt.bytes'
            sc.write_pack(path, batches)
            loaded = domovy.read_pack(path)
        self.assertEqual([b['name'] for b in loaded], ['SouthCourt · bay lines', 'SouthCourt · wheel stops'])
        total = sum(len(b['indices']) for b in loaded)
        self.assertLess(total, 400)
        tris = np.concatenate([r for _, r in ground]).astype(float)
        tree = sh.STRtree(sh.polygons(tris[:, :, [0, 2]]))
        for b in loaded:
            p = b['positions'].astype(float)
            t = p[b['indices']]
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            normals = b['normals'][b['indices'][:, 0]]
            self.assertTrue(((n*normals).sum(axis=1) > 0).all(), b['name'])
            self.assertTrue(sh.contains_xy(self.apron.buffer(.01), p[:, 0], p[:, 2]).all())
            if b['name'].endswith('bay lines'):
                hit, face = tree.query(sh.points(p[:, [0, 2]]), predicate='intersects')
                a, bb, c = (tris[face, i] for i in range(3))
                nn = np.cross(bb - a, c - a)
                y = a[:, 1] - (nn[:, 0]*(p[hit, 0] - a[:, 0]) + nn[:, 2]*(p[hit, 2] - a[:, 2]))/nn[:, 1]
                self.assertLess(abs(p[hit, 1] - y - sc.PAINT_LIFT).max(), 2e-4)


if __name__ == '__main__':
    unittest.main()
