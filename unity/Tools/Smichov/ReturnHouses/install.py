"""Anchored integration for the return houses (tasks 455–457). Dry run by default.

Two one-line edits in unity/Tools/Architecture/distance.py, each anchor must match exactly once:

1. distance.py `District.__init__` unions the view band of the 652 m return
   (ReturnHouses/frontage.py) into its return area, so Distance plots along it
   get the existing return-street façade rule (distance_return.frontage).
   distance_return.frontage_area() itself is unchanged, so
   distance_return_check.py keeps testing only the Franty Kocourka link.
2. distance.py `District.house()` takes the measured roof top (heights.json,
   `lead` rows) for those promoted plots instead of the Distance estimate.

Plot outlines, distance-sites.json and distance-collisions.json are untouched.
After --apply, rebake from the repository root:

  python3 -B unity/Tools/Architecture/distance.py --linked
  python3 -B unity/Tools/Architecture/distance.py --linked --check

Refuses CRLF files and a second install.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ARCH = ROOT / 'unity/Tools/Architecture'
MARK = '# ReturnHouses (tasks 455-457)'
EDITS = (
    (ARCH / 'distance.py',
     '        self.return_area = distance_return.frontage_area()\n',
     '        from ReturnHouses.frontage import return_frontage  ' + MARK + '\n'
     '        self.return_area = distance_return.frontage_area().union(return_frontage())\n'),
    (ARCH / 'distance.py',
     '        height = self.height(record, site)\n',
     '        from ReturnHouses.frontage import measured_height  ' + MARK + '\n'
     '        height = measured_height(record[\'id\'], self.height(record, site))\n'),
)


def plan():
    texts = {}
    for path, anchor, text in EDITS:
        if path not in texts:
            raw = path.read_bytes()
            if b'\r\n' in raw:
                raise SystemExit(f'{path.name}: CRLF line endings, refusing')
            texts[path] = raw.decode('utf-8')
            if MARK in texts[path]:
                raise SystemExit(f'{path.name}: already installed')
        count = texts[path].count(anchor)
        if count != 1:
            raise SystemExit(f'{path.name}: anchor found {count} times, expected 1')
        texts[path] = texts[path].replace(anchor, text)
    return list(texts.items())


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--apply', action='store_true')
    args = cli.parse_args(argv)
    changes = plan()
    for path, text in changes:
        print(('write ' if args.apply else 'would write ') + str(path.relative_to(ROOT)))
        if args.apply:
            path.write_text(text, encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
