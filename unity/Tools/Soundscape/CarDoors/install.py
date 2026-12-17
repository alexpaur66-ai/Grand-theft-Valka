#!/usr/bin/env python3
"""Install the three-car door voicings (tasks 446-448) into a checkout.

Dry run by default; pass --apply to write. Every anchor must match exactly
once, or nothing is written. Refuses a second install and CRLF files.

  python3 unity/Tools/Soundscape/CarDoors/install.py [--root DIR] [--apply]

Afterwards run `python3 unity/Tools/metadata.py --write` for the new
CarDoorSound.cs.meta.
"""
import argparse
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
SOURCE = HERE / "CarDoorSound.cs"
TARGET = "unity/Assets/PragueDrive/Sound/CarDoorSound.cs"

EDITS = [
    ("unity/Assets/PragueDrive/Sound/GtDoorSound.cs",
     "        GtDoorListener(float left, float right, float lh, float lhp, float le, float lep,\n",
     "        internal GtDoorListener(float left, float right, float lh, float lhp, float le, float lep,\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "        public GtDoorListener GtDoors { get; set; }\n",
     "        public GtDoorListener GtDoors { get; set; }\n"
     "        /// <summary>Whose doors GtDoors describes; picks the door voicing.</summary>\n"
     "        public CarDoorBody DoorBody { get; set; }\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "        readonly GtDoorSound gtDoors;\n",
     "        readonly CarDoorSound gtDoors;\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "            gtDoors = new GtDoorSound(sampleRate);\n",
     "            gtDoors = new CarDoorSound(sampleRate);\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSynth.cs",
     "            gtDoors.MixInto(stereo, 2, frame.GtDoors, gain * 1.65f, cabin, frame.Paused);\n",
     "            gtDoors.MixInto(stereo, 2, frame.GtDoors, frame.DoorBody, gain * 1.65f, cabin, frame.Paused);\n"),
    ("unity/Assets/PragueDrive/Sound/DriveSound.cs",
     "            if (car != null)\n"
     "                frame.GtDoors = GtDoorListener.At(leftDoor, rightDoor, car.X, car.Z, car.Yaw,\n"
     "                    at.x, at.z, right.x, right.z, car.IsCrossover);\n",
     "            if (car != null)\n"
     "            {\n"
     "                // The saloon packet sets CarDoorBody.Saloon here once it is drivable.\n"
     "                frame.DoorBody = car.IsCrossover ? CarDoorBody.Crossover : CarDoorBody.Gt;\n"
     "                frame.GtDoors = CarDoorListener.At(frame.DoorBody, leftDoor, rightDoor, car.X, car.Z, car.Yaw,\n"
     "                    at.x, at.z, right.x, right.z);\n"
     "            }\n"),
]

# Every check project that builds the mixer also needs the new file.
PROJECTS = [
    ("unity/Checks/Sound/Sound.csproj", "../../Assets/PragueDrive/Sound/"),
    ("unity/Checks/MixTransitions/MixTransitions.csproj", "../../Assets/PragueDrive/Sound/"),
    ("unity/Tools/Soundscape/PassBy/PassBy.csproj", "../../../Assets/PragueDrive/Sound/"),
    ("unity/Tools/Soundscape/RailTyres/Replay/Replay.csproj", "../../../../Assets/PragueDrive/Sound/"),
    ("unity/Tools/Soundscape/Traction/Replay/Replay.csproj", "$(Root)/Sound/"),
]
for path, prefix in PROJECTS:
    line = f'    <Compile Include="{prefix}GtDoorSound.cs" />\n'
    EDITS.append((path, line, line + f'    <Compile Include="{prefix}CarDoorSound.cs" />\n'))


def plan(root):
    """Return {path: new_text} or raise SystemExit with the reason."""
    root = pathlib.Path(root)
    if (root / TARGET).exists():
        raise SystemExit(f"refused: {TARGET} already exists (installed?)")
    texts = {}
    for path, old, new in EDITS:
        if path not in texts:
            raw = (root / path).read_bytes()
            if b"\r\n" in raw:
                raise SystemExit(f"refused: {path} has CRLF line endings")
            texts[path] = raw.decode("utf-8")
        count = texts[path].count(old)
        if count != 1:
            raise SystemExit(f"refused: anchor in {path} matched {count} times, expected 1:\n{old}")
        texts[path] = texts[path].replace(old, new, 1)
    return texts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(HERE.parents[3]))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    texts = plan(a.root)
    print(f"{len(EDITS)} anchors matched once each in {len(texts)} files; new file {TARGET}")
    if not a.apply:
        print("dry run: nothing written")
        return 0
    root = pathlib.Path(a.root)
    for path, text in texts.items():
        (root / path).write_bytes(text.encode("utf-8"))
    shutil.copyfile(SOURCE, root / TARGET)
    print("applied; now run python3 unity/Tools/metadata.py --write")
    return 0


if __name__ == "__main__":
    sys.exit(main())
