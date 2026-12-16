"""Offline evidence table for tram hardware along the project's tram corridor.

Reads only files that are committed to the repository:

* ``osm-overhead-extract.json`` - a small, tag-whitelisted extract of OpenStreetMap
  (made once by ``fetch_osm.py``; ODbL 1.0, (c) OpenStreetMap contributors),
* ``Resources/Transit/Track.csv`` - the tram's own path in the game (metres),
* ``Smichov/data/tram.json`` - every tram rail section baked into the district,
* ``Smichov/data/transit.json`` - the 2016 CC0 stop list used as an independent check.

Coordinates are metres on the repo's tangent plane (+X east, +Z north, origin at the
first OSM point on Plzenska, ``Smichov/data/projection.py``). Positive right offsets
lie to the right in the tram's travel order (row order of Track.csv).

Run ``python3 -I overhead.py`` to rewrite the two CSV files and ``--check`` to verify
that the committed files match this script and to print the distance checks.
"""
import argparse
import csv
import importlib.util
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "Smichov", "data")
TRACK = os.path.join(HERE, "..", "..", "Assets", "PragueDrive", "Resources", "Transit", "Track.csv")
EXTRACT = os.path.join(HERE, "osm-overhead-extract.json")
EVIDENCE = os.path.join(HERE, "overhead-evidence.csv")
WIRE = os.path.join(HERE, "overhead-wire-ways.csv")

TRAM_HALF_WIDTH_M = 1.27   # StreetTram.cs, Boxes[0]: the tram's contact box half-width
TRAM_SOURCE = os.path.join(HERE, "..", "..", "Assets", "PragueDrive", "Transit", "StreetTram.cs")
CORRIDOR_M = 20.0     # a feature belongs to the corridor within this distance of our tracks
SELECT_M = 60.0       # the extract keeps features within this distance (fetch_osm.py)
LICENCE = "ODbL 1.0, (c) OpenStreetMap contributors"
EVIDENCE_FIELDS = [
    "id", "category", "osm_type", "osm_id", "osm_version", "osm_timestamp", "x_m", "z_m",
    "x2_m", "z2_m", "extent_m", "track_s_m", "right_offset_m", "dist_track_m",
    "dist_baked_rail_m", "dist_osm_rail_m", "ref", "confidence", "evidence", "notes", "licence"]
WIRE_FIELDS = [
    "osm_way_id", "osm_version", "osm_timestamp", "electrified", "voltage_v", "frequency_hz",
    "length_in_corridor_m", "dist_track_m_min", "dist_track_m_max", "licence"]

# Tags that may appear in the extract; free-text and identity tags are never kept.
TAG_KEYS = (
    "power", "support", "man_made", "railway", "public_transport", "highway", "tram", "bus",
    "ref", "ref:PID", "local_ref", "name", "alt_name", "electrified", "voltage", "frequency",
    "gauge", "maxspeed", "oneway", "area", "shelter", "bench", "bin", "lit", "tactile_paving",
    "surface", "source", "survey:date", "check_date", "railway:switch:electric", "noref",
    "level", "layer", "tunnel", "bridge", "embedded_rails", "psv", "access", "wheelchair",
    "height", "kerb", "kerb:height", "traffic_signals:direction", "railway:signal:direction")
IDENTITY_KEYS = ("user", "uid", "changeset")


def load_projection():
    spec = importlib.util.spec_from_file_location("projection", os.path.join(DATA, "projection.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_track(path=TRACK):
    with open(path, encoding="utf-8", newline="") as f:
        return [(float(r["x"]), float(r["z"])) for r in csv.DictReader(f)]


def read_json(name, base=DATA):
    with open(os.path.join(base, name), encoding="utf-8") as f:
        return json.load(f)


def baked_rails():
    """Polylines of every tram rail section in the district (tram.json)."""
    return [[tuple(p) for p in f["xz"]] for f in read_json("tram.json")["features"]]


# ---------------------------------------------------------------- geometry

def seg_point(p, a, b):
    """Return (distance, parameter t in 0..1) from point p to segment ab."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dz * dz
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / length2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz), t


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _segments_cross(a, b, c, d):
    d1, d2, d3, d4 = _cross(c, d, a), _cross(c, d, b), _cross(a, b, c), _cross(a, b, d)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 != 0 and d2 != 0 and d3 != 0 and d4 != 0


def seg_seg(a, b, c, d):
    """Distance between segments ab and cd (0 when they cross)."""
    if _segments_cross(a, b, c, d):
        return 0.0
    return min(seg_point(a, c, d)[0], seg_point(b, c, d)[0],
               seg_point(c, a, b)[0], seg_point(d, a, b)[0])


def cumulative(track):
    s = [0.0]
    for a, b in zip(track, track[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return s


def locate(p, track, cum):
    """Nearest point on a polyline: (distance, s along it, right offset)."""
    best = None
    for i in range(len(track) - 1):
        a, b = track[i], track[i + 1]
        d, t = seg_point(p, a, b)
        if best is None or d < best[0]:
            best = (d, i, t)
    d, i, t = best
    a, b = track[i], track[i + 1]
    seg = math.hypot(b[0] - a[0], b[1] - a[1])
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    right = -cross / seg if seg else 0.0
    if d < 1e-9:
        right = 0.0
    return d, cum[i] + t * seg, right


def beyond_ends(p, track, cum, tol=0.01):
    """True when the nearest point of the polyline is its first or last sample (off its end)."""
    d, s, _ = locate(p, track, cum)
    return d > 0.5 and (s <= tol or s >= cum[-1] - tol)


def dist_to_polylines(p, polylines):
    best = math.inf
    for line in polylines:
        for a, b in zip(line, line[1:]):
            best = min(best, seg_point(p, a, b)[0])
    return best


def seg_to_polylines(a, b, polylines):
    best = math.inf
    for line in polylines:
        for c, d in zip(line, line[1:]):
            best = min(best, seg_seg(a, b, c, d))
    return best


# ---------------------------------------------------------------- extract

def load_extract(path=EXTRACT):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def local_xz(proj, lon, lat):
    return proj.xz(lon, lat)


def tram_way_geometry(extract, proj):
    nodes = {int(k): v for k, v in extract["nodes"].items()}
    ways = {}
    for w in extract["ways"]:
        if w["tags"].get("railway") == "tram":
            ways[w["id"]] = [local_xz(proj, *nodes[n]) for n in w["nodes"]]
    return nodes, ways


def topology_degree(extract):
    """Number of tram way segments meeting at each node (2 along a plain way)."""
    degree = {}
    for w in extract["ways"]:
        if w["tags"].get("railway") != "tram":
            continue
        ids = w["nodes"]
        for i, n in enumerate(ids):
            degree[n] = degree.get(n, 0) + (1 if i in (0, len(ids) - 1) else 2)
    return degree


def _fmt(v):
    return "" if v is None else f"{v:.2f}"


def _short(tags, keys):
    return "; ".join(f"{k}={tags[k]}" for k in keys if k in tags)


STOP_PAIR = lambda ref: ref[:-1] if ref and ref.endswith("P") else ref


def build_rows(extract=None, track=None, baked=None, proj=None, transit=None):
    extract = extract or load_extract()
    track = track or read_track()
    baked = baked or baked_rails()
    proj = proj or load_projection()
    transit = transit or read_json("transit.json")
    cum = cumulative(track)
    nodes, osm_rails = tram_way_geometry(extract, proj)
    osm_lines = list(osm_rails.values())
    degree = topology_degree(extract)
    stops2016 = {s["stop_id"]: s for s in transit["stops"]}
    rows = []

    def base(feature, category, point, extra):
        d, s, right = locate(point, track, cum)
        t = feature["tags"]
        row = dict(
            id=f"{category}-{feature['type'][0]}{feature['id']}", category=category,
            osm_type=feature["type"], osm_id=feature["id"], osm_version=feature["version"],
            osm_timestamp=feature["timestamp"], x_m=_fmt(point[0]), z_m=_fmt(point[1]),
            x2_m="", z2_m="", extent_m="", track_s_m=_fmt(s), right_offset_m=_fmt(right),
            dist_track_m=_fmt(d), dist_baked_rail_m=_fmt(dist_to_polylines(point, baked)),
            dist_osm_rail_m=_fmt(dist_to_polylines(point, osm_lines)),
            ref=t.get("ref:PID") or t.get("ref") or t.get("local_ref") or "", licence=LICENCE)
        row.update(extra)
        if beyond_ends(point, track, cum):
            row.update(track_s_m="", right_offset_m="")
            row["notes"] = (row.get("notes", "") + " Nearest point of Track.csv is its start or end, "
                            "so this lies off the ends of the tram path: no track_s_m or offset.").strip()
        return row, d

    for f in extract["features"]:
        t = f["tags"]
        if f["type"] == "node":
            p = local_xz(proj, f["lon"], f["lat"])
            near = min(locate(p, track, cum)[0], dist_to_polylines(p, baked))
            if near > CORRIDOR_M:
                continue
            if t.get("power") == "catenary_mast":
                row, _ = base(f, "support_pole", p, dict(
                    confidence="mapped-point",
                    evidence=_short(t, ("power", "source", "support")) or "power=catenary_mast",
                    notes="Type, height, attachment and ownership not mapped; position source not stated."))
            elif t.get("railway") == "switch":
                sv = t.get("survey:date")
                row, _ = base(f, "rail_switch", p, dict(
                    confidence="mapped-point",
                    evidence=_short(t, ("railway", "railway:switch:electric", "survey:date", "ref")),
                    notes=("Switch node; the tag railway:switch:electric says whether the points are "
                           "electrically operated, nothing about the overhead wire. "
                           + (f"Survey date {sv} is mapper-stated." if sv else "No survey date."))
                    + f" railway=tram way segments meeting here: {degree.get(f['id'], 0)}."))
            elif t.get("railway") == "railway_crossing":
                row, _ = base(f, "rail_crossing", p, dict(
                    confidence="mapped-point", evidence=_short(t, ("railway", "noref")),
                    notes=("Node tagged railway=railway_crossing. railway=tram way segments meeting here: "
                           f"{degree.get(f['id'], 0)} (4 is what two tram tracks crossing would give; "
                           "fewer means a non-tram way is involved).")))
            elif t.get("railway") == "tram_stop" and t.get("public_transport") == "stop_position":
                pair = stops2016.get(STOP_PAIR(t.get("ref:PID", "")))
                cross = ""
                if pair:
                    gap = math.hypot(p[0] - pair["x"], p[1] - pair["z"])
                    cross = f"2016 CC0 stop {pair['stop_id']} lies {gap:.1f} m away."
                row, _ = base(f, "stop_position", p, dict(
                    confidence="mapped-point",
                    evidence=_short(t, ("railway", "public_transport", "name", "alt_name", "source")),
                    notes=("Where the vehicle halts, not the platform edge. " + cross).strip()))
            else:
                continue
            rows.append(row)
        elif f["type"] == "way" and t.get("railway") == "platform" and t.get("tram") == "yes":
            ring = [local_xz(proj, *nodes[n]) for n in f["nodes"]]
            edges = list(zip(ring, ring[1:]))
            near = min(seg_to_polylines(a, b, [track]) for a, b in edges)
            if near > CORRIDOR_M:
                continue
            # The edge facing the tracks: smallest gap to our path, longer edge on a tie.
            a, b = min(edges, key=lambda e: (round(seg_to_polylines(e[0], e[1], [track]), 2),
                                             -math.hypot(e[1][0] - e[0][0], e[1][1] - e[0][1])))
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            gap = seg_to_polylines(a, b, [track])
            _, s_a, _ = locate(a, track, cum)
            _, s_b, _ = locate(b, track, cum)
            row, _ = base(f, "platform_edge", mid, dict(
                x_m=_fmt(a[0]), z_m=_fmt(a[1]), x2_m=_fmt(b[0]), z2_m=_fmt(b[1]),
                extent_m=_fmt(math.hypot(b[0] - a[0], b[1] - a[1])), confidence="mapped-area-edge",
                evidence=_short(t, ("railway", "public_transport", "ref", "shelter", "bench", "tactile_paving", "source")),
                notes=("Edge of the mapped platform polygon that faces the track, chosen by this script; "
                       "the polygon is a hand-drawn outline. No platform height or kerb height is tagged. "
                       f"Edge spans track s {min(s_a, s_b):.1f} to {max(s_a, s_b):.1f} m. "
                       f"Closest approach of the edge to Track.csv {gap:.2f} m, which leaves "
                       f"{gap - TRAM_HALF_WIDTH_M:.2f} m beside the tram's {TRAM_HALF_WIDTH_M} m "
                       "half-width contact box.")))
            # the table position of an edge is its first end; distances use the midpoint
            d_mid, s_mid, right_mid = locate(mid, track, cum)
            row.update(track_s_m=_fmt(s_mid), right_offset_m=_fmt(right_mid), dist_track_m=_fmt(d_mid),
                       dist_baked_rail_m=_fmt(dist_to_polylines(mid, baked)),
                       dist_osm_rail_m=_fmt(dist_to_polylines(mid, osm_lines)))
            rows.append(row)

    mapped = {r["osm_id"] for r in rows if r["osm_type"] == "node"}
    for nid, deg in sorted(degree.items()):
        if deg < 3 or nid in mapped or str(nid) not in extract["nodes"]:
            continue
        p = local_xz(proj, *extract["nodes"][str(nid)])
        near = min(locate(p, track, cum)[0], dist_to_polylines(p, baked))
        if near > CORRIDOR_M:
            continue
        d, s, right = locate(p, track, cum)
        rows.append(dict(
            id=f"rail_junction-n{nid}", category="rail_junction", osm_type="node", osm_id=nid,
            osm_version="", osm_timestamp="", x_m=_fmt(p[0]), z_m=_fmt(p[1]), x2_m="", z2_m="",
            extent_m="", track_s_m=_fmt(s), right_offset_m=_fmt(right), dist_track_m=_fmt(d),
            dist_baked_rail_m=_fmt(dist_to_polylines(p, baked)),
            dist_osm_rail_m=_fmt(dist_to_polylines(p, osm_lines)), ref="",
            confidence="derived-topology",
            evidence=f"{deg} tram way segment ends meet at this node",
            notes="Found by counting tram ways at a shared node, not tagged as a switch.",
            licence=LICENCE))
    rows.sort(key=lambda r: (r["category"], float(r["track_s_m"] or 1e9), r["id"]))
    return rows


def build_wire_rows(extract=None, track=None, proj=None):
    extract = extract or load_extract()
    track = track or read_track()
    proj = proj or load_projection()
    _, ways = tram_way_geometry(extract, proj)
    meta = {w["id"]: w for w in extract["ways"]}
    rows = []
    for wid, pts in sorted(ways.items()):
        # sample every 1 m so that "in corridor" length is a measured quantity
        length = 0.0
        dists = []
        for a, b in zip(pts, pts[1:]):
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            steps = max(1, int(round(seg)))
            for k in range(steps):
                q = (a[0] + (b[0] - a[0]) * (k + .5) / steps, a[1] + (b[1] - a[1]) * (k + .5) / steps)
                d = seg_point_polyline(q, track)
                dists.append(d)
                if d <= CORRIDOR_M:
                    length += seg / steps
        if length <= 0:
            continue
        w = meta[wid]
        t = w["tags"]
        in_corr = [d for d in dists if d <= CORRIDOR_M]
        rows.append(dict(
            osm_way_id=wid, osm_version=w["version"], osm_timestamp=w["timestamp"],
            electrified=t.get("electrified", ""), voltage_v=t.get("voltage", ""),
            frequency_hz=t.get("frequency", ""), length_in_corridor_m=_fmt(length),
            dist_track_m_min=_fmt(min(in_corr)), dist_track_m_max=_fmt(max(in_corr)), licence=LICENCE))
    return rows


def seg_point_polyline(p, line):
    return min(seg_point(p, a, b)[0] for a, b in zip(line, line[1:]))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def csv_text(fields, rows):
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def distance_report(rows):
    """Measured distances of the table to our tracks, as printable lines."""
    lines = []
    for cat in sorted({r["category"] for r in rows}):
        sub = [r for r in rows if r["category"] == cat]
        dt = [float(r["dist_track_m"]) for r in sub]
        db = [float(r["dist_baked_rail_m"]) for r in sub]
        do = [float(r["dist_osm_rail_m"]) for r in sub]
        lines.append(f"{cat:14s} n={len(sub):3d}  to Track.csv median {statistics.median(dt):6.2f} max {max(dt):6.2f} m"
                     f"  | to baked rail (tram.json) median {statistics.median(db):6.2f} max {max(db):6.2f} m"
                     f"  | to mapped OSM tram way median {statistics.median(do):6.2f} max {max(do):6.2f} m")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="verify committed CSVs and print distances; write nothing")
    args = ap.parse_args(argv)
    rows = build_rows()
    wires = build_wire_rows()
    if args.check:
        ok = True
        for path, fields, data in ((EVIDENCE, EVIDENCE_FIELDS, rows), (WIRE, WIRE_FIELDS, wires)):
            with open(path, encoding="utf-8", newline="") as f:
                same = f.read() == csv_text(fields, data)
            print(("ok       " if same else "MISMATCH ") + os.path.basename(path))
            ok = ok and same
        for line in distance_report(rows):
            print(line)
        return 0 if ok else 1
    write_csv(EVIDENCE, EVIDENCE_FIELDS, rows)
    write_csv(WIRE, WIRE_FIELDS, wires)
    print(f"wrote {len(rows)} evidence rows and {len(wires)} wire rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
