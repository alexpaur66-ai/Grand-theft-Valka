"""Reproduce or reverse the zero-context source patch for the crossover cluster."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PATCH = HERE / 'cluster.diff'
BASE = '382314a'
COCKPIT = 'unity/Tools/PlayerCar/cockpit.py'
READINGS = 'unity/Assets/PragueDrive/Cabin/CabinReadings.cs'
CABIN = 'unity/Assets/PragueDrive/Cabin/CrossoverCabin.cs'
PATHS = (COCKPIT, READINGS, CABIN, 'unity/Tools/PlayerCar/test_cockpit.py',
         'unity/Tools/PlayerCar/test_runtime.py', 'unity/Checks/Cabin/Program.cs',
         'unity/Checks/Cabin/Cabin.csproj', 'unity/Checks/Cabin/MirrorUnityShim.cs')


def copy_sources(source, target):
    for key in PATHS:
        path = target / key
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / key, path)


def apply(root, *, reverse=False):
    command = ['git', 'apply', '--unidiff-zero']
    if reverse:
        command.append('--reverse')
    subprocess.run([*command, str(PATCH)], cwd=root, check=True)


def zero_context_diff(root=REPO, *, baseline=None):
    """Compare the integrated source against the restored or specified baseline."""
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        copy_sources(root, work / 'b')
        if baseline:
            for key in PATHS:
                path = work / 'a' / key
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(subprocess.check_output(['git', 'show', f'{baseline}:{key}'], cwd=root))
        else:
            copy_sources(root, work / 'a')
            apply(work / 'a', reverse=True)
        result = subprocess.run(['git', 'diff', '--no-index', '--no-color', '-U0', 'a', 'b'],
                                cwd=work, text=True, capture_output=True)
        if result.returncode not in (0, 1):
            raise RuntimeError(result.stderr.strip())
    return result.stdout.replace('a/a/', 'a/').replace('b/b/', 'b/')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--root', type=Path, help='apply the patch to a pre-cluster checkout')
    mode.add_argument('--check', action='store_true', help='reproduce cluster.diff from live sources')
    mode.add_argument('--write-diff', action='store_true', help=f'write the source diff against {BASE}')
    parser.add_argument('--reverse', action='store_true', help='restore the source baseline under --root')
    args = parser.parse_args()
    if args.reverse and not args.root:
        parser.error('--reverse requires --root')
    if args.root:
        apply(args.root, reverse=args.reverse)
    elif args.write_diff:
        PATCH.write_text(zero_context_diff(baseline=BASE), encoding='utf8')
    elif PATCH.read_text(encoding='utf8') != zero_context_diff():
        parser.exit(1, 'cluster.diff differs from the integrated source. Run --write-diff.\n')
    else:
        print('cluster.diff is current')


if __name__ == '__main__':
    main()
