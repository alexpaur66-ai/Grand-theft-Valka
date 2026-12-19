"""Read the #324 route study at its pinned commit into temporary space.

Nothing from #324 is copied into this folder. `load()` runs `git archive` for the
pinned commit, checks SHA-256 of the files used, and imports its route.py there.
"""
import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
PIN = '9ee85cd'  # PR #324 head, branch agent/449-andel-return
PIN_FULL_PREFIX = '9ee85cd'
FOLDER = 'unity/Tools/Smichov/AndelReturn'
SHA256 = {
    'osm-snapshot.json': '801e41d685e32fd969e2a919085dec4f0cd37bca90a8a6c4e01e932000f015bd',
    'routes.json': 'e2df036bf08080a78456618ef1dd49b86d81432d44e14966642099c3bfadbb23',
    'route.py': '2036332568c94ea8c7a8b1aa5934dfa5eebea0df24f51c5e0d915cd4fc6c61cf',
}
_cache = {}


def available():
    r = subprocess.run(['git', '-C', str(REPO), 'cat-file', '-e', PIN + '^{commit}'],
                       capture_output=True)
    return r.returncode == 0


def load():
    """Return the pinned route module (graph, pos, turn rules) from a temp extract."""
    if 'route' in _cache:
        return _cache['route']
    tmp = Path(tempfile.mkdtemp(prefix='nav-andel-return-'))
    data = subprocess.run(['git', '-C', str(REPO), 'archive', PIN, FOLDER],
                          check=True, capture_output=True).stdout
    subprocess.run(['tar', '-x', '-C', str(tmp)], input=data, check=True)
    folder = tmp / FOLDER
    for name, want in SHA256.items():
        got = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        if got != want:
            raise SystemExit(f'{name}: pinned hash mismatch {got}')
    # route.py reads ../data/roads.json; point it at this checkout's shipped data, read only.
    os.symlink(REPO / 'unity/Tools/Smichov/data', tmp / 'unity/Tools/Smichov/data')
    spec = importlib.util.spec_from_file_location('pinned_route', folder / 'route.py')
    mod = importlib.util.module_from_spec(spec)
    sys.modules['pinned_route'] = mod
    spec.loader.exec_module(mod)
    _cache['route'] = mod
    return mod
