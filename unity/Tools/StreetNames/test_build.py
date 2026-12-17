"""Offline tests for the street-name index builder. Run from the repository root:

python3 -m unittest discover -s unity/Tools/StreetNames -p 'test_*.py'
"""
import ast
import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402


def feature(name, kind="minor_road", detail="residential", tunnel=False, xz=((0, 0), (100, 0))):
    return {"id": 1, "name": name, "kind": kind, "detail": detail, "access": "", "bridge": False,
            "tunnel": tunnel, "onewayTag": "", "oneway": False, "xz": [list(p) for p in xz]}


FIXTURE = {
    "source": "© OpenStreetMap contributors via test fixture, ODbL 1.0",
    "license": "https://opendatacommons.org/licenses/odbl/1-0/",
    "origin": [14.403841, 50.072006],
    "features": [
        feature("Křížová", "major_road", "secondary", xz=((0, 0), (50, 0.1), (100, 0))),
        feature("náměstí 14. října", "path", "pedestrian", xz=((0, 20), (40, 20))),
        feature("", "minor_road", "service", xz=((0, 40), (30, 40))),
        feature("tunel Mrázovka", "major_road", "trunk", tunnel=True, xz=((0, 60), (90, 60))),
        feature("Na Bělidle", "other", "living_street", xz=((0, 80), (0, 120))),
        feature("Koulka", "path", "steps", xz=((10, 80), (10, 120))),
        feature("", "path", "sidewalk", xz=((0, 3), (100, 3))),
        feature("Lidická", "other", "busway", xz=((20, 80), (20, 120))),
        feature("Lidická", "rail", "tram", xz=((30, 80), (30, 120))),
        feature("", "path", "pedestrian", xz=((40, 80), (40, 120))),
    ],
}


def parse(text):
    """Decode the index the way StreetNames.cs does."""
    rows = text.splitlines()
    assert rows[0] == build.FORMAT
    unit, names, lines, credit = None, [None], [], None
    for row in rows[1:]:
        key, rest = row.split(",", 1)
        if key == "unit":
            unit = float(rest)
        elif key == "credit":
            credit = rest
        elif key == "name":
            names.append(rest)
        elif key == "line":
            cells = [int(c) for c in rest.split(",")]
            x, z = cells[2], cells[3]
            points = [(x * unit, z * unit)]
            for i in range(4, len(cells), 2):
                x += cells[i]
                z += cells[i + 1]
                points.append((x * unit, z * unit))
            lines.append((names[cells[0]], cells[1], points))
    return credit, names, lines


def polyline_distance(p, points):
    return min(build._distance(p, a, b) for a, b in zip(points, points[1:]))


class Category(unittest.TestCase):
    def test_driver_features(self):
        kinds = [build.category(f) for f in FIXTURE["features"]]
        self.assertEqual(kinds, [build.ROAD, build.PEDESTRIAN, build.ROAD, None, build.ROAD,
                                 None, None, None, None, None])


class Simplify(unittest.TestCase):
    def test_straight_line_collapses(self):
        self.assertEqual(build.simplify([(0, 0), (1, 0.01), (2, 0), (2, 0), (3, 0)]), [(0, 0), (3, 0)])

    def test_every_point_within_tolerance(self):
        points = [(i, 10 * math.sin(i / 7)) for i in range(200)]
        out = build.simplify(points, 0.25)
        self.assertEqual(out[0], points[0])
        self.assertEqual(out[-1], points[-1])
        self.assertLess(len(out), len(points) / 3)
        for p in points:
            self.assertLessEqual(polyline_distance(p, out), 0.25 + 1e-9)

    def test_short_lines(self):
        self.assertEqual(build.simplify([(1, 1), (1, 1)]), [(1, 1)])
        self.assertEqual(build.simplify([(1, 1), (2, 1)]), [(1, 1), (2, 1)])


class Fixture(unittest.TestCase):
    def setUp(self):
        self.text = build.build(FIXTURE)
        self.credit, self.names, self.lines = parse(self.text)

    def test_names_keep_diacritics_and_drop_non_driver(self):
        self.assertEqual(self.names[1:], sorted(["Křížová", "náměstí 14. října", "Na Bělidle"]))
        self.assertIn("náměstí 14. října", self.text)

    def test_credit(self):
        self.assertIn("OpenStreetMap contributors", self.credit)
        self.assertIn("ODbL 1.0", self.credit)

    def test_unnamed_road_kept_as_blocker(self):
        unnamed = [l for l in self.lines if l[0] is None]
        self.assertEqual(len(unnamed), 1)
        self.assertEqual(unnamed[0][1], build.ROAD)

    def test_pedestrian_flag(self):
        flags = {name: kind for name, kind, _ in self.lines}
        self.assertEqual(flags["náměstí 14. října"], build.PEDESTRIAN)
        self.assertEqual(flags["Křížová"], build.ROAD)

    def test_geometry_round_trip(self):
        lines = {name: pts for name, _, pts in self.lines}
        for source in FIXTURE["features"]:
            if build.category(source) is None:
                continue
            for p in source["xz"]:
                self.assertLessEqual(polyline_distance(p, lines[source["name"] or None]),
                                     build.TOLERANCE + build.UNIT)

    def test_deterministic(self):
        self.assertEqual(build.build(json.loads(json.dumps(FIXTURE))), self.text)


class Repository(unittest.TestCase):
    def test_extensions_preserve_corridor_and_names(self):
        corridor = json.loads(build.SOURCE.read_text(encoding="utf-8"))
        extra = json.loads(build.TERMINAL.read_text(encoding="utf-8"))
        combined = build.load_roads()
        self.assertEqual(len(corridor["features"]), 984)
        first, second = combined["features"][-2:]
        self.assertEqual(combined["features"][:-2],
                         corridor["features"] + extra["street"] + extra["yard"] + extra["south"])
        self.assertEqual((first["name"], second["name"]), ("Franty Kocourka", "Pod Kesnerkou"))
        self.assertEqual(first["xz"][0], [-9.56, -1357.52])
        self.assertEqual(second["xz"][-1], [-16.97, -1257.39])
        self.assertEqual(first["xz"][-1], second["xz"][0])
        self.assertLess(math.dist(first["xz"][-1], (-154.94, -1331.26)), 2)
        for part in (first, second):
            self.assertTrue(part["oneway"])
            self.assertTrue(all(math.dist(a, b) <= 2.001 for a, b in zip(part["xz"], part["xz"][1:])))
        _, old_names, old_lines = parse(build.build(corridor))
        _, names, lines = parse(build.build(combined))
        self.assertEqual(names, old_names)
        self.assertEqual(len(lines), len(old_lines) + 25)
        for line in old_lines:
            self.assertIn(line, lines)

    def test_committed_index_is_current(self):
        data = build.load_roads()
        committed = build.OUTPUT.read_bytes()
        self.assertFalse(committed.startswith(b"\xef\xbb\xbf"), "no byte order mark")
        self.assertEqual(committed.decode("utf-8"), build.build(data), "run build.py")
        credit, names, lines = parse(committed.decode("utf-8"))
        self.assertIn("ODbL", credit)
        for name in ("Plzeňská", "Radlická", "Křížová", "Na Konvářce", "Pod Děvínem", "náměstí 14. října"):
            self.assertIn(name, names)
        for name in ("tunel Mrázovka", "Metro B"):
            self.assertNotIn(name, names)
        self.assertLess(len(committed), 32 * 1024)

    def test_stdlib_only_and_offline(self):
        tree = ast.parse(Path(build.__file__).read_text(encoding="utf-8"))
        modules = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                   for alias in node.names}
        modules |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        self.assertTrue(modules <= set(sys.stdlib_module_names), modules)
        self.assertFalse(modules & {"socket", "urllib", "http", "ftplib", "ssl", "requests"}, modules)


if __name__ == "__main__":
    unittest.main()
