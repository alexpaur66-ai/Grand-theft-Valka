"""Read prerequisite files from pinned commits without touching their branches.

AndelReturn (#324) at 9d8869c, ReturnMarkings (#334) at f3c67f2. Each file is
read with `git show <sha>:<path>` and checked against PINS below.
"""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PINS = {
    'contract.json': ('9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c', 'unity/Tools/Smichov/AndelReturn/contract.json'),
    'prototype.geojson': ('9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c', 'unity/Tools/Smichov/AndelReturn/prototype.geojson'),
    'markings.json': ('f3c67f2ea44784c10e17d8f91984ce1664ec8988', 'unity/Tools/Smichov/ReturnMarkings/layout.json'),
}
SHA256 = {
    'contract.json': '8417bc6f0f0704f91875de64bc56dcb35dee4c70a4d39d885d1d8743d46d5a84',
    'prototype.geojson': '5f1cb1937ae5805ad49d88df70df2f6b09367f264fb024d97ae0cfc86d5320e7',
    'markings.json': '1243c6b87063e8cac895e239a86921c034473bc9f25282af27dc3d8108cb6d9a',
}


def raw(name):
    sha, path = PINS[name]
    data = subprocess.run(['git', '-C', str(ROOT), 'show', f'{sha}:{path}'], check=True,
                          capture_output=True).stdout
    want = SHA256.get(name)
    got = hashlib.sha256(data).hexdigest()
    if want and got != want:
        raise ValueError(f'{name} at {sha} has sha256 {got}, expected {want}')
    return data


def pinned_json(name):
    return json.loads(raw(name))
