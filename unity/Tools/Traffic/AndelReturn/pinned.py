"""Fetch the pinned prerequisite files into ./pinned (temporary, git-ignored).

  python3 unity/Tools/Traffic/AndelReturn/pinned.py

#324 contract at 9d8869c and #334 layout at f3c67f2, read with `git show`.
"""
import hashlib
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = {
    'contract.json': ('9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c',
                      'unity/Tools/Smichov/AndelReturn/contract.json'),
    'layout.json': ('f3c67f2', 'unity/Tools/Smichov/ReturnMarkings/layout.json'),
}


def fetch():
    out = HERE / 'pinned'
    out.mkdir(exist_ok=True)
    for name, (sha, path) in PINS.items():
        try:
            data = subprocess.run(['git', 'show', f'{sha}:{path}'], cwd=HERE, check=True,
                                  capture_output=True).stdout
        except subprocess.CalledProcessError:
            subprocess.run(['git', 'fetch', '-q', 'origin', sha], cwd=HERE, check=True)
            data = subprocess.run(['git', 'show', f'{sha}:{path}'], cwd=HERE, check=True,
                                  capture_output=True).stdout
        (out / name).write_bytes(data)
        print(name, sha[:7], hashlib.sha256(data).hexdigest()[:16])


if __name__ == '__main__':
    fetch()
