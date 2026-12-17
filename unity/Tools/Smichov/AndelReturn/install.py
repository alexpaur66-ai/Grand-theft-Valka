"""Anchored installer: add the best legal Na Bělidle return to the district layers and the street bake.

Dry run by default; --apply writes. Exactly one of the anchors below must
match, exactly once, or nothing is written. The second anchor is the line
#314 (AndelLoop) installs, so both prototypes can be chained in either
order. Refuses CRLF files and a second install.

  python3 -I unity/Tools/Smichov/AndelReturn/install.py [--repo PATH] [--apply]

After applying, the integrator rebuilds the street (Smichov/README.md bake
order). street.py gets three one-line edits so the return's tiles and kerbs
are cut from the extended layers (see README, "Installer anchors"). Plan geometry only: heights still come from geometry.elevation(),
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

# street.py: cut the return's tiles (and tiles sharing a seam with it) from the
# extended layers, and draw the kerbs of its two kerb groups from the extended
# road. Every one of these must match exactly once.
STREET = 'unity/Tools/Smichov/street.py'
STREET_ANCHORS = [
    ("from DriveLinks import corridor, planting\n",
     "from DriveLinks import corridor, planting\n"
     "from AndelReturn import study as andel_return\n"),
    ("            local = layers if corridor.active(tile) else original\n",
     "            local = andel_return.tile_layers(tile, layers, original, corridor.active(tile))\n"),
    ("        if (group in (-108, -107)) != connector:\n",
     "        if not andel_return.kerb_drawn(group, connector):\n"),
    ("    kerbs(meshes,layers['road'],openings,connector=True)\n",
     "    kerbs(meshes,andel_return.base_layers(layers)['road'],openings,connector=True)\n"
     "    kerbs(meshes,layers['road'],openings,connector=andel_return.kerb_groups())\n"),
    ("    add_markings(meshes,ground[:street_groups],layers)\n",
     "    add_markings(meshes,ground[:street_groups],andel_return.base_layers(layers))\n"),
]


def read(path, rel):
    raw = path.read_bytes()
    if b'\r\n' in raw:
        raise SystemExit(f'{rel}: CRLF line endings, refusing')
    text = raw.decode('utf-8')
    if MARK in text:
        raise SystemExit(f'{rel}: already installed')
    return text


def plan(repo):
    """Return [(path, new_text)] for both files, or exit without writing anything."""
    path = Path(repo) / REL
    text = read(path, REL)
    counts = [text.count(old) for old, _ in ANCHORS]
    hits = [i for i, n in enumerate(counts) if n == 1]
    if len(hits) != 1 or any(n > 1 for n in counts):
        raise SystemExit(f'{REL}: anchor counts {counts}, expected exactly one anchor matched once')
    old, new = ANCHORS[hits[0]]
    out = [(path, text.replace(old, new, 1))]
    spath = Path(repo) / STREET
    stext = read(spath, STREET)
    counts = [stext.count(old) for old, _ in STREET_ANCHORS]
    if counts != [1] * len(STREET_ANCHORS):
        raise SystemExit(f'{STREET}: anchor counts {counts}, expected {[1] * len(STREET_ANCHORS)}')
    for old, new in STREET_ANCHORS:
        stext = stext.replace(old, new, 1)
    out.append((spath, stext))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=Path(__file__).resolve().parents[4])
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    for path, text in plan(a.repo):
        print(('write ' if a.apply else 'would write ') + str(path))
        if a.apply:
            path.write_bytes(text.encode('utf-8'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
