"""Build the compact street-name index used by the Unity street-name lookup.

Reads the OpenStreetMap extracts roads.json and terminal.json in unity/Tools/Smichov/data
and writes ``unity/Assets/PragueDrive/Resources/Names/Streets.txt``.
Python standard library only. No network access.

© OpenStreetMap contributors, ODbL 1.0. See README.md in this folder.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[1]
SOURCE = UNITY / "Tools/Smichov/data/roads.json"
TERMINAL = SOURCE.with_name("terminal.json")
LINK = SOURCE.parents[1] / "DriveLinks"
OUTPUT = UNITY / "Assets/PragueDrive/Resources/Names/Streets.txt"

FORMAT = "streetnames,1"
# Simplification tolerance in metres. Output coordinates are whole decimetres.
TOLERANCE = 0.25
UNIT = 0.1

ROAD = 0
PEDESTRIAN = 1  # Named pedestrian street or square. The free drive uses some.


def category(feature):
    """Return ROAD, PEDESTRIAN or None for features a driver cannot be on."""
    if feature.get("tunnel"):
        return None  # Underground: Mrázovka tunnel, metro and similar.
    kind, detail = feature.get("kind"), feature.get("detail")
    if kind in ("major_road", "minor_road"):
        return ROAD
    if kind == "other" and detail == "living_street":
        return ROAD
    if kind == "path" and detail == "pedestrian" and feature.get("name"):
        return PEDESTRIAN
    # Sidewalks, footways, crossings, steps, cycleways, rail, tram and busways.
    return None


def _distance(p, a, b):
    ax, az = a
    dx, dz = b[0] - ax, b[1] - az
    length = dx * dx + dz * dz
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - az) * dz) / length))
    return math.hypot(p[0] - ax - t * dx, p[1] - az - t * dz)


def simplify(points, tolerance=TOLERANCE):
    """Douglas-Peucker. Keeps both ends; every input point stays within tolerance."""
    points = [tuple(p) for p in points]
    unique = [points[0]]
    for p in points[1:]:
        if p != unique[-1]:
            unique.append(p)
    if len(unique) < 3:
        return unique
    keep = [False] * len(unique)
    keep[0] = keep[-1] = True
    stack = [(0, len(unique) - 1)]
    while stack:
        first, last = stack.pop()
        worst, index = -1.0, -1
        for i in range(first + 1, last):
            d = _distance(unique[i], unique[first], unique[last])
            if d > worst:
                worst, index = d, i
        if index >= 0 and worst > tolerance:
            keep[index] = True
            stack.append((first, index))
            stack.append((index, last))
    return [p for p, k in zip(unique, keep) if k]


def quantize(points):
    out = []
    for x, z in points:
        q = (int(round(x / UNIT)), int(round(z / UNIT)))
        if not out or q != out[-1]:
            out.append(q)
    return out


def build(data, tolerance=TOLERANCE):
    """Return the index text for a parsed roads.json document."""
    names = sorted({f["name"] for f in data["features"] if f.get("name") and category(f) is not None})
    number = {name: i + 1 for i, name in enumerate(names)}  # 0 means unnamed
    lines = []
    for feature in data["features"]:
        kind = category(feature)
        if kind is None:
            continue
        points = quantize(simplify(feature["xz"], tolerance))
        if len(points) < 2:
            continue
        cells = [str(number.get(feature.get("name") or "", 0)), str(kind),
                 str(points[0][0]), str(points[0][1])]
        for (ax, az), (bx, bz) in zip(points, points[1:]):
            cells += [str(bx - ax), str(bz - az)]
        lines.append("line," + ",".join(cells))
    lines.sort(key=lambda line: [int(c) for c in line[5:].split(",")[:4]])
    header = [
        FORMAT,
        "credit,Street names and geometry © OpenStreetMap contributors, ODbL 1.0. "
        "https://www.openstreetmap.org/copyright",
        "source," + str(data.get("source", "")),
        "origin,%s,%s" % tuple(data["origin"]),
        "unit,%g" % UNIT,
    ]
    for name in names:
        if "\n" in name or "\r" in name:
            raise ValueError("Unexpected line break in a street name")
        header.append("name," + name)
    return "\n".join(header + lines) + "\n"


def return_spans():
    """Two named residential ways on the actual one-way road, clipped out of roads.json."""
    with (LINK / "link-path.csv").open(encoding="utf-8", newline="") as stream:
        points = [[float(row["x"]), float(row["z"])] for row in csv.DictReader(stream)]
    evidence = json.loads((LINK / "link.json").read_text(encoding="utf-8"))
    # The corner is rounded for driving. Use the closest baked sample to shared node 26781914.
    node = (-154.94, -1331.26)
    corner = min(range(len(points)), key=lambda i: math.dist(points[i], node))
    if not 0 < corner < len(points) - 1 or math.dist(points[corner], node) > 2:
        raise ValueError("Missing Franty Kocourka junction")
    if [w["id"] for w in evidence["ways"]] != [4672714, 4672705]:
        raise ValueError("Unexpected return street order")
    return [dict(name=way["tags"]["name"], kind="minor_road", detail=way["tags"]["highway"],
                 oneway=True, tunnel=False, xz=span)
            for way, span in zip(evidence["ways"], (points[:corner + 1], points[corner:]))]


def load_roads(source=SOURCE, terminal=None):
    """Keep the original corridor intact. Its continuations share clipped endpoints and IDs."""
    data = json.loads(source.read_text(encoding="utf-8"))
    if "OpenStreetMap" not in data.get("source", "") or "odbl" not in data.get("license", "").lower():
        raise SystemExit("Source lacks the OpenStreetMap ODbL credit")
    if terminal is None and source.resolve() == SOURCE:
        terminal = TERMINAL
    if terminal is not None:
        extra = json.loads(terminal.read_text(encoding="utf-8"))
        for key in ("source", "license", "origin"):
            if extra[key] != data[key]:
                raise SystemExit(f"Terminal extract has a different {key}")
        for group in ("street", "yard", "south"):
            data["features"].extend(extra[group])
    if source.resolve() == SOURCE:
        data["features"].extend(return_spans())
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--terminal", type=Path, help="continuations (included by default for the shipped roads)")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true", help="fail if the output is stale")
    args = parser.parse_args(argv)
    text = build(load_roads(args.source, args.terminal))
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.exists() else None
        if current != text:
            print(f"{args.output} is stale. Run build.py.", file=sys.stderr)
            return 1
        print(f"{args.output} is current")
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(text.encode("utf-8"))
    count = sum(1 for line in text.splitlines() if line.startswith("line,"))
    print(f"Wrote {count} lines, {len(text.encode('utf-8'))} bytes to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
