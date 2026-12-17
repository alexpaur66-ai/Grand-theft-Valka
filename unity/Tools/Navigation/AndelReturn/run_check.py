"""Build and run the .NET checks against scratch copies (nothing in the checkout changes).

python3 -B unity/Tools/Navigation/AndelReturn/run_check.py [--dotnet PATH]

1. Check/ with install.py applied to a temp copy of Wayfinding.cs, twice:
   PREBAKE (missing paving supplied along the new centrelines) and production ground.
2. The existing unity/Checks/DrivePin and PinTurns on a scratch tree with the installer applied.
Writes check-output.txt. Exit 1 on any failure.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install  # noqa: E402

REPO = HERE.parents[3]
GROUND_LINE = '                var k = ground.Sample(q.X, q.Y).Kind;\n'


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dotnet', default=shutil.which('dotnet') or '/tmp/dn/sdk/dotnet')
    a = ap.parse_args()
    road = (HERE / 'road.cs.txt').read_text(encoding='utf-8')
    src = (REPO / install.TARGET).read_text(encoding='utf-8')
    patched = install.patched(src, road)
    tmp = Path(tempfile.mkdtemp(prefix='nav-return-check-'))
    log, ok = [], True
    for variant in ('PREBAKE', 'PRODUCTION'):
        text = patched
        if variant == 'PREBAKE':
            if text.count(GROUND_LINE) != 1:
                raise SystemExit('ground anchor not found exactly once')
            text = text.replace(GROUND_LINE, GROUND_LINE.replace('ground.Sample(q.X, q.Y).Kind',
                                                                 'PreBake.Kind(ground, q.X, q.Y)'))
        f = tmp / f'Wayfinding.{variant}.cs'
        f.write_text(text, encoding='utf-8')
        out = tmp / variant
        code, text_out = run([a.dotnet, 'build', '-c', 'Release', str(HERE / 'Check' / 'Check.csproj'),
                              '-o', str(out), f'-p:PatchedWayfinding={f}', f'-p:DefineConstants={variant}'])
        if code == 0:
            code, text_out = run([a.dotnet, str(out / 'Check.dll')])
        log.append(f'== Check ({variant}) exit {code}\n' + '\n'.join(
            l for l in text_out.splitlines() if l[:4] in ('PASS', 'FAIL', 'INFO', 'ALL ') or 'error' in l))
        ok &= code == 0
    # Existing production checks on a scratch tree.
    tree = tmp / 'tree'
    for rel in ('unity/Assets/PragueDrive/Simulation', 'unity/Assets/PragueDrive/Geography',
                'unity/Assets/PragueDrive/Wayfinding', 'unity/Checks/DrivePin', 'unity/Checks/PinTurns'):
        shutil.copytree(REPO / rel, tree / rel, ignore=shutil.ignore_patterns('bin', 'obj'))
    for f in ('Ground.bytes', 'Route.csv'):
        (tree / 'unity/Assets/PragueDrive/Resources/Smichov').mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / 'unity/Assets/PragueDrive/Resources/Smichov' / f, tree / 'unity/Assets/PragueDrive/Resources/Smichov' / f)
    install.main(['--root', str(tree), '--apply'])
    for name in ('DrivePin', 'PinTurns'):
        code, text_out = run([a.dotnet, 'run', '-c', 'Release', '--project', str(tree / 'unity/Checks' / name)])
        log.append(f'== unity/Checks/{name} with installer, exit {code}\n' + '\n'.join(
            l for l in text_out.splitlines() if l.startswith(('PASS', 'FAIL', 'Unhandled', '   at')) or 'error' in l)[:4000])
        ok &= code == 0
    report = '\n'.join(log) + '\n'
    (HERE / 'check-output.txt').write_text(report, encoding='utf-8', newline='\n')
    print(report)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
