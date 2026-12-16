import csv
import json
import math
import re
import unittest

import overhead as oh


class Identity:
    """Stand-in projection: 'longitude' is x and 'latitude' is z, so fixtures are in metres."""
    @staticmethod
    def xz(lon, lat):
        return (lon, lat)


def node(i, x, z, version=3, **tags):
    return dict(type="node", id=i, version=version, timestamp="2026-01-01T00:00:00Z",
                lon=x, lat=z, tags=tags)


def way(i, nodes, **tags):
    return dict(type="way", id=i, version=2, timestamp="2026-01-01T00:00:00Z", nodes=nodes, tags=tags)


# a northbound track along x=0, z=0..100 (1 m samples)
TRACK = [(0.0, float(z)) for z in range(101)]


def fixture():
    nodes = {"1": [0, 0], "2": [0, 50], "3": [0, 100], "4": [30, 50], "5": [8, 0], "6": [3, 20],
             "7": [3, 40], "8": [1.5, 40], "9": [1.5, 20]}
    ways = [way(10, [1, 2, 3], railway="tram", electrified="contact_line", voltage="600", frequency="0"),
            way(11, [2, 4], railway="tram")]
    features = [
        node(20, 8, 10, power="catenary_mast"),                # inside the corridor, on the right
        node(21, 80, 10, power="catenary_mast"),               # beyond the corridor radius
        node(22, 0, 50, railway="switch"),                     # on the track
        node(23, 0.0, 130, railway="switch"),                  # off the northern end of the path
        way(30, [6, 7, 8, 9, 6], railway="platform", tram="yes", ref="X")]
    return dict(nodes=nodes, ways=ways, features=features)


class GeometryTest(unittest.TestCase):
    def test_segment_point_and_crossing(self):
        self.assertAlmostEqual(oh.seg_point((3, 5), (0, 0), (0, 10))[0], 3)
        self.assertAlmostEqual(oh.seg_point((3, 14), (0, 0), (0, 10))[0], 5)   # beyond the end
        self.assertEqual(oh.seg_seg((-1, 5), (1, 5), (0, 0), (0, 10)), 0.0)    # crossing
        self.assertAlmostEqual(oh.seg_seg((2, 0), (2, 10), (0, 0), (0, 10)), 2)  # parallel

    def test_right_offset_sign_and_distance_along(self):
        cum = oh.cumulative(TRACK)
        d, s, right = oh.locate((2, 30), TRACK, cum)   # east of a northbound track = right
        self.assertAlmostEqual((d, s, right), (2, 30, 2))
        d, s, right = oh.locate((-4, 70), TRACK, cum)
        self.assertAlmostEqual((d, s, right), (4, 70, -4))

    def test_beyond_ends(self):
        cum = oh.cumulative(TRACK)
        self.assertTrue(oh.beyond_ends((0, 130), TRACK, cum))
        self.assertTrue(oh.beyond_ends((2, -5), TRACK, cum))
        self.assertFalse(oh.beyond_ends((2, 50), TRACK, cum))
        self.assertFalse(oh.beyond_ends((0, 100), TRACK, cum))  # on the end sample itself

    def test_topology_degree(self):
        deg = oh.topology_degree(fixture())
        self.assertEqual(deg[2], 3)      # interior of way 10 plus start of way 11
        self.assertEqual(deg[1], 1)
        self.assertEqual(deg[4], 1)


class SyntheticBuildTest(unittest.TestCase):
    def rows(self):
        fx = fixture()
        transit = {"stops": []}
        return {r["id"]: r for r in oh.build_rows(fx, TRACK, [TRACK], Identity, transit)}

    def test_selection_by_corridor(self):
        rows = self.rows()
        self.assertIn("support_pole-n20", rows)
        self.assertNotIn("support_pole-n21", rows)
        self.assertEqual(rows["support_pole-n20"]["right_offset_m"], "8.00")
        self.assertEqual(rows["support_pole-n20"]["track_s_m"], "10.00")
        self.assertEqual(rows["support_pole-n20"]["dist_track_m"], "8.00")
        self.assertEqual(rows["rail_switch-n22"]["dist_track_m"], "0.00")

    def test_point_beyond_track_end_has_no_station(self):
        far = oh.build_rows(dict(fixture(), features=[node(23, 0, 130, railway="switch")]),
                            TRACK, [TRACK + [(0, 135.0)]], Identity, {"stops": []})
        row = next(r for r in far if r["id"] == "rail_switch-n23")
        self.assertEqual(row["track_s_m"], "")
        self.assertEqual(row["right_offset_m"], "")
        self.assertIn("start or end", row["notes"])

    def test_platform_edge_faces_the_track(self):
        row = self.rows()["platform_edge-w30"]
        # the ring is x 1.5..3 and z 20..40; the edge on x=1.5 faces the track
        self.assertEqual((row["x_m"], row["x2_m"]), ("1.50", "1.50"))
        self.assertEqual(row["extent_m"], "20.00")
        self.assertEqual(row["dist_track_m"], "1.50")
        self.assertIn("0.23 m beside", row["notes"])      # 1.50 - 1.27

    def test_derived_junction_only_when_untagged(self):
        fx = fixture()
        fx["features"] = [f for f in fx["features"] if f["id"] != 22]   # drop the switch tag
        rows = oh.build_rows(fx, TRACK, [TRACK], Identity, {"stops": []})
        self.assertEqual([r["id"] for r in rows if r["category"] == "rail_junction"], ["rail_junction-n2"])

    def test_wire_rows(self):
        rows = oh.build_wire_rows(fixture(), TRACK, Identity)
        by = {r["osm_way_id"]: r for r in rows}
        self.assertEqual(by[10]["voltage_v"], "600")
        self.assertAlmostEqual(float(by[10]["length_in_corridor_m"]), 100, delta=1e-6)
        self.assertAlmostEqual(float(by[11]["length_in_corridor_m"]), 20, delta=1.5)  # 0..20 m of x


class CommittedDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.extract = oh.load_extract()
        cls.rows = oh.build_rows()
        cls.proj = oh.load_projection()
        cls.track = oh.read_track()
        cls.cum = oh.cumulative(cls.track)

    def test_committed_tables_equal_script_output(self):
        for path, fields, data in ((oh.EVIDENCE, oh.EVIDENCE_FIELDS, self.rows),
                                   (oh.WIRE, oh.WIRE_FIELDS, oh.build_wire_rows())):
            with open(path, encoding="utf-8", newline="") as f:
                self.assertEqual(f.read(), oh.csv_text(fields, data), path)

    def test_extract_has_provenance_and_no_identity(self):
        e = self.extract
        for key in ("api_url", "fetched_utc", "licence", "attribution", "searched_counts_whole_box"):
            self.assertTrue(e[key])
        self.assertIn("ODbL", e["licence"])
        self.assertRegex(e["fetched_utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        for obj in e["features"] + e["ways"]:
            self.assertFalse(set(obj) & set(oh.IDENTITY_KEYS))
            self.assertLessEqual(set(obj["tags"]), set(oh.TAG_KEYS))
        for w in e["ways"] + [f for f in e["features"] if f["type"] == "way"]:
            for n in w["nodes"]:
                self.assertIn(str(n), e["nodes"])

    def test_every_row_is_licensed_and_classified(self):
        self.assertTrue(self.rows)
        for r in self.rows:
            self.assertEqual(r["licence"], oh.LICENCE)
            self.assertIn(r["category"], {"support_pole", "platform_edge", "stop_position", "rail_switch",
                                          "rail_crossing", "rail_junction"})
            self.assertIn(r["confidence"], {"mapped-point", "mapped-area-edge", "derived-topology"})
            self.assertTrue(r["evidence"] and r["osm_id"])
        self.assertEqual(len({r["id"] for r in self.rows}), len(self.rows))

    def test_distances_reproduce_from_coordinates(self):
        """Recompute each distance from the printed x/z with an independent simple scan."""
        baked = oh.baked_rails()
        for r in self.rows:
            if r["category"] == "platform_edge":
                p = ((float(r["x_m"]) + float(r["x2_m"])) / 2, (float(r["z_m"]) + float(r["z2_m"])) / 2)
            else:
                p = (float(r["x_m"]), float(r["z_m"]))
            d = min(oh.seg_point(p, a, b)[0] for a, b in zip(self.track, self.track[1:]))
            self.assertAlmostEqual(d, float(r["dist_track_m"]), delta=0.02, msg=r["id"])
            db = min(oh.seg_point(p, a, b)[0] for line in baked for a, b in zip(line, line[1:]))
            self.assertAlmostEqual(db, float(r["dist_baked_rail_m"]), delta=0.02, msg=r["id"])
            self.assertLessEqual(min(d, db), oh.CORRIDOR_M + 0.02, r["id"])

    def test_coordinates_follow_the_projection(self):
        nodes = {f["id"]: f for f in self.extract["features"] if f["type"] == "node"}
        for r in self.rows:
            if r["osm_type"] == "node" and r["osm_id"] in nodes:
                f = nodes[r["osm_id"]]
                x, z = self.proj.xz(f["lon"], f["lat"])
                self.assertAlmostEqual(x, float(r["x_m"]), delta=0.006)
                self.assertAlmostEqual(z, float(r["z_m"]), delta=0.006)

    def test_mapped_rail_nodes_lie_on_rails_in_both_sources(self):
        """Switch and crossing nodes sit on OSM ways by construction; the baked rails come from an
        older OSM vintage (Protomaps, 2026-10-07), so allow a small difference there."""
        for r in self.rows:
            if r["category"] in ("rail_switch", "rail_crossing", "stop_position"):
                self.assertLessEqual(float(r["dist_osm_rail_m"]), 0.02, r["id"])
                self.assertLessEqual(float(r["dist_baked_rail_m"]), 0.5, r["id"])

    def test_support_poles_match_the_whole_box_search(self):
        counts = self.extract["searched_counts_whole_box"]
        poles = [r for r in self.rows if r["category"] == "support_pole"]
        self.assertEqual(len(poles), counts["node power=catenary_mast"])
        for absent in ("node power=pole", "node man_made=pole", "node man_made=mast"):
            self.assertEqual(counts[absent], 0, absent)

    def test_every_tram_platform_in_corridor_is_present(self):
        refs = sorted(r["ref"] for r in self.rows if r["category"] == "platform_edge")
        self.assertEqual(refs, ["A", "B", "C", "D"])
        for r in self.rows:
            if r["category"] == "platform_edge":
                a, b = (float(r["x_m"]), float(r["z_m"])), (float(r["x2_m"]), float(r["z2_m"]))
                self.assertAlmostEqual(math.dist(a, b), float(r["extent_m"]), delta=0.02)

    def test_anděl_stops_agree_with_the_2016_extract(self):
        transit = {s["stop_id"]: s for s in oh.read_json("transit.json")["stops"]}
        seen = 0
        for r in self.rows:
            if r["category"] == "stop_position" and r["ref"][:-1] in transit and r["ref"].startswith("U1040"):
                s = transit[r["ref"][:-1]]
                self.assertLess(math.hypot(float(r["x_m"]) - s["x"], float(r["z_m"]) - s["z"]), 10.0, r["id"])
                seen += 1
        self.assertGreaterEqual(seen, 2)

    def test_tram_half_width_constant_matches_the_game_code(self):
        with open(oh.TRAM_SOURCE, encoding="utf-8") as f:
            text = f.read()
        m = re.search(r"Boxes\[0\] = new DriveObstacle\(X, Z, ([0-9.]+)f,", text)
        self.assertTrue(m, "StreetTram.cs no longer defines Boxes[0] this way")
        self.assertAlmostEqual(float(m.group(1)), oh.TRAM_HALF_WIDTH_M)

    def test_wire_table_is_all_600_v_dc_in_this_snapshot(self):
        with open(oh.WIRE, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(rows)
        self.assertEqual({(r["electrified"], r["voltage_v"], r["frequency_hz"]) for r in rows},
                         {("contact_line", "600", "0")})


class FetchBuildTest(unittest.TestCase):
    def test_extract_keeps_whitelisted_tags_and_drops_identity(self):
        import fetch_osm as fo
        raw = {"generator": "test", "elements": [
            dict(type="node", id=1, version=2, timestamp="t", lat=0.0, lon=5.0, user="someone", uid=9,
                 changeset=7, tags={"power": "catenary_mast", "note": "free text", "source": "survey"}),
            dict(type="node", id=2, version=1, timestamp="t", lat=0.0, lon=500.0, tags={"power": "pole"}),
            dict(type="node", id=3, version=1, timestamp="t", lat=0.0, lon=0.0),
            dict(type="node", id=4, version=1, timestamp="t", lat=50.0, lon=0.0),
            dict(type="way", id=5, version=1, timestamp="t", nodes=[3, 4], user="x", uid=1, changeset=2,
                 tags={"railway": "tram", "electrified": "contact_line", "name": "n"})]}
        out = fo.build_extract(raw, [(0.0, float(z)) for z in range(0, 101)], [], Identity, "url", "now", (0, 0, 1, 1))
        self.assertEqual([f["id"] for f in out["features"]], [1])          # the far pole is outside 60 m
        self.assertEqual(out["features"][0]["tags"], {"power": "catenary_mast", "source": "survey"})
        self.assertEqual([w["id"] for w in out["ways"]], [5])
        self.assertEqual(out["nodes"], {"3": [0.0, 0.0], "4": [0.0, 50.0]})
        for obj in out["features"] + out["ways"]:
            self.assertFalse(set(obj) & set(oh.IDENTITY_KEYS))
        self.assertEqual(out["searched_counts_whole_box"]["node power=catenary_mast"], 1)
        self.assertEqual(out["searched_counts_whole_box"]["node power=pole"], 1)
        self.assertEqual(out["searched_counts_whole_box"]["node man_made=pole"], 0)

    def test_bbox_covers_track_with_padding(self):
        import fetch_osm as fo
        proj = oh.load_projection()
        w, s, e, n = fo.bbox(oh.read_track(), proj)
        for x, z in oh.read_track():
            lon = proj.ORIGIN_LON + x / (111412.8 * math.cos(math.radians(proj.ORIGIN_LAT)))
            lat = proj.ORIGIN_LAT + z / 111132.9
            self.assertTrue(w < lon < e and s < lat < n)
            # at least about 50 m of padding on every side
            self.assertTrue(lon - w > 50 / 71500 and e - lon > 50 / 71500
                            and lat - s > 50 / 111200 and n - lat > 50 / 111200)


if __name__ == "__main__":
    unittest.main()
