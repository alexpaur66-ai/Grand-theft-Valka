#!/usr/bin/env python3
"""Task 35: find the longest bare frontage on each side of Na Konvářce.

Plan-view survey of the committed district data. For every metre of the
drive line between two stations, a ray is cast on each side, square to the
road, between NEAR and FAR metres from the centre line. A sample is bare when
that ray meets no building footprint, garden wall or fence run, tree or shrub
collision, or street fixture. Parked cars are reported but do not count as
frontage. Consecutive bare samples form a gap.

Python 3 standard library only. Writes gaps.csv and samples.csv next to this
file; --check fails if either is stale.
"""
import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DATA = ROOT / "unity/Tools/Smichov/data"

NEAR, FAR, RAY_STEP = 3.5, 15.0, 0.5
SAMPLE_STEP = 1.0
MIN_GAP = 4.0                      # shorter bare runs are not reported
ROUTE_RANGE = (2068.0, 2427.0)     # stations from the brief
SOUTH_WAY = 35184408235286         # Na Konvářce south of the Pod Děvínem junction


def load_json(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)


def route_line(lo, hi):
    rows = list(csv.DictReader(open(DATA / "route-elevated.csv", encoding="utf-8")))
    pts = [(float(r["s_m"]), float(r["x"]), float(r["z"]), float(r["y"])) for r in rows]
    # keep one vertex either side of the range so interpolation covers the ends
    first = max(i for i, p in enumerate(pts) if p[0] <= lo)
    last = min(i for i, p in enumerate(pts) if p[0] >= hi)
    return pts[first:last + 1]


def way_line(way_id):
    for f in load_json("roads.json")["features"]:
        if f["id"] == way_id:
            xz = f["xz"]
            out, s = [], 0.0
            for i, (x, z) in enumerate(xz):
                if i:
                    s += math.hypot(x - xz[i - 1][0], z - xz[i - 1][1])
                out.append((s, x, z, None))
            return out
    raise SystemExit(f"way {way_id} not in roads.json")


def stations(line, lo, hi):
    """Yield (s, x, z, y, bearing_deg) every SAMPLE_STEP metres."""
    n = int(math.floor((hi - lo) / SAMPLE_STEP + 1e-9))
    for k in range(n + 1):
        s = lo + k * SAMPLE_STEP
        for a, b in zip(line, line[1:]):
            if a[0] <= s <= b[0] and b[0] > a[0]:
                t = (s - a[0]) / (b[0] - a[0])
                x = a[1] + t * (b[1] - a[1])
                z = a[2] + t * (b[2] - a[2])
                y = None if a[3] is None else a[3] + t * (b[3] - a[3])
                brg = math.degrees(math.atan2(b[1] - a[1], b[2] - a[2])) % 360
                yield s, x, z, y, brg
                break


def point_in_ring(px, pz, ring):
    inside = False
    n = len(ring) // 2
    j = n - 1
    for i in range(n):
        xi, zi = ring[2 * i], ring[2 * i + 1]
        xj, zj = ring[2 * j], ring[2 * j + 1]
        if (zi > pz) != (zj > pz) and px < (xj - xi) * (pz - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


class Polygon:
    def __init__(self, rec):
        self.id = str(rec["id"])
        self.kind = rec["kind"]
        self.outer = rec["outline"]
        self.holes = [h for h in (rec.get("holes") or []) if h]
        xs, zs = self.outer[0::2], self.outer[1::2]
        self.box = (min(xs), min(zs), max(xs), max(zs))

    def contains(self, x, z):
        b = self.box
        if not (b[0] <= x <= b[2] and b[1] <= z <= b[3]):
            return False
        return point_in_ring(x, z, self.outer) and not any(point_in_ring(x, z, h) for h in self.holes)


class Box:
    """Oriented rectangle: x, z, half width, half length along compass yaw."""

    def __init__(self, rec, kind):
        self.x, self.z, self.hw, self.hl, yaw = rec[:5]
        self.kind = kind
        r = math.radians(yaw)
        self.ax = (math.sin(r), math.cos(r))
        self.reach = math.hypot(self.hw, self.hl)

    def contains(self, x, z):
        dx, dz = x - self.x, z - self.z
        if abs(dx) > self.reach or abs(dz) > self.reach:
            return False
        along = dx * self.ax[0] + dz * self.ax[1]
        across = -dx * self.ax[1] + dz * self.ax[0]
        return abs(along) <= self.hl and abs(across) <= self.hw


def load_features(cx, cz, radius):
    def near_box(b):
        return abs(b[0] - cx) < radius and abs(b[1] - cz) < radius

    blocking = [Polygon(r) for r in load_json("buildings.json")]
    blocking = [p for p in blocking if p.box[2] > cx - radius and p.box[0] < cx + radius
                and p.box[3] > cz - radius and p.box[1] < cz + radius]
    for name, kind in (("garden-collisions.json", "garden"), ("foliage-collisions.json", "foliage"),
                       ("fixture-collisions.json", "fixture")):
        blocking += [Box(b, kind) for b in load_json(name) if near_box(b)]
    parked = [Box(b, "parked_car") for b in load_json("fleet-collisions.json") if near_box(b)]
    landuse = [Polygon(r) for r in load_json("landuse.json")]
    return blocking, parked, landuse


def survey(path, lo, hi, feats):
    blocking, parked, landuse = feats
    rows = []
    for s, x, z, y, brg in stations(path, lo, hi):
        r = math.radians(brg)
        left = (-math.cos(r), math.sin(r))      # left of the direction of travel
        for side, sign in (("left", 1), ("right", -1)):
            nx, nz = sign * left[0], sign * left[1]
            hit, hit_d, car = "", None, False
            d = NEAR
            while d <= FAR + 1e-9 and not hit:
                px, pz = x + nx * d, z + nz * d
                for f in blocking:
                    if f.contains(px, pz):
                        hit, hit_d = (f.kind if isinstance(f, Box) else "building"), d
                        break
                car = car or any(c.contains(px, pz) for c in parked)
                d += RAY_STEP
            mx, mz = x + nx * (NEAR + FAR) / 2, z + nz * (NEAR + FAR) / 2
            lu = sorted({p.kind for p in landuse if p.contains(mx, mz)})
            facing = (math.degrees(math.atan2(nx, nz)) % 360)
            rows.append(dict(s=s, side=side, x=x, z=z, y=y, facing=facing, hit=hit,
                             hit_d=hit_d, car=car, landuse="+".join(lu)))
    return rows


def gaps(rows, stretch):
    out = []
    for side in ("left", "right"):
        run = []
        for r in [r for r in rows if r["side"] == side] + [None]:
            if r is not None and not r["hit"]:
                run.append(r)
                continue
            if run and run[-1]["s"] - run[0]["s"] >= MIN_GAP:
                a, b = run[0], run[-1]
                mid = run[len(run) // 2]
                lus = sorted({x["landuse"] for x in run if x["landuse"]})
                grade = None
                if a["y"] is not None and b["s"] > a["s"]:
                    grade = 100 * (b["y"] - a["y"]) / (b["s"] - a["s"])
                out.append(dict(
                    stretch=stretch, side=side, facing_deg=round(mid["facing"]),
                    s_from=round(a["s"], 1), s_to=round(b["s"], 1),
                    length_m=round(b["s"] - a["s"] + SAMPLE_STEP, 1),
                    x_from=round(a["x"], 2), z_from=round(a["z"], 2),
                    x_to=round(b["x"], 2), z_to=round(b["z"], 2),
                    x_mid=round(mid["x"], 2), z_mid=round(mid["z"], 2),
                    grade_pct="" if grade is None else round(grade, 1),
                    parked_car_m=sum(1 for x in run if x["car"]),
                    landuse=";".join(lus) or "none mapped"))
            run = []
    out.sort(key=lambda g: (g["stretch"], g["side"], -g["length_m"], g["s_from"]))
    for side in ("left", "right"):
        for rank, g in enumerate([g for g in out if g["side"] == side], 1):
            g["rank"] = rank
    return out


def coverage(rows):
    out = []
    for side in ("left", "right"):
        rs = [r for r in rows if r["side"] == side]
        kinds = {}
        for r in rs:
            kinds[r["hit"] or "bare"] = kinds.get(r["hit"] or "bare", 0) + 1
        out.append((side, len(rs), kinds))
    return out


def build():
    route = route_line(*ROUTE_RANGE)
    south = way_line(SOUTH_WAY)
    xs = [p[1] for p in route + south]
    zs = [p[2] for p in route + south]
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    radius = max(max(xs) - min(xs), max(zs) - min(zs)) / 2 + FAR + 20
    feats = load_features(cx, cz, radius)
    a = survey(route, *ROUTE_RANGE, feats)
    b = survey(south, 0.0, south[-1][0], feats)
    for r in b:
        r["stretch"] = "south"
    for r in a:
        r["stretch"] = "route"
    g = gaps(a, "route") + gaps(b, "south")
    fields = ["stretch", "side", "rank", "length_m", "s_from", "s_to", "facing_deg", "x_from", "z_from",
              "x_to", "z_to", "x_mid", "z_mid", "grade_pct", "parked_car_m", "landuse"]
    gbuf = io.StringIO()
    w = csv.DictWriter(gbuf, fields, lineterminator="\n")
    w.writeheader()
    w.writerows(g)
    sbuf = io.StringIO()
    w = csv.writer(sbuf, lineterminator="\n")
    w.writerow(["stretch", "s", "side", "x", "z", "hit", "hit_d", "parked_car", "landuse"])
    for r in a + b:
        w.writerow([r["stretch"], f"{r['s']:.1f}", r["side"], f"{r['x']:.2f}", f"{r['z']:.2f}",
                    r["hit"] or "bare", "" if r["hit_d"] is None else f"{r['hit_d']:.1f}",
                    int(r["car"]), r["landuse"]])
    return gbuf.getvalue(), sbuf.getvalue(), coverage(a), coverage(b)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if gaps.csv or samples.csv is stale")
    args = ap.parse_args(argv)
    gtxt, stxt, cov_a, cov_b = build()
    targets = {HERE / "gaps.csv": gtxt, HERE / "samples.csv": stxt}
    if args.check:
        stale = [p.name for p, t in targets.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        if stale:
            print("stale:", ", ".join(stale))
            return 1
        print("gaps.csv and samples.csv are current")
        return 0
    for p, t in targets.items():
        p.write_text(t, encoding="utf-8")
    for name, cov in (("route 2068-2427", cov_a), ("south continuation", cov_b)):
        for side, n, kinds in cov:
            print(name, side, n, "samples", dict(sorted(kinds.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
