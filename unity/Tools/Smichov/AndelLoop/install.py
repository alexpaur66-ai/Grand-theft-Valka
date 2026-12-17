"""Anchored installer: add the Na Bělidle - Staropramenná - Lidická paving to the district layers.

Dry run by default; --apply writes. Each anchor must match exactly once, or
nothing is written. Refuses CRLF files and a second install.

  python3 -I unity/Tools/Smichov/AndelLoop/install.py [--repo PATH] [--apply]

After applying, the integrator rebuilds the street (see Smichov/README.md
bake order). This edits plan geometry only: street.py takes heights from
geometry.elevation(), which sits up to about 2 m above the lidar design
profile here (loop.json, design_minus_district_grade_m). Carry the design
profile into the terrain before shipping, as DriveLinks/terrain.py did.
"""
import argparse
import sys
from pathlib import Path

EDITS = [(
    'unity/Tools/Smichov/surfaces.py',
    "        from DriveLinks import corridor\n"
    "        return corridor.extend(district())\n",
    "        from DriveLinks import corridor\n"
    "        from AndelLoop import loop as andel_loop\n"
    "        return andel_loop.extend(corridor.extend(district()))\n",
)]
MARK = 'from AndelLoop import loop as andel_loop'


def plan(repo):
    out = []
    for rel, old, new in EDITS:
        path = Path(repo) / rel
        raw = path.read_bytes()
        if b'\r\n' in raw:
            raise SystemExit(f'{rel}: CRLF line endings, refusing')
        text = raw.decode('utf-8')
        if MARK in text:
            raise SystemExit(f'{rel}: already installed')
        n = text.count(old)
        if n != 1:
            raise SystemExit(f'{rel}: anchor matched {n} times, expected 1')
        out.append((path, text.replace(old, new, 1)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=Path(__file__).resolve().parents[4])
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    changes = plan(args.repo)
    for path, text in changes:
        print(('write ' if args.apply else 'would write ') + str(path))
        if args.apply:
            path.write_bytes(text.encode('utf-8'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
