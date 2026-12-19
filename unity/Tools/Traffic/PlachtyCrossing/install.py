"""Install the Plachty zebra walk group runtime. Dry run unless --apply.

Copies Runtime/ZebraWalkers.cs into Assets/PragueDrive/Crowd/ and makes one
anchored edit to unity/Checks/Crowd/Crowd.csproj so the Crowd check project
compiles it. The anchor must match exactly once, files must use LF line
endings and nothing may be installed already; otherwise nothing is written.
Game wiring (constructing the group and feeding it cars) is in HOOKS.md and
belongs to the integrator. Afterwards run `python3 unity/Tools/metadata.py --write`.

    python3 -I -B unity/Tools/Traffic/PlachtyCrossing/install.py [--root <repo>] [--apply]
"""
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
COPIES = (('Runtime/ZebraWalkers.cs', 'unity/Assets/PragueDrive/Crowd/ZebraWalkers.cs'),)
EDITS = {
    'unity/Checks/Crowd/Crowd.csproj': (
        ('    <Compile Include="$(PD)/Crowd/Footprints.cs" />\n',
         '    <Compile Include="$(PD)/Crowd/Footprints.cs" />\n'
         '    <Compile Include="$(PD)/Crowd/ZebraWalkers.cs" />\n'),
    ),
}


def plan(root):
    out = {}
    for _, dest in COPIES:
        if (root / dest).exists():
            raise SystemExit(f'{dest} exists, refusing')
    for rel, edits in EDITS.items():
        raw = (root / rel).read_bytes()
        if b'\r\n' in raw:
            raise SystemExit(f'{rel}: CRLF line endings, refusing')
        text = raw.decode('utf-8')
        if 'ZebraWalkers' in text:
            raise SystemExit(f'{rel}: already installed, refusing')
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f'{rel}: anchor matched {n} times, expected 1: {old!r}')
            text = text.replace(old, new)
        out[rel] = text
    return out


def main(argv):
    root = pathlib.Path(argv[argv.index('--root') + 1]) if '--root' in argv else HERE.parents[3]
    texts = plan(root)
    print(f'{sum(len(e) for e in EDITS.values())} anchor matched once; {len(COPIES)} new file')
    if '--apply' not in argv:
        print('Dry run. Add --apply to write.')
        return 0
    for src, dest in COPIES:
        shutil.copyfile(HERE / src, root / dest)
    for rel, text in texts.items():
        (root / rel).write_bytes(text.encode('utf-8'))
    print('Installed. Next: python3 unity/Tools/metadata.py --write')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
