"""Synthetic checks for the seam finder and the patch anchors (no generator run)."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_patch  # noqa: E402
import seams  # noqa: E402


def batch(name, tris, colour=(100, 100, 100), part='body', **extra):
    P = np.asarray(tris, float).reshape(-1, 3)
    return dict(part=part, name=name, mode='solid', texture='', positions=P,
                normals=np.zeros_like(P), colors=np.tile([*colour, 255], (len(P), 1)),
                indices=np.arange(len(P)).reshape(-1, 3), **extra)


class Flat:
    @staticmethod
    def swing(points, side, angle):
        return points


# A 10 cm square on the car's left flank at x = -0.85, facing -X (outward).
def square(x, flip=False, z0=0.3):
    a, b, c, d = [x, .6, z0], [x, .6, z0 + .1], [x, .7, z0 + .1], [x, .7, z0]
    tris = [[a, b, c], [a, c, d]]
    if flip:
        tris = [[t[0], t[2], t[1]] for t in tris]
    return tris


def scene(*batches):
    return seams.scene(list(batches), Flat, 0)


class Finder(unittest.TestCase):
    def pairs(self, S, gap=seams.GAP):
        out = []
        for i, j in seams.candidates(S, gap):
            o = seams.overlap(S, i, j, gap)
            if o is not None:
                out.append((i, j, o))
        return out

    def test_winding_faces_outward(self):
        S = scene(batch('Paint', square(-.85)))
        self.assertLess(S['n'][0][0], -.99)

    def test_same_facing_within_gap(self):
        S = scene(batch('Paint', square(-.85)), batch('Inserts', square(-.8502), (30, 30, 30)))
        found = self.pairs(S)
        self.assertEqual(len(found), 2)  # each half matches its twin; diagonals have no area
        for i, j, o in found:
            self.assertGreater(S['n'][i] @ S['n'][j], 0)
            self.assertAlmostEqual(o['gap_max'], .0002, places=6)

    def test_gap_beyond_threshold_ignored(self):
        S = scene(batch('Paint', square(-.85)), batch('Inserts', square(-.8505)))
        self.assertEqual(self.pairs(S), [])

    def test_back_to_back(self):
        S = scene(batch('Paint', square(-.85)), batch('Inserts', square(-.85, flip=True)))
        found = self.pairs(S)
        self.assertTrue(found)
        for i, j, _ in found:
            self.assertLess(S['n'][i] @ S['n'][j], 0)

    def test_no_overlap_no_pair(self):
        S = scene(batch('Paint', square(-.85)), batch('Inserts', square(-.85, z0=.5)))
        self.assertEqual(self.pairs(S), [])

    def test_ray_sees_outer_face_and_culls_back(self):
        S = scene(batch('Paint', square(-.85)), batch('Inserts', square(-.86, flip=True)))
        target = np.array([[-.85, .65, .35]])
        t, k = seams.first_hits(S, (-2.1, .65, .35), target)
        self.assertAlmostEqual(t[0], 1.25, places=6)
        self.assertIn(k[0], (0, 1))
        # From inside, the outward Paint is culled; the first hit is the
        # inward face 10 mm beyond the target, so the target is not visible.
        t, k = seams.first_hits(S, (0., .65, .35), target)
        self.assertIn(k[0], (2, 3))
        self.assertAlmostEqual(t[0], .86, places=6)

    def test_analysis_counts_alternation(self):
        report = seams.analyse([batch('Paint', square(-.85)),
                                batch('Inserts', square(-.8501), (30, 30, 30))], Flat, poses=(0,))
        s = report['poses']['0']
        self.assertEqual(s['visible_alternating'][0], s['same_facing'][0])
        self.assertGreater(s['visible_alternating'][0], 0)

    def test_identical_overlap_is_not_alternating(self):
        report = seams.analyse([batch('Paint', square(-.85)), batch('Paint', square(-.8501))],
                               Flat, poses=(0,))
        s = report['poses']['0']
        self.assertEqual(s['visible_alternating'][0], 0)
        self.assertGreater(s['visible_identical'][0], 0)


class Patch(unittest.TestCase):
    def test_each_anchor_once(self):
        changed = apply_patch.patched(apply_patch.REPO)
        self.assertEqual(sorted(changed), ['cockpit.py', 'exterior.py'])
        for old, new in changed.values():
            self.assertNotEqual(old, new)

    def test_diff_current(self):
        self.assertEqual(apply_patch.DIFF.read_text(encoding='utf8'), apply_patch.diff())


if __name__ == '__main__':
    unittest.main()
