"""Install the Ženské domovy bench conversation (tasks 506–508).

Dry run by default; --apply writes. Run from the repository root:

    python3 -I unity/Tools/Crowd/DomovyLife/Pavement/install.py [--apply] [--root DIR]
    python3 unity/Tools/metadata.py --write     # one new .meta for BenchConversation.cs

Every anchor must match exactly once or nothing is written. A second run and
CRLF files are refused. Promenades.csv gains two rows at the end, so every
existing resident keeps its index.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
MARK = 'BenchConversation'
# Promenades.csv as shipped at d314c1a: 222 lines, header plus 221 residents.
PROMENADES_SHA = 'fe5d6e3c56c46d005cd4a82227821fabcc1bb5669f99f06db8baaf4f7e6bd48e'

STRIDE = 'unity/Assets/PragueDrive/Crowd/Stride.cs'
EDITS = [
    (STRIDE,
     "feet[k] = new Shoe { Height=Sole, Forward=.428f+stagger*side, Yaw=.15f*side };",
     "feet[k] = new Shoe { Height=Sole, Forward=.428f+stagger*side, Yaw=.15f*side + knees };"),
    (STRIDE,
     "            for (int k=0; k<2; k++)\n            {\n                if (seated)",
     "            float knees = seated ? BenchConversation.KneeYaw(street, person, time) : 0;\n            for (int k=0; k<2; k++)\n            {\n                if (seated)"),
    (STRIDE,
     "                look += .21f*Sin(.39f*tick);\n",
     "                look += .21f*Sin(.39f*tick);\n                look = BenchConversation.Blend(street, person, time, look);\n"),
]
for proj in ('unity/Checks/Crowd/Crowd.csproj', 'unity/Checks/Umbrellas/Umbrellas.csproj',
             'unity/Tools/Crowd/Attention/Replay/Replay.csproj', 'unity/Tools/Replay/StreetLife/Check/Check.csproj'):
    EDITS.append((proj, '<Compile Include="$(PD)/Crowd/Stride.cs" />',
                  '<Compile Include="$(PD)/Crowd/Stride.cs" />\n    <Compile Include="$(PD)/Crowd/BenchConversation.cs" />'))
EDITS.append(('unity/Tools/Crowd/DomovyStop/Replay/Replay.csproj',
              '$(PD)/Crowd/Stride.cs;', '$(PD)/Crowd/Stride.cs;$(PD)/Crowd/BenchConversation.cs;'))
EDITS.append(('unity/Tools/Input/WalkPad/LiveCheck/LiveCheck.csproj',
              '$(Assets)/Crowd/Stride.cs;', '$(Assets)/Crowd/Stride.cs;$(Assets)/Crowd/BenchConversation.cs;'))
EDITS.append(('unity/Checks/Crowd/Program.cs',
              'Check(lines.Length == 1 + 221, "Expected 213 original, 3 Ženské domovy and 5 hill residents");',
              '// BenchConversation (tasks 506–508) appends a standing pair for the seated resident 209.\n'
              '        Check(lines.Length == 1 + 223, "Expected 213 original, 3 Ženské domovy, 5 hill and 2 bench-conversation residents");'))
CROWD = 'unity/Checks/Crowd/Program.cs'
EDITS += [
    (CROWD, 'Check(people.Length == 221 && people[212].Role == 5,',
            'Check(people.Length == 223 && people[212].Role == 5,'),
    (CROWD, 'rows.Skip(1).SequenceEqual(production.Skip(first+1)), "The hill study',
            'rows.Skip(1).SequenceEqual(production.Skip(first+1).Take(5)), "The hill study'),
    (CROWD, 'var hill = Street.Residents.Skip(first).ToArray();',
            'var hill = Street.Residents.Skip(first).Take(5).ToArray();'),
]
PROMENADES = 'unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv'
TARGET = 'unity/Assets/PragueDrive/Crowd/BenchConversation.cs'


def plan(root):
    texts = {}
    for path, old, new in EDITS:
        p = root / path
        if path not in texts:
            text = p.read_bytes().decode()
            if '\r' in text:
                sys.exit(f'refused: CRLF in {path}')
            if MARK in text:
                sys.exit(f'refused: {path} already mentions {MARK}')
        else:
            text = texts[path]
        n = text.count(old)
        if n != 1:
            sys.exit(f'anchor count {n} != 1 in {path}: {old[:60]!r}')
        texts[path] = text.replace(old, new)
    csv = (root / PROMENADES).read_bytes()
    if b'\r' in csv:
        sys.exit('refused: CRLF in Promenades.csv')
    if hashlib.sha256(csv).hexdigest() != PROMENADES_SHA:
        sys.exit('refused: Promenades.csv differs from the table these rows were checked against')
    rows = (HERE / 'rows.csv').read_text().splitlines()[1:]
    texts[PROMENADES] = csv.decode() + ''.join(r + '\n' for r in rows)
    if (root / TARGET).exists():
        sys.exit('refused: BenchConversation.cs already installed')
    return texts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--root', default='.')
    args = ap.parse_args()
    root = Path(args.root).resolve()
    texts = plan(root)
    for path in texts:
        print(('write ' if args.apply else 'would write ') + path)
    print(('copy ' if args.apply else 'would copy ') + TARGET)
    if args.apply:
        for path, text in texts.items():
            (root / path).write_bytes(text.encode())
        shutil.copyfile(HERE / 'BenchConversation.cs', root / TARGET)


if __name__ == '__main__':
    main()
