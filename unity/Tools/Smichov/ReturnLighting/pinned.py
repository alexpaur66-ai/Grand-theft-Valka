"""Read the pinned prerequisite files straight from git into a temp folder.

Nothing on the other branches is edited. Each pin is a full commit SHA; the
files are extracted with `git archive` and their SHA-256 values recorded in
results.json so a change on any branch shows up in --check.
"""
import hashlib
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
PINS = {
    # PR #324, route contract v1 (Astra: keep 9d8869c)
    'route': ('9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c', 'unity/Tools/Smichov/AndelReturn'),
    # PR #336, ReturnGrade (terrain target along the route)
    'grade': ('4aa8b4a407de651d0566eaf756b90dfa2c3c7e83', 'unity/Tools/Smichov/ReturnGrade'),
    # PR #334, ReturnMarkings (zebras, plates)
    'markings': ('f3c67f2ea44784c10e17d8f91984ce1664ec8988', 'unity/Tools/Smichov/ReturnMarkings'),
    # PR #333, ReturnHouses (promoted façades; no entrances added)
    'houses': ('b0830f57576e3f8bac4cb3cfe4580cad6946cd7f', 'unity/Tools/Smichov/ReturnHouses'),
    # PR #337, PlachtyCorner (two doors)
    'corner': ('e71cffd86841ef81bded9fa684823f21768718a2', 'unity/Tools/Architecture/PlachtyCorner'),
}
FILES = {
    'route': ['contract.json', 'prototype.geojson', 'profile.csv'],
    'grade': ['terrain.py', 'report.json'],
    'markings': ['layout.json'],
    'houses': ['ledger.json', 'osm-buildings.json'],
    'corner': ['corner.json', 'checks.json'],
}


def _git(*args):
    return subprocess.run(['git', '-C', str(REPO), *args], check=True, capture_output=True).stdout


@lru_cache(maxsize=None)
def full_sha(key):
    return _git('rev-parse', PINS[key][0] + '^{commit}').decode().strip()


@lru_cache(maxsize=1)
def root():
    """Temp folder holding unity/Tools/... for every pin."""
    out = Path(tempfile.mkdtemp(prefix='return-lighting-pins-'))
    for key, (_, path) in PINS.items():
        data = _git('archive', full_sha(key), path)
        subprocess.run(['tar', '-x', '-C', str(out)], input=data, check=True)
    return out


def path(key, name):
    return root() / PINS[key][1] / name


def hashes():
    return {f'{key}/{n}': hashlib.sha256(path(key, n).read_bytes()).hexdigest()
            for key, names in FILES.items() for n in names}


def shas():
    return {key: full_sha(key) for key in PINS}
