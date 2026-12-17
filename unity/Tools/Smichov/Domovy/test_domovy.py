"""Checks for the Smichov/Domovy layer.

    python3 -m unittest discover -s unity/Tools/Smichov/Domovy -v
"""
from collections import defaultdict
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
import portal  # noqa: E402
from geometry import RES, write_pack  # noqa: E402


def triangles(batch):
    return batch['positions'][batch['indices'].reshape(-1, 3)].astype(float)


def warm_render_area(color):
    """Bake the Domovy shell alone with a given wall colour, in memory."""
    import buildings
    saved = buildings.DOMOVY_RENDER
    buildings.DOMOVY_RENDER = color
    try:
        city = buildings.City()
        i, (record, shape) = next((i, item) for i, item in enumerate(city.parcels)
                                   if item[0]['id'] == domovy.COMPLEX)
        batches = defaultdict(buildings.Batch)
        block = buildings.Building(record, shape, city.parts[i], city, batches)
        block.bake()
    finally:
        buildings.DOMOVY_RENDER = saved
    area = 0.
    for key, batch in batches.items():
        p = np.asarray(batch.points, float)
        idx = np.asarray(batch.indices)
        c = np.asarray(batch.colors)[idx[:, 0], :3].astype(int)
        hot = (c.min(1) > 170) & (c[:, 0]-c[:, 2] > 6)
        t = p[idx[hot]]
        area += np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1).sum()/2
    geometry = {k: (tuple(map(tuple, b.points)), tuple(b.indices), tuple(map(tuple, b.uv)))
                for k, b in batches.items()}
    seeds = tuple(r.getstate() for r in (block.rng, block.layout, block.decor, block.details))
    return dict(area=area, geometry=geometry, seeds=seeds)


class DomovyLayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches, cls.layer = domovy.generate()
        cls.body = sh.Polygon([f.a for f in cls.layer.body])
        cls.upper = sh.Polygon([f.a for f in cls.layer.upper])
        cls.facade = [b for b in cls.batches if b['texture'] in ('Smichov/FacadeLime', 'Smichov/FacadeBays')]
        # Portal, bollard caps, then upper floors share one untextured batch.
        metal, = [b for b in cls.batches if not b['texture'] and b['mode'] == 'solid']
        n = cls.layer.portal_vertices
        indices = metal['indices'].reshape(-1, 3)
        cls.portal = dict(metal, positions=metal['positions'][:n], indices=indices[indices.max(1) < n])
        cls.facade.append(cls.portal)
        cls.flat = [b for b in cls.batches if b['texture'].endswith('Setts')]
        cls.flat.append(dict(metal, positions=metal['positions'][n:cls.layer.upper_start]))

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
        self.assertEqual(len(self.batches), 6)
        self.assertLess(count, 40000)
        for batch in self.batches:
            self.assertLess(len(batch['positions']), 65535, batch['name'])
        print(f'\n{len(self.batches)} batches, {count:,} triangles')

    def wall_quads(self, face, texture):
        """Local [u, height, depth] bounds of rectangular façade quads."""
        p = np.concatenate([b['positions'] for b in self.facade
                            if b['texture'].endswith(texture)]).astype(float)
        u, d = face.local(p[:, 0], p[:, 2])
        q = np.round(np.stack((u, p[:, 1], d), axis=1).reshape(-1, 4, 3), 3)
        lo, hi = q.min(axis=1), q.max(axis=1)
        on = (lo[:, 0] >= 0) & (hi[:, 0] <= round(face.length, 3)) & (lo[:, 2] >= 0)
        return np.hstack((lo, hi))[on & (hi[:, 2] <= 1.35)]

    def test_residential_shell(self):
        bays, _ = domovy.shell(self.layer.body, self.layer.houses)
        self.assertFalse(any(b.kind == 'office' for b in bays))
        self.assertEqual(sum(b.kind == 'door' for b in bays), 3)
        self.assertEqual(sum(b.kind == 'window' for b in bays), 17)
        # Replace 75 Radlická and 25 court sashes. The north end adds 20 panels.
        self.assertEqual(self.layer.report['punched windows'], 925)
        self.assertEqual(self.layer.report['blue panels'], 75+25+20)
        # Replace just the Radlická row, preserving all other punched panes.
        self.assertEqual(self.layer.report['attic windows'], 165-28)
        self.assertEqual(self.layer.report['ribbon panes'], 57)
        glazing = self.layer.glazing.export()['positions'].reshape(-1, 4, 3)
        attic = glazing[glazing[:, :, 1].min(1) > 25.8]
        self.assertEqual(len(attic), 137+57)
        for door in (b for b in bays if b.kind == 'door'):
            for a, low, _, b, high, depth in self.wall_quads(self.layer.body[door.face], 'Lime'):
                if a < door.u1 and b > door.u0 and low < door.y1 and high > door.y0:
                    self.assertLess(depth, domovy.GLASS, door)

    def test_sills_follow_storeys_not_street_grade(self):
        for i in self.layer.ends:
            face = self.layer.body[i]
            panes = self.wall_quads(face, 'Bays')
            plaster = self.wall_quads(face, 'Lime')
            courses = plaster[(plaster[:, 3]-plaster[:, 0] > face.length-1)
                              & (plaster[:, 2] == plaster[:, 5])
                              & (plaster[:, 4]-plaster[:, 1] < .10)]
            self.assertEqual(len(courses), 6, i)
            self.assertEqual(sorted(courses[:, 4]), sorted(set(panes[:, 1])), i)
        # The Radlická door starts below all the ground-floor office windows.
        front = self.wall_quads(self.layer.body[17], 'Bays')
        first = front[front[:, 1] < 9]
        self.assertEqual(len(first), 28)
        self.assertEqual(len(set(first[:, 1])), 1)
        self.assertTrue((first[:, 1] > 7.8).all())

    def test_mapped_door_clears_infill(self):
        face, u = self.layer.entrance()
        panes = self.wall_quads(face, 'Bays')
        door, = panes[panes[:, 1] < 7]
        self.assertAlmostEqual((door[0]+door[3])/2, u, places=3)
        for a, low, _, b, high, depth in self.wall_quads(face, 'Lime'):
            if a < door[3] and b > door[0] and low < door[4] and high > door[1]:
                self.assertLess(depth, door[2], (a, low, b, high, depth))

    def test_north_portal_and_path(self):
        face, u = self.layer.entrance()
        ground, _ = self.layer.foot(face, u)
        p = self.portal['positions'].astype(float)
        along, depth = face.local(p[:, 0], p[:, 2])
        x, y = along-u, p[:, 1]-ground
        # Portal and coping stay within the stone edges + 1 cm. The two
        # spandrel frames follow the sash columns up to the last full row.
        entry = (y < self.layer.portal_summary['top']+.024) | (depth > portal.FRAME_D+.001)
        self.assertLessEqual(abs(x[entry]).max(), portal.HALF+.011)
        self.assertAlmostEqual(x.min(), -1.51, places=3)
        self.assertAlmostEqual(x.max(), 2.125, places=3)
        self.assertLessEqual(depth.max(), portal.FRONT+portal.INK_D+.001)
        self.assertLess(p[:, 1].max(), self.layer.walls[face.index][1])
        self.assertTrue(((depth <= domovy.HUG+.001) | (y > 3.2)).all())
        # The two handles meet at the central stiles; one accessible call
        # button is on the right, outside the opening.
        hardware = np.flatnonzero((depth > .158) & (y < 2.5))
        for offset in (-.135, .135, 1.16):
            selected = hardware[abs(x[hardware]-offset) < .04]
            self.assertTrue(len(selected))
            self.assertTrue(((y[selected] > .8) & (y[selected] < 1.5)).all())

        # Entry path follows a slight diagonal. Check the last two metres
        # against the real ground triangles and projecting metalwork.
        path, = [w for w in domovy.feature('courtyard path') if w['id'] == 377460101]
        line = sh.LineString(path['xz'])
        samples = sh.line_interpolate_point(line, -np.linspace(.2, 2., 19))
        px, pz = sh.get_x(samples), sh.get_y(samples)
        track, _ = face.local(px, pz)
        self.assertLess(abs(track-u).max(), .25)
        levels, kind = self.layer.ground.height(px, pz)
        self.assertTrue((kind == 2).all())
        self.assertGreater(p[depth > domovy.HUG+.001, 1].min()-levels.max(), 3.)

    def test_raised_lettering(self):
        face, u = self.layer.entrance()
        t = triangles(self.portal)
        along, depth = face.local(t[:, :, 0], t[:, :, 2])
        ink = np.all(abs(depth-(portal.FRONT+portal.INK_D)) < .0001, axis=1)
        self.assertTrue(ink.any())
        # Twelve capitals, the caron and the acute each form separate islands.
        glyphs = sh.union_all(sh.polygons(np.round(
            np.stack([along[ink]-u, t[ink, :, 1]], axis=2), 5)))
        self.assertEqual(len(sh.get_parts(glyphs)), 14)
        # Fit the 2.72 m lettering band between the two 14 cm stone margins.
        np.testing.assert_allclose([glyphs.bounds[0], glyphs.bounds[2]], [-1.36, 1.36], atol=.001)
        normals = np.cross(t[ink, 1]-t[ink, 0], t[ink, 2]-t[ink, 0])
        self.assertTrue((normals[:, [0, 2]] @ face.n > 0).all())

    def test_no_overlapping_trim(self):
        # In particular the sill top and its reveal, and the lintel and its posts.
        for i in (10, 14, 16, 17):
            plaster = self.wall_quads(self.layer.body[i], 'Lime')
            for axis in (1, 2):
                flat = plaster[plaster[:, axis] == plaster[:, axis+3]]
                for plane in np.unique(flat[:, axis]):
                    q = flat[flat[:, axis] == plane]
                    if len(q) < 2:
                        continue
                    x = 3-axis
                    rects = sh.box(q[:, 0], q[:, x], q[:, 3], q[:, x+3])
                    self.assertAlmostEqual(sh.area(rects).sum(), sh.union_all(rects).area,
                                           places=5, msg=(i, axis, plane))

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
            # Below the main roof, any projection beyond HUG must clear head height.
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
        # DomovyEdge follows these surveyed rim points. E1 straddles the
        # through pavement. At E2 the walk now goes around the north bend.
        rims = {wall['id']: wall['xz'] for wall in domovy.feature('retaining wall')}
        self.assertEqual(set(rims), {30625500, 988089795})
        for key, expected in ((30625500, [3, 3, 2, 2]), (988089795, [3, 3, 3, 3])):
            _, kind = self.layer.ground.height(*np.array(rims[key]).T)
            np.testing.assert_array_equal(kind, expected)
        gate, = domovy.feature('lift gate')
        _, kind = self.layer.ground.height(*np.asarray([gate['xz']]).T)
        self.assertEqual(kind[0], 0)  # raised above the asphalt drive


    # -- 74–76 · wall treatment from #127 F3, F7 and F9

    def openings(self, face):
        """Sashes and blue panels in the wall plane: rows of (u0, u1, y0, y1, kind)."""
        out = []
        for batch in self.batches:
            if batch['texture'] not in ('Smichov/FacadeLime', 'Smichov/FacadeBays'):
                continue
            p = batch['positions'].astype(float).reshape(-1, 4, 3)
            c = batch['colors'].reshape(-1, 4, 4)[:, 0, :3]
            u, d = face.local(p[..., 0], p[..., 2])
            flat = (np.ptp(d, 1) < 1e-4) & (abs(d[:, 0]-domovy.PANE) < 1e-4)
            on = flat & (u.min(1) > -.01) & (u.max(1) < face.length+.01) & (p[..., 1].max(1) < 25.6)
            if batch['texture'].endswith('Lime'):
                on &= (c == domovy.rgb(domovy.PANEL)).all(1)
            kind = 'panel' if batch['texture'].endswith('Lime') else 'sash'
            for i in np.flatnonzero(on):
                out.append((u[i].min(), u[i].max(), p[i, :, 1].min(), p[i, :, 1].max(), kind))
        # Only the original sash depth counts. Portal glass uses separate planes.
        return sorted(out, key=lambda o: (round(o[3], 1), o[0]))

    def rows(self, face):
        rows = defaultdict(list)
        for o in self.openings(face):
            rows[round(o[3], 1)].append(o)
        return [rows[k] for k in sorted(rows)]

    def test_radlicka_alternates_sash_and_panel(self):
        """F3: each upper-row window is followed by a blue panel of the same size."""
        rows = self.rows(self.layer.body[17])
        self.assertEqual(len(rows), 6)
        self.assertEqual({o[4] for o in rows[0]}, {'sash'})   # ground row: no panels
        for row in rows[1:]:
            kinds = [o[4] for o in row]
            self.assertEqual(kinds, ['sash', 'panel']*15)
            widths = {round(o[1]-o[0], 3) for o in row}
            self.assertEqual(widths, {domovy.WINDOW_WIDTH})
            self.assertEqual(len({(round(o[2], 3), round(o[3], 3)) for o in row}), 1)
            # No two sashes and no two panels side by side: a rhythm, not a glass wall.
            gaps = np.diff([o[0] for o in row])
            self.assertTrue((gaps > 1.5).all() and (gaps < 2.5).all(), gaps)

    def test_west_wing_court_keeps_its_ten_openings_per_row(self):
        """P1 shows the material. The extent and spacing here are estimates."""
        rows = self.rows(self.layer.body[15])
        self.assertEqual(len(rows), 6)
        self.assertEqual([o[4] for o in rows[0]], ['sash']*10)
        for row in rows[1:]:
            self.assertEqual([o[4] for o in row], ['sash', 'panel']*5)
            np.testing.assert_allclose([o[:2] for o in row], [o[:2] for o in rows[0]], atol=.001)

    def test_north_end_pairs_each_window_with_a_panel(self):
        """F9: on the wing end seen from the route, upper windows are grouped with panels."""
        face = self.layer.body[16]
        rows = self.rows(face)
        self.assertEqual(len(rows), 6)
        self.assertEqual({o[4] for o in rows[0]}, {'sash'})
        for row in rows[1:]:
            self.assertEqual([o[4] for o in row], ['sash', 'panel']*4)
            for sash, panel in zip(row[::2], row[1::2]):
                self.assertAlmostEqual(panel[0]-sash[1], domovy.PANEL_PIER, places=3)
                self.assertAlmostEqual(panel[1]-panel[0], sash[1]-sash[0], places=3)
                self.assertGreater(sash[0], .45)                  # clear of the corner strips
                self.assertLess(panel[1], face.length-.45)

    def test_panels_only_where_a_reference_shows_them(self):
        for face in self.layer.body:
            kinds = {o[4] for o in self.openings(face)}
            self.assertEqual('panel' in kinds, face.index in (15, 16, 17), face.index)

    def test_panels_sit_in_lined_reveals(self):
        """Projected contact: each panel is inside a hole in the infill, lined to the plaster."""
        for index in domovy.PANELLED:
            face = self.layer.body[index]
            plaster = self.wall_quads(face, 'Lime')
            front = plaster[abs(plaster[:, 2]-domovy.INFILL) < 1e-3]
            front = front[abs(front[:, 5]-domovy.INFILL) < 1e-3]
            sides = plaster[(abs(plaster[:, 0]-plaster[:, 3]) < 1e-3)
                            & (abs(plaster[:, 2]-domovy.PANE) < 1e-3)
                            & (abs(plaster[:, 5]-domovy.INFILL) < 1e-3)]
            low, high = self.layer.walls[index]
            for a, b, y0, y1, kind in self.openings(face):
                if kind != 'panel':
                    continue
                self.assertTrue(low < y0 < y1 < high)
                over = ((front[:, 0] < b-1e-3) & (front[:, 3] > a+1e-3)
                        & (front[:, 1] < y1-1e-3) & (front[:, 4] > y0+1e-3))
                self.assertFalse(over.any(), (index, a, y0))
                for u in (a, b):
                    hit = (abs(sides[:, 0]-u) < 2e-3) & (sides[:, 1] <= y0+2e-3) & (sides[:, 4] >= y1-2e-3)
                    self.assertTrue(hit.any(), (index, u, y0))

    def test_materials_are_cool_and_sashes_light(self):
        """F7: cool render, dark blue panels, light multi-pane sashes, no warm plaster."""
        self.assertEqual(domovy.PLASTER, domovy.DOMOVY_RENDER)
        r, g, b = domovy.rgb(domovy.PANEL)
        self.assertGreater(b-r, 40)
        self.assertLess(max(r, g, b), 140)
        for name in ('PLASTER', 'REVEAL', 'SILL', 'STRING', 'SURROUND'):
            r, g, b = domovy.rgb(getattr(domovy, name))
            self.assertLessEqual(r-b, 0, name)
        for batch in self.batches:
            if batch['texture'] != 'Smichov/FacadeLime':
                continue
            c = batch['colors'][:, :3].astype(int)
            if batch['name'] == self.layer.lime(self.layer.side_door.face).name:
                c = c[:-len(self.layer.side_door.stone.points)]
            # Portal limestone is separate from the cool render. Verify its
            # exact palette before checking all remaining vertices as usual.
            if batch['name'] == self.layer.lime(self.layer.entrance()[0]).name:
                start, end = self.layer.portal_summary['spans']['lime']
                stone = {domovy.rgb(portal.JOINT), domovy.rgb(portal.STONE)}
                stone.update(domovy.rgb(domovy.tint(portal.STONE, scale)) for scale in (.78, .86, 1.04))
                self.assertEqual(set(map(tuple, c[start:end])), stone)
                c = np.concatenate((c[:start], c[end:]))
            light = c.min(1) > 150
            self.assertTrue((c[light, 0]-c[light, 2] <= 2).all(), batch['name'])
        # Below the main roof the remaining windows use the original light sashes.
        from street_sashes import INTERIOR_TILES

        glazing, = [b for b in self.batches if b['texture'] == 'Smichov/FacadeBays']
        p = glazing['positions'].reshape(-1, 4, 3)
        uv = glazing['uvs'].reshape(-1, 4, 2)
        # Match each quad's UV bounds to a window tile; the winding may reverse them.
        tiles = {tuple(np.round(np.r_[np.min(q, 0), np.max(q, 0)], 5)): t
                 for t in range(32) for q in [np.array(domovy.tile_uv('window', t))]}
        keys = [(tuple(np.round(np.r_[q.min(0), q.max(0)], 5)), pts[:, 1].max())
                for q, pts in zip(uv.astype(float), p.astype(float))]
        body = [tiles[k] for k, top in keys if k in tiles and top < 25.6]
        self.assertEqual(len(body), self.layer.report['punched windows'])
        self.assertEqual(set(body), set(domovy.SASH_TILES + INTERIOR_TILES))

    def test_street_sashes_keep_the_shell_and_lighting(self):
        from street_sashes import FACES, INTERIOR_TILES, room_params
        from EveningRooms.evening_rooms import tile_index

        previous = {b['name']: b for b in domovy.generate(fit_street_sashes=False)[0]}
        current = {b['name']: b for b in self.batches}
        self.assertEqual(previous.keys(), current.keys())
        east, glass = self.layer.plaster['east'].name, self.layer.glazing.name
        for name, batch in previous.items():
            if name == east:
                continue
            fields = ('positions', 'colors', 'normals', 'indices') if name == glass else (
                'positions', 'colors', 'normals', 'indices', 'uvs')
            for field in fields:
                np.testing.assert_array_equal(batch[field], current[name][field], err_msg=name)

        # Only the fitted sashes may change their atlas tile. Both emissive
        # occupancy and the screen state are the same after each tile swap.
        uv0, uv1 = previous[glass]['uvs'], current[glass]['uvs']
        changed = set(np.flatnonzero((uv0 != uv1).any(1)))
        self.assertGreaterEqual(len(changed), 80)
        fitted = set()
        for opening, tile, face, *_ in self.layer.street_windows:
            self.assertIn(face.index, FACES)
            pane = np.s_[opening.start:opening.end]
            if not np.array_equal(uv0[pane], uv1[pane]):
                fitted.update(range(opening.start, opening.end))
                used = int(tile_index(*uv1[pane].mean(0)))
                self.assertIn(used, INTERIOR_TILES)
                p = room_params(opening.tint, [tile, used])
                self.assertEqual(p['level'][0], p['level'][1])
                self.assertEqual(p['screen'][0], p['screen'][1])
        self.assertEqual(changed, fitted)

        def keys(b):
            i = b['indices']
            return set(zip(map(tuple, b['positions'][i].reshape(-1, 9)),
                           map(tuple, b['colors'][i].reshape(-1, 12))))

        old, new = previous[east], current[east]
        p = np.array([corners for corners, _ in keys(old) ^ keys(new)]).reshape(-1, 3)
        self.assertTrue(((p[:, 1] > 7.6) & (p[:, 1] < 12.6)).all())
        local = np.zeros(len(p), dtype=bool)
        for face in (self.layer.body[i] for i in FACES):
            u, d = face.local(p[:, 0], p[:, 2])
            local |= (u >= -.001) & (u <= face.length + .001) & (d >= .074) & (d <= .172)
        self.assertTrue(local.all())
        self.assertLessEqual(len(new['indices']) - len(old['indices']), 1800)

    def test_shell_render_has_no_warm_leak(self):
        """#127: the shell colour in buildings.py must match the cool infill."""
        old = warm_render_area('ddd7c9')
        new = warm_render_area(domovy.DOMOVY_RENDER)
        self.assertGreater(old['area'], 100)      # the detector sees the old leak
        self.assertLess(new['area'], .5)
        # The colour is assigned after every seeded draw, so geometry is unchanged.
        self.assertEqual(old['geometry'], new['geometry'])
        self.assertEqual(old['seeds'], new['seeds'])

    def test_committed_houses_pack_uses_the_cool_render(self):
        houses = [b for b in self.layer.houses if b['texture'] == 'Smichov/FacadeLime']
        warm = 0.
        for batch in houses:
            t = triangles(batch)
            near = sh.contains_xy(self.body.buffer(.3), t[:, :, 0].mean(1), t[:, :, 2].mean(1))
            c = batch['colors'][batch['indices'].reshape(-1, 3)[:, 0], :3].astype(int)
            hot = near & (c.min(1) > 170) & (c[:, 0]-c[:, 2] > 6)
            warm += np.linalg.norm(np.cross(t[hot, 1]-t[hot, 0], t[hot, 2]-t[hot, 0]), axis=1).sum()/2
        self.assertLess(warm, .5, 'Run buildings.py --mesh-only, then domovy.py')

    def test_visibility_table_is_current(self):
        import visibility
        self.assertEqual(visibility.text(visibility.survey()),
                         visibility.OUT.read_text(encoding='utf-8'), 'Run visibility.py')


if __name__ == '__main__':
    unittest.main()
