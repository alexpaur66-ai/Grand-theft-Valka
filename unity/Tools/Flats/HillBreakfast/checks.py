#!/usr/bin/env python3
"""Measured fit checks and views for the garden-flat kettle (tasks 497-499).

Rebuilds the Hill room from ../shell.py and ../dressing.py (no light bake),
then checks the kettle, cup and full steam plume against it: seating on the
worktop, clearance to the jars, plant, wall cabinet and splashback, reach
from where a walker fits, distance to the other E points, and whether the
kettle can be seen from the door landing and from the counter. Writes
report.json, anchors.json (constants for the C# check) and, with --views,
views.jpg (offline flat-shaded renders, not Unity frames).

    python3 -B unity/Tools/Flats/HillBreakfast/checks.py [--write] [--views]
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kettle as k  # noqa: E402
from layout import HILL, RES, Room, SWATCHES  # noqa: E402
from shell import walls  # noqa: E402
from dressing import furnish  # noqa: E402

WALKER_HALF = .28          # WalkContacts.Half
SHOULDER = 1.43            # assumed standing shoulder height (as GardenListening)
ARM = .70                  # assumed comfortable reach from the shoulder
VIEWS = (                  # (label, eye x, eye y, eye z, look x, look y, look z)
    ("From the door landing", 0.0, 1.62, 1.35, -1.13, 1.02, 6.45),
    ("From the counter", -0.60, 1.60, 5.70, -1.13, 1.00, 6.45),
)


def room():
    r = Room(HILL)
    walls(r)
    furnish(r)
    return r


def triangles(r):
    p, _, idx, _, colors = r.geometry()
    return p[idx], colors[idx[:, 0]]


def samples(tri, n=8):
    a, b = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
    a, b = a.ravel(), b.ravel()
    ok = a + b <= 1
    a, b = a[ok], b[ok]
    pts = tri[:, None, 0] * (1-a-b)[None, :, None] + tri[:, None, 1] * a[None, :, None] + tri[:, None, 2] * b[None, :, None]
    return pts.reshape(-1, 3)


def box_distance(points, lo, hi):
    d = np.maximum(np.maximum(lo - points, points - hi), 0)
    return np.linalg.norm(d, axis=1)


def part_points():
    out = {}
    for part, m in k.parts():
        out[part] = np.asarray(m.vertices, float)
    return out


def fit(tri):
    parts = part_points()
    near = np.all((tri.max(1) > [-1.7, .8, 5.2]) & (tri.min(1) < [-.8, 2.3, 7.0]), axis=1)
    pts = samples(tri[near])
    # Exclude the worktop's own top face from "obstacles" for seating.
    # Everything above the worktop surface: the worktop itself and the
    # counter body under the base are what the kettle stands on.
    obstacles = pts[pts[:, 1] > k.COUNTER_TOP + 1e-4]
    report = {}
    for part in ("kettle", "cup", "steam"):
        p = parts[part]
        lo, hi = p.min(0), p.max(0)
        lo_in = lo + [0, .002 if part != "steam" else 0, 0]       # skip the base resting on the top
        d = box_distance(obstacles, lo_in, hi)
        i = int(d.argmin())
        report[part] = dict(box_lo=[round(x, 4) for x in lo], box_hi=[round(x, 4) for x in hi],
                            min_clearance_m=round(float(d[i]), 4),
                            nearest_room_point=[round(float(x), 3) for x in obstacles[i]])
    # Steam: distance from room points to each plume oval (centre distance
    # minus its largest radius, conservative), at full strength.
    gaps = [np.linalg.norm(obstacles - c, axis=1) - max(r) for c, r, _ in k.steam_points()]
    j = int(np.argmin([g.min() for g in gaps]))
    i = int(gaps[j].argmin())
    report["steam"]["oval_clearance_m"] = round(float(gaps[j][i]), 4)
    report["steam"]["oval_nearest_room_point"] = [round(float(x), 3) for x in obstacles[i]]
    base = parts["kettle"][:, 1].min()
    cup = parts["cup"][:, 1].min()
    report["kettle_base_above_worktop_m"] = round(float(base - k.COUNTER_TOP), 5)
    report["cup_above_worktop_m"] = round(float(cup - k.COUNTER_TOP), 5)
    on_top = lambda p: bool(np.all((p[:, 0] >= k.COUNTER_X[0]) & (p[:, 0] <= k.COUNTER_X[1])
                                   & (p[:, 2] >= k.COUNTER_Z[0]) & (p[:, 2] <= k.COUNTER_Z[1])))
    report["kettle_and_cup_within_worktop"] = on_top(parts["kettle"]) and on_top(parts["cup"])
    gap = float(np.min(np.linalg.norm(parts["cup"][:, None, [0, 2]] - parts["kettle"][None, ::7, [0, 2]], axis=2)))
    report["cup_to_kettle_plan_gap_m"] = round(gap, 4)
    return report


def plan_rows():
    return list(csv.reader((RES / "HillPlan.csv").read_text(encoding="utf-8").splitlines()))


def reach():
    rows = plan_rows()
    pantry = next(r for r in rows if r[0] == "block" and r[1] == "pantry")
    front = float(pantry[2]) + float(pantry[5]) / 2          # turned -90: depth runs along x
    stand = front + WALKER_HALF
    sw = np.array(k.SWITCH)
    shoulder = np.array((stand, SHOULDER, k.SWITCH[2]))
    uses = {r[1]: (float(r[2]), float(r[3])) for r in rows if r[0] == "use"}
    return dict(pantry_front_x=round(front, 4), nearest_stand_x=round(stand, 4),
                horizontal_to_switch_m=round(stand - k.SWITCH[0], 3),
                shoulder_to_switch_m=round(float(np.linalg.norm(sw - shoulder)), 3),
                assumed_shoulder_m=SHOULDER, assumed_reach_m=ARM,
                distance_to_other_use_points_m={key: round(float(np.hypot(x - k.USE[0], z - k.USE[1])), 3)
                                                for key, (x, z) in uses.items()})


def anchors(front):
    return dict(use=[round(x, 5) for x in k.USE], switch=[round(x, 5) for x in k.SWITCH],
                switch_hinge_yz=[round(x, 5) for x in k.SWITCH_HINGE],
                steam_root=[round(x, 5) for x in k.STEAM_ROOT], pantry_front_x=[round(front, 5)])


# ---------------------------------------------------------------- offline views
def render(tri, cols, eye, look, w=560, h=380, fov=62.0):
    """Painter-free z-buffer raster of flat-shaded triangles. Returns RGB and an id buffer."""
    eye, look = np.asarray(eye, float), np.asarray(look, float)
    f = look - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 1, 0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    v = tri - eye
    cam = np.stack((v @ r, v @ u, v @ f), axis=-1)
    keep = np.all(cam[:, :, 2] > .05, axis=1)
    cam, cols = cam[keep], cols[keep]
    fl = (h / 2) / np.tan(np.radians(fov) / 2)
    sx = w / 2 + fl * cam[:, :, 0] / cam[:, :, 2]
    sy = h / 2 - fl * cam[:, :, 1] / cam[:, :, 2]
    n = np.cross(cam[:, 1] - cam[:, 0], cam[:, 2] - cam[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    shade = .45 + .55 * np.abs(n[:, 2])
    img = np.full((h, w, 3), 30, np.float32)
    depth = np.full((h, w), np.inf, np.float32)
    ident = np.full((h, w), -1, np.int32)
    for t in range(len(cam)):
        xs, ys, zs = sx[t], sy[t], cam[t, :, 2]
        x0, x1 = max(int(np.floor(xs.min())), 0), min(int(np.ceil(xs.max())), w - 1)
        y0, y1 = max(int(np.floor(ys.min())), 0), min(int(np.ceil(ys.max())), h - 1)
        if x0 > x1 or y0 > y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(d) < 1e-12:
            continue
        a = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
        b = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
        c = 1 - a - b
        inside = (a >= 0) & (b >= 0) & (c >= 0)
        if not inside.any():
            continue
        z = 1 / (a / zs[0] + b / zs[1] + c / zs[2])
        sub = depth[y0:y1 + 1, x0:x1 + 1]
        win = inside & (z < sub)
        sub[win] = z[win]
        img[y0:y1 + 1, x0:x1 + 1][win] = cols[t, :3] * shade[t]
        ident[y0:y1 + 1, x0:x1 + 1][win] = cols[t, 3]
    return img, ident


def views(tri, cols, path):
    from PIL import Image, ImageDraw
    parts = dict(k.parts())
    extra_t, extra_c = [], []
    for code, part in enumerate(("kettle", "cup", "switch", "lit")):
        m = parts[part]
        p = np.asarray(m.vertices, float)[np.asarray(m.triangles)]
        c = np.array(m.colors, float)[np.asarray(m.triangles)[:, 0]]
        extra_t.append(p)
        extra_c.append(np.column_stack((c, np.full(len(c), 200 + code))))
    room_c = np.column_stack((cols[:, :3].astype(float), np.zeros(len(cols))))
    seen, frames = {}, []
    for steam in (False, True):
        t = [tri] + extra_t
        c = [room_c] + extra_c
        T, C = np.concatenate(t), np.concatenate(c)
        for label, *cam in VIEWS:
            img, ident = render(T, C, cam[:3], cam[3:])
            if steam:
                # Composite each plume oval with its own vertex alpha over the
                # opaque frame (the game draws them in the glass finish).
                m, alpha = k.steam_mesh()
                tri_s = np.asarray(m.vertices, float)[np.asarray(m.triangles)]
                a_s = np.asarray(alpha, float)[np.asarray(m.triangles)[:, 0]] / 255
                for level in np.unique(a_s):
                    sel = a_s == level
                    layer, lid = render(np.concatenate((T, tri_s[sel])), np.concatenate(
                        (C, np.column_stack((np.full((sel.sum(), 3), 240.), np.full(sel.sum(), 250))))), cam[:3], cam[3:])
                    mask = lid == 250
                    img[mask] = img[mask] * (1 - level) + layer[mask] * level
            if not steam:
                seen[label] = int(np.isin(ident, [200, 201]).sum())
            frames.append((f"{label}, {'steam at the boil' if steam else 'cold'}", img))
    w, h = frames[0][1].shape[1], frames[0][1].shape[0]
    sheet = Image.new("RGB", (2 * w, 2 * h + 40), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for i, (label, img) in enumerate(frames):
        x, y = (i % 2) * w, (i // 2) * (h + 20)
        sheet.paste(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), (x, y + 20))
        draw.text((x + 6, y + 4), label, fill=(235, 235, 235))
    sheet.save(path, quality=82)
    return seen


def run(do_views=False):
    r = room()
    tri, cols = triangles(r)
    report = fit(tri)
    report["reach"] = reach()
    _, dist = k.encode()
    report["triangles"] = {part: len(m.triangles) for part, m in k.parts()}
    report["light_borrow_max_m"] = {key: round(x, 3) for key, x in dist.items()}
    if do_views:
        report["kettle_and_cup_pixels_visible"] = views(tri, cols, HERE / "views.jpg")
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--write", action="store_true", help="write report.json and anchors.json")
    cli.add_argument("--views", action="store_true", help="render views.jpg (about a minute)")
    a = cli.parse_args()
    rep = run(a.views)
    text = json.dumps(rep, indent=1, ensure_ascii=False)
    print(text)
    if a.write:
        (HERE / "report.json").write_text(text + "\n")
        (HERE / "anchors.json").write_text(json.dumps(anchors(rep["reach"]["pantry_front_x"]), indent=1) + "\n")
