#!/usr/bin/env python3
"""Build the junction evidence tables from osm-extract.json and the checked-in mesh sources.

Offline, standard library only. Usage:
    python3 -I build_evidence.py            # rewrite the four CSV files
    python3 -I build_evidence.py --check    # fail if the committed CSV files differ

Inputs: osm-extract.json (this folder), ../Smichov/data/{furniture,roads}.json, route.csv.
Coordinates are metres from Anděl, +X east, +Z north (see junction_geo.py).
"""
import csv
import io
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import junction_geo as g  # noqa: E402

MESH = HERE.parent / "Smichov" / "data"
NODE_BIAS = 2 ** 44      # tile feature id = 2^44 + OSM node id
WAY_BIAS = 2 ** 45       # tile feature id = 2^45 + OSM way id
MESH_TIME = "2026-10-07T04:00:00Z"  # replication timestamp of the mesh's OSM source
MOVED_M = 0.5
LANE_MIN_M, LANE_MAX_M = 2.5, 4.5   # screening values for this table only, not a standard
VEHICLE_HIGHWAYS = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
                    "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
                    "residential", "living_street", "service"}

FILES = {
    "features": "signals-and-crossings.csv",
    "ways": "lanes-and-ways.csv",
    "restrictions": "turn-restrictions.csv",
    "disagreements": "mesh-disagreements.csv",
}


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def mesh_half_width(detail, oneway):
    """Copy of width() in unity/Tools/Smichov/surfaces.py (checked by the tests)."""
    if detail in ("primary", "secondary", "trunk", "trunk_link"):
        return 3.52 if oneway else 4.12
    if detail in ("tertiary", "unclassified"):
        return 3.20 if oneway else 3.64
    if detail == "residential":
        return 2.90 if oneway else 3.15
    if detail == "living_street":
        return 2.76
    return 2.12


def norm(name):
    return (name or "").replace(" ", " ").strip()


def load_inputs():
    ex = load_json(HERE / "osm-extract.json")
    furniture = load_json(MESH / "furniture.json")
    roads = load_json(MESH / "roads.json")["features"]
    with open(MESH / "route.csv", encoding="utf-8-sig", newline="") as f:
        route = list(csv.DictReader(f))
    return ex, furniture, roads, route


def node_xz(ex, nid):
    n = ex["nodes"][nid]
    return g.xz(n["lon"], n["lat"])


def classify(tags):
    """Return (class, crossing_control, marking) for a feature node or crossing way."""
    h = tags.get("highway")
    if h == "traffic_signals":
        return "traffic_signals", "", ""
    if h == "stop":
        return "stop_sign", "", ""
    if h == "give_way":
        return "give_way_sign", "", ""
    if h == "crossing" or tags.get("footway") == "crossing":
        ctl = tags.get("crossing") or ("traffic_signals" if tags.get("crossing:signals") == "yes" else "")
        mark = tags.get("crossing:markings", "")
        if tags.get("crossing:markings") == "no" or tags.get("crossing") == "unmarked":
            return "crossing_unmarked", ctl, mark
        if ctl == "traffic_signals":
            return "crossing_signalled", ctl, mark
        return "crossing_marked", ctl, mark
    if "traffic_sign" in tags:
        return "traffic_sign", "", ""
    return "", "", ""


def way_in_site(ex, wid, site):
    return any(g.dist(node_xz(ex, r), site["centre"]) <= site["radius_m"]
               for r in ex["ways"][wid]["nodes"] if r in ex["nodes"])


def route_info(ex, route):
    """For each route way: ordered route nodes and whether it runs with or against node order."""
    ways = {}
    for i, row in enumerate(route[:-1]):
        w = row["osm_way_id"]
        ways.setdefault(w, []).append((row["osm_node_id"], route[i + 1]["osm_node_id"]))
    out = {}
    for w, pairs in ways.items():
        if w not in ex["ways"]:
            out[w] = "not_in_extract"
            continue
        order = ex["ways"][w]["nodes"]
        dirs = set()
        for a, b in pairs:
            if a in order and b in order:
                dirs.add("forward" if order.index(b) > order.index(a) else "backward")
            else:
                dirs.add("route_node_missing")
        out[w] = dirs.pop() if len(dirs) == 1 else "mixed"
    return out


def mesh_candidates(roads):
    return [f for f in roads if not f["tunnel"] and
            (f["kind"] in ("major_road", "minor_road") or f["detail"] in ("busway", "living_street"))]


def best_mesh_road(cands, pts, name):
    """Mesh road line that stays closest to the given OSM points; same-name lines preferred."""
    def score(f):
        return statistics.median(g.point_line(p, f["xz"]) for p in pts)
    same = [f for f in cands if name and norm(f["name"]) == name]
    pool = same or cands
    best = min(pool, key=score)
    return best, [g.point_line(p, best["xz"]) for p in pts]


def fmt(v, nd=2):
    return "" if v is None else ("%.*f" % (nd, v))


def build():
    ex, furniture, roads, route = load_inputs()
    route_ways = {r["osm_way_id"] for r in route}
    rdir = route_info(ex, route)
    cands = mesh_candidates(roads)
    mesh_zebra = [f for f in roads if f["detail"] == "crossing"]
    mesh_nodes = {str(int(f["id"]) - NODE_BIAS): f for f in furniture if int(f["id"]) >= NODE_BIAS}
    feats, ways_rows, restr_rows, diffs = [], [], [], []

    def diff(site, kind, osm_ref, mesh_ref, what, size, note):
        diffs.append([site["id"], kind, osm_ref, mesh_ref, what, size, note])

    for site in g.SITES:
        c, R = site["centre"], site["radius_m"]
        sid = site["id"]
        # ---- point features: signals, crossings, signs
        seen_mesh = set()
        for nid, n in ex["nodes"].items():
            cls, ctl, mark = classify(n["tags"])
            if not cls:
                continue
            p = node_xz(ex, nid)
            if g.dist(p, c) > R:
                continue
            m = mesh_nodes.get(nid)
            after = n["timestamp"] > MESH_TIME
            if m is None:
                status = "absent_from_mesh_new_edit" if after else "absent_from_mesh"
                dxz = (None, None)
            else:
                seen_mesh.add(nid)
                dxz = (m["x"] - p[0], m["z"] - p[1])
                status = "in_mesh" if g.dist((m["x"], m["z"]), p) <= MOVED_M else "in_mesh_moved"
            t = n["tags"]
            feats.append([sid, "node", nid, n["version"], n["timestamp"], cls, t.get("highway", ""),
                          ctl, mark, t.get("button_operated", ""), t.get("crossing:island", ""),
                          t.get("tactile_paving", ""), t.get("traffic_signals:direction", ""),
                          t.get("traffic_signals:sound", ""), fmt(p[0]), fmt(p[1]),
                          fmt(g.dist(p, c), 1), status, m["kind"] if m else "",
                          fmt(dxz[0]), fmt(dxz[1])])
            if status == "absent_from_mesh":
                diff(site, "feature_missing_in_mesh", "node/" + nid, "", cls + " older than the mesh "
                     "snapshot but absent from furniture.json", "", "mesh gap or a retag; check the node's history")
            elif status == "absent_from_mesh_new_edit":
                diff(site, "feature_added_after_mesh", "node/" + nid, "", cls + " last edited " +
                     n["timestamp"][:10] + ", after the mesh snapshot", "", "OSM edit; mesh predates it")
            elif status == "in_mesh_moved":
                diff(site, "feature_position_differs", "node/" + nid, "furniture/" + str(int(m["id"])),
                     cls + " position differs from mesh", fmt(g.dist((m["x"], m["z"]), p)) + " m",
                     "OSM node moved or re-projected since the mesh snapshot")
        # crossing ways (footway=crossing)
        for wid, w in ex["ways"].items():
            if w["tags"].get("footway") != "crossing" or not way_in_site(ex, wid, site):
                continue
            pts = [node_xz(ex, r) for r in w["nodes"] if r in ex["nodes"]]
            mid = (statistics.mean(p[0] for p in pts), statistics.mean(p[1] for p in pts))
            if g.dist(mid, c) > R:
                continue
            cls, ctl, mark = classify(w["tags"])
            t = w["tags"]
            best = min(mesh_zebra, key=lambda f: max(g.point_line(p, f["xz"]) for p in pts),
                       default=None)
            off = max(g.point_line(p, best["xz"]) for p in pts) if best else None
            matched = best is not None and off <= 1.0
            after = w["timestamp"] > MESH_TIME
            status = "in_mesh" if matched else ("absent_from_mesh_new_edit" if after else "absent_from_mesh")
            feats.append([sid, "way", wid, w["version"], w["timestamp"], cls, "footway", ctl, mark,
                          t.get("button_operated", ""), t.get("crossing:island", ""), "", "", "",
                          fmt(mid[0]), fmt(mid[1]), fmt(g.dist(mid, c), 1), status,
                          "crossing line" if matched else "", "", ""])
            if not matched:
                diff(site, "crossing_way_missing_in_mesh" if not after else "feature_added_after_mesh",
                     "way/" + wid, "", cls + " line has no mesh crossing within 1 m", "",
                     "mesh paints crossings from roads.json; this one is absent or moved >1 m")
        # mesh-only furniture
        for nid, m in sorted(mesh_nodes.items(), key=lambda kv: int(kv[0])):
            if m["kind"] not in ("traffic_signals", "crossing", "stop") or nid in seen_mesh:
                continue
            if g.dist((m["x"], m["z"]), c) > R:
                continue
            now = ex["nodes"].get(nid)
            why = "node not tagged as a signal, crossing or sign in the current extract"
            diff(site, "mesh_feature_not_in_osm_now", "node/" + nid, "furniture/" + str(int(m["id"])),
                 "mesh has " + m["kind"] + " that the current OSM read does not", "",
                 why if now is None else "node now carries other tags")
        # ---- ways
        for wid, w in ex["ways"].items():
            t = w["tags"]
            if t.get("highway") not in VEHICLE_HIGHWAYS or not way_in_site(ex, wid, site):
                continue
            pts = [node_xz(ex, r) for r in w["nodes"] if r in ex["nodes"]]
            inside = [p for p in pts if g.dist(p, c) <= R] or pts
            name = norm(t.get("name"))
            tunnel = t.get("tunnel", "")
            lanes = t.get("lanes", "")
            ow = t.get("oneway", "")
            on_route = wid in route_ways
            direction = rdir.get(wid, "") if on_route else ""
            if on_route:
                rel = {"forward": "with_node_order", "backward": "against_node_order"}.get(direction, direction)
                if ow == "yes":
                    rel = {"forward": "with_oneway", "backward": "against_oneway"}.get(direction, direction)
                elif ow == "-1":
                    rel = {"forward": "against_oneway", "backward": "with_oneway"}.get(direction, direction)
                else:
                    rel = "two_way_or_untagged" if direction in ("forward", "backward") else direction
            else:
                rel = ""
            mesh_id = mesh_width = per_lane = offset = None
            mesh_detail = mesh_ow = ""
            if tunnel:
                mstat = "excluded_tunnel"
            else:
                f, offs = best_mesh_road(cands, inside, name)
                offset = max(offs)
                mesh_id = f["id"]
                mesh_detail, mesh_ow = f["detail"], "yes" if f["oneway"] else ""
                mesh_width = 2 * mesh_half_width(f["detail"], f["oneway"])
                mstat = "matched" if offset <= MOVED_M else "offset"
                if lanes.isdigit() and int(lanes) > 0:
                    per_lane = mesh_width / int(lanes)
            flags = []
            if w["timestamp"] > MESH_TIME:
                flags.append("way_edited_after_mesh")
            if mstat == "offset":
                flags.append("geometry_offset")
                diff(site, "way_geometry_differs", "way/" + wid, "roads/" + str(mesh_id),
                     "OSM way nodes lie off the nearest mesh road line", fmt(offset) + " m max",
                     "way edited since the snapshot" if w["timestamp"] > MESH_TIME else
                     ("a node on this way was edited since the snapshot" if any(
                         ex["nodes"][r]["timestamp"] > MESH_TIME for r in w["nodes"] if r in ex["nodes"])
                      else "check the way's history"))
            if per_lane is not None and not (LANE_MIN_M <= per_lane <= LANE_MAX_M):
                flags.append("lane_width_screen")
                diff(site, "lane_count_vs_mesh_width", "way/" + wid, "roads/" + str(mesh_id),
                     "lanes=%s on a mesh carriageway %s m wide (%s m per lane)" % (lanes, fmt(mesh_width), fmt(per_lane)),
                     fmt(per_lane) + " m per lane",
                     "mesh width comes from road class only; screening range %.1f to %.1f m per lane" % (LANE_MIN_M, LANE_MAX_M))
            if mstat != "excluded_tunnel" and ((ow in ("yes", "-1")) != bool(mesh_ow)):
                flags.append("oneway_differs")
                diff(site, "oneway_differs", "way/" + wid, "roads/" + str(mesh_id),
                     "OSM oneway=%s, mesh oneway=%s" % (ow or "(none)", mesh_ow or "(none)"), "", "")
            if rel in ("against_oneway", "route_node_missing", "mixed", "not_in_extract"):
                flags.append("route_" + rel)
                if rel == "against_oneway":
                    diff(site, "route_runs_against_oneway", "way/" + wid, "route.csv",
                         "game route follows this way opposite to its oneway tag", "",
                         "known: ROADS.md says the free drive takes liberties with one-way tags")
                else:
                    diff(site, "route_way_geometry_changed", "way/" + wid, "route.csv",
                         "route nodes are not all on the current way (%s)" % rel, "", "")
            acc = ";".join("%s=%s" % (k, t[k]) for k in ("access", "motor_vehicle", "motorcar", "vehicle", "psv") if k in t)
            ways_rows.append([sid, wid, w["version"], w["timestamp"], name, t["highway"], lanes,
                              t.get("lanes:forward", ""), t.get("lanes:backward", ""),
                              t.get("turn:lanes", "") or t.get("turn", ""), ow, t.get("maxspeed", ""),
                              acc, t.get("embedded_rails", ""), t.get("embedded_rails:lanes", ""),
                              "yes" if tunnel else "", t.get("layer", ""), "yes" if on_route else "",
                              rel, mstat, mesh_detail, fmt(mesh_width), fmt(per_lane), fmt(offset),
                              ";".join(flags)])
        # ---- route nodes: live OSM position against the position baked into the route
        for row in route:
            rp = (float(row["x"]), float(row["z"]))
            nid = row["osm_node_id"]
            if g.dist(rp, c) > R or nid not in ex["nodes"]:
                continue
            live = node_xz(ex, nid)
            d = g.dist(rp, live)
            if d > MOVED_M:
                late = ex["nodes"][nid]["timestamp"] > MESH_TIME
                diff(site, "route_node_moved", "node/" + nid, "route.csv index " + row["index"],
                     "live OSM position is %s m from the route node (route s=%s m)" % (fmt(d), row["s_m"]),
                     fmt(d) + " m",
                     "node last edited %s" % ex["nodes"][nid]["timestamp"][:10] +
                     (", after the mesh snapshot" if late else ", before the mesh snapshot"))
        # ---- restrictions
        for rid, r in ex["restrictions"].items():
            if r["site"] != sid:
                continue
            m = {x["role"]: x for x in r["members"]}
            vx = r["via_x_z"][0]
            dist = min(g.dist(p, c) for p in r["via_x_z"])
            frm, to = m.get("from", {}), m.get("to", {})
            seq = {(row["osm_way_id"]) for row in route}
            on_route = frm.get("ref") in seq and to.get("ref") in seq
            via = m.get("via")
            via_txt = ("%s/%s" % (via["type"], via["ref"])) if via else "missing"
            use = r["tags"].get("restriction", "")
            if on_route:
                meaning = ("route movement is the one this relation requires" if use.startswith("only_")
                           else "route movement is the one this relation forbids")
            else:
                meaning = "from/to ways are not both route ways"
            note = ""
            if r["via_implied"]:
                note = "no via member; position is the node shared by the from and to ways"
                diff(site, "restriction_without_via", "relation/" + rid, "", "restriction relation has no via member",
                     "", "not valid under the OSM restriction schema; routers may ignore it")
            diff(site, "restriction_not_modelled", "relation/" + rid, "", "%s from way %s to way %s; the mesh and traffic data model no turn restrictions"
                 % (use, frm.get("ref"), to.get("ref")), "", meaning)
            restr_rows.append([sid, rid, r["version"], r["timestamp"], use, r["tags"].get("except", ""),
                               frm.get("ref", ""), norm(frm.get("name")), via_txt, to.get("ref", ""),
                               norm(to.get("name")), fmt(vx[0]), fmt(vx[1]), fmt(dist, 1),
                               "yes" if on_route else "no", meaning, note])
    return feats, ways_rows, restr_rows, diffs


HEADERS = {
    "features": ["site", "osm_type", "osm_id", "osm_version", "osm_timestamp", "class", "highway",
                 "crossing", "crossing_markings", "button_operated", "crossing_island", "tactile_paving",
                 "signal_direction", "signal_sound", "x_m", "z_m", "dist_to_site_m", "mesh_status",
                 "mesh_kind", "mesh_dx_m", "mesh_dz_m"],
    "ways": ["site", "osm_way_id", "osm_version", "osm_timestamp", "name", "highway", "lanes",
             "lanes_forward", "lanes_backward", "turn_lanes", "oneway", "maxspeed", "access",
             "embedded_rails", "embedded_rails_lanes", "tunnel", "layer", "on_route",
             "route_vs_oneway", "mesh_status", "mesh_class", "mesh_width_m", "mesh_width_per_lane_m",
             "mesh_max_offset_m", "flags"],
    "restrictions": ["site", "relation_id", "osm_version", "osm_timestamp", "restriction", "except",
                     "from_way", "from_name", "via", "to_way", "to_name", "via_x_m", "via_z_m",
                     "dist_to_site_m", "route_uses_from_to", "route_movement", "note"],
    "disagreements": ["site", "kind", "osm_ref", "mesh_ref", "what", "size", "note"],
}


def render(kind, rows):
    rows = sorted(rows, key=lambda r: [str(x) for x in r])
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADERS[kind])
    w.writerows(rows)
    return buf.getvalue()


def outputs():
    feats, ways_rows, restr_rows, diffs = build()
    return {"features": render("features", feats), "ways": render("ways", ways_rows),
            "restrictions": render("restrictions", restr_rows), "disagreements": render("disagreements", diffs)}


def summary():
    ex, furniture, roads, route = load_inputs()
    lines = []
    for site in g.SITES:
        c, R = site["centre"], site["radius_m"]
        inside = [r for r in route if g.dist((float(r["x"]), float(r["z"])), c) <= R and r["osm_node_id"] in ex["nodes"]]
        moved = [r for r in inside if g.dist((float(r["x"]), float(r["z"])), node_xz(ex, r["osm_node_id"])) > MOVED_M]
        lines.append("%s: %d route nodes in radius, %d moved more than %.1f m" % (site["id"], len(inside), len(moved), MOVED_M))
    return lines


def main(argv):
    if "--summary" in argv:
        print("\n".join(summary()))
        return 0
    out = outputs()
    bad = 0
    for kind, text in out.items():
        path = HERE / FILES[kind]
        if "--check" in argv:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                print("DIFFERS", path.name)
                bad += 1
        else:
            path.write_text(text, encoding="utf-8", newline="")
            print("wrote", path.name, text.count("\n") - 1, "rows")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
