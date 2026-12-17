"""Candidate parked cars on the Na Konvářce climb (Astra tasks 272–274).

Reuses the Fleet planner primitives (paved triangles, exclusion zones and the
four-wheel suspension fit) without changing them, and adds the climb-specific
protections: the GT line, #209 porch doors, #218 photo views, the Pod Děvínem
garage and the OSM crossings, stops, steps and service mouths on the climb.

Writes candidates.csv (every pose tried, with the first failing check),
picks.csv (the chosen group, at most four) and report.json. Units are metres,
+X east, +Z north, yaw 0° north. Run from the repository root:

    python3 unity/Tools/MotorPool/HillParking/hill_parking.py [--check]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / "Fleet"))
import parking as P  # noqa: E402  (Fleet planner, read-only)
from street import fleet_groups  # noqa: E402

INPUTS = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
START, END = INPUTS["climb_m"]
GT = INPUTS["gt"]
STEP = 0.5
MAX_PICKS = 4


def gt_sweep(route, offsets=(-.3, 0, .3), step=.25):
    """GT footprints along the free-drive line, centred and 0.3 m to each side.

    The same line is driven up (outbound) and down (return); the footprint is
    symmetric, so one sweep covers both directions."""
    boxes = []
    for off in offsets:
        for s in np.arange(START - 10, END + 10, step):
            p = np.array(route.interpolate(s).coords[0])
            f = P.vector(route, s, 1.2)
            r = np.array([f[1], -f[0]])
            c = p + off * r
            yaw = math.degrees(math.atan2(*f))
            boxes.append(P.footprint(*c, GT["half_width"], GT["half_length"], yaw))
    return sh.STRtree(boxes), boxes


def door_swing(bay, side, length=.95, depth=.85, front=.25):
    """Open front door as a box beside the body (side -1 left, +1 right)."""
    m = bay.model
    w = m.envelope[0]
    pts = np.array([[side * w, front + .1], [side * (w + depth), front + .1 - length * .5],
                    [side * (w + depth), front + .1 - length], [side * w, front + .1 - length]])
    return sh.Polygon(pts @ bay.frame + bay.xz)


def ray_blocked(eye, target, bay, ground_y):
    """True if the eye→target sight line passes through the car body box."""
    m = bay.model
    a, b = np.array(eye, float), np.array(target, float)
    line = sh.LineString([a[[0, 2]], b[[0, 2]]])
    hit = line.intersection(bay.outline)
    if hit.is_empty:
        return False
    for q in np.asarray(hit.coords if hit.geom_type == "LineString" else
                        [c for g in hit.geoms for c in g.coords]):
        t = np.linalg.norm(q - a[[0, 2]]) / max(np.linalg.norm(b[[0, 2]] - a[[0, 2]]), 1e-9)
        if a[1] + t * (b[1] - a[1]) < ground_y + m.roof:
            return True
    return False


def bumper_gaps(bay):
    """Road height under each bumper corner relative to the fitted body plane.

    Positive values are clearance left below the 0.16 m lower-bumper line."""
    m = bay.model
    corners = np.array([[sx * m.half_width * .9, sz * m.half_length] for sz in (-1, 1) for sx in (-1, 1)])
    road = bay.road.height(corners @ bay.frame + bay.xz)
    local = np.c_[corners[:, 0], np.zeros(4), corners[:, 1]] @ bay.normal
    plane = bay.y + local[:, 1]
    return (plane + .16 - road).round(4).tolist()


def plan(check=False):
    route = sh.LineString(P.samples()[:, [1, 3]])
    layers = P.make_layers()
    asphalt = layers["asphalt"]
    sh.prepare(asphalt)
    ground = P.Asphalt(layers, route)
    roads = [r for r in P.layer("roads")["features"] if not (r["bridge"] or r["tunnel"])]
    forbidden = sh.STRtree(list(P.exclusion(roads, layers["road"])))

    # Re-searching installed bays must not exclude their own previous results.
    # Keep other obstacles even when one has exactly the same dimensions.
    original, _ = fleet_groups()
    fleet = [P.footprint(*row) for row in original]
    extra = []
    for item in INPUTS["protect"]:
        extra.append((item["why"], sh.Point(item["x"], item["z"]).buffer(item["radius"])))
    garage = sh.Point(*INPUTS["garage"]["door"]).buffer(INPUTS["garage"]["radius"])
    views = INPUTS["photo_views"]
    sweep_tree, sweep = gt_sweep(route)
    solids = [P.footprint(*row) for row in P.obstacles(fleet=False)] + fleet

    rows, kept = [], []
    reasons = Counter()
    for side in (1, -1):
        for s in np.arange(START + 3, END - 3, STEP):
            p = np.array(route.interpolate(s).coords[0])
            f = P.vector(route, s)
            r = np.array([f[1], -f[0]]) * side
            ray = sh.LineString([p, p + r * 5])
            cuts = [c for c in sh.get_parts(ray.intersection(asphalt))
                    if c.geom_type == "LineString" and c.length > 2.47]
            for mi in INPUTS["models"]:
                model = P.SHAPES[mi]
                rec = dict(station=round(float(s), 2), side="right" if side > 0 else "left", model=model.style)
                fail = None
                if not cuts:
                    fail = "asphalt"
                else:
                    edge = max(np.dot(np.array(q) - p, r) for c in cuts for q in c.coords)
                    if edge >= ray.length - .005:
                        fail = "junction"
                if fail is None:
                    v0, v1 = P.vector(route, s - 7), P.vector(route, s + 7)
                    if np.dot(v0, v1) < INPUTS["bend_dot"]:
                        fail = "bend"
                if fail is None:
                    # Both kerbs face uphill with the one-way traffic.
                    yaw = math.degrees(math.atan2(*f))
                    centre = p + (edge - model.envelope[0] - INPUTS["kerb_inset"]) * r
                    bay = P.Bay(centre, yaw, model, float(s), "Na Konvářce", ground)
                    area = bay.outline
                    rec.update(x=bay.box[0], z=bay.box[1], yaw=bay.box[-1])
                    line_gap = route.distance(area)
                    rec["line_gap"] = round(line_gap, 3)
                    rec["gt_room"] = round(line_gap - GT["half_width"], 3)
                    if not asphalt.contains(area.buffer(.04, quad_segs=1)):
                        fail = "kerb"
                    elif line_gap < INPUTS["line_gap_min"]:
                        fail = "gt_line"
                    elif len(forbidden.query(area, predicate="intersects")):
                        fail = "access"
                    elif any(area.intersects(g) for _, g in extra):
                        fail = next(w for w, g in extra if area.intersects(g))
                    elif area.intersects(garage):
                        fail = "garage"
                    elif any(area.distance(b) < .94 for b in fleet):
                        fail = "fleet_spacing"
                    elif not bay.suspend():
                        fail = "grade_or_travel"
                if fail is None:
                    m = bay.model
                    corners = np.array([[sx * m.track, sz * m.axle] for sz in (-1, 1) for sx in (-1, 1)])
                    y = ground.height(corners @ bay.frame + bay.xz)
                    side_grade, grade = np.mean(corners * y[:, None], axis=0) / np.array([m.track, m.axle]) ** 2
                    rec.update(grade=round(float(grade), 4), camber=round(float(side_grade), 4),
                               hub_travel_mm=round(max(abs(h - m.wheel) for h in bay.hubs.values()) * 1000, 1),
                               y=round(float(bay.y), 3))
                    gaps = bumper_gaps(bay)
                    rec["bumper_min"] = min(gaps)
                    traffic_door = door_swing(bay, -side)   # side facing the GT line
                    kerb_door = door_swing(bay, side)
                    rec["door_line_gap"] = round(route.distance(traffic_door), 3)
                    rec["kerb_door_clear"] = round(min(kerb_door.distance(g) for g in solids
                                                       if g.distance(kerb_door) < 5) if any(
                        g.distance(kerb_door) < 5 for g in solids) else 5.0, 3)
                    if min(gaps) < 0:
                        fail = "bumper"
                    elif not asphalt.contains(traffic_door):
                        fail = "door_traffic"
                    elif rec["kerb_door_clear"] < .05:
                        fail = "door_kerb"
                    else:
                        for v in views:
                            if ray_blocked(v["eye"], v["target"], bay, v["ground_y"]):
                                fail = "photo_view:" + v["id"]
                                break
                    if fail is None:
                        hits = sweep_tree.query(area, predicate="intersects")
                        if len(hits):
                            fail = "gt_sweep"
                        else:
                            rec["sweep_min"] = round(min(area.distance(sweep[i]) for i in
                                                         sweep_tree.query(area.buffer(3)) ), 3)
                rec["result"] = fail or "fits"
                reasons[rec["result"].split(":")[0]] += 1
                rows.append(rec)
                if fail is None:
                    kept.append((rec, bay))
    picks = choose(kept)
    return rows, picks, reasons


INSTALLED = (2211.17, 2225.67, 2346.17, 2363.67)   # left-kerb hatchbacks, README table


def choose(kept):
    """Largest GT room first. Picks stand at least 10 m apart along the climb so
    each fills a different gap, and opposite-side picks at least 15 m apart so the
    GT never threads between two parked cars. Only the hatchback body fits the
    6.2 m street, so variety comes from the Fleet hatch finishes."""
    chosen = []
    # The installed spaces are places the game refers to: they stay first while
    # they still fit, so a terrain refresh cannot reshuffle near-equal ties.
    def rank(t):
        return (t[0]["station"] not in INSTALLED, -t[0]["gt_room"], -t[0]["bumper_min"], t[0]["station"])
    for rec, bay in sorted(kept, key=rank):
        if len(chosen) == MAX_PICKS:
            break
        if any(abs(rec["station"] - r["station"]) < (10 if r["side"] == rec["side"] else 15) for r, _ in chosen):
            continue
        if any(bay.outline.distance(b.outline) < .94 for _, b in chosen):
            continue
        chosen.append((rec, bay))
    return sorted(chosen, key=lambda t: t[0]["station"])


FIELDS = ["station", "side", "model", "result", "x", "z", "yaw", "y", "line_gap", "gt_room", "grade", "camber",
          "hub_travel_mm", "bumper_min", "door_line_gap", "kerb_door_clear", "sweep_min"]


def write(rows, picks, reasons, out=HERE):
    def dump(path, recs):
        with open(path, "w", newline="", encoding="utf-8") as fp:
            w = csv.DictWriter(fp, FIELDS, lineterminator="\n")
            w.writeheader()
            for r in recs:
                w.writerow({k: r.get(k, "") for k in FIELDS})
    dump(out / "candidates.csv", rows)
    dump(out / "picks.csv", [r for r, _ in picks])
    report = dict(
        climb_m=[START, END], tried=len(rows), results=dict(sorted(reasons.items())),
        picks=[dict(station=r["station"], side=r["side"], model=r["model"],
                    fleet_box=b.box, gt_room=r["gt_room"]) for r, b in picks],
        fleet_rows_pg01=[b.box for _, b in picks],
    )
    (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if checked-in outputs differ")
    a = ap.parse_args()
    rows, picks, reasons = plan()
    if a.check:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            write(rows, picks, reasons, Path(tmp))
            for name in ("candidates.csv", "picks.csv", "report.json"):
                if (Path(tmp) / name).read_bytes() != (HERE / name).read_bytes():
                    sys.exit(f"{name} is out of date")
        print("HillParking outputs are current")
    else:
        rep = write(rows, picks, reasons)
        print(json.dumps(rep["results"]), len(rep["picks"]), "picks")
        for p in rep["picks"]:
            print(p)
