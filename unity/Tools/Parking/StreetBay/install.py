#!/usr/bin/env python3
"""Anchored installer for StreetBay (tasks 503–505).

Part A, always: the optional precision park works in all three cars.
  * ParkingPlaces.cs   ParkingAttempt can be refitted to the current body.
  * DriveChallenges.cs parking is no longer GT-only; the hill run still is.
  * DrivePanel.Challenges.cs  "Use the Vltava GT" only for the hill run.
Part B, `--with-plachty`: adds the Jindřicha Plachty lay-by (place.json) as a
fourth place. It refuses unless the return street from PR #324 is present
(unity/Tools/Smichov/AndelReturn/contract.json), because on main that kerb
has no road surface yet.

Every anchor must match exactly once or nothing is written. Dry run by
default; --apply writes. A second run and CRLF files are refused.
Run from the repository root:  python3 unity/Tools/Parking/StreetBay/install.py --apply [--with-plachty]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARK = "StreetBay"

PLACES = "unity/Assets/PragueDrive/Parking/ParkingPlaces.cs"
CHALLENGES = "unity/Assets/PragueDrive/Runtime/DriveChallenges.cs"
PANEL = "unity/Assets/PragueDrive/Runtime/DrivePanel.Challenges.cs"

EDITS_A = [
    (PLACES,
     "        readonly float halfWidth, halfLength;\n",
     "        float halfWidth, halfLength;   // StreetBay: refitted when the player changes car\n"),
    (PLACES,
     "        public void ClearBest() { Reset(); Best = 0; Completions = 0; }\n",
     "        public void ClearBest() { Reset(); Best = 0; Completions = 0; }\n"
     "\n"
     "        /// <summary>StreetBay: measure against another body. A change restarts the attempt; the best stays.</summary>\n"
     "        public void Fit(float bodyHalfWidth, float bodyHalfLength)\n"
     "        {\n"
     "            if (bodyHalfWidth == halfWidth && bodyHalfLength == halfLength) return;\n"
     "            halfWidth = bodyHalfWidth;\n"
     "            halfLength = bodyHalfLength;\n"
     "            Reset();\n"
     "        }\n"),
    (CHALLENGES,
     "        internal bool RetryParking(DriveModel car)\n        {\n"
     "            if (!Available || Parking?.Stage != ParkingStage.Departed",
     "        internal bool RetryParking(DriveModel car)\n        {\n"
     "            if (Parking?.Stage != ParkingStage.Departed"),
    (CHALLENGES,
     "            if (!Available || paused || !(seconds > 0)) return false;\n"
     "            if (HillDriving)\n",
     "            if (paused || !(seconds > 0)) return false;   // StreetBay: parking in any car\n"
     "            if (Available && HillDriving)\n"),
    (CHALLENGES,
     "            if (park == null || onFoot) return false;\n",
     "            if (park == null || onFoot) return false;\n"
     "            park.Fit(DriveModel.HalfWidth, car.ContactHalfLength);\n"),
    (PANEL,
     "            if (!challenges.Available)\n            {\n",
     "            if (!challenges.Available && challenges.HillSelected)   // StreetBay: parking in any car\n            {\n"),
    (PANEL,
     "            if (!challenges.Available) return \"Use the Vltava GT for this challenge.\";\n"
     "            if (game.OnFoot) return \"Return to the GT to take part.\";\n",
     "            if (!challenges.Available && challenges.HillSelected) return \"Use the Vltava GT for this challenge.\";\n"
     "            if (game.OnFoot) return challenges.HillSelected ? \"Return to the GT to take part.\" : \"Return to the car to take part.\";\n"),
]


def edits_b():
    p = json.loads((HERE / "place.json").read_text(encoding="utf-8"))
    sx, sz, syaw = p["start"]
    entry = (
        f'            new ParkingPlace("{p["id"]}", "{p["name"]}",   // StreetBay, from place.json\n'
        f'                {p["x"]}f, {p["z"]}f, {p["yaw"]}f, {p["width"]}f, {p["length"]}f, false,\n'
        f'                {sx}f, {sz}f, {syaw}f,\n'
        '                "Westbound, pull alongside the parked car on your right, then reverse into the gap with the kerb on your right.",\n'
        f'                "Tools/Parking/StreetBay place.json (PR #342 lay-by, OSM way {p["osm_way"]})"),\n')
    sc03_tail = '                "Tools/Smichov/SouthCourt court.json bay SC03"),\n'
    return [
        (PLACES, sc03_tail, sc03_tail + entry),
        (PANEL, '            "pod-devinem-kerb" => "Pod Děvínem kerb",\n',
         '            "pod-devinem-kerb" => "Pod Děvínem kerb",\n'
         '            "plachty-layby" => "Jindřicha Plachty lay-by",   // StreetBay\n'),
    ]


def main(argv):
    root = Path.cwd()
    apply = "--apply" in argv
    plachty = "--with-plachty" in argv
    edits = list(EDITS_A)
    if plachty:
        if not (root / "unity/Tools/Smichov/AndelReturn/contract.json").exists():
            print("refused: --with-plachty needs the PR #324 return street in this tree")
            return 2
        edits += edits_b()
    texts = {}
    for path, old, new in edits:
        if path not in texts:
            raw = (root / path).read_bytes()
            if b"\r\n" in raw:
                print(f"refused: CRLF line endings in {path}")
                return 2
            texts[path] = raw.decode("utf-8")
        if MARK in texts[path] and path == PLACES and old == EDITS_A[0][1]:
            print("refused: StreetBay already installed")
            return 2
        n = texts[path].count(old)
        if n != 1:
            print(f"refused: anchor matched {n} times in {path}: {old.splitlines()[0].strip()[:70]}")
            return 2
        texts[path] = texts[path].replace(old, new)
    for path, text in texts.items():
        print(f"{'write' if apply else 'would write'} {path}")
        if apply:
            (root / path).write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(edits)} anchored edits{' applied' if apply else ' (dry run)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
