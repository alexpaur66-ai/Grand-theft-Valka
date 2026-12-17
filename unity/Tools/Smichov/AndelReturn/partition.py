"""Check the surface partition the return adds to the street layers, and which bake tiles change.

  python3 -B partition.py            # prints a JSON report
  python3 -B partition.py --write    # also writes partition.json

Reads the shipped district (surfaces.make_layers(), i.e. district() plus the
DriveLinks corridor) from this checkout and applies study.extend() in memory.
Nothing in the repository is changed. Needs numpy and shapely.
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import study  # noqa: E402

NAMES = ('asphalt', 'stone', 'sidewalk', 'grass', 'gravel')


def tiles():
    x0, z0, x1, z1 = study.OUTER
    for z in range(z0, z1, study.TILE):
        for x in range(x0, x1, study.TILE):
            yield x, z, min(x + study.TILE, x1), min(z + study.TILE, z1)


def overlaps(layers):
    return {f'{a}/{b}': round(sh.intersection(layers[a], layers[b]).area, 4)
            for a, b in itertools.combinations(NAMES, 2)}


def report():
    import surfaces
    from DriveLinks import corridor
    assert tuple(surfaces.OUTER) == study.OUTER, 'study.OUTER is out of date'
    base = corridor.extend(surfaces.district())
    ext = study.extend(base)
    env = sh.box(*study.OUTER)
    union_base = sh.union_all([base[n] for n in NAMES])
    union_ext = sh.union_all([ext[n] for n in NAMES])
    road, side, stone = study.paving(study.routes()['legal'][0])
    o_base, o_ext = overlaps(base), overlaps(ext)
    changed, selected = [], []
    for t in tiles():
        box = sh.box(*t)
        diff = any(sh.symmetric_difference(sh.intersection(base[n], box), sh.intersection(ext[n], box)).area > 1e-6
                   for n in NAMES + ('road',))
        if diff:
            changed.append(list(t[:2]))
        if study.active(t):
            selected.append(list(t[:2]))
    return {
        'outer': list(study.OUTER),
        'road_m2_route': round(road.area, 1),
        'road_m2_outside_outer': round(road.difference(env).area, 1),
        'footway_m2_outside_outer': round(side.difference(env).area, 1),
        'route_bounds': [round(v, 2) for v in road.bounds],
        'overlap_m2_base': o_base,
        'overlap_m2_extended': o_ext,
        'new_overlap_m2': {k: round(o_ext[k] - o_base[k], 4) for k in o_base},
        'road_minus_asphalt_stone_m2': round(sh.difference(ext['road'], sh.union(ext['asphalt'], ext['stone'])).area, 4),
        'asphalt_stone_minus_road_m2': round(sh.difference(sh.union(ext['asphalt'], ext['stone']), ext['road']).area, 4),
        'lost_cover_m2': round(sh.difference(union_base, union_ext).area, 4),
        'gained_cover_m2': round(sh.difference(union_ext, union_base).area, 2),
        'tiles_changed': changed,
        'tiles_selected': selected,
        'kerb_groups': sorted(study.kerb_groups()),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    r = report()
    text = json.dumps(r, ensure_ascii=False, indent=1) + '\n'
    print(text, end='')
    if a.write:
        (HERE / 'partition.json').write_text(text, encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
