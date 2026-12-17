"""Derive the two wall-print slots from the committed flat packs.

The game draws each flat's photo mount as a separate two-triangle batch
(part "print") in Resources/Flats/<Flat>.bytes. This reads those exact
vertices, the walker's "use,print" stand point from <Flat>Plan.csv and,
as an independent cross-check, recomputes the same quad from the Flats
generator code (layout.py, shell.py, dressing.py). Nothing is baked.

    python3 -B unity/Tools/Photo/WallPrint/slots.py           # write slots.json
    python3 -B unity/Tools/Photo/WallPrint/slots.py --check   # compare
"""
import argparse
import gzip
import json
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
RES = UNITY / "Assets/PragueDrive/Resources/Flats"
FLATS = UNITY / "Tools/Flats"
OUT = HERE / "slots.json"

# Stable slot ids. Only these two strings are accepted by WallPrintRack.
SLOTS = (("hill.sofa", "Hill"), ("city.hall", "City"))


def read_pack(path):
    """PD01 pack reader (same layout as Tools/PhotoWalk/world.py)."""
    data = gzip.decompress(Path(path).read_bytes())
    magic, length = struct.unpack_from("<4sI", data)
    if magic != b"PD01":
        raise ValueError(f"{path} is not PD01")
    offset = 8 + length
    out = {}
    for item in json.loads(data[8:offset])["batches"]:
        nv, ni = item["nv"], item["ni"]
        p = np.frombuffer(data, "<f4", nv * 3, offset).reshape(-1, 3); offset += nv * 12
        n = np.frombuffer(data, "<f4", nv * 3, offset).reshape(-1, 3); offset += nv * 12
        uv = None
        if item["hasUV"]:
            uv = np.frombuffer(data, "<f4", nv * 2, offset).reshape(-1, 2); offset += nv * 8
        if item["hasColor"]:
            offset += nv * 4
        idx = np.frombuffer(data, "<u4", ni, offset).reshape(-1, 3); offset += ni * 4
        out.setdefault(item.get("part") or item["name"], []).append(dict(p=p, n=n, uv=uv, idx=idx))
    if offset != len(data):
        raise ValueError(f"Trailing data in {path}")
    return out


def batch_parts(path):
    data = gzip.decompress(Path(path).read_bytes())
    _, length = struct.unpack_from("<4sI", data)
    return [b.get("part") or b["name"] for b in json.loads(data[8:8 + length])["batches"]]


def generator_quad(name):
    """Recompute the mount quad from the Flats generator (no light bake)."""
    sys.path.insert(0, str(FLATS))
    import layout as L
    from shell import walls
    from dressing import furnish
    flat = {"Hill": L.HILL, "City": L.CITY}[name]
    room = L.Room(flat)
    walls(room)
    furnish(room)
    return (L.turn_vectors(room.print_plane, flat.yaw)
            + [flat.door[0], flat.floor, flat.door[1]])


def derive():
    slots = []
    for slot_id, name in SLOTS:
        pack = read_pack(RES / f"{name}.bytes")
        parts = batch_parts(RES / f"{name}.bytes")
        mounts = [b for b in read_pack(RES / f"{name}.bytes").get("print", [])]
        if len(mounts) != 1 or len(mounts[0]["p"]) != 4:
            raise ValueError(f"{name}: expected one four-vertex print mount, parts {parts}")
        m = mounts[0]
        p = m["p"].astype(np.float64)
        uv = m["uv"]
        # Corners by uv: (0,0) bottom-left, (0,1) top-left, (1,1), (1,0).
        def at(u, v):
            k = int(np.argmin(np.abs(uv[:, 0] - u) + np.abs(uv[:, 1] - v)))
            return p[k]
        bl, tl, tr, br = at(0, 0), at(0, 1), at(1, 1), at(1, 0)
        right, up = br - bl, tl - bl
        width, height = float(np.linalg.norm(right)), float(np.linalg.norm(up))
        normal = np.cross(up, right)
        normal /= np.linalg.norm(normal)
        drawn = m["n"][0].astype(np.float64)
        drift = float(np.abs(generator_quad(name) - p).max())
        use = [r.split(",") for r in (RES / f"{name}Plan.csv").read_text().splitlines()]
        door = next(r for r in use if r[0] == "door")
        stand = next(r for r in use if r[0] == "use" and r[1] == "print")
        # Plan rows are in the flat's local frame; convert like Flat.world.
        a, b = float(door[4]), float(door[5])
        dx, dz = float(door[2]), float(door[3])
        x, z = float(stand[2]), float(stand[3])
        stand_world = (dx - x * b - z * a, dz + x * a - z * b)
        centre = p.mean(axis=0)
        slots.append(dict(
            id=slot_id, flat=name,
            centre=[round(float(c), 4) for c in centre],
            right=[round(float(c), 5) for c in right / width],
            up=[round(float(c), 5) for c in up / height],
            normal=[round(float(c), 5) + 0.0 for c in normal],
            drawn_normal_dot=round(float(np.dot(normal, drawn)), 5),
            width_m=round(width, 4), height_m=round(height, 4),
            aspect=round(width / height, 4),
            centre_above_floor_m=round(float(centre[1]) - float(door[7]), 3),
            use_point_xz=[round(stand_world[0], 3), round(stand_world[1], 3)],
            use_point_to_mount_m=round(float(np.hypot(centre[0] - stand_world[0], centre[2] - stand_world[1])), 3),
            generator_max_drift_m=round(drift, 6),
        ))
    return dict(
        source="Derived from Resources/Flats/{Hill,City}.bytes part 'print' and {Hill,City}Plan.csv; "
               "cross-checked against Tools/Flats generator. Fictional interiors.",
        slots=slots)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    text = json.dumps(derive(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if OUT.read_text() != text:
            print("slots.json differs from a fresh derivation")
            return 1
        print("slots.json matches the committed packs")
        return 0
    OUT.write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
