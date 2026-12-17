#!/usr/bin/env python3
"""Measured fit checks for the garden-flat vent (tasks 383-385).

Rebuilds the Hill room from ../shell.py and ../dressing.py (no light bake),
then sweeps the sash and cord through their travel against it, checks reach
from the standing area, the #257 window box, the #229 print and the
furniture plan, and writes report.json. Reads installed data only.

    python3 -B unity/Tools/Flats/GardenListening/checks.py [--write]
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vent as v  # noqa: E402
from layout import HILL, RES, Room  # noqa: E402
from shell import walls  # noqa: E402
from dressing import furnish  # noqa: E402

sys.path.insert(0, str(HERE.parent / "GardenWindow"))
import window_box as wb  # noqa: E402

WALKER_HALF = .28          # WalkContacts.Half, the walker's square half-size
SHOULDER = 1.43            # assumed standing shoulder height (design value)
ARM = .70                  # assumed comfortable reach from the shoulder


def room_samples(lo, hi, n=10):
    """Points on every room triangle that touches the box lo..hi, with its material."""
    room = Room(HILL)
    walls(room)
    furnish(room)
    p, _, idx, _, colors = room.geometry()
    tri = p[idx]
    tlo, thi = tri.min(1), tri.max(1)
    keep = np.all((thi > lo) & (tlo < hi), axis=1)
    tri, mats = tri[keep], colors[idx[keep, 0], 3]
    a, b = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
    a, b = a.ravel(), b.ravel()
    ok = a + b <= 1
    a, b = a[ok], b[ok]
    pts = (tri[:, None, 0] * (1-a-b)[None, :, None] + tri[:, None, 1] * a[None, :, None]
           + tri[:, None, 2] * b[None, :, None])
    return pts.reshape(-1, 3), np.repeat(mats, len(a)), room


def box_distance(points, lo, hi):
    d = np.maximum(np.maximum(lo - points, points - hi), 0)
    return np.linalg.norm(d, axis=1)


def sash_clearance(pts, mats, step=.5):
    """Minimum distance of room samples to the sash box at each angle."""
    lo = np.array((v.SASH_X[0], v.SASH_Y[0], v.SASH_Z[0]))
    hi = np.array((v.SASH_X[1], v.SASH_Y[1], v.SASH_Z[1] + .006))     # bead and catch
    pivot = np.array((0, v.HINGE[0], v.HINGE[1]))
    rows = []
    for deg in np.arange(0, v.OPEN_DEG + 1e-6, step):
        r = v.sash_rotation(deg)
        local = (pts - pivot) @ r + pivot          # room points into the sash frame
        d = box_distance(local, lo, hi)
        k = int(d.argmin())
        rows.append((float(deg), float(d[k]), int(mats[k])))
    return rows


def part_clearance(m, part, pts, fraction):
    p = v.posed(np.asarray(m.vertices, float), part, fraction)
    lo, hi = p.min(0), p.max(0)
    return float(box_distance(pts, lo, hi).min())


def standing_reach():
    plan = [r for r in csv.reader((RES / "HillPlan.csv").read_text(encoding="utf-8").splitlines()) if r[0] == "block"]
    radiator = next(r for r in plan if r[1] == "radiator")
    front = float(radiator[3]) + float(radiator[5]) / 2
    z_min = front + WALKER_HALF
    grip = {f: np.array((v.CORD_X, v.TOGGLE_Y + .04 - v.TRAVEL * f, v.CORD_Z)) for f in (0, 1)}
    best = {}
    for f, g in grip.items():
        shoulder = np.array((v.CORD_X, SHOULDER, z_min))
        best[f] = float(np.linalg.norm(g - shoulder))
    return dict(radiator_front_z=round(front, 3), nearest_stand_z=round(z_min, 3),
                horizontal_to_cord_m=round(z_min - v.CORD_Z, 3),
                shoulder_to_grip_closed_m=round(best[0], 3), shoulder_to_grip_open_m=round(best[1], 3),
                assumed_shoulder_m=SHOULDER, assumed_reach_m=ARM)


def run():
    lo, hi = np.array((v.U - 1.3, .4, -.15)), np.array((v.U + 1.3, 3.13, 1.2))
    pts, mats, room = room_samples(lo, hi)
    names = __import__("layout").SWATCHES
    sweep = sash_clearance(pts, mats)
    worst = min(sweep, key=lambda r: r[1])
    fabric = pts[mats == names.index("fabric")]
    sash = dict(v.parts())["vent"]
    curtain = min(part_clearance(sash, "vent", fabric, f) for f in np.linspace(0, 1, 23))
    cord = dict(v.parts())["cord"]
    cord_room = {f"fraction_{f}": round(part_clearance(cord, "cord", pts, f), 4) for f in (0, 1)}
    # Window box (#257) and print (#229) are far from the interior parts.
    every = np.concatenate([v.posed(np.asarray(m.vertices), part, f)
                            for part, m in v.parts() for f in (0, 1)])
    box_gap = min(float(box_distance(every, np.array(a), np.array(b)).min()) for _, a, b in wb.solid_boxes())
    uses = {r[1]: (float(r[2]), float(r[3])) for r in csv.reader((RES / "HillPlan.csv").read_text(encoding="utf-8").splitlines()) if r[0] == "use"}
    to_use = {k: round(float(np.hypot(x - v.USE[0], z - v.USE[1])), 3) for k, (x, z) in uses.items()}
    open_top = v.posed([(v.SASH_X[0], v.SASH_Y[1], v.SASH_Z[1])], "vent", 1)[0]
    _, dist = v.encode(room=None)
    tris = {part: len(m.triangles) for part, m in v.parts()}
    return dict(
        opening=dict(light_x=[round(x, 4) for x in v.LIGHT_X], light_y=[round(y, 4) for y in v.LIGHT_Y],
                     sash_x=[round(x, 4) for x in v.SASH_X], sash_y=[round(y, 4) for y in v.SASH_Y],
                     sash_z=list(v.SASH_Z), hinge_yz=[round(h, 4) for h in v.HINGE], open_deg=v.OPEN_DEG,
                     top_inward_m=round(float(open_top[2] - v.SASH_Z[1]), 4), cord_travel_m=v.TRAVEL),
        sash_sweep_min_clearance_m=round(worst[1], 4), sash_sweep_worst_deg=worst[0],
        sash_sweep_worst_material=names[worst[2]],
        sash_sweep_every_5deg=[(d, round(c, 4), names[m]) for d, c, m in sweep if d % 5 == 0],
        sash_to_curtain_min_m=round(curtain, 4),
        cord_box_to_room_m=cord_room,
        interior_parts_to_window_box_m=round(box_gap, 4),
        use_point_local=list(v.USE), distance_to_other_use_points_m=to_use,
        reach=standing_reach(), triangles=tris, light_borrow_max_m={k: round(x, 3) for k, x in dist.items()})


def write_pose_samples(path=HERE / "check" / "pose_samples.csv"):
    """Sash corners and cord ends in district metres, closed and fully open, for the C# check."""
    (x0, x1), (y0, y1), (z0, z1) = v.SASH_X, v.SASH_Y, v.SASH_Z
    corners = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    rows = ["part,x0,y0,z0,x1,y1,z1"]
    for part, pts in (("vent", corners), ("cord", [(v.CORD_X, v.TOGGLE_Y, v.CORD_Z), (v.CORD_X, v.CORD_TOP, v.CORD_Z)])):
        closed, opened = v.to_world(v.posed(pts, part, 0)), v.to_world(v.posed(pts, part, 1))
        rows += [",".join([part] + [f"{c:.5f}" for c in (*a, *b)]) for a, b in zip(closed, opened)]
    path.write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--write", action="store_true", help="write report.json")
    a = cli.parse_args()
    report = run()
    text = json.dumps(report, indent=1, ensure_ascii=False)
    print(text)
    if a.write:
        (HERE / "report.json").write_text(text + "\n")
        write_pose_samples()
