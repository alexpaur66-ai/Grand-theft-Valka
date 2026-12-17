#!/usr/bin/env python3
"""Derive the Jindřicha Plachty lay-by parking place from pinned PR data.

Reads PR #342 (ReturnParking, f584a5a) layout.json with `git show`, so no
other branch is checked out or changed. Writes place.json beside this file.
`--check` compares instead of writing.

Frame: game metres, +X east, +Z north, yaw clockwise from +Z (DriveModel).
"""
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN_PARKING = "f584a5a"          # PR #342 head
LAYOUT = "unity/Tools/Smichov/ReturnParking/layout.json"
# Design values, matching the three shipped places in ParkingPlaces.cs.
WIDTH, LENGTH = 2.2, 6.0
START_BEHIND, START_LEFT = 10.0, 2.41   # Radlická start offset: 10.0 m upstream, 2.41 m left of centre
PLAYER_HALF_WIDTH = 0.915               # DriveModel.HalfWidth, all three bodies
BODY_HALF_LENGTH = {"Gt": 2.12, "Crossover": 2.12, "Saloon": 2.15}   # DriveModel.ContactHalfLength


def git_show(rev, path):
    return subprocess.run(["git", "show", f"{rev}:{path}"], cwd=HERE, check=True,
                          capture_output=True).stdout


def derive(raw):
    layout = json.loads(raw)
    bay = layout["laybys"][0]
    cars = {round(c["station_m"], 2): c for c in layout["cars"]}
    behind = cars[bay["neighbour_stations_m"][0]]   # upstream (east), lower station
    ahead = cars[bay["neighbour_stations_m"][1]]    # downstream (west)
    yaw = behind["row"][4]
    assert yaw == ahead["row"][4]
    a = math.radians(yaw)
    f = (math.sin(a), math.cos(a))      # forward
    r = (math.cos(a), -math.sin(a))     # right (kerb side)
    def along(p): return p[0] * f[0] + p[1] * f[1]
    def side(p): return p[0] * r[0] + p[1] * r[1]
    bx, bz, bhw, bhl, _ = behind["row"]
    ax, az, ahw, ahl, _ = ahead["row"]
    rear_end = along((bx, bz)) + bhl        # front bumper of the car behind
    front_end = along((ax, az)) - ahl       # rear bumper of the car ahead
    clear = front_end - rear_end
    mid = (rear_end + front_end) / 2
    # Parked row line: both neighbours' centres share one kerb offset.
    row_side = (side((bx, bz)) + side((ax, az))) / 2
    kerb_side = row_side + (bhw + ahw) / 2 + layout["design_values"]["kerb_inset_m"]
    centre_side = kerb_side - WIDTH / 2     # long kerb edge of the place on the kerb line
    cx = mid * f[0] + centre_side * r[0]
    cz = mid * f[1] + centre_side * r[1]
    sx = cx - START_BEHIND * f[0] - START_LEFT * r[0]
    sz = cz - START_BEHIND * f[1] - START_LEFT * r[1]
    return {
        "id": "plachty-layby",
        "name": "Jindřicha Plachty lay-by",
        "x": round(cx, 3), "z": round(cz, 3), "yaw": yaw,
        "width": WIDTH, "length": LENGTH, "either_direction": False,
        "start": [round(sx, 3), round(sz, 3), yaw],
        "clear_kerb_m": round(clear, 3),
        "end_gap_to_parked_m": round((clear - LENGTH) / 2, 3),
        "slack_m": {k: {"side": round(WIDTH / 2 - PLAYER_HALF_WIDTH, 3), "end": round(LENGTH / 2 - v, 3)}
                    for k, v in BODY_HALF_LENGTH.items()},
        "neighbours": {"behind": {"station_m": behind["station_m"], "model": behind["model"]},
                       "ahead": {"station_m": ahead["station_m"], "model": ahead["model"]}},
        "osm_way": bay["osm_way"], "zone": bay["zone"], "street": bay["street"],
        "station_m": bay["station_m"],
        "source": f"PR #342 {PIN_PARKING} {LAYOUT} sha256 {hashlib.sha256(raw).hexdigest()}",
        "design_values": {"width_m": WIDTH, "length_m": LENGTH,
                          "start_behind_m": START_BEHIND, "start_left_m": START_LEFT},
        "legal_direction": "westbound only (one-way in OSM per PR #324); kerb on the right",
    }


def main():
    out = HERE / "place.json"
    text = json.dumps(derive(git_show(PIN_PARKING, LAYOUT)), ensure_ascii=False, indent=1) + "\n"
    if "--check" in sys.argv:
        ok = out.exists() and out.read_text(encoding="utf-8") == text
        print("place.json current" if ok else "place.json STALE")
        return 0 if ok else 1
    out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
