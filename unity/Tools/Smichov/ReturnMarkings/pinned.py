"""Read the pinned #324 route data (tasks 449-451) straight from git.

The route contract is owned by agent/449-andel-return. This packet never
copies or edits it: each file is read from the pinned commit with
`git show` and checked against the SHA-256 recorded here.

    python3 -B pinned.py            # verify the pinned files
"""
import hashlib
import json
import subprocess
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]

PINNED = json.loads((HERE / 'PINNED.json').read_text(encoding='utf-8'))
PREFIX = 'unity/Tools/Smichov/AndelReturn/'


class PinError(RuntimeError):
    pass


@lru_cache(maxsize=None)
def raw(name):
    sha = PINNED['commit']
    try:
        data = subprocess.run(['git', '-C', str(REPO), 'show', f'{sha}:{PREFIX}{name}'],
                              check=True, capture_output=True).stdout
    except subprocess.CalledProcessError as e:
        raise PinError(f'{name} not readable at {sha}; run `git fetch origin {sha}` '
                       f'(branch agent/449-andel-return)') from e
    digest = hashlib.sha256(data).hexdigest()
    if digest != PINNED['sha256'][name]:
        raise PinError(f'{name} at {sha} has sha256 {digest}, expected {PINNED["sha256"][name]}')
    return data


def available():
    try:
        for name in PINNED['sha256']:
            raw(name)
        return True
    except PinError:
        return False


def route():
    """Best legal route: legs, centreline and road/footway polygons."""
    routes = json.loads(raw('routes.json'))
    proto = json.loads(raw('prototype.geojson'))
    best = routes['legal'][0]
    shapes = {f['properties']['kind']: f['geometry'] for f in proto['features']}
    return best, shapes


def profile():
    """(s, x, z, lidar_m) rows of route 1 from the DMR 5G profile."""
    rows = []
    for line in raw('profile.csv').decode('utf-8').splitlines():
        if not line or line.startswith('#') or line.startswith('route'):
            continue
        r, s, x, z, h = line.split(',')
        if r == '1':
            rows.append((float(s), float(x), float(z), float(h)))
    return rows


if __name__ == '__main__':
    for name in PINNED['sha256']:
        raw(name)
    print('pinned', PINNED['commit'], 'ok', len(PINNED['sha256']), 'files')
