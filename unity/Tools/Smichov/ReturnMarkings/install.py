"""Anchored installer for the return-route markings (tasks 461-463). Dry run by default.

Two edits, each anchor must match exactly once or nothing is written:

* `unity/Tools/Smichov/fixtures.py` main(): before `world.validate()`, place the
  pinned street plates (and the IP 4b / B 2 signs with --regulatory).
* `unity/Tools/Smichov/markings.py` markings(): after the lane stripes, append
  the nine OSM-mapped zebras so they are trimmed by the same road mask.

  python3 -B install.py                 # dry run: report anchor counts
  python3 -B install.py --apply         # write both edits
  python3 -B install.py --apply --regulatory

A second install and CRLF files are refused. Install after the route's road
surface (#324 or 452-454) is in surfaces.py, or markings.py's road mask will
clip the new zebras away.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
MARK = '# Return route markings (tasks 461-463)'

FIXTURES_ANCHOR = '    world.validate()\n    if not args.check:\n'


def fixtures_hook(regulatory):
    return (f'    {MARK}: pinned plates from ReturnMarkings/layout.json.\n'
            '    from ReturnMarkings.return_markings import place_signs\n'
            f'    place_signs(world, regulatory={regulatory})\n')


MARKINGS_ANCHOR = '    lane_stripes(paint,roads,tracks,crossings)\n'
MARKINGS_HOOK = (f'    {MARK}: OSM-mapped zebras on the Anděl return.\n'
                 '    from ReturnMarkings.return_markings import add_return_zebras\n'
                 '    add_return_zebras(paint)\n')


def plan(root, regulatory):
    edits = []
    for rel, anchor, new in (
            ('fixtures.py', FIXTURES_ANCHOR, lambda a: fixtures_hook(regulatory) + a),
            ('markings.py', MARKINGS_ANCHOR, lambda a: a + MARKINGS_HOOK)):
        path = root / rel
        text = path.read_bytes().decode('utf-8')
        if '\r\n' in text:
            raise SystemExit(f'{rel}: CRLF line endings, refusing')
        if MARK in text:
            raise SystemExit(f'{rel}: already installed, refusing')
        count = text.count(anchor)
        if count != 1:
            raise SystemExit(f'{rel}: anchor found {count} times, expected 1')
        edits.append((path, text.replace(anchor, new(anchor), 1)))
    return edits


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--regulatory', action='store_true',
                    help='also place IP 4b / B 2 signs (from OSM oneway=yes only, unverified)')
    ap.add_argument('--root', type=Path, default=SMICHOV, help='Smichov tools folder')
    args = ap.parse_args(argv)
    edits = plan(args.root, args.regulatory)
    for path, _ in edits:
        print(('write ' if args.apply else 'would write ') + str(path))
    if args.apply:
        for path, text in edits:
            path.write_bytes(text.encode('utf-8'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
