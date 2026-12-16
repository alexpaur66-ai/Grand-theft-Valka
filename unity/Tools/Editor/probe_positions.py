"""Keep the project's eight reflection origins aligned with the baked drive."""
import argparse
import bisect
import csv
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RESOURCES = HERE.parents[1] / "Assets/PragueDrive/Resources"
TARGETS = (40, 168, 361, 760, 1410, 2148, 2506, 3000)


def centres():
    with (RESOURCES / "Smichov/Route.csv").open(encoding="utf-8-sig") as f:
        route = [tuple(float(row[k]) for k in ("s", "x", "y", "z")) for row in csv.DictReader(f)]
    distances = [row[0] for row in route]
    if not all(math.isfinite(v) for row in route for v in row) or any(
            a >= b for a, b in zip(distances, distances[1:])):
        raise ValueError("Invalid district route")
    for station in TARGETS:
        i = bisect.bisect_left(distances, station)
        if i == 0 or i == len(route):
            raise ValueError(f"No route at {station} m")
        a, b = route[i-1:i+1]
        t = (station - a[0]) / (b[0] - a[0])
        x, y, z = (start + t * (end - start) for start, end in zip(a[1:], b[1:]))
        yield x, y + 1.55, z


def rewrite(path, kind, suffix, points):
    text = path.read_text(encoding="utf-8")
    head, start, rest = text.partition("places")
    body, end, tail = rest.partition("};")
    pattern = re.compile(kind + r"\([-0-9.f, ]+\)")
    if not start or not end or len(pattern.findall(body)) != len(points):
        raise ValueError(f"Check the reflection array in {path.name}")
    source = iter(points)
    def replace(_):
        coords = ", ".join(f"{v:.3f}{suffix}" for v in next(source))
        return f"{kind}({coords})"
    return head + start + pattern.sub(replace, body) + end + tail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Update both arrays before recapturing the atlas")
    args = parser.parse_args()
    points = list(centres())
    files = [(HERE / "ReflectionCapture.cs", "Vector3", "f"),
             (RESOURCES / "Shaders/PragueSurface.shader", "float3", "")]
    updates = [(p, rewrite(p, kind, suffix, points)) for p, kind, suffix in files]
    for path, text in updates:
        if text != path.read_text(encoding="utf-8"):
            if not args.write:
                raise SystemExit(f"{path.name} needs updated origins. Run with --write and rebuild Reflections.jpg.")
            path.write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(points)} reflection origins aligned at 1.55 m above the district route")


if __name__ == "__main__":
    main()
