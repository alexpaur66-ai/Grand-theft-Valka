"""Reproduce or recover the crossover seam fit using exact source anchors.

The production tree already contains the fit. Run --check to confirm that
seams.diff matches it, or --reverse --apply in a scratch tree to recover
the baseline for comparison. Rebuild with unity/Tools/PlayerCar/build.py
if you apply the fit to a pre-integration tree.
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

HELPER = '''def mirror_depth(point, housing):
    distances = pc.ray_distances(point, [0., 0., 1.], housing)
    hit = distances.min(initial=math.inf)
    if not math.isfinite(hit):
        raise ValueError('Mirror glass exceeds its housing')
    faces = housing[np.abs(distances - hit) < 1e-7]
    normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    slopes = np.abs(normals[:, 2]) / np.linalg.norm(normals, axis=1)
    # Set the glass 1.5 mm off the nearest face along its normal. Limit the
    # depth change to 10 mm at the shallow underside of the mount.
    return hit - .0015 / max(float(slopes.max()), .15)


def mirror_setback(points, indices, housing, clearance=.0005):
    """Extra depth needed to clear each housing facet across a whole mirror triangle."""
    normals = np.cross(housing[:, 1] - housing[:, 0], housing[:, 2] - housing[:, 0])
    rear = normals[:, 2] < -1e-10
    housing, normals = housing[rear], normals[rear]
    corners = housing[:, 0]
    slopes = normals[:, :2] / normals[:, 2, None]
    margin = clearance * np.linalg.norm(normals, axis=1) / -normals[:, 2]
    outlines = [Polygon(tri[:, :2]) for tri in housing]
    low, high = housing[:, :, :2].min(axis=1), housing[:, :, :2].max(axis=1)
    setback = np.zeros(len(points))
    for face in indices:
        tri = points[face]
        xy = tri[:, :2]
        near = ((low <= xy.max(axis=0)) & (high >= xy.min(axis=0))).all(axis=1)
        mirror = Polygon(xy)
        normal = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        slope = normal[:2] / normal[2]
        for j in np.flatnonzero(near):
            overlap = mirror.intersection(outlines[j])
            if overlap.is_empty:
                continue
            # The depth difference is linear over the shared projection, so
            # its maximum is at an overlap corner, including the edges.
            samples = get_coordinates(overlap)
            mirror_z = tri[0, 2] - (samples - xy[0]) @ slope
            housing_z = corners[j, 2] - (samples - corners[j, :2]) @ slopes[j]
            needed = (mirror_z - housing_z).max() + margin[j]
            setback[face] = np.maximum(setback[face], needed)
    return setback


def mirror_face(car, wrapped, template, tag, side):'''

EDITS = [
    ('playercar.py',
     'def first_hit(origin, direction, tris):\n'
     '    """Distance along a ray to the nearest triangle (Moller-Trumbore), or inf."""\n',
     'def ray_distances(origin, direction, tris):\n'
     '    """Ray distance per triangle, with infinity for a miss (Möller–Trumbore)."""\n'),
    ('playercar.py',
     '    return float(t[hit].min()) if hit.any() else math.inf\n',
     '    return np.where(hit, t, math.inf)\n'
     '\n'
     '\n'
     'def first_hit(origin, direction, tris):\n'
     '    """Distance along a ray to the nearest triangle, or infinity."""\n'
     '    return float(ray_distances(origin, direction, tris).min(initial=math.inf))\n'),
    # 1. Mirror glass: preserve the outline in X and Y while clearing the sloping housing.
    ('exterior.py', 'from shapely.geometry import MultiPoint\n',
     'from shapely import get_coordinates\nfrom shapely.geometry import MultiPoint, Polygon\n'),
    ('exterior.py', 'def mirror_face(car, wrapped, template, tag, side):', HELPER),
    ('exterior.py',
     '            hit = pc.first_hit(point, np.array([0., 0., 1.]), housing)\n'
     '            if not math.isfinite(hit):\n'
     "                raise ValueError('Mirror glass exceeds its housing')\n"
     '            point[2] += hit - .0015\n',
     '            point[2] += mirror_depth(point, housing)\n'),
    ('exterior.py', "    mirror = pack_detail(mesh, template, 'Mirror', tag)\n",
     "    mirror = pack_detail(mesh, template, 'Mirror', tag)\n"
     "    points = mirror['positions']\n"
     "    setback = mirror_setback(points.astype(float), mirror['indices'], housing)\n"
     '    # The first ring is effectively the centre. Keep it level and join the\n'
     '    # coincident ends of each ring before applying the interpolated depth.\n'
     '    setback = setback.reshape(len(radii), len(angle))\n'
     '    setback[0] = setback[0].max()\n'
     '    setback[:, [0, -1]] = np.maximum(setback[:, 0], setback[:, -1])[:, None]\n'
     '    points[:, 2] -= setback.ravel()\n'),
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


def patched(root, *, reverse=False):
    """Return {filename: (source text, transformed text)} without writing."""
    out = {}
    for name, old, new in reversed(EDITS) if reverse else EDITS:
        if reverse:
            old, new = new, old
        path = Path(root) / PLAYER / name
        before = out[name][1] if name in out else path.read_text(encoding='utf8')
        count = before.count(old)
        if count != 1:
            raise ValueError(f'{name}: anchor found {count} times: {old.strip()[:60]!r}')
        original = out[name][0] if name in out else before
        out[name] = (original, before.replace(old, new))
    return out


def diff(root=REPO):
    lines = []
    for name, (new, old) in sorted(patched(root, reverse=True).items()):
        rel = f'{PLAYER}/{name}'
        lines.extend(difflib.unified_diff(old.splitlines(keepends=True),
                                          new.splitlines(keepends=True),
                                          'a/' + rel, 'b/' + rel, n=0))
    return ''.join(lines)


def write(root, *, reverse=False):
    for name, (_, result) in patched(root, reverse=reverse).items():
        (Path(root) / PLAYER / name).write_text(result, encoding='utf8')


def scratch(folder):
    """Restore the pre-fit generator in a scratch copy beside read-only input links."""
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
    write(folder, reverse=True)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--diff', action='store_true')
    group.add_argument('--write-diff', action='store_true')
    group.add_argument('--check', action='store_true', help='seams.diff matches the live fit')
    group.add_argument('--apply', action='store_true', help='apply the fit to the baseline')
    parser.add_argument('--reverse', action='store_true', help='restore the baseline with --apply')
    args = parser.parse_args()
    if args.reverse and not args.apply:
        parser.error('--reverse requires --apply')
    try:
        if args.diff:
            sys.stdout.write(diff())
        elif args.write_diff:
            DIFF.write_text(diff(), encoding='utf8')
        elif args.check:
            if not DIFF.is_file() or DIFF.read_text(encoding='utf8') != diff():
                sys.exit('seams.diff is stale. Run apply_patch.py --write-diff')
            print('seams.diff is current')
        else:
            write(REPO, reverse=args.reverse)
            print('Generator updated. Rebuild with unity/Tools/PlayerCar/build.py.')
    except ValueError as err:
        sys.exit(str(err))


if __name__ == '__main__':
    main()
