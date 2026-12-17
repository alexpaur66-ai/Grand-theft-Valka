import os
import shutil
import unittest

import numpy as np

from light_bake import bake


PROBES = np.array([
    (0, 0, 0.75),       # Near window.
    (0, 0, 2.45),       # Behind screen.
    (0, 0, 1.65),       # Screen contact.
    (1.80, 0, 2.45),    # Clear of screen.
    (0, 0, 3.55),       # Far end of room.
    (-1.97, 0, 1.25),  # At the side wall.
    (0, 0, 0.75),       # Same point, facing down.
], dtype=np.float32)


def room(*, screen=True, reverse=False, duplicate=False):
    """Floor probes in a room with a window reveal and a reversible divider."""
    vertices = PROBES.tolist()
    normals = [(0, 1, 0)] * 6 + [(0, -1, 0)]
    faces, flags = [], []

    def quad(a, b, c, d, include=True):
        first = len(vertices)
        vertices.extend((a, b, c, d))
        normals.extend(((0, 1, 0),) * 4)
        faces.extend(((first, first + 1, first + 2), (first, first + 2, first + 3)))
        flags.extend((include, include))

    height = 2.7
    quad((-2, 0, 0), (2, 0, 0), (2, 0, 4), (-2, 0, 4))
    quad((-2, height, 0), (2, height, 0), (2, height, 4), (-2, height, 4))
    quad((-2, 0, 0), (-2, 0, 4), (-2, height, 4), (-2, height, 0))
    quad((2, 0, 0), (2, 0, 4), (2, height, 4), (2, height, 0))
    quad((-2, 0, 4), (2, 0, 4), (2, height, 4), (-2, height, 4))
    for z in (0, 0.25):
        for left, right, bottom, top in (
            (-2, -0.8, 0, height), (0.8, 2, 0, height),
            (-0.8, 0.8, 0, 0.6), (-0.8, 0.8, 2.1, height),
        ):
            quad((left, bottom, z), (right, bottom, z), (right, top, z), (left, top, z))
    for x in (-0.8, 0.8):
        quad((x, 0.6, 0), (x, 2.1, 0), (x, 2.1, 0.25), (x, 0.6, 0.25))
    for y in (0.6, 2.1):
        quad((-0.8, y, 0), (0.8, y, 0), (0.8, y, 0.25), (-0.8, y, 0.25))
    quad((-0.8, 0.6, 0.1), (0.8, 0.6, 0.1), (0.8, 2.1, 0.1), (-0.8, 2.1, 0.1),
         include=False)
    quad((-0.65, 0, 1.6), (0.65, 0, 1.6), (0.65, 1.8, 1.6), (-0.65, 1.8, 1.6),
         include=screen)
    if duplicate:
        vertices.append(vertices[0])
        normals.append(normals[0])

    triangles = np.array(faces)
    if reverse:
        triangles = triangles[:, ::-1]
    return np.array(vertices), np.array(normals), triangles, np.array(flags)


@unittest.skipUnless(shutil.which(os.environ.get("BLENDER", "blender")), "Requires Blender")
class LightBakeTests(unittest.TestCase):
    def test_room_contact_falloff_facing_and_shadowing(self):
        lamps = ([(0, 0.6, 2.1, 1.6)], [(0, 2.5, 0.9)], [(0, 1.1, 1.0)])
        screened = bake(*room(), *lamps)[:len(PROBES)]
        open_room = bake(*room(screen=False), *lamps)[:len(PROBES)]
        self.assertEqual(screened.dtype, np.uint8)
        self.assertEqual(screened.shape, (len(PROBES), 4))
        np.testing.assert_array_equal(screened[6, 1:], [0, 0, 0])
        np.testing.assert_array_equal(screened[1, 1:], [0, 0, 0])
        self.assertTrue(np.all(open_room[1, 1:] > 7), open_room)
        self.assertTrue(np.all(screened[3, 1:] > 3), screened)
        self.assertTrue(np.all(screened[0, 1:] > open_room[4, 1:]), open_room)
        self.assertEqual(open_room[1, 0], 255)
        self.assertEqual(open_room[2, 0], 255)
        self.assertLess(screened[2, 0], 200)
        self.assertLess(screened[5, 0], 200)

    def test_two_sided_blockers_duplicate_vertices_and_repeatability(self):
        lamps = ([(0, 0.6, 2.1, 1.6)], [(0, 2.5, 0.9)], [(0, 1.1, 1.0)])
        forward = bake(*room(duplicate=True), *lamps, quick=True)
        reversed_winding = bake(*room(reverse=True, duplicate=True), *lamps, quick=True)
        repeated = bake(*room(duplicate=True), *lamps, quick=True)
        np.testing.assert_array_equal(forward, reversed_winding)
        np.testing.assert_array_equal(forward, repeated)
        np.testing.assert_array_equal(forward[0], forward[-1])

    def test_channel_independence_and_multiple_lights(self):
        positions = [(0, 0, 0), (0, 0, 3)]
        normals = [(0, 1, 0)] * 2
        floor = positions, normals, [], []
        ceiling = [(0, 1.5, 0), (0, 1.5, 3)]
        task = [(0, 0.85, 0)]
        one = bake(*floor, [], ceiling[:1], task)
        two = bake(*floor, [], ceiling, task)
        np.testing.assert_array_equal(one[:, 0], [255, 255])
        np.testing.assert_array_equal(one[:, 1], [0, 0])
        np.testing.assert_array_equal(one[:, 3], two[:, 3])
        self.assertTrue(np.all(two[:, 2] > one[:, 2]), (one, two))
        self.assertAlmostEqual(int(one[0, 2]), 127, delta=3)
        self.assertAlmostEqual(int(one[0, 3]), 127, delta=5)


if __name__ == "__main__":
    unittest.main()
