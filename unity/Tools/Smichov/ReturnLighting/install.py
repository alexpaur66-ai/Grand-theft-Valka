"""Hook ReturnLighting into the district fixture and contact bakes (not applied in this PR).

Two anchored edits. Each anchor must match exactly once or nothing is written.

  fixtures.py  appends the lamp and door-lens batches after LinkFurniture, so
               every earlier batch keeps its geometry and order. The unlit
               lenses register with LampField through Smichov/Fixtures.
  street.py    appends the 19 post contacts after the HillGates rows, so every
               earlier collision index is unchanged.

  python3 -B install.py            # dry run: reports anchors, writes nothing
  python3 -B install.py --apply    # edits the two files

Then: python3 -B fixtures.py; python3 -B street.py  (see README).
"""
import argparse
import sys
from pathlib import Path

SMICHOV = Path(__file__).resolve().parent.parent
MARK = '# ReturnLighting (tasks 482–484)'
EDITS = [
    ('fixtures.py',
     "    for key, batch in installed_batches().items():\n"
     "        scene.batches['Kesnerkou', key] = batch\n",
     "    for key, batch in installed_batches().items():\n"
     "        scene.batches['Kesnerkou', key] = batch\n"
     f"    {MARK}: lamps and door lenses on the Anděl return.\n"
     "    from ReturnLighting.return_lighting import installed_batches as return_lighting\n"
     "    for key, batch in return_lighting().items():\n"
     "        scene.batches['ReturnLighting', key] = batch\n"),
    ('street.py',
     "    result.extend(json.loads(source.read_text(encoding='utf-8'))['solid'])\n"
     "    return np.array(result,dtype='<f4').reshape(-1,5)\n",
     "    result.extend(json.loads(source.read_text(encoding='utf-8'))['solid'])\n"
     f"    {MARK}: lamp posts on the Anděl return, after all older rows.\n"
     "    from ReturnLighting.return_lighting import contacts as return_lamps\n"
     "    result.extend(return_lamps())\n"
     "    return np.array(result,dtype='<f4').reshape(-1,5)\n"),
]


def plan(root):
    out = []
    for name, old, new in EDITS:
        raw = (root / name).read_bytes()
        if b'\r\n' in raw:
            sys.exit(f'{name}: Windows line endings, refusing')
        text = raw.decode('utf-8')
        if MARK in text:
            sys.exit(f'{name}: already installed, refusing a second run')
        n = text.count(old)
        if n != 1:
            sys.exit(f'{name}: anchor found {n} times, expected exactly 1')
        out.append((name, text.replace(old, new)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--root', type=Path, default=SMICHOV)
    args = ap.parse_args(argv)
    edits = plan(args.root)
    for name, text in edits:
        print(f'{name}: anchor matched once')
        if args.apply:
            (args.root / name).write_text(text, encoding='utf-8')
    print('applied' if args.apply else 'dry run, nothing written')


if __name__ == '__main__':
    main()
