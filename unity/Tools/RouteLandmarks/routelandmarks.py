"""Offline index of public landmarks along the Anděl to Pod Děvínem route.

Every entry is derived from files already in the repository (no network).
Positions are recomputed from WGS 84 longitude and latitude with the repo's
own projection (unity/Tools/Smichov/data/projection.py): +X east, +Z north,
metres from the route origin. The stored x/z of each source record must agree.
Run `python3 -I routelandmarks.py` to refresh the index and in-game directory.
"""
import csv
import importlib.util
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "Smichov", "data")
PLACES = os.path.join(HERE, "..", "..", "Assets", "PragueDrive", "Resources", "Names", "Places.txt")
APRON_M = 120.0       # same apron as corridor.geojson
AGREE_M = 0.02        # recomputed vs stored x/z, rounding is 0.001 m
DUPLICATE_M = 5.0

# Curated landmark IDs paired with their source record IDs.
STOPS = [("stop-andel", "U1040Z2"), ("stop-krizova", "U302Z3"),
         ("stop-sprava-socialniho-zabezpeceni", "U817Z2"),
         ("stop-pod-konvarkou", "U562Z1"), ("stop-konvarka", "U282Z1"),
         ("stop-kesnerka", "U252Z1")]
JUNCTIONS = [("junction-plzenska-radlicka", 17), ("junction-radlicka-krizova", 61),
             ("junction-krizova-na-konvarce", 96),
             ("junction-na-konvarce-pod-devinem", 137),
             ("route-end-pod-devinem", 182)]
OSM = "© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)"
GTFS = ("Prague public transport extract, Kujala, Weckström, Darst, Dec 2016, CC0 1.0; "
        "offsets from the route use " + OSM)
FIELDS = ["id", "name", "kind", "x_m", "z_m", "longitude", "latitude", "source_file",
          "record", "nearest_route_index", "nearest_route_s_m", "distance_to_route_m",
          "evidence", "attribution"]


def load_projection():
    spec = importlib.util.spec_from_file_location("projection", os.path.join(DATA, "projection.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _json(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def route_rows():
    with open(os.path.join(DATA, "route.csv"), encoding="utf-8", newline="") as f:
        return [dict(index=int(r["index"]), s_m=float(r["s_m"]), x=float(r["x"]), z=float(r["z"]),
                     osm_node_id=int(r["osm_node_id"])) for r in csv.DictReader(f)]


def nearest(route, x, z):
    return min(route, key=lambda r: math.hypot(r["x"] - x, r["z"] - z))


def build():
    proj = load_projection()
    route = route_rows()
    stops = {s["stop_id"]: s for s in _json("transit.json")["stops"]}
    juncs = {j["index"]: j for j in _json("junctions.json")["junctions"]}
    out = []
    for lid, sid in STOPS:
        s = stops[sid]
        out.append(dict(id=lid, name=s["stop"], kind="transit stop (nominal service position)",
                        lon=s["longitude"], lat=s["latitude"], sx=s["x"], sz=s["z"],
                        dist=s["offset"],
                        source_file="unity/Tools/Smichov/data/transit.json",
                        record="stops[stop_id=%s]" % sid,
                        evidence="GTFS stop %s, nearest route street %s" % (sid, s["nearby"]),
                        attribution=GTFS))
    for lid, idx in JUNCTIONS:
        j = juncs[idx]
        if idx == route[-1]["index"]:
            arms = sorted({a["name"] for a in j["arms"] if a["name"]})
            name = "%s, end of route at %s" % (j["in_street"], " / ".join(arms))
        else:
            name = " / ".join(dict.fromkeys(n for n in (j["in_street"], j["out_street"]) if n))
            name += " junction"
        out.append(dict(id=lid, name=name, kind="street junction on the route",
                        lon=j["longitude"], lat=j["latitude"], sx=j["x"], sz=j["z"],
                        dist=0.0, junction_index=idx, osm_node_id=j["osm_node_id"],
                        source_file="unity/Tools/Smichov/data/junctions.json",
                        record="junctions[index=%d] OSM node %d" % (idx, j["osm_node_id"]),
                        evidence="OSM node %d, route index %d, street %s to %s" % (
                            j["osm_node_id"], idx, j["in_street"] or "start", j["out_street"] or "end"),
                        attribution=OSM))
    rows = []
    for e in out:
        x, z = proj.xz(e["lon"], e["lat"])
        e["x"], e["z"] = x, z
        e["near"] = nearest(route, x, z)
        rows.append(e)
    return rows, route


def validate(rows, route):
    errors = []
    xs = [r["x"] for r in route]
    zs = [r["z"] for r in route]
    for e in rows:
        if abs(e["x"] - e["sx"]) > AGREE_M or abs(e["z"] - e["sz"]) > AGREE_M:
            errors.append("%s: recomputed (%.3f, %.3f) differs from stored (%s, %s)" % (
                e["id"], e["x"], e["z"], e["sx"], e["sz"]))
        if not (min(xs) - APRON_M <= e["x"] <= max(xs) + APRON_M
                and min(zs) - APRON_M <= e["z"] <= max(zs) + APRON_M):
            errors.append("%s: outside route bounds plus %g m apron" % (e["id"], APRON_M))
        if not e["name"].strip():
            errors.append("%s: empty name" % e["id"])
        if "junction_index" in e:
            near = e["near"]
            if (near["index"] != e["junction_index"] or near["osm_node_id"] != e["osm_node_id"]
                    or math.hypot(e["x"] - near["x"], e["z"] - near["z"]) > AGREE_M):
                errors.append("%s: junction does not match its route node" % e["id"])
        if not 0 <= e["dist"] <= APRON_M:
            errors.append("%s: invalid offset from route line" % e["id"])
    ids = [e["id"] for e in rows]
    if len(set(ids)) != len(ids):
        errors.append("duplicate ids")
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if math.hypot(a["x"] - b["x"], a["z"] - b["z"]) < DUPLICATE_M:
                errors.append("%s and %s are within %g m" % (a["id"], b["id"], DUPLICATE_M))
            if a["name"] == b["name"] and a["kind"] == b["kind"]:
                errors.append("%s and %s share name and kind" % (a["id"], b["id"]))
    return errors


def csv_text(rows):
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, FIELDS, lineterminator="\n")
    w.writeheader()
    for e in rows:
        w.writerow(dict(id=e["id"], name=e["name"], kind=e["kind"], x_m="%.3f" % e["x"],
                        z_m="%.3f" % e["z"], longitude=e["lon"], latitude=e["lat"],
                        source_file=e["source_file"], record=e["record"],
                        nearest_route_index=e["near"]["index"], nearest_route_s_m=e["near"]["s_m"],
                        distance_to_route_m="%.2f" % e["dist"], evidence=e["evidence"],
                        attribution=e["attribution"]))
    return buf.getvalue()


def places_text(rows):
    """Compact, tab-separated public stops and junctions for the pause map."""
    lines = ["places,1", "© OpenStreetMap contributors, ODbL 1.0. Stops from Prague GTFS 2016, CC0."]
    for row in rows:
        name = row["name"].removesuffix(" junction")
        kind = "Stop" if row["id"].startswith("stop-") else "Junction"
        if row["id"] == "route-end-pod-devinem":
            name, kind = "Pod Děvínem / K Závěrce", "Route end"
        if any(c in name for c in "\t\r\n"):
            raise ValueError("Unexpected character in place name")
        lines.append(f'{kind}\t{name}\t{row["x"]:.3f}\t{row["z"]:.3f}')
    return "\n".join(lines) + "\n"


def markdown_text(rows):
    lines = ["# Route landmarks", "",
             "Generated by `routelandmarks.py` from files in this repository; do not edit by hand. "
             "Coordinates are metres from the route origin (+X east, +Z north), projected with "
             "[projection.py](../Smichov/data/projection.py). The machine-readable copy is "
             "[index.csv](index.csv). \"Nearest route node\" identifies the closest node of "
             "[route.csv](../Smichov/data/route.csv) by straight-line distance (its index and distance "
             "along the route in metres). The offset is the distance to the route line.", "",
             "| Name | Kind | X m | Z m | Nearest route node (index, s m) | Offset m | Evidence |",
             "| --- | --- | ---: | ---: | --- | ---: | --- |"]
    for e in rows:
        src = "[%s](../Smichov/data/%s), %s" % (os.path.basename(e["source_file"]),
                                                os.path.basename(e["source_file"]), e["record"])
        lines.append("| %s | %s | %.1f | %.1f | %d, %.3f | %.2f | %s |" % (
            e["name"], e["kind"], e["x"], e["z"], e["near"]["index"], e["near"]["s_m"], e["dist"], src))
    lines += ["", "## Limits", "",
              "- Stops are nominal service positions from a December 2016 timetable extract, not platform edges. "
              "Junctions are OSM nodes of the route line.",
              "- Only public street and transit names are included. Nothing here identifies a house, a resident "
              "or a photograph, and no appearance is claimed.",
              "- Each listed stop name appears once, using the recorded service position nearest the route line.", "",
              "## Attribution", "",
              "Junctions and route distances: " + OSM + ". Stops: " + GTFS + ". "
              "[Source notes and original extracts](../Smichov/data/SOURCES.md).", ""]
    return "\n".join(lines)


def main():
    rows, route = build()
    errors = validate(rows, route)
    if errors:
        raise SystemExit("\n".join(errors))
    with open(os.path.join(HERE, "index.csv"), "w", encoding="utf-8", newline="") as f:
        f.write(csv_text(rows))
    with open(os.path.join(HERE, "INDEX.md"), "w", encoding="utf-8", newline="") as f:
        f.write(markdown_text(rows))
    with open(PLACES, "w", encoding="utf-8", newline="") as f:
        f.write(places_text(rows))


if __name__ == "__main__":
    main()
