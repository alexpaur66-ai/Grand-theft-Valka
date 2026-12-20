"""Rehearse the street bake with #324 and ReturnGrade in a scratch copy.

  python3 -I unity/Tools/Smichov/ReturnGrade/rehearse.py --repo SCRATCH [--apply]

SCRATCH must be a disposable copy of the repository (unity/Tools and
unity/Assets/PragueDrive/Resources/Smichov are enough) with #324's
AndelReturn folder and this ReturnGrade folder copied in, #324's
install.py and this folder's install.py already applied. This adds the
scratch-only ground hooks of ground.py (selector and east tiles) with
anchored edits, each matched exactly once. Never run it on a real checkout.
"""
import argparse
import sys
from pathlib import Path

EDITS = {
    'unity/Tools/Smichov/street.py': [
        ("    for tile in tiles():\n        key = str(tile[0])+' '+str(tile[1])\n",
         "    from ReturnGrade.ground import tiles as return_tiles, uses_layers\n"
         "    for tile in [*tiles(), *return_tiles()]:\n        key = str(tile[0])+' '+str(tile[1])\n"),
        ("            local = layers if corridor.active(tile) else original\n",
         "            local = layers if corridor.active(tile) or uses_layers(tile) else original\n"),
    ],
    'unity/Tools/Smichov/surfaces.py': [
        ("        return andel_return.extend(corridor.extend(district()))\n",
         "        from ReturnGrade.ground import extend as return_ground\n"
         "        return return_ground(andel_return.extend(corridor.extend(district())))\n"),
    ],
}


def plan(repo):
    out = {}
    for rel, edits in EDITS.items():
        path = Path(repo) / rel
        text = path.read_text(encoding='utf-8')
        if 'ReturnGrade.ground' in text:
            raise SystemExit(f'{rel}: already rehearsed')
        counts = [text.count(old) for old, _ in edits]
        if counts != [1] * len(edits):
            raise SystemExit(f'{rel}: anchor counts {counts}')
        for old, new in edits:
            text = text.replace(old, new, 1)
        out[path] = text
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    if (Path(a.repo) / '.git').exists():
        raise SystemExit('refusing a git checkout: use a disposable copy')
    for path, text in plan(a.repo).items():
        print(('write ' if a.apply else 'would write ') + str(path))
        if a.apply:
            path.write_text(text, encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
