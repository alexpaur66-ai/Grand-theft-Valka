#!/usr/bin/env python3
"""Na Konvářce flat breakfast kettle: geometry and its own small pack (tasks 497-499).

An original electric jug kettle on its power base, a cup beside it and a
steam plume, standing on the existing pantry counter of the garden flat
(``counter(room, -1.30, 6.068, -90, 1.427)`` in ``../dressing.py``). All
positions are in the Hill flat's local frame (``../layout.py``: +Z into the
room, +Y up from the floor, metres). The pack is written in district metres
like ``Hill.bytes`` and ``GardenListening.bytes``.

The kettle, cup and every dimension here are design choices fitted to the
counter; the flat interior is fictional (see ``../README.md``).

    python3 -B unity/Tools/Flats/HillBreakfast/kettle.py --check
    python3 -B unity/Tools/Flats/HillBreakfast/kettle.py --pack /tmp/hb   # scratch pack
"""
import argparse
from math import cos, pi, sin
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "GardenListening"))
from layout import HILL, SWATCHES, turn_vectors  # noqa: E402
from mesh import Mesh  # noqa: E402
import vent  # noqa: E402  (PD01 reader/writer and Hill frame transforms)

PACK = "HillBreakfast"

# Existing pantry counter (dressing.py / joinery.counter): centre, turn -90.
PANTRY = (-1.30, 6.068)
PANTRY_WIDTH = 1.427
COUNTER_TOP = .912 + .052 / 2            # worktop box centre + half height = 0.938 m
COUNTER_X = (PANTRY[0] - .598 / 2, PANTRY[0] + .598 / 2)      # room x of the worktop
COUNTER_Z = (PANTRY[1] - (PANTRY_WIDTH + .016) / 2, PANTRY[1] + (PANTRY_WIDTH + .016) / 2)

# Design values (local Hill frame).
BASE = (-1.135, 6.400)                   # centre of the power base on the worktop
BASE_R, BASE_H = .085, .022
BODY_R, BODY_H = .078, .175              # jug radius at the waist, wall height
LID_Y = COUNTER_TOP + BASE_H + BODY_H
SPOUT_TIP = (BASE[0], LID_Y - .008, BASE[1] + .118)           # spout points along +Z (room)
HANDLE_Z = BASE[1] - .085                # handle on the -Z side, towards the jars
SWITCH = (BASE[0] - .012, COUNTER_TOP + BASE_H + .026, HANDLE_Z - .028)
SWITCH_HINGE = (SWITCH[1] - .006, SWITCH[2])                  # rocker pivot (y, z), axis along x
SWITCH_DEG = 14.0                        # rocker travel
LIT = (BASE[0] - .060, COUNTER_TOP + .012, BASE[1] - .060)    # amber lamp on the base front
CUP = (-1.105, 6.655)
CUP_R, CUP_H = .041, .086
STEAM_ROOT = (SPOUT_TIP[0], SPOUT_TIP[1] + .01, SPOUT_TIP[2] + .012)
STEAM_RISE, STEAM_LEAN = .42, (.20, .05)   # plume height and drift (+x towards the room, +z)

CREAM = "#efe8d6"                        # Hill kitchen enamel (kitchen.TINTS[0])
BRICK = "#9b3d2b"                        # Hill kitchen trim
BLACK = "#1f1d1b"
STEEL = "#b9bcbb"
AMBER = "#ffb347"
STEAM = "#f2f1ec"

USE = (SWITCH[0], SWITCH[2])             # floor-plan point for the E prompt


def kettle_mesh():
    """Jug, lid, knob, handle and spout (switch and lamp are separate parts)."""
    m = Mesh()
    bx, bz = BASE
    y0 = COUNTER_TOP
    # Power base: a low black puck with a steel ring.
    m.rod((bx, y0, bz), (bx, y0 + BASE_H, bz), BASE_R, BLACK, "paint", 28)
    m.rod((bx, y0 + BASE_H - .003, bz), (bx, y0 + BASE_H, bz), BASE_R + .002, STEEL, "metal", 28)
    # Jug: three tapered rings, slightly waisted, cream enamel with a brick band.
    yb = y0 + BASE_H
    m.rod((bx, yb, bz), (bx, yb + .055, bz), BODY_R + .006, CREAM, "ceramic", 28, BODY_R)
    m.rod((bx, yb + .055, bz), (bx, yb + .070, bz), BODY_R, BRICK, "ceramic", 28)
    m.rod((bx, yb + .070, bz), (bx, yb + BODY_H, bz), BODY_R, CREAM, "ceramic", 28, BODY_R - .010)
    # Lid and knob.
    m.rod((bx, LID_Y, bz), (bx, LID_Y + .010, bz), BODY_R - .008, CREAM, "ceramic", 28, BODY_R - .022)
    m.rod((bx, LID_Y + .010, bz), (bx, LID_Y + .026, bz), .014, BLACK, "paint", 14, .011)
    # Spout: a short tapered tube on the +Z side.
    root = (bx, LID_Y - .045, bz + BODY_R - .012)
    m.rod(root, SPOUT_TIP, .022, CREAM, "ceramic", 14, .010)
    # Handle: a black loop on the -Z side, joined to the body at two points.
    top, bot = (bx, LID_Y - .022, bz - BODY_R + .006), (bx, yb + .030, bz - BODY_R + .004)
    pts = [top] + [(bx, (top[1] + bot[1]) / 2 + .075 * cos(a), HANDLE_Z - .010 * sin(a) - .004)
                   for a in (pi * .15, pi * .35, pi * .5, pi * .65, pi * .85)] + [bot]
    for a, b in zip(pts, pts[1:]):
        m.rod(a, b, .010, BLACK, "paint", 8)
    return m


def switch_mesh():
    """Rocker in a small boss at the foot of the handle, off pose (top end out)."""
    m = Mesh()
    x, y, z = SWITCH
    m.box((x, y, z + .006), (.026, .034, .012), BLACK, "paint")
    m.box((x, y + .004, z - .003), (.016, .022, .008), BRICK, "paint", radius=.002)
    return m


def lit_mesh():
    """Amber indicator on the base. FlatView enables it while heating."""
    m = Mesh()
    x, y, z = LIT
    m.box((x, y, z), (.010, .006, .010), AMBER, "glow")
    return m


def cup_mesh():
    m = Mesh()
    cx, cz = CUP
    y0 = COUNTER_TOP
    m.rod((cx, y0, cz), (cx, y0 + .006, cz), CUP_R - .010, CREAM, "ceramic", 22, CUP_R - .006)
    m.rod((cx, y0 + .006, cz), (cx, y0 + CUP_H, cz), CUP_R - .006, CREAM, "ceramic", 22, CUP_R)
    m.rod((cx, y0 + CUP_H - .012, cz), (cx, y0 + CUP_H, cz), CUP_R + .001, BRICK, "ceramic", 22)
    m.rod((cx, y0 + CUP_H - .004, cz), (cx, y0 + CUP_H - .003, cz), CUP_R - .004, "#3a2416", "ceramic", 22)
    h = [(cx + CUP_R - .002, y0 + .066, cz)] + [(cx + CUP_R + .016 * sin(a), y0 + .042 + .024 * cos(a), cz)
                                                 for a in (pi * .25, pi * .5, pi * .75)] + \
        [(cx + CUP_R - .002, y0 + .020, cz)]
    for a, b in zip(h, h[1:]):
        m.rod(a, b, .005, CREAM, "ceramic", 8)
    return m


def steam_points(n=12):
    """Centres and radii of the plume's soft ovals, full strength, local frame."""
    out = []
    for i in range(n):
        t = (i + .5) / n
        lean = (STEAM_LEAN[0] * t * t, STEAM_LEAN[1] * t)
        c = (STEAM_ROOT[0] + lean[0] + .008 * sin(5.1 * i), STEAM_ROOT[1] + STEAM_RISE * t,
             STEAM_ROOT[2] + lean[1] + .008 * cos(3.7 * i))
        r = .014 + .060 * t
        out.append((c, (r, .028 + .028 * t, r), int(round(60 * (1 - t) + 10))))
    return out


def steam_mesh():
    """Twelve overlapping translucent ovals; vertex alpha is the opacity (glass finish)."""
    m = Mesh()
    alphas = []
    for c, radii, alpha in steam_points():
        before = len(m.vertices)
        m.oval(c, radii, STEAM, "glass")
        alphas += [alpha] * (len(m.vertices) - before)
    return m, alphas


def parts():
    steam, _ = steam_mesh()
    return (("kettle", kettle_mesh()), ("cup", cup_mesh()), ("switch", switch_mesh()),
            ("lit", lit_mesh()), ("steam", steam))


def borrowed_transfer(points, normals, room=None):
    """Baked RGBA of the nearest Hill room vertex facing the same way (dot > 0.5)."""
    p, n, t = room if room is not None else vent.room_transfer()
    near = np.all(np.abs(p - [BASE[0], 1.0, BASE[1]]) < [1.0, .8, 1.0], axis=1)
    p, n, t = p[near], n[near], t[near]
    out, dist = np.zeros((len(points), 4), np.uint8), np.zeros(len(points))
    for i, (q, nq) in enumerate(zip(np.asarray(points), np.asarray(normals))):
        ok = n @ nq > .5
        d = np.linalg.norm(p[ok] - q, axis=1)
        k = int(d.argmin())
        out[i], dist[i] = t[ok][k], d[k]
    return out, dist


def encode(room=None):
    """Pack batches: 'flat' room-shaded parts plus one 'steam' glass batch."""
    batches, distances = [], {}
    _, steam_alpha = steam_mesh()
    for part, m in parts():
        p, n = np.asarray(m.vertices, float), np.asarray(m.normals, float)
        rgb = np.array(m.colors, np.uint8)
        if part == "steam":
            batches.append(dict(name="steam", part=part, mode="glass", positions=vent.to_world(p),
                                normals=turn_vectors(n, HILL.yaw),
                                colors=np.column_stack((rgb, np.array(steam_alpha, np.uint8))),
                                uvs=np.zeros((len(p), 2)), indices=np.asarray(m.triangles, np.int64)))
            continue
        transfer, dist = borrowed_transfer(p, n, room)
        kinds = np.array([SWATCHES.index(k) for k in m.materials], np.uint8)
        batches.append(dict(name="flat", part=part, mode="unlit", positions=vent.to_world(p),
                            normals=turn_vectors(n, HILL.yaw), colors=np.column_stack((rgb, kinds)),
                            uvs=transfer[:, ::2].astype(float) + transfer[:, 1::2] * 256.,
                            indices=np.asarray(m.triangles, np.int64)))
        distances[part] = float(dist.max())
    return batches, distances


def main():
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--pack", type=Path, help="folder to write HillBreakfast.bytes into")
    cli.add_argument("--check", action="store_true", help="rebuild twice and compare bytes")
    a = cli.parse_args()
    room = vent.room_transfer()
    batches, dist = encode(room)
    if a.pack:
        print("wrote", vent.write_pack(a.pack / (PACK + ".bytes"), batches))
    if a.check or not a.pack:
        with tempfile.TemporaryDirectory() as t:
            one = vent.write_pack(Path(t) / "a.bytes", batches).read_bytes()
            two = vent.write_pack(Path(t) / "b.bytes", encode(room)[0]).read_bytes()
        tris = {b["part"]: b["indices"].size // 3 for b in batches}
        print(f"pack {len(one)} bytes, deterministic {one == two}, triangles {tris}, "
              f"max light-borrow distance {max(dist.values()):.3f} m")
        if one != two:
            raise SystemExit("non-deterministic pack")


if __name__ == "__main__":
    main()
