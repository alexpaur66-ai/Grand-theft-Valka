"""Offline elevation views of the southern Stroupežnického row: before / after, leaves and winter.

Flat vertex-colour silhouettes, depth-sorted, cards drawn opaque (no leaf atlas alpha).
Not a Unity frame. Writes views.png.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import canopy as C  # noqa: E402
import foliage as F  # noqa: E402

PX = 18  # pixels per metre


def panel(trees, cls, part, z0, z1):
    w, h = int((z1 - z0) * PX), int(13 * PX)
    img = Image.new('RGB', (w, h), (214, 224, 232))
    d = ImageDraw.Draw(img)
    tris = []
    base = min(p.y for p in trees)
    for p in trees:
        wood, leaves = C.build(p, cls)
        for m in ((wood, leaves) if part == 'all' else (wood,)):
            pos = np.asarray(m.positions, float)
            col = np.asarray(m.colors)[:, :3]
            for a, b, c in np.reshape(m.indices, (-1, 3)):
                tris.append((pos[[a, b, c], 0].mean(), pos[[a, b, c]], col[[a, b, c]].mean(0)))
    tris.sort(key=lambda t: t[0])  # viewer at +X looking west: far (small x) first
    for _, t, c in tris:
        pts = [((z1 - q[2]) * PX, h - 1 - (q[1] - base + .3) * PX) for q in t]
        d.polygon(pts, fill=tuple(int(v * .55) for v in c))
    return img


def main():
    sel = json.loads(C.SELECTION.read_text(encoding='utf-8'))
    row = [C.plant_of(t) for t in sel['trees'] if -183 < t['z'] < -150]
    z0, z1 = min(p.z for p in row) - 4, max(p.z for p in row) + 4
    tiles = [[panel(row, cls, part, z0, z1) for cls in (F.Tree, C.WalkTree)] for part in ('all', 'wood')]
    w, h = tiles[0][0].size
    out = Image.new('RGB', (2 * w + 6, 2 * h + 6), (255, 255, 255))
    for i, r in enumerate(tiles):
        for j, t in enumerate(r):
            out.paste(t, (j * (w + 6), i * (h + 6)))
    out.save(HERE / 'views.png')
    print(len(row), 'trees', out.size)


if __name__ == '__main__':
    main()
