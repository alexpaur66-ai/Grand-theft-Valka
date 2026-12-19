#!/usr/bin/env python3
"""Write the café's walking plan, a floor-plan sketch and, with Blender, its pack.

The plan and sketch need only NumPy and Shapely. ``--bake`` reuses the flat
light bake (Flats/light_bake.py through Flats/build.py) and writes Cafe.bytes
beside CafePlan.csv. The pack holds one static draw of the room and one
hidden draw for each part in ``cafe.PARTS`` (a cup, a pastry or a sandwich
on the counter or on a table). The parts are baked together with the room so
they share its light, then split into their own batches.
"""
import argparse
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cafe  # noqa: E402
from layout import FRONT, turn_vectors  # noqa: E402


def svg(room):
    """Top view in local metres, +Z (into the café) drawn upwards."""
    s, pad = 80, 20
    w, h = (cafe.RIGHT-cafe.LEFT)*s + 2*pad, (cafe.BACK-FRONT+.6)*s + 2*pad

    def at(x, z):
        return (x-cafe.LEFT)*s + pad, (cafe.BACK-z)*s + pad
    from test_cafe import BODY, footprint, free_space
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
           'font-family="sans-serif" font-size="10">',
           f'<rect width="{w:.0f}" height="{h:.0f}" fill="#fbf6ec"/>']
    space = free_space(room)
    pts = " ".join("%.1f,%.1f" % at(x, z) for x, z in space.buffer(BODY, join_style="mitre").exterior.coords)
    out.append(f'<polygon points="{pts}" fill="#d7ecd9" stroke="none"/>')
    for block in room.blocks:
        poly = footprint(block)
        pts = " ".join("%.1f,%.1f" % at(x, z) for x, z in poly.exterior.coords)
        fill = "#555" if block[0] == "wall" else "#c99d6b"
        out.append(f'<polygon points="{pts}" fill="{fill}" stroke="#333" stroke-width=".5"/>')
        if block[0] not in ("wall", "chair"):
            cx, cz = at(block[1], block[2])
            out.append(f'<text x="{cx:.1f}" y="{cz:.1f}" text-anchor="middle">{block[0]}</text>')
    for kind, x, z in room.actions:
        cx, cz = at(x, z)
        out.append(f'<circle cx="{cx:.1f}" cy="{cz:.1f}" r="4" fill="#a8352b"/>'
                   f'<text x="{cx+6:.1f}" y="{cz+3:.1f}" fill="#a8352b">{kind}</text>')
    for u, _, _, width in cafe.WINDOWS:
        a, z = at(u-width/2, FRONT)
        b, _ = at(u+width/2, FRONT)
        out.append(f'<line x1="{a:.1f}" y1="{z:.1f}" x2="{b:.1f}" y2="{z:.1f}" stroke="#6fa3c7" stroke-width="4"/>')
    a, z = at(-cafe.DOOR_HALF, FRONT)
    b, _ = at(cafe.DOOR_HALF, FRONT)
    out.append(f'<line x1="{a:.1f}" y1="{z:.1f}" x2="{b:.1f}" y2="{z:.1f}" stroke="#fbf6ec" stroke-width="6"/>')
    out.append(f'<text x="{(a+b)/2:.1f}" y="{z+16:.1f}" text-anchor="middle">street door (local origin)</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True, help="output folder")
    cli.add_argument("--anchor", type=Path, default=cafe.ANCHOR, help="door pose JSON")
    cli.add_argument("--bake", action="store_true", help="also bake Cafe.bytes (needs Blender)")
    cli.add_argument("--quick", action="store_true", help="fewer light samples with --bake")
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    room = cafe.build_room(cafe.load_anchor(args.anchor))
    (args.out / "CafePlan.csv").write_bytes(room.plan().encode("ascii"))
    if not args.bake:
        (args.out / "CafePlan.svg").write_text(svg(room), encoding="utf-8")
    (p, _, idx, _, _), _ = room.full_geometry()
    print(f"Cafe    {len(p):,} vertices    {len(idx):,} triangles")
    if args.bake:
        pack(room, args.out, args.quick)


def split(arrays, indices, start, end):
    """The vertices [start, end) and the triangles that use them, re-based."""
    keep = (indices[:, 0] >= start) & (indices[:, 0] < end)
    tris = indices[keep] - start
    if tris.size and (tris.min() < 0 or tris.max() >= end-start):
        raise ValueError("a part shares vertices with the room")
    return [a[start:end] for a in arrays], tris


def pack(room, out, quick=False, bake=None):
    """Write Cafe.bytes and CafePlan.csv under the names FlatView loads.

    ``bake`` replaces the Blender light bake (tests pass a stub).
    """
    sys.path.insert(1, str(cafe.FLATS.parent / "Smichov"))
    from geometry import write_pack
    if bake is None:
        from light_bake import bake
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    f = room.flat
    (p, n, indices, shade, colors), ranges = room.full_geometry()
    weights = bake(p, n, indices, shade, f.windows, room.ceiling, room.task, quick=quick)
    uv = weights[:, ::2].astype(float) + weights[:, 1::2]*256.
    world = turn_vectors(p, f.yaw) + [f.door[0], f.floor, f.door[1]]
    normals = turn_vectors(n, f.yaw)
    v = world.astype("<f4")
    a, b, c = indices.T
    facing = (np.cross(v[b]-v[a], v[c]-v[a]) * (normals[a]+normals[b]+normals[c])).sum(axis=1)
    if not np.all(facing > 0):
        i = int(np.argmin(facing))
        raise ValueError(f"Cafe has an inverted or degenerate face {i} near {p[a[i]]}")
    streams = (world, normals, colors, uv)
    first = ranges[0][1] if ranges else len(p)
    batches = []
    for name, start, end in [("Cafe", 0, first), *ranges]:
        (pos, nor, col, uvs), tris = split(streams, indices, start, end)
        batches.append(dict(name="flat", part=name, mode="unlit", positions=pos, normals=nor,
                            colors=col, uvs=uvs, indices=tris))
    write_pack(out / "Cafe.bytes", batches)
    (out / "CafePlan.csv").write_bytes(room.plan().encode("ascii"))
    return out / "Cafe.bytes"


if __name__ == "__main__":
    main()
