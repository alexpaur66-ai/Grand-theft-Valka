"""IPR waste stands (CSV lon/lat) to game metres. Standard library only.

Usage: python3 -B waste_stands.py [--csv PATH] [--write]   (--write refreshes waste_stands.json)
Frame: unity/Tools/Smichov/data/projection.py (origin 14.403841 E, 50.072006 N, +X east, +Z north).
"""
import csv, json, math, sys
from pathlib import Path

HERE = Path(__file__).parent
ROUTE = HERE.parents[1] / "Smichov" / "data" / "route.csv"
CSV_IN = HERE / "waste_stands_in_box.csv"
OUT = HERE / "waste_stands.json"
ORIGIN_LON, ORIGIN_LAT = 14.403841, 50.072006
GRIT_CENTRE, GRIT_FADE = (-30.0, -8.0), 240.0  # StreetGrit centre and fade-out radius (PR 378)
PLAY_MARGIN = 150.0  # metres from the route line counted as the play area
A, F = 6378137.0, 1 / 298.257223563
E2 = F * (2 - F)


def _ecef(lon, lat):
    lam, phi = math.radians(lon), math.radians(lat)
    n = A / math.sqrt(1 - E2 * math.sin(phi) ** 2)
    return (n * math.cos(phi) * math.cos(lam), n * math.cos(phi) * math.sin(lam), n * (1 - E2) * math.sin(phi))


def xz(lon, lat):
    phi, lam = math.radians(ORIGIN_LAT), math.radians(ORIGIN_LON)
    dx, dy, dz = (a - b for a, b in zip(_ecef(lon, lat), _ecef(ORIGIN_LON, ORIGIN_LAT)))
    return (-math.sin(lam) * dx + math.cos(lam) * dy,
            -math.sin(phi) * (math.cos(lam) * dx + math.sin(lam) * dy) + math.cos(phi) * dz)


def route_points(path=ROUTE):
    with open(path, encoding="utf-8") as f:
        return [(float(r["x"]), float(r["z"])) for r in csv.DictReader(f)]


def dist_to_polyline(p, pts):
    best = 1e18
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        vx, vz = bx - ax, bz - az
        L = vx * vx + vz * vz
        t = 0 if L == 0 else max(0, min(1, ((p[0] - ax) * vx + (p[1] - az) * vz) / L))
        best = min(best, math.hypot(p[0] - ax - t * vx, p[1] - az - t * vz))
    return best


def convert(csv_path=CSV_IN, route=None):
    route = route or route_points()
    rows = []
    with open(csv_path, encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):  # source line number in the CSV
            x, z = xz(float(r["lon"]), float(r["lat"]))
            d = dist_to_polyline((x, z), route)
            rows.append({"id": f"csv-line-{i}", "name": r["stationname"], "access": r["pristup"],
                         "lon": float(r["lon"]), "lat": float(r["lat"]),
                         "x": round(x, 2), "z": round(z, 2),
                         "route_m": round(d, 1),
                         "grit_m": round(math.hypot(x - GRIT_CENTRE[0], z - GRIT_CENTRE[1]), 1),
                         "inside_play_area": d <= PLAY_MARGIN,
                         "grit_open_layer": r["pristup"] == "volně" and math.hypot(x - GRIT_CENTRE[0], z - GRIT_CENTRE[1]) <= GRIT_FADE})
    return rows


if __name__ == "__main__":
    rows = convert()
    if "--write" in sys.argv:
        OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ins = [r for r in rows if r["inside_play_area"]]
    print(len(rows), "stands;", len(ins), "within", PLAY_MARGIN, "m of the route;",
          sum(r["access"] == "volně" for r in ins), "open;", sum(r["grit_open_layer"] for r in rows), "in grit reach")
