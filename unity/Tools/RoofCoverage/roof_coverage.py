"""Shortlist the most visible hillside targets that lack height or roof evidence.

Reads only files already in the repository. Standard library only. Writes
coverage.csv next to this script, or compares with it when run with --check.

Data © OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright).
The output is a derived database under the same licence.
"""
import csv
import io
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
TARGETS = TOOLS / "Survey" / "targets.csv"
EVIDENCE = TOOLS / "Survey" / "Evidence" / "building-evidence.csv"
FACADES = TOOLS / "Survey" / "facades.json"
BUILDINGS = TOOLS / "Smichov" / "data" / "buildings.json"
ROUTE = TOOLS / "Smichov" / "data" / "route.csv"
OUTPUT = HERE / "coverage.csv"

SHORTLIST = 20       # rows given a rank
ALONGSIDE_M = 30.0   # route counted as "alongside" a footprint within this distance
STEP_M = 1.0         # route sampling for the alongside length
COLUMNS = ["rank", "target_id", "way_id", "source_url", "zone", "s_m", "side", "gap_m",
           "angle_deg", "alongside_m", "frontage_m", "building", "levels", "roof_shape", "tile_height_m",
           "lacks_height", "lacks_roof", "reasons"]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def route_line(rows):
    """Route points (x, z) and cumulative stations, from route.csv."""
    pts = [(float(r["x"]), float(r["z"])) for r in rows]
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    return pts, s


def at(pts, s, station):
    """Point on the polyline at a station, clamped to its ends."""
    station = min(max(station, 0.0), s[-1])
    for i in range(1, len(pts)):
        if s[i] >= station:
            span = s[i] - s[i - 1]
            t = 0.0 if span == 0 else (station - s[i - 1]) / span
            (ax, az), (bx, bz) = pts[i - 1], pts[i]
            return ax + t * (bx - ax), az + t * (bz - az)
    return pts[-1]


def segment_distance(p, a, b):
    ax, az = a
    dx, dz = b[0] - ax, b[1] - az
    length2 = dx * dx + dz * dz
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - az) * dz) / length2))
    return math.dist(p, (ax + t * dx, az + t * dz))


def inside(p, ring):
    x, z = p
    hit = False
    for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
        if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
            hit = not hit
    return hit


def ring_distance(p, ring):
    if inside(p, ring):
        return 0.0
    return min(segment_distance(p, a, b) for a, b in zip(ring, ring[1:] + ring[:1]))


def subtended_degrees(p, ring):
    """Horizontal angle the footprint fills, seen from p. 360 if p is inside."""
    if inside(p, ring):
        return 360.0
    angles = sorted(math.atan2(z - p[1], x - p[0]) for x, z in ring)
    # The footprint occupies the complement of the largest empty gap between bearings.
    gaps = [b - a for a, b in zip(angles, angles[1:])] + [angles[0] + 2 * math.pi - angles[-1]]
    return math.degrees(2 * math.pi - max(gaps))


def frontage(ring, pts, s, station):
    """Footprint extent along the local route direction at the closest station (m)."""
    a, b = at(pts, s, station - 1), at(pts, s, station + 1)
    dx, dz = b[0] - a[0], b[1] - a[1]
    norm = math.hypot(dx, dz) or 1.0
    proj = [(x * dx + z * dz) / norm for x, z in ring]
    return max(proj) - min(proj)


def measure(ring, pts, s, station):
    p = at(pts, s, station)
    angle = subtended_degrees(p, ring)
    alongside = 0.0
    k = 0
    while k * STEP_M <= s[-1]:
        if ring_distance(at(pts, s, k * STEP_M), ring) <= ALONGSIDE_M:
            alongside += STEP_M
        k += 1
    return angle, alongside, frontage(ring, pts, s, station)


def build():
    targets = read_csv(TARGETS)
    evidence = {r["target_id"]: r for r in read_csv(EVIDENCE)}
    facades = {f["id"]: f for f in json.loads(FACADES.read_text(encoding="utf-8"))}
    buildings = {b["id"]: b for b in json.loads(BUILDINGS.read_text(encoding="utf-8"))}
    pts, s = route_line(read_csv(ROUTE))

    rows = []
    for t in targets:
        tid = t["id"]
        ev = evidence[tid]
        flat = buildings[tid]["outline"]
        ring = list(zip(flat[::2], flat[1::2]))
        angle, alongside, front = measure(ring, pts, s, float(t["s_m"]))
        levels = ev["levels"]
        roof = ev["roof_shape"] or facades.get(tid, {}).get("roof_shape", "")
        reasons = []
        if ev["status"] != "alive":
            reasons.append("OSM way deleted; excluded")
        if not levels:
            reasons.append("no building:levels tag")
        if not roof:
            reasons.append("no roof:shape tag")
        if not t["tile_height_m"]:
            reasons.append("tile height absent")
        elif not levels:
            reasons.append("tile height may be inferred; not counted as evidence")
        rows.append({
            "rank": "", "target_id": tid, "way_id": ev["way_id"], "source_url": ev["source_url"],
            "zone": t["zone"], "s_m": t["s_m"], "side": t["side"], "gap_m": t["gap_m"],
            "angle_deg": f"{angle:.1f}", "alongside_m": f"{alongside:.0f}", "frontage_m": f"{front:.1f}",
            "building": ev["building"], "levels": levels, "roof_shape": roof, "tile_height_m": t["tile_height_m"],
            "lacks_height": "yes" if not levels else "no", "lacks_roof": "yes" if not roof else "no",
            "reasons": "; ".join(reasons),
            "_alive": ev["status"] == "alive", "_angle": angle, "_alongside": alongside,
        })

    candidates = [r for r in rows if r["_alive"] and (r["lacks_height"] == "yes" or r["lacks_roof"] == "yes")]
    candidates.sort(key=lambda r: (-round(r["_angle"], 1), -r["_alongside"], r["target_id"]))
    for i, r in enumerate(candidates[:SHORTLIST], 1):
        r["rank"] = str(i)
    rows.sort(key=lambda r: (int(r["rank"]) if r["rank"] else 10 ** 6, float(r["s_m"]), r["target_id"]))
    return rows


def render(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def main(argv):
    text = render(build())
    if "--check" in argv:
        if OUTPUT.read_text(encoding="utf-8") != text:
            print("coverage.csv is out of date; run roof_coverage.py", file=sys.stderr)
            return 1
        print("coverage.csv matches the repository sources")
        return 0
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
