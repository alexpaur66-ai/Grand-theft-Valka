"""Geometry and budget checks for the lobed crown prototype.

    python3 -I -B -m unittest discover -s unity/Tools/Smichov/TreeStudy
"""
from dataclasses import replace
import subprocess
import sys
import unittest
from itertools import product
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crown  # noqa: E402
import foliage  # noqa: E402
import treestudy  # noqa: E402


def plant(species='linden', tier=1, height=9., width=2.6, seed=7, zone='residential', distance=30.):
    return foliage.Plant(x=10., z=-20., distance=distance, station=2300., species=species, zone=zone,
                         height=height, width=width, radius=.16, tier=tier, seed=seed, y=250.)


CASES = [plant(s, t, h, w, seed, z, d) for s, t, (h, w), seed, (z, d) in product(
    ('linden', 'acacia'), (0, 1), ((5.2, 1.5), (9., 2.6), (16., 4.6)), (1, 99, 2**31+5),
    (('residential', 30.), ('mapped', 8.), ('forest', 70.)))]


class Budget(unittest.TestCase):
    def test_same_triangles_vertices_and_card_area(self):
        for p in CASES:
            a = treestudy.tri_counts(*crown.build(p, False))
            b = treestudy.tri_counts(*crown.build(p, True))
            for k in ('bark_tris', 'leaf_tris', 'bark_verts', 'leaf_verts'):
                self.assertEqual(a[k], b[k], (p.species, p.tier, p.height, p.seed, k))
            self.assertAlmostEqual(a['card_m2'], b['card_m2'], delta=1e-3*a['card_m2'])

    def test_production_winding_normals_and_area_checks_pass(self):
        for p in CASES:
            wood, leaves = crown.build(p, True)
            wood.checked()
            leaves.checked()

    def test_breeze_rows_keep_lower_half_at_the_stem(self):
        # Rows alternate bottom/top: the shader pins the lower row of each card.
        for p in CASES[:12]:
            _, leaves = crown.build(p, True)
            v = np.asarray(leaves.uvs)[:, 1].reshape(-1, 2, 2)
            self.assertTrue(np.all(v[:, 0] < v[:, 1]))

    def test_deterministic(self):
        for p in CASES[::7]:
            a, b = crown.build(p, True), crown.build(p, True)
            self.assertEqual(a[0].positions, b[0].positions)
            self.assertEqual(a[1].positions, b[1].positions)


class Unchanged(unittest.TestCase):
    def test_trunk_identical(self):
        for p in CASES:
            rings, sides = ((3, 4), (4, 6))[p.tier]
            n = rings*(sides+1)
            cur, _ = crown.build(p, False)
            new, _ = crown.build(p, True)
            self.assertEqual(cur.positions[:n], new.positions[:n])

    def test_near_trees_and_other_species_untouched(self):
        for s, t in (('linden', 2), ('acacia', 2), ('spruce', 1), ('spruce', 0), ('shrub', 1)):
            p = plant(s, t, height=1.2 if s == 'shrub' else 9.)
            if s == 'shrub':
                p.radius = 0
            a, b = crown.build(p, False), crown.build(p, True)
            self.assertEqual(a[0].positions, b[0].positions)
            self.assertEqual(a[1].positions, b[1].positions)


class Variety(unittest.TestCase):
    def test_seeds_give_more_distinct_outlines_at_both_distances(self):
        atlas = treestudy.Atlas()
        for tier, dist in product((0, 1), treestudy.DISTANCES):
            means = []
            for proto in (False, True):
                shapes = []
                for s in range(8):
                    p = plant(tier=tier, seed=1000003*s+17)
                    _, leaves = crown.build(p, proto)
                    img = treestudy.silhouette(leaves, np.array([p.x, p.y, p.z]), np.array([1., 0.]),
                                               treestudy.pixel_size(dist), atlas)
                    shapes.append(treestudy.outline(img))
                means.append(np.mean([treestudy.iou(a, b) for i, a in enumerate(shapes)
                                      for b in shapes[i+1:]]))
            self.assertLess(means[1], means[0] - .05, (tier, dist, means))


class GameCrowns(unittest.TestCase):
    def test_corridor_and_distance_tiers(self):
        mid = plant()
        for p, changed in (
            (mid, True), (replace(mid, tier=0), True),
            (replace(mid, tier=2), False), (replace(mid, species='spruce'), False),
            (replace(mid, station=2067.99), False), (replace(mid, station=2430.01), False),
            (replace(mid, station=2427.234, tier=0, distance=113.), False),
        ):
            original = foliage.meshes([p])
            updated = foliage.meshes([p], hill_crowns=True)
            self.assertEqual(len(updated), 2)
            bark, leaves = zip(original, updated)
            for stream in ('positions', 'normals', 'uvs', 'colors', 'indices'):
                self.assertTrue(np.array_equal(bark[0][stream], bark[1][stream]), stream)
            self.assertEqual(not np.array_equal(leaves[0]['positions'], leaves[1]['positions']), changed)
            self.assertEqual(leaves[0]['indices'], leaves[1]['indices'])
            self.assertTrue(np.array_equal(leaves[0]['uvs'], leaves[1]['uvs']))
            self.assertTrue(np.array_equal(leaves[0]['colors'], leaves[1]['colors']))

    def test_stem_and_tip_uvs_and_card_area(self):
        for p in CASES:
            stock_wood, stock_leaves = crown.build(p, False)
            wood = foliage.Mesh(0, 'LeafBark')
            leaves = foliage.Mesh(0, 'LeafCanopy')
            foliage.Tree(p, wood, leaves, hill_crown=True)
            self.assertEqual(stock_wood.positions, wood.positions)
            self.assertEqual(stock_leaves.indices, leaves.indices)
            self.assertLessEqual(crown.card_area(leaves), crown.card_area(stock_leaves) + 1e-6)
            leaves.checked()
            v = np.asarray(leaves.uvs)[:, 1].reshape(-1, 2, 2)
            row = (v * 4) % 1
            self.assertTrue(np.all(row[:, 0] < .5))
            self.assertTrue(np.all(row[:, 1] > .5))


class Outputs(unittest.TestCase):
    def test_tables_current(self):
        run = subprocess.run([sys.executable, '-IB', str(HERE/'treestudy.py'), '--check'],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
    unittest.main()
