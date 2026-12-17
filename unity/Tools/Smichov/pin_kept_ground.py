#!/usr/bin/env python3
"""Pin the earlier game ground inside data/kept-ground.json (stopgap zones).

Each zone in that file keeps the game ground of an older commit, because
fictional set pieces with fixed door and step heights were built on it and
have not yet been moved onto the DMR 5G ground. This tool samples
geometry.elevation() of an OLD checkout on the 2 m district grid inside the
zone's bounds plus its blend, and writes the heights (cm) back into the file.

    git worktree add /tmp/base 6ce140b2
    python3 -I unity/Tools/Smichov/pin_kept_ground.py /tmp/base/unity/Tools/Smichov
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILE = HERE / 'data' / 'kept-ground.json'

SAMPLE = '''
import json, sys
import numpy as np
sys.path.insert(0, '.')
import geometry as g
zones = json.loads(sys.stdin.read())
out = []
for z in zones:
    x0, z0, x1, z1 = z['bounds']
    m = z['blend_m']
    xs = np.arange(x0 - m, x1 + m + .001, g.STEP)
    zs = np.arange(z0 - m, z1 + m + .001, g.STEP)
    gx, gz = np.meshgrid(xs, zs)
    h = np.asarray(g.elevation(gx.ravel(), gz.ravel())).reshape(gx.shape)
    out.append({'origin': [float(xs[0]), float(zs[0])], 'shape': list(gx.shape),
                'height_cm': np.rint(h * 100).astype(int).tolist()})
print(json.dumps(out))
'''


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    old = Path(sys.argv[1]).resolve()
    data = json.loads(FILE.read_text(encoding='utf-8'))
    run = subprocess.run([sys.executable, '-c', SAMPLE], cwd=old, check=True, text=True,
                         input=json.dumps(data['zones']), capture_output=True)
    for zone, grid in zip(data['zones'], json.loads(run.stdout)):
        zone.update(grid)
    rows = {}
    for i, zone in enumerate(data['zones']):
        rows[i] = zone.pop('height_cm')
        zone['height_cm'] = f'@ROWS{i}@'
    text = json.dumps(data, indent=1, ensure_ascii=False)
    for i, grid in rows.items():
        body = ',\n   '.join(json.dumps(r, separators=(',', ':')) for r in grid)
        text = text.replace(f'"@ROWS{i}@"', '[\n   ' + body + '\n  ]')
    FILE.write_text(text + '\n', encoding='utf-8')
    print(f'Pinned {len(data["zones"])} zone(s) from {old}')


if __name__ == '__main__':
    main()
