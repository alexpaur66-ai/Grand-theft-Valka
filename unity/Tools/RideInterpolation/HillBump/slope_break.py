#!/usr/bin/env python3
"""Is the ground under the crossover's rear-right wheel at route metre 2307.4 a real slope break?

Reads the shipped ground pack (Resources/Smichov/Ground.bytes) and lists the
triangles crossed by the rear-right wheel centre path that the HillBump replay
recorded, with the slope of each along the direction of travel. With
--lidar PRAH73.laz (ČÚZK DMR 5G, sheet PRAH73) it samples the same line on a
linear TIN of the lidar ground points, using HillHeights' game-to-S-JTSK
transform, and removes the median height offset (game heights are local).

  python3 -I slope_break.py              # mesh only, prints and checks slope-break.json
  python3 -I slope_break.py --lidar /path/PRAH73.laz --write
Needs numpy; the lidar step also needs laspy with lazrs, scipy and pyproj.
"""
import gzip
import json
import pathlib
import struct
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GROUND = ROOT / "unity/Assets/PragueDrive/Resources/Smichov/Ground.bytes"
OUT = HERE / "slope-break.json"
# Rear-right wheel centre, outbound crossover at 200 Hz (Program.csx trace),
# 0.35 s before the peak and at the moment the rigid stop releases.
START = np.array([-83.40, -1859.75])
TRAVEL = np.array([-0.30, -0.954]) / np.hypot(0.30, 0.954)
STATIONS = [round(-1.5 + 0.25 * i, 2) for i in range(17)]


def triangles():
    data = gzip.decompress(GROUND.read_bytes())
    assert data[:4] == b"PG01"
    groups, _ = struct.unpack_from("<ii", data, 4)
    offset, parts, kinds = 12, [], []
    for _ in range(groups):
        kind = data[offset]
        n = struct.unpack_from("<i", data, offset + 1)[0]
        offset += 5
        parts.append(np.frombuffer(data, "<f4", 9 * n, offset).reshape(n, 3, 3).astype(float))
        kinds += [kind] * n
        offset += 36 * n
    return np.concatenate(parts), np.array(kinds)


def locate(tris, x, z):
    p = tris[:, :, [0, 2]]
    a, b, c = p[:, 0], p[:, 1], p[:, 2]
    v0, v1, v2 = c - a, b - a, np.array([x, z]) - a
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    den[den == 0] = 1e-12
    u = (d11 * d20 - d01 * d21) / den
    v = (d00 * d21 - d01 * d20) / den
    hit = np.where((u >= -1e-5) & (v >= -1e-5) & (u + v <= 1 + 1e-5))[0]
    i = int(hit[0])
    t = tris[i]
    return i, float(t[0, 1] + u[i] * (t[2, 1] - t[0, 1]) + v[i] * (t[1, 1] - t[0, 1]))


def slope_along(tri):
    n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
    n /= np.linalg.norm(n)
    return float(-(n[0] * TRAVEL[0] + n[2] * TRAVEL[1]) / n[1])


def main():
    tris, kinds = triangles()
    rows, crossed = [], []
    for along in STATIONS:
        x, z = START + along * TRAVEL
        i, h = locate(tris, x, z)
        if i not in crossed:
            crossed.append(i)
        rows.append({"along_m": along, "x": round(float(x), 3), "z": round(float(z), 3), "triangle": i, "game_y": round(h, 4)})
    result = {
        "path": "rear-right wheel centre, outbound crossover, route metre about 2306-2309",
        "triangles": [{"index": i, "surface_kind": int(kinds[i]), "vertices": np.round(tris[i], 3).tolist(),
                       "slope_along_pct": round(100 * slope_along(tris[i]), 2)} for i in crossed],
        "samples": rows,
    }
    if "--lidar" in sys.argv:
        sys.path.insert(0, str(ROOT / "unity/Tools/HillHeights"))
        import laspy
        from scipy.interpolate import LinearNDInterpolator
        from hill_heights import to_czech
        las = laspy.read(sys.argv[sys.argv.index("--lidar") + 1])
        pts = np.column_stack([las.x, las.y, las.z])
        centre = to_czech(np.array([START + 0.5 * TRAVEL]))[0]
        near = pts[np.hypot(pts[:, 0] - centre[0], pts[:, 1] - centre[1]) < 12]
        tin = LinearNDInterpolator(near[:, :2], near[:, 2])
        xy = to_czech(np.array([[r["x"], r["z"]] for r in rows]))
        lidar = np.array([float(tin(p[0], p[1])) for p in xy])
        offset = float(np.median(lidar - np.array([r["game_y"] for r in rows])))
        for r, l in zip(rows, lidar):
            r["lidar_y_local"] = round(l - offset, 4)
        result["lidar"] = {"sheet": "PRAH73 (ČÚZK DMR 5G)", "points_within_12_m": int(len(near)),
                           "median_offset_m": round(offset, 3)}
    for a, b in zip(rows, rows[1:]):
        step = b["along_m"] - a["along_m"]
        b["game_slope_pct"] = round(100 * (b["game_y"] - a["game_y"]) / step, 1)
        if "lidar_y_local" in b:
            b["lidar_slope_pct"] = round(100 * (b["lidar_y_local"] - a["lidar_y_local"]) / step, 1)
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if "--write" in sys.argv:
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT.name}")
    else:
        stored = json.loads(OUT.read_text(encoding="utf-8"))
        for key in ("triangles",):
            if stored[key] != json.loads(text)[key]:
                sys.exit(f"slope-break.json is stale ({key}); rerun with --lidar ... --write")
        for s, r in zip(stored["samples"], json.loads(text)["samples"]):
            if s["game_y"] != r["game_y"] or s["triangle"] != r["triangle"]:
                sys.exit("slope-break.json is stale (samples); rerun with --lidar ... --write")
        print("mesh part of slope-break.json is current")
    for t in result["triangles"]:
        print(f"  triangle {t['index']}: {t['slope_along_pct']:5.2f} % along travel")


if __name__ == "__main__":
    main()
