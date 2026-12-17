import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cluster  # noqa: E402
import packs  # noqa: E402
import trace  # noqa: E402


class Box:
    def __init__(self, positions, indices, name="b", pack="P"):
        self.positions = np.asarray(positions, np.float32)
        self.indices = np.asarray(indices, np.int32)
        self.name, self.pack, self.info = name, pack, {"mode": "solid", "nv": len(positions), "ni": len(indices)}

    triangles = property(lambda s: len(s.indices) // 3)

    def bounds(self):
        return self.positions.min(axis=0), self.positions.max(axis=0)


def strip(x0, x1, z=0.0):
    """A row of 1 m quads along X at height 0."""
    pos, idx = [], []
    for x in range(int(x0), int(x1)):
        b = len(pos)
        pos += [[x, 0, z], [x + 1, 0, z], [x + 1, 0, z + 1], [x, 0, z + 1]]
        idx += [b, b + 1, b + 2, b, b + 2, b + 3]
    return Box(pos, idx)


class Frustum(unittest.TestCase):
    def test_box_in_front_seen_behind_culled(self):
        f = trace.planes(np.array([0.0, 1.0, 0.0]), np.array([0.0, 1.0, -10.0]), 57)
        c = np.array([[0, 1, -20], [0, 1, 20]], float)
        e = np.ones((2, 3))
        self.assertEqual(list(trace.boxes_inside(c, e, f)), [True, False])

    def test_far_plane(self):
        f = trace.planes(np.array([0.0, 1.0, 0.0]), np.array([0.0, 1.0, -10.0]), 57)
        c = np.array([[0, 1, -779], [0, 1, -790]], float)
        self.assertEqual(list(trace.boxes_inside(c, np.full((2, 3), 0.5), f)), [True, False])


class Cells(unittest.TestCase):
    def test_split_keeps_every_triangle_once_in_order(self):
        b = strip(-300, 300)
        parts = list(cluster.cells(b.positions, b.indices, 256.0))
        self.assertEqual(len(parts), 4)               # cells -2..1
        src = {tuple(map(tuple, b.positions[t])) for t in b.indices.reshape(-1, 3)}
        out = []
        for used, local in parts:
            tris = b.positions[used][local.reshape(-1, 3)]
            out += [tuple(map(tuple, t)) for t in tris]
            cx = np.floor(tris.mean(axis=1)[:, 0] / 256.0)
            self.assertEqual(len(set(cx)), 1)
        self.assertEqual(sorted(out), sorted(src))
        self.assertEqual(len(out), b.triangles)

    def test_narrow_batch_untouched(self):
        b = strip(0, 100)
        self.assertFalse(cluster.wide(b, 160.0))
        self.assertEqual(cluster.split_scene([b], 256.0, 160.0)[0][1], None)

    def test_split_never_hides_a_needed_triangle(self):
        b = strip(-400, 400)
        scene0 = trace.Scene([b])
        split = [Box(b.positions[u], l) for u, l in cluster.cells(b.positions, b.indices, 128.0)]
        scene1 = trace.Scene(split)
        for x in range(-400, 401, 50):
            for tx in (-1, 1):
                f = trace.planes(np.array([x, 1.6, 0.5]), np.array([x + 10 * tx, 1.0, 0.5]), 57)
                h0, n0 = scene0.view(f)
                h1, n1 = scene1.view(f)
                self.assertEqual(int(n0.sum()), int(n1.sum()))
                self.assertLessEqual(int(scene1.tris[h1].sum()), int(scene0.tris[h0].sum()))


class RealPacks(unittest.TestCase):
    def test_distance_pack_reads_and_splits(self):
        batches = packs.read("Architecture/Distance")
        self.assertEqual(len(batches), 40)
        total = sum(b.triangles for b in batches)
        cells = cluster.split_scene(batches, 256.0, 160.0)
        self.assertEqual(len(cells), 340)               # same count as check/Program.cs
        self.assertEqual(sum(len(l) // 3 if u is not None else b.triangles for b, u, l in cells), total)


if __name__ == "__main__":
    unittest.main()
