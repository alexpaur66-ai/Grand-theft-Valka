#!/usr/bin/env python3
"""Install the Na Konvářce kettle (tasks 497-499) into a checkout.

Dry run by default: lists each anchored edit and its match count and writes
nothing. With --apply it copies the two runtime files, writes the pack with
kettle.py and makes the edits below. Every anchor must match exactly once or
nothing is written; a second run and CRLF files are refused.

    python3 -B unity/Tools/Flats/HillBreakfast/install.py [--root DIR] [--apply]
    python3 -B unity/Tools/metadata.py --write      # .meta for the new files
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MARK = "kettle.Owns(Inside)"

# (file, anchor, replacement). Anchors are whole lines so they cannot land
# inside another statement.
EDITS = (
    ("unity/Assets/PragueDrive/Runtime/FlatView.cs",
     "            if (vent.Owns(Inside)) return vent.Prompt;\n",
     "            if (vent.Owns(Inside)) return vent.Prompt;\n"
     "            if (kettle.Owns(Inside)) return kettle.Prompt;\n"),
    ("unity/Assets/PragueDrive/Runtime/FlatView.cs",
     "                if (vent.Owns(Inside)) return vent.Toggle();\n",
     "                if (vent.Owns(Inside)) return vent.Toggle();\n"
     "                if (kettle.Owns(Inside)) return kettle.Toggle();\n"),
    ("unity/Assets/PragueDrive/Runtime/FlatView.cs",
     '"Try the window cord, reading lamp, record player or picture frame"',
     '"Try the window cord, kettle, reading lamp, record player or picture frame"'),
    ("unity/Assets/PragueDrive/Runtime/FlatView.cs",
     "                if (place == visit.Hill) LoadVent(room.Root);\n",
     "                if (place == visit.Hill)\n"
     "                {\n"
     "                    LoadKettle(room.Root);\n"
     "                    LoadVent(room.Root);\n"
     "                }\n"),
    ("unity/Assets/PragueDrive/Runtime/FlatView.cs",
     "            ShowVent(cue);\n",
     "            ShowVent(cue);\n"
     "            ShowKettle(kettle.Step(dt));\n"),
    ("unity/Assets/PragueDrive/Runtime/FlatView.cs",
     "                if (latch) latch.Stop();\n",
     "                if (latch) latch.Stop();\n"
     "                StopKettle();\n"),
    ("unity/Assets/PragueDrive/Runtime/FlatView.cs",
     "            DisposeVent();\n",
     "            DisposeVent();\n"
     "            DisposeKettle();\n"),
    ("unity/Assets/PragueDrive/Runtime/FlatView.GardenVent.cs",
     "            if (!latch || Inside != visit.Hill) return;\n",
     "            MixKettle(volume, levels, paused);\n"
     "            if (!latch || Inside != visit.Hill) return;\n"),
    # The PhotoLoop Unity shim gains the three AudioSource members the kettle
    # loop uses. The kettle loads before the vent so AudioSource.Last, which
    # PhotoLoop reads as the latch, is still the latch.
    ("unity/Checks/PhotoLoop/UnityShim.cs",
     "        internal void Stop() { paused = false; LastCue = null; }\n",
     "        internal void Stop() { paused = false; LastCue = null; }\n"
     "        internal bool loop;\n"
     "        internal AudioClip clip;\n"
     "        internal void Play() { if (!paused) LastCue = clip; }\n"),
    ("unity/Checks/PhotoLoop/PhotoLoop.csproj",
     '    <Compile Include="$(Game)/Flats/GardenVent.cs;$(Game)/Sound/MixLevels.cs;$(Game)/Runtime/FlatView.GardenVent.cs"/>\n',
     '    <Compile Include="$(Game)/Flats/GardenVent.cs;$(Game)/Sound/MixLevels.cs;$(Game)/Runtime/FlatView.GardenVent.cs"/>\n'
     '    <Compile Include="$(Game)/Flats/HillKettle.cs;$(Game)/Runtime/FlatView.HillKettle.cs"/>\n'),
)
COPIES = (
    ("Runtime/HillKettle.cs", "unity/Assets/PragueDrive/Flats/HillKettle.cs"),
    ("Runtime/FlatView.HillKettle.cs", "unity/Assets/PragueDrive/Runtime/FlatView.HillKettle.cs"),
)
PACK_DIR = "unity/Assets/PragueDrive/Resources/Flats"


def plan(root):
    texts, problems = {}, []
    for rel, anchor, _ in EDITS:
        path = root / rel
        if rel not in texts:
            raw = path.read_bytes()
            if b"\r\n" in raw:
                problems.append(f"{rel}: CRLF line endings, refusing")
            texts[rel] = raw.decode("utf-8")
        n = texts[rel].count(anchor)
        print(f"{rel}: anchor {anchor.strip()[:60]!r} matches {n}")
        if n != 1:
            problems.append(f"{rel}: anchor matched {n} times, expected 1")
    if MARK in texts.get(EDITS[0][0], ""):
        problems.append("already installed")
    for _, dest in COPIES:
        if (root / dest).exists():
            problems.append(f"{dest} already exists")
    return texts, problems


def main():
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--root", type=Path, default=HERE.parents[3])
    cli.add_argument("--apply", action="store_true")
    a = cli.parse_args()
    root = a.root.resolve()
    texts, problems = plan(root)
    if problems:
        for p in problems:
            print("REFUSED:", p)
        return 1
    if not a.apply:
        print(f"dry run: {len(EDITS)} edits and {len(COPIES)} copies would apply; nothing written")
        return 0
    for rel, anchor, new in EDITS:
        texts[rel] = texts[rel].replace(anchor, new, 1)
    for rel, text in texts.items():
        (root / rel).write_text(text, encoding="utf-8", newline="")
    for src, dest in COPIES:
        shutil.copyfile(HERE / src, root / dest)
    subprocess.run([sys.executable, "-B", str(root / "unity/Tools/Flats/HillBreakfast/kettle.py"),
                    "--pack", str(root / PACK_DIR)], check=True)
    print(f"applied {len(EDITS)} edits, copied {len(COPIES)} files, wrote {PACK_DIR}/HillBreakfast.bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
