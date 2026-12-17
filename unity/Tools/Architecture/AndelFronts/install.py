"""Read-only reproduction of the original AndelFronts integration proposal.

Adds building 35184402724390 (OSM way 30635558) to the landmark set in
Smichov/buildings.py so the generic house is no longer baked there; front.py's
mesh (street front plus plain shell and roof) then takes its place. Anchored on
exact text with an exact match count; refuses to run twice or on drifted text.
The proposal also suppresses the footprint in entrance-path generation.
The shipping bake instead fits the surveyed façade within Houses.bytes.

    python3 unity/Tools/Architecture/AndelFronts/install.py --dry-run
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
    if not args.dry_run:
        parser.error('Use --dry-run to inspect the archived proposal')
    apply(TARGET.read_text(encoding='utf-8'))
    print('1 proposed replacement in unity/Tools/Smichov/buildings.py (dry run)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
