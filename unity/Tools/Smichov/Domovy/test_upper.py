"""Checks for the upper-floor geometry in upper.py (tasks 80-82).

    python3 -m unittest unity/Tools/Smichov/Domovy/test_upper.py -v
"""
import csv
import hashlib
from collections import defaultdict
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import domovy  # noqa: E402
import upper  # noqa: E402
from geometry import RES  # noqa: E402

EPS = 1e-3


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class UpperTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = {p: digest(p) for p in (RES / 'Houses.bytes', RES / 'Ground.bytes', domovy.PACK)}
        cls.layer = domovy.Layer()
        meshes = [*cls.layer.plaster.values(), cls.layer.glazing, cls.layer.paving, cls.layer.metal]
        cls.before = [len(m.points) for m in meshes]
        cls.up = upper.build(cls.layer)
        cls.after = [len(m.points) for m in meshes]
        cls.batch, = cls.up.batches()
        cls.p = cls.batch['positions'].astype(float)
        cls.body = sh.Polygon([f.a for f in cls.layer.body])
        cls.rows = upper.rows(cls.layer, cls.up.face)
        cls.crown = cls.layer.upper_walls[cls.up.attic.index][1]
        cls.groups = defaultdict(list)
        for part in cls.up.parts:
            cls.groups[part.group].append(part)

    def of(self, group, kind):
        return [p for p in self.groups[group] if p.kind == kind]

    def test_rails_have_visible_inner_faces(self):
        # A street-only view cannot catch a rail that disappears as seen
        # through a window. Verify each inward-facing quad in the export.
        n = self.up.face.n
        inward = -np.array([n[0], 0., n[1]])
        quads = self.p.reshape(-1, 4, 3)
        normals = self.batch['normals'].reshape(-1, 4, 3)
        mask = np.all(normals @ inward > .999, axis=1)
        centres = quads[mask].mean(axis=1)
        for part in self.up.parts:
            if part.kind not in ('post', 'handrail', 'panel') and part.group != 'terrace':
                continue
            expected = self.up.face.at((part.u0+part.u1)/2, (part.y0+part.y1)/2, part.d0)
            distance = np.linalg.norm(centres-expected, axis=1)
            self.assertEqual(int((distance < EPS).sum()), 1, (part, distance.min(initial=np.inf)))

    def balconies(self):
        return [g for g in self.groups if g not in ('terrace', 'attic')]

    # ------------------------------------------------------------ shell readings

    def test_measured_shell_values_still_hold(self):
        face, attic = self.up.face, self.up.attic
        self.assertEqual((face.index, attic.index), (17, 6))
        tops, bands = set(), set()
        for batch in self.layer.houses:
            if batch['texture'] != 'Smichov/FacadeLime':
                continue
            t = batch['positions'][batch['indices']].astype(float)
            c = t.mean(1)
            u, d = face.local(t[:, :, 0], t[:, :, 2])
            flat = (np.ptp(t[:, :, 1], 1) < 1e-4) & (u.min(1) > -.01) & (u.max(1) < face.length+.01)
            for i in np.flatnonzero(flat & (abs(c[:, 1]-upper.COPING_TOP) < 1e-3)):
                tops.add(round(float(d[i].max()), 3))
            u, d = attic.local(t[:, :, 0], t[:, :, 2])
            band = (np.ptp(d, 1) < 1e-4) & (abs(d[:, 0]-upper.ATTIC_COPING[1]) < 1e-3)
            for i in np.flatnonzero(band & (u.min(1) > -.01) & (u.max(1) < attic.length+.01)):
                bands.add((round(float(t[i, :, 1].min()), 3), round(float(t[i, :, 1].max()), 3)))
        self.assertIn(upper.COPING_REACH, tops)
        self.assertEqual(bands, {(upper.ATTIC_COPING[0], round(self.crown, 3))})
        self.assertAlmostEqual(self.layer.walls[face.index][1], 25.845, places=3)

    # ------------------------------------------------------------ 82 · alignment

    def test_stacks_align_with_window_axes(self):
        axes = np.array(self.rows[upper.GALLERY_ROW]['axes'])
        self.assertEqual(len(axes), 30)
        widths = {}
        for name, (first, last) in upper.STACKS.items():
            slabs = [p for g in self.balconies() if g.startswith(name)
                     for p in self.of(g, 'slab')]
            self.assertEqual(len(slabs), len(upper.STACK_ROWS))
            self.assertEqual(len({(s.u0, s.u1) for s in slabs}), 1, name)
            u0, u1 = slabs[0].u0, slabs[0].u1
            widths[name] = u1-u0
            # Exactly the chosen window axes are inside, and every slab end
            # keeps a sash and its trim clear of the side rail.
            inside = np.flatnonzero((axes > u0) & (axes < u1))
            self.assertEqual(list(inside), list(range(first, last+1)), name)
            self.assertGreater(abs(axes[:, None]-[u0, u1]).min(), domovy.WINDOW_WIDTH/2+.07+upper.POST)
            for s in slabs:
                row = int(s.group.split('-')[1])
                self.assertAlmostEqual(s.y1, self.rows[row]['floor'], places=3)
                # The slab sits in the spandrel: above the head trim below.
                self.assertGreater(s.y0, self.rows[row-1]['head']-.2+.07)
        self.assertGreater(abs(widths['north']-widths['south']), 1.5)
        gallery, = self.of('gallery', 'slab')
        self.assertAlmostEqual(gallery.y1, self.rows[5]['floor'], places=3)
        self.assertAlmostEqual(gallery.u0, min(w for w in (s.u0 for g in self.balconies()
                                                             for s in self.of(g, 'slab'))), places=3)
        self.assertAlmostEqual(gallery.u1, max(s.u1 for g in self.balconies()
                                               for s in self.of(g, 'slab')), places=3)
        self.assertLess(gallery.u1, self.up.face.length-.2+EPS)

    def test_roof_edge_and_terrace_rail_sit_on_the_shell(self):
        roof, = self.of('attic', 'roof')
        self.assertAlmostEqual(roof.y1, self.crown, places=3)
        self.assertEqual(roof.y0, upper.ATTIC_COPING[0])
        self.assertEqual((roof.d0, roof.d1), (0., upper.ROOF_REACH))
        self.assertAlmostEqual(roof.u1-roof.u0, self.up.attic.length+2*upper.ROOF_END, places=3)
        for post in self.of('terrace', 'post'):
            self.assertEqual(post.y0, upper.COPING_TOP)
            self.assertGreaterEqual(post.d0, 0.)
            self.assertLessEqual(post.d1, upper.COPING_REACH)

    # ------------------------------------------------------------ 82 · rails

    def test_rail_supports_and_end_caps(self):
        for group in [*self.balconies(), 'terrace']:
            posts, rails = self.of(group, 'post'), self.of(group, 'handrail')
            if group == 'terrace':
                floor, u0, u1, front = upper.COPING_TOP, .3, self.up.face.length-.3, None
            else:
                slab, = self.of(group, 'slab')
                floor, u0, u1, front = slab.y1, slab.u0, slab.u1, slab.d1
            top = floor+upper.RAIL
            main = max(rails, key=lambda r: r.u1-r.u0)
            self.assertEqual((main.u0, main.u1), (round(u0, 4), round(u1, 4)), group)
            self.assertAlmostEqual(main.y1, top, places=3)
            along = sorted((p for p in posts if abs(p.d1-main.d1) < EPS), key=lambda p: p.u0)
            # Posts start and end flush with the rail and are evenly spaced.
            self.assertAlmostEqual(along[0].u0, u0, places=3)
            self.assertAlmostEqual(along[-1].u1, u1, places=3)
            gaps = np.diff([p.u0 for p in along])
            self.assertLessEqual(gaps.max(), upper.POST_SPACING+EPS, group)
            self.assertLess(np.ptp(gaps), EPS, group)
            for p in posts:
                self.assertAlmostEqual(p.y0, floor, places=3, msg=group)     # grounded
                self.assertAlmostEqual(p.y1, main.y0, places=3, msg=group)   # carries the rail
                if front is not None:
                    self.assertTrue(u0-EPS <= p.u0 and p.u1 <= u1+EPS and 0 <= p.d0 and p.d1 <= front+EPS)
            caps = self.of(group, 'cap')
            self.assertEqual(len(caps), 2, group)
            if group == 'terrace':
                for cap, end in zip(sorted(caps, key=lambda c: c.u0), (u0, u1)):
                    self.assertTrue(cap.u0 < end < cap.u1 or abs(cap.u0-end) < .02 or abs(cap.u1-end) < .02)
                    self.assertTrue(cap.y0 < main.y0 and cap.y1 > main.y1)
                continue
            returns = [r for r in rails if r is not main and r.d0 < .2]
            self.assertEqual(len(returns), 2, group)
            for cap in caps:
                # Wall plate on the render face, at handrail height, in line with a return.
                self.assertAlmostEqual(cap.d0, upper.WALL, places=3)
                self.assertAlmostEqual(cap.y1, top, places=3)
                ret, = [r for r in returns if r.u0 >= cap.u0 and r.u1 <= cap.u1]
                self.assertAlmostEqual(ret.d0, cap.d1, places=3)
                self.assertAlmostEqual(ret.d1, main.d0, places=3)
            for panel in self.of(group, 'panel'):
                self.assertGreaterEqual(panel.y0, floor+upper.PANEL_GAP-EPS)
                self.assertLessEqual(panel.y1, main.y0)

    def test_freestanding_rail_parts_are_closed_from_behind(self):
        # The mesh is single-sided and culled: a rail seen from the terrace or
        # the balcony needs its own back face. Wall-backed parts keep none.
        rail = [p for p in self.up.parts if p.kind in ('post', 'handrail', 'panel')]
        self.assertTrue(rail)
        self.assertTrue(all(p.back for p in rail))
        terrace_caps = self.of('terrace', 'cap')
        self.assertTrue(terrace_caps and all(p.back for p in terrace_caps))
        for part in self.up.parts:
            if part.kind in ('slab', 'roof') or (part.kind == 'cap' and part.group != 'terrace'):
                self.assertFalse(part.back, part)
        # Each back face points at the wall: count wall-facing triangles.
        face = self.up.face
        inward = -np.array([face.n[0], 0., face.n[1]])
        b = self.batch
        n = b['normals'][b['indices']].astype(float).mean(1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        facing = int((n @ inward > .99).sum())
        body_backs = sum(p.back for p in self.up.parts if p.wall == 'body')
        self.assertGreaterEqual(facing, 2*body_backs)

    def test_few_repeating_parts(self):
        kinds = {p.kind for p in self.up.parts}
        self.assertEqual(kinds, {'slab', 'post', 'handrail', 'panel', 'cap', 'roof'})
        sections = {(round(p.u1-p.u0, 3), round(p.d1-p.d0, 3)) for p in self.up.parts if p.kind == 'post'}
        self.assertEqual(sections, {(upper.POST, upper.POST)})
        self.assertEqual(len(self.balconies()), 2*len(upper.STACK_ROWS)+1)

    # ------------------------------------------------------------ 82 · clearance

    def test_clearance_over_paths_and_lawn(self):
        ground = self.layer.ground
        y, kind = ground.height(self.p[:, 0], self.p[:, 2])
        # Below the main roof every vertex is over baked ground.
        self.assertTrue((kind >= 0)[self.p[:, 1] < upper.COPING_TOP].all())
        lift = (self.p[:, 1]-y)[kind >= 0]
        self.assertGreater(lift.min(), domovy.HEADROOM)
        low = min(p.y0 for p in self.up.parts)
        print(f'\nLowest part {low:.2f} m, at least {lift.min():.2f} m above the ground below it')
        # No part reaches further out than a balcony.
        out = sh.distance(sh.points(self.p[:, 0], self.p[:, 2]), self.body)
        self.assertLessEqual(out.max(), upper.DEPTH+EPS)
        # Every walk near the block passes under the balconies with headroom.
        foot = sh.union_all([sh.Polygon([self.up.face.xz(p.u0, p.d0), self.up.face.xz(p.u1, p.d0),
                                         self.up.face.xz(p.u1, p.d1), self.up.face.xz(p.u0, p.d1)])
                             for p in self.up.parts if p.kind == 'slab'])
        with (RES.parent / 'Crowd/Promenades.csv').open(encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        under = 0
        for r in rows:
            a, b = (float(r['x0']), float(r['z0'])), (float(r['x1']), float(r['z1']))
            walk = sh.LineString([a, b]) if a != b else sh.Point(a)
            if not walk.intersects(foot):
                continue
            under += 1
            piece = walk.intersection(foot)
            pts = np.asarray([q for g in sh.get_parts(piece) for q in g.coords])
            yy, _ = ground.height(pts[:, 0], pts[:, 1])
            self.assertGreater(low-yy.max(), domovy.HEADROOM, r)
        print(f'{under} promenade segments pass under the balconies')

    # ------------------------------------------------------------ 82 · envelope

    def test_contact_and_roof_envelope_unchanged(self):
        # Reversible: the layer and every committed pack are untouched.
        self.assertEqual(self.before, self.after)
        self.assertEqual(self.packs, {p: digest(p) for p in self.packs})
        again, = upper.build(self.layer).batches()
        for key in ('positions', 'normals', 'colors', 'indices'):
            np.testing.assert_array_equal(again[key], self.batch[key])
        p = self.p
        pts = sh.points(p[:, 0], p[:, 2])
        edge = sh.distance(pts, self.body.exterior)
        inside = sh.contains_xy(self.body, p[:, 0], p[:, 2])
        # Below the main roof nothing enters the building.
        below = p[:, 1] < upper.COPING_TOP - EPS
        self.assertTrue((~inside | (edge < .002))[below].all())
        # Nothing rises above the attic roof, and above the main roof nothing
        # reaches past the existing coping in plan.
        self.assertLessEqual(p[:, 1].max(), self.crown+1e-4)
        above = p[:, 1] > self.layer.walls[self.up.face.index][1]+EPS
        self.assertTrue(((edge <= upper.COPING_REACH+EPS) | inside)[above].all())
        # The attic slab stays outside the attic wall plane.
        self.assertTrue(all(q.d0 >= 0 for q in self.up.parts if q.kind == 'roof'))

    def test_winding_and_budget(self):
        b = self.batch
        t = b['positions'][b['indices']].astype(float)
        cross = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        normal = b['normals'][b['indices']].sum(1)
        self.assertTrue((np.einsum('ij,ij->i', cross, normal) > 0).all())
        self.assertGreater(np.linalg.norm(cross, axis=1).min(), 1e-7)
        self.assertLess(len(b['positions']), 65535)
        self.assertLess(len(b['indices']), 8000)
        self.assertEqual(b['texture'], '')
        print(f"\n{len(b['indices'])} triangles, {len(self.up.parts)} parts")

    # ------------------------------------------------------------ 81 · attic glazing

    def test_production_ribbon_replaces_the_whole_punched_row(self):
        lim = upper.attic_limits(self.layer)
        attic = self.up.attic
        # Only the ribbon and mullions occupy the attic wall below its coping.
        for q in self.up.parts:
            if q.wall == 'attic':
                self.assertGreaterEqual(q.y0, upper.ATTIC_COPING[0])
        batches, layer = domovy.generate()
        g, = [b for b in batches if b['texture'] == 'Smichov/FacadeBays']
        q = g['positions'][g['indices']].astype(float).reshape(-1, 6, 3)
        u, d = attic.local(q[:, :, 0], q[:, :, 2])
        on = (abs(d-domovy.GLASS) < 1e-3).all(1) & (u.min(1) > -EPS) & (u.max(1) < attic.length+EPS)
        on &= q[:, :, 1].min(1) > 25.8
        # Exact production geometry. Catch leftover punched panes, omitted
        # railings, or a duplicate set of mullions in the metalwork.
        self.assertEqual(len(upper.conflicts(layer)), 28)
        glass, frame = upper.ribbon(layer)
        expected = glass.export()
        np.testing.assert_array_equal(q[on].reshape(-1, 3, 3),
                                      expected['positions'][expected['indices']])
        metal, = [b for b in batches if not b['texture'] and b['mode'] == 'solid']
        upper_metal = metal['positions'][layer.upper_start:-len(layer.side_door.metal.points)]
        np.testing.assert_array_equal(upper_metal,
                                      np.concatenate([self.batch['positions'], frame.export()['positions']]))
        for mesh, depth in ((glass, (domovy.GLASS, domovy.GLASS)), (frame, (0., .09))):
            p = np.asarray(mesh.points)
            u, d = attic.local(p[:, 0], p[:, 2])
            self.assertGreaterEqual(d.min(), depth[0]-1e-6)
            self.assertLessEqual(d.max(), depth[1]+1e-6)
            self.assertGreaterEqual(u.min(), lim['ribbon']['u'][0]-.031)
            self.assertLessEqual(u.max(), lim['ribbon']['u'][1]+.031)
            self.assertGreaterEqual(p[:, 1].min(), lim['ribbon']['y'][0]-.061)
            self.assertLessEqual(p[:, 1].max(), lim['ribbon']['y'][1])
        self.assertLess(lim['ribbon']['y'][1], upper.ATTIC_COPING[0])


if __name__ == '__main__':
    unittest.main()
