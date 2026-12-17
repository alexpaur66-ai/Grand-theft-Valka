"""Check seam geometry, patch round-tripping and the fitted production batches."""
from pathlib import Path
import sys
import tempfile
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

    def test_farther_front_face_cannot_show_a_back_facing_pair(self):
        batches = [batch('Paint', square(-.85)),
                   batch('Inserts', square(-.8501), (30, 30, 30)),
                   batch('Backstop', square(-.86, flip=True))]
        inside = (-.2, .65, .35)
        target = np.array([[-.85, .65, .35]])
        distance, index = seams.first_hits(scene(*batches), inside, target)
        self.assertAlmostEqual(distance[0], .66)
        self.assertIn(index[0], (4, 5))
        result = seams.analyse(batches, Flat, poses=(0,))['poses']['0']
        self.assertEqual(result['visible_alternating'][0], 2)
        for pair in result['alternating']:
            self.assertIn('left kerb abeam', pair['visible_from'])
            self.assertNotIn('driver seat', pair['visible_from'])
            self.assertNotIn('passenger seat', pair['alternates_from'])


class Patch(unittest.TestCase):
    def test_patch_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            changed = apply_patch.patched(apply_patch.REPO, reverse=True)
            self.assertEqual(sorted(changed), ['cockpit.py', 'exterior.py', 'playercar.py'])
            folder = Path(folder)
            player = folder / apply_patch.PLAYER
            player.mkdir(parents=True)
            for name, (fitted, original) in changed.items():
                self.assertNotEqual(fitted, original)
                (player / name).write_text(original, encoding='utf8')
            apply_patch.write(folder)
            for name, (fitted, _) in changed.items():
                self.assertEqual((player / name).read_text(encoding='utf8'), fitted)
            with self.assertRaisesRegex(ValueError, 'anchor found'):
                apply_patch.write(folder)

    def test_diff_current(self):
        diff = apply_patch.DIFF.read_text(encoding='utf8')
        self.assertEqual(diff, apply_patch.diff())
        self.assertFalse(any(row.startswith(' ') or row != row.rstrip() for row in diff.splitlines()))


class Fit(unittest.TestCase):
    def test_mirror_clears_flat_and_sloped_housing(self):
        build, exterior = seams.load_generator()
        point = np.array([0., 0., 0.])
        plane = np.array([[[-1., -1., 1.], [1., -1., 1.], [0., 1., 1.]]])
        tilted = plane.copy()
        tilted[:, :, 2] += 3 * tilted[:, :, 1]
        steep = plane.copy()
        steep[:, :, 2] += 20 * steep[:, :, 1]
        behind = plane - [0, 0, 2]
        faces = np.concatenate([tilted, plane + [0, 0, 1], behind])
        distances = build.pc.ray_distances(point, [0, 0, 1], faces)
        np.testing.assert_allclose(distances, [1., 2., np.inf])
        self.assertAlmostEqual(build.pc.first_hit(point, [0, 0, 1], faces), 1.)
        self.assertAlmostEqual(exterior.mirror_depth(point, plane), 1. - .0015)
        self.assertAlmostEqual(exterior.mirror_depth(point, tilted), 1. - .0015 * np.sqrt(10))
        self.assertAlmostEqual(exterior.mirror_depth(point, steep), .99)
        with self.assertRaisesRegex(ValueError, 'exceeds its housing'):
            exterior.mirror_depth(point, behind)

    def test_mirror_clears_a_housing_facet_between_its_vertices(self):
        _, exterior = seams.load_generator()
        points = np.array([[-1., -1., 1.], [0., 1., 1.], [1., -1., 1.]])
        indices = np.array([[0, 1, 2]])
        housing = np.array([[[-.3, -.2, .993], [0., .3, .993], [.3, -.2, .993]]])
        setback = exterior.mirror_setback(points, indices, housing)
        np.testing.assert_allclose(setback, .0075)
        points[:, 2] -= setback
        np.testing.assert_allclose(exterior.mirror_setback(points, indices, housing), 0., atol=1e-12)

    def test_only_target_positions_change(self):
        with tempfile.TemporaryDirectory() as folder:
            baseline = apply_patch.scratch(folder) / apply_patch.PLAYER
            before, _ = seams.load_generator(baseline)
            stock = before.generate()
        after, exterior = seams.load_generator()
        fitted = after.generate()
        self.assertEqual(len(stock), len(fitted))
        changed = {}
        for old, new in zip(stock, fitted):
            key = (old['part'], old['name'])
            with self.subTest(batch=key):
                self.assertEqual(old.keys(), new.keys())
                for field in old.keys() - {'positions'}:
                    np.testing.assert_array_equal(old[field], new[field], err_msg=field)
                source = np.asarray(old['positions'], dtype='f4')
                result = np.asarray(new['positions'], dtype='f4')
                self.assertEqual(source.shape, result.shape)
                delta = result - source
                moved = np.any(delta != 0, axis=1)
                if moved.any():
                    changed[key] = np.count_nonzero(moved)
                if key in {('doorL', 'Mirror'), ('doorR', 'Mirror')}:
                    np.testing.assert_array_equal(delta[:, :2], 0)
                    self.assertGreaterEqual(delta[:, 2].min(), -.014)
                    self.assertLessEqual(delta[:, 2].max(), 0)
                    housing = np.concatenate([
                        b['positions'][b['indices'].reshape(-1, 3)] for b in fitted
                        if b['part'] == key[0] and b['name'] in {'Trim', 'Paint', 'Fittings'}
                    ]).astype(float)
                    np.testing.assert_allclose(
                        exterior.mirror_setback(result.astype(float), new['indices'], housing,
                                                clearance=.00049), 0., atol=1e-7)
                    normals = np.cross(housing[:, 1] - housing[:, 0], housing[:, 2] - housing[:, 0])
                    rear = housing[normals[:, 2] < -1e-10]
                    for centre in result[new['indices']].mean(axis=1):
                        start = centre - [0, 0, .15]
                        depth = after.pc.first_hit(start, [0, 0, 1], rear)
                        self.assertTrue(np.isfinite(depth))
                        self.assertGreater(depth - .15, .00049)
        self.assertEqual(changed, {
            ('doorL', 'Mirror'): 68, ('doorR', 'Mirror'): 68,
            ('cabin', 'ebonite'): 196, ('cabin', 'bulb'): 8,
        })


if __name__ == '__main__':
    unittest.main()
