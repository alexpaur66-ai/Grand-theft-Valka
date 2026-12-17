"""Anchored installer for the Plachty street acoustics (tasks 494-496).

Dry run by default; --apply writes. Every anchor must match exactly once or
nothing is written. A second run and CRLF files are refused.

    python3 -I unity/Tools/Soundscape/Plachty/install.py            # dry run
    python3 -I unity/Tools/Soundscape/Plachty/install.py --apply
    python3 unity/Tools/metadata.py --write                          # .meta for the two new files

Expected result: 2 new files in Assets/PragueDrive/Sound, 7 one-line
insertions or replacements in DriveSynth.cs and DriveSound.cs, and one
<Compile> pair added next to GarageReflection.cs in six check projects.
"""
import os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
UNITY = os.path.abspath(os.path.join(HERE, "../../.."))
SOUND = os.path.join(UNITY, "Assets/PragueDrive/Sound")
MARK = "PlachtyEcho"
NEW_FILES = ["PlachtyStreet.cs", "PlachtyTable.g.cs"]

# (file, anchor, replacement). Anchors are whole lines.
EDITS = [
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "        public GarageFrame Garage;\n",
     "        public GarageFrame Garage;\n        public PlachtyFrame Plachty;\n"),
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "        readonly GarageRoom garage;\n",
     "        readonly GarageRoom garage;\n        readonly PlachtyEcho plachty;\n        float plachtyPass;\n"),
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "            garage = new GarageRoom(sampleRate, dt);\n",
     "            garage = new GarageRoom(sampleRate, dt);\n            plachty = new PlachtyEcho(sampleRate);\n"),
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "                target.Garage.Blocked = true;\n",
     "                target.Garage.Blocked = true;\n                target.Plachty.Blocked = true;\n"),
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "            garage.Follow(in target.Garage, target.Scene != lastScene || gate == 0);\n",
     "            garage.Follow(in target.Garage, target.Scene != lastScene || gate == 0);\n"
     "            plachty.Follow(in target.Plachty, target.Scene != lastScene || gate == 0);\n"),
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "                Sample(in target, aboard, modern, family, power, reflect, out float l, out float r,\n",
     "                Sample(in target, aboard, modern, family, power, reflect || plachty.Active, out float l, out float r,\n"),
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "            float a = Tap(bounceL), b = Tap(bounceR), far = Tap(bounceFar);\n",
     "            plachtyPass = passSend;\n            float a = Tap(bounceL), b = Tap(bounceR), far = Tap(bounceFar);\n"),
    ("Assets/PragueDrive/Sound/DriveSynth.cs",
     "                l += details[detail++] * ambience.Value;\n",
     "                if (plachty.Active)\n"
     "                    plachty.Mix(motorSend, shoeSend, plachtyPass, cabin, engine.Value, ambience.Value, ref l, ref r);\n"
     "                l += details[detail++] * ambience.Value;\n"),
    ("Assets/PragueDrive/Sound/DriveSound.cs",
     "            var coach = (passengerTram ?? tram).Boxes[0];\n",
     "            frame.Plachty = PlachtyPlaces.At(at.x, at.z, right.x, right.z, indoor || riding, daylight);\n"
     "            var coach = (passengerTram ?? tram).Boxes[0];\n"),
]

PROJECTS = [
    "Checks/Sound/Sound.csproj",
    "Checks/MixTransitions/MixTransitions.csproj",
    "Tools/Soundscape/RailTyres/Replay/Replay.csproj",
    "Tools/Soundscape/Traction/Replay/Replay.csproj",
    "Tools/Soundscape/SaloonEngine/Check/SaloonCheck.csproj",
    "Tools/Soundscape/PassBy/PassBy.csproj",
]


def read(rel):
    with open(os.path.join(UNITY, rel), "rb") as f:
        raw = f.read()
    if b"\r\n" in raw:
        raise SystemExit(f"refused: {rel} has CRLF line endings")
    return raw.decode("utf-8")


def plan(root=UNITY):
    texts = {}
    for rel, anchor, new in EDITS:
        if rel not in texts:
            text = read(rel)
            if MARK in text or "PlachtyFrame" in text or "PlachtyPlaces" in text:
                raise SystemExit(f"refused: {rel} already installed")
        else:
            text = texts[rel]
        n = text.count(anchor)
        if n != 1:
            raise SystemExit(f"refused: {rel}: anchor found {n} times: {anchor.strip()}")
        texts[rel] = text.replace(anchor, new, 1)
    for rel in PROJECTS:
        text = read(rel)
        if "PlachtyStreet.cs" in text:
            raise SystemExit(f"refused: {rel} already installed")
        lines = [ln for ln in text.splitlines(keepends=True) if "Sound/GarageReflection.cs" in ln]
        if len(lines) != 1:
            raise SystemExit(f"refused: {rel}: GarageReflection line found {len(lines)} times")
        line = lines[0]
        extra = "".join(line.replace("GarageReflection.cs", f) for f in NEW_FILES)
        texts[rel] = text.replace(line, line + extra, 1)
    for name in NEW_FILES:
        if os.path.exists(os.path.join(SOUND, name)):
            raise SystemExit(f"refused: Assets/PragueDrive/Sound/{name} exists")
    return texts


def main():
    texts = plan()
    apply = "--apply" in sys.argv
    for rel in texts:
        print(("write " if apply else "would write ") + rel)
    for name in NEW_FILES:
        print(("copy " if apply else "would copy ") + name + " -> Assets/PragueDrive/Sound/")
    if not apply:
        print(f"dry run: {len(EDITS)} anchored edits, {len(PROJECTS)} projects, {len(NEW_FILES)} files")
        return
    for rel, text in texts.items():
        with open(os.path.join(UNITY, rel), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    for name in NEW_FILES:
        shutil.copyfile(os.path.join(HERE, name), os.path.join(SOUND, name))
    print("installed; run python3 unity/Tools/metadata.py --write")


if __name__ == "__main__":
    main()
