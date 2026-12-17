"""Check the packed apartments against their generated plans and the installed street."""
import csv
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build import layout
from layout import CITY, FRONT, HILL, RES, turn_vectors
from Domovy.domovy import Ground, read_pack

FLATS = HILL, CITY
STREET = RES.parent / "Smichov"
OPENING_TOLERANCE = 0.01  # metres, for the alignment of the two independently baked layers


def district_origin(flat):
    return flat.door[0], flat.floor, flat.door[1]


def local_vertices(flat, points):
    return turn_vectors(points - district_origin(flat), -flat.yaw)


def facade_triangles(flat, houses):
    """Street-facing atlas panels in the local frame of the front door."""
    nearby = []
    for batch in houses:
        if batch["texture"] != "Smichov/FacadeBays":
            continue
        p = local_vertices(flat, batch["positions"])
        x, y, z = p.T
        n = turn_vectors(batch["normals"], -flat.yaw)
        front = (
            (flat.left-.1 <= x) & (x <= flat.right+.1)
            & (flat.approach-flat.floor-.1 <= y) & (y <= flat.height)
            & (abs(z) < .20) & (n[:, 2] < -.999)
        )
        indices = batch["indices"]
        nearby.append(p[indices[front[indices].all(axis=1)]])
    return np.concatenate(nearby)


def ray_depths(triangles, x, y):
    """Depths at which an XY point crosses a surface in a front-facing view."""
    a, b, c = triangles.transpose(1, 0, 2)
    u, v = b - a, c - a
    det = u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]
    visible = abs(det) > 1e-10
    a, u, v, det = a[visible], u[visible], v[visible], det[visible]
    dx, dy = x - a[:, 0], y - a[:, 1]
    s = (dx*v[:, 1] - dy*v[:, 0])/det
    t = (u[:, 0]*dy - u[:, 1]*dx)/det
    hit = (s >= -1e-8) & (t >= -1e-8) & (s+t <= 1+1e-8)
    return (a[:, 2] + s*u[:, 2] + t*v[:, 2])[hit]


def footprint(block):
    _, x, z, width, depth, turn = block
    corners = [(-width/2, 0, -depth/2), (width/2, 0, -depth/2),
               (width/2, 0, depth/2), (-width/2, 0, depth/2)]
    return sh.Polygon(turn_vectors(corners, turn)[:, (0, 2)] + (x, z))


class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rooms = {flat.name: layout(flat) for flat in FLATS}
        cls.packs = {
            flat.name: {batch["part"]: batch for batch in read_pack(RES / f"{flat.name}.bytes")}
            for flat in FLATS
        }

    def test_installed_plan_pack_and_winding(self):
        for flat in FLATS:
            with self.subTest(flat=flat.name):
                room = self.rooms[flat.name]
                p, n, indices, _, colors = room.geometry()
                art = self.packs[flat.name][flat.name]
                mount = self.packs[flat.name]["print"]
                self.assertEqual((RES / f"{flat.name}Plan.csv").read_bytes(), room.plan().encode("ascii"))
                for mesh, points, normals in (
                    (art, p, n), (mount, room.print_plane, [room.print_normal]*len(room.print_plane))
                ):
                    world = turn_vectors(points, flat.yaw) + district_origin(flat)
                    np.testing.assert_array_equal(mesh["positions"], world.astype("<f4"))
                    np.testing.assert_array_equal(mesh["normals"], turn_vectors(normals, flat.yaw).astype("<f4"))
                    a, b, c = mesh["indices"].T
                    vertices, normals = mesh["positions"], mesh["normals"]
                    face = np.cross(vertices[b]-vertices[a], vertices[c]-vertices[a])
                    facing = (face*(normals[a]+normals[b]+normals[c])).sum(axis=1)
                    self.assertTrue((facing > 0).all(), f"bad packed winding in {mesh['part']}")
                np.testing.assert_array_equal(art["indices"], indices)
                np.testing.assert_array_equal(art["colors"], colors)

    def test_district_openings_meet_the_flat_windows_and_doors(self):
        houses = read_pack(STREET / "Houses.bytes")
        for flat in FLATS:
            with self.subTest(flat=flat.name):
                exterior = facade_triangles(flat, houses)
                low, high = exterior.min(axis=1), exterior.max(axis=1)
                entry_y = flat.approach-flat.floor
                entry = (
                    (low[:, 0] > -1) & (high[:, 0] < 1)
                    & (abs(low[:, 1]-entry_y) < .035) & (high[:, 1] > entry_y + 1)
                )
                self.assertTrue(ray_depths(exterior[entry], 0, entry_y+.5).size, "missed the exterior door")
                pack = self.packs[flat.name][flat.name]
                interior = local_vertices(flat, pack["positions"])[pack["indices"]]
                reveal = interior[(interior[:, :, 2].min(axis=1) < FRONT+.30)
                                  & (interior[:, :, 2].max(axis=1) > -.06)]
                for center, sill, head, width in flat.windows:
                    with self.subTest(window=center):
                        tol = OPENING_TOLERANCE
                        lo = np.array([center-width/2, sill])
                        hi = np.array([center+width/2, head])
                        # FlatView clips street scenery inward of local Z = -.055.
                        # The exterior pane must be inside that plane and in front of the room.
                        pane = exterior[
                            (low[:, :2] >= lo-tol).all(axis=1)
                            & (high[:, :2] <= hi+tol).all(axis=1)
                            & (low[:, 2] > -.055) & (high[:, 2] < FRONT)
                        ]
                        self.assertGreater(len(pane), 0, "missing exterior pane")
                        np.testing.assert_allclose(pane[:, :, :2].min(axis=(0, 1)), lo, atol=tol, rtol=0)
                        np.testing.assert_allclose(pane[:, :, :2].max(axis=(0, 1)), hi, atol=tol, rtol=0)
                        for side in (-1, 1):
                            # Let frames, curtains and decorations vary. Each casement
                            # needs a clear line through its reveal from inside the room.
                            self.assertTrue(any(
                                not ((-.06 <= depths) & (depths <= FRONT+.30)).any()
                                for x in (.12, .22, .32)
                                for y in (.32, .50, .68)
                                for depths in [ray_depths(reveal, center+side*x*width, sill+y*(head-sill))]
                            ), "the interior window is blocked")

    def test_entrances_have_street_support(self):
        # The same approaches used by FlatView.RegisterMap.
        x, z = CITY.world(0, -.65)
        heights, kinds = Ground().height(x, z)
        self.assertEqual(kinds[0], 2, "city entrance must land on pavement")
        self.assertAlmostEqual(heights[0], CITY.approach, delta=.01)
        x, z = HILL.world(0, -.68)
        landings = []
        with (STREET / "WalkSteps.csv").open(newline="", encoding="utf-8") as file:
            for step in csv.DictReader(file):
                u, _, v = turn_vectors([(x-float(step["x"]), 0, z-float(step["z"]))], -float(step["yaw"]))[0]
                if abs(u) <= float(step["halfWidth"]) and abs(v) <= float(step["halfLength"]):
                    landings.append(float(step["height"]))
        self.assertTrue(landings, "garden entrance must land on a stair support")
        self.assertAlmostEqual(max(landings), HILL.approach, delta=.01)

    def test_furniture_fits_its_collider_and_stands_on_the_floor(self):
        import city
        import hill
        import kitchen

        for flat, artist in ((HILL, hill), (CITY, city)):
            with self.subTest(flat=flat.name):
                room = self.rooms[flat.name]
                shell = np.asarray(room.mesh.vertices)[room.mesh.triangles]
                floor = shell[(abs(shell[:, :, 1]) < .0005).all(axis=1)]
                index = sh.STRtree(sh.polygons(floor[:, :, (0, 2)]))
                colliders = [(block, footprint(block)) for block in room.blocks]
                placed = set()
                for block, box in colliders:
                    name, x, z, width, depth, turn = block
                    if name not in {*artist.KEYS, *kitchen.KEYS}:
                        continue
                    with self.subTest(furniture=name):
                        placed.add(name)
                        models = [m for m, center, yaw, *_ in room._pieces
                                  if center == (x, 0, z) and yaw == turn]
                        self.assertEqual(len(models), 1, "collider has no matching furniture at floor level")
                        points = np.asarray(models[0].vertices)
                        self.assertLessEqual(np.abs(points[:, 0]).max(), width/2+.001)
                        self.assertLessEqual(np.abs(points[:, 2]).max(), depth/2+.001)
                        self.assertAlmostEqual(np.min(points[:, 1]), 0, delta=.001)
                        contacts = points[abs(points[:, 1]) < .001]
                        contact_points = turn_vectors(contacts, turn)[:, (0, 2)] + (x, z)
                        hits, _ = index.query(sh.points(contact_points), predicate="intersects")
                        self.assertEqual(len(np.unique(hits)), len(contacts), "furniture overhangs the floor")
                        for other, shape in colliders:
                            if other is not block:
                                self.assertLessEqual(box.intersection(shape).area, .0001, f"overlaps {other[0]}")
                self.assertEqual(placed, {*artist.KEYS, *kitchen.KEYS})


if __name__ == "__main__":
    unittest.main()
