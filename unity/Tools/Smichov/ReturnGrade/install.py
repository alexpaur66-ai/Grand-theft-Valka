"""Anchored installer: chain the Anděl return grade into geometry.elevation().

Dry run by default; --apply writes. Each anchor must match exactly once or
nothing is written. Refuses CRLF files and a second install. Needs #324
(AndelReturn) installed first, because the grade reads its profile.csv.

  python3 -I unity/Tools/Smichov/ReturnGrade/install.py [--repo PATH] [--apply]

Then rebake from the repository root (needs scipy):

  python3 -B unity/Tools/Smichov/street.py

Expected on main cdf4b6a + #324 9ee85cd + this: see README "Rehearsal".
"""
import argparse
import sys
from pathlib import Path

REL = 'unity/Tools/Smichov/geometry.py'
EDITS = [
    ("from DriveLinks.terrain import reshape as grade_connector\n",
     "from DriveLinks.terrain import reshape as grade_connector\n"
     "from ReturnGrade.terrain import reshape as return_grade\n"),
    ("    val = grade_connector(x, z, district_elevation(x, z))\n",
     "    val = return_grade(x, z, grade_connector(x, z, district_elevation(x, z)))\n"),
]
MARK = 'from ReturnGrade.terrain import reshape as return_grade'
NEEDS = 'unity/Tools/Smichov/AndelReturn/profile.csv'


def plan(repo):
    repo = Path(repo)
    if not (repo / NEEDS).is_file():
        raise SystemExit(f'{NEEDS} missing: install #324 (AndelReturn) first')
    path = repo / REL
    raw = path.read_bytes()
    if b'\r\n' in raw:
        raise SystemExit(f'{REL}: CRLF line endings, refusing')
    text = raw.decode('utf-8')
    if MARK in text:
        raise SystemExit(f'{REL}: already installed')
    counts = [text.count(old) for old, _ in EDITS]
    if counts != [1] * len(EDITS):
        raise SystemExit(f'{REL}: anchor counts {counts}, expected {[1] * len(EDITS)}')
    for old, new in EDITS:
        text = text.replace(old, new, 1)
    return path, text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=Path(__file__).resolve().parents[4])
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    path, text = plan(a.repo)
    print(('write ' if a.apply else 'would write ') + str(path))
    if a.apply:
        path.write_bytes(text.encode('utf-8'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
