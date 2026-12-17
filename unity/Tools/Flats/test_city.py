"""Checks for the city furniture."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from furniture_check import FurnitureChecks, build_rec, manifest, region_hits, _cross, _dot, _sub
import city  # noqa: E402


class CityTests(FurnitureChecks, unittest.TestCase):
    MODULE = city
    GLOW_KEYS = {'desk'}

    def test_lamp_head_and_bulb(self):
        rec, a = build_rec(city, 'desk')
        glow = [c for c in rec.calls if 'glow' in c]
        self.assertEqual(len(glow), 1)
        self.assertEqual(tuple(round(v, 4) for v in glow[0][1]), a['lamp_bulb'])
        head, bulb = a['lamp_head'], a['lamp_bulb']
        self.assertGreater(head[1], 0.95)          # well above the desk top
        self.assertLess(head[1], bulb[1])          # the shade opens downward
        self.assertLess(a['lamp_aim'][1], -0.5)

    def test_camera_rests_on_the_inlay(self):
        rec, a = build_rec(city, 'desk')
        cx, cy, cz = a['camera_centre']
        body = [c for c in rec.calls if c[0] == 'box' and c[1] == (cx, cy, cz)]
        self.assertEqual(len(body), 1)
        plate = [b for b, c in zip(rec.boxes, rec.calls) if c[0] == 'box' and c[3] == city.CHROME
                 and abs(c[1][1] - (cy - 0.0345)) < 1e-9]
        self.assertEqual(len(plate), 1)
        self.assertAlmostEqual(plate[0][0][1], 0.763, places=6)

    def test_knee_space_under_desk(self):
        rec, _ = build_rec(city, 'desk')
        self.assertEqual(region_hits(rec, (-0.60, 0.02, -0.25), (0.15, 0.66, 0.25)), [])

    def test_chair_seat_and_open_back(self):
        rec, a = build_rec(city, 'chair')
        self.assertAlmostEqual(a['seat_top'][1], 0.4715)
        # Between seat and leg ring the chair is open.
        self.assertEqual(region_hits(rec, (-0.12, 0.28, -0.12), (0.12, 0.43, 0.12)), [])

    def test_bentwood_loop_meets_both_posts(self):
        from mesh import Mesh

        def rod_mesh(call):
            mesh = Mesh()
            mesh.rod(*call[1:])
            return mesh

        rec, _ = build_rec(city, 'chair')
        rods = [call for call in rec.calls if call[0] == 'rod']
        loop = [vertex for call in rods if call[3] == 0.011 for vertex in rod_mesh(call).vertices]
        posts = [rod_mesh(call) for call in rods if call[3] == 0.0155 and call[1][1] == 0.62]
        self.assertEqual(len(posts), 2)
        for post in posts:
            planes = []
            for triangle in post.triangles:
                a, b, c = (post.vertices[i] for i in triangle)
                planes.append((a, _cross(_sub(b, a), _sub(c, a))))
            self.assertTrue(any(
                all(_dot(_sub(vertex, a), normal) < -1e-12 for a, normal in planes)
                for vertex in loop
            ), 'the inner loop must penetrate the post')

    def test_books_stay_on_their_shelves(self):
        rec, _ = build_rec(city, 'bookcase')
        tops = [y + 0.0125 for y in (0.0925, 0.4925, 0.8925, 1.2925, 1.6925)]
        papers = [b for b, c in zip(rec.boxes, rec.calls) if c[0] in ('box', 'face') and c[-3 if c[0] == 'box' else -1] == 'paper']
        self.assertGreater(len(papers), 80)
        for lo, hi, label in papers:
            self.assertGreaterEqual(lo[0], -0.6025 - 1e-9, label)
            self.assertLessEqual(hi[0], 0.6025 + 1e-9, label)
            self.assertLessEqual(hi[2], 0.169 + 1e-9, label)
            shelf = max(t for t in tops if t <= lo[1] + 1e-6)
            nxt = [t - 0.025 for t in tops if t > shelf] or [2.1975]
            self.assertLessEqual(hi[1], nxt[0] + 1e-9, label)


if __name__ == '__main__':
    if '--manifest' in sys.argv:
        manifest(city)
    else:
        unittest.main()
