"""Trace which street mesh batches Unity would draw along the free drive.

Unity frustum-culls each MeshRenderer by its world bounds, and
MeshLibrary.Load makes one renderer per pack batch, so a batch is drawn
whole whenever its box touches the view. This tool replays camera poses
along Route.csv and counts, per pose:

  submitted   triangles in batches whose box meets the frustum
  needed      triangles whose own box meets the frustum (a conservative
              upper bound of what could appear; occlusion is ignored)

The gap is work the GPU vertex stage does for geometry outside the view.
Read-only, offline, standard library plus numpy.
"""
import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packs  # noqa: E402

ROUTE = packs.RESOURCES / "Smichov/Route.csv"

# Values from the code at the recorded base (see README):
NEAR, FAR = 0.08, 780.0            # PragueGame.SetScene
CHASE_BACK, CHASE_UP = 6.05, 2.45  # DriveCamera, view 0, speed 0, no zoom
LOOK_AHEAD, LOOK_UP = 4.2, 0.9
CHASE_VFOV = 57.0
ASPECT = 16 / 9                    # assumed screen
FOOT_EYE, FOOT_SIDE = 1.65, 6.5    # assumed eye height and pavement offset


def route(path=ROUTE):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    s = np.array([float(r["s"]) for r in rows])
    xyz = np.array([[float(r["x"]), float(r["y"]), float(r["z"])] for r in rows])
    return s, xyz, [r["street"] for r in rows]


def sample(s, xyz, at):
    p = np.array([np.interp(at, s, xyz[:, k]) for k in range(3)])
    q = np.array([np.interp(at + 2.0, s, xyz[:, k]) for k in range(3)])
    f = q - p
    f[1] = 0
    f /= max(np.linalg.norm(f), 1e-6)
    return p, f


def planes(eye, target, vfov, aspect=ASPECT, near=NEAR, far=FAR):
    """Six inward planes (n, d) with n.x + d >= 0 inside."""
    fwd = target - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(np.array([0.0, 1.0, 0.0]), fwd)
    right /= np.linalg.norm(right)
    up = np.cross(fwd, right)
    t = math.tan(math.radians(vfov) / 2)
    h = t * aspect
    out = []
    out.append((fwd, -fwd @ (eye + fwd * near)))
    out.append((-fwd, fwd @ (eye + fwd * far)))
    for side, k in ((right, h), (-right, h), (up, t), (-up, t)):
        n = fwd * k + side           # normal of the plane through eye
        n = n / np.linalg.norm(n)
        out.append((n, -n @ eye))
    return out


def boxes_inside(centre, extent, frustum):
    ok = np.ones(len(centre), bool)
    for n, d in frustum:
        ok &= centre @ n + extent @ np.abs(n) + d >= 0
    return ok


class Scene:
    def __init__(self, batches):
        self.batches = batches
        lo = np.array([b.bounds()[0] for b in batches])
        hi = np.array([b.bounds()[1] for b in batches])
        self.centre, self.extent = (lo + hi) / 2, (hi - lo) / 2
        self.tris = np.array([b.triangles for b in batches])
        self.tri_centre, self.tri_extent = [], []
        for b in batches:
            v = b.positions[b.indices].reshape(-1, 3, 3)
            tlo, thi = v.min(axis=1), v.max(axis=1)
            self.tri_centre.append(((tlo + thi) / 2).astype(np.float32))
            self.tri_extent.append(((thi - tlo) / 2).astype(np.float32))

    def view(self, frustum):
        hit = boxes_inside(self.centre, self.extent, frustum)
        needed = np.zeros(len(self.batches), np.int64)
        for i in np.flatnonzero(hit):
            needed[i] = int(boxes_inside(self.tri_centre[i], self.tri_extent[i], frustum).sum())
        return hit, needed


def poses(step=10.0, start=0.0, end=None):
    s, xyz, streets = route()
    end = end if end is not None else float(s[np.searchsorted(s, 2427.0)])
    out = []
    at = start
    while at <= end:
        p, f = sample(s, xyz, at)
        street = streets[max(0, np.searchsorted(s, at, "right") - 1)]
        eye = p - f * CHASE_BACK + [0, CHASE_UP, 0]
        target = p + f * LOOK_AHEAD + [0, LOOK_UP, 0]
        out.append(("drive", round(at, 1), street, "ahead", eye, target, CHASE_VFOV))
        at += step
    return out


def foot_poses(step=10.0, spans=((0.0, 400.0), (2068.0, 2427.0))):
    s, xyz, streets = route()
    out = []
    for a, b in spans:
        at = a
        while at <= b:
            p, f = sample(s, xyz, at)
            right = np.array([-f[2], 0, f[0]])
            street = streets[max(0, np.searchsorted(s, at, "right") - 1)]
            eye = p + right * FOOT_SIDE + [0, FOOT_EYE, 0]
            for name, d in (("ahead", f), ("back", -f), ("left", -right), ("right", right)):
                out.append(("foot", round(at, 1), street, name, eye, eye + d * 10, CHASE_VFOV))
            at += step
    return out


def run(scene, cams):
    rows = []
    for mode, at, street, look, eye, target, vfov in cams:
        hit, needed = scene.view(planes(np.asarray(eye, float), np.asarray(target, float), vfov))
        rows.append({
            "mode": mode, "s": at, "street": street, "look": look,
            "batches": int(hit.sum()),
            "submitted": int(scene.tris[hit].sum()),
            "needed": int(needed.sum()),
            "hit": hit, "per_batch_needed": needed,
        })
    return rows


def summary(scene, rows):
    sub = np.array([r["submitted"] for r in rows])
    need = np.array([r["needed"] for r in rows])
    waste = np.zeros(len(scene.batches))
    for r in rows:
        waste += np.where(r["hit"], scene.tris - r["per_batch_needed"], 0)
    order = np.argsort(-waste)
    top = []
    for i in order[:12]:
        b = scene.batches[i]
        top.append({"pack": b.pack, "batch": b.name, "triangles": int(b.triangles),
                    "box_m": [round(float(v) * 2, 1) for v in scene.extent[i]],
                    "share_of_waste": round(float(waste[i] / waste.sum()), 4)})
    return {
        "poses": len(rows),
        "submitted_mean": int(sub.mean()), "submitted_max": int(sub.max()),
        "needed_mean": int(need.mean()), "needed_max": int(need.max()),
        "waste_share": round(float(1 - need.sum() / sub.sum()), 4),
        "batches_mean": round(float(np.mean([r["batches"] for r in rows])), 1),
        "top_waste": top,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--step", type=float, default=10.0)
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    t0 = time.time()
    scene = Scene(packs.district())
    rows = run(scene, poses(a.step) + foot_poses(a.step))
    result = {m: summary(scene, [r for r in rows if r["mode"] == m]) for m in ("drive", "foot")}
    result["seconds"] = round(time.time() - t0, 1)
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["mode", "s", "street", "look", "batches", "submitted", "needed"])
            for r in rows:
                w.writerow([r[k] for k in ("mode", "s", "street", "look", "batches", "submitted", "needed")])
    text = json.dumps(result, indent=1, ensure_ascii=False)
    if a.json:
        a.json.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
