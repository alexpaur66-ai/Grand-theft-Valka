from collections import Counter
from math import hypot
import unittest

from mesh import Mesh


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


class MeshTests(unittest.TestCase):
    def assertVector(self, actual, expected):
        for x, y in zip(actual, expected, strict=True):
            self.assertAlmostEqual(x, y)

    def assertWound(self, mesh):
        for normal in mesh.normals:
            self.assertAlmostEqual(hypot(*normal), 1)
        for i, j, k in mesh.triangles:
            a, b, c = (mesh.vertices[index] for index in (i, j, k))
            ux, uy, uz = subtract(b, a)
            vx, vy, vz = subtract(c, a)
            cross = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
            for index in (i, j, k):
                self.assertGreater(dot(cross, mesh.normals[index]), 0)

    def assertClosed(self, mesh):
        # Cap and hard edge positions can have one vertex per shading normal.
        edges = Counter()
        for i, j, k in mesh.triangles:
            a, b, c = (mesh.vertices[index] for index in (i, j, k))
            edges.update(((a, b), (b, c), (c, a)))
        for (start, end), count in edges.items():
            self.assertEqual(count, 1)
            self.assertEqual(edges[end, start], 1)

    def test_box_yaw_and_hard_edges(self):
        mesh = Mesh()
        self.assertIsNone(mesh.bounds)
        bounds = mesh.box((1, 2, 3), (2, 4, 6), "#Ab10fF", "wood", turn=90)
        self.assertEqual(bounds, ((-2, 0, 2), (4, 4, 4)))
        self.assertEqual(mesh.bounds, bounds)
        self.assertEqual(len(mesh.vertices), 24)
        self.assertEqual(len(mesh.triangles), 12)
        self.assertEqual(mesh.colors, [(171, 16, 255)] * 24)
        self.assertEqual(mesh.materials, ["wood"] * 24)
        self.assertWound(mesh)
        self.assertClosed(mesh)

        # The positive local Z face moves to the positive world X face.
        self.assertIn(((4, 4, 2), (1, 0, 0)), zip(mesh.vertices, mesh.normals))

    def test_rounded_box_has_true_bevels_and_shared_normals(self):
        mesh = Mesh()
        radius = 0.25
        core = (0.75, 1.25, 1.75)
        bounds = mesh.box((0, 0, 0), (2, 3, 4), "#aabbcc", radius=radius)
        self.assertEqual(bounds, ((-1, -1.5, -2), (1, 1.5, 2)))
        self.assertEqual(len(mesh.triangles), 156)
        self.assertEqual(len(set(mesh.vertices)), len(mesh.vertices))
        self.assertWound(mesh)
        self.assertClosed(mesh)
        for point, normal in zip(mesh.vertices, mesh.normals, strict=True):
            nearest = tuple(max(-half, min(p, half)) for p, half in zip(point, core))
            self.assertVector(subtract(point, nearest), tuple(radius * n for n in normal))

    def test_maximum_radius_closes_at_collapsed_core(self):
        for size in ((2, 2, 2), (2, 3, 2), (2, 3, 4)):
            with self.subTest(size=size):
                mesh = Mesh()
                low, high = mesh.box((0, 0, 0), size, "#fedcba", radius=10)
                self.assertVector(low, tuple(-s / 2 for s in size))
                self.assertVector(high, tuple(s / 2 for s in size))
                self.assertWound(mesh)
                self.assertClosed(mesh)

    def test_rod_caps_and_cone_apices(self):
        a, b = (1, 2, 3), (2, 5, 4)
        delta = subtract(b, a)
        axis = tuple(v / hypot(*delta) for v in delta)
        for r, top, count in ((2, None, 48), (2, 1, 48), (2, 0, 24), (0, 1, 24)):
            with self.subTest(r=r, top=top):
                mesh = Mesh()
                mesh.rod(a, b, r, "#ff0088", top=top)
                self.assertEqual(len(mesh.triangles), count)
                self.assertWound(mesh)
                self.assertClosed(mesh)
                normal_at = list(zip(mesh.vertices, mesh.normals))
                self.assertEqual((a, tuple(-n for n in axis)) in normal_at, r != 0)
                self.assertEqual((b, axis) in normal_at, top != 0)
                if top is None:
                    for side_normal in mesh.normals[:24]:
                        self.assertAlmostEqual(dot(side_normal, axis), 0)

    def test_oval_uses_smooth_ellipsoid_gradient_and_yaw(self):
        mesh = Mesh()
        center = (2, 3, 5)
        bounds = mesh.oval(center, (1, 2, 3), "#abcdef", turn=90)
        self.assertEqual(bounds, ((-1, 1, 4), (5, 5, 6)))
        self.assertEqual(len(mesh.triangles), 224)
        self.assertWound(mesh)
        self.assertClosed(mesh)
        for point, normal in zip(mesh.vertices, mesh.normals, strict=True):
            relative = subtract(point, center)
            radii = (3, 2, 1)
            self.assertAlmostEqual(sum((p / r) ** 2 for p, r in zip(relative, radii)), 1)
            gradient = tuple(p / r**2 for p, r in zip(relative, radii))
            self.assertVector(normal, tuple(p / hypot(*gradient) for p in gradient))

    def test_face_order_and_accumulated_bounds(self):
        mesh = Mesh()
        quad = ((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0))
        mesh.face(quad, "#ffffff")
        mesh.face(((-1, 1, -1), (-2, 1, 1), (-1, 1, 1)), "#bBaA00", "paper")
        self.assertEqual(mesh.triangles, [(0, 1, 2), (0, 2, 3), (4, 5, 6)])
        self.assertEqual(mesh.normals, [(0, 1, 0)] * 7)
        self.assertEqual(mesh.colors[-1], (187, 170, 0))
        self.assertEqual(mesh.materials[-1], "paper")
        self.assertEqual(mesh.bounds, ((-2, 0, -1), (1, 1, 1)))
        self.assertWound(mesh)

        reverse = Mesh()
        reverse.face(reversed(quad), "#ffffff")
        self.assertEqual(reverse.normals, [(0, -1, 0)] * 4)
        self.assertWound(reverse)

    def test_invalid_inputs_preserve_buffers(self):
        mesh = Mesh()
        mesh.face(((0, 0, 0), (0, 0, 1), (1, 0, 1)), "#ffffff")
        bounds = mesh.bounds
        for color in ("FFFFFF", "#fff", "#00000z", "#000000\n"):
            with self.subTest(color=color), self.assertRaises(ValueError):
                mesh.box((0, 0, 0), (1, 2, 3), color)
        with self.assertRaises(ValueError):
            mesh.rod((0, 0, 0), (0, 0, 0), 1, "#ffffff")
        with self.assertRaises(ValueError):
            mesh.oval((0, 0, 0), (1, 1, 0), "#ffffff")
        with self.assertRaises(ValueError):
            mesh.face(((0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 1, 0)), "#ffffff")
        with self.assertRaises(ValueError):
            mesh.face(((0, 0, 0), (0, 0, 1), (1, 0, 1), (0.1, 0, 0.8)), "#ffffff")
        self.assertEqual(mesh.bounds, bounds)
        self.assertEqual(len(mesh.vertices), 3)
        self.assertEqual(len(mesh.normals), 3)
        self.assertEqual(len(mesh.colors), 3)
        self.assertEqual(len(mesh.materials), 3)
        self.assertEqual(len(mesh.triangles), 1)


if __name__ == "__main__":
    unittest.main()
