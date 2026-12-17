"""Tests for the bench study (tasks 140–142).

The synthetic tests run in a second. The baked-world tests load every pack
once (about 30 s) and recompute the full table (about 90 s in total).

    python3 -I -m unittest discover -s unity/Tools/BenchStudy -v
"""
import csv
import gzip
import json
import math
from pathlib import Path
import struct
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_study as bs  # noqa: E402

# ------------------------------------------------------------ synthetic

def cuboid(cx, cy, cz, sx, sy, sz, yaw=0.):
    """Twelve triangles of an axis box turned by yaw (heading convention)."""
    f, r = bs.frame(yaw)
    out = []
    corners = {}
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                p = np.array([cx, cz]) + r*(i*sx/2) + f*(k*sz/2)
                corners[i, j, k] = (p[0], cy + j*sy/2, p[1])
    faces = [((-1, 1, -1), (1, 1, -1), (1, 1, 1), (-1, 1, 1)),        # top
             ((-1, -1, -1), (-1, -1, 1), (1, -1, 1), (1, -1, -1)),     # bottom
             ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1)),
             ((-1, -1, 1), (-1, 1, 1), (1, 1, 1), (1, -1, 1)),
             ((-1, -1, -1), (-1, 1, -1), (-1, 1, 1), (-1, -1, 1)),
             ((1, -1, -1), (1, -1, 1), (1, 1, 1), (1, 1, -1))]
    for a, b, c, d in faces:
        out.append([corners[a], corners[b], corners[c]])
        out.append([corners[a], corners[c], corners[d]])
    tris = np.array(out, float)
    # Orient every face outward: the top must face +Y.
    n = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
    centre = np.array([cx, cy, cz])
    flip = ((tris.mean(1) - centre) * n).sum(1) < 0
    tris[flip] = tris[flip][:, ::-1]
    return tris


class FakeWorld:
    """Just the parts of bench_study.World that the seat functions read."""

    def __init__(self, parts, boxes):
        plane = np.array([[[-50, 0, -50], [50, 0, 50], [50, 0, -50]],
                          [[-50, 0, -50], [-50, 0, 50], [50, 0, 50]]], float)
        self.ground = bs.Ground(plane, np.array([2, 2]), [])
        names, tris, batch = [], [], []
        for k, (name, mode, t) in enumerate(parts):
            names.append((name, mode))
            tris.append(t)
            batch += [k]*len(t)
        self.batch_name = [n for n, _ in names]
        self.batch_mode = [m for _, m in names]
        self.batch_pack = ['Test']*len(names)
        self.tri = np.concatenate(tris)
        self.tri_batch = np.array(batch)
        self.tri_lo, self.tri_hi = self.tri.min(1), self.tri.max(1)
        self.tri_tree = sh.STRtree(sh.box(self.tri_lo[:, 0], self.tri_lo[:, 2], self.tri_hi[:, 0], self.tri_hi[:, 2]))
        self.boxes = np.array(boxes, float)
        self.box_shapes = bs.box_polygons(self.boxes)
        self.box_tree = sh.STRtree(self.box_shapes)

    def near(self, polygon):
        return self.tri_tree.query(polygon)


def bench(yaw=0., x=0., z=0., armrest=True, bag=False):
    """A 1.77 m slatted bench like Smichov/fixtures.py, facing +forward of yaw."""
    f, r = bs.frame(yaw)
    def at(dx, dz):
        p = np.array([x, z]) + r*dx + f*dz
        return p[0], p[1]
    parts = []
    for i in range(5):
        px, pz = at(0, .205 - i*.108)
        parts.append(cuboid(px, .448, pz, 1.77, .056, .095, yaw))
    seat = np.concatenate(parts)
    back = []
    for i in range(3):
        px, pz = at(0, -.257 - i*.022 - .05)
        back.append(cuboid(px, .70 + i*.112, pz, 1.77, .095, .044, yaw))
    extra = []
    if armrest:
        for side in (-1, 1):
            px, pz = at(side*(1.77/2 - .20), -.042)
            extra.append(cuboid(px, .675, pz, .062, .047, .46, yaw))
    if bag:
        px, pz = at(.05, 0)
        extra.append(cuboid(px, .62, pz, .60, .26, .20, yaw))
    parts = [('Bench solid', 'solid', np.concatenate([seat] + back + extra))]
    box = [x, z, .883, .312, yaw]
    return parts, box


class SyntheticSeats(unittest.TestCase):
    def test_box_polygons_match_drive_obstacle(self):
        # DriveObstacle: |dx*C - dz*S| <= halfWidth, |dx*S + dz*C| <= halfLength.
        poly = bs.box_polygons([[3., -2., .9, .3, 30.]])[0]
        c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
        rng = np.random.default_rng(4)
        pts = rng.uniform(-1.5, 1.5, (2000, 2))
        dx, dz = pts.T
        inside = (np.abs(dx*c - dz*s) <= .9) & (np.abs(dx*s + dz*c) <= .3)
        test = sh.contains_xy(poly, dx + 3, dz - 2)
        self.assertEqual((inside != test).sum(), 0)

    def test_player_reach_is_minkowski_sum(self):
        reach = bs.player_reach(np.array([[0., 0., .5, .2, 45.]]))[0]
        box = bs.box_polygons([[0., 0., .5, .2, 45.]])[0]
        rng = np.random.default_rng(7)
        for p in rng.uniform(-1.5, 1.5, (400, 2)):
            square = sh.box(p[0]-bs.PLAYER_HALF, p[1]-bs.PLAYER_HALF, p[0]+bs.PLAYER_HALF, p[1]+bs.PLAYER_HALF)
            overlap = square.intersection(box).area > 1e-9
            self.assertEqual(overlap, reach.contains(sh.Point(p)), p)

    def test_clip_slab(self):
        tri = np.array([[0, 0, 0], [1, 1, 0], [0, 2, 1.]])
        self.assertIsNone(bs.clip_slab(tri, 2.5, 3))
        part = bs.clip_slab(tri, .5, 1.5)
        self.assertGreater(part.area, 0)
        whole = bs.clip_slab(tri, -1, 5)
        self.assertAlmostEqual(whole.area, sh.Polygon(tri[:, [0, 2]]).area, places=9)

    def test_bench_found_facing_and_centre(self):
        for yaw in (0., 37., -120.):
            parts, box = bench(yaw, 4., -3.)
            world = FakeWorld(parts, [box])
            seats = bs.seat_surfaces(world)
            self.assertEqual(len(seats), 1, yaw)
            seat = seats[0]
            self.assertAlmostEqual(seat['top'], .476, places=3)
            self.assertAlmostEqual(seat['length'], 1.77, places=2)
            self.assertAlmostEqual(seat['depth'], .527, places=2)
            back = bs.backrest_side(world, seat)
            self.assertNotEqual(back, 0)
            axis = seat['axis']
            forward = -back * np.array([axis[1], -axis[0]])
            facing = math.degrees(math.atan2(*forward))
            self.assertAlmostEqual((facing - yaw + 180) % 360 - 180, 0, delta=.5)
            offsets, blockers = bs.sitting_positions(world, seat, -back)
            # The armrests at ±0.685 m leave one sitter in the middle.
            self.assertEqual(len(offsets), 1)
            self.assertLessEqual(abs(offsets[0]), .25)
            self.assertEqual(blockers, ['Bench solid'])

    def test_without_armrests_three_sitters(self):
        parts, box = bench(0., armrest=False)
        world = FakeWorld(parts, [box])
        seat, = bs.seat_surfaces(world)
        offsets, _ = bs.sitting_positions(world, seat, -bs.backrest_side(world, seat))
        self.assertEqual(offsets, [0.0, -0.6, 0.6])

    def test_bag_blocks_the_middle(self):
        parts, box = bench(15., bag=True)
        world = FakeWorld(parts, [box])
        seat, = bs.seat_surfaces(world)
        offsets, _ = bs.sitting_positions(world, seat, -bs.backrest_side(world, seat))
        self.assertEqual(offsets, [])

    def test_stand_point_clears_bench_box(self):
        for yaw in (0., 45., 100.):
            parts, box = bench(yaw)
            world = FakeWorld(parts, [box])
            seat, = bs.seat_surfaces(world)
            back = bs.backrest_side(world, seat)
            forward = -back * np.array([seat['axis'][1], -seat['axis'][0]])
            p, distance, gap, clearance = bs.stand_point(world, seat, seat['centre'], forward)
            square = sh.box(p[0]-bs.PLAYER_HALF, p[1]-bs.PLAYER_HALF, p[0]+bs.PLAYER_HALF, p[1]+bs.PLAYER_HALF)
            self.assertGreaterEqual(square.distance(world.box_shapes[0]), bs.STAND_MARGIN - 1e-9)
            self.assertLess(square.distance(world.box_shapes[0]), bs.STAND_MARGIN + .011)
            self.assertLessEqual(gap, bs.MAX_STAND_GAP)

    def test_window_sill_is_not_a_seat(self):
        sill = cuboid(0, .45, 0, 2.0, .04, .15)
        world = FakeWorld([('Sill', 'solid', sill)], [[0, 0, 1.0, .09, 0]])
        self.assertEqual(bs.seat_surfaces(world), [])


# ---------------------------------------------------------- baked world

def colliders():
    """Independent PG01 box reader (as Tools/Crowd/routes.py)."""
    with gzip.open(bs.SMICHOV / 'Ground.bytes', 'rb') as f:
        magic, groups, count = struct.unpack('<4sII', f.read(12))
        assert magic == b'PG01'
        for _ in range(groups):
            _, n = struct.unpack('<BI', f.read(5))
            f.seek(36 * n, 1)
        boxes = np.frombuffer(f.read(), dtype='<f4').reshape(count, 5).astype(float)
    x, z, w, h, yaw = (c[:, None] for c in boxes.T)
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    u, v = w * [-1, 1, 1, -1], h * [-1, -1, 1, 1]
    return sh.polygons(np.stack((x + c*u + s*v, z - s*u + c*v), axis=-1))


class BakedWorld(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = bs.World()
        with (HERE / 'seats.csv').open(encoding='utf-8', newline='') as source:
            cls.rows = list(csv.DictReader(source))
        cls.candidates = [r for r in cls.rows if r['status'] == 'candidate']
        cls.boxes = colliders()
        cls.box_tree = sh.STRtree(cls.boxes)

    def test_outputs_current(self):
        table, summary = bs.render(bs.number(bs.study(self.world)))
        self.assertEqual(table, (HERE / 'seats.csv').read_text(encoding='utf-8'))
        self.assertEqual(summary, (HERE / 'summary.json').read_text(encoding='utf-8'))

    def test_seated_residents_match_and_are_excluded(self):
        seated = [r for r in bs.read_csv(bs.RESOURCES / 'Crowd/Promenades.csv') if r['role'] == '4']
        self.assertEqual(len(seated), 3)
        for r in seated:
            x, z, yaw = float(r['x0']), float(r['z0']), float(r['heading'])
            near = [row for row in self.rows if math.hypot(float(row['x']) - x, float(row['z']) - z) < .30]
            self.assertEqual(len(near), 1, (x, z))
            row = near[0]
            self.assertEqual(row['status'], 'rejected')
            self.assertIn('resident is already here', row['reason'])
            # Facing found from the backrest agrees with the hand-set resident.
            self.assertAlmostEqual((float(row['yaw']) - yaw + 180) % 360 - 180, 0, delta=.1)
            # The slat height matches the resident's recorded slat height.
            self.assertAlmostEqual(float(row['slat_above_root']), float(r['start']), delta=.001)

    def test_player_uses_only_candidate_rows(self):
        target = bs.SMICHOV / 'Benches.csv'
        self.assertEqual(bs.runtime(self.rows), target.read_text(encoding='utf-8'))

    def test_candidates_cover_three_districts(self):
        found = {r['district'] for r in self.candidates}
        self.assertTrue({'Anděl', 'Ženské domovy', 'Na Knížecí'} <= found, found)
        # No public bench exists at Na Konvářce in the current packs.
        self.assertFalse([r for r in self.candidates if r['district'] == 'Na Konvářce'])

    def test_candidate_seat_has_slats_under_the_hips(self):
        for r in self.candidates:
            x, z, yaw, top = float(r['x']), float(r['z']), float(r['yaw']), float(r['y'])
            f, right = bs.frame(yaw)
            hips = bs.rect((x, z), f, right, bs.HIP_HALF, -.15, .15)
            idx = [i for i in self.world.near(hips)
                   if abs(self.world.tri_lo[i, 1] - top) < .001 and abs(self.world.tri_hi[i, 1] - top) < .001]
            area = sh.union_all(sh.polygons(self.world.tri[idx][:, :, [0, 2]])).intersection(hips).area
            self.assertGreater(area, .55 * hips.area, r['id'])

    def test_candidate_static_clearance(self):
        for r in self.candidates:
            sx, sz = float(r['stand_x']), float(r['stand_z'])
            square = sh.box(sx-bs.PLAYER_HALF, sz-bs.PLAYER_HALF, sx+bs.PLAYER_HALF, sz+bs.PLAYER_HALF)
            near = self.box_tree.query(square.buffer(1))
            gap = min(square.distance(self.boxes[i]) for i in near)
            self.assertGreaterEqual(gap, bs.STAND_MARGIN - 1e-6, r['id'])
            self.assertAlmostEqual(gap, float(r['stand_clearance']), delta=.001)
            # Seated knees and shoes clear every box except the seat's own.
            f, right = bs.frame(float(r['yaw']))
            root = np.array([float(r['x']), float(r['z'])])
            legs = bs.rect(root + f*bs.LEGS_AHEAD, f, right, bs.LEGS_HALF_ACROSS, -bs.LEGS_HALF_ALONG, bs.LEGS_HALF_ALONG)
            hits = [i for i in self.box_tree.query(legs, predicate='intersects') if i != int(r['box'])]
            self.assertEqual(hits, [], r['id'])
            # The stand point lies ahead of the seat, within reach of a sitter.
            ahead = (np.array([sx, sz]) - root) @ f
            self.assertGreater(ahead, float(r['seat_depth'])/2)
            self.assertLess(ahead, float(r['seat_depth'])/2 + bs.PLAYER_HALF*math.sqrt(2) + bs.MAX_STAND_GAP)

    def test_candidate_foot_ground(self):
        g = self.world.ground
        for r in self.candidates:
            sx, sz = float(r['stand_x']), float(r['stand_z'])
            y, kind = g.support(sx, sz)
            self.assertTrue(np.isfinite(y[0]) and kind[0] >= 0, r['id'])
            self.assertAlmostEqual(y[0], float(r['stand_y']), delta=.001)
            self.assertTrue(g.footing(sx, sz)[0], r['id'])
            # Probe ±0.25 m myself: the walking grade rule of WalkModel.Footing.
            probes = [g.terrain(sx+dx, sz+dz)[0][0] for dx, dz in ((0, 0), (-.25, 0), (.25, 0), (0, -.25), (0, .25))]
            self.assertLessEqual(max(probes) - min(probes), bs.MAX_SPREAD)
            self.assertTrue(bs.SEAT_LOW <= float(r['y']) - y[0] <= bs.SEAT_HIGH, r['id'])
            self.assertGreater(float(r['approach_m']), 0 if kind[0] else -1)

    def test_candidate_moving_walkers(self):
        walkers, still = [], []
        for p in bs.read_csv(bs.RESOURCES / 'Crowd/Promenades.csv'):
            a = (float(p['x0']), float(p['z0']))
            b = (float(p['x1']), float(p['z1']))
            (walkers if p['role'] == '0' else still).append(sh.LineString([a, b]) if a != b else sh.Point(a))
        self.assertGreater(len(walkers), 50)
        for r in self.candidates:
            sx, sz = float(r['stand_x']), float(r['stand_z'])
            square = sh.box(sx-bs.PLAYER_HALF, sz-bs.PLAYER_HALF, sx+bs.PLAYER_HALF, sz+bs.PLAYER_HALF)
            gap = min(square.distance(w) for w in walkers) - bs.RESIDENT_HALF
            self.assertGreaterEqual(gap, bs.WALKER_MARGIN, r['id'])
            self.assertGreaterEqual(min(sh.Point(float(r['x']), float(r['z'])).distance(s) for s in still),
                                    bs.STILL_MARGIN, r['id'])

    def test_rejections_explained(self):
        for r in self.rows:
            if r['status'] == 'rejected':
                self.assertTrue(r['reason'], r['id'])
        summary = json.loads((HERE / 'summary.json').read_text(encoding='utf-8'))
        self.assertEqual(summary['candidates'], len(self.candidates))


if __name__ == '__main__':
    unittest.main()
