#!/usr/bin/env python3
"""Anchored installer for the SurfaceTravel rolling layer (tasks 425-427).

Dry run by default. With --apply it copies SurfaceTravel.cs into
unity/Assets/PragueDrive/Sound/ and makes the edits below. Every anchor must
match exactly once in a file with LF line endings, or nothing is written.
A second run is refused. Run unity/Tools/metadata.py afterwards for the .meta.

    python3 unity/Tools/Soundscape/SurfaceTravel/install.py [--root DIR] [--apply]
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = "SurfaceTravel"

# (file, anchor, replacement). Each anchor must occur exactly once.
EDITS = [
    ("unity/Assets/PragueDrive/Simulation/DriveRide.cs",
     "        Func<float, float, DriveSurface> sample;\n",
     "        /// <summary>Material under one wheel centre (front left, front right, rear left, rear right).</summary>\n"
     "        public DriveSurfaceKind WheelSurface(int index) => materials[index & 3];\n\n"
     "        Func<float, float, DriveSurface> sample;\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "        public RailFrame Rails;\n",
     "        public RailFrame Rails;\n        public SurfaceContact Travel;\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "                Gravel = car.SurfaceWeight(DriveSurfaceKind.Gravel)\n",
     "                Gravel = car.SurfaceWeight(DriveSurfaceKind.Gravel),\n"
     "                Travel = SurfaceContact.From(car)\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "        readonly RailTyreSound railTyres;\n",
     "        readonly RailTyreSound railTyres;\n        readonly SurfaceTravel travel;\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "            railTyres = new RailTyreSound(sampleRate);\n",
     "            railTyres = new RailTyreSound(sampleRate);\n            travel = new SurfaceTravel(sampleRate);\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "                ShowerField.RoadWetness(target.Rain, target.RainRoadCover), target.Crossover, muted);\n",
     "                ShowerField.RoadWetness(target.Rain, target.RainRoadCover), target.Crossover, muted);\n"
     "            travel.Prepare(in target.Travel, in target.Rails, target.Speed,\n"
     "                ShowerField.RoadWetness(target.Rain, target.RainRoadCover), muted);\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "            if (railTyres.Active) railTyres.Mix(cabin, roadMix.Value, ref l, ref r);\n",
     "            if (railTyres.Active) railTyres.Mix(cabin, roadMix.Value, ref l, ref r);\n"
     "            travel.Mix(roadMix.Value, cabin, sealedCabin, ref l, ref r);\n"),
    # The per-wheel layer replaces the shared cobble and slab loops.
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "                return dc.High(tire + hiss + grit + joints) * volume;\n",
     "                return dc.High(tire + hiss + grit + s.travel.Legacy * joints) * volume;\n"),
    ("unity/Checks/Sound/Sound.csproj",
     '    <Compile Include="../../Assets/PragueDrive/Sound/RailTyreSound.cs" />\n',
     '    <Compile Include="../../Assets/PragueDrive/Sound/RailTyreSound.cs" />\n'
     '    <Compile Include="../../Assets/PragueDrive/Sound/SurfaceTravel.cs" />\n'),
]
SOURCE = "SurfaceTravel.cs"
TARGET = "unity/Assets/PragueDrive/Sound/SurfaceTravel.cs"


def plan(root):
    """Return (new_texts, problems). Never writes."""
    problems = []
    texts = {}
    if os.path.exists(os.path.join(root, TARGET)):
        problems.append(f"{TARGET} already exists: already installed")
    for path, anchor, _ in EDITS:
        full = os.path.join(root, path)
        if path not in texts:
            if not os.path.exists(full):
                problems.append(f"{path}: missing")
                texts[path] = None
                continue
            with open(full, "rb") as f:
                raw = f.read()
            if b"\r\n" in raw:
                problems.append(f"{path}: CRLF line endings")
            texts[path] = raw.decode("utf-8")
        text = texts[path]
        if text is None:
            continue
        n = text.count(anchor)
        if n != 1:
            problems.append(f"{path}: anchor found {n} times: {anchor.strip()[:70]}")
    if problems:
        return None, problems
    for path, anchor, replacement in EDITS:
        texts[path] = texts[path].replace(anchor, replacement, 1)
    return texts, []


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.abspath(os.path.join(HERE, "../../../..")))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    texts, problems = plan(args.root)
    if problems:
        for p in problems:
            print("refused:", p, file=sys.stderr)
        return 1
    for path, anchor, _ in EDITS:
        print(f"ok  {path}: 1 match  {anchor.strip()[:60]}")
    if not args.apply:
        print(f"dry run: {len(EDITS)} edits in {len(texts)} files plus {TARGET}; pass --apply to write")
        return 0
    for path, text in texts.items():
        with open(os.path.join(args.root, path), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    shutil.copyfile(os.path.join(HERE, SOURCE), os.path.join(args.root, TARGET))
    print(f"applied {len(EDITS)} edits and copied {TARGET}; now run unity/Tools/metadata.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
