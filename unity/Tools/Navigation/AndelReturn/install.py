"""Insert the four-block return into Wayfinding.cs (tasks 464-466). Not applied in this PR.

python3 -B unity/Tools/Navigation/AndelReturn/install.py            # dry run, writes nothing
python3 -B unity/Tools/Navigation/AndelReturn/install.py --apply    # edit the checkout
python3 -B unity/Tools/Navigation/AndelReturn/install.py --root DIR [--apply]

One edit: the Road literal from road.cs.txt goes immediately before the last branch
(U Starého židovského hřbitova). The anchor must match exactly once. A second run,
CRLF line endings or a stale road.cs.txt are refused. Expected: "1 anchor, 1 match".
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'unity/Assets/PragueDrive/Wayfinding/Wayfinding.cs'
ANCHOR = '                // Pass north of the parked pair on U Starého židovského hřbitova.\n'
MARKER = 'Navigation/AndelReturn, tasks 464-466'


def patched(text, road):
    if '\r' in text:
        raise SystemExit('refused: CRLF line endings in ' + TARGET)
    if MARKER in text:
        raise SystemExit('refused: already installed')
    count = text.count(ANCHOR)
    if count != 1:
        raise SystemExit(f'refused: anchor matched {count} times, expected 1')
    return text.replace(ANCHOR, road + ANCHOR)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(HERE.parents[3]))
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv)
    path = Path(a.root) / TARGET
    road = (HERE / 'road.cs.txt').read_text(encoding='utf-8')
    new = patched(path.read_text(encoding='utf-8'), road)
    added = new.count('\n') - path.read_text(encoding='utf-8').count('\n')
    if a.apply:
        path.write_text(new, encoding='utf-8', newline='\n')
    print(f"{'applied' if a.apply else 'dry run'}: 1 anchor, 1 match, +{added} lines in {TARGET}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
