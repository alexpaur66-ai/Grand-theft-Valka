"""Pinned inputs for the three-car return-loop QA (tasks 470-472).

The route (#324) and the saloon dynamics (#305) are not on main yet, so
their files are read straight from the pinned commits with `git show`.
Nothing is copied into the repository.
"""
import hashlib
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[4]

ROUTE_PR, ROUTE_SHA = 324, "9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c"
ROUTE_DIR = "unity/Tools/Smichov/AndelReturn"
SALOON_PR, SALOON_SHA = 305, "6d040ec0db00f1524cd6bed6ad4d144c632d6502"
SALOON_DIR = "unity/Tools/PlayerSaloon/Dynamics"

# SHA-256 of every pinned file this packet reads.
HASHES = {
    f"{ROUTE_DIR}/prototype.geojson":
        "5f1cb1937ae5805ad49d88df70df2f6b09367f264fb024d97ae0cfc86d5320e7",
    f"{ROUTE_DIR}/profile.csv":
        "66b56b02aacd2a85f80a57a7526e43ac23ce34a14326594bf66ae7beb450984e",
    f"{ROUTE_DIR}/study.json":
        "965e7ff0024654ebbc58db484ff0ea35749562ca1e300d2eb1b27711cb95b626",
    f"{SALOON_DIR}/install.py":
        "ebedb1e2f6c17f571c1ba2e732d0e364fe3fcdd1efc7196fff56069ecf982027",
    f"{SALOON_DIR}/DriveModel.Saloon.cs":
        "722fc1d0365956f7054ed7b3baf6fb768ba0dfde709f3a1d5016ef6cc575e4aa",
}


def fetch():
    """Make sure both pinned commits are present locally."""
    for sha in (ROUTE_SHA, SALOON_SHA):
        ok = subprocess.run(["git", "cat-file", "-e", sha + "^{commit}"], cwd=ROOT,
                            capture_output=True).returncode == 0
        if not ok:
            subprocess.run(["git", "fetch", "-q", "origin", sha], cwd=ROOT, check=True)


def read(path):
    sha = ROUTE_SHA if path.startswith(ROUTE_DIR) else SALOON_SHA
    data = subprocess.run(["git", "show", f"{sha}:{path}"], cwd=ROOT,
                          capture_output=True, check=True).stdout
    want = HASHES.get(path)
    got = hashlib.sha256(data).hexdigest()
    if want is not None and want != got:
        raise SystemExit(f"pinned file changed: {path} {got}")
    return data


def extract(path, dest):
    """Write the pinned tree `path` below `dest` (git archive)."""
    sha = ROUTE_SHA if path.startswith(ROUTE_DIR) else SALOON_SHA
    archive = subprocess.run(["git", "archive", sha, path], cwd=ROOT,
                             capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
