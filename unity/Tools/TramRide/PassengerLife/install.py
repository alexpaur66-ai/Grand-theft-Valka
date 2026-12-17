"""Integration for tasks 443–445. Dry run by default; --apply writes.

1. Tram/bake.py: after the 'Driver and passengers' batch is added, drop the
   four moving riders (bake_hook.exclude_riders). Needs a Tram.bytes rebake.
2. Copy PassengerMotion.cs to unity/Assets/PragueDrive/Transit/.
Each anchor must match exactly once or nothing is written. A second run and
CRLF files are refused. Run unity/Tools/metadata.py --write afterwards.
"""
import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARK = '# PassengerLife 443'

EDITS = [
    ('unity/Tools/Tram/bake.py',
     "    add('Driver and passengers', smoothness=.21)\n",
     "    add('Driver and passengers', smoothness=.21)\n"
     f"    {MARK}: four riders move at runtime, see TramRide/PassengerLife.\n"
     "    sys.path.insert(0, str(HERE.parent / 'TramRide/PassengerLife'))\n"
     "    from bake_hook import exclude_riders\n"
     "    exclude_riders(result[-1])\n"),
]
COPIES = [('PassengerMotion.cs', 'unity/Assets/PragueDrive/Transit/PassengerMotion.cs')]


def plan(root):
    out = []
    for rel, anchor, new in EDITS:
        path = root / rel
        raw = path.read_bytes()
        if b'\r\n' in raw:
            raise SystemExit(f'{rel}: CRLF line endings, refusing')
        text = raw.decode('utf8')
        if MARK in text:
            raise SystemExit(f'{rel}: already installed')
        if text.count(anchor) != 1:
            raise SystemExit(f'{rel}: anchor found {text.count(anchor)} times, expected 1')
        out.append((path, text.replace(anchor, new)))
    for src, rel in COPIES:
        if (root / rel).exists():
            raise SystemExit(f'{rel}: already exists')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=HERE.parents[3])
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args(argv)
    edits = plan(args.root)
    for path, text in edits:
        print(('write ' if args.apply else 'would write ') + str(path.relative_to(args.root)))
        if args.apply:
            path.write_text(text, encoding='utf8', newline='\n')
    for src, rel in COPIES:
        print(('copy ' if args.apply else 'would copy ') + rel)
        if args.apply:
            shutil.copyfile(HERE / src, args.root / rel)
    return 0


if __name__ == '__main__':
    sys.exit(main())
