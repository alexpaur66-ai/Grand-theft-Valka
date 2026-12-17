"""Pinned saloon sources for the wet screen (tasks 428–430).

The saloon exterior (#308) and cabin (#311) are not on main yet. Their trees
are read from the pinned commits with `git archive` into a cache folder, so
this packet never edits their branches. Once both land on main, the same
folders are used from the working tree instead (same relative layout).
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
COACHWORK = '2cbda4508690eab20292ef24168eb5029263ac71'   # #308 head, contract v3
CABIN = '4001b7a55ba7cc46e4e09fb71337722cfaeebdf3'       # #311 head
TREES = {COACHWORK: ['unity/Tools/PlayerSaloon/Coachwork', 'unity/Tools/MotorPool/CitySaloon'],
         CABIN: ['unity/Tools/PlayerSaloon/Cabin']}
# Unchanged shared tools are linked from this checkout, not copied.
LINKED = ('unity/Tools/Fleet', 'unity/Tools/Smichov', 'unity/Assets')


class Missing(RuntimeError):
    pass


def root():
    """Folder whose unity/Tools holds Coachwork and Cabin at the pinned heads."""
    tools = REPO / 'unity/Tools/PlayerSaloon'
    if (tools / 'Coachwork/coachwork.py').is_file() and (tools / 'Cabin/cabin.py').is_file():
        return REPO
    cache = Path(os.environ.get('SALOON_SOURCES', Path(tempfile.gettempdir()) / f'saloon-{COACHWORK[:7]}-{CABIN[:7]}'))
    done = cache / '.complete'
    if done.is_file():
        return cache
    cache.mkdir(parents=True, exist_ok=True)
    for sha, paths in TREES.items():
        try:
            subprocess.run(['git', 'cat-file', '-e', sha + '^{commit}'], cwd=REPO, check=True,
                           capture_output=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            raise Missing(f'commit {sha[:7]} is not in this clone; run git fetch origin {sha}')
        archive = subprocess.run(['git', 'archive', sha, *paths], cwd=REPO, check=True,
                                 capture_output=True).stdout
        subprocess.run(['tar', '-x', '-C', str(cache)], input=archive, check=True)
    for rel in LINKED:
        link = cache / rel
        if not link.exists():
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(REPO / rel, target_is_directory=True)
    done.write_text(f'{COACHWORK}\n{CABIN}\n')
    return cache


def load():
    """Import coachwork, cabin and scene from the pinned trees."""
    tools = root() / 'unity/Tools'
    for p in (tools / 'PlayerSaloon/Coachwork', tools / 'PlayerSaloon/Cabin', tools / 'Smichov'):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import coachwork, cabin, scene  # noqa: E401
    return coachwork, cabin, scene
