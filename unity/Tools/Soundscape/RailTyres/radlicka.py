"""Publish the mapped parallel Radlická alignment used by the steel bake."""
import argparse
import csv
from pathlib import Path
import sys
from shapely import LineString

SMICHOV = Path(__file__).resolve().parents[2] / "Smichov"
sys.path.insert(0, str(SMICHOV))
from markings import tram_lines
from geometry import RES

START = (-205.29, -41.13)
END = (35.945, -869.18)
TRANSIT = RES.parent / "Transit"


def resource():
    # These joined vertices bracket the section that stays parallel to the
    # outward service. The source way continues past END toward the depot.
    sections = []
    for line in tram_lines():
        points = list(line.coords)
        if START not in points or END not in points:
            continue
        a, b = points.index(START), points.index(END)
        sections.append(points[a:b + 1] if a < b else points[b:a + 1][::-1])
    if len(sections) != 1:
        raise ValueError("Expected one painted Radlická line between the surveyed endpoints")
    section = LineString(sections[0])
    # Leave two running edges between the main centreline and this one.
    # The return detector shares sound slots, so avoid even overlapping the
    # two detector corridors (6 m each).
    for name, minimum in (("Track.csv", 1.435), ("ReturnTrack.csv", 12)):
        with (TRANSIT / name).open(encoding="utf-8", newline="") as file:
            service = LineString([(float(row["x"]), float(row["z"])) for row in csv.DictReader(file)])
        if section.distance(service) < minimum:
            raise ValueError(f"Radlická contact coverage overlaps {name}")
    return "x,z\n" + "".join(f"{x:.4f},{z:.4f}\n" for x, z in sections[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the saved centreline")
    options = parser.parse_args()
    path = TRANSIT / "RadlickaOpposite.csv"
    text = resource()
    if options.check:
        if path.read_text(encoding="utf-8") != text:
            raise SystemExit("Radlická contact line differs from the mapped steel")
    else:
        path.write_text(text, encoding="utf-8", newline="\n")
    print(path.name, text.count("\n") - 1, "vertices")


if __name__ == "__main__":
    main()
