"""Read-only check of the original KonvarceHouse installation proposal.

    python3 install.py [--root REPO]            # report every anchor and its match count

The two original proposed edits:
1. Smichov/buildings.py: add this outline to the ANDEL skip set, so the
   generator stops drawing its generic shell, parts and seeded entrance paths.
2. MeshPack.cs: add "Smichov/KonvarceHouse" to MeshCatalog.Required.
The production version uses the existing Houses.bytes loader and keeps
the inferred entrance path. This script only reproduces the anchor check.
"""
from __future__ import annotations

import argparse
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = '35184422304275'
EDITS = (
    ('unity/Tools/Smichov/buildings.py',
     "ANDEL = {'35184402725535', '35184402725536'}  # owned by Architecture/Andel\n",
     "ANDEL = {'35184402725535', '35184402725536', '" + KEY + "'}  "
     "# owned by Architecture/Andel; " + KEY + " by Architecture/KonvarceHouse\n"),
    ('unity/Assets/PragueDrive/Packs/MeshPack.cs',
     '"Smichov/Konvarce", "Smichov/GardenWindow",',
     '"Smichov/Konvarce", "Smichov/KonvarceHouse", "Smichov/GardenWindow",'),
)
PACK = 'unity/Assets/PragueDrive/Resources/Smichov/KonvarceHouse.bytes'


def plan(root):
    report, ok = [], True
    for rel, old, new in EDITS:
        data = (root / rel).read_bytes()
        if b'\r\n' in data:
            report.append((rel, 'CRLF refused'))
            ok = False
            continue
        text = data.decode('utf-8')
        done, count = text.count(new), text.count(old)
        if done:
            report.append((rel, f'already installed ({done})'))
            ok = False
        elif count != 1:
            report.append((rel, f'anchor matched {count} times, expected 1'))
            ok = False
        else:
            report.append((rel, 'anchor matched once'))
    if (root / PACK).exists():
        report.append((PACK, 'already exists'))
        ok = False
    return ok, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', default=str(HERE.parents[3]))
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.apply:
        parser.error('This archived proposal is read-only. Rebuild Houses.bytes to install the fitted exterior.')
    root = Path(args.root).resolve()
    ok, report = plan(root)
    for rel, status in report:
        print(f'{rel}: {status}')
    if not ok:
        raise SystemExit('not installed')
    print('dry run of the archived proposal')


if __name__ == '__main__':
    main()
