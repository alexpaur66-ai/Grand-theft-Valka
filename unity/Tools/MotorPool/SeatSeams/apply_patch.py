"""Three anchored edits to the crossover generator, tried only in scratch copies.

The edits touch `unity/Tools/PlayerCar/exterior.py` and `cockpit.py` and
nothing else. Each anchor must occur exactly once, so a moved or already
patched generator fails loudly instead of being edited twice.

    python3 -B unity/Tools/MotorPool/SeatSeams/apply_patch.py --diff   # print the patch
    python3 -B unity/Tools/MotorPool/SeatSeams/apply_patch.py --write-diff
    python3 -B unity/Tools/MotorPool/SeatSeams/apply_patch.py --apply  # edit the real tree (integrator only)

After `--apply`, rebuild with `python3 -B unity/Tools/PlayerCar/build.py` and
`python3 -B unity/Tools/PlayerCar/WetCabin/wetcabin.py --check`.
"""
import argparse
import difflib
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PLAYER = 'unity/Tools/PlayerCar'
DIFF = HERE / 'seams.diff'

HELPER = '''def housing_slope(point, housing, hit):
    """|n_z| of the housing face that a +Z ray from `point` meets at `hit`.

    Clamped at 0.15 so a near-horizontal face lifts the glass at most 10 mm.
    """
    a, b, c = housing[:, 0], housing[:, 1], housing[:, 2]
    e1, e2 = b - a, c - a
    h = np.cross([0., 0., 1.], e2)
    det = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = point - a
    u = np.einsum('ij,ij->i', s, h) * inv
    q = np.cross(s, e1)
    v = q[:, 2] * inv
    t = np.einsum('ij,ij->i', e2, q) * inv
    on = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (np.abs(t - hit) < 1e-7)
    n = np.cross(e1[on], e2[on])
    slope = np.abs(n[:, 2]) / np.linalg.norm(n, axis=1)
    return max(float(slope.max()), .15)


def mirror_face(car, wrapped, template, tag, side):'''

EDITS = [
    # 1. Mirror glass: the lower rim met the sloping mount underside 0.03-0.30 mm
    # off, because the 1.5 mm setback was taken along +Z, not the face normal.
    ('exterior.py', 'def mirror_face(car, wrapped, template, tag, side):', HELPER),
    ('exterior.py', '            point[2] += hit - .0015\n',
     '            # 1.5 mm off the housing along the face normal, not along +Z.\n'
     '            point[2] += hit - .0015 / housing_slope(point, housing, hit)\n'),
    # 2. Indicator-stalk tick: drawn exactly on the knob's rear face (z -22).
    ('cockpit.py', "line(stalk, MARKING, 'c4c8be', (s * 97, 9), (s * 97, 16), .8, -22)",
     "line(stalk, MARKING, 'c4c8be', (s * 97, 9), (s * 97, 16), .8, -23)"),
    # 3. Fascia end caps: the 2 mm side walls lay in the padded skin's first
    # strip. Inset the outline 0.5 mm so the walls sit under the skin.
    ('cockpit.py', 'import numpy as np\n', 'import numpy as np\nimport shapely\n'),
    ('cockpit.py',
     "        frame.at((end[0, 0], 0, 0), y=90).plate(PLASTIC, DARK, end[:, (2, 1)] * [-1, 1], 2)",
     "        cap = shapely.Polygon(end[:, (2, 1)] * [-1, 1]).buffer(-.5, join_style='mitre')\n"
     "        frame.at((end[0, 0], 0, 0), y=90).plate(PLASTIC, DARK, cap.exterior.coords[:-1], 2)"),
]


def patched(root):
    """{relative path: (old text, new text)} for the PlayerCar tree at `root`."""
    out = {}
    for name, old, new in EDITS:
        path = Path(root) / PLAYER / name
        before = out[name][1] if name in out else path.read_text(encoding='utf8')
        count = before.count(old)
        if count != 1:
            raise SystemExit(f'{name}: anchor found {count} times: {old.strip()[:60]!r}')
        original = out[name][0] if name in out else before
        out[name] = (original, before.replace(old, new))
    return out


def diff(root=REPO):
    lines = []
    for name, (old, new) in patched(root).items():
        rel = f'{PLAYER}/{name}'
        lines += difflib.unified_diff(old.splitlines(True), new.splitlines(True), 'a/' + rel, 'b/' + rel)
    return ''.join(lines)


def scratch(folder):
    """Copy PlayerCar into `folder` beside links to the rest of unity/, then patch the copy."""
    folder = Path(folder)
    tools = folder / 'unity/Tools'
    tools.mkdir(parents=True)
    for entry in (REPO / 'unity').iterdir():
        if entry.name != 'Tools':
            (folder / 'unity' / entry.name).symlink_to(entry)
    for entry in (REPO / 'unity/Tools').iterdir():
        if entry.name != 'PlayerCar':
            (tools / entry.name).symlink_to(entry)
    shutil.copytree(REPO / PLAYER, tools / 'PlayerCar',
                    ignore=shutil.ignore_patterns('__pycache__'))
    for name, (_, new) in patched(REPO).items():
        (tools / 'PlayerCar' / name).write_text(new, encoding='utf8')
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--diff', action='store_true')
    group.add_argument('--write-diff', action='store_true')
    group.add_argument('--check', action='store_true', help='seams.diff matches the edits')
    group.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.diff:
        sys.stdout.write(diff())
    elif args.write_diff:
        DIFF.write_text(diff(), encoding='utf8')
    elif args.check:
        if not DIFF.is_file() or DIFF.read_text(encoding='utf8') != diff():
            sys.exit('seams.diff is stale. Run apply_patch.py --write-diff')
        print('seams.diff is current')
    else:
        for name, (_, new) in patched(REPO).items():
            (REPO / PLAYER / name).write_text(new, encoding='utf8')
        print('Patched; now rebuild with unity/Tools/PlayerCar/build.py')


if __name__ == '__main__':
    main()
