#!/usr/bin/env python3
"""Placement, reach and input-ownership checks for the bedside lamp.

Reads the committed ``Resources/Flats/CityPlan.csv`` (walker walls and
furniture footprints) and the lamp anchors in ``lamp.py``. The walker is a
0.28 m half-width square (``WalkContacts.cs``); its turn against the local
frame is not modelled, so positions are tested with an inscribed disc
(0.28 m, best case) and a circumscribed disc (0.396 m, worst case).
Interactions use ``FlatPlan.Near``: 1.43 m in plan from the action point.

    python3 -B unity/Tools/Flats/CityLamp/checks.py --write
"""
import argparse
import json
from math import cos, radians, sin, hypot
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import lamp  # noqa: E402
from layout import CITY, RES  # noqa: E402

REACH = 1.43
BODY = {"inscribed": .28, "circumscribed": .28 * 2 ** .5}


def plan(path=RES / "CityPlan.csv"):
    blocks, uses = [], {}
    for row in path.read_text().splitlines():
        f = row.split(",")
        if f[0] == "block":
            blocks.append((f[1], *map(float, f[2:7])))
        elif f[0] == "use":
            uses[f[1]] = (float(f[2]), float(f[3]))
    return blocks, uses


def box_distance(px, pz, block):
    """Distance in plan from points to a turned footprint (0 inside)."""
    _, x, z, w, d, turn = block
    c, s = cos(radians(turn)), sin(radians(turn))
    dx, dz = px - x, pz - z
    u = dx * c - dz * s
    v = dx * s + dz * c
    qu = np.maximum(np.abs(u) - w / 2, 0)
    qv = np.maximum(np.abs(v) - d / 2, 0)
    return np.hypot(qu, qv)


def standable(blocks, body, step=.02):
    xs = np.arange(CITY.left, CITY.right, step)
    zs = np.arange(.25, CITY.back, step)
    gx, gz = np.meshgrid(xs, zs)
    gx, gz = gx.ravel(), gz.ravel()
    clear = np.ones(len(gx), bool)
    for b in blocks:
        clear &= box_distance(gx, gz, b) >= body
    return gx[clear], gz[clear]


def owner(px, pz, uses, extra):
    """Nearest-wins among actions in reach, as in CityLamp.Owns."""
    names = list(uses) + list(extra)
    pts = {**uses, **extra}
    d = np.stack([np.hypot(px - pts[k][0], pz - pts[k][1]) for k in names])
    d = np.where(d <= REACH, d, np.inf)
    pick = d.argmin(0)
    return np.where(np.isfinite(d.min(0)), np.array(names, object)[pick], None)


def run():
    blocks, uses = plan()
    out = {"action_point": [round(v, 3) for v in lamp.ACTION]}
    ax, az = lamp.ACTION
    for label, body in BODY.items():
        gx, gz = standable(blocks, body)
        dist = np.hypot(gx - ax, gz - az)
        # CityLamp.Owns also needs the walker on the bedroom side of the
        # partition, so nobody switches it through the wall from the sofa.
        bedroom = gz > lamp.PARTITION
        reach = (dist <= REACH) & bedroom
        own_before = owner(gx, gz, uses, {})
        own_after = owner(gx, gz, uses, {"bedlamp": lamp.ACTION})
        row = {}
        own_after = np.where((own_after == "bedlamp") & ~bedroom, owner(gx, gz, uses, {}), own_after)
        row["living_room_m2_within_1_43_m_blocked"] = round(float(((dist <= REACH) & ~bedroom).sum()) * .0004, 2)
        cell = .02 * .02
        row.update({"standable_m2": round(len(gx) * cell, 2),
               "in_reach_m2": round(float(reach.sum()) * cell, 2),
               "lamp_owns_m2": round(float((own_after == "bedlamp").sum()) * cell, 2),
               "closest_stand_to_switch_m": round(float(dist[bedroom].min()), 3)})
        for k in uses:
            before = float((own_before == k).sum()) * cell
            after = float((own_after == k).sum()) * cell
            row[f"{k}_m2_before_after"] = [round(before, 2), round(after, 2)]
        # Hand reach to the switch face from the nearest standing point:
        # shoulder estimated 1.40 m up (not measured), switch centre 0.90 m.
        i = int(np.where(bedroom, dist, np.inf).argmin())
        row["closest_stand"] = [round(float(gx[i]), 2), round(float(gz[i]), 2)]
        row["shoulder_to_switch_m"] = round(hypot(float(dist[i]), 1.40 - lamp.SWITCH_C[1]), 3)
        out[label] = row
    # Furniture and wall clearances of the fixtures (local metres).
    headboard_top = .674 + .734 / 2
    sx, sy, sz = lamp.SHADE_C
    out["switch_plate_to_partition_end_m"] = round(-1.165 - (lamp.SWITCH_C[0] + lamp.SWITCH_PLATE[0] / 2), 3)
    out["switch_height_m"] = lamp.SWITCH_C[1]
    out["shade_bottom_above_headboard_m"] = round(sy - headboard_top, 3)
    out["shade_bottom_above_floor_m"] = sy
    out["shade_top_below_ceiling_m"] = round(CITY.height - (sy + lamp.SHADE_H), 3)
    out["shade_projection_from_wall_m"] = round(lamp.BACK - sz + lamp.SHADE_R[0], 3)
    # Seated reader: head as a 0.10 m sphere over the right pillow centre,
    # 0.25 m in front of the headboard, crown 0.85 m above the mattress top
    # (an estimate for a sitting adult, not a measurement).
    head = np.array([-2.28, .453 + .106 + .85 - .10, lamp.BACK - .117 - .25])
    shade_axis = np.array([sx, sz])
    lateral = float(np.hypot(*(head[[0, 2]] - shade_axis))) - lamp.SHADE_R[0] - .10
    out["seated_head_estimate"] = {"head_centre": [round(float(v), 3) for v in head],
                                   "plan_gap_to_shade_rim_m": round(lateral, 3),
                                   "shade_bottom_minus_head_centre_m": round(sy - float(head[1]), 3)}
    m = lamp.build()
    out["triangles"] = len(m.triangles)
    out["vertices"] = len(m.vertices)
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--write", action="store_true")
    r = run()
    print(json.dumps(r, indent=1))
    if cli.parse_args().write:
        (HERE / "report.json").write_text(json.dumps(r, indent=1) + "\n")
