"""Archive installer for the prototype on its pre-integration base.

The game has its own integrated runtime and assets. This installer refuses
to run there. See README.md for the production bake and checks.

Copies three new C# files and makes six one-line anchored edits to
Assets/PragueDrive/Runtime/FlatView.cs. Every anchor must match exactly
once, the file must use LF line endings and must not already contain the
locker; otherwise nothing is written. Afterwards run
`python3 unity/Tools/metadata.py` to add the .meta files.

    python3 -I -B unity/Tools/Photo/PrintLocker/install.py [--root <repo>] [--apply]
"""
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
COPIES = (
    ('Runtime/PrintLocker.cs', 'unity/Assets/PragueDrive/Flats/PrintLocker.cs'),
    ('Runtime/PrintLockerSite.g.cs', 'unity/Assets/PragueDrive/Flats/PrintLockerSite.g.cs'),
    ('Runtime/FlatView.PrintLocker.cs', 'unity/Assets/PragueDrive/Runtime/FlatView.PrintLocker.cs'),
)
TARGET = 'unity/Assets/PragueDrive/Runtime/FlatView.cs'
EDITS = (
    # Constructor: own the compartment next to the home-frame rack.
    ('            rack = new WallPrintRack<Texture2D>(ReleaseUnused);\n',
     '            rack = new WallPrintRack<Texture2D>(ReleaseUnused);\n'
     '            locker = new PrintLocker<Texture2D>(ReleaseUnused, t => t);\n'),
    # Street prompt when no flat door is near.
    ('return place == null ? "" : place == visit.Shop',
     'return place == null ? LockerPrompt(street) : place == visit.Shop'),
    # Street action when no flat door is near.
    ('            if (place == null) return "";\n',
     '            if (place == null) return UseLocker(street, chooseShopPrint);\n'),
    # Esc / B cancels a pending locker choice like a print choice.
    ('internal bool CancelPrintChoice() => CancelShopChoice() || CancelWallPrintChoice();',
     'internal bool CancelPrintChoice() => CancelShopChoice() || CancelWallPrintChoice() || CancelLockerChoice();'),
    # A print in the compartment survives a newer photo.
    ('!desk.Holds(paper) && !rack.Holds(paper))',
     '!desk.Holds(paper) && !rack.Holds(paper) && !locker.Holds(paper))'),
    # End of drive.
    ('            rack.Clear();\n',
     '            rack.Clear();\n            locker.Clear();\n'),
)


def plan(root):
    path = root / TARGET
    raw = path.read_bytes()
    if b'\r\n' in raw:
        raise SystemExit(f'{TARGET}: CRLF line endings, refusing')
    text = raw.decode('utf-8')
    if 'PrintLocker' in text:
        raise SystemExit(f'{TARGET}: already installed, refusing')
    for _, dest in COPIES:
        if (root / dest).exists():
            raise SystemExit(f'{dest} exists, refusing')
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f'Anchor matched {n} times, expected 1: {old!r}')
        text = text.replace(old, new)
    return path, text


def main(argv):
    root = pathlib.Path(argv[argv.index('--root') + 1]) if '--root' in argv else HERE.parents[3]
    path, text = plan(root)
    print(f'{len(EDITS)} anchors matched once each in {TARGET}; {len(COPIES)} new files')
    if '--apply' not in argv:
        print('Dry run. Add --apply to write.')
        return 0
    for src, dest in COPIES:
        shutil.copyfile(HERE / src, root / dest)
    path.write_bytes(text.encode('utf-8'))
    print('Installed. Next: python3 unity/Tools/metadata.py')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
