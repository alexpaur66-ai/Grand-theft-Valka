"""Install the Anděl desk contact sheet (tasks 500–502). Dry run by default.

    python3 -B unity/Tools/Flats/CityDesk/install.py [--root DIR] [--apply]
    python3 -B unity/Tools/metadata.py --write     # after --apply

Every edit is anchored on exact text that must occur exactly once (count
checked before anything is written). A second run, CRLF files or a missing
anchor are refused and nothing is written.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
G = 'unity/Assets/PragueDrive/'

EDITS = [
    (G + 'Flats/PrintShopDesk.cs',
     '        internal int Count => recent.Count;\n',
     '        internal int Count => recent.Count;\n'
     '        // Read-only view for the Anděl desk contact sheet, newest first.\n'
     '        internal T RecentAt(int i) => i >= 0 && i < recent.Count ? recent[i] : null;\n'),
    (G + 'Flats/WallPrintRack.cs',
     '        internal int Offered => offers.Count;\n',
     '        internal int Offered => offers.Count;\n'
     '        // Read-only view for the Anděl desk contact sheet, newest first.\n'
     '        internal bool OfferAt(int i, out T handle, out int width, out int height)\n'
     '        {\n'
     '            bool ok = i >= 0 && i < offers.Count;\n'
     '            handle = ok ? offers[i].Handle : null;\n'
     '            width = ok ? offers[i].W : 0;\n'
     '            height = ok ? offers[i].H : 0;\n'
     '            return ok;\n'
     '        }\n'),
    (G + 'Resources/Flats/CityPlan.csv',
     'use,lamp,-2.532300,0.945700\n',
     'use,lamp,-2.532300,0.945700\nuse,desk,-3.330000,1.000000\n'),
    (G + 'Runtime/FlatView.cs',
     '            if (visit.Near("print")) return WallPrintPrompt(pad);\n',
     '            if (AtDesk) return DeskPrompt(pad);\n'
     '            if (visit.Near("print")) return WallPrintPrompt(pad);\n'),
    (G + 'Runtime/FlatView.cs',
     '                if (visit.Near("print")) return UseHomeFrame(chooseShopPrint);\n',
     '                if (AtDesk) return ToggleDesk();\n'
     '                if (visit.Near("print")) return UseHomeFrame(chooseShopPrint);\n'),
    (G + 'Runtime/FlatView.cs',
     '            if (InShop) UpdateShop();\n',
     '            StepDesk();\n'
     '            if (InShop) UpdateShop();\n'),
    (G + 'Runtime/FlatView.cs',
     '            else CancelWallPrintChoice();\n            ClearWindow();\n',
     '            else CancelWallPrintChoice();\n            sheet.Close();\n            ClearWindow();\n'),
    (G + 'Runtime/FlatView.cs',
     '            bool inspected = CloseShopInspection();\n',
     '            bool inspected = CloseShopInspection() | sheet.Close();\n'),
    (G + 'Runtime/FlatView.cs',
     '            rack.Clear();\n            DisposeLocker();\n',
     '            sheet.Clear();\n            rack.Clear();\n            DisposeLocker();\n'),
    (G + 'Runtime/PragueGame.cs',
     '        internal Texture2D InspectedPrint => flats?.InspectedPrint;\n',
     '        internal Texture2D InspectedPrint => flats?.InspectedPrint;\n'
     '        internal CityContactSheet<Texture2D> DeskSheet => flats?.DeskSheet;\n'
     '        internal Texture2D DeskProof => flats?.DeskProof;\n'),
    (G + 'Runtime/PragueGame.cs',
     '                if (flats.CloseShopInspection())\n                {\n                    messageLeft = 0;\n',
     '                if (flats.CloseShopInspection() || flats.CloseDeskSheet())\n                {\n                    messageLeft = 0;\n'),
    (G + 'Runtime/DrivePanel.cs',
     '            if (game.InspectedPrint is Texture2D paper && paper)\n',
     '            if (game.DeskSheet is CityContactSheet<Texture2D> deskSheet)\n'
     '            {\n'
     '                ContactSheet(deskSheet, game.DeskProof, game.PadEnabled);\n'
     '                return;\n'
     '            }\n'
     '            if (game.InspectedPrint is Texture2D paper && paper)\n'),
    # Check projects that compile FlatView.cs or glob Flats/*.cs.
    ('unity/Checks/PhotoLoop/PhotoLoop.csproj',
     '$(Game)/Flats/PrintShopDesk.cs;$(Game)/Runtime/FlatView.cs;',
     '$(Game)/Flats/PrintShopDesk.cs;$(Game)/Flats/CityContactSheet.cs;$(Game)/Flats/CityDeskLayout.g.cs;'
     '$(Game)/Runtime/FlatView.CityDesk.cs;$(Game)/Runtime/FlatView.cs;'),
]

COPIES = [
    ('Runtime/CityContactSheet.cs', G + 'Flats/CityContactSheet.cs'),
    ('Runtime/CityDeskLayout.g.cs', G + 'Flats/CityDeskLayout.g.cs'),
    ('Runtime/FlatView.CityDesk.cs', G + 'Runtime/FlatView.CityDesk.cs'),
    ('Runtime/DrivePanel.CityDesk.cs', G + 'Runtime/DrivePanel.CityDesk.cs'),
    ('CityDeskProof.png', G + 'Resources/Flats/CityDeskProof.png'),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=DEFAULT_ROOT)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    # Re-scan per edit so that several edits to one file see each other.
    texts, problems = {}, []
    originals = {}
    for rel, old, new in EDITS:
        path = os.path.join(root, rel)
        if rel not in originals:
            if not os.path.exists(path):
                problems.append('missing ' + rel)
                originals[rel] = None
                continue
            data = open(path, 'rb').read()
            if b'\r\n' in data:
                problems.append('CRLF in ' + rel)
            originals[rel] = data.decode('utf-8')
            texts[rel] = originals[rel]
            for marker in ('CityContactSheet', 'use,desk,', 'CloseDeskSheet', 'RecentAt(', 'OfferAt(', 'StepDesk();'):
                if marker in originals[rel]:
                    problems.append('already installed (%s): %s' % (marker, rel))
                    break
        if originals[rel] is None:
            continue
        n = texts[rel].count(old)
        if n != 1:
            problems.append('%s: anchor found %d times: %r' % (rel, n, old[:60]))
            continue
        texts[rel] = texts[rel].replace(old, new, 1)
    for _, dst in COPIES:
        if os.path.exists(os.path.join(root, dst)):
            problems.append('already exists: ' + dst)
    if problems:
        for p in problems:
            print('REFUSED  ' + p)
        return 1
    for rel in texts:
        print(('edit     ' if a.apply else 'would edit ') + rel)
    for src, dst in COPIES:
        print(('copy     ' if a.apply else 'would copy ') + dst)
    print('%d anchored edits in %d files, %d new files' % (len(EDITS), len(texts), len(COPIES)))
    if not a.apply:
        return 0
    for rel, text in texts.items():
        with open(os.path.join(root, rel), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    for src, dst in COPIES:
        shutil.copyfile(os.path.join(HERE, src), os.path.join(root, dst))
    return 0


if __name__ == '__main__':
    sys.exit(main())
