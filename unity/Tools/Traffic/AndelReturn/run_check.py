"""Rebuild the scratch world and run every check for tasks 476–478.

  python3 unity/Tools/Traffic/AndelReturn/run_check.py [--scratch DIR]

Steps (scratch only, the repository is never written):
  1. copy the checkout's unity/ tree to DIR (default /tmp/andel-return-traffic)
  2. fetch #324 (9d8869c), #336 (4aa8b4a) and the #334 layout (f3c67f2) with git
  3. apply #324's street installer, set the east bound to X = 408 (Astra's
     decision on issue #7) in surfaces.py and AndelReturn/study.py, apply
     #336's grade installer and this folder's installer
  4. rebake the street (street.py, ~30 s) and the lanes (Traffic/bake.py)
  5. check Lanes.csv keeps the shipped 11 lanes byte for byte, run
     geometry_check.py, unity/Checks/Traffic and Check/ (needs dotnet 8, scipy)
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PINS = [('9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c', 'unity/Tools/Smichov/AndelReturn'),
        ('4aa8b4a', 'unity/Tools/Smichov/ReturnGrade')]
OUTER = ('OUTER = (-432, -2160, 336, 192)', 'OUTER = (-432, -2160, 408, 192)')


def run(*cmd, cwd=None, env=None):
    print('$', ' '.join(map(str, cmd)), flush=True)
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scratch', type=Path, default=Path('/tmp/andel-return-traffic'))
    a = ap.parse_args()
    s = a.scratch.resolve()
    if s.exists():
        shutil.rmtree(s)
    s.mkdir(parents=True)
    tar = subprocess.run(['git', 'archive', 'HEAD', 'unity'], cwd=REPO, check=True, capture_output=True).stdout
    subprocess.run(['tar', '-x', '-C', str(s)], input=tar, check=True)
    shutil.copytree(HERE, s/'unity/Tools/Traffic/AndelReturn', dirs_exist_ok=True)
    for sha, path in PINS:
        if subprocess.run(['git', 'cat-file', '-e', sha], cwd=REPO).returncode:
            run('git', 'fetch', '-q', 'origin', sha, cwd=REPO)
        tar = subprocess.run(['git', 'archive', sha, path], cwd=REPO, check=True, capture_output=True).stdout
        subprocess.run(['tar', '-x', '-C', str(s)], input=tar, check=True)
    run(sys.executable, HERE/'pinned.py')
    shutil.copytree(HERE/'pinned', s/'unity/Tools/Traffic/AndelReturn/pinned', dirs_exist_ok=True)
    py = [sys.executable, '-I']
    run(*py, 'unity/Tools/Smichov/AndelReturn/install.py', '--repo', '.', '--apply', cwd=s)
    for rel in ('unity/Tools/Smichov/surfaces.py', 'unity/Tools/Smichov/AndelReturn/study.py'):
        text = (s/rel).read_text(encoding='utf-8')
        if text.count(OUTER[0]) != 1:
            raise SystemExit(f'{rel}: east bound anchor not found once')
        (s/rel).write_text(text.replace(OUTER[0], OUTER[1]), encoding='utf-8')
    run(*py, 'unity/Tools/Smichov/ReturnGrade/install.py', '--repo', '.', '--apply', cwd=s)
    original = (s/'unity/Assets/PragueDrive/Resources/Traffic/Lanes.csv').read_bytes()
    (s/'Lanes.shipped.csv').write_bytes(original)
    run(*py, 'unity/Tools/Traffic/AndelReturn/install.py', '--repo', '.', '--apply', cwd=s)
    env = dict(os.environ)
    run(sys.executable, '-B', 'unity/Tools/Smichov/street.py', cwd=s, env=env)
    run(sys.executable, '-B', 'unity/Tools/Traffic/bake.py', cwd=s, env=env)
    new = (s/'unity/Assets/PragueDrive/Resources/Traffic/Lanes.csv').read_bytes()
    if not new.startswith(original):
        raise SystemExit('Shipped lanes changed')
    print(f'Lanes.csv: shipped 11 lanes byte-identical, +{len(new)-len(original)} bytes')
    run(sys.executable, HERE/'geometry_check.py', '--repo', s, '--write', env=env)
    run('dotnet', 'run', '--project', 'unity/Checks/Traffic', '-c', 'Release', cwd=s)
    out = subprocess.run(['dotnet', 'run', '-c', 'Release', f'-p:Repo={s}', '--', str(s), str(s/'Lanes.shipped.csv')],
                         cwd=HERE/'Check', capture_output=True, text=True)
    print(out.stdout, out.stderr)
    (HERE/'check-output.txt').write_text(out.stdout, encoding='utf-8')
    sys.exit(out.returncode)


if __name__ == '__main__':
    main()
