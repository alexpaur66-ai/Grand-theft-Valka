#!/usr/bin/env python3
"""Bedside wall lamp and rocker switch for the Anděl flat (tasks 362–364).

Original design: a brass swing-arm sconce with a linen cone shade over the
right-hand pillow, and a single rocker switch on the back wall in the gap
between the bed and the radio console. Both sit in the City flat's local
frame from ``layout.py``: origin at the street door centre, +X to the right
as you enter, +Z into the house, +Y up from the floor, metres.

The pieces go into their own small pack so ``Flats/City.bytes`` and its
Blender light bake stay untouched. Each lamp vertex borrows the baked
light transfer of the nearest back-wall vertex of the existing pack, so it
reads the same window, ceiling and ambient light as the plaster behind it.
The shade uses material kind 17, a new glow that follows the lamp switch.

    python3 -B unity/Tools/Flats/CityLamp/lamp.py --pack unity/Assets/PragueDrive/Resources/Flats
    python3 -B unity/Tools/Flats/CityLamp/lamp.py --check
"""
import argparse
import gzip
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
FLATS = HERE.parent
sys.path.insert(0, str(FLATS))
from layout import CITY, RES, SWATCHES, turn_vectors  # noqa: E402
from mesh import Mesh  # noqa: E402

KIND = 17                       # new: glow that follows the bedside lamp
assert len(SWATCHES) == KIND, "material kind 17 must stay free"

BACK = CITY.back                # 8.75, inner face of the bedroom's back wall
BRASS = "#b69058"               # joinery.BRASS
LINEN = "#efe2c4"
LINEN_IN = "#f6e7c2"
SWITCH = "#fff0d3"              # same ceramic tint as the door rockers (shell.door)
PLATE = "#997d59"

# Sconce: wall plate centre, shade axis and bulb (local metres).
PLATE_C = (-1.93, 1.44, BACK - .011)
SHADE_C = (-1.93, 1.36, BACK - .205)  # centre of the open shade bottom
SHADE_H = .14
SIDES = 20
SHADE_R = (.092, .062)                # bottom and top radius
BULB = (-1.93, 1.42, BACK - .205)
# Rocker switch on the bedroom face of the partition (dressing.city_flat,
# z 5.12–5.28, open end at x = -1.165), beside the opening from the living
# room. Height and rocker size copy the door switch pair in shell.door.
PARTITION = 5.28
SWITCH_C = (-1.32, 1.14, PARTITION)
SWITCH_PLATE = (.078, .086, .010)
ROCKER = (.048, .062, .012)
ACTION = (SWITCH_C[0], SWITCH_C[2] + .02)   # interaction point in plan (x, z)


def build():
    """Return a Mesh with the sconce, shade and switch in City local metres."""
    m = Mesh()
    x, y, z = PLATE_C
    # Round wall plate, short knuckle and a two-part arm to the shade ring.
    m.rod((x, y, BACK), (x, y, BACK - .022), .048, BRASS, "metal", 16)
    m.rod((x, y, BACK - .022), (x, y, BACK - .05), .014, BRASS, "metal", 10)
    m.rod((x, y, BACK - .05), (x, y + .03, BACK - .16), .007, BRASS, "metal", 8)
    sx, sy, sz = SHADE_C
    top = sy + SHADE_H
    m.rod((x, y + .03, BACK - .16), (sx, top + .012, sz), .007, BRASS, "metal", 8)
    m.rod((sx, top + .012, sz), (sx, top - .03, sz), .014, BRASS, "metal", 10)   # lamp holder
    # A frosted bulb plugs into the holder. Two spokes carry the top ring.
    m.oval(BULB, (.031, .055, .031), "#fff7e6", "glow")
    for side in (-1, 1):
        m.rod((sx + side * .012, top, sz), (sx + side * SHADE_R[1], top, sz),
              .0015, BRASS, "metal", 4)
    _open_cone(m, (sx, sy, sz), top)
    for yy, r in ((sy, SHADE_R[0]), (top, SHADE_R[1])):
        _rim(m, sx, yy, sz, r)
    # Switch: plate flush on the plaster, one rocker, small pilot dot.
    cx, cy, cz = SWITCH_C
    m.box((cx, cy, cz + SWITCH_PLATE[2] / 2), SWITCH_PLATE, PLATE, "metal", radius=.004)
    m.box((cx, cy, cz + SWITCH_PLATE[2] + ROCKER[2] / 2), ROCKER, SWITCH, "ceramic", radius=.005)
    m.box((cx, cy - .021, cz + SWITCH_PLATE[2] + ROCKER[2] + .001), (.006, .006, .002), "#d0612e", "glow")
    return m


def _rim(m, x, y, z, radius):
    """Fold a 4 mm thick brass band around the fabric, keeping the aperture open."""
    from math import cos, sin, tau

    def section(i):
        angle = tau * (i % SIDES) / SIDES
        return [(x + r * cos(angle), y + h, z + r * sin(angle))
                for r, h in ((radius + .002, -.004), (radius + .002, .004),
                             (radius - .002, .004), (radius - .002, -.004))]

    for i in range(SIDES):
        a, b = section(i), section(i + 1)
        for j in range(4):
            k = (j + 1) % 4
            m.face((a[j], a[k], b[k], b[j]), BRASS, "metal")


def _open_cone(m, base, top):
    """Two-sided open cone wall, so the inside of the shade is visible from below."""
    from math import cos, sin, tau
    sx, sy, sz = base
    r0, r1 = SHADE_R
    n = SIDES
    for i in range(n):
        a0, a1 = tau * i / n, tau * (i + 1) / n
        q = [(sx + r0 * cos(a0), sy, sz + r0 * sin(a0)), (sx + r0 * cos(a1), sy, sz + r0 * sin(a1)),
             (sx + r1 * cos(a1), top, sz + r1 * sin(a1)), (sx + r1 * cos(a0), top, sz + r1 * sin(a0))]
        # Mesh.face orients by the given winding; add both sides of the fabric.
        for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
            m.face(tri, LINEN_IN, "glow")
            m.face(tri[::-1], LINEN, "glow")


def read_pack(path):
    """Read a PD01 pack (Tools/Smichov/geometry.write_pack) into dicts."""
    raw = gzip.decompress(Path(path).read_bytes())
    magic, size = struct.unpack_from("<4sI", raw)
    assert magic == b"PD01"
    head = json.loads(raw[8:8 + size])
    at, out = 8 + size, []
    for b in head["batches"]:
        nv, ni = b["nv"], b["ni"]
        item = dict(b)

        def take(dtype, count, width):
            nonlocal at
            a = np.frombuffer(raw, dtype, count * width, at).reshape(count, width) if width else \
                np.frombuffer(raw, dtype, count, at)
            at += a.nbytes
            return a
        item["positions"] = take("<f4", nv, 3)
        item["normals"] = take("<f4", nv, 3)
        if b["hasUV"]:
            item["uvs"] = take("<f4", nv, 2)
        if b["hasColor"]:
            item["colors"] = take("u1", nv, 4)
        item["indices"] = take("<u4", ni, 0)
        out.append(item)
    assert at == len(raw)
    return out


def write_pack(filename, meshes):
    """PD01 writer, byte-compatible with Tools/Smichov/geometry.write_pack.

    Copied so this tool runs without the district's Shapely dependency.
    """
    header, chunks = [], []
    for m in meshes:
        points = np.asarray(m["positions"], "<f4").reshape(-1, 3)
        normal = np.asarray(m["normals"], "<f4").reshape(-1, 3)
        index = np.asarray(m["indices"]).reshape(-1)
        uv, color = m.get("uvs"), m.get("colors")
        header.append(dict(name=m["name"], part=m.get("part", "static"), texture="", mode=m["mode"],
                           doubleSided=False, smoothness=.24, metallic=0.0, nv=len(points),
                           ni=len(index), hasUV=uv is not None, hasColor=color is not None))
        chunks += [points.tobytes(), normal.tobytes()]
        if uv is not None:
            chunks.append(np.asarray(uv, "<f4").reshape(-1, 2).tobytes())
        if color is not None:
            chunks.append(np.asarray(color).reshape(-1, 4).astype("u1").tobytes())
        chunks.append(index.astype("<u4").tobytes())
    desc = json.dumps({"batches": header}, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    file = Path(filename)
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("wb") as out, gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0, compresslevel=7) as s:
        s.write(struct.pack("<4sI", b"PD01", len(desc)))
        s.write(desc)
        for chunk in chunks:
            s.write(chunk)
    return file


def to_local(world):
    """District metres of the City pack back to the flat's local frame."""
    f = CITY
    w = np.asarray(world, float) - [f.door[0], f.floor, f.door[1]]
    return turn_vectors(w, -f.yaw)


def room_transfer(pack=RES / "City.bytes"):
    """Local positions, normals and the four baked channels of the room draw."""
    room = next(b for b in read_pack(pack) if b["part"] == "City")
    uv = room["uvs"].astype(np.int64)
    rgba = np.column_stack((uv[:, 0] % 256, uv[:, 0] // 256, uv[:, 1] % 256, uv[:, 1] // 256))
    return to_local(room["positions"]), turn_vectors(room["normals"], -CITY.yaw), rgba.astype(np.uint8)


def borrowed_transfer(points, pack=RES / "City.bytes"):
    """Baked RGBA of the nearest plaster vertex on the wall each point hangs on.

    Points within 0.4 m of the back wall borrow from the back wall, the
    rest from the bedroom face of the partition.
    """
    p, n, t = room_transfer(pack)
    pts = np.asarray(points, float)
    back = (np.abs(p[:, 2] - BACK) < .002) & (n[:, 2] < -.99) & (p[:, 0] > -3.0) & (p[:, 0] < -1.0)
    part = (np.abs(p[:, 2] - PARTITION) < .002) & (n[:, 2] > .99) & (p[:, 0] > -2.0) & (p[:, 0] < -1.165)
    rgba, dist = np.zeros((len(pts), 4), np.uint8), np.zeros(len(pts))
    for mask, sel in ((back, pts[:, 2] > BACK - .4), (part, pts[:, 2] <= BACK - .4)):
        if not sel.any():
            continue
        wp, wt = p[mask], t[mask]
        d = ((pts[sel][:, None, [0, 1]] - wp[None, :, [0, 1]]) ** 2).sum(-1)
        pick = d.argmin(1)
        rgba[sel], dist[sel] = wt[pick], np.sqrt(d[np.arange(len(pick)), pick])
    return rgba, dist


def encode():
    m = build()
    p = np.asarray(m.vertices, float)
    n = np.asarray(m.normals, float)
    # Shade and pilot dot glow with the bedside switch (kind 17), not the pendants (7).
    kinds = np.array([KIND if k == "glow" else SWATCHES.index(k) for k in m.materials], np.uint8)
    transfer, _ = borrowed_transfer(p)
    uv = transfer[:, ::2].astype(float) + transfer[:, 1::2] * 256.
    f = CITY
    world = turn_vectors(p, f.yaw) + [f.door[0], f.floor, f.door[1]]
    colors = np.column_stack((np.array(m.colors, np.uint8), kinds))
    return dict(name="flat", part="citylamp", mode="unlit", positions=world,
                normals=turn_vectors(n, f.yaw), colors=colors, uvs=uv,
                indices=np.asarray(m.triangles, np.int64)), m


def main():
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--pack", type=Path, help="folder to write CityLamp.bytes into")
    cli.add_argument("--check", action="store_true", help="rebuild and compare with the committed pack")
    a = cli.parse_args()
    art, m = encode()
    print(f"CityLamp: {len(art['positions'])} vertices, {len(art['indices'])} triangles")
    if a.pack:
        print("wrote", write_pack(a.pack / "CityLamp.bytes", [art]))
    if a.check:
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            fresh = write_pack(Path(t) / "CityLamp.bytes", [art]).read_bytes()
        committed = RES / "CityLamp.bytes"
        if not committed.exists():
            raise SystemExit("Resources/Flats/CityLamp.bytes not integrated yet")
        if committed.read_bytes() != fresh:
            raise SystemExit("Regenerate CityLamp.bytes")
        print("CityLamp.bytes matches")


if __name__ == "__main__":
    main()
