"""Scratch install and .NET checks for the Anděl desk (tasks 500–502).

Copies the repository's unity/ folder into a temporary directory, applies
install.py there (the working tree is never touched), then runs this
packet's check and the existing PhotoLoop, PrintShop and FootTraffic checks
against the patched copy. Needs .NET 8 (DOTNET or dotnet on PATH).

    python3 -B unity/Tools/Flats/CityDesk/run_check.py [--keep]
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))


def run(cmd, **kw):
    print('$ ' + ' '.join(cmd), flush=True)
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    out = (p.stdout + p.stderr).strip().splitlines()
    for line in out[-40:]:
        print('  ' + line)
    return p.returncode, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--keep', action='store_true')
    a = ap.parse_args()
    dotnet = os.environ.get('DOTNET') or shutil.which('dotnet') or '/tmp/dn/sdk/dotnet'
    scratch = tempfile.mkdtemp(prefix='citydesk-')
    try:
        ignore = shutil.ignore_patterns('bin', 'obj', 'Library', 'Temp', '*.laz', '*.zip')
        shutil.copytree(os.path.join(ROOT, 'unity', 'Assets'), os.path.join(scratch, 'unity', 'Assets'), ignore=ignore)
        shutil.copytree(os.path.join(ROOT, 'unity', 'Checks'), os.path.join(scratch, 'unity', 'Checks'), ignore=ignore)
        shutil.copytree(os.path.join(ROOT, 'unity', 'Tools'), os.path.join(scratch, 'unity', 'Tools'), ignore=ignore)
        for extra in ('ProjectSettings', 'Packages'):
            shutil.copytree(os.path.join(ROOT, 'unity', extra), os.path.join(scratch, 'unity', extra), ignore=ignore)
        results = {}
        code, _ = run([sys.executable, '-B', os.path.join(HERE, 'install.py'), '--root', scratch, '--apply'])
        results['install'] = code
        code, out = run([sys.executable, '-B', os.path.join(HERE, 'install.py'), '--root', scratch])
        results['second run refused'] = 0 if code == 1 and any('already' in l for l in out) else 1
        meta = os.path.join(scratch, 'unity', 'Tools', 'metadata.py')
        code, out = run([sys.executable, '-B', meta, '--write'], cwd=scratch)
        results['metadata.py --write'] = code
        code, _ = run([sys.executable, '-B', meta], cwd=scratch)
        results['metadata.py check after write'] = code
        check = os.path.join(scratch, 'desk-check')
        shutil.copytree(os.path.join(HERE, 'Check'), check, ignore=ignore)
        code, _ = run([dotnet, 'run', '-c', 'Release', '--project', check, '-p:Root=' + scratch])
        results['CityDesk check'] = code
        for name in ('PhotoLoop', 'PrintShop', 'FootTraffic', 'WallPrint', 'DistrictMap'):
            code, _ = run([dotnet, 'run', '-c', 'Release', '--project',
                           os.path.join(scratch, 'unity', 'Checks', name)])
            results[name] = code
        print()
        for k, v in results.items():
            print(('PASS  ' if v == 0 else 'FAIL  ') + k)
        return 0 if all(v == 0 for v in results.values()) else 1
    finally:
        if a.keep:
            print('scratch kept at ' + scratch)
        else:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
