"""Anchored installer: add the best legal Na Bělidle return to the district layers.

Dry run by default; --apply writes. Exactly one of the anchors below must
match, exactly once, or nothing is written. The second anchor is the line
#314 (AndelLoop) installs, so both prototypes can be chained in either
order. Refuses CRLF files and a second install.

  python3 -I unity/Tools/Smichov/AndelReturn/install.py [--repo PATH] [--apply]

After applying, the integrator rebuilds the street (Smichov/README.md bake
order). Plan geometry only: heights still come from geometry.elevation(),
and this stretch is outside the 150 m district, so terrain, houses and
collisions there do not exist yet.
"""
import argparse
import sys
from pathlib import Path

REL = 'unity/Tools/Smichov/surfaces.py'
ANCHORS = [
    ("        return corridor.extend(district())\n",
     "        from AndelReturn import study as andel_return\n"
     "        return andel_return.extend(corridor.extend(district()))\n"),
    ("        return andel_loop.extend(corridor.extend(district()))\n",
     "        from AndelReturn import study as andel_return\n"
     "        return andel_return.extend(andel_loop.extend(corridor.extend(district())))\n"),
]
MARK = 'from AndelReturn import study as andel_return'


def plan(repo):
    path = Path(repo) / REL
    raw = path.read_bytes()
    if b'\r\n' in raw:
        raise SystemExit(f'{REL}: CRLF line endings, refusing')
    text = raw.decode('utf-8')
    if MARK in text:
        raise SystemExit(f'{REL}: already installed')
    counts = [text.count(old) for old, _ in ANCHORS]
    hits = [i for i, n in enumerate(counts) if n == 1]
    if len(hits) != 1 or any(n > 1 for n in counts):
        raise SystemExit(f'{REL}: anchor counts {counts}, expected exactly one anchor matched once')
    old, new = ANCHORS[hits[0]]
    return path, text.replace(old, new, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=Path(__file__).resolve().parents[4])
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    path, text = plan(a.repo)
    print(('write ' if a.apply else 'would write ') + str(path))
    if a.apply:
        path.write_bytes(text.encode('utf-8'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
