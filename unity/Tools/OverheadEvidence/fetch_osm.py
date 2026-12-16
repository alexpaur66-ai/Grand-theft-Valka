"""Make osm-overhead-extract.json from the OpenStreetMap map API (network step).

The extract is the only input of overhead.py that is not already in the repository. The
raw API answer is several megabytes, mostly buildings, and is NOT committed: pass
``--raw-out`` to keep it somewhere outside Git, or ``--input`` to rebuild the extract from
a copy saved earlier. One GET of ``/api/0.6/map.json`` for the corridor box is a small
request under the OSM API usage policy; do not loop it. Run from anywhere:

    python3 -I fetch_osm.py --raw-out /tmp/osm-map.json

The extract keeps only the evidence classes below, a whitelist of tags, and version and
timestamp per object. User names, user ids and changesets are dropped. Data (c)
OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright).
"""
import argparse
import datetime
import json
import math
import os
import re
import ssl
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder
import overhead as oh  # noqa: E402

API = "https://api.openstreetmap.org/api/0.6/map.json?bbox={w:.6f},{s:.6f},{e:.6f},{n:.6f}"
USER_AGENT = "grand-theft-valka-overhead-evidence/1.0 (single bbox read for an offline research table)"
PAD_M = 60.0
OVERHEAD_WORDS = re.compile(r"catenary|line_attachment|insulator|suspension|span_wire|overhead|feeder|rosette", re.I)


def bbox(track, proj):
    """South-west to north-east corners of Track.csv plus PAD_M, in degrees."""
    xs = [p[0] for p in track]
    zs = [p[1] for p in track]
    lat0 = proj.ORIGIN_LAT
    dlat = 1 / 111132.9
    dlon = 1 / (111412.8 * math.cos(math.radians(lat0)))
    return (proj.ORIGIN_LON + (min(xs) - PAD_M) * dlon, lat0 + (min(zs) - PAD_M) * dlat,
            proj.ORIGIN_LON + (max(xs) + PAD_M) * dlon, lat0 + (max(zs) + PAD_M) * dlat)


def fetch(box):
    url = API.format(w=box[0], s=box[1], e=box[2], n=box[3])
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120, context=ctx) as r:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return json.load(r), url, stamp


def keep_tags(tags):
    return {k: tags[k] for k in oh.TAG_KEYS if k in tags}


def searched_counts(elements):
    """How many objects of each searched class the whole box held, absent classes as 0."""
    c = {}

    def add(name, hit):
        c[name] = c.get(name, 0) + (1 if hit else 0)

    for e in elements:
        t = e.get("tags", {})
        node, way = e["type"] == "node", e["type"] == "way"
        add("node power=catenary_mast", node and t.get("power") == "catenary_mast")
        add("node power=pole", node and t.get("power") == "pole")
        add("node power=tower", node and t.get("power") == "tower")
        add("node man_made=pole", node and t.get("man_made") == "pole")
        add("node man_made=mast", node and t.get("man_made") == "mast")
        add("node with any support=* tag", node and "support" in t)
        add("node railway=buffer_stop", node and t.get("railway") == "buffer_stop")
        add("node railway=signal", node and t.get("railway") == "signal")
        add("node railway=switch", node and t.get("railway") == "switch")
        add("node railway=railway_crossing", node and t.get("railway") == "railway_crossing")
        add("node railway=tram_stop", node and t.get("railway") == "tram_stop")
        add("way railway=platform", way and t.get("railway") == "platform")
        add("way railway=tram", way and t.get("railway") == "tram")
        add("way railway=tram electrified=contact_line", way and t.get("railway") == "tram"
            and t.get("electrified") == "contact_line")
        add("any object with a tag key or value naming catenary, line_attachment, insulator, "
            "suspension, span_wire, overhead, feeder or rosette",
            any(OVERHEAD_WORDS.search(k) or OVERHEAD_WORDS.search(str(v)) for k, v in t.items()))
    return dict(sorted(c.items()))


def build_extract(raw, track, baked, proj, api_url, fetched, box):
    elements = raw["elements"]
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    cum = oh.cumulative(track)

    def near(p):
        return min(oh.locate(p, track, cum)[0], oh.dist_to_polylines(p, baked))

    def xz(n):
        return proj.xz(nodes[n]["lon"], nodes[n]["lat"])

    features, ways, need = [], [], set()
    for e in elements:
        t = e.get("tags", {})
        base = dict(type=e["type"], id=e["id"], version=e["version"], timestamp=e["timestamp"],
                    tags=keep_tags(t))
        if e["type"] == "node":
            wanted = (t.get("power") or t.get("support") or t.get("man_made") in ("pole", "mast")
                      or t.get("railway") in ("switch", "railway_crossing", "tram_stop"))
            if wanted and near(proj.xz(e["lon"], e["lat"])) <= oh.SELECT_M:
                features.append(dict(base, lon=e["lon"], lat=e["lat"]))
        elif e["type"] == "way":
            pts = [xz(n) for n in e["nodes"]]
            if t.get("railway") == "tram" and min(near(p) for p in pts) <= oh.SELECT_M:
                ways.append(dict(base, nodes=e["nodes"]))
                need.update(e["nodes"])
            elif t.get("railway") == "platform" and min(near(p) for p in pts) <= oh.SELECT_M:
                features.append(dict(base, nodes=e["nodes"]))
                need.update(e["nodes"])
    for k in ("user", "uid", "changeset"):
        assert not any(k in f for f in features + ways)
    return {
        "source": "OpenStreetMap API 0.6 map call, one bounding box, read by fetch_osm.py",
        "licence": "Open Database Licence (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/",
        "attribution": "(c) OpenStreetMap contributors, https://www.openstreetmap.org/copyright",
        "api_url": api_url, "fetched_utc": fetched, "osm_generator": raw.get("generator", ""),
        "bbox_west_south_east_north": [round(v, 6) for v in box],
        "selection": f"features within {oh.SELECT_M:.0f} m of Track.csv or of a baked tram.json rail; "
                     "tags limited to a whitelist; user, uid and changeset dropped",
        "searched_counts_whole_box": searched_counts(elements),
        "nodes": {str(n): [nodes[n]["lon"], nodes[n]["lat"]] for n in sorted(need)},
        "features": sorted(features, key=lambda f: (f["type"], f["id"])),
        "ways": sorted(ways, key=lambda f: f["id"]),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", help="saved raw map.json to use instead of calling the API")
    ap.add_argument("--raw-out", help="where to keep the raw API answer (outside Git)")
    ap.add_argument("--out", default=oh.EXTRACT)
    args = ap.parse_args(argv)
    proj, track, baked = oh.load_projection(), oh.read_track(), oh.baked_rails()
    box = bbox(track, proj)
    if args.input:
        with open(args.input, encoding="utf-8") as f:
            raw = json.load(f)
        url = "(saved copy of " + API.format(w=box[0], s=box[1], e=box[2], n=box[3]) + ")"
        fetched = datetime.datetime.fromtimestamp(os.path.getmtime(args.input), datetime.timezone.utc) \
            .strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        raw, url, fetched = fetch(box)
        if args.raw_out:
            with open(args.raw_out, "w", encoding="utf-8") as f:
                json.dump(raw, f)
    extract = build_extract(raw, track, baked, proj, url, fetched, box)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(extract, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    print(f"{len(extract['features'])} features, {len(extract['ways'])} tram ways, "
          f"{len(extract['nodes'])} nodes, fetched {fetched}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
