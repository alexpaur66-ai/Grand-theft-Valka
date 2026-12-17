#!/usr/bin/env python3
"""Install the morning layer into a checkout. Dry run unless --apply.

Every edit is anchored on text that must occur exactly once in its file.
If any anchor is missing or repeated, or a file has Windows line endings,
or the layer is already installed, nothing is written.

    python3 -I unity/Tools/Soundscape/Morning/install.py [--root DIR] [--apply]
    python3 unity/Tools/metadata.py --write     # .meta for the two new files
"""
import argparse
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOUND = 'unity/Assets/PragueDrive/Sound'
COPIES = ('MorningWakeSound.cs', 'MorningSites.g.cs')

SYNTH = [
    ('        public WalkSignalListener WalkSignal { get; set; }\n',
     '        public WalkSignalListener WalkSignal { get; set; }\n'
     '        // Dry Morning only; default (absent) in every other look.\n'
     '        public MorningListener Morning { get; set; }\n'),
    ('                GardenBirds(in target, ref l, ref r);\n',
     '                GardenBirds(in target, ref l, ref r);\n'
     '                MixMorning(in target, ref l, ref r);\n'),
    ('                    ClearGardenBirds();\n                    Array.Clear(data, i, data.Length - i);\n',
     '                    ClearGardenBirds();\n                    ClearMorning();\n'
     '                    Array.Clear(data, i, data.Length - i);\n'),
    ('                ClearGardenBirds();\n                heardDistrictEpoch = target.DistrictEpoch;\n',
     '                ClearGardenBirds();\n                ClearMorning();\n'
     '                heardDistrictEpoch = target.DistrictEpoch;\n'),
]
SOUND_CS = [
    ('        public bool Cockpit;\n',
     '        public bool Cockpit;\n'
     '        // PragueGame sets this while the dry Morning look is active.\n'
     '        public bool Morning;\n'),
    ('            frame.WalkSignal = WalkSignalListener.At(walkCue, at.x, at.z, right.x, right.z, closed);\n',
     '            frame.WalkSignal = WalkSignalListener.At(walkCue, at.x, at.z, right.x, right.z, closed);\n'
     '            frame.Morning = MorningListener.At(Morning, rain, at.x, at.z, right.x, right.z, closed);\n'),
]
PROJECTS = [
    'unity/Checks/Sound/Sound.csproj',
    'unity/Checks/MixTransitions/MixTransitions.csproj',
    'unity/Tools/Soundscape/RailTyres/Replay/Replay.csproj',
    'unity/Tools/Soundscape/PassBy/PassBy.csproj',
    'unity/Tools/Soundscape/Traction/Replay/Replay.csproj',
    'unity/Tools/Soundscape/SaloonEngine/Check/SaloonCheck.csproj',
]
PROJECT_LINE = re.compile(r'^(\s*<Compile Include=")([^"]*)/Sound/GardenBirdSound\.cs(" />)\n', re.M)


def plan(root):
    """Return [(path, old, new)] or raise SystemExit with the reason."""
    out = []

    def load(rel):
        path = os.path.join(root, rel)
        with open(path, 'rb') as f:
            raw = f.read()
        if b'\r\n' in raw:
            raise SystemExit(f'{rel}: Windows line endings, refusing')
        return path, raw.decode('utf-8')

    for rel, edits in ((f'{SOUND}/DriveSynth.cs', SYNTH), (f'{SOUND}/DriveSound.cs', SOUND_CS)):
        path, text = load(rel)
        if 'MixMorning(' in text or 'MorningListener.At(' in text:
            raise SystemExit(f'{rel}: morning layer already installed')
        new = text
        for old, rep in edits:
            n = new.count(old)
            if n != 1:
                raise SystemExit(f'{rel}: anchor found {n} times, expected 1: {old.strip()[:60]}')
            new = new.replace(old, rep)
        out.append((path, text, new))
    for rel in PROJECTS:
        path, text = load(rel)
        if 'MorningWakeSound.cs' in text:
            raise SystemExit(f'{rel}: morning layer already installed')
        found = PROJECT_LINE.findall(text)
        if len(found) != 1:
            raise SystemExit(f'{rel}: GardenBirdSound.cs line found {len(found)} times, expected 1')
        new = PROJECT_LINE.sub(lambda m: m.group(0)
                               + f'{m.group(1)}{m.group(2)}/Sound/MorningWakeSound.cs{m.group(3)}\n'
                               + f'{m.group(1)}{m.group(2)}/Sound/MorningSites.g.cs{m.group(3)}\n', text)
        out.append((path, text, new))
    for name in COPIES:
        if os.path.exists(os.path.join(root, SOUND, name)):
            raise SystemExit(f'{SOUND}/{name} already exists')
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.normpath(os.path.join(HERE, '..', '..', '..', '..')))
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv)
    edits = plan(a.root)
    for path, old, new in edits:
        print(f'{os.path.relpath(path, a.root)}: +{new.count(chr(10)) - old.count(chr(10))} lines')
    for name in COPIES:
        print(f'{SOUND}/{name}: new file')
    if not a.apply:
        print('dry run: nothing written (use --apply)')
        return
    for path, _, new in edits:
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(new)
    for name in COPIES:
        shutil.copyfile(os.path.join(HERE, name), os.path.join(a.root, SOUND, name))
    print('applied; now run python3 unity/Tools/metadata.py --write')


if __name__ == '__main__':
    main(sys.argv[1:])
