#!/usr/bin/env python3
"""Anchored installer for the city saloon voice (tasks 395-397).

Copies SaloonVoice.cs next to DriveSynth.cs and adds a `Saloon` flag to
DriveFrame that cross-fades the saloon voice in exactly like the crossover.
Every anchor must match exactly once, or nothing is written.

    python3 unity/Tools/Soundscape/SaloonEngine/install_hook.py [--assets DIR] [--check]

--assets defaults to unity/Assets/PragueDrive (from the repository root).
--check only reports whether every anchor matches once.
Tested against main a845ffa. The caller still has to set frame.Saloon
(for example from the dynamics packet's car profile); FromCar is unchanged.
"""
import argparse
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent

EDITS = [
    # A property, like Scene, so builds that never set it raise no CS0649.
    ("        public uint Scene { get; set; }\n",
     "        public uint Scene { get; set; }\n        public bool Saloon { get; set; }\n"),
    ("MixRamp master, engine, roadMix, ambience, crossoverMix;",
     "MixRamp master, engine, roadMix, ambience, crossoverMix, saloonMix;"),
    ("        CrossoverVoice crossover;\n",
     "        CrossoverVoice crossover;\n        SaloonVoice saloon;\n"),
    ("            crossover.Init(dt, ambienceGain);\n",
     "            crossover.Init(dt, ambienceGain);\n            saloon.Init(dt, ambienceGain);\n"),
    ("            crossoverMix.Set(target.Crossover && !riding ? 1 : 0, sampleRate, gate == 0);\n",
     "            crossoverMix.Set(target.Crossover && !riding ? 1 : 0, sampleRate, gate == 0);\n"
     "            saloonMix.Set(target.Saloon && !target.Crossover && !riding ? 1 : 0, sampleRate, gate == 0);\n"),
    ("                engine.Next();\n                roadMix.Next();\n                ambience.Next();\n",
     "                engine.Next();\n                roadMix.Next();\n                ambience.Next();\n"
     "                saloonMix.Next();\n"),
    ("                if (modern > 0) crossover.Tune(dt, rev, throttle, speed);\n",
     "                if (modern > 0) crossover.Tune(dt, rev, throttle, speed);\n"
     "                if (saloonMix.Value > 0) saloon.Tune(dt, rev, throttle, speed);\n"),
    ("                chassis *= modern * roadMix.Value;\n            }\n",
     "                chassis *= modern * roadMix.Value;\n            }\n"
     "            float family = saloonMix.Value;\n"
     "            if (family > 0)\n"
     "            {\n"
     "                // The city saloon: rear-mounted four, own shift and overrun sounds.\n"
     "                float rear = saloon.Next(dt, rpm, rev, throttle, speed, gear, braking, cabin, out float axle);\n"
     "                rear += cranking * (.39f - .14f * cabin);\n"
     "                motor += family * (rear - motor);\n"
     "                lever *= 1 - family;\n"
     "                chassis += family * axle * roadMix.Value;\n"
     "            }\n"),
    ("            if (modern > 0)\n"
     "                common += chassis - (wind + tire) * .28f * sealedCabin * roadMix.Value;\n",
     "            if (modern > 0 || saloonMix.Value > 0)\n"
     "                common += chassis - (wind + tire) * .28f * sealedCabin * roadMix.Value;\n"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", default="unity/Assets/PragueDrive")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    assets = pathlib.Path(args.assets)
    synth = assets / "Sound" / "DriveSynth.cs"
    target = assets / "Sound" / "SaloonVoice.cs"
    text = synth.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    if "public bool Saloon { get; set; }" in text and "saloonMix" in text:
        # Main carries the saloon voice already (as SaloonEngineVoice.cs), so the
        # anchors above have moved on and a second install would duplicate it.
        print(f"already installed: {synth} has the Saloon flag and saloonMix")
        return
    ok = True
    for old, _ in EDITS:
        count = text.count(old.replace("\n", newline))
        print(f"{count}  {old.splitlines()[0].strip()[:70]}")
        ok &= count == 1
    if target.exists():
        print(f"exists: {target}")
        ok = False
    if not ok:
        sys.exit("anchors do not match exactly once; nothing written")
    if args.check:
        print("all anchors match once")
        return
    for old, new in EDITS:
        text = text.replace(old.replace("\n", newline), new.replace("\n", newline), 1)
    synth.write_bytes(text.encode("utf-8"))
    shutil.copyfile(HERE / "SaloonVoice.cs", target)
    print(f"patched {synth}, wrote {target}; run python3 unity/Tools/metadata.py for its .meta")


if __name__ == "__main__":
    main()
