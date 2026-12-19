"""Anchored installer for the Na Bělidle return lane (tasks 476–478).

Dry run by default; --apply writes. Every anchor must match exactly once in
its file or nothing is written. Refuses CRLF files and a second install.

  python3 -I unity/Tools/Traffic/AndelReturn/install.py [--repo PATH] [--apply]

Then, with #324's street installer and the X = 408 bound in place:
  python3 unity/Tools/Traffic/AndelReturn/pinned.py   # only until #324/#334 are on main
  python3 unity/Tools/Traffic/bake.py                  # appends lane 12 to Lanes.csv
  python3 unity/Tools/metadata.py --write

The lane is appended after the eleven shipped lanes, so their indices, sound
voices and replay slots keep their meaning. One sound voice is added for it.
"""
import argparse
from pathlib import Path

MARK = 'andel_return_lane'
EDITS = [
    ('unity/Tools/Traffic/bake.py',
     "    data = ('\\n'.join(rows)+'\\n').encode('utf8')\n",
     "    sys.path.insert(0, str(HERE/'AndelReturn'))\n"
     "    import lane as andel_return_lane  # tasks 476–478, appended last\n"
     "    layers = make_layers()\n"
     "    rows.extend(andel_return_lane.rows(road=sh.union(layers['asphalt'], layers['stone'])))\n"
     "    data = ('\\n'.join(rows)+'\\n').encode('utf8')\n"),
    ('unity/Assets/PragueDrive/Sound/DriveSynth.cs',
     "        public const int TrafficVoices = 11;\n",
     "        public const int TrafficVoices = 12;  // andel_return_lane\n"),
    ('unity/Assets/PragueDrive/Sound/DriveSynth.cs',
     "Car7, Car8, Car9, Car10;\n",
     "Car7, Car8, Car9, Car10, Car11;\n"),
    ('unity/Assets/PragueDrive/Sound/PassingCar.cs',
     "            Listen(10, frame.Car10);\n",
     "            Listen(10, frame.Car10);\n"
     "            Listen(11, frame.Car11);\n"),
    ('unity/Assets/PragueDrive/Sound/DriveSound.cs',
     "                frame.Car10 = Hear(10);\n",
     "                frame.Car10 = Hear(10);\n"
     "                frame.Car11 = Hear(11);\n"),
    ('unity/Checks/Sound/TramRide.cs',
     "frame.Car10 = Hear(10);\n",
     "frame.Car10 = Hear(10); frame.Car11 = Hear(11);\n"),
    ('unity/Checks/Traffic/Program.cs',
     "    const int PassingCars = 11;\n",
     "    const int PassingCars = 12;  // andel_return_lane\n"
     "    const int AndelReturnLane = 11;  // Na Bělidle is sett: cobble allowed there\n"),
    ('unity/Checks/Traffic/Program.cs',
     '                    Check(wheel.Kind == DriveSurfaceKind.Asphalt, "Traffic tyre left asphalt");\n',
     '                    Check(wheel.Kind == DriveSurfaceKind.Asphalt || i == AndelReturnLane\n'
     '                          && wheel.Kind == DriveSurfaceKind.Cobble, "Traffic tyre left asphalt");\n'),
    ('unity/Checks/RecoveryStress/Program.cs',
     'Check(w.Traffic.Length == 11, "Expected eleven passing cars");',
     'Check(w.Traffic.Length == 12, "Expected twelve passing cars");'),
]


def plan(repo):
    files = {}
    for rel, old, new in EDITS:
        path = repo / rel
        if rel not in files:
            raw = path.read_bytes()
            if b'\r\n' in raw:
                raise SystemExit(f'{rel}: CRLF line endings, refusing')
            text = raw.decode('utf-8')
            if MARK in text:
                raise SystemExit(f'{rel}: already installed')
            files[rel] = text
        n = files[rel].count(old)
        if n != 1:
            raise SystemExit(f'{rel}: anchor matched {n} times, expected 1: {old.strip()[:60]}')
        files[rel] = files[rel].replace(old, new)
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[4])
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    files = plan(a.repo)
    for rel, text in files.items():
        print(('write ' if a.apply else 'would write ') + rel)
        if a.apply:
            (a.repo / rel).write_bytes(text.encode('utf-8'))


if __name__ == '__main__':
    main()
