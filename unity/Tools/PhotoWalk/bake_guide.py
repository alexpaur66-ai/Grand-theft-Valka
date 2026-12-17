"""Extract the eight foot destinations from the offline visibility survey."""

import argparse
import csv
import io
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "Assets/PragueDrive/Resources/Smichov/PhotoStops.csv"
# Each number owns a bit in the local album. Preserve it when retuning an eye.
STOPS = {
    "andel-golden-corner": (0, "Anděl glass"),
    "andel-shopfronts-dusk": (1, "Anděl shops"),
    "domovy-letters-dusk": (2, "Domovy entrance"),
    "domovy-court-wing": (3, "Domovy court"),
    "knizeci-red-canopies": (4, "Na Knížecí roofs"),
    "knizeci-bay-lights-night": (5, "Na Knížecí lights"),
    "konvarce-vysehrad": (6, "Vyšehrad spires"),
    "konvarce-pankrac-dusk": (7, "Pankrác skyline"),
}

def extract():
    with (HERE / "views.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != len(STOPS) or {r["id"] for r in rows} != STOPS.keys():
        raise ValueError("Match the eight views with the album entries")
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow("index,title,light,x,y,z,tx,ty,tz,radius,focal,tolerance".split(","))
    for row in rows:
        index, name = STOPS[row["id"]]
        if float(row["position_radius_m"]) < .5:
            raise ValueError(f"{name} needs room to compose on foot")
        w.writerow([index, name, row["look"]] + [row[key] for key in (
            "eye_x", "eye_y", "eye_z", "target_x", "target_y", "target_z",
            "position_radius_m", "focal_mm", "angular_tolerance_deg")])
    return out.getvalue()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data = extract()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != data:
            raise SystemExit("Refresh the game locations with bake_guide.py")
    else:
        OUT.write_bytes(data.encode("utf-8"))
    print(f"{len(STOPS)} walking photo stops in {OUT.name}")
