#!/usr/bin/env python3
"""Garden flat top-light vent: geometry and its own small pack (tasks 383-385).

A bottom-hinged timber sash in the right-hand top light of the existing Na
Konvaerce garden flat window (``HILL.windows[0]``), opened by a pull cord on
a brass guide that hangs within reach in front of the meeting stile. All
positions are in the Hill flat's local frame (``layout.py``: +Z into the
room, metres); the pack is written in district metres like ``Hill.bytes``.

The interior, window and opening are fictional (see ``../README.md``); the
aperture is the one already baked into the street façade. Every dimension
here is a design choice fitted to the existing frame in ``../shell.py``.

    python3 -B unity/Tools/Flats/GardenListening/vent.py --check
    python3 -B unity/Tools/Flats/GardenListening/vent.py --pack /tmp/gl   # scratch pack
"""
import argparse
import gzip
import json
from math import cos, radians, sin
from pathlib import Path
import struct
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from layout import HILL, RES, SWATCHES, turn_vectors  # noqa: E402
from mesh import Mesh  # noqa: E402

U, SILL, HEAD, WIDTH = HILL.windows[0]
RIGHT = U + WIDTH/2
CUT = HEAD - .42                          # transom rail centre, shell.window()

# Existing frame faces bounding the right-hand top light (shell.window()).
LIGHT_X = (U + .024 + .021, RIGHT - .036 - .0375)   # meeting stile, jamb
LIGHT_Y = (CUT + .038, HEAD - .045 - .038)          # transom rail top, head rail bottom
FRAME_FRONT = .155                                   # room face of rails and stiles

GAP = .004
SASH_X = (LIGHT_X[0] + GAP, LIGHT_X[1] - GAP)
# The top gap is doubled: the outer top corner rises 4.5 mm as it swings past
# the hinge line (radius sqrt(dy^2 + depth^2)) and must clear the head rail.
SASH_Y = (LIGHT_Y[0] + GAP, LIGHT_Y[1] - 2*GAP)
SASH_Z = (.100, FRAME_FRONT - .010)       # sash sits 10 mm back from the frame face
STILE = .045                              # sash section width
HINGE = (SASH_Y[0], SASH_Z[1])            # inner bottom edge: (y, z)
OPEN_DEG = 22.0                           # stay limit

# Pull cord: a fixed brass guide on the transom rail, a cord and a timber
# toggle that drops by the cord travel when the vent opens.
CORD_X = U + .062
CORD_Z = .248
GUIDE_Y = (CUT - .16, CUT - .03)
TOGGLE_Y = 1.52                           # bottom of the toggle, closed
CORD_TOP = GUIDE_Y[1] - .01
TRAVEL = round((SASH_Y[1] - SASH_Y[0]) * sin(radians(OPEN_DEG)), 4)

TRIM = "#ecdec6"                          # Hill trim colour in shell.window()
BRASS = "#af8349"
CORD = "#d9ccb1"
TOGGLE = "#8a6440"
PACK = "GardenListening"
# Local use point (floor plan) for the E prompt: under the toggle.
USE = (CORD_X, CORD_Z)


def sash_mesh():
    """Four-member sash with a glazing bead and brass catch, closed pose."""
    m = Mesh()
    (x0, x1), (y0, y1), (z0, z1) = SASH_X, SASH_Y, SASH_Z
    zc, d = (z0+z1)/2, z1-z0
    w, h = x1-x0, y1-y0
    for y in (y0 + STILE/2, y1 - STILE/2):
        m.box(((x0+x1)/2, y, zc), (w, STILE, d), TRIM, "wood", radius=.003)
    for x in (x0 + STILE/2, x1 - STILE/2):
        m.box((x, (y0+y1)/2, zc), (STILE, h - 2*STILE, d), TRIM, "wood", radius=.003)
    # Inner bead round the (indoor-invisible) pane, 12 mm proud of the sash.
    bead = .012
    for y in (y0 + STILE + bead/2, y1 - STILE - bead/2):
        m.box(((x0+x1)/2, y, z1-.012), (w-2*STILE, bead, .018), "#dcc6a1", "wood")
    for x in (x0 + STILE + bead/2, x1 - STILE - bead/2):
        m.box((x, (y0+y1)/2, z1-.012), (bead, h-2*STILE-2*bead, .018), "#dcc6a1", "wood")
    # Catch plate on the top rail where the cord's linkage meets it.
    m.box((CORD_X, y1 - STILE/2, z1 + .004), (.05, .024, .008), BRASS, "metal")
    # Two knuckle hinges on the bottom rail.
    for x in (x0 + .09, x1 - .09):
        m.rod((x-.03, HINGE[0], HINGE[1]), (x+.03, HINGE[0], HINGE[1]), .007, BRASS, sides=10)
    return m


def fixed_mesh():
    """Brass cord guide screwed to the transom rail's room face."""
    m = Mesh()
    m.box((CORD_X, CUT - .012, FRAME_FRONT + .004), (.03, .05, .008), BRASS, "metal")
    m.rod((CORD_X, GUIDE_Y[1] - .004, FRAME_FRONT + .006), (CORD_X, GUIDE_Y[1] - .004, CORD_Z), .005, BRASS, sides=8)
    m.rod((CORD_X, GUIDE_Y[0], CORD_Z), (CORD_X, GUIDE_Y[1], CORD_Z), .007, BRASS, sides=10)
    return m


def cord_mesh():
    """Cord and toggle, closed pose. The cord top stays inside the guide over the travel."""
    m = Mesh()
    top = TOGGLE_Y + .075
    m.rod((CORD_X, top, CORD_Z), (CORD_X, CORD_TOP, CORD_Z), .0025, CORD, "fabric", sides=6)
    m.rod((CORD_X, TOGGLE_Y, CORD_Z), (CORD_X, top, CORD_Z), .009, TOGGLE, "wood", sides=10, top=.012)
    return m


def sash_rotation(deg):
    """Rotation of the sash about its hinge, local frame (y towards +z)."""
    a = radians(deg)
    return np.array(((1, 0, 0), (0, cos(a), -sin(a)), (0, sin(a), cos(a))))


def posed(points, part, fraction):
    """Local points of a part at an opening fraction 0..1."""
    p = np.asarray(points, float)
    if part == "vent":
        pivot = np.array((0., HINGE[0], HINGE[1]))
        return (p - pivot) @ sash_rotation(OPEN_DEG*fraction).T + pivot
    if part == "cord":
        return p - (0., TRAVEL*fraction, 0.)
    return p


def to_world(points):
    f = HILL
    return turn_vectors(np.asarray(points, float), f.yaw) + [f.door[0], f.floor, f.door[1]]


def to_local(world):
    f = HILL
    return turn_vectors(np.asarray(world, float) - [f.door[0], f.floor, f.door[1]], -f.yaw)


def read_pack(path):
    raw = gzip.decompress(Path(path).read_bytes())
    magic, size = struct.unpack_from("<4sI", raw)
    assert magic == b"PD01"
    head = json.loads(raw[8:8+size])
    at, out = 8+size, []
    for b in head["batches"]:
        item = dict(b)
        for key, dtype, width, flag in (("positions", "<f4", 3, True), ("normals", "<f4", 3, True),
                                         ("uvs", "<f4", 2, b["hasUV"]), ("colors", "u1", 4, b["hasColor"])):
            if flag:
                a = np.frombuffer(raw, dtype, b["nv"]*width, at).reshape(b["nv"], width)
                at += a.nbytes
                item[key] = a
        item["indices"] = np.frombuffer(raw, "<u4", b["ni"], at)
        at += item["indices"].nbytes
        out.append(item)
    assert at == len(raw)
    return out


def write_pack(filename, meshes):
    """PD01 writer, byte-compatible with Tools/Smichov/geometry.write_pack."""
    header, chunks = [], []
    for m in meshes:
        points = np.asarray(m["positions"], "<f4").reshape(-1, 3)
        normal = np.asarray(m["normals"], "<f4").reshape(-1, 3)
        index = np.asarray(m["indices"]).reshape(-1)
        header.append(dict(name=m["name"], part=m["part"], texture="", mode=m["mode"], doubleSided=False,
                           smoothness=.24, metallic=0.0, nv=len(points), ni=len(index), hasUV=True, hasColor=True))
        chunks += [points.tobytes(), normal.tobytes(), np.asarray(m["uvs"], "<f4").reshape(-1, 2).tobytes(),
                   np.asarray(m["colors"]).reshape(-1, 4).astype("u1").tobytes(), index.astype("<u4").tobytes()]
    desc = json.dumps({"batches": header}, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    file = Path(filename)
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("wb") as out, gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0, compresslevel=7) as s:
        s.write(struct.pack("<4sI", b"PD01", len(desc)))
        s.write(desc)
        for chunk in chunks:
            s.write(chunk)
    return file


def room_transfer(pack=RES / "Hill.bytes"):
    """Local positions, normals and the four baked light channels of the Hill room draw."""
    room = next(b for b in read_pack(pack) if b["part"] == "Hill")
    uv = room["uvs"].astype(np.int64)
    rgba = np.column_stack((uv[:, 0] % 256, uv[:, 0] // 256, uv[:, 1] % 256, uv[:, 1] // 256))
    return to_local(room["positions"]), turn_vectors(room["normals"], -HILL.yaw), rgba.astype(np.uint8)


def borrowed_transfer(points, normals, room=None):
    """Baked RGBA of the nearest room vertex facing the same way (dot > 0.5)."""
    p, n, t = room if room is not None else room_transfer()
    near = np.all(np.abs(p - [U, 2.0, .2]) < [1.2, 1.2, .6], axis=1)
    p, n, t = p[near], n[near], t[near]
    out, dist = np.zeros((len(points), 4), np.uint8), np.zeros(len(points))
    for i, (q, nq) in enumerate(zip(np.asarray(points), np.asarray(normals))):
        ok = n @ nq > .5
        d = np.linalg.norm(p[ok] - q, axis=1)
        k = int(d.argmin())
        out[i], dist[i] = t[ok][k], d[k]
    return out, dist


def parts():
    return (("vent", sash_mesh()), ("cord", cord_mesh()), ("fixed", fixed_mesh()))


def encode(room=None):
    batches, distances = [], {}
    for part, m in parts():
        p, n = np.asarray(m.vertices, float), np.asarray(m.normals, float)
        transfer, dist = borrowed_transfer(p, n, room)
        kinds = np.array([SWATCHES.index(k) for k in m.materials], np.uint8)
        batches.append(dict(name="flat", part=part, mode="unlit", positions=to_world(p),
                            normals=turn_vectors(n, HILL.yaw),
                            colors=np.column_stack((np.array(m.colors, np.uint8), kinds)),
                            uvs=transfer[:, ::2].astype(float) + transfer[:, 1::2]*256.,
                            indices=np.asarray(m.triangles, np.int64)))
        distances[part] = float(dist.max())
    return batches, distances


def main():
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--pack", type=Path, help="folder to write GardenListening.bytes into")
    cli.add_argument("--check", action="store_true", help="rebuild twice and compare bytes")
    a = cli.parse_args()
    batches, dist = encode()
    if a.pack:
        print("wrote", write_pack(a.pack / (PACK + ".bytes"), batches))
    if a.check or not a.pack:
        with tempfile.TemporaryDirectory() as t:
            one = write_pack(Path(t)/"a.bytes", batches).read_bytes()
            two = write_pack(Path(t)/"b.bytes", encode()[0]).read_bytes()
        tris = {b["part"]: b["indices"].size//3 for b in batches}
        print(f"pack {len(one)} bytes, deterministic {one == two}, triangles {tris}, "
              f"travel {TRAVEL} m, max light-borrow distance {max(dist.values()):.3f} m")
        if one != two:
            raise SystemExit("non-deterministic pack")


if __name__ == "__main__":
    main()
