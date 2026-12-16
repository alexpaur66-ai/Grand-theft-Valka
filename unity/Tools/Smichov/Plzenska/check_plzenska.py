"""Prove that the Plzeňská eatery pass changes only its two buildings.

    python3 unity/Tools/Smichov/Plzenska/check_plzenska.py              # against origin/main
    python3 unity/Tools/Smichov/Plzenska/check_plzenska.py --base a96c163

Loads buildings.py from the base revision with git next to the working copy,
bakes every footprint separately with both and compares each exported batch
byte for byte. Only Plzeňská 232/4 and 23/2 may differ. Their seeded bay
layout, entrances and random streams must still match. FacadeBays.png must be
pixel identical in every atlas cell. Prints the bounds of the changed geometry.
"""
import argparse
import hashlib
import importlib.util
import io
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
PROJECT = HERE.parents[3]
sys.path.insert(0, str(SMICHOV))
import buildings as current  # noqa: E402

ATLAS = 'unity/Assets/PragueDrive/Resources/Smichov/FacadeBays.png'
TARGETS = set(current.EATERIES)


def load_base(rev, folder):
    source = subprocess.run(['git', 'show', f'{rev}:unity/Tools/Smichov/buildings.py'], cwd=PROJECT,
                            stdout=subprocess.PIPE, check=True).stdout
    path = Path(folder) / 'buildings_base.py'
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location('buildings_base', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.DATA, module.FONT = current.DATA, current.FONT
    return module


def houses(art, ids=None):
    """Yield (id, Building) baked into private batches."""
    city = art.City()
    for i, (record, shape) in enumerate(city.parcels):
        if record['id'] in art.ANDEL or (ids and record['id'] not in ids):
            continue
        house = art.Building(record, shape, city.parts[i], city, defaultdict(art.Batch))
        house.bake()
        yield record['id'], house


def digest(house):
    out = {}
    for material, batch in sorted(house.batches.items()):
        if not batch.indices:
            continue
        mesh = batch.export((0, 0), material)
        h = hashlib.sha256()
        for key in ('positions', 'normals', 'colors', 'uvs', 'indices'):
            h.update(np.ascontiguousarray(mesh[key]).tobytes())
        out[material] = h.hexdigest()
    return out


def streams(house):
    return [getattr(house, s).getstate() for s in ('rng', 'layout', 'details', 'decor')] + [house.entrances]


def bounds(house):
    points = np.concatenate([np.asarray(b.points) for b in house.batches.values() if b.points])
    return points.min(0), points.max(0)


def atlas_cells(rev):
    base = subprocess.run(['git', 'show', f'{rev}:{ATLAS}'], cwd=PROJECT, stdout=subprocess.PIPE, check=True).stdout
    now = (PROJECT / ATLAS).read_bytes()
    a = np.asarray(Image.open(io.BytesIO(base)))
    b = np.asarray(Image.open(io.BytesIO(now)))
    changed = []
    for kind, (_, _, _, count) in current.TILES.items():
        for i in range(count):
            x, y, w, h = current.tile_box(kind, i)
            if not np.array_equal(a[y:y+h, x:x+w], b[y:y+h, x:x+w]):
                changed.append((kind, i))
    return base == now, changed


def compare(rev):
    report = {'changed': [], 'unchanged': 0, 'streams': {}, 'bounds': {}}
    # Keep the copy at the same depth: the module resolves the font path on import.
    with tempfile.TemporaryDirectory(dir=SMICHOV, prefix=".base-") as folder:
        base = load_base(rev, folder)
        before = {key: (digest(h), streams(h)) for key, h in houses(base)}
    for key, house in houses(current):
        old, old_streams = before.pop(key)
        if digest(house) == old:
            report['unchanged'] += 1
            continue
        report['changed'].append(key)
        report['streams'][key] = streams(house) == old_streams
        report['bounds'][key] = bounds(house)
    report['missing'] = sorted(before)
    report['atlas_bytes_equal'], report['atlas_cells_changed'] = atlas_cells(rev)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--base', default='origin/main')
    args = cli.parse_args()
    r = compare(args.base)
    print(f"Unchanged footprints: {r['unchanged']}; changed: {', '.join(r['changed']) or 'none'}")
    for key in r['changed']:
        lo, hi = r['bounds'][key]
        print(f'  {key}: seeded streams and entrances equal: {r["streams"][key]}; '
              f'bounds x {lo[0]:.2f}..{hi[0]:.2f}, y {lo[1]:.2f}..{hi[1]:.2f}, z {lo[2]:.2f}..{hi[2]:.2f} m')
    print(f"FacadeBays.png byte identical: {r['atlas_bytes_equal']}; cells changed: {r['atlas_cells_changed'] or 'none'}")
    ok = (set(r['changed']) <= TARGETS and all(r['streams'].values()) and not r['missing']
          and not r['atlas_cells_changed'])
    if not ok:
        raise SystemExit('Unexpected change outside the two Plzeňská frontages')
    print('OK')


if __name__ == '__main__':
    main()
