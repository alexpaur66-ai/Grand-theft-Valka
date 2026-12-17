"""Install the Plachty corner into a checkout (tasks 458–460). Dry run unless --apply.

Anchored edits, each must match exactly once, else nothing is written:
  1. Packs/MeshPack.cs       add "Architecture/PlachtyCorner" after "Architecture/Distance" in the catalogue
  2. Runtime/PragueGame.cs   load it right after Architecture/Distance
  3. Architecture/distance-sites.json   drop the coarse shell row for id 35184421442819
and writes Resources/Architecture/PlachtyCorner.bytes, lifted to the shipped terrain
(Smichov/geometry.elevation, highest value under the outline corners; the 0.6 m socle
covers the fall). Refuses a second run and CRLF files.

After --apply (integrator, shared bakes):
  python3 unity/Tools/Architecture/distance.py         # rebake Distance.bytes and distance-collisions.json
  python3 unity/Tools/metadata.py --write              # .meta for PlachtyCorner.bytes
Then add corner.json "collisions" (same row format as distance-collisions.json) to the
collision source of your choice; the shell's old rows disappear with the rebake.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ID = '35184421442819'
EDITS = (
    ('unity/Assets/PragueDrive/Packs/MeshPack.cs',
     '"Architecture/Distance", ',
     '"Architecture/Distance", "Architecture/PlachtyCorner", '),
    ('unity/Assets/PragueDrive/Runtime/PragueGame.cs',
     '                            art.Load("Architecture/Distance", transform);\n',
     '                            art.Load("Architecture/Distance", transform);\n'
     '                            art.Load("Architecture/PlachtyCorner", transform);\n'),
)
SITES = 'unity/Tools/Architecture/distance-sites.json'
PACK = 'unity/Assets/PragueDrive/Resources/Architecture/PlachtyCorner.bytes'


def plan(root):
    changes = []
    for rel, old, new in EDITS:
        text = (root / rel).read_bytes().decode('utf-8')
        if '\r\n' in text:
            raise SystemExit(f'Refusing CRLF file {rel}')
        if text.count(new) or 'PlachtyCorner' in text:
            raise SystemExit(f'Already installed in {rel}')
        if text.count(old) != 1:
            raise SystemExit(f'Anchor in {rel} matched {text.count(old)} times, expected 1')
        changes.append((rel, text.replace(old, new, 1)))
    text = (root / SITES).read_bytes().decode('utf-8')
    if '\r\n' in text:
        raise SystemExit(f'Refusing CRLF file {SITES}')
    lines = text.split('\n')
    hits = [i for i, line in enumerate(lines) if line.startswith('{"id":"%s"' % ID)]
    if len(hits) != 1:
        raise SystemExit(f'Shell row for {ID} matched {len(hits)} times, expected 1')
    i = hits[0]
    if not lines[i].endswith(','):          # last record: move the comma off the previous row
        lines[i - 1] = lines[i - 1].rstrip(',')
    del lines[i]
    changes.append((SITES, '\n'.join(lines)))
    if (root / PACK).exists():
        raise SystemExit('Already installed: ' + PACK)
    return changes


def base_height(root):
    sys.path.insert(0, str(root / 'unity/Tools/Smichov'))
    sys.path.insert(0, str(HERE))
    from geometry import elevation
    import corner_site
    return max(float(elevation(x, z)) for x, z in corner_site.outline())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parents[3])
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    root = args.root.resolve()
    changes = plan(root)
    base = base_height(root)
    for rel, _ in changes:
        print(('edit ' if args.apply else 'would edit ') + rel)
    print(('write ' if args.apply else 'would write ') + f'{PACK} at base Y {base:.3f}')
    if not args.apply:
        return 0
    for rel, text in changes:
        (root / rel).write_bytes(text.encode('utf-8'))
    sys.path.insert(0, str(HERE))
    import corner
    from geometry import write_pack
    write_pack(root / PACK, corner.build(base)['meshes'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
