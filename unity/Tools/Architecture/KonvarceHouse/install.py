"""Anchored installer for the KonvarceHouse shell (task 420). Dry run unless --apply.

    python3 install.py [--root REPO]            # report every anchor and its match count
    python3 install.py [--root REPO] --apply    # edit, then write Resources/Smichov/KonvarceHouse.bytes

Two one-line edits, each anchor must match exactly once or nothing is written:
1. Smichov/buildings.py: add this outline to the ANDEL skip set, so the
   generator stops drawing its generic shell, parts and seeded entrance paths.
2. MeshPack.cs: add "Smichov/KonvarceHouse" to MeshCatalog.Required.
Then it writes the new pack with house.py. Refuses CRLF files and a second run.
After applying: python3 unity/Tools/metadata.py --write, rebake Houses.bytes
(python3 unity/Tools/Smichov/buildings.py --mesh-only) and rerun the checks.
"""
from __future__ import annotations

import argparse
import sys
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


def apply(root):
    for rel, old, new in EDITS:
        path = root / rel
        text = path.read_text(encoding='utf-8')
        path.write_text(text.replace(old, new, 1), encoding='utf-8', newline='\n')
    sys.path.insert(0, str(HERE))
    import house
    h = house.build()
    import geometry
    geometry.write_pack(root / PACK, house.pack_meshes(h))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', default=str(HERE.parents[3]))
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    ok, report = plan(root)
    for rel, status in report:
        print(f'{rel}: {status}')
    if not ok:
        raise SystemExit('not installed')
    if args.apply:
        apply(root)
        print('installed')
    else:
        print('dry run: add --apply to write')


if __name__ == '__main__':
    main()
