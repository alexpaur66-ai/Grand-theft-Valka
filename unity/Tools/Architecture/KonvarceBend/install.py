"""Anchored integration for KonvarceBend (task 510). Dry run unless --apply.

    python3 unity/Tools/Architecture/KonvarceBend/install.py            # check anchors, write nothing
    python3 unity/Tools/Architecture/KonvarceBend/install.py --apply    # edit, then write the pack
    python3 unity/Tools/Architecture/KonvarceBend/install.py --apply --root /tmp/scratch

1. Smichov/buildings.py: add the two selected ids to the ANDEL skip set, so the
   generator stops drawing its generic shells for them (reversible: remove them).
2. MeshPack.cs: add "Smichov/KonvarceBend" to MeshCatalog.Required.
3. Write Resources/Smichov/KonvarceBend.bytes with bend.py --pack.
Then run `python3 unity/Tools/metadata.py --write` and rebake Houses.bytes
(`python3 unity/Tools/Smichov/buildings.py --mesh-only`).
Each anchor must match exactly once; a second run and CRLF files are refused.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = json.loads((HERE / 'selection.json').read_text(encoding='utf-8'))['chosen']
SKIP = "ANDEL = {'35184402725535', '35184402725536'}  # owned by Architecture/Andel"
SKIP_NEW = ("ANDEL = {'35184402725535', '35184402725536', " + ', '.join(f"'{k}'" for k in KEYS)
            + "}  # owned by Architecture/Andel; " + ', '.join(KEYS) + ' by Architecture/KonvarceBend')
PACK = '"Smichov/Konvarce", "Smichov/GardenWindow",'
PACK_NEW = '"Smichov/Konvarce", "Smichov/KonvarceBend", "Smichov/GardenWindow",'
EDITS = (('unity/Tools/Smichov/buildings.py', SKIP, SKIP_NEW),
         ('unity/Assets/PragueDrive/Packs/MeshPack.cs', PACK, PACK_NEW))
OUT = 'unity/Assets/PragueDrive/Resources/Smichov/KonvarceBend.bytes'


def plan(root):
    out = []
    for rel, old, new in EDITS:
        path = root / rel
        data = path.read_bytes()
        if b'\r\n' in data:
            sys.exit(f'{rel}: CRLF line endings, refusing')
        text = data.decode('utf-8')
        if text.count(new) or 'KonvarceBend' in text:
            sys.exit(f'{rel}: already installed, refusing a second run')
        if text.count(old) != 1:
            sys.exit(f'{rel}: anchor found {text.count(old)} times, expected 1')
        out.append((path, text.replace(old, new)))
    if (root / OUT).exists():
        sys.exit(f'{OUT} exists, refusing')
    return out


def main(argv):
    root = Path(argv[argv.index('--root')+1]).resolve() if '--root' in argv else HERE.parents[3]
    edits = plan(root)
    for path, _ in edits:
        print('anchor ok', path.relative_to(root))
    if '--apply' not in argv:
        print('dry run: nothing written')
        return
    for path, text in edits:
        path.write_text(text, encoding='utf-8')
    subprocess.run([sys.executable, '-B', str(root / 'unity/Tools/Architecture/KonvarceBend/bend.py'),
                    '--pack', str(root / OUT)], check=True)
    print('wrote', OUT)


if __name__ == '__main__':
    main(sys.argv[1:])
