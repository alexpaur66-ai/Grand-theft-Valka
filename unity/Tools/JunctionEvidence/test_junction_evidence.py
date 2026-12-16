"""Offline checks for the junction evidence. Run: python3 -I unity/Tools/JunctionEvidence/test_junction_evidence.py"""
import csv
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_evidence as b  # noqa: E402
import fetch_osm as fo  # noqa: E402
import junction_geo as g  # noqa: E402

SMICHOV = HERE.parent / "Smichov"
DATA = SMICHOV / "data"


def rows(name):
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Geometry(unittest.TestCase):
    def test_constants_match_project_projection(self):
        text = (DATA / "projection.py").read_text(encoding="utf-8")
        self.assertEqual(float(re.search(r"ORIGIN_LON=([\d.]+)", text).group(1)), g.ORIGIN_LON)
        self.assertEqual(float(re.search(r"ORIGIN_LAT=([\d.]+)", text).group(1)), g.ORIGIN_LAT)
        self.assertEqual(g.xz(g.ORIGIN_LON, g.ORIGIN_LAT), (0.0, 0.0))

    def test_reproduces_route_junction_points(self):
        j = json.loads((DATA / "junctions.json").read_text(encoding="utf-8"))["junctions"]
        self.assertGreaterEqual(len(j), 18)
        for r in j:
            x, z = g.xz(r["longitude"], r["latitude"])
            self.assertAlmostEqual(x, r["x"], delta=0.01)
            self.assertAlmostEqual(z, r["z"], delta=0.01)

    def test_sites_sit_on_route_nodes(self):
        j = {str(r["osm_node_id"]): r for r in
             json.loads((DATA / "junctions.json").read_text(encoding="utf-8"))["junctions"]}
        route = {r["osm_node_id"]: r for r in b.load_inputs()[3]}
        self.assertEqual([s["id"] for s in g.SITES], ["andel-turn", "krizova", "kroupova", "top-pod-devinem"])
        for s in g.SITES:
            nid = str(s["route_node"])
            self.assertIn(nid, route)
            self.assertIn(nid, j)
            rx, rz = float(route[nid]["x"]), float(route[nid]["z"])
            self.assertLessEqual(g.dist(s["centre"], (rx, rz)), 20.0, s["id"])

    def test_inverse_round_trip(self):
        for x, z in ((-210, -22), (109, -1008), (-163.8, -1567.5)):
            lon, lat = fo.inverse(x, z)
            ex, ez = g.xz(lon, lat)
            self.assertAlmostEqual(ex, x, delta=0.01)
            self.assertAlmostEqual(ez, z, delta=0.01)

    def test_point_line(self):
        self.assertAlmostEqual(g.point_line((5, 3), [(0, 0), (10, 0)]), 3.0)
        self.assertAlmostEqual(g.point_line((-4, 3), [(0, 0), (10, 0)]), 5.0)


class Extract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (HERE / "osm-extract.json").read_text(encoding="utf-8")
        cls.ex = json.loads(cls.text)

    def test_provenance(self):
        m = self.ex["meta"]
        self.assertIn("ODbL", m["licence"])
        self.assertIn("OpenStreetMap contributors", m["attribution"])
        self.assertTrue(m["fetched_http_dates"])
        self.assertEqual(sorted(self.ex["site_snapshots"]), sorted(s["id"] for s in g.SITES))

    def test_no_user_fields(self):
        for bad in ('"user"', '"uid"', '"changeset"', "addr:"):
            self.assertNotIn(bad, self.text)

    def test_every_element_has_version_and_time(self):
        iso = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        for kind in ("nodes", "ways", "restrictions"):
            for i, v in self.ex[kind].items():
                self.assertGreaterEqual(v["version"], 1, (kind, i))
                self.assertRegex(v["timestamp"], iso)

    def test_ways_reference_stored_nodes(self):
        for wid, w in self.ex["ways"].items():
            for r in w["nodes"]:
                self.assertIn(r, self.ex["nodes"], (wid, r))

    def test_no_railway_ways(self):
        for w in self.ex["ways"].values():
            self.assertNotIn("railway", w["tags"])


class Tables(unittest.TestCase):
    def test_committed_csv_matches_rebuild(self):
        out = b.outputs()
        for kind, name in b.FILES.items():
            self.assertEqual((HERE / name).read_text(encoding="utf-8"), out[kind], name)

    def test_headers(self):
        for kind, name in b.FILES.items():
            self.assertEqual(list(rows(name)[0]), b.HEADERS[kind], name)

    def test_features_join_to_extract_and_mesh_ids(self):
        ex = json.loads((HERE / "osm-extract.json").read_text(encoding="utf-8"))
        furniture = {str(int(f["id"]) - b.NODE_BIAS): f for f in
                     json.loads((DATA / "furniture.json").read_text(encoding="utf-8"))}
        feats = rows("signals-and-crossings.csv")
        self.assertGreater(len(feats), 30)
        for r in feats:
            store = ex["nodes"] if r["osm_type"] == "node" else ex["ways"]
            self.assertIn(r["osm_id"], store)
            self.assertEqual(int(r["osm_version"]), store[r["osm_id"]]["version"])
            self.assertEqual(r["osm_timestamp"], store[r["osm_id"]]["timestamp"])
            if r["osm_type"] == "node" and r["mesh_status"].startswith("in_mesh"):
                self.assertIn(r["osm_id"], furniture)
                self.assertEqual(furniture[r["osm_id"]]["kind"], r["mesh_kind"])
            self.assertLessEqual(float(r["dist_to_site_m"]),
                                 [s["radius_m"] for s in g.SITES if s["id"] == r["site"]][0])

    def test_classes_and_tags(self):
        ex = json.loads((HERE / "osm-extract.json").read_text(encoding="utf-8"))
        for r in rows("signals-and-crossings.csv"):
            tags = (ex["nodes"] if r["osm_type"] == "node" else ex["ways"])[r["osm_id"]]["tags"]
            if r["class"] == "traffic_signals":
                self.assertEqual(tags.get("highway"), "traffic_signals")
            if r["class"] == "crossing_signalled":
                self.assertEqual(tags.get("crossing"), "traffic_signals")
            if r["class"] == "crossing_unmarked":
                self.assertTrue(tags.get("crossing:markings") == "no" or tags.get("crossing") == "unmarked")
            self.assertIn(r["mesh_status"], ("in_mesh", "in_mesh_moved", "absent_from_mesh",
                                             "absent_from_mesh_new_edit"))

    def test_every_site_reports_ways(self):
        by = {}
        for r in rows("lanes-and-ways.csv"):
            by.setdefault(r["site"], []).append(r)
        self.assertEqual(sorted(by), sorted(s["id"] for s in g.SITES))
        for sid, rs in by.items():
            self.assertTrue(any(r["on_route"] == "yes" for r in rs), sid)

    def test_lane_values_numeric(self):
        for r in rows("lanes-and-ways.csv"):
            self.assertTrue(r["lanes"] == "" or r["lanes"].isdigit(), r)
            if r["mesh_width_per_lane_m"]:
                self.assertAlmostEqual(float(r["mesh_width_per_lane_m"]),
                                       float(r["mesh_width_m"]) / int(r["lanes"]), delta=0.01)

    def test_known_andel_lane_evidence(self):
        by = {r["osm_way_id"]: r for r in rows("lanes-and-ways.csv")}
        self.assertEqual(by["109084452"]["lanes"], "3")
        self.assertEqual(by["109084452"]["turn_lanes"], "left|through;right|right")
        self.assertEqual(by["1331094280"]["on_route"], "yes")

    def test_restrictions(self):
        rs = {r["relation_id"]: r for r in rows("turn-restrictions.csv")}
        self.assertEqual(sorted(rs), ["7997940", "8335389", "8335390", "8335391"])
        self.assertEqual(rs["8335389"]["via"], "node/21600009")
        self.assertEqual(rs["8335389"]["route_uses_from_to"], "yes")
        self.assertEqual(rs["7997940"]["via"], "missing")
        self.assertIn("no via member", rs["7997940"]["note"])
        for r in rs.values():
            self.assertTrue(r["restriction"].startswith(("only_", "no_")))

    def test_moved_route_nodes_reported(self):
        d = [r for r in rows("mesh-disagreements.csv") if r["kind"] == "route_node_moved"]
        self.assertTrue(any(r["osm_ref"] == "node/26782535" for r in d))
        for r in d:
            self.assertGreater(float(r["size"].split()[0]), b.MOVED_M)

    def test_disagreement_kinds_known(self):
        known = {"feature_missing_in_mesh", "feature_added_after_mesh", "feature_position_differs",
                 "crossing_way_missing_in_mesh", "mesh_feature_not_in_osm_now",
                 "way_geometry_differs", "lane_count_vs_mesh_width", "oneway_differs",
                 "route_runs_against_oneway", "route_way_geometry_changed", "restriction_not_modelled",
                 "restriction_without_via", "route_node_moved"}
        for r in rows("mesh-disagreements.csv"):
            self.assertIn(r["kind"], known)

    def test_no_personal_columns(self):
        for name in b.FILES.values():
            head = " ".join(rows(name)[0]).lower()
            for bad in ("user", "uid", "changeset", "address", "email"):
                self.assertNotIn(bad, head)


class MeshCopy(unittest.TestCase):
    def test_width_copy_matches_surfaces_py(self):
        text = (SMICHOV / "surfaces.py").read_text(encoding="utf-8")
        body = text[text.index("def width(f):"):text.index("def make_layers") if "def make_layers" in text else None]
        for v in ("3.52", "4.12", "3.20", "3.64", "2.90", "3.15", "2.76", "2.12"):
            self.assertIn(v, body)
        self.assertEqual((b.mesh_half_width("primary", True), b.mesh_half_width("primary", False)), (3.52, 4.12))
        self.assertEqual((b.mesh_half_width("residential", True), b.mesh_half_width("residential", False)), (2.90, 3.15))
        self.assertEqual(b.mesh_half_width("living_street", False), 2.76)
        self.assertEqual(b.mesh_half_width("service", False), 2.12)


class Fetcher(unittest.TestCase):
    XML = """<osm><node id="1" lat="50.07" lon="14.40" version="2" timestamp="2026-01-01T00:00:00Z" user="x" uid="9" changeset="5">
      <tag k="highway" v="traffic_signals"/><tag k="source" v="survey"/></node>
      <way id="2" version="3" timestamp="2026-01-02T00:00:00Z"><nd ref="1"/><tag k="name" v="A"/><tag k="name:de" v="B"/><tag k="lanes" v="2"/></way>
      <relation id="3" version="1" timestamp="2026-01-03T00:00:00Z"><member type="way" ref="2" role="from"/>
      <tag k="type" v="restriction"/><tag k="restriction" v="no_left_turn"/></relation></osm>"""

    def test_parse_drops_user_fields_via_keep_tag(self):
        nodes, ways, rels = fo.parse(ET.fromstring(self.XML))
        self.assertEqual(nodes["1"]["version"], 2)
        self.assertNotIn("user", nodes["1"])
        self.assertEqual(ways["2"]["nodes"], ["1"])
        self.assertEqual(rels["3"]["members"], [["way", "2", "from"]])
        kept = {k for k in ways["2"]["tags"] if fo.keep_tag(k)}
        self.assertEqual(kept, {"name", "lanes"})
        self.assertFalse(fo.keep_tag("source"))
        self.assertTrue(fo.feature_node({"highway": "crossing"}))
        self.assertFalse(fo.feature_node({"highway": "street_lamp"}))

    def test_classify(self):
        self.assertEqual(b.classify({"highway": "traffic_signals"})[0], "traffic_signals")
        self.assertEqual(b.classify({"highway": "crossing", "crossing": "traffic_signals"})[0], "crossing_signalled")
        self.assertEqual(b.classify({"highway": "crossing", "crossing": "marked"})[0], "crossing_marked")
        self.assertEqual(b.classify({"highway": "crossing", "crossing:markings": "no"})[0], "crossing_unmarked")
        self.assertEqual(b.classify({"highway": "street_lamp"})[0], "")


class Readme(unittest.TestCase):
    def test_licence_and_limits_stated(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        for needle in ("ODbL", "OpenStreetMap contributors", "not navigation", "Unity"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
