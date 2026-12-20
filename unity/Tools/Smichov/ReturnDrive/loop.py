"""Build the public return loop and predict how three cars follow it (tasks 470-472).

The loop is: the shipped Na Bělidle carriageways eastbound to the old cut,
the 652 m legal return from #324 (Na Bělidle, Staropramenná, Vrázova,
Svornosti, Jindřicha Plachty, Nádražní), then the shipped Nádražní
carriageways northbound away from the join.

Outputs (beside this file):
  loop.json       path at 1 m stations, legs, turns, #324 surface rings, lidar profile
  predicted.json  kinematic bicycle prediction for GT, crossover and saloon at 30/60/144 Hz

This is the *predicted* movement: a plain kinematic model with each car's
wheelbase, steering lock and collision box. The compiled production
DriveModel replay is Check/Program.cs, run by run_checks.py.

    python3 -B unity/Tools/Smichov/ReturnDrive/loop.py [--check]
"""
import json
import math
import pathlib
import sys

import numpy as np
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import unary_union

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pinned  # noqa: E402

ROOT = pinned.ROOT
ROADS = ROOT / "unity/Tools/Smichov/data/roads.json"

# Shipped carriageways before and after the new street, in driving order.
# (feature id, reversed?) Na Bělidle 35184464767240 is stored east->west
# in roads.json although its one-way runs west->east, so it is reversed.
ENTRY = [(35184376719776, False), (35184464767240, True)]
EXIT = [(35184429492500, False), (35184931540323, False)]

# Car geometry used by the prediction. GT and crossover: DriveModel.cs
# (Axle 1.24, crossover half wheelbase 1.18584 from Checks/Driving), lock
# .637 rad bicycle angle at rest. Saloon: #280/#308 contract, 24 deg inner
# lock on a 2.42 m wheelbase and 1.36 m track, 2.15 m half-length.
SALOON_LOCK = math.atan(2.42 / (2.42 / math.tan(math.radians(24)) + .68))
CARS = {
    "gt": dict(wheelbase=2.48, half_width=.915, half_length=2.12, lock=None),
    "crossover": dict(wheelbase=2 * 1.18584, half_width=.915, half_length=2.12, lock=None),
    "saloon": dict(wheelbase=2.42, half_width=.915, half_length=2.15, lock=SALOON_LOCK),
}
RATES = (30, 60, 144)


def width(f):
    # Same rule as Smichov/surfaces.py width().
    if f["detail"] in ("primary", "secondary", "trunk", "trunk_link"):
        return 3.52 if f["oneway"] else 4.12
    if f["detail"] in ("tertiary", "unclassified"):
        return 3.20 if f["oneway"] else 3.64
    if f["detail"] == "residential":
        return 2.90 if f["oneway"] else 3.15
    if f["detail"] == "living_street":
        return 2.76
    return 2.12


def resample(points, step=1.0):
    line = LineString(points)
    n = max(2, int(round(line.length / step)) + 1)
    return [tuple(line.interpolate(i * line.length / (n - 1)).coords[0]) for i in range(n)]


def build():
    roads = {f["id"]: f for f in json.loads(ROADS.read_text(encoding="utf-8"))["features"]}
    proto = json.loads(pinned.read(f"{pinned.ROUTE_DIR}/prototype.geojson"))
    study = json.loads(pinned.read(f"{pinned.ROUTE_DIR}/study.json"))
    route = study["routes"][0]
    legs = json.loads(route["legs"]) if isinstance(route["legs"], str) else route["legs"]
    kinds = {}
    centre = None
    for feat in proto["features"]:
        kind = feat["properties"]["kind"]
        if kind == "centreline":
            centre = [tuple(p) for p in feat["geometry"]["coordinates"]]
        else:
            kinds[kind] = shape(feat["geometry"])

    pieces, names, shipped = [], [], []
    for fid, rev in ENTRY:
        xz = roads[fid]["xz"][::-1] if rev else roads[fid]["xz"]
        pieces.append(xz)
        names.append(("entry", roads[fid]["name"], LineString(xz).length))
        shipped.append(LineString(xz).buffer(width(roads[fid]), cap_style="flat"))
    pieces.append(centre)
    for leg in legs:
        names.append(("new", leg["name"], leg["length_m"]))
    for fid, rev in EXIT:
        xz = roads[fid]["xz"]
        pieces.append(xz)
        names.append(("exit", roads[fid]["name"], LineString(xz).length))
        shipped.append(LineString(xz).buffer(width(roads[fid]), cap_style="flat"))
    raw = []
    for piece in pieces:
        for p in piece:
            if not raw or math.dist(raw[-1], p) > .5:
                raw.append(tuple(p))
    path = resample(raw)
    line = LineString(path)
    # Station of the two joins.
    cut, join = centre[0], centre[-1]
    s_cut = line.project(Point(cut))
    s_join = line.project(Point(join))
    # Legs as station ranges.
    leg_rows, s = [], 0.0
    entry_len = s_cut
    for part, name, length in names:
        if part == "entry":
            continue
    entry_names = [n for n in names if n[0] == "entry"]
    s = 0.0
    for part, name, length in entry_names:
        end = min(s + length, s_cut) if name == entry_names[-1][1] else s + length
        leg_rows.append(dict(part=part, name=name, s0=round(s, 2), s1=round(end, 2)))
        s = end
    s = s_cut
    new_total = sum(n[2] for n in names if n[0] == "new")
    scale = (s_join - s_cut) / new_total
    for part, name, length in names:
        if part != "new":
            continue
        leg_rows.append(dict(part=part, name=name, s0=round(s, 2), s1=round(s + length * scale, 2)))
        s += length * scale
    s = s_join
    for part, name, length in names:
        if part != "exit":
            continue
        leg_rows.append(dict(part=part, name=name, s0=round(s, 2), s1=round(min(s + length, line.length), 2)))
        s += length
    # Turns: heading change over +-8 m above 30 degrees, merged.
    arr = np.array(path)
    heading = np.degrees(np.arctan2(np.gradient(arr[:, 0]), np.gradient(arr[:, 1])))
    turns, i = [], 0
    while i < len(path):
        a, b = max(0, i - 8), min(len(path) - 1, i + 8)
        d = (heading[b] - heading[a] + 180) % 360 - 180
        if abs(d) >= 30:
            j = i
            while j < len(path) - 1:
                a2, b2 = max(0, j + 1 - 8), min(len(path) - 1, j + 1 + 8)
                d2 = (heading[b2] - heading[a2] + 180) % 360 - 180
                if abs(d2) < 30 or np.sign(d2) != np.sign(d):
                    break
                j += 1
            mid = (i + j) // 2
            a, b = max(0, mid - 12), min(len(path) - 1, mid + 12)
            total = (heading[b] - heading[a] + 180) % 360 - 180
            turns.append(dict(s=float(mid), side="left" if total < 0 else "right",
                              angle_deg=round(float(total), 1), xz=[round(path[mid][0], 2), round(path[mid][1], 2)],
                              street=next((r["name"] for r in leg_rows if r["s0"] <= mid <= r["s1"]), "")))
            i = j + 9
        else:
            i += 1
    profile = []
    for row in pinned.read(f"{pinned.ROUTE_DIR}/profile.csv").decode().splitlines():
        if row.startswith("#") or row.startswith("route"):
            continue
        r, st, x, z, h = row.split(",")
        if r == "1":
            profile.append([float(st), float(x), float(z), float(h)])
    rings = {}
    for kind, geom in kinds.items():
        polys = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
        rings[kind] = [[[round(x, 3), round(z, 3)] for x, z in p.exterior.coords] for p in polys]
        holes = [[[round(x, 3), round(z, 3)] for x, z in r.coords] for p in polys for r in p.interiors]
        if holes:
            rings[kind + "_holes"] = holes
    return dict(
        pinned=dict(route_pr=pinned.ROUTE_PR, route_sha=pinned.ROUTE_SHA,
                    saloon_pr=pinned.SALOON_PR, saloon_sha=pinned.SALOON_SHA),
        frame="game metres, +X east, +Z north; heights are DMR 5G Bpv metres in profile",
        length=round(line.length, 2), s_cut=round(s_cut, 2), s_join=round(s_join, 2),
        cut=list(cut), join=list(join), legs=leg_rows, turns=turns,
        path=[[round(x, 3), round(z, 3)] for x, z in path],
        rings=rings, profile=profile,
    ), unary_union([kinds["road"], kinds.get("stone", Polygon())] + shipped)


def wide_line(loop, swing=1.6):
    """Outside-inside-outside line through each 90 degree turn.

    Before a turn the aim moves `swing` metres to the outside, at the apex
    half of that to the inside, then back to the centre. 1.6 m keeps a
    0.915 m half-width car 0.38 m inside a 2.90 m residential half-width.
    """
    path = np.array(loop["path"], dtype=float)
    tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    right = np.stack([tang[:, 1], -tang[:, 0]], axis=1)
    offset = np.zeros(len(path))
    s = np.arange(len(path), dtype=float)
    for turn in loop["turns"]:
        side = 1.0 if turn["side"] == "right" else -1.0
        t = turn["s"]
        before = np.clip(1 - np.abs(s - (t - 9)) / 14, 0, 1)
        apex = np.clip(1 - np.abs(s - (t + 2)) / 6, 0, 1)
        offset += -side * swing * before ** .5 * (s < t) + side * .5 * swing * apex
    offset = np.convolve(offset, np.ones(5) / 5, mode="same")
    return [list(p) for p in path + right * offset[:, None]]


def predict(loop, allowed, car, hz, line_name="centre"):
    """Kinematic bicycle with pure pursuit and the HillRun speed law."""
    path = np.array(loop["path"] if line_name == "centre" else wide_line(loop))
    line = LineString(path)
    stations = np.arange(len(path), dtype=float)
    heading = np.arctan2(np.gradient(path[:, 0]), np.gradient(path[:, 1]))
    curv = np.abs(np.gradient(np.unwrap(heading)))
    corner_speed = np.maximum(2.6, np.sqrt(13.0 / np.maximum(curv * 8, 1e-3)))
    L = car["wheelbase"]
    dt = 1.0 / hz
    x, z = path[0]
    yaw = heading[2]
    v = 0.0
    rear_offset = L / 2
    boundary = allowed.boundary
    worst = dict(margin=9.0, s=0.0)
    max_delta = 0.0
    min_inner_radius = 1e9
    t, end = 0.0, line.length - 6
    turn_margins = {}
    while t < 240:
        s = line.project(Point(x, z))
        if s >= end:
            break
        rx, rz = x - rear_offset * math.sin(yaw), z - rear_offset * math.cos(yaw)
        look = 3.5 + .47 * v
        tx, tz = line.interpolate(min(line.project(Point(rx, rz)) + look + rear_offset, line.length)).coords[0]
        dx, dz = tx - rx, tz - rz
        right = (math.cos(yaw), -math.sin(yaw))
        lat = dx * right[0] + dz * right[1]
        dist2 = max(.01, dx * dx + dz * dz)
        delta = math.atan(2 * L * lat / dist2)
        lock = .637 / (1 + .0049 * v * v)
        if car["lock"] is not None:
            lock = min(lock, car["lock"])
        delta = max(-lock, min(lock, delta))
        max_delta = max(max_delta, abs(delta))
        i = int(min(len(path) - 1, s))
        ahead = corner_speed[i:min(len(path), i + 55)]
        target = min(8.0, float(np.min(np.sqrt(ahead ** 2 + 5.2 * np.maximum(0, np.arange(len(ahead)) - 6)))))
        acc = max(-6.0, min(2.5, 2.5 * (target - v)))
        v = max(0.0, v + acc * dt)
        yaw += v / L * math.tan(delta) * dt
        x += v * math.sin(yaw) * dt
        z += v * math.cos(yaw) * dt
        if abs(delta) > 1e-4:
            min_inner_radius = min(min_inner_radius, L / math.tan(abs(delta)) - .68)
        # Footprint corners about the mid-axle centre.
        fx, fz = math.sin(yaw), math.cos(yaw)
        rx_, rz_ = math.cos(yaw), -math.sin(yaw)
        margin = 9.0
        for a in (-1, 1):
            for b in (-1, 1):
                cx = x + a * car["half_length"] * fx + b * car["half_width"] * rx_
                cz = z + a * car["half_length"] * fz + b * car["half_width"] * rz_
                p = Point(cx, cz)
                d = boundary.distance(p)
                margin = min(margin, d if allowed.contains(p) else -d)
        # The first 10 m start on the shipped stub end (flat buffer cap).
        if s > 10 and margin < worst["margin"]:
            worst = dict(margin=round(margin, 3), s=round(s, 1), xz=[round(float(x), 2), round(float(z), 2)])
        for turn in loop["turns"]:
            if turn["s"] > 10 and abs(s - turn["s"]) < 15:
                key = f'{turn["side"]} {turn["street"]} s{round(turn["s"])}'
                turn_margins[key] = min(turn_margins.get(key, 9.0), round(margin, 3))
        t += dt
    s_end = line.project(Point(x, z))
    return dict(line=line_name, hz=hz, completed=bool(s_end >= end), seconds=round(t, 2),
                worst=worst, turn_margins=turn_margins,
                max_bicycle_deg=round(math.degrees(max_delta), 2))


def main(argv):
    loop, allowed = build()
    loop["wide"] = [[round(float(x), 3), round(float(z), 3)] for x, z in wide_line(loop)]
    predicted = {}
    for name, car in CARS.items():
        predicted[name] = [predict(loop, allowed, car, hz, ln) for ln in ("centre", "wide") for hz in RATES]
    out = {"loop.json": loop, "predicted.json": dict(
        model="kinematic bicycle, pure pursuit (look-ahead 3.5 + .47 v from the rear axle), HillRun corner speeds capped at 8 m/s",
        allowed="#324 road + stone polygons, plus shipped entry/exit carriageways buffered by the surfaces.py width rule",
        saloon_bicycle_lock_deg=round(math.degrees(SALOON_LOCK), 3),
        cars={k: {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in CARS.items()},
        runs=predicted)}
    stale = []
    for name, data in out.items():
        text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
        target = HERE / name
        if "--check" in argv:
            if not target.exists() or target.read_text(encoding="utf-8") != text:
                stale.append(name)
        else:
            target.write_text(text, encoding="utf-8")
    if stale:
        print("stale:", ", ".join(stale))
        return 1
    for name, runs in predicted.items():
        for r in runs:
            print(name, r["line"], r["hz"], "completed" if r["completed"] else "STOPPED", r["seconds"], "s, worst", r["worst"], r["turn_margins"], r["max_bicycle_deg"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
