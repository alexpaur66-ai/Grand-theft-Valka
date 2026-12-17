#!/usr/bin/env python3
"""Regenerate the two PD01 interiors and their collision/interaction plans."""
import argparse
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent / "Smichov"))
from geometry import write_pack
from LampOcclusion import bedside_shadow
from layout import HILL, CITY, RES, Room, turn_vectors
from light_bake import bake
from shell import walls
from dressing import furnish


def layout(flat):
    room = Room(flat)
    walls(room)
    furnish(room)
    return room


def encode(room, quick):
    f = room.flat
    p, n, indices, shade, colors = room.geometry()
    print(f"{f.name}    {len(p):,} vertices    {len(indices):,} triangles", flush=True)
    # Pack four light channels into the two spare IEEE float UV slots. Each
    # value is an exact 16-bit integer. Decode before vertex interpolation.
    weights = bake(p, n, indices, shade, f.windows, room.ceiling, room.task, quick=quick)
    uv = weights[:, ::2].astype(float) + weights[:, 1::2]*256.
    world = turn_vectors(p, f.yaw) + [f.door[0], f.floor, f.door[1]]
    normals = turn_vectors(n, f.yaw)
    # The far end of Na Konvářce is 2.08 km from the origin. Do the winding
    # check after conversion to the exact precision used by the game.
    v = world.astype("<f4")
    a, b, c = indices.T
    facing = (np.cross(v[b]-v[a], v[c]-v[a]) * (normals[a]+normals[b]+normals[c])).sum(axis=1)
    if not np.all(facing > 0):
        i = int(np.argmin(facing))
        raise ValueError(f"{f.name} has an inverted or degenerate face {i} near {p[a[i]]}")
    return dict(name="flat", part=f.name, mode="unlit", positions=world, normals=normals,
                colors=colors, uvs=uv, indices=indices)


def generate(folder, flat, quick=False):
    room = layout(flat)
    art = encode(room, quick)
    # A separate two-triangle mount is hidden until a player frames a shot.
    # The art behind it stays part of the one static apartment draw.
    positions = turn_vectors(room.print_plane, flat.yaw) + [flat.door[0], flat.floor, flat.door[1]]
    mount = dict(name="flat", part="print", mode="unlit", positions=positions,
                 normals=turn_vectors([room.print_normal]*4, flat.yaw),
                 colors=[[255,255,255,15]]*4, uvs=[(0,0),(0,1),(1,1),(1,0)],
                 indices=[0,1,2,0,2,3])
    if flat == CITY:
        art["texture"] = bedside_shadow.RESOURCE
        mask = bedside_shadow.bake(art["positions"], art["indices"])
        (folder / bedside_shadow.FILE).write_bytes(mask)
    write_pack(folder / (flat.name+".bytes"), [art, mount])
    (folder / (flat.name+"Plan.csv")).write_bytes(room.plan().encode("ascii"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="compare a fresh bake with the committed files")
    cli.add_argument("--flat", choices=["Hill", "City"], help="work on just one flat")
    cli.add_argument("--quick", action="store_true", help="preview with fewer light samples")
    cli.add_argument("--out", type=Path, help="override output folder for a preview")
    args = cli.parse_args()
    if args.quick and (args.check or not args.out or args.out.resolve() == RES.resolve()):
        cli.error("--quick requires a separate --out directory")
    if args.out and args.check:
        cli.error("--check compares against the project directory")
    with tempfile.TemporaryDirectory() as work:
        result = Path(work) if args.check else args.out or RES
        for plan in (HILL, CITY):
            if args.flat in (plan.name, None):
                generate(result, plan, args.quick)
        if args.check:
            for file in sorted(result.iterdir()):
                if file.read_bytes() != (RES/file.name).read_bytes():
                    raise SystemExit(f"Regenerate {file.name}")
            print("Both geometry and floor plan data match.")
