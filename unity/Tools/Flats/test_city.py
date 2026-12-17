"""Checks for city.py with an independent recording stub: python3 -I -B -m unittest discover -s unity/Tools/Flats -p "test_city.py"."""
# ---- independent recording stub (no shared writer, no imports from other modules)
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MATERIALS = {'paint', 'wood', 'metal', 'fabric', 'ceramic', 'paper', 'glass', 'glow'}
COLOR = re.compile(r'^#[0-9a-f]{6}$')
OVAL_TRIS = 480       # assumed writer tessellation of one ellipsoid
BEVEL_TRIS = 44       # assumed writer cost of one bevelled box


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _yaw(p, turn):
    t = math.radians(turn)
    return (p[0] * math.cos(t) + p[2] * math.sin(t), p[1], -p[0] * math.sin(t) + p[2] * math.cos(t))


class Recorder:
    """Records calls and derives bounds, triangle estimates and planar faces."""

    def __init__(self):
        self.calls = []
        self.lo = [math.inf] * 3
        self.hi = [-math.inf] * 3
        self.tris = 0
        self.planes = []   # (normal, offset, points, label)
        self.boxes = []    # per-primitive AABBs (lo, hi, label)

    def _grow(self, pts, label):
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        for i in range(3):
            self.lo[i] = min(self.lo[i], lo[i])
            self.hi[i] = max(self.hi[i], hi[i])
        self.boxes.append((lo, hi, label))

    def _check(self, color, material):
        assert COLOR.match(color), color
        assert material in MATERIALS, material

    def _plane(self, pts, normal, label):
        self.planes.append((normal, _dot(normal, pts[0]), pts, label))

    def box(self, center, size, color, material='paint', turn=0, radius=0):
        self._check(color, material)
        assert min(size) > 0 and radius >= 0 and 2 * radius <= min(size) + 1e-9, (size, radius)
        label = 'box#%d' % len(self.calls)
        self.calls.append(('box', tuple(center), tuple(size), color, material, turn, radius))
        hx, hy, hz = (s / 2 for s in size)
        corners = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    p = _yaw((sx * hx, sy * hy, sz * hz), turn)
                    corners[sx, sy, sz] = (center[0] + p[0], center[1] + p[1], center[2] + p[2])
        self._grow(list(corners.values()), label)
        self.tris += BEVEL_TRIS if radius > 0 else 12
        for axis in range(3):
            for s in (-1, 1):
                quad = []
                for a in (-1, 1):
                    for b in ((-1, 1) if a < 0 else (1, -1)):
                        k = [0, 0, 0]
                        k[axis] = s
                        k[(axis + 1) % 3] = a
                        k[(axis + 2) % 3] = b
                        quad.append(corners[tuple(k)])
                n = [0.0, 0.0, 0.0]
                n[axis] = float(s)
                self._plane(quad, _yaw(tuple(n), turn), label)

    def rod(self, a, b, r, color, material='metal', sides=12, top=None):
        self._check(color, material)
        top = r if top is None else top
        assert r > 0 and top > 0 and sides >= 3
        label = 'rod#%d' % len(self.calls)
        self.calls.append(('rod', tuple(a), tuple(b), r, color, material, sides, top))
        d = _unit(_sub(b, a))
        u = _unit(_cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)))
        v = _cross(d, u)
        pts = []
        for end, rad, sign in ((a, r, -1), (b, top, 1)):
            ring = [tuple(end[i] + rad * (math.cos(2 * math.pi * k / sides) * u[i]
                                          + math.sin(2 * math.pi * k / sides) * v[i]) for i in range(3))
                    for k in range(sides)]
            pts += ring
            self._plane(ring, tuple(sign * c for c in d), label)
        ext = [[e[i] - rad * math.sqrt(max(0.0, 1 - d[i] ** 2)), e[i] + rad * math.sqrt(max(0.0, 1 - d[i] ** 2))]
               for e, rad in ((a, r), (b, top)) for i in range(3)]
        lo = [min(ext[i][0], ext[3 + i][0]) for i in range(3)]
        hi = [max(ext[i][1], ext[3 + i][1]) for i in range(3)]
        self._grow([tuple(lo), tuple(hi)], label)
        self.tris += 4 * sides - 4

    def oval(self, center, radii, color, material='fabric', turn=0):
        self._check(color, material)
        assert min(radii) > 0
        label = 'oval#%d' % len(self.calls)
        self.calls.append(('oval', tuple(center), tuple(radii), color, material, turn))
        t = math.radians(turn)
        hx = math.hypot(radii[0] * math.cos(t), radii[2] * math.sin(t))
        hz = math.hypot(radii[0] * math.sin(t), radii[2] * math.cos(t))
        self._grow([(center[0] - hx, center[1] - radii[1], center[2] - hz),
                    (center[0] + hx, center[1] + radii[1], center[2] + hz)], label)
        self.tris += OVAL_TRIS

    def face(self, points, color, material='paint'):
        self._check(color, material)
        pts = [tuple(p) for p in points]
        assert len(pts) in (3, 4), len(pts)
        label = 'face#%d' % len(self.calls)
        self.calls.append(('face', tuple(pts), color, material))
        n = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
        assert _dot(n, n) > 1e-14, 'degenerate face'
        n = _unit(n)
        for p in pts[3:]:
            assert abs(_dot(n, _sub(p, pts[0]))) < 1e-6, 'non-planar quad'
        if len(pts) == 4:  # convex: every corner turns the same way as the normal
            for i in range(4):
                c = _cross(_sub(pts[(i + 1) % 4], pts[i]), _sub(pts[(i + 2) % 4], pts[(i + 1) % 4]))
                assert _dot(c, n) > -1e-12, 'concave quad'
        self._grow(pts, label)
        self._plane(pts, n, label)
        self.tris += len(pts) - 2


def _clip(subject, clipper):
    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-12

    def meet(p, q, a, b):
        x1, y1, x2, y2 = p[0], p[1], q[0], q[1]
        x3, y3, x4, y4 = a[0], a[1], b[0], b[1]
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-18:
            return q
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    out = subject
    for i in range(len(clipper)):
        a, b = clipper[i], clipper[(i + 1) % len(clipper)]
        src, out = out, []
        for j in range(len(src)):
            p, q = src[j], src[(j + 1) % len(src)]
            if inside(q, a, b):
                if not inside(p, a, b):
                    out.append(meet(p, q, a, b))
                out.append(q)
            elif inside(p, a, b):
                out.append(meet(p, q, a, b))
        if not out:
            return []
    return out


def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def coplanar_overlaps(rec, offset_tol=2e-4, min_area=2e-6):
    """Pairs of same-facing planar faces on one plane that overlap: z-fighting."""
    groups = {}
    for n, d, pts, label in rec.planes:
        groups.setdefault((round(n[0], 3), round(n[1], 3), round(n[2], 3)), []).append((d, pts, label, n))
    found = []
    for faces in groups.values():
        faces.sort(key=lambda f: f[0])
        for i, (d, pts, label, n) in enumerate(faces):
            u = _unit(_cross(n, (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0)))
            v = _cross(n, u)

            def flat(ps):
                poly = [(_dot(p, u), _dot(p, v)) for p in ps]
                return poly if _area(poly) > 0 else poly[::-1]
            a = flat(pts)
            for d2, pts2, label2, _n in faces[i + 1:]:
                if d2 - d > offset_tol:
                    break
                if label2 == label:
                    continue
                inter = _clip(a, flat(pts2))
                if len(inter) >= 3 and abs(_area(inter)) > min_area:
                    found.append((label, label2, round(abs(_area(inter)), 6)))
    return found


def build_rec(module, key, **kw):
    rec = Recorder()
    anchors = module.build(key, rec, **kw)
    return rec, anchors


def region_hits(rec, lo, hi):
    """Primitives whose bounding box enters the open region lo..hi."""
    return [label for blo, bhi, label in rec.boxes
            if all(blo[i] < hi[i] - 1e-9 and bhi[i] > lo[i] + 1e-9 for i in range(3))]


class FurnitureChecks:
    MODULE = None
    TOL = 1e-6

    def test_unknown_key(self):
        with self.assertRaises(KeyError):
            self.MODULE.build('sofa', Recorder())

    def test_bounds_floor_and_budget(self):
        for key in self.MODULE.KEYS:
            with self.subTest(key=key):
                rec, _ = build_rec(self.MODULE, key)
                w, d, h = self.MODULE.SIZES[key]
                self.assertGreaterEqual(rec.lo[0], -w / 2 - self.TOL)
                self.assertLessEqual(rec.hi[0], w / 2 + self.TOL)
                self.assertGreaterEqual(rec.lo[2], -d / 2 - self.TOL)
                self.assertLessEqual(rec.hi[2], d / 2 + self.TOL)
                self.assertLessEqual(rec.hi[1], h + self.TOL)
                self.assertAlmostEqual(rec.lo[1], 0.0, delta=5e-4, msg='must stand on the floor')
                self.assertLess(rec.tris, 14000)
                # The item should fill most of its allowance, not shrink to pass.
                self.assertGreater(rec.hi[1], 0.85 * h)
                self.assertGreater(rec.hi[0] - rec.lo[0], 0.75 * w)

    def test_feet_touch_floor(self):
        for key in self.MODULE.KEYS:
            with self.subTest(key=key):
                rec, _ = build_rec(self.MODULE, key)
                feet = [b for b in rec.boxes if b[0][1] < 1e-3]
                area = sum((hi[0] - lo[0]) * (hi[2] - lo[2]) for lo, hi, _ in feet)
                self.assertTrue(len(feet) >= 3 or area > 0.05, 'three feet or a plinth')
                for lo, _hi, label in feet:
                    self.assertGreaterEqual(lo[1], -5e-4, label)

    def test_no_z_fighting(self):
        for key in self.MODULE.KEYS:
            with self.subTest(key=key):
                rec, _ = build_rec(self.MODULE, key)
                self.assertEqual(coplanar_overlaps(rec), [])

    def test_deterministic(self):
        for key in self.MODULE.KEYS:
            with self.subTest(key=key):
                a, pa = build_rec(self.MODULE, key)
                b, pb = build_rec(self.MODULE, key)
                self.assertEqual(a.calls, b.calls)
                self.assertEqual(pa, pb)
                self.assertEqual(pa, self.MODULE.ANCHORS[key])

    def test_glow_only_for_bulbs(self):
        for key in self.MODULE.KEYS:
            with self.subTest(key=key):
                rec, anchors = build_rec(self.MODULE, key)
                glows = [c for c in rec.calls if 'glow' in c]
                self.assertEqual(bool(glows), key in self.GLOW_KEYS)
                self.assertLessEqual(len(glows), 2)

    def test_anchors_inside_item(self):
        for key in self.MODULE.KEYS:
            with self.subTest(key=key):
                rec, anchors = build_rec(self.MODULE, key)
                for name, p in anchors.items():
                    if name.endswith('_aim'):
                        continue
                    for i in range(3):
                        self.assertTrue(rec.lo[i] - 1e-9 <= p[i] <= rec.hi[i] + 1e-9, (name, p))


def manifest(module):
    """Print extents and anchors: python3 test_x.py --manifest"""
    for key in module.KEYS:
        rec, anchors = build_rec(module, key)
        print('%-11s x %+.3f..%+.3f  y %.3f..%.3f  z %+.3f..%+.3f  ~%d tris, %d calls' % (
            key, rec.lo[0], rec.hi[0], rec.lo[1], rec.hi[1], rec.lo[2], rec.hi[2], rec.tris, len(rec.calls)))
        for name, p in anchors.items():
            print('    %-22s (%.3f, %.3f, %.3f)' % ((name,) + tuple(p)))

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
