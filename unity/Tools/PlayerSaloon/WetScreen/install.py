"""Anchored integration for the saloon wet screen (tasks 428–430). Not applied in this PR.

Dry run by default. With --apply it:
  * copies SaloonWipers.cs and SaloonWetScreen.cs to Assets/PragueDrive/Cabin/
    and SaloonWet.bytes to Assets/PragueDrive/Resources/Car/ (new files only);
  * edits PragueRainGlass.hlsl so _PragueRainWipe.w == 2 selects the saloon
    arc set (constants from layout.json);
  * adds the two .cs files to unity/Checks/Cabin/Cabin.csproj.
Every anchor must match exactly once, files must use LF, and a second run is
refused; otherwise nothing is written. Run unity/Tools/metadata.py --write
afterwards for the new .meta files.

    python3 -B unity/Tools/PlayerSaloon/WetScreen/install.py [--root DIR] [--apply]
"""
import argparse
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
SHADER = 'Assets/PragueDrive/Resources/Shaders/PragueRainGlass.hlsl'
CSPROJ = 'Checks/Cabin/Cabin.csproj'
COPIES = {'SaloonWipers.cs': 'Assets/PragueDrive/Cabin/SaloonWipers.cs',
          'SaloonWetScreen.cs': 'Assets/PragueDrive/Cabin/SaloonWetScreen.cs',
          'SaloonWet.bytes': 'Assets/PragueDrive/Resources/Car/SaloonWet.bytes'}
TERNARIES = ('HEIGHT', 'INNER', 'OUTER', 'DRIVER', 'PASSENGER', 'LIMIT_DRIVER', 'LIMIT_PASSENGER')
NAMES = dict(HEIGHT='height', INNER='inner', OUTER='outer', DRIVER='driver', PASSENGER='passenger',
             LIMIT_DRIVER='driverLimit', LIMIT_PASSENGER='passengerLimit')


def shader_edits():
    s = json.loads((HERE / 'layout.json').read_text(encoding='utf8'))['shader']
    block = ('static const float RG_CROSS_LIMIT_DRIVER = 1.9198622, RG_CROSS_LIMIT_PASSENGER = 1.5707963;\n'
             '// Saloon linkage arc from Tools/PlayerSaloon/WetScreen/layout.json (_PragueRainWipe.w == 2).\n'
             f"static const float RG_SALOON_HEIGHT = {s['RG_SALOON_HEIGHT']}, RG_SALOON_DRIVER = {s['RG_SALOON_DRIVER']}, "
             f"RG_SALOON_PASSENGER = {s['RG_SALOON_PASSENGER']};\n"
             f"static const float RG_SALOON_INNER = {s['RG_SALOON_INNER']}, RG_SALOON_OUTER = {s['RG_SALOON_OUTER']};\n"
             f"static const float RG_SALOON_LIMIT_DRIVER = {s['RG_SALOON_LIMIT_DRIVER']}, "
             f"RG_SALOON_LIMIT_PASSENGER = {s['RG_SALOON_LIMIT_PASSENGER']};\n")
    edits = [('static const float RG_CROSS_LIMIT_DRIVER = 1.9198622, RG_CROSS_LIMIT_PASSENGER = 1.5707963;\n', block),
             ('RainGlassSample RainGlassEvaluate(float3 pane, bool crossover)\n',
              'RainGlassSample RainGlassEvaluate(float3 pane, bool crossover, bool saloon)\n'),
             ('    bool crossover = _PragueRainWipe.w > .5;\n',
              '    bool crossover = _PragueRainWipe.w > .5;   // the saloon pane (2) also carries (x, s) in UV0\n'
              '    bool saloon = _PragueRainWipe.w > 1.5;\n'),
             ('    RainGlassSample r = RainGlassEvaluate(pane, crossover);\n',
              '    RainGlassSample r = RainGlassEvaluate(pane, crossover, saloon);\n')]
    for key in TERNARIES:
        var = NAMES[key]
        old = f'    float {var} = crossover ? RG_CROSS_{key} : RG_{key};\n'
        edits.append((old, f'    float {var} = saloon ? RG_SALOON_{key} : crossover ? RG_CROSS_{key} : RG_{key};\n'))
    return edits


CSPROJ_EDITS = [('    <Compile Include="../../Assets/PragueDrive/Cabin/CrossoverWipers.cs" />\n',
                 '    <Compile Include="../../Assets/PragueDrive/Cabin/CrossoverWipers.cs" />\n'
                 '    <Compile Include="../../Assets/PragueDrive/Cabin/SaloonWipers.cs" />\n'
                 '    <Compile Include="../../Assets/PragueDrive/Cabin/SaloonWetScreen.cs" />\n')]


def plan(root):
    out, problems = {}, []
    for rel, edits in ((SHADER, shader_edits()), (CSPROJ, CSPROJ_EDITS)):
        path = root / rel
        text = path.read_bytes().decode('utf8')
        if '\r' in text:
            problems.append(f'{rel}: CRLF line endings')
            continue
        if 'RG_SALOON_' in text or 'SaloonWipers.cs' in text:
            problems.append(f'{rel}: already installed')
            continue
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                problems.append(f'{rel}: anchor found {n} times: {old.strip()[:70]}')
                continue
            text = text.replace(old, new)
        out[rel] = text
    for src, rel in COPIES.items():
        if (root / rel).exists():
            problems.append(f'{rel}: already exists')
    return out, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', type=Path, default=UNITY, help='the unity/ folder to change')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args(argv)
    out, problems = plan(a.root)
    if problems:
        print('\n'.join(problems))
        return 1
    n = len(shader_edits()) + len(CSPROJ_EDITS)
    if not a.apply:
        print(f'dry run: {n} anchors match once each; {len(COPIES)} new files; nothing written')
        return 0
    for rel, text in out.items():
        (a.root / rel).write_bytes(text.encode('utf8'))
    for src, rel in COPIES.items():
        shutil.copyfile(HERE / src, a.root / rel)
    print(f'applied {n} anchored edits and copied {len(COPIES)} files; run unity/Tools/metadata.py --write')
    return 0


if __name__ == '__main__':
    sys.exit(main())
