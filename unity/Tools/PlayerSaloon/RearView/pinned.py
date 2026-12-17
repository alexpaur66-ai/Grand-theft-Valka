"""Load the pinned #311 cabin modules (head 4001b7a) without copying them into this folder.

The files are read from the git object store, checked against the SHA-256
values below and written to a private cache directory. `import pinned` puts
that directory and the shared MotorPool/Fleet tool folders on sys.path.
Raises `Unavailable` when the commit is not in the local clone (for example
a shallow CI checkout): fetch it with `git fetch origin 4001b7a`.
"""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
REPO = HERE.parents[3]
COMMIT = '4001b7a'
FULL = '4001b7a'  # PR #311 head
FILES = {
    'cabin.py': '6e1fc6aac9872aaed393d9166eba1fcbe153f8d01837f61ede66e1c15723384f',
    'scene.py': 'a617b8f58df2335550328ab4c70c84e67804cfe4c7015d8c22228a7c12e7d393',
    'raster.py': 'eeff0d1ca6f0fa107fa69304fd511e28c02be9e058887f974df1cd34ecab45a6',
}
BODY_SHA256 = 'be67e1f74bc54c402db67f5ac027c72ce6e778115b64f7d2225cdef46aa47aa6'  # #280 d56b3c5 body


class Unavailable(RuntimeError):
    pass


def _cache():
    d = Path(tempfile.gettempdir()) / f'saloon-rearview-pin-{COMMIT}'
    d.mkdir(exist_ok=True)
    for name, digest in FILES.items():
        p = d / name
        if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == digest:
            continue
        try:
            data = subprocess.run(['git', '-C', str(REPO), 'show', f'{COMMIT}:unity/Tools/PlayerSaloon/Cabin/{name}'],
                                  check=True, capture_output=True).stdout
        except (subprocess.CalledProcessError, FileNotFoundError) as error:
            raise Unavailable(f'PR #311 head {COMMIT} not in this clone') from error
        if hashlib.sha256(data).hexdigest() != digest:
            raise Unavailable(f'{name} at {COMMIT} does not match its pinned digest')
        p.write_bytes(data)
    return d


def load():
    d = _cache()
    for p in (str(d), str(TOOLS / 'MotorPool' / 'CitySaloon'), str(TOOLS / 'Fleet')):
        if p not in sys.path:
            sys.path.insert(0, p)
    import cabin, scene, raster  # noqa: E401
    digest = cabin.cs.digest(cabin.cs.batches('oat'))
    if digest != BODY_SHA256:
        raise Unavailable('the CitySaloon body on this tree differs from the pinned #280 digest')
    return cabin, scene, raster
