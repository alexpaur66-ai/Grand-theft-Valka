"""Anchored installer for the parking memory (tasks 398–400). Not applied by this PR.

python3 -B unity/Tools/ParkingMemory/install.py            # dry run: report anchors, write nothing
python3 -B unity/Tools/ParkingMemory/install.py --apply    # write into unity/Assets
python3 -B unity/Tools/ParkingMemory/install.py --root DIR # act on another checkout (the tests use a temp copy)

Every anchor must match exactly once in the file as it is now, or nothing is
written. Made against main a845ffa. After --apply, run
`python3 unity/Tools/metadata.py` for the two new .cs.meta files.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAME = "unity/Assets/PragueDrive/Runtime/PragueGame.cs"
COPIES = {
    HERE / "Runtime/ParkingMemory.cs": "unity/Assets/PragueDrive/Parking/ParkingMemory.cs",
    HERE / "integration/PragueGame.ParkingMemory.cs": "unity/Assets/PragueDrive/Runtime/PragueGame.ParkingMemory.cs",
}
EDITS = [
    ("restore the remembered spot at start",
     "                            ResetTo(Map.Starts[0]);\n                            rig.Opening(Ride);\n",
     "                            if (!RestoreParkedCar()) ResetTo(Map.Starts[0]);\n                            rig.Opening(Ride);\n"),
    ("time a settled stop after each drive step",
     "                Trip += Mathf.Abs(Car.Speed) * dt;\n",
     "                Trip += Mathf.Abs(Car.Speed) * dt;\n                TrackParkedStill(dt);\n"),
    ("remember the spot after a successful exit",
     "                PlaceCar(false, false);\n                ChallengeExit();\n",
     "                PlaceCar(false, false);\n                ChallengeExit();\n                RememberParkedCar();\n"),
]


def plan(root: Path):
    game = root / GAME
    text = game.read_text(encoding="utf-8")
    report = []
    for label, old, new in EDITS:
        count = text.count(old)
        report.append((label, count))
        if count == 1:
            text = text.replace(old, new)
    clashes = [dst for dst in COPIES.values() if (root / dst).exists()]
    return text, report, clashes


def main(argv=None):
    cli = argparse.ArgumentParser()
    cli.add_argument("--apply", action="store_true")
    cli.add_argument("--root", type=Path, default=HERE.parents[2])
    args = cli.parse_args(argv)
    text, report, clashes = plan(args.root)
    for label, count in report:
        print(f"{'ok ' if count == 1 else 'BAD'} {count} match(es): {label}")
    for dst in clashes:
        print(f"BAD already exists: {dst}")
    if any(count != 1 for _, count in report) or clashes:
        print("nothing written")
        return 1
    if not args.apply:
        print("dry run: nothing written")
        return 0
    (args.root / GAME).write_text(text, encoding="utf-8", newline="\n")
    for src, dst in COPIES.items():
        shutil.copyfile(src, args.root / dst)
    print("applied 3 edits and 2 new files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
