#!/usr/bin/env python3
"""Write the print shop's walking plan, a floor-plan sketch and, with Blender, its pack.

The plan and sketch need only NumPy and Shapely. ``--bake`` reuses the
flats pipeline (Flats/build.py) unchanged and writes PrintShop.bytes beside
the plan. Output always goes to ``--out``; nothing is written into
Resources until the integrator places the shop.
"""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shop  # noqa: E402
from layout import FRONT  # noqa: E402


def svg(room):
    """Top view in local metres, +Z (into the shop) drawn upwards."""
    s, pad = 80, 20
    w, h = (shop.RIGHT-shop.LEFT)*s + 2*pad, (shop.BACK-FRONT+.6)*s + 2*pad

    def at(x, z):
        return (x-shop.LEFT)*s + pad, (shop.BACK-z)*s + pad
    from test_shop import BODY, footprint, free_space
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
        if block[0] != "wall":
            cx, cz = at(block[1], block[2])
            out.append(f'<text x="{cx:.1f}" y="{cz:.1f}" text-anchor="middle">{block[0]}</text>')
    x0, z0 = at(-shop.PATH_HALF, FRONT)
    x1, z1 = at(shop.PATH_HALF, 4.24)
    out.append(f'<rect x="{x0:.1f}" y="{z1:.1f}" width="{x1-x0:.1f}" height="{z0-z1:.1f}" '
               'fill="none" stroke="#2f7d4a" stroke-dasharray="4 3"/>')
    for kind, x, z in room.actions:
        cx, cz = at(x, z)
        out.append(f'<circle cx="{cx:.1f}" cy="{cz:.1f}" r="4" fill="#a8352b"/>'
                   f'<text x="{cx+6:.1f}" y="{cz+3:.1f}" fill="#a8352b">{kind}</text>')
    for u, _, _, width in shop.WINDOWS:
        a, z = at(u-width/2, FRONT)
        b, _ = at(u+width/2, FRONT)
        out.append(f'<line x1="{a:.1f}" y1="{z:.1f}" x2="{b:.1f}" y2="{z:.1f}" stroke="#6fa3c7" stroke-width="4"/>')
    a, z = at(-shop.DOOR_HALF, FRONT)
    b, _ = at(shop.DOOR_HALF, FRONT)
    out.append(f'<line x1="{a:.1f}" y1="{z:.1f}" x2="{b:.1f}" y2="{z:.1f}" stroke="#fbf6ec" stroke-width="6"/>')
    out.append(f'<text x="{(a+b)/2:.1f}" y="{z+16:.1f}" text-anchor="middle">street door (local origin)</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True, help="output folder")
    cli.add_argument("--anchor", type=Path, default=shop.ANCHOR, help="door pose JSON")
    cli.add_argument("--bake", action="store_true", help="also bake PrintShop.bytes (needs Blender)")
    cli.add_argument("--quick", action="store_true", help="fewer light samples with --bake")
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    anchor = shop.load_anchor(args.anchor)
    room = shop.build_room(anchor)
    (args.out / "PrintShopPlan.csv").write_bytes(room.plan().encode("ascii"))
    if not args.bake:
        (args.out / "PrintShopPlan.svg").write_text(svg(room), encoding="utf-8")
    p, _, idx, _, _ = room.geometry()
    print(f"PrintShop    {len(p):,} vertices    {len(idx):,} triangles    placed={anchor.placed}")
    if args.bake:
        pack(room, args.out, args.quick)


def pack(room, out, quick=False, bake=None):
    """Write PrintShop.bytes and PrintShopPlan.csv under the names FlatView loads.

    Standalone: it builds only this room and never runs Flats/build.generate,
    so the two flats' packs and plans are untouched. ``bake`` replaces the
    Blender light bake (tests pass a stub); by default build.bake is used.
    """
    sys.path.insert(1, str(shop.FLATS.parent / "Smichov"))
    import build
    from geometry import write_pack
    from layout import turn_vectors
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    f = room.flat
    if bake is not None:
        build.bake, saved = bake, build.bake
    try:
        art = build.encode(room, quick)
    finally:
        if bake is not None:
            build.bake = saved
    origin = [f.door[0], f.floor, f.door[1]]
    # Same packing as Flats/build.generate: one static draw plus the print
    # mount, hidden until the counter hangs a photograph or the sample.
    mount = dict(name="flat", part="print", mode="unlit",
                 positions=turn_vectors(room.print_plane, f.yaw) + origin,
                 normals=turn_vectors([room.print_normal]*4, f.yaw),
                 colors=[[255, 255, 255, 15]]*4, uvs=[(0, 0), (0, 1), (1, 1), (1, 0)],
                 indices=[0, 1, 2, 0, 2, 3])
    write_pack(out / "PrintShop.bytes", [art, mount])
    (out / "PrintShopPlan.csv").write_bytes(room.plan().encode("ascii"))
    return out / "PrintShop.bytes"


if __name__ == "__main__":
    main()
