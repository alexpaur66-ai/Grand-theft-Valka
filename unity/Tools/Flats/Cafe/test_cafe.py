"""Clearance, reach, outside view, hidden parts and placement for the café."""
from pathlib import Path
import json
import sys
import unittest

import numpy as np
import shapely as sh
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cafe  # noqa: E402
from layout import FRONT, SWATCHES, turn_vectors  # noqa: E402

BODY = .28          # WalkContacts.Half: the walker is a 0.56 m square
REACH = 1.16        # FlatView.CafeTarget
EXIT_REACH = 1.19   # FlatVisit.CanLeave
EYE = 1.65          # WalkModel.EyeHeight
FAR = cafe.Anchor((-38.6, 1.5), (.6, -.8), 4.2, 4.6, True)
SITE = "35184401000471"


def footprint(block):
    _, x, z, width, depth, turn = block
    corners = [(-width/2, 0, -depth/2), (width/2, 0, -depth/2),
               (width/2, 0, depth/2), (-width/2, 0, depth/2)]
    return sh.Polygon(turn_vectors(corners, turn)[:, (0, 2)] + (x, z))


def free_space(room):
    """Where the walker's centre may stand: the room minus every block grown by the body."""
    inside = sh.box(cafe.LEFT, FRONT, cafe.RIGHT, cafe.BACK).buffer(-BODY, join_style="mitre")
    grown = [footprint(b).buffer(BODY, join_style="mitre") for b in room.blocks if b[0] != "wall"]
    space = inside.difference(unary_union(grown))
    start = sh.Point(room.flat.arrival[0], room.flat.arrival[1])
    parts = getattr(space, "geoms", [space])
    return next(p for p in parts if p.covers(start))


def ray_hits(triangles, origin, target):
    d = np.asarray(target, float) - origin
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    e1, e2 = b-a, c-a
    p = np.cross(d, e2)
    det = (e1*p).sum(1)
    ok = abs(det) > 1e-12
    inv = np.where(ok, 1/np.where(ok, det, 1), 0)
    s = origin - a
    u = (s*p).sum(1)*inv
    q = np.cross(s, e1)
    v = (q*d).sum(1)*inv
    t = (q*e2).sum(1)*inv
    hit = ok & (u >= 0) & (v >= 0) & (u+v <= 1) & (t > 1e-6) & (t < 1)
    return t[hit]


class CafeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.room = cafe.build_room()
        cls.geometry = cls.room.geometry()
        cls.full, cls.ranges = cls.room.full_geometry()
        cls.space = free_space(cls.room)

    def test_door_at_the_west_end_and_windows_clear_of_it(self):
        self.assertAlmostEqual(2*cafe.DOOR_HALF, 1.13, places=6)
        self.assertLess(cafe.LEFT, -cafe.DOOR_HALF - .1)
        edges = sorted((u-w/2, u+w/2) for u, _, _, w in cafe.WINDOWS)
        self.assertGreater(edges[0][0], cafe.DOOR_HALF + .1)
        for (_, b), (a, _) in zip(edges, edges[1:]):
            self.assertGreater(a, b, "pier between the windows")
        self.assertLess(edges[-1][1], cafe.RIGHT - .05)

    def test_blocks_inside_walls_and_apart(self):
        inside = sh.box(cafe.LEFT, FRONT, cafe.RIGHT, cafe.BACK)
        shapes = [(b, footprint(b)) for b in self.room.blocks if b[0] != "wall"]
        for i, (b, s) in enumerate(shapes):
            self.assertTrue(inside.buffer(1e-6).covers(s), b[0])
            for other, t in shapes[i+1:]:
                self.assertLessEqual(s.intersection(t).area, 1e-4, (b[:3], other[:3]))

    def test_every_interaction_and_the_exit_is_reachable(self):
        names = [kind for kind, *_ in self.room.actions]
        # FlatPlan stores places in a dictionary: a repeated key fails to load.
        self.assertEqual(sorted(names), sorted({"exit", "counter", "pickup",
                                                *(f"table{i}" for i in range(len(cafe.TABLES)))}))
        for kind, x, z in self.room.actions:
            with self.subTest(action=kind):
                reach = EXIT_REACH if kind == "exit" else REACH
                self.assertLessEqual(self.space.distance(sh.Point(x, z)), reach - .3)

    def test_counter_and_pickup_are_told_apart(self):
        places = {kind: np.array((x, z)) for kind, x, z in self.room.actions}
        self.assertGreater(np.linalg.norm(places["counter"] - places["pickup"]), 1.2)
        # From where the walker stands in front of the till, the till is the
        # nearest target and the pickup is too far to be chosen by mistake.
        stand = np.array(sh.ops.nearest_points(self.space, sh.Point(*places["counter"]))[0].coords[0])
        for kind, where in places.items():
            if kind != "counter":
                self.assertGreater(np.linalg.norm(where-stand), np.linalg.norm(places["counter"]-stand), kind)

    def test_free_floor_and_turning_room(self):
        self.assertGreater(self.space.area, 9.0)
        for x, z in ((.0, 2.0), (1.5, 3.3), (3.0, 3.4)):
            self.assertTrue(self.space.covers(sh.Point(x, z).buffer(.6-BODY)), (x, z))

    def test_outside_view_through_both_windows(self):
        p, _, idx, _, colors = self.geometry
        tris = p[idx]
        glass = colors[idx[:, 0], 3] == SWATCHES.index("glass")
        solid = tris[~glass]
        for eye in ((1.0, EYE, 2.3), (2.4, EYE, 2.3), (3.6, EYE, 2.0)):
            self.assertTrue(self.space.covers(sh.Point(eye[0], eye[2])), eye)
            for u, sill, head, width in self.room.flat.windows:
                for fx in (-.3, 0, .3):
                    for fy in (.45, .6, .7):
                        target = (u+fx*width, sill+fy*(head-sill), -.07)
                        self.assertEqual(ray_hits(solid, np.array(eye), target).size, 0, (eye, target))

    def test_lights(self):
        p, _, idx, _, colors = self.geometry
        mats = colors[idx[:, 0], 3]
        tris = p[idx]
        counter = next(footprint(b) for b in self.room.blocks if b[0] == "counter")
        centres = tris.mean(1)
        on_counter = counter.contains(sh.points(centres[:, (0, 2)]))
        lamp = mats == SWATCHES.index("lamp")
        glow = mats == SWATCHES.index("glow")
        # The lit pastry case follows the lamp channel with its task light.
        self.assertTrue((lamp & on_counter).any())
        self.assertFalse((lamp & ~on_counter).any())
        lamps = [sh.Point(x, z).buffer(.3) for x, _, z in self.room.ceiling]
        stray = glow & ~np.array([any(l.contains(sh.Point(c[0], c[2])) for l in lamps) for c in centres])
        self.assertFalse(stray.any())
        self.assertEqual(len(self.room.ceiling), len(cafe.TABLES) + 1)
        (lx, ly, lz), = self.room.task
        self.assertTrue(counter.contains(sh.Point(lx, lz)) and cafe.COUNTER_TOP < ly < 1.5)

    def test_hidden_parts_sit_on_the_counter_and_tables(self):
        names = [name for name, *_ in self.ranges]
        self.assertEqual(tuple(names), cafe.PARTS)
        self.assertEqual(len(names), 3 * (len(cafe.TABLES) + 1))
        p = self.full[0]
        self.assertEqual(self.ranges[0][1], len(self.geometry[0]), "parts follow the room")
        tops = {"counter": (cafe.PICKUP, cafe.COUNTER_TOP)}
        tops.update({f"table{i}": (xz, .75) for i, xz in enumerate(cafe.TABLES)})
        for name, start, end in self.ranges:
            with self.subTest(part=name):
                (x, z), y = tops[name.split()[0]]
                v = p[start:end]
                self.assertGreater(end, start)
                self.assertAlmostEqual(v[:, 1].min(), y, delta=.002)
                self.assertLess(v[:, 1].max(), y + .15)
                self.assertLess(np.hypot(v[:, 0]-x, v[:, 2]-z).max(), .3)
        # Parts are not shadow casters: hidden cups must not darken the bake.
        shade = self.full[3]
        first = self.ranges[0][1]
        idx = self.full[2]
        self.assertFalse(shade[idx[:, 0] >= first].any())

    def test_furniture_stands_on_the_floor_inside_its_footprint(self):
        for name in ("counter", "back bar", "cup station", "table", "chair"):
            for block in [b for b in self.room.blocks if b[0] == name]:
                _, x, z, w, d, turn = block
                with self.subTest(item=name, x=x, z=z):
                    models = [m for m, c, t, *_ in self.room._pieces if c == (x, 0, z) and t == turn]
                    self.assertEqual(len(models), 1)
                    v = np.asarray(models[0].vertices)
                    self.assertAlmostEqual(v[:, 1].min(), 0, delta=.001)
                    loose = .011 if name != "table" else .35-w/2  # the round top overhangs
                    self.assertLessEqual(np.abs(v[:, 0]).max(), w/2 + loose)
                    self.assertLessEqual(np.abs(v[:, 2]).max(), d/2 + loose)

    def test_winding_and_no_geometry_outside_the_street_wall(self):
        p, n, idx, _, _ = self.full
        a, b, c = idx.T
        facing = (np.cross(p[b]-p[a], p[c]-p[a]) * (n[a]+n[b]+n[c])).sum(1)
        self.assertTrue((facing > 0).all())
        self.assertGreaterEqual(p[:, 2].min(), -.06 - 1e-9)   # FlatView clips at -0.055
        self.assertLessEqual(p[:, 2].max(), cafe.BACK + 1e-9)
        self.assertGreaterEqual(p[:, 0].min(), cafe.LEFT - 1e-9)
        self.assertLessEqual(p[:, 0].max(), cafe.RIGHT + 1e-9)
        self.assertGreaterEqual(p[:, 1].min(), -.001)
        self.assertLessEqual(p[:, 1].max(), cafe.HEIGHT + 1e-9)
        self.assertLess(len(idx), 120000)

    def test_independent_of_world_pose(self):
        there = cafe.build_room(FAR)
        mine, theirs = self.room.full_geometry(), there.full_geometry()
        for a, b in zip(mine[0], theirs[0]):
            np.testing.assert_array_equal(a, b)
        self.assertEqual(mine[1], theirs[1])
        a, b = self.room.plan().splitlines(), there.plan().splitlines()
        self.assertEqual(a[1:], b[1:], "only the door row may depend on the anchor")
        self.assertEqual(b[0].split(",")[:8], ["door", "Cafe", "-38.600000", "1.500000",
                                               "0.600000", "-0.800000", "4.200000", "4.600000"])

    def test_anchor_is_the_seeded_bay_0_door_of_232_4(self):
        anchor = cafe.load_anchor()
        self.assertTrue(anchor.placed)
        data = json.loads((cafe.FLATS.parent / "Smichov/data/buildings.json").read_text("utf-8"))
        site = next(b for b in data if b["id"] == SITE)
        outline = np.reshape(site["outline"], (-1, 2))
        west, east = outline[1], outline[2]           # the mapped south (Plzeňská) edge
        along = (east-west)/np.linalg.norm(east-west)
        out = np.array((along[1], -along[0]))
        np.testing.assert_allclose(anchor.outward, out, atol=1e-6)
        # Door centre U 1.075 m (bay 0 starts at 0.47, panel 0.51-1.64), plane 0.076 m out.
        np.testing.assert_allclose(anchor.door, west + 1.075*along + .076*out, atol=1e-5)
        # The street landing used by the map is inside FlatPlan.AtDoor.
        landing = np.asarray(anchor.door) + .644*out
        leg = landing - anchor.door
        ox, oz = anchor.outward
        depth, across = leg @ anchor.outward, leg[1]*ox - leg[0]*oz
        self.assertTrue(.1 <= depth <= 1.45 and abs(across) <= .84, (depth, across))
        self.assertGreater(anchor.floor, anchor.approach)
        self.assertLess(anchor.floor - anchor.approach, .2, "a single low step up")

    def test_room_fits_inside_building_232_4(self):
        data = json.loads((cafe.FLATS.parent / "Smichov/data/buildings.json").read_text("utf-8"))
        site = next(b for b in data if b["id"] == SITE)
        outline = sh.Polygon(np.reshape(site["outline"], (-1, 2)))
        f = cafe.flat()
        room = sh.Polygon([f.world(x, z) for x, z in ((cafe.LEFT, FRONT), (cafe.RIGHT, FRONT),
                                                       (cafe.RIGHT, cafe.BACK), (cafe.LEFT, cafe.BACK))])
        self.assertTrue(outline.buffer(1e-6).contains(room))
        self.assertLess(outline.exterior.distance(sh.Point(f.door)), .1)
        self.assertGreaterEqual(site["height"], cafe.HEIGHT)
        # The east wall stays in the two seeded bays (U < 6.22 m).
        self.assertLess(1.075 + cafe.RIGHT, 6.22)

    def test_deterministic(self):
        again = cafe.build_room().full_geometry()
        for mine, theirs in zip(self.full, again[0]):
            np.testing.assert_array_equal(mine, theirs)


class PackTests(unittest.TestCase):
    def test_pack_has_the_room_and_hidden_parts_at_the_anchor(self):
        import gzip
        import struct
        import tempfile
        import build_cafe
        room = cafe.build_room()
        stub = lambda p, *a, **k: np.zeros((len(p), 4), np.uint8)  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp:
            path = build_cafe.pack(room, tmp, bake=stub)
            raw = gzip.decompress(path.read_bytes())
            plan = (Path(tmp) / "CafePlan.csv").read_text("ascii")
            again = build_cafe.pack(room, tmp, bake=stub).read_bytes()
            self.assertEqual(gzip.decompress(again), raw, "deterministic")
        magic, size = struct.unpack_from("<4sI", raw)
        self.assertEqual(magic, b"PD01")
        batches = json.loads(raw[8:8+size])["batches"]
        self.assertEqual([b["part"] for b in batches], ["Cafe", *cafe.PARTS])
        self.assertTrue(all(b["name"] == "flat" for b in batches))
        self.assertTrue(plan.startswith("door,Cafe,-43.691125,13.478727,"))
        pts = np.frombuffer(raw, "<f4", batches[0]["nv"]*3, 8+size).reshape(-1, 3)
        f = cafe.flat()
        corners = [f.world(x, z) for x in (cafe.LEFT, cafe.RIGHT) for z in (-.07, cafe.BACK)]
        lo, hi = np.min(corners, 0), np.max(corners, 0)
        self.assertTrue((pts[:, [0, 2]] >= lo - .01).all() and (pts[:, [0, 2]] <= hi + .01).all())
        self.assertAlmostEqual(float(pts[:, 1].min()), 1.664, places=3)


if __name__ == "__main__":
    unittest.main()
