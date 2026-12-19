"""Anchored installer for ReturnWalks (tasks 467–469). Dry run unless --apply.

Edits three shared files; every anchor must match exactly once or nothing is written:

  unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv
                                     appends the 13 ReturnWalks rows after the
                                     221 shipped rows, leaving those bytes as
                                     they are (routes.py on main does not
                                     reproduce the shipped table, so it is not
                                     rerun here)

  unity/Tools/Crowd/routes.py        reads ReturnWalks.csv and appends its rows
                                     after HillLife (production rows 221–233)
  unity/Checks/Crowd/Program.cs      expects 234 rows instead of 221, and keeps
                                     the hill study's 216–220 comparison to its
                                     own five rows

Then, from the repository root:

  python3 -I unity/Tools/Crowd/ReturnWalks/install.py --apply
  dotnet run -c Release --project unity/Checks/Crowd

Expected: the header and first 221 rows of Promenades.csv are byte-identical
and 13 rows are appended. A second run and CRLF files are refused.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]

EDITS = [
    ('unity/Tools/Crowd/routes.py',
     "HILL_ROWS = Path(__file__).resolve().parent / 'HillLife/HillLife.csv'\n",
     "HILL_ROWS = Path(__file__).resolve().parent / 'HillLife/HillLife.csv'\n"
     "RETURN_ROWS = Path(__file__).resolve().parent / 'ReturnWalks/ReturnWalks.csv'\n"),
    ('unity/Tools/Crowd/routes.py',
     "    rows.extend(hill)\n    return rows\n",
     "    rows.extend(hill)\n"
     "    # ReturnWalks (tasks 467–469) follows HillLife at 221–233, on the\n"
     "    # pavements of the four-block return from Na Bělidle to Nádražní.\n"
     "    with RETURN_ROWS.open(encoding='ascii', newline='') as f:\n"
     "        assert f.readline().strip() == HEADER, RETURN_ROWS\n"
     "        back = [[float(value) for value in row] for row in csv.reader(f)]\n"
     "    assert len(back) == 13 and all(len(row) == 12 for row in back), RETURN_ROWS\n"
     "    rows.extend(back)\n"
     "    return rows\n"),
    ('unity/Checks/Crowd/Program.cs',
     '        Check(lines.Length == 1 + 221, "Expected 213 original, 3 Ženské domovy and 5 hill residents");\n',
     '        Check(lines.Length == 1 + 234, "Expected 213 original, 3 Ženské domovy, 5 hill and 13 return residents");\n'),
    ('unity/Checks/Crowd/Program.cs',
     '        Check(people.Length == 221 && people[212].Role == 5, "Locker customer is no longer resident 212");\n',
     '        Check(people.Length == 234 && people[212].Role == 5, "Locker customer is no longer resident 212");\n'),
    ('unity/Checks/Crowd/Program.cs',
     '              rows.Skip(1).SequenceEqual(production.Skip(first+1)), "The hill study must own production rows 216–220");\n',
     '              rows.Skip(1).SequenceEqual(production.Skip(first+1).Take(5)), "The hill study must own production rows 216–220");\n'),
    ('unity/Checks/Crowd/Program.cs',
     '        var hill = Street.Residents.Skip(first).ToArray();\n',
     '        var hill = Street.Residents.Skip(first).Take(5).ToArray();\n'),
]


PROMENADES = 'unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv'
HILL_LAST = '7,0,1.002,0.932,1.26,0.66,-138.07,-1596.28,-153.38,-1581.01,0,0.058\n'


def plan(root):
    texts = {}
    raw = (root / PROMENADES).read_bytes()
    if b'\r\n' in raw:
        raise SystemExit(f'{PROMENADES}: CRLF line endings, refusing')
    table = raw.decode('ascii')
    if table.count('\n') != 1 + 221 or not table.endswith(HILL_LAST):
        raise SystemExit(f'{PROMENADES}: expected 221 rows ending with the last HillLife row '
                         f'(found {table.count(chr(10)) - 1} rows); already installed?')
    rows = (Path(__file__).resolve().parent / 'ReturnWalks.csv').read_text(encoding='ascii')
    texts[PROMENADES] = table + rows.split('\n', 1)[1]
    for rel, old, new in EDITS:
        path = root / rel
        if rel not in texts:
            raw = path.read_bytes()
            if b'\r\n' in raw:
                raise SystemExit(f'{rel}: CRLF line endings, refusing')
            texts[rel] = raw.decode('utf-8')
            if 'ReturnWalks' in texts[rel] or '1 + 234' in texts[rel]:
                raise SystemExit(f'{rel}: already installed')
        text = texts[rel]
        if text.count(old) != 1:
            raise SystemExit(f'{rel}: anchor matched {text.count(old)} times, expected 1:\n{old}')
        texts[rel] = text.replace(old, new)
    return texts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--root', type=Path, default=ROOT)
    args = ap.parse_args()
    texts = plan(args.root)
    for rel, text in texts.items():
        print(('write ' if args.apply else 'would write ') + rel)
        if args.apply:
            (args.root / rel).write_bytes(text.encode('ascii' if rel.endswith('.csv') else 'utf-8'))
    if not args.apply:
        print('dry run: nothing written (use --apply)')


if __name__ == '__main__':
    sys.exit(main())
