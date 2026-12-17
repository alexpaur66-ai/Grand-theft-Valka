"""Clearance, exit, outside view and pose independence for the print shop."""
from pathlib import Path
import json
import sys
import unittest

import numpy as np
import shapely as sh
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shop  # noqa: E402
from layout import FRONT, SWATCHES, turn_vectors  # noqa: E402

BODY = .28          # WalkContacts.Half: the walker is a 0.56 m square
REACH = 1.43        # FlatPlan.Near default
EXIT_REACH = 1.19   # FlatVisit.CanLeave
EYE = 1.65          # WalkModel.EyeHeight
FAR = (shop.Anchor((-38.6, 1.5), (.6, -.8), 4.2, 4.6, True))


def footprint(block):
    _, x, z, width, depth, turn = block
    corners = [(-width/2, 0, -depth/2), (width/2, 0, -depth/2),
               (width/2, 0, depth/2), (-width/2, 0, depth/2)]
    return sh.Polygon(turn_vectors(corners, turn)[:, (0, 2)] + (x, z))


def free_space(room):
    """Where the walker's centre may stand: the room minus every block grown by the body."""
    inside = sh.box(shop.LEFT, FRONT, shop.RIGHT, shop.BACK).buffer(-BODY, join_style="mitre")
    grown = [footprint(b).buffer(BODY, join_style="mitre") for b in room.blocks if b[0] != "wall"]
    space = inside.difference(unary_union(grown))
    start = sh.Point(room.flat.arrival[0], room.flat.arrival[1])
    parts = getattr(space, "geoms", [space])
    return next(p for p in parts if p.covers(start))


def ray_hits(triangles, origin, target):
    """Fractions along origin->target where the segment crosses a triangle."""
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


class PrintShopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.room = shop.build_room()
        cls.geometry = cls.room.geometry()
        cls.space = free_space(cls.room)

    def test_compact_frontage_and_central_door(self):
        self.assertTrue(4 <= shop.RIGHT-shop.LEFT <= 5)
        self.assertAlmostEqual(shop.LEFT + shop.RIGHT, 0)
        self.assertGreaterEqual(2*shop.DOOR_HALF, .9)
        for u, sill, head, width in shop.WINDOWS:
            self.assertGreater(abs(u)-width/2, shop.DOOR_HALF + .1, "pier between door and window")
            self.assertLess(abs(u)+width/2, shop.RIGHT - .05)

    def test_central_path_is_clear_to_the_counter(self):
        counter = next(footprint(b) for b in self.room.blocks if b[0] == "counter")
        end = counter.bounds[1]
        path = sh.box(-shop.PATH_HALF, FRONT, shop.PATH_HALF, end)
        for block in self.room.blocks:
            if block[0] != "wall":
                self.assertLessEqual(footprint(block).intersection(path).area, 1e-6, block[0])
        # The walker fits the whole length of the path.
        self.assertTrue(self.space.covers(sh.LineString([(0, FRONT+BODY+.01), (0, end-BODY-.01)])))

    def test_blocks_inside_walls_and_apart(self):
        inside = sh.box(shop.LEFT, FRONT, shop.RIGHT, shop.BACK)
        shapes = [(b, footprint(b)) for b in self.room.blocks if b[0] != "wall"]
        for i, (b, s) in enumerate(shapes):
            self.assertTrue(inside.buffer(1e-6).covers(s), b[0])
            for other, t in shapes[i+1:]:
                self.assertLessEqual(s.intersection(t).area, 1e-4, (b[0], other[0]))

    def test_every_interaction_and_the_exit_is_reachable(self):
        self.assertTrue(self.space.covers(sh.Point(*self.room.flat.arrival[:2])))
        names = [kind for kind, *_ in self.room.actions]
        # FlatPlan stores places in a dictionary: a repeated key fails to load.
        self.assertEqual(sorted(names), sorted({"exit", "print", "lamp", "counter", "cameras"}))
        for kind, x, z in self.room.actions:
            with self.subTest(action=kind):
                reach = EXIT_REACH if kind == "exit" else REACH
                # Keep a margin so a walker who stops a little short still gets the prompt.
                self.assertLessEqual(self.space.distance(sh.Point(x, z)), reach - .3)

    def test_free_floor_and_turning_room(self):
        self.assertGreater(self.space.area, 8.0)
        # A 1.2 m turning circle by the counter and the light table.
        for x, z in ((0., 3.6), (-1.2, 4.3)):
            self.assertTrue(self.space.covers(sh.Point(x, z).buffer(.6-BODY)), (x, z))

    def test_outside_view_through_both_windows(self):
        p, _, idx, _, colors = self.geometry
        tris = p[idx]
        glass = colors[idx[:, 0], 3] == SWATCHES.index("glass")
        solid = tris[~glass]
        # Stand back from each window, inside the free floor, and look out.
        for eye_z in (1.3, 2.4):
            for u, sill, head, width in self.room.flat.windows:
                eye = (u*.6, EYE, eye_z)
                self.assertTrue(self.space.covers(sh.Point(eye[0], eye_z)), eye)
                for fx in (-.3, 0, .3):
                    for fy in (.45, .7, .9):  # above the low window display
                        target = (u+fx*width, sill+fy*(head-sill), -.07)
                        self.assertEqual(ray_hits(solid, np.array(eye), target).size, 0, (eye, target))

    def test_light_table_glows_and_is_lit(self):
        p, _, idx, _, colors = self.geometry
        mats = colors[idx[:, 0], 3]
        tris = p[idx]
        area = np.linalg.norm(np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0]), axis=1)/2
        table = next(b for b in self.room.blocks if b[0] == "light table")
        on_table = footprint(table).contains(sh.points(tris.mean(1)[:, (0, 2)]))
        glow = mats == SWATCHES.index("glow")
        lamp = mats == SWATCHES.index("lamp")
        # The diffuser uses the lamp swatch, so PragueRoom.hlsl switches its
        # emission with the reading-lamp channel that also drives its task light.
        top = lamp & on_table & (abs(tris[:, :, 1].mean(1) - .9) < .01)
        self.assertGreater(area[top].sum()/2, .5)  # the diffuser's upward face, m²
        self.assertFalse((glow & on_table).any(), "ceiling switch must not drive the table")
        self.assertFalse((lamp & ~on_table).any(), "only the light table follows the lamp switch")
        # Ceiling glow is only on the pendant lamps.
        lamps = [sh.Point(x, z).buffer(.3) for x, _, z in self.room.ceiling]
        stray = glow & ~np.array([any(l.contains(sh.Point(c[0], c[2])) for l in lamps)
                                  for c in tris.mean(1)])
        self.assertFalse(stray.any())
        (lx, ly, lz), = self.room.task
        self.assertTrue(footprint(table).contains(sh.Point(lx, lz)) and .9 < ly < 1.1)
        self.assertEqual(len(self.room.ceiling), 3)

    def test_photo_mount_faces_the_room_at_eye_level(self):
        plane = np.asarray(self.room.print_plane)
        self.assertAlmostEqual(float(self.room.print_normal[0]), 1, places=6)
        self.assertTrue((plane[:, 0] > shop.LEFT).all() and (plane[:, 0] < shop.LEFT + .2).all())
        self.assertTrue(1.2 < plane[:, 1].mean() < 2.0)
        width = np.ptp(plane[:, 2])
        height = np.ptp(plane[:, 1])
        self.assertAlmostEqual(width/height, 1.5, places=2)

    def test_furniture_stands_on_the_floor_inside_its_footprint(self):
        for name in ("counter", "shelves", "light table", "vitrine", "window bench"):
            for block in [b for b in self.room.blocks if b[0] == name]:
                _, x, z, w, d, turn = block
                with self.subTest(item=name, x=x):
                    models = [m for m, c, t, *_ in self.room._pieces if c == (x, 0, z) and t == turn]
                    self.assertEqual(len(models), 1)
                    v = np.asarray(models[0].vertices)
                    self.assertAlmostEqual(v[:, 1].min(), 0, delta=.001)
                    self.assertLessEqual(np.abs(v[:, 0]).max(), w/2 + .011)
                    self.assertLessEqual(np.abs(v[:, 2]).max(), d/2 + .011)

    def test_winding_and_no_geometry_outside_the_street_wall(self):
        p, n, idx, _, _ = self.geometry
        a, b, c = idx.T
        facing = (np.cross(p[b]-p[a], p[c]-p[a]) * (n[a]+n[b]+n[c])).sum(1)
        self.assertTrue((facing > 0).all())
        self.assertGreaterEqual(p[:, 2].min(), -.06 - 1e-9)   # FlatView clips at -0.055
        self.assertLessEqual(p[:, 2].max(), shop.BACK + 1e-9)
        self.assertGreaterEqual(p[:, 1].min(), -.001)
        self.assertLessEqual(p[:, 1].max(), shop.HEIGHT + 1e-9)
        self.assertLess(len(idx), 90000)

    def test_independent_of_world_pose(self):
        here = self.room
        there = shop.build_room(FAR)
        for mine, theirs in zip(self.geometry, there.geometry()):
            np.testing.assert_array_equal(mine, theirs)
        a, b = here.plan().splitlines(), there.plan().splitlines()
        self.assertEqual(a[1:], b[1:], "only the door row may depend on the anchor")
        self.assertEqual(b[0].split(",")[:8], ["door", "PrintShop", "-38.600000", "1.500000",
                                               "0.600000", "-0.800000", "4.200000", "4.600000"])
        # Flat.world agrees with FlatPlan.At: Door + x*(-Oz, Ox) - z*Outward.
        f = there.flat
        for x, z in ((0, 0), (1.2, 3.0), (-2.3, 6.0)):
            ox, oz = f.outward
            want = (f.door[0] + x*-oz - z*ox, f.door[1] + x*ox - z*oz)
            np.testing.assert_allclose(f.world(x, z), want, atol=1e-12)

    def test_anchor_is_the_confirmed_fotografie_door(self):
        anchor = shop.load_anchor()
        self.assertTrue(anchor.placed)
        np.testing.assert_allclose(anchor.door, (-2.056, 35.012))
        self.assertEqual((anchor.approach, anchor.floor), (.676, .715))
        # Inward Unity yaw -8.053 deg, the convention FlatPlan.Yaw uses.
        ox, oz = anchor.outward
        self.assertAlmostEqual(np.degrees(np.arctan2(-ox, -oz)), -8.053, places=3)
        # The street landing is in front of the door, inside FlatPlan.AtDoor.
        leg = np.subtract((-1.966, 34.374), anchor.door)
        depth, across = leg @ anchor.outward, leg[1]*ox - leg[0]*oz
        self.assertTrue(.1 <= depth <= 1.45 and abs(across) <= .84, (depth, across))
        self.assertLess(abs(.676 - anchor.approach), .24)
        self.assertAlmostEqual(2*shop.DOOR_HALF, 1.13, places=6)

    def test_room_fits_inside_building_35184401000473(self):
        # Mapped outline (OSM via Tools/Smichov/data/buildings.json, ODbL).
        data = json.loads((shop.FLATS.parent / "Smichov/data/buildings.json").read_text("utf-8"))
        site = next(b for b in data if b["id"] == "35184401000473")
        outline = sh.Polygon(np.reshape(site["outline"], (-1, 2)))
        f = shop.flat()
        room = sh.Polygon([f.world(x, z) for x, z in ((shop.LEFT, FRONT), (shop.RIGHT, FRONT),
                                                       (shop.RIGHT, shop.BACK), (shop.LEFT, shop.BACK))])
        self.assertTrue(outline.buffer(1e-6).contains(room))
        # The door plane stands just in front of the mapped street face.
        self.assertLess(outline.exterior.distance(sh.Point(f.door)), .1)
        self.assertGreaterEqual(site["height"], shop.HEIGHT)

    def test_deterministic(self):
        again = shop.build_room().geometry()
        for mine, theirs in zip(self.geometry, again):
            np.testing.assert_array_equal(mine, theirs)


class PackTests(unittest.TestCase):
    """The standalone builder, with a stub in place of the Blender light bake."""

    def test_pack_has_the_room_and_a_hidden_print_mount_at_the_anchor(self):
        import gzip
        import struct
        import tempfile
        import build_shop
        room = shop.build_room()
        stub = lambda p, *a, **k: np.zeros((len(p), 4), np.uint8)  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp:
            path = build_shop.pack(room, tmp, bake=stub)
            raw = gzip.decompress(path.read_bytes())
            plan = (Path(tmp) / "PrintShopPlan.csv").read_text("ascii")
            again = build_shop.pack(room, tmp, bake=stub).read_bytes()
            self.assertEqual(gzip.decompress(again), raw, "deterministic")
        magic, size = struct.unpack_from("<4sI", raw)
        self.assertEqual(magic, b"PD01")
        batches = json.loads(raw[8:8+size])["batches"]
        self.assertEqual([(b["name"], b["part"]) for b in batches], [("flat", "PrintShop"), ("flat", "print")])
        self.assertTrue(plan.startswith("door,PrintShop,-2.056000,35.012000,"))
        # World positions sit at the anchored shop: first vertex block of the art.
        pts = np.frombuffer(raw, "<f4", batches[0]["nv"]*3, 8+size).reshape(-1, 3)
        f = shop.flat()
        corners = [f.world(x, z) for x in (shop.LEFT, shop.RIGHT) for z in (-.07, shop.BACK)]
        lo, hi = np.min(corners, 0), np.max(corners, 0)
        self.assertTrue((pts[:, [0, 2]] >= lo - .01).all() and (pts[:, [0, 2]] <= hi + .01).all())
        self.assertAlmostEqual(float(pts[:, 1].min()), .715, places=3)


if __name__ == "__main__":
    unittest.main()
