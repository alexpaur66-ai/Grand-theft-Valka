"""Reproduce or reverse the zero-context source patch for the crossover cluster."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PATCH = HERE / 'cluster.diff'
ARCHIVE = HERE / 'cluster-sources.zip'
BASE = '382314a'
FITTED = '1484c56'
COCKPIT = 'unity/Tools/PlayerCar/cockpit.py'
READINGS = 'unity/Assets/PragueDrive/Cabin/CabinReadings.cs'
CABIN = 'unity/Assets/PragueDrive/Cabin/CrossoverCabin.cs'
PATHS = (COCKPIT, READINGS, CABIN, 'unity/Tools/PlayerCar/test_cockpit.py',
         'unity/Tools/PlayerCar/test_runtime.py', 'unity/Checks/Cabin/Program.cs',
         'unity/Checks/Cabin/Cabin.csproj', 'unity/Checks/Cabin/MirrorUnityShim.cs')


def check_archive():
    """Verify the patch and the complete before/after sources without Git."""
    expected = {f'{revision}/{key}' for revision in (BASE, FITTED) for key in PATHS}
    with ZipFile(ARCHIVE) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        names = archive.namelist()
        if (set(manifest['sources']) != expected or set(names) != expected | {'manifest.json'}
                or len(names) != len(expected) + 1):
            raise ValueError('Unexpected set of archived cluster sources')
        for name, digest in manifest['sources'].items():
            if sha256(archive.read(name)).hexdigest() != digest:
                raise ValueError(f'Archive checksum mismatch for {name}')
        patch = PATCH.read_bytes().replace(b'\r\n', b'\n')
        if sha256(patch).hexdigest() != manifest['patch_sha256']:
            raise ValueError('cluster.diff differs from the archived patch checksum')


def copy_sources(target, revision, paths=PATHS):
    with ZipFile(ARCHIVE) as archive:
        for key in paths:
            path = target / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.read(f'{revision}/{key}'))


def apply(root, *, reverse=False):
    command = ['git', 'apply', '--unidiff-zero']
    if reverse:
        command.append('--reverse')
    subprocess.run([*command, str(PATCH)], cwd=root, check=True)


def zero_context_diff():
    """Reproduce the archived cluster patch without including later features."""
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        copy_sources(work / 'a', BASE)
        copy_sources(work / 'b', FITTED)
        result = subprocess.run(['git', 'diff', '--no-index', '--no-color', '-U0', 'a', 'b'],
                                cwd=work, text=True, capture_output=True)
        if result.returncode not in (0, 1):
            raise RuntimeError(result.stderr.strip())
    return result.stdout.replace('a/a/', 'a/').replace('b/b/', 'b/')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--root', type=Path, help='apply the patch to a pre-cluster checkout')
    mode.add_argument('--check', action='store_true', help='check the archived cluster.diff')
    mode.add_argument('--write-diff', action='store_true', help=f'write the source diff from {BASE} to {FITTED}')
    parser.add_argument('--reverse', action='store_true', help='restore the source baseline under --root')
    args = parser.parse_args()
    if args.reverse and not args.root:
        parser.error('--reverse requires --root')
    if args.root:
        apply(args.root, reverse=args.reverse)
    elif args.write_diff:
        PATCH.write_text(zero_context_diff(), encoding='utf8')
    else:
        try:
            check_archive()
        except ValueError as error:
            parser.exit(1, f'{error}\n')
        print('cluster.diff and archived sources match their checksums')


if __name__ == '__main__':
    main()
