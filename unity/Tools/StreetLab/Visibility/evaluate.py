"""Compare today's batches with the cell split along the same poses.

Reports submitted triangles, renderer count, extra vertex memory and any
missed-visible triangle (a triangle whose own box meets the frustum but
whose cell was culled; must be zero).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cluster  # noqa: E402
import packs  # noqa: E402
import trace  # noqa: E402


class Split:
    """Lightweight stand-in batch for a cell."""

    def __init__(self, src, used, local):
        self.src, self.pack, self.info = src, src.pack, src.info
        self.name = src.name if used is None else src.name + " cell"
        self.positions = src.positions if used is None else src.positions[used]
        self.indices = src.indices if used is None else local

    triangles = property(lambda s: len(s.indices) // 3)
    bounds = lambda s: (s.positions.min(axis=0), s.positions.max(axis=0))  # noqa: E731

    def gpu_bytes(self):
        i = self.info
        per_vertex = 24 + (8 if i.get("hasUV") else 0) + (4 if i.get("hasColor") else 0)
        n = len(self.positions)
        return n * per_vertex + len(self.indices) * (2 if n <= 65535 else 4)


def measure(batches, cams):
    scene = trace.Scene(batches)
    rows = trace.run(scene, cams)
    sub = np.array([r["submitted"] for r in rows])
    need = np.array([r["needed"] for r in rows])
    return scene, rows, sub, need


def evaluate(cell, limit, step, packs_filter):
    base_batches = packs.district()
    cams = trace.poses(step) + trace.foot_poses(step)
    _, rows0, sub0, need0 = measure(base_batches, cams)
    t0 = time.time()
    split = [Split(*x) for x in cluster.split_scene(base_batches, cell, limit, packs_filter)]
    split_seconds = time.time() - t0
    _, rows1, sub1, need1 = measure(split, cams)
    missed = int(np.abs(need1 - need0).sum())        # identical triangles, so needed must match
    mode = np.array([r["mode"] for r in rows0])
    out = {"cell_m": cell, "limit_m": limit, "packs": sorted(packs_filter) if packs_filter else "all district",
           "renderers": [len(base_batches), len(split)],
           "gpu_bytes": [int(sum(b.gpu_bytes() for b in base_batches)), int(sum(b.gpu_bytes() for b in split))],
           "split_seconds_python": round(split_seconds, 2), "missed_visible_triangles": missed}
    for m in ("drive", "foot"):
        k = mode == m
        out[m] = {
            "poses": int(k.sum()),
            "submitted_mean": [int(sub0[k].mean()), int(sub1[k].mean())],
            "submitted_max": [int(sub0[k].max()), int(sub1[k].max())],
            "needed_mean": int(need0[k].mean()),
            "renderers_drawn_mean": [round(float(np.mean([r["batches"] for r, kk in zip(rows0, k) if kk])), 1),
                                     round(float(np.mean([r["batches"] for r, kk in zip(rows1, k) if kk])), 1)],
            "worst_pose_saving": int((sub0[k] - sub1[k]).max()),
            "poses_worse": int((sub1[k] > sub0[k]).sum()),
        }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", type=float, nargs="+", default=[128.0])
    ap.add_argument("--limit", type=float, default=160.0)
    ap.add_argument("--step", type=float, default=10.0)
    ap.add_argument("--packs", nargs="*")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    res = [evaluate(c, a.limit, a.step, set(a.packs) if a.packs else None) for c in a.cell]
    text = json.dumps(res, indent=1, ensure_ascii=False)
    if a.json:
        a.json.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
