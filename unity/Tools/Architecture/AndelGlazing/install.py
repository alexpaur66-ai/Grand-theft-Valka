"""Hook the bookshop display window into the Stroupežnického house bake.

Dry run by default. With --apply, edit AndelFronts/streetfront.py in place.
Each anchor must match exactly once, or nothing is written. A second run and
CRLF files are refused. Then rebake Houses.bytes with
`python3 unity/Tools/Smichov/buildings.py --mesh-only` (needs scipy).
"""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TARGET = 'unity/Tools/Architecture/AndelFronts/streetfront.py'
MARK = 'from AndelGlazing import bookwindow as glazing'

EDITS = (
    ('from . import front\n',
     'from . import front\n' + MARK + '\n'),
    ('        mid = (left+right)/2\n'
     "        tint = 'b3b9b5' if display[0] == 'office' else 'cbc3b3'\n"
     '        for a, b in ((left, mid), (mid, right)):\n'
     '            face.panel(a, b, sill, head, RECESS, tint, display)\n',
     '        mid = (left+right)/2\n'
     "        tint = 'b3b9b5' if display[0] == 'office' else 'cbc3b3'\n"
     '        if not glazing.claim(face, section, start, end, left, right, sill, head, RECESS):\n'
     '            for a, b in ((left, mid), (mid, right)):\n'
     '                face.panel(a, b, sill, head, RECESS, tint, display)\n'),
)


def patch(text):
    if '\r\n' in text:
        raise SystemExit('CRLF line endings: refusing to edit')
    if MARK in text:
        raise SystemExit('Already installed')
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f'Anchor matched {n} times, expected 1: {old.splitlines()[0]!r}')
        text = text.replace(old, new)
    return text


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    path = args.root / TARGET
    text = patch(path.read_text(encoding='utf-8', newline=''))
    if args.apply:
        path.write_text(text, encoding='utf-8', newline='')
        print(f'patched {TARGET} ({len(EDITS)} anchors)')
    else:
        print(f'dry run: {len(EDITS)} anchors match exactly once in {TARGET}')


if __name__ == '__main__':
    main()
