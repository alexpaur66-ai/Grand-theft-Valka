"""Measure the Stroupežnického house before and after the display window.

    python3 measure.py --before <clean checkout> --after <checkout with install.py applied> [--write]

Each side bakes only the Stroupežnického house (building 35184402724390) in a
child process and reports per-batch triangle counts. The after side also
records the window's own geometry in wall coordinates. Needs numpy, shapely
and scipy (the house bake samples the terrain).
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

CHILD = r'''
import json, sys
from collections import defaultdict
root = sys.argv[1]
sys.path[:0] = [root + '/unity/Tools/Smichov', root + '/unity/Tools/Architecture', root + '/unity/Tools']
import numpy as np
import buildings as art
from AndelFronts import streetfront
city = art.City()
i, (rec, shape) = next((i, p) for i, p in enumerate(city.parcels) if p[0]['id'] == streetfront.KEY)
house = art.Building(rec, shape, city.parts[i], city, defaultdict(art.Batch))
calls = []
glazing = getattr(streetfront, 'glazing', None)
if glazing:
    original = glazing.claim
    def claim(face, *args):
        done = original(face, *args)
        if done:
            calls.append((face, args))
        return done
    streetfront.glazing.claim = claim
house.bake()
out = {'batches': {k: len(b.indices) for k, b in sorted(house.batches.items()) if b.indices}}
if calls:
    (face, (section, start, end, left, right, sill, head, recess)), = calls
    probe = defaultdict(art.Batch)
    w = art.Wall((face.x, face.z), face.at(face.length, 0)[::2], probe)
    bw = glazing.BookWindow(w, art)
    counts = bw.build(left, right, sill, head, recess)
    pts = np.concatenate([np.asarray(b.points) for b in probe.values()])
    rel = pts[:, [0, 2]] - (face.x, face.z)
    u = rel @ (face.tx, face.tz)
    d = rel @ (face.tz, -face.tx)
    import shapely
    inside = shapely.contains_xy(shape.buffer(-1e-3), pts[:, 0], pts[:, 2])
    out['window'] = {
        'section': section, 'module_u': [start, end], 'glass_u': [left, right],
        'sill_y': sill, 'head_y': head, 'glass_d': recess,
        'u_range': [float(u.min()), float(u.max())],
        'd_range': [float(d.min()), float(d.max())],
        'y_range': [float(pts[:, 1].min()), float(pts[:, 1].max())],
        'vertices_inside_footprint': int(inside.sum()), 'vertices': int(len(pts)),
        'triangles': {k: len(b.indices) for k, b in sorted(probe.items())},
        **counts}
print(json.dumps(out))
'''


def side(root):
    r = subprocess.run([sys.executable, '-B', '-c', CHILD, str(root)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before', type=Path, required=True)
    p.add_argument('--after', type=Path, required=True)
    p.add_argument('--write', action='store_true')
    a = p.parse_args()
    before, after = side(a.before), side(a.after)
    report = {
        'house': '35184402724390',
        'before': before['batches'], 'after': after['batches'],
        'delta': {k: after['batches'].get(k, 0)-before['batches'].get(k, 0)
                  for k in sorted(set(before['batches']) | set(after['batches']))},
        'window': after.get('window'),
    }
    text = json.dumps(report, indent=1, ensure_ascii=False) + '\n'
    if a.write:
        (HERE / 'results.json').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
