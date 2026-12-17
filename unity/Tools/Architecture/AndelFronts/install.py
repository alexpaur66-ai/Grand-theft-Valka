"""Minimal integration for AndelFronts (tasks 401–403). Not applied in this PR.

Adds building 35184402724390 (OSM way 30635558) to the landmark set in
Smichov/buildings.py so the generic house is no longer baked there; front.py's
mesh (street front plus plain shell and roof) then takes its place. Anchored on
exact text with an exact match count; refuses to run twice or on drifted text.
After applying: rebake Houses.bytes, encode front.obj into its own pack and place
it at the world origin with identity rotation, lifted to the outline's terrain.

    python3 unity/Tools/Architecture/AndelFronts/install.py [--dry-run]
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TARGET = ROOT / 'unity/Tools/Smichov/buildings.py'
ANCHOR = "ANDEL = {'35184402725535', '35184402725536'}  # owned by Architecture/Andel\n"
REPLACEMENT = ("ANDEL = {'35184402725535', '35184402725536',  # owned by Architecture/Andel\n"
               "         '35184402724390'}  # Stroupežnického 3181/21, owned by Architecture/AndelFronts\n")


def apply(text):
    if text.count(REPLACEMENT) == 1:
        raise SystemExit('Already applied')
    if text.count(ANCHOR) != 1:
        raise SystemExit(f'Expected the anchor exactly once, found {text.count(ANCHOR)}')
    return text.replace(ANCHOR, REPLACEMENT)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    new = apply(TARGET.read_text(encoding='utf-8'))
    if not args.dry_run:
        TARGET.write_text(new, encoding='utf-8')
    print('1 replacement in unity/Tools/Smichov/buildings.py' + (' (dry run)' if args.dry_run else ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
