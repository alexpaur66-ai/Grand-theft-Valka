"""Suggest driver-eye reference views for the top 20 roof-coverage targets.

Reads the repository's roof-coverage targets, mapped footprints and trees,
and Unity's route and baked road surface. Standard library only. Writes
views.csv and shared.csv, or compares with them when run with --check.

Coordinates are metres, +X east, +Y up, +Z north. Yaw is a compass bearing in
degrees, clockwise from north (+Z), the same convention as Unity's yaw about +Y
and the route's heading_deg column.

The suggestions are geometry only. They do not claim that any real building
matches its footprint, and they ignore terrain, walls, fences and vegetation
that the repository does not map.

Map data © OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright).
Road heights use the game's terrain fit to ČÚZK, 2026, CC BY 4.0. See README.md.
"""
import csv
import gzip
import io
import json
import math
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
RESOURCES = TOOLS.parent / "Assets" / "PragueDrive" / "Resources" / "Smichov"
COVERAGE = TOOLS / "RoofCoverage" / "coverage.csv"
BUILDINGS = TOOLS / "Smichov" / "data" / "buildings.json"
FURNITURE = TOOLS / "Smichov" / "data" / "furniture.json"
ROUTE = RESOURCES / "Route.csv"
GROUND = RESOURCES / "Ground.bytes"
VIEWS = HERE / "views.csv"
SHARED = HERE / "shared.csv"

# GtCabin.Eye relative to the body origin. The parked car sits on the drive
# line, with no lane offset, pitch, roll or suspension movement.
EYE_LEFT_M = 0.361
EYE_UP_M = 1.085
EYE_BACK_M = 0.090
# The seat camera uses a 68° vertical field of view (CabinLook.FieldOfView).
# CabinLook keeps the outer horizontal ray ahead of the side of the car.
SEAT_VFOV = 68.0
ASPECT = 16 / 9
SEAT_HFOV = math.degrees(2 * math.atan(ASPECT * math.tan(math.radians(SEAT_VFOV / 2))))
LOOK_LIMIT = min(40.0, 90.0 - SEAT_HFOV / 2)

SEARCH_M = 80.0      # stations searched either side of the closest station
STEP_M = 2.0         # station spacing
SAMPLE_M = 0.5       # spacing of sight samples along facing walls
FILL_DEG = 45.0      # a facade filling at least this angle counts as well framed
MARGIN_DEG = 8.0     # added to the visible span when suggesting a FOV
MIN_FOV, MAX_FOV = 30.0, SEAT_HFOV
TREE_M = 2.5         # assumed crown radius for a mapped tree near a sight line
MIN_VISIBLE = 0.5    # minimum visible wall fraction when preferring a seat view or sharing
TOP = 20

VIEW_COLUMNS = ["rank", "target_id", "way_id", "station_m", "eye_x", "eye_y", "eye_z",
                "yaw_deg", "relative_yaw_deg", "look_reachable", "hfov_deg", "vfov_deg",
                "distance_m", "span_deg", "visible_fraction", "confidence", "warnings"]
SHARED_COLUMNS = ["station_m", "eye_x", "eye_y", "eye_z", "yaw_deg", "relative_yaw_deg", "look_reachable", "hfov_deg",
                  "target_a", "rank_a", "visible_a", "target_b", "rank_b", "visible_b"]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def bearing(dx, dz):
    """Compass bearing of a direction in the X-Z plane, 0..360, clockwise from north."""
    return math.degrees(math.atan2(dx, dz)) % 360


def signed(angle):
    return (angle + 180) % 360 - 180


class RoadSurface:
    """Interpolate asphalt and cobble triangles from Unity's ground pack."""

    CELL_M = 10

    def __init__(self, path):
        self.cells = {}
        with gzip.open(path, "rb") as stream:
            magic, groups, _ = struct.unpack("<4sII", stream.read(12))
            if magic != b"PG01":
                raise ValueError(f"Expected PG01 ground in {path}")
            for _ in range(groups):
                kind, count = struct.unpack("<BI", stream.read(5))
                data = stream.read(count * 36)
                if kind not in (0, 1):
                    continue
                for x, y, z, bx, by, bz, cx, cy, cz in struct.iter_unpack("<9f", data):
                    ux, uy, uz = bx - x, by - y, bz - z
                    vx, vy, vz = cx - x, cy - y, cz - z
                    area = ux * vz - uz * vx
                    if abs(area) < 1e-8:
                        continue
                    triangle = (x, y, z, ux, uy, uz, vx, vy, vz, area)
                    for ix in range(self.cell(min(x, bx, cx)), self.cell(max(x, bx, cx)) + 1):
                        for iz in range(self.cell(min(z, bz, cz)), self.cell(max(z, bz, cz)) + 1):
                            self.cells.setdefault((ix, iz), []).append(triangle)

    def cell(self, coordinate):
        return math.floor(coordinate / self.CELL_M)

    def height(self, x, z):
        for ax, ay, az, ux, uy, uz, vx, vy, vz, area in self.cells.get((self.cell(x), self.cell(z)), ()):
            dx, dz = x - ax, z - az
            u, v = (dx * vz - dz * vx) / area, (dz * ux - dx * uz) / area
            # Match DistrictGround's edge tolerance for seams in the baked mesh.
            if min(1 - u - v, u, v) >= -.00002:
                return ay + u * uy + v * vy
        return None


class Route:
    def __init__(self, rows, road_height):
        self.pts = [(float(r["x"]), float(r["y"]), float(r["z"])) for r in rows]
        self.s = [float(r["s"]) for r in rows]
        self.road_height = road_height

    @property
    def length(self):
        return self.s[-1]

    def pose(self, station):
        """(x, y, z, heading) on the line at a station, clamped to its ends."""
        station = min(max(station, 0.0), self.length)
        for i in range(1, len(self.pts)):
            if self.s[i] >= station:
                break
        a, b = self.pts[i - 1], self.pts[i]
        span = self.s[i] - self.s[i - 1]
        t = 0.0 if span == 0 else (station - self.s[i - 1]) / span
        x, y, z = (a[k] + t * (b[k] - a[k]) for k in range(3))
        return x, y, z, bearing(b[0] - a[0], b[2] - a[2])

    def eye(self, station):
        x, _, z, heading = self.pose(station)
        h = math.radians(heading)
        # Left of a heading (sin h, cos h) in X-Z is (-cos h, sin h).
        x -= EYE_LEFT_M * math.cos(h) + EYE_BACK_M * math.sin(h)
        z += EYE_LEFT_M * math.sin(h) - EYE_BACK_M * math.cos(h)
        y = self.road_height(x, z)
        return (None if y is None else (x, y + EYE_UP_M, z)), heading


def ring(flat):
    return [(flat[i], flat[i + 1]) for i in range(0, len(flat), 2)]


def bbox(points):
    xs, zs = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(zs), max(xs), max(zs)


def crosses(p, q, a, b):
    """Proper intersection of segments p-q and a-b (shared endpoints do not count)."""
    def orient(u, v, w):
        return (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
    d1, d2 = orient(a, b, p), orient(a, b, q)
    d3, d4 = orient(p, q, a), orient(p, q, b)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4


def point_segment(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dz * dz
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / length2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dz))


def facing_samples(outline, eye):
    """Points every SAMPLE_M along walls whose outward side faces the eye.

    Exterior rings run counterclockwise in X-Z (SURROUNDINGS.md), so the
    outward normal of edge a->b is (dz, -dx).
    """
    samples = []
    for a, b in zip(outline, outline[1:] + outline[:1]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dz)
        if length == 0:
            continue
        mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if dz * (eye[0] - mx) - dx * (eye[1] - mz) <= 0:
            continue
        n = max(1, round(length / SAMPLE_M))
        # Keep samples a hair inside each wall's ends so corners do not graze neighbours.
        samples += [(a[0] + dx * (k + .5) / n, a[1] + dz * (k + .5) / n) for k in range(n)]
    return samples


class Scene:
    def __init__(self, buildings, trees):
        self.outlines = {b["id"]: ring(b["outline"]) for b in buildings if b["kind"] == "building"}
        self.boxes = {k: bbox(v) for k, v in self.outlines.items()}
        self.trees = trees

    def occluders(self, eye, target_id, box):
        lo_x, lo_z = min(eye[0], box[0]), min(eye[1], box[1])
        hi_x, hi_z = max(eye[0], box[2]), max(eye[1], box[3])
        out = []
        for key, (ax, az, bx, bz) in self.boxes.items():
            if key == target_id or bx < lo_x or ax > hi_x or bz < lo_z or az > hi_z:
                continue
            o = self.outlines[key]
            out.append((key, list(zip(o, o[1:] + o[:1]))))
        return out

    def look(self, eye, target_id):
        """Visible wall samples of a target from a ground-plan eye position."""
        outline = self.outlines[target_id]
        samples = facing_samples(outline, eye)
        if not samples:
            return [], 0, set()
        blockers = self.occluders(eye, target_id, self.boxes[target_id])
        # A concave footprint can hide its own walls behind another wing.
        blockers.append((target_id, list(zip(outline, outline[1:] + outline[:1]))))
        visible, by = [], set()
        for p in samples:
            # Stop the sight line 1 cm short of the wall so the sampled edge never counts.
            dx, dz = eye[0] - p[0], eye[1] - p[1]
            n = math.hypot(dx, dz) or 1.0
            q = (p[0] + .01 * dx / n, p[1] + .01 * dz / n)
            hit = None
            for key, edges in blockers:
                if any(crosses(eye, q, a, b) for a, b in edges):
                    hit = key
                    break
            if hit is None:
                visible.append(p)
            else:
                by.add(hit)
        return visible, len(samples), by

    def trees_near(self, eye, points):
        if not points:
            return 0
        centre = (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
        return sum(point_segment(t, eye, centre) < TREE_M and math.dist(t, eye) > TREE_M
                   for t in self.trees)


def angular_extent(eye, points):
    """(centre bearing, span) of points seen from eye, using the largest empty gap."""
    angles = sorted(bearing(x - eye[0], z - eye[1]) for x, z in points)
    gaps = [(b - a, b) for a, b in zip(angles, angles[1:])] + [(angles[0] + 360 - angles[-1], angles[0])]
    gap, start = max(gaps)
    span = 360 - gap
    return (start + span / 2) % 360, span


def evaluate(scene, route, target_id, station):
    eye3, heading = route.eye(station)
    if eye3 is None:
        return None
    eye = (eye3[0], eye3[2])
    visible, total, blockers = scene.look(eye, target_id)
    if not visible:
        return None
    centre, span = angular_extent(eye, visible)
    fraction = len(visible) / total
    relative = signed(centre - heading)
    reachable = abs(relative) <= LOOK_LIMIT
    fill = min(span, FILL_DEG) / FILL_DEG
    fit = 1.0 if span + MARGIN_DEG <= MAX_FOV else MAX_FOV / (span + MARGIN_DEG)
    score = fraction * fill * fit
    return {
        "station": station, "eye": eye3, "heading": heading, "yaw": centre, "relative": relative,
        "reachable": reachable, "span": span, "fraction": fraction, "score": score,
        "blockers": blockers, "distance": min(math.dist(eye, p) for p in visible), "visible": visible,
    }


def best_view(scene, route, target_id, closest):
    best = None
    k0 = math.ceil((closest - SEARCH_M) / STEP_M)
    k1 = math.floor((closest + SEARCH_M) / STEP_M)
    for k in range(k0, k1 + 1):
        station = round(k * STEP_M, 3)
        if not 0 <= station <= route.length:
            continue
        view = evaluate(scene, route, target_id, station)
        if view is None:
            continue
        framed = (
            view["reachable"] and view["fraction"] >= MIN_VISIBLE
            and view["span"] + MARGIN_DEG <= MAX_FOV
        )
        key = (framed, round(view["score"], 9), -abs(station - closest), -station)
        if best is None or key > best[0]:
            best = (key, view)
    return best[1] if best else None


def confidence(view, warnings):
    if view["fraction"] >= .8 and not warnings:
        return "high"
    if view["fraction"] >= .5:
        return "medium"
    return "low"


def shared_views(scene, route, targets, chosen):
    """For each pair of shortlisted targets, the best station framing both.

    Both must show at least MIN_VISIBLE of their facing walls, and together
    they must fit inside the seat view's horizontal field with the margin.
    """
    cache = {}

    def at(tid, station):
        if (tid, station) not in cache:
            cache[tid, station] = evaluate(scene, route, tid, station)
        return cache[tid, station]

    near = {t["target_id"]: float(t["s_m"]) for t in targets if t["target_id"] in chosen}
    ids = sorted(near, key=lambda k: int(chosen[k][0]))
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            lo = max(near[a], near[b]) - SEARCH_M
            hi = min(near[a], near[b]) + SEARCH_M
            best = None
            for k in range(math.ceil(lo / STEP_M), math.floor(hi / STEP_M) + 1):
                station = round(k * STEP_M, 3)
                if not 0 <= station <= route.length:
                    continue
                va, vb = at(a, station), at(b, station)
                if not va or not vb or min(va["fraction"], vb["fraction"]) < MIN_VISIBLE:
                    continue
                eye = (va["eye"][0], va["eye"][2])
                yaw, span = angular_extent(eye, va["visible"] + vb["visible"])
                if span + MARGIN_DEG > MAX_FOV:
                    continue
                relative = signed(yaw - va["heading"])
                reachable = abs(relative) <= LOOK_LIMIT
                score = min(va["score"], vb["score"])
                key = (reachable, round(score, 9), -station)
                if best is None or key > best[0]:
                    best = (key, station, va, vb, yaw, span, relative, reachable)
            if best is None:
                continue
            _, station, va, vb, yaw, span, relative, reachable = best
            ex, ey, ez = va["eye"]
            out.append({
                "station_m": f"{station:.1f}", "eye_x": f"{ex:.2f}", "eye_y": f"{ey:.2f}",
                "eye_z": f"{ez:.2f}", "yaw_deg": f"{yaw:.1f}",
                "relative_yaw_deg": f"{relative:.1f}",
                "look_reachable": "yes" if reachable else "no",
                "hfov_deg": f"{max(span + MARGIN_DEG, MIN_FOV):.1f}",
                "target_a": a, "rank_a": chosen[a][0], "visible_a": f"{va['fraction']:.2f}",
                "target_b": b, "rank_b": chosen[b][0], "visible_b": f"{vb['fraction']:.2f}",
            })
    return out


def build():
    targets = [r for r in read_csv(COVERAGE) if r["rank"]]
    targets.sort(key=lambda r: int(r["rank"]))
    targets = targets[:TOP]
    buildings = json.loads(BUILDINGS.read_text(encoding="utf-8"))
    trees = [(f["x"], f["z"]) for f in json.loads(FURNITURE.read_text(encoding="utf-8")) if f["kind"] == "tree"]
    scene = Scene(buildings, trees)
    route = Route(read_csv(ROUTE), RoadSurface(GROUND).height)

    rows, chosen = [], {}
    for t in targets:
        tid = t["target_id"]
        view = best_view(scene, route, tid, float(t["s_m"])) if tid in scene.outlines else None
        if view is None:
            rows.append({"rank": t["rank"], "target_id": tid, "way_id": t["way_id"],
                         "confidence": "none", "warnings": "no facing wall visible from the paved drive line"})
            continue
        chosen[tid] = (t["rank"], view)
        warnings = []
        if view["fraction"] < 1:
            others = len(view["blockers"] - {tid})
            parts = ([f"{others} other mapped building(s)"] if others else []) + \
                (["the target's own wings"] if tid in view["blockers"] else [])
            warnings.append(f"{' and '.join(parts)} hide {1 - view['fraction']:.0%} of the facing walls")
        trees_close = scene.trees_near((view["eye"][0], view["eye"][2]), view["visible"])
        if trees_close:
            warnings.append(f"{trees_close} mapped tree(s) within {TREE_M} m of the central sight line")
        if not view["reachable"]:
            warnings.append(f"outside the seat view's ±{LOOK_LIMIT:.1f}° look range")
        hfov = min(max(view["span"] + MARGIN_DEG, MIN_FOV), MAX_FOV)
        if view["span"] + MARGIN_DEG > MAX_FOV:
            warnings.append("wider than the seat view; take two frames")
        view["hfov"] = hfov
        ex, ey, ez = view["eye"]
        rows.append({
            "rank": t["rank"], "target_id": tid, "way_id": t["way_id"], "station_m": f"{view['station']:.1f}",
            "eye_x": f"{ex:.2f}", "eye_y": f"{ey:.2f}", "eye_z": f"{ez:.2f}",
            "yaw_deg": f"{view['yaw']:.1f}", "relative_yaw_deg": f"{view['relative']:.1f}",
            "look_reachable": "yes" if view["reachable"] else "no",
            "hfov_deg": f"{hfov:.1f}", "vfov_deg": f"{2 * math.degrees(math.atan(math.tan(math.radians(hfov / 2)) / ASPECT)):.1f}",
            "distance_m": f"{view['distance']:.1f}", "span_deg": f"{view['span']:.1f}",
            "visible_fraction": f"{view['fraction']:.2f}", "confidence": confidence(view, warnings),
            "warnings": "; ".join(warnings),
        })

    shared = shared_views(scene, route, targets, chosen)
    shared.sort(key=lambda r: (int(r["rank_a"]), int(r["rank_b"])))
    return rows, shared


def render(rows, columns):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, "") for c in columns})
    return out.getvalue()


def main(argv):
    rows, shared = build()
    outputs = {VIEWS: render(rows, VIEW_COLUMNS), SHARED: render(shared, SHARED_COLUMNS)}
    if "--check" in argv:
        stale = [p.name for p, text in outputs.items()
                 if not p.exists() or p.read_text(encoding="utf-8") != text]
        if stale:
            print("stale: " + ", ".join(stale) + "; rerun views.py")
            return 1
        print(f"{len(rows)} views and {len(shared)} shared angles are current")
        return 0
    for path, text in outputs.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {len(rows)} views and {len(shared)} shared angles")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
