#!/usr/bin/env python3
"""Refresh osm-extract.json from the OpenStreetMap API 0.6. Needs network; the checks do not.

Usage: python3 -I fetch_osm.py [--out osm-extract.json]

It reads each site's bounding box once (GET /api/0.6/map) and each turn-restriction
relation touching it once (GET /api/0.6/relation/ID/full). It keeps only the fields
listed in README.md: no user names, user ids, changesets or histories.
"""
import json
import math
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import junction_geo as g  # noqa: E402

API = "https://api.openstreetmap.org/api/0.6/"
UA = "gtv-junction-evidence/1.0 (offline evidence script)"
PAD = 1.8  # bbox is padded beyond the site radius
NEAR = 1.5  # restrictions up to this multiple of the radius are kept and flagged


def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read(), r.headers.get("Date")


def inverse(x, z):
    lon, lat = g.ORIGIN_LON, g.ORIGIN_LAT
    for _ in range(8):
        ex, ez = g.xz(lon, lat)
        lon += (x - ex) / (111320 * math.cos(math.radians(lat)))
        lat += (z - ez) / 110950
    return lon, lat


def tags_of(el, keep=None):
    t = {x.get("k"): x.get("v") for x in el.findall("tag")}
    return {k: v for k, v in t.items() if keep is None or keep(k)} if keep else t


KEEP_PREFIX = ("highway", "crossing", "traffic_signals", "traffic_sign", "stop", "give_way",
               "button_operated", "tactile_paving", "lanes", "turn", "oneway", "maxspeed",
               "access", "motor_vehicle", "motorcar", "vehicle", "psv", "bus", "hgv",
               "embedded_rails", "lane_markings", "tunnel", "bridge", "layer", "junction",
               "footway", "name", "ref", "restriction", "except", "type", "railway", "direction",
               "kerb", "traffic_calming", "sidewalk", "foot", "priority", "change", "placement")
DROP_EXACT = {"name:etymology:wikidata"}
DROP_PREFIX = ("name:", "source", "survey", "note", "fixme", "check_date", "wikidata", "wikipedia")


def keep_tag(k):
    if k == "name" or k in ("railway",):
        return True
    if k in DROP_EXACT or k.startswith(DROP_PREFIX):
        return False
    return k.startswith(KEEP_PREFIX)


FEATURE_KEYS = {"highway": {"traffic_signals", "crossing", "stop", "give_way"},
                "crossing": None, "traffic_sign": None, "traffic_signals": None,
                "stop": None, "give_way": None}


def feature_node(t):
    if t.get("highway") in FEATURE_KEYS["highway"]:
        return True
    return any(k in t for k in ("crossing", "traffic_signals", "traffic_sign", "stop", "give_way",
                                "crossing:signals", "crossing:markings"))


def parse(root):
    nodes, ways, rels = {}, {}, {}
    for n in root.findall("node"):
        nodes[n.get("id")] = {"lat": float(n.get("lat")), "lon": float(n.get("lon")),
                              "version": int(n.get("version")), "timestamp": n.get("timestamp"),
                              "tags": tags_of(n)}
    for w in root.findall("way"):
        ways[w.get("id")] = {"version": int(w.get("version")), "timestamp": w.get("timestamp"),
                             "tags": tags_of(w), "nodes": [nd.get("ref") for nd in w.findall("nd")]}
    for r in root.findall("relation"):
        rels[r.get("id")] = {"version": int(r.get("version")), "timestamp": r.get("timestamp"),
                             "tags": tags_of(r),
                             "members": [[m.get("type"), m.get("ref"), m.get("role")]
                                         for m in r.findall("member")]}
    return nodes, ways, rels


def main(out):
    extract = {"nodes": {}, "ways": {}, "restrictions": {}, "site_snapshots": {}}
    dates, generator = [], None
    for site in g.SITES:
        cx, cz = site["centre"]
        r = site["radius_m"] * PAD
        w, s = inverse(cx - r, cz - r)
        e, n = inverse(cx + r, cz + r)
        bbox = "%.6f,%.6f,%.6f,%.6f" % (w, s, e, n)
        body, date = get("map?bbox=" + bbox)
        root = ET.fromstring(body)
        generator = root.get("generator", "").split(" (")[0]
        dates.append(date)
        nodes, ways, rels = parse(root)
        pos = {i: g.xz(v["lon"], v["lat"]) for i, v in nodes.items()}
        inside = lambda i: i in pos and g.dist(pos[i], (cx, cz)) <= site["radius_m"]
        kept_n, kept_w = [], []
        for i, v in nodes.items():
            if inside(i) and feature_node(v["tags"]):
                kept_n.append(i)
        for i, v in ways.items():
            t = v["tags"]
            if "railway" in t or not ("highway" in t):
                continue
            if any(inside(ref) for ref in v["nodes"]):
                kept_w.append(i)
        for i in kept_w:
            for ref in ways[i]["nodes"]:
                kept_n.append(ref) if ref in nodes else None
        for i in set(kept_n):
            v = nodes[i]
            extract["nodes"][i] = {"lat": v["lat"], "lon": v["lon"], "version": v["version"],
                                   "timestamp": v["timestamp"],
                                   "tags": {k: x for k, x in v["tags"].items() if keep_tag(k)}}
        for i in kept_w:
            v = ways[i]
            extract["ways"][i] = {"version": v["version"], "timestamp": v["timestamp"],
                                  "tags": {k: x for k, x in v["tags"].items() if keep_tag(k)},
                                  "nodes": v["nodes"]}
        restr = [i for i, v in rels.items() if v["tags"].get("type", "").startswith("restriction")]
        for rid in sorted(restr, key=int):
            time.sleep(1.0)
            fbody, fdate = get("relation/%s/full" % rid)
            dates.append(fdate)
            fn, fw, fr = parse(ET.fromstring(fbody))
            rel = fr[rid]
            via = [m for m in rel["members"] if m[2] == "via"]
            vpos, implied = [], False
            for typ, ref, _ in via:
                if typ == "node" and ref in fn:
                    vpos.append(g.xz(fn[ref]["lon"], fn[ref]["lat"]))
                elif typ == "way" and ref in fw:
                    vpos += [g.xz(fn[x]["lon"], fn[x]["lat"]) for x in fw[ref]["nodes"] if x in fn]
            if not vpos:
                # No via member: use the node(s) the from and to ways share, and say so.
                ends = [set(fw[m[1]]["nodes"]) for m in rel["members"]
                        if m[2] in ("from", "to") and m[1] in fw]
                shared = set.intersection(*ends) if len(ends) == 2 else set()
                vpos = [g.xz(fn[x]["lon"], fn[x]["lat"]) for x in sorted(shared)]
                implied = True
            if not vpos or min(g.dist(p, (cx, cz)) for p in vpos) > site["radius_m"] * NEAR:
                continue
            members = []
            for typ, ref, role in rel["members"]:
                info = {}
                if typ == "way" and ref in fw:
                    t = fw[ref]["tags"]
                    info = {"name": t.get("name", ""), "highway": t.get("highway", "")}
                members.append({"type": typ, "ref": ref, "role": role, **info})
            extract["restrictions"][rid] = {
                "version": rel["version"], "timestamp": rel["timestamp"],
                "tags": {k: x for k, x in rel["tags"].items() if keep_tag(k)},
                "members": members, "site": site["id"], "via_implied": implied,
                "via_x_z": [[round(p[0], 3), round(p[1], 3)] for p in vpos]}
        extract["site_snapshots"][site["id"]] = {"bbox_w_s_e_n": bbox, "api_date": date}
        time.sleep(1.0)
    extract["meta"] = {
        "source": "OpenStreetMap API 0.6 (live map reads)",
        "api_generator": generator,
        "licence": "ODbL 1.0, https://opendatacommons.org/licenses/odbl/1-0/",
        "attribution": "© OpenStreetMap contributors, https://www.openstreetmap.org/copyright",
        "fetched_http_dates": sorted(set(d for d in dates if d)),
        "excluded": "user names, user ids, changesets, histories, railway ways, addresses",
    }
    for k in ("nodes", "ways", "restrictions"):
        extract[k] = {i: extract[k][i] for i in sorted(extract[k], key=int)}
    Path(out).write_text(json.dumps(extract, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                         encoding="utf-8")
    print("wrote", out, len(extract["nodes"]), "nodes", len(extract["ways"]), "ways",
          len(extract["restrictions"]), "restrictions")


if __name__ == "__main__":
    out = HERE / "osm-extract.json"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1])
    main(out)
