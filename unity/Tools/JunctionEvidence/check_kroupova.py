"""Reconcile the Kroupova snapshots and the actual ground packs, offline.

Run with Python 3.10+ and its standard library. See Kroupova.md for scope.
OSM measurements © OpenStreetMap contributors, ODbL 1.0
https://www.openstreetmap.org/copyright
"""
import csv
import gzip
import json
import math
from pathlib import Path
import struct
import sys
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_evidence as evidence
import junction_geo as geo

RES = HERE.parents[1] / "Assets/PragueDrive/Resources"
PAVING = ("asphalt", "stone", "sidewalk", "grass", "gravel")
JUNCTION = "26782535"
FIRST, LAST = "26782506", "1997005010"
INSERTED = "14349476077"


class Measurement(NamedTuple):
    length: float
    to_junction: float
    turn: float
    covered: dict
    paved: list
    van_gap: float

    @property
    def off_asphalt(self):
        return self.length - self.covered["asphalt"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def point(row):
    return float(row["x"]), float(row["z"])


def traces():
    """Build both lines in game order, trimming them to the same pair of anchors."""
    snapshot, _, roads, route = evidence.load_inputs()
    radar = read_rows(evidence.MESH / "route-elevated.csv")
    runtime = read_rows(RES / "Smichov/Route.csv")
    for raw, elevated, game in zip(route, radar, runtime, strict=True):
        # Runtime Y uses a separate terrain fit. Only the horizontal alignment is shared.
        projected = geo.xz(float(raw["longitude"]), float(raw["latitude"]))
        require(math.dist(projected, point(raw)) < .001 and
                point(raw) == point(elevated) == point(game) and
                float(raw["s_m"]) == float(elevated["s_m"]) == float(game["s"]),
                f"Route station mismatch at {raw['osm_node_id']}")
    by_id = {r["osm_node_id"]: r for r in route}
    order = list(by_id)
    game_ids = order[order.index(FIRST):order.index(LAST) + 1]
    incoming = snapshot["ways"]["591282879"]["nodes"]
    outgoing = snapshot["ways"]["27112775"]["nodes"][::-1]  # game traversal order
    require(incoming[-1] == outgoing[0] == JUNCTION, "Review the Pod Děvínem join")
    ids = incoming[incoming.index(FIRST):-1] + outgoing[:outgoing.index(LAST) + 1]
    require(game_ids == [FIRST, JUNCTION, "1997004989", "638320958", LAST] and
            ids == game_ids[:2] + [INSERTED] + game_ids[2:], "Review the local node sequence")
    old = {n: point(by_id[n]) for n in game_ids}
    new = {n: evidence.node_xz(snapshot, n) for n in ids}
    # Keep the two common anchors fixed to remove their six-decimal rounding difference.
    for n in (FIRST, LAST):
        require(math.dist(old[n], new[n]) < .07, f"Anchor {n} moved")
        new[n] = old[n]
    moved = {r["osm_ref"].split("/")[1]: float(r["size"].split()[0])
             for r in read_rows(HERE / "mesh-disagreements.csv")
             if r["kind"] == "route_node_moved" and r["site"] == "kroupova"}
    for n in game_ids[1:-1]:
        require(abs(math.dist(old[n], new[n]) - moved[n]) <= .005, f"Displacement mismatch at {n}")
    lane = []
    active = False
    for row in read_rows(RES / "Traffic/Lanes.csv"):
        if row["x"].startswith("@"):
            active = row["x"] == "@Kroupova"
        elif active:
            lane.append(point(row))
    require(len(lane) >= 2, "Missing Kroupova lane")
    return old, new, float(by_id[FIRST]["s_m"]), lane, roads


def rendered(stream):
    """PD01 meshes in bake order. Keep the original float32 XYZ bytes."""
    magic, size = struct.unpack("<4sI", stream.read(8))
    require(magic == b"PD01", "Expected PD01 Street.bytes")
    for batch in json.loads(stream.read(size))["batches"]:
        nv, ni = batch["nv"], batch["ni"]
        positions = stream.read(nv * 12)
        stream.read(nv * (12 + 8 * batch["hasUV"] + 4 * batch["hasColor"]))
        indices = stream.read(ni * 4)
        name = batch["name"].split()[0]
        if name in PAVING or batch["name"].startswith("hill footway "):
            xyz = [p for p, in struct.iter_unpack("12s", positions)]
            yield batch["name"], batch["texture"], b"".join(xyz[i] for i, in struct.iter_unpack("<I", indices))


def matches_paving(expected, data, visible):
    """Check the exact index order of each material partition and every XYZ bit."""
    label, texture, xyz = next(visible, ("", "", b""))
    if not label.startswith(expected + " ") and label != expected:
        return False
    if xyz == data:
        return True
    # The hill material splits two sidewalk batches after collision is written.
    # Its triangles come immediately after the original sector, in source order.
    if expected != "sidewalk" or texture != "Smichov/Mosaic" or len(xyz) >= len(data):
        return False
    other, finish, footway = next(visible, ("", "", b""))
    if (other != "hill footway " + label.removeprefix("sidewalk ") or
            finish != "Smichov/Footway" or len(footway) + len(xyz) != len(data)):
        return False
    i = j = 0
    for (face,) in struct.iter_unpack("36s", data):
        if face == xyz[i:i+36]:
            i += 36
        elif face == footway[j:j+36]:
            j += 36
        else:
            return False
    return i == len(xyz) and j == len(footway)


def ground():
    """Check every paving triangle, then keep just the neighbourhood for the plan."""
    local = {name: [] for name in PAVING}
    total = 0
    with gzip.open(RES / "Smichov/Ground.bytes") as collision, \
            gzip.open(RES / "Smichov/Street.bytes") as street:
        magic, groups, obstacle_count = struct.unpack("<4sII", collision.read(12))
        require(magic == b"PG01", "Expected PG01 Ground.bytes")
        visible = rendered(street)
        for group in range(groups):
            kind, count = struct.unpack("<BI", collision.read(5))
            data = collision.read(36 * count)
            require(kind < len(PAVING), f"Unknown ground kind {kind}")
            name = PAVING[kind]
            require(len(data) == 36 * count and matches_paving(name, data, visible),
                    f"Ground and street differ in group {group}")
            total += count
            # Retain a buffer around the two traces and the drawing. The cropped
            # mesh boundary must be farther from both traces than either curb.
            for x, _, z, u, _, v, w, _, h in struct.iter_unpack("<9f", data):
                if (max(x, u, w) >= -280 and min(x, u, w) <= -175 and
                        max(z, v, h) >= -1915 and min(z, v, h) <= -1830):
                    local[name].append(((x, z), (u, v), (w, h)))
        require(next(visible, None) is None and not street.read(1), "Unpaired street paving")
        require(len(collision.read()) == obstacle_count * 20, "Invalid ground trailer")
    return local, total


def boundary(faces):
    """Cancel the two opposite copies of each internal edge of a paving mesh."""
    edges = set()
    for triangle in faces:
        for i, b in enumerate(triangle):
            a = triangle[i-1]
            if (b, a) in edges:
                edges.remove((b, a))
            else:
                edges.add((a, b))
    return edges


def side(a, b, point):
    """Signed double area of triangle a, b, point in the XZ plane."""
    return (b[0]-a[0]) * (point[1]-a[1]) - (b[1]-a[1]) * (point[0]-a[0])


def clip(a, b, triangle):
    """Parameter interval of segment a→b inside a triangle, either winding."""
    lo, hi = 0., 1.
    area = side(*triangle)
    if not area:
        return None
    sign = 1 if area > 0 else -1
    for i, end in enumerate(triangle):
        start = triangle[i-1]
        p, q = sign * side(start, end, a), sign * side(start, end, b)
        if p < 0 and q < 0:
            return None
        if p < 0:
            lo = max(lo, p / (p-q))
        if q < 0:
            hi = min(hi, p / (p-q))
    if hi > lo:
        return lo, hi


def spans(line, triangles):
    """Union intervals within a material. Shared triangle edges count once."""
    hits = []
    offset = 0.
    for a, b in zip(line, line[1:]):
        length = math.dist(a, b)
        for face in triangles:
            pair = clip(a, b, face)
            if pair:
                hits.append((offset + length * pair[0], offset + length * pair[1]))
        offset += length
    merged = []
    for a, b in sorted(hits):
        if merged and a <= merged[-1][1] + 1e-7:
            a, last = merged.pop()
            b = max(b, last)
        merged.append((a, b))
    return merged


def separation(line, edges):
    """Minimum distance from a polyline to line segments, including crossings."""
    best = math.inf
    for a, b in zip(line, line[1:]):
        for c, d in edges:
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                return 0.
            best = min(best, geo.point_segment(a, c, d), geo.point_segment(b, c, d),
                       geo.point_segment(c, a, b), geo.point_segment(d, a, b))
    return best


def direction(a, b):
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360


def measure(line, materials, lane):
    length = sum(map(math.dist, line, line[1:]))
    junction = math.dist(line[0], line[1])
    turn = (direction(line[1], line[2]) - direction(line[0], line[1]) + 180) % 360 - 180
    portions = {name: spans(line, triangles) for name, triangles in materials.items()}
    covered = {name: sum(b-a for a, b in pieces) for name, pieces in portions.items()}
    position = 0.
    for start, end in sorted(s for pieces in portions.values() for s in pieces):
        require(abs(start - position) < .0001, "Surface gap or overlap along the trace")
        position = end
    require(abs(position-length) < .0001, "Missing end of trace")
    gap = separation(line, list(zip(lane, lane[1:])))
    return Measurement(length, junction, turn, covered, portions["asphalt"], gap)


def main():
    old, new, start, lane, roads = traces()
    materials, total = ground()
    print(f"Renderer and contact surfaces agree on {total:,} triangles.")
    for node in list(old)[1:-1]:
        print(f"Node {node} moved {math.dist(old[node], new[node]):.2f} m")
    for name in ("Pod Děvínem", "Kroupova"):
        distance = min(geo.point_line(new[JUNCTION], r["xz"]) for r in roads
                       if r["name"] == name and not r["tunnel"])
        print(f"New junction to {name} input line {distance:.3f} m")
    edges = boundary(materials["asphalt"])
    clearance = separation(list(old.values()), edges)
    inset = min(geo.point_segment(new[JUNCTION], a, b) for a, b in edges)
    print(f"Game line to asphalt edge {clearance:.3f} m. New junction to edge {inset:.3f} m.")
    for label, path in (("Game", old), ("December OSM", new)):
        length, junction, turn, covered, paved, gap = measure(list(path.values()), materials, lane)
        print(f"{label}  {length:.3f} m  junction s={start+junction:.3f} m  initial turn {turn:+.2f}°")
        print(f"  Van path separation {gap:.3f} m  off asphalt {length-covered['asphalt']:.3f} m")
        print("  " + "  ".join(f"{k} {v:.3f} m" for k, v in covered.items() if v))
        for (_, a), (b, _) in zip(paved, paved[1:]):
            print(f"  Asphalt gap {a-junction:.3f} to {b-junction:.3f} m past the junction")
        if label == "Game":
            require(abs(covered["asphalt"] - length) < .0001, "Game line leaves asphalt")
        else:
            require(len(paved) == 2 and paved[0][0] == 0 and paved[0][1] > junction and
                    abs(paved[-1][-1] - length) < .0001, "Review the current asphalt gap")
    print("© OpenStreetMap contributors · https://www.openstreetmap.org/copyright · ODbL 1.0")


if __name__ == "__main__":
    main()
