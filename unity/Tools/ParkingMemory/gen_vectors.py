"""Write vectors.json: the cases Check/Program.cs and the Python tests share.

python3 -B unity/Tools/ParkingMemory/gen_vectors.py          # rewrite vectors.json
python3 -B unity/Tools/ParkingMemory/gen_vectors.py --check  # fail if it would change
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import district as dm          # noqa: E402
import parking_memory as pm    # noqa: E402

# Poses come from repository data; the source of each is recorded with it.
SPOTS = [
    ("andel-radlicka-kerb", -200.07, -101.12, 171.3,
     "Assets/PragueDrive/Parking/ParkingPlaces.cs radlicka-kerb (Checks/Parking space at route station 311 m)"),
    ("andel-plzenska-on-track", -28.15, -7.27, 83.4,
     "Resources/Transit/Track.csv row 1091 (x -28.1500 rounded), heading along the track; route station 30.7 m"),
    ("konvarce-right-2216", 1.651, -1857.728, -65.445,
     "Tools/MotorPool/HillParking/candidates.csv station 2216.17 right, result fits (uphill heading)"),
    ("konvarce-pick-2211", 4.391, -1863.765, -65.445,
     "Tools/MotorPool/HillParking/picks.csv station 2211.17 left (a parked hatch is baked there)"),
    ("devin-kerb", -133.61, -1937.45, -55.3,
     "Assets/PragueDrive/Parking/ParkingPlaces.cs pod-devinem-kerb (route station 2542 m)"),
    ("domovy-sc03", -66.281, -409.438, 261.64,
     "Assets/PragueDrive/Parking/ParkingPlaces.cs domovy-sc03 (Tools/Smichov/SouthCourt bay SC03)"),
    ("radlicka-kerb-3m-kerbside", round(-200.07 + 3 * math.cos(math.radians(171.3)), 3),
     round(-101.12 - 3 * math.sin(math.radians(171.3)), 3), 171.3,
     "andel-radlicka-kerb moved 3 m to its right, towards the kerb (synthetic)"),
    ("east-edge", 330.0, -100.0, 0.0, "synthetic: 6 m from the east map edge"),
]


def sample_dict(s: pm.PlaceSample):
    d = asdict(s)
    return {k: (round(v, 4) if isinstance(v, float) and v != float("inf") else (1e9 if v == float("inf") else v))
            for k, v in d.items()}


def build():
    district = dm.District()
    key = district.key
    out = {"map_key": f"{key:08x}", "spots": [], "decode": [], "stop": [], "restore": [], "geometry": []}

    for name, x, z, yaw, source in SPOTS:
        row = {"name": name, "x": x, "z": z, "yaw": yaw, "source": source, "cars": []}
        for car in (0, 1):
            s = district.sample(car, x, z, yaw)
            row["cars"].append({"car": car, "sample": sample_dict(s), "verdict": pm.check_place(s)})
        out["spots"].append(row)

    # Records
    def rec(car, x, z, yaw, station, k=key):
        return pm.encode(pm.Spot(car, x, z, yaw, station, k))

    def resign(body):
        return f"{body};{pm.fnv1a(body):08x}"

    good = rec(0, -200.07, -101.12, 171.3, 305.5)
    cases = [
        ("valid GT at Radlická", good),
        ("valid crossover on Na Konvářce", rec(1, 1.651, -1857.728, -65.445, 2216.2)),
        ("negative zero is written as 0.00", rec(0, -0.001, -0.004, -0.01, 0.0)),
        ("empty", ""),
        ("truncated", good[:-3]),
        ("bad checksum", good[:-1] + ("0" if good[-1] != "0" else "1")),
        ("edited x, old checksum", good.replace("-200.07", "-201.07")),
        ("NaN, re-signed", resign(f"P1;0;NaN;-101.12;171.3;305.5;{key:08x}")),
        ("exponent, re-signed", resign(f"P1;0;-2e2;-101.12;171.3;305.5;{key:08x}")),
        ("infinity, re-signed", resign(f"P1;0;inf;-101.12;171.3;305.5;{key:08x}")),
        ("space, re-signed", resign(f"P1;0; -200.07;-101.12;171.3;305.5;{key:08x}")),
        ("outside the map, re-signed", resign(f"P1;0;999.00;-101.12;171.3;305.5;{key:08x}")),
        ("yaw out of range, re-signed", resign(f"P1;0;-200.07;-101.12;400.0;305.5;{key:08x}")),
        ("unknown car 2 (saloon), re-signed", resign(f"P1;2;-200.07;-101.12;171.3;305.5;{key:08x}")),
        ("future version", "P2;0;-200.07;-101.12;171.3;305.5;" + f"{key:08x};00000000"),
        ("extra field, re-signed", resign(f"P1;0;-200.07;-101.12;171.3;305.5;{key:08x};9")),
        ("too long", good + ";" + "0" * (pm.MAX_LENGTH - len(good))),
        ("non-ASCII", good.replace("P1", "P\u00b9")),
        ("upper-case hex", good.upper().replace("P1", "P1")),
        ("leading space", " " + good),
    ]
    for label, text in cases:
        verdict, spot = pm.decode(text)
        out["decode"].append({"label": label, "text": text, "verdict": verdict,
                              "spot": None if spot is None else asdict(spot)})

    stops = [
        ("seated, still 1.2 s, handbrake", pm.StopSample(True, 0, 0.0, 1.2, True)),
        ("crossover, creeping 0.04 m/s", pm.StopSample(True, 1, 0.04, 3.0, True)),
        ("rolling 0.3 m/s", pm.StopSample(True, 0, 0.3, 3.0, True)),
        ("reversing -0.2 m/s", pm.StopSample(True, 0, -0.2, 3.0, True)),
        ("still 0.5 s", pm.StopSample(True, 0, 0.0, 0.5, True)),
        ("no handbrake", pm.StopSample(True, 0, 0.0, 3.0, False)),
        ("on foot", pm.StopSample(False, 0, 0.0, 3.0, True)),
        ("NaN speed", pm.StopSample(True, 0, float("nan"), 3.0, True)),
        ("NaN still time", pm.StopSample(True, 0, 0.0, float("nan"), True)),
        ("car 2", pm.StopSample(True, 2, 0.0, 3.0, True)),
    ]
    for label, s in stops:
        d = asdict(s)
        d = {k: ("NaN" if isinstance(v, float) and v != v else v) for k, v in d.items()}
        out["stop"].append({"label": label, "sample": d, "verdict": pm.check_stop(s)})

    # Restores at real spots, with the district as baked and with a changed road table.
    lines = district.route.text.replace("\r", "").splitlines()
    first = float(lines[4].split(",")[0])
    moved = [lines[0]] + [",".join([f"{float(r.split(',')[0]) - first:.3f}"] + r.split(",")[1:]) for r in lines[4:]]
    changed = dm.District(dm.Route(text="\n".join(moved) + "\n"))
    renamed = dm.District(dm.Route(text=district.route.text.replace("Pod Děvínem", "Pod Devinem")))
    hatch = (1.651, -1857.728, 0.9, 1.95, -65.445)   # synthetic car box placed on the Na Konvářce spot
    restores = [
        ("GT at Radlická, unchanged", 0, -200.07, -101.12, 171.3, district, 3, ()),
        ("crossover on Na Konvářce, unchanged", 1, 1.651, -1857.728, -65.445, district, 3, ()),
        ("GT at Pod Děvínem, unchanged", 0, -133.61, -1937.45, -55.3, district, 3, ()),
        ("crossover saved but unavailable now", 1, 1.651, -1857.728, -65.445, district, 1, ()),
        ("Na Konvářce spot now taken by another car", 0, 1.651, -1857.728, -65.445, district, 3, (hatch,)),
        ("route re-based: stations shift", 0, -200.07, -101.12, 171.3, changed, 3, ()),
        ("route renamed elsewhere: same stations", 1, 1.651, -1857.728, -65.445, renamed, 3, ()),
        ("record on a tram track", 0, -28.15, -7.27, 83.4, district, 3, ()),
    ]
    for label, car, x, z, yaw, now, available, extra in restores:
        station = district.route.closest(x, z)[0]
        text = rec(car, x, z, yaw, station)
        verdict, spot = pm.decode(text)
        s = now.sample(car, spot.x, spot.z, spot.yaw, extra)
        out["restore"].append({
            "label": label, "text": text, "current_key": f"{now.key:08x}", "available": available,
            "sample": sample_dict(s), "extra_obstacles": [list(e) for e in extra],
            "verdict": pm.check_restore(spot, now.key, available, s),
        })

    geometry = [
        (0, 0, 0.9, 2, 0, 3, 0, 0.9, 2, 0),
        (0, 0, 0.9, 2, 0, 0, 5, 0.9, 2, 0),
        (0, 0, 0.9, 2, 30, 1, 1, 0.5, 0.5, -15),
        (10, -5, 0.915, 2.12, 171.3, 12.5, -6, 1, 2.3, 80),
    ]
    for g in geometry:
        out["geometry"].append({"boxes": list(g), "gap": round(pm.box_gap(*g), 5)})
    out["rail"] = [{"pose": [0, 0, 0], "track": [[-10, 2.5], [10, 2.5]], "gap": round(pm.rail_gap(0, 0, 0, [([-10, 10], [2.5, 2.5])]), 5)},
                   {"pose": [0, 0, 90], "track": [[-10, 2.5], [10, 2.5]], "gap": round(pm.rail_gap(0, 0, 90, [([-10, 10], [2.5, 2.5])]), 5)}]
    return out


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    text = json.dumps(build(), ensure_ascii=False, indent=1) + "\n"
    path = HERE / "vectors.json"
    if args.check:
        if path.read_text(encoding="utf-8") != text:
            sys.exit("vectors.json is out of date")
        print("vectors.json current")
        return
    path.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
