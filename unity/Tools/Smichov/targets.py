"""List hill-side building candidates in drive order. Requires Shapely 2.2."""
import csv
import json
from pathlib import Path

from shapely import LineString, Polygon
from shapely.ops import nearest_points
from data.projection import xz, ORIGIN_LON, ORIGIN_LAT

DATA = Path(__file__).parent / "data"
OUTPUT = DATA.parents[1] / "Survey" / "targets.csv"


def lonlat(x, z):
    lon, lat = ORIGIN_LON, ORIGIN_LAT
    for _ in range(3):
        e, n = xz(lon, lat)
        lon += (x - e) / 71590
        lat += (z - n) / 111230
    return round(lon, 6), round(lat, 6)


def targets():
    with (DATA / "route.csv").open(encoding="utf-8") as source:
        drive = LineString([(float(p["x"]), float(p["z"])) for p in csv.DictReader(source)])
    for house in json.loads((DATA / "buildings.json").read_text(encoding="utf-8")):
        ring = house["outline"]
        shape = Polygon(zip(ring[::2], ring[1::2]))
        road, wall = nearest_points(drive, shape)
        s, gap = drive.project(road), wall.distance(road)
        if s < 2068 or gap > 30:
            continue
        a, b = drive.interpolate(max(0, s - 1)), drive.interpolate(s + 1)
        lateral = (b.y - a.y) * (wall.x - road.x) - (b.x - a.x) * (wall.y - road.y)
        zone = "A" if s < 2427 else "B" if s < 2644 else "C"
        yield (zone, round(s, 1), "right" if lateral > 0 else "left", round(gap, 1),
               house["id"], house["kind"], house["height"] or "", *lonlat(wall.x, wall.y))


if __name__ == "__main__":
    with OUTPUT.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow("zone s_m side gap_m id kind tile_height_m longitude latitude".split())
        writer.writerows(sorted(targets()))
