"""Anchored integration for CanopyDetail. Dry run by default; --apply writes.

Edits unity/Tools/Smichov/foliage.py only (one anchor, exact count 1). After applying,
rebake with `python3 foliage.py --geometry-only` and run `--check-ground` (integration step).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TARGET = Path('unity/Tools/Smichov/foliage.py')
MARK = '# CanopyDetail walk crowns'
EDITS = [(
    "            Tree(plant, wood, leaves, hill_crown=hill_crowns)\n",
    "            # CanopyDetail walk crowns: street lindens beside the Stroupežnického footway.\n"
    "            grower = Tree\n"
    "            if plant.zone == 'mapped':\n"
    "                from CanopyDetail.canopy import WalkTree, walk_tree\n"
    "                grower = WalkTree if walk_tree(plant) else Tree\n"
    "            grower(plant, wood, leaves, hill_crown=hill_crowns)\n",
)]


def patch(text):
    if '\r\n' in text:
        raise SystemExit('refused: CRLF line endings')
    if MARK in text:
        raise SystemExit('refused: already installed')
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f'refused: anchor found {n} times, expected 1: {old.strip()[:60]}')
        text = text.replace(old, new)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=ROOT)
    ap.add_argument('--apply', action='store_true')
    o = ap.parse_args(argv)
    path = o.root / TARGET
    new = patch(path.read_bytes().decode('utf-8'))
    if o.apply:
        path.write_bytes(new.encode('utf-8'))
        print('applied', TARGET)
    else:
        print('dry run ok', TARGET, f'{len(EDITS)} anchor(s) matched once')


if __name__ == '__main__':
    main()
