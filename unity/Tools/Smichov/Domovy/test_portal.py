"""Checks for the stone-clad main entrance portal (tasks 77–79).

    python3 -m unittest discover -s unity/Tools/Smichov/Domovy -p 'test_portal.py' -v

Checks the production layer. The offline views use the numpy rasterizer in views.py.
"""
import hashlib
import math
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import domovy  # noqa: E402
import portal as P  # noqa: E402


def local(face, p):
    along, depth = face.local(p[:, 0], p[:, 2])
    return along, depth


class Portal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches, cls.layer = domovy.generate()
        cls.summary = cls.layer.portal_summary
        cls.face, cls.u = cls.layer.entrance()
        cls.ground, _ = cls.layer.foot(cls.face, cls.u)
        spans = cls.summary['spans']
        layer = cls.layer
        cls.parts = {}
        for key, mesh in (('lime', layer.lime(cls.face)), ('glazing', layer.glazing), ('metal', layer.metal)):
            a, b = spans[key]
            idx = np.asarray(mesh.indices, int)
            idx = idx[(idx.min(1) >= a) & (idx.max(1) < b)]
            cls.parts[key] = dict(points=np.asarray(mesh.points, float), indices=idx,
                                  colors=np.asarray(mesh.colors, int), span=(a, b))

    def vertices(self, key=None):
        keys = [key] if key else list(self.parts)
        return np.concatenate([self.parts[k]['points'][slice(*self.parts[k]['span'])] for k in keys])

    # -- 77 · placement and the present entrance

    def test_present_entrance_and_threshold_are_kept(self):
        self.assertEqual(self.layer.report['main entrance'], dict(face=10, u=7.12, ground=6.074))
        self.assertEqual(self.layer.report['threshold m²'], [7.3, 4.62])
        self.assertEqual(self.layer.report['punched windows'], 925)
        # The two original thresholds keep their exact little-endian float32 positions.
        paving, = [b for b in self.batches if b['texture'].endswith('Setts')]
        original = paving['positions'][:-len(self.layer.side_door.paving.points)]
        digest = hashlib.sha256(original.astype('<f4').tobytes()).hexdigest()
        self.assertEqual(digest, '7f64102cf96a3b97406fc4def551066bb6585ae26ed304ddc1b7be81c41ad1b4')
        # The door glass keeps its opening and axis.
        g = self.parts['glazing']
        p = g['points'][g['span'][0]:g['span'][0]+4]
        along, depth = local(self.face, p)
        np.testing.assert_allclose(depth, P.DOOR_D, atol=1e-6)
        self.assertAlmostEqual(p[:, 1].min()-self.ground, -.03, places=3)
        self.assertAlmostEqual(along.min()-self.u, -P.DOOR_HALF, places=3)
        self.assertAlmostEqual(along.max()-self.u, P.DOOR_HALF, places=3)
        self.assertAlmostEqual(p[:, 1].max()-self.ground, P.DOOR_TOP, places=3)

    def test_no_canopy_and_nothing_outside_the_wall_zone(self):
        p = self.vertices()
        along, depth = local(self.face, p)
        self.assertLessEqual(depth.max(), P.FRONT+P.INK_D+1e-6)
        self.assertGreaterEqual(depth.min(), P.DOOR_D-1e-6)
        low = p[:, 1]-self.ground < domovy.HEADROOM
        self.assertLessEqual(depth[low].max(), domovy.HUG+1e-6)
        self.assertFalse(any('Domovy' in b['name'] and 'canopy' in b['name'] for b in self.batches))
        # Everything sits on this face of the central bar.
        self.assertTrue(((along > 0) & (along < self.face.length)).all())

    def test_recessed_header_light(self):
        # The lamp is in Fixtures for LampField registration. Compare the
        # actual packed vertices to the transom and stone in this layer.
        centre = self.face.at(self.u, self.ground+P.DOOR_TOP-.024, .126)
        nearby = {}
        for batch in domovy.read_pack(domovy.RES / 'Fixtures.bytes'):
            p = batch['positions'].astype(float)
            hit = np.linalg.norm(p-centre, axis=1) < .45
            if hit.any():
                along, depth = local(self.face, p[hit])
                self.assertNotIn(batch['mode'], nearby)
                nearby[batch['mode']] = np.column_stack((along-self.u, p[hit, 1]-self.ground, depth))
                if batch['mode'] == 'unlit':
                    self.assertTrue((batch['colors'][hit] == [255, 243, 212, 255]).all())
                    self.assertTrue((batch['normals'][hit, 1] < -.5).all())
        self.assertEqual(set(nearby), {'solid', 'unlit'})
        case, lens = nearby['solid'], nearby['unlit']
        self.assertEqual(len(lens), 4)
        np.testing.assert_allclose(case.min(0), [-.4, P.DOOR_TOP-.048, .100], atol=2e-5)
        np.testing.assert_allclose(case.max(0), [.4, P.DOOR_TOP, P.FRONT-.003], atol=2e-5)
        np.testing.assert_allclose(lens.min(0), [-.36, P.DOOR_TOP-.048, .120], atol=2e-5)
        np.testing.assert_allclose(lens.max(0), [.36, P.DOOR_TOP-.011, .144], atol=2e-5)

        # The open back and top must be closed by real faces. Test coverage
        # across the full width, including the joint at the middle stile.
        for key, axis, plane, low, high in (('metal', 2, .100, P.DOOR_TOP-.048, P.DOOR_TOP),
                                             ('lime', 1, P.DOOR_TOP, .100, .152)):
            part = self.parts[key]
            p = part['points']
            along, depth = local(self.face, p)
            tri = np.column_stack((along-self.u, p[:, 1]-self.ground, depth))[part['indices']]
            on = np.abs(tri[:, :, axis]-plane).max(1) < 1e-6
            support = sh.union_all(sh.polygons(tri[on][:, :, [0, 3-axis]]))
            self.assertTrue(support.buffer(1e-6).covers(sh.box(-.4, low, .4, high)), key)

    def test_portal_clears_the_shell_windows(self):
        half, top = self.summary['half'], self.summary['top']
        for a, b, y0, y1 in P.panes(self.layer, self.face):
            # Sills reach 7 cm past each pane and 6.5 cm below it.
            overlap_u = a-.07 < self.u+half and b+.07 > self.u-half
            overlap_y = y0-.065 < self.ground+top+.025 and y1 > self.ground
            self.assertFalse(overlap_u and overlap_y, (a, b, y0, y1))

    def test_feet_reach_the_paving(self):
        g = self.parts['lime']
        p = g['points'][slice(*g['span'])]
        along, depth = local(self.face, p)
        for side in (-1, 1):
            for edge in (P.DOOR_HALF, self.summary['half']):
                at = abs(along-(self.u+side*edge)) < 1e-3
                bottom = p[at, 1].min()
                x, z = self.face.xz(self.u+side*edge, P.FRONT)
                y, _ = self.layer.ground.height([x], [z])
                self.assertLessEqual(bottom, y[0]-.04, (side, edge))
                self.assertGreater(bottom, y[0]-.2, (side, edge))

    # -- 78 · reveals, glazing, metal and stair glass

    def test_door_reveal_and_hardware(self):
        g = self.parts['lime']
        p = g['points'][slice(*g['span'])]
        along, depth = local(self.face, p)
        x, y = along-self.u, p[:, 1]-self.ground
        # Both jambs and the soffit line the opening from the glass to the stone face.
        for side in (-1, 1):
            at = abs(x-side*P.DOOR_HALF) < 1e-4
            self.assertAlmostEqual(depth[at].min(), P.DOOR_D, places=4)
            self.assertAlmostEqual(depth[at].max(), P.FRONT, places=4)
        head = abs(y-P.DOOR_TOP) < 1e-4
        self.assertAlmostEqual(depth[head].min(), P.DOOR_D, places=4)
        # Pulls at the meeting stiles and a call button on the right jamb,
        # all between 0.8 and 1.5 m, none deeper than domovy.HUG.
        m = self.parts['metal']
        q = m['points'][slice(*m['span'])]
        along, depth = local(self.face, q)
        x, y = along-self.u, q[:, 1]-self.ground
        hardware = np.flatnonzero((depth > .158) & (y < 2.5))
        for offset in (-.135, .135, 1.16):
            near = hardware[abs(x[hardware]-offset) < .04]
            self.assertTrue(len(near), offset)
            self.assertTrue(((y[near] > .8) & (y[near] < 1.5)).all(), offset)

    def test_stair_glass_where_supported(self):
        stairs = self.summary['stairs']
        # Both window columns above the doorway qualify; the next ones are >2 m away.
        self.assertEqual(len(stairs), 2)
        for s in stairs:
            self.assertEqual(s['panes'], 5)
            self.assertLess(abs((s['u0']+s['u1'])/2), P.STAIR_REACH)
            self.assertAlmostEqual(s['bottom'], self.summary['top']+.025, places=3)
            self.assertLess(s['top']+self.ground, self.layer.walls[self.face.index][1])
        # Spandrel glass never covers a sash pane.
        g = self.parts['glazing']
        p = g['points'][g['span'][0]+4:g['span'][1]]
        along, depth = local(self.face, p)
        self.assertTrue(np.allclose(depth, P.STAIR_D, atol=1e-4))
        quads = np.stack([along, p[:, 1]], 1).reshape(-1, 4, 2)
        glass = sh.box(quads[:, :, 0].min(1), quads[:, :, 1].min(1), quads[:, :, 0].max(1), quads[:, :, 1].max(1))
        sashes = sh.union_all([sh.box(a, y0, b, y1) for a, b, y0, y1 in P.panes(self.layer, self.face)
                               if y0 > self.ground + 3])
        self.assertLess(sh.area(sh.intersection(glass, sashes)).sum(), 1e-6)
        # Frames are dark blue.
        m = self.parts['metal']
        colors = {tuple(c[:3]) for c in m['colors'][slice(*m['span'])]}
        self.assertIn(tuple(bytes.fromhex(P.BLUE)), colors)

    # -- 79 · lettering and views

    def test_letters_spell_the_name_in_dark_capitals(self):
        letters = self.summary['letters']
        name = domovy.feature('complex')[0]['tags']['name'].upper().replace(' ', '')
        self.assertEqual(''.join(item['letter'] for item in letters), name)
        half, top = self.summary['half'], self.summary['top']
        cap = self.summary['cap_height']
        self.assertGreaterEqual(cap, .19)
        gaps = [b['u0']-a['u1'] for a, b in zip(letters, letters[1:])]
        word = max(range(len(gaps)), key=gaps.__getitem__)
        self.assertEqual(word, 5)          # between ŽENSKÉ and DOMOVY
        within = [g for i, g in enumerate(gaps) if i != word]
        self.assertGreater(min(within), .25*cap)      # letters never touch
        self.assertLess(max(within)-min(within), 1e-6)  # even tracking
        self.assertGreater(gaps[word], 1.5*min(within))
        for item in letters:
            self.assertGreater(item['u0'], -half+P.MARGIN-1e-6)
            self.assertLess(item['u1'], half-P.MARGIN+1e-6)
            self.assertGreater(item['y0'], P.LINTEL)
            self.assertLess(item['y1'], top-.05)
        # Raised faces: dark, facing out, 14 islands (12 capitals, caron, acute).
        m = self.parts['metal']
        idx = m['indices']
        t = m['points'][idx]
        _, depth = local(self.face, t.reshape(-1, 3))
        depth = depth.reshape(-1, 3)
        ink = np.all(abs(depth-(P.FRONT+P.INK_D)) < 1e-4, axis=1)
        self.assertTrue((m['colors'][idx[ink, 0], :3] == np.frombuffer(bytes.fromhex(P.INK), np.uint8)).all())
        normals = np.cross(t[ink, 1]-t[ink, 0], t[ink, 2]-t[ink, 0])
        self.assertTrue((normals[:, [0, 2]] @ self.face.n > 0).all())
        along, _ = local(self.face, t[ink].reshape(-1, 3))
        shapes = sh.polygons(np.round(np.stack([along.reshape(-1, 3), t[ink, :, 1]], 2), 5))
        self.assertEqual(len(sh.get_parts(sh.union_all(shapes))), 14)

    def views(self):
        if not hasattr(type(self), '_views'):
            import views
            c = self.face.xz(self.u)
            scene = [dict(b, indices=b['idx']) for b in views.crop(self.layer.houses + self.batches, c[0], c[1], 25)]
            out = {}
            for name, distance, angle in (('front', 9., 0.), ('oblique left', 9., -45.), ('oblique right', 9., 45.)):
                t = math.radians(angle)
                direction = self.face.n*math.cos(t) + self.face.t*math.sin(t)
                e = self.face.xz(self.u) + distance*direction
                y, _ = self.layer.ground.height([e[0]], [e[1]])
                yaw = math.degrees(math.atan2(-direction[0], -direction[1]))
                cam = views.camera([e[0], y[0]+1.6, e[1]], yaw, 12., 60., (640, 480))
                image, depth = views.render(cam, scene)
                out[name] = cam, image, depth
            type(self)._views = out
        return type(self)._views

    def project(self, cam, point):
        rel = np.asarray(point) - cam['eye']
        z = rel @ cam['fwd']
        W, H = cam['size']
        return W/2 + cam['f']*(rel @ cam['right'])/z, H/2 - cam['f']*(rel @ cam['up'])/z, z

    def test_views_read_the_name_left_to_right(self):
        """Front and both 45° views from 9 m: every letter in frame, unoccluded and legible."""
        d = P.FRONT + P.INK_D
        for name, (cam, image, depth) in self.views().items():
            xs = []
            for item in self.summary['letters']:
                corners = [self.project(cam, self.face.at(self.u+uu, self.ground+yy, d))
                           for uu in (item['u0'], item['u1']) for yy in (item['y0'], item['y1'])]
                cx = np.mean([c[0] for c in corners])
                cy = np.mean([c[1] for c in corners])
                height = max(c[1] for c in corners) - min(c[1] for c in corners)
                xs.append((min(c[0] for c in corners), max(c[0] for c in corners)))
                self.assertTrue(0 < cx < 640 and 0 < cy < 480, (name, item['letter']))
                self.assertGreater(height, 10, (name, item['letter']))
                # Unoccluded: the depth buffer at the box has the lettering or the stone just behind it.
                x0, x1 = sorted(int(c[0]) for c in corners[::3])
                y0, y1 = sorted(int(c[1]) for c in corners[:2])
                z = np.mean([c[2] for c in corners])
                patch = depth[y0:y1+1, x0:x1+1]
                self.assertLess(abs(np.median(patch)-z), .1, (name, item['letter']))
                # Dark strokes against light stone.
                lum = image[y0:y1+1, x0:x1+1].mean(2)
                light, dark = np.percentile(lum, 90), lum.min()
                self.assertLess(dark, .5*light, (name, item['letter'], dark, light))
            # Reading order is left to right on screen with clear space between letters.
            for (a0, a1), (b0, b1) in zip(xs, xs[1:]):
                self.assertGreater(b0-a1, 1., name)

    def test_clear_approach_along_the_path(self):
        path, = [w for w in domovy.feature('courtyard path') if w['id'] == 377460101]
        line = sh.LineString(path['xz'])
        samples = sh.line_interpolate_point(line, -np.linspace(.2, 3., 29))
        px, pz = sh.get_x(samples), sh.get_y(samples)
        track, _ = self.face.local(px, pz)
        self.assertLess(abs(track-self.u).max(), .25)
        # Nothing of the portal stands in the walking corridor below head height.
        p = self.vertices()
        along, depth = local(self.face, p)
        corridor = (abs(along-self.u) < 1.6) & (p[:, 1]-self.ground < domovy.HEADROOM)
        self.assertLessEqual(depth[corridor].max(), domovy.HUG+1e-6)
        # From the front view the door glass fills the middle of the opening.
        cam, image, depth_buffer = self.views()['front']
        x, y, z = self.project(cam, self.face.at(self.u-.6, self.ground+1.8, P.DOOR_D))
        self.assertLess(abs(depth_buffer[int(y), int(x)]-z), .05)


if __name__ == '__main__':
    unittest.main()
