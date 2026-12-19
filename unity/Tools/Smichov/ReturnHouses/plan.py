"""Plan of the return ledger (tasks 455–457): writes plan.png. Needs Pillow.

Grey: pinned road and footway. Green: promoted Distance plots. Blue: kept
(Houses generator or the existing return façade). Orange: outside the view
band. Red: mapped outlines no pack draws. North up, 1 px = 0.5 m.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ledger import pinned_path, polygon, sources  # noqa: E402

COLOURS = {'promote': (60, 160, 80), 'keep': (70, 110, 200), 'outside view band': (230, 150, 40)}
MISSING = (210, 50, 50)


def main():
    rows = json.loads((HERE / 'ledger.json').read_text(encoding='utf-8'))['rows']
    action = {r['id']: r['action'] for r in rows}
    parts = pinned_path()
    shipped, osm = sources()
    x0, z0, x1, z1 = parts['centreline'].buffer(50).bounds
    scale = 2.0
    img = Image.new('RGB', (int((x1 - x0) * scale), int((z1 - z0) * scale)), 'white')
    d = ImageDraw.Draw(img)

    def px(coords):
        return [((x - x0) * scale, (z1 - z) * scale) for x, z in coords]

    for kind in ('footway', 'road', 'stone'):
        g = parts.get(kind)
        for poly in getattr(g, 'geoms', [g]):
            if poly is not None:
                d.polygon(px(poly.exterior.coords), fill=(200, 200, 200) if kind != 'footway' else (228, 228, 228))
    for _, ident, site, _ in shipped:
        if site.distance(parts['centreline']) < 60:
            fill = COLOURS.get(action.get(ident), (235, 235, 235))
            d.polygon(px(site.exterior.coords), fill=fill, outline=(40, 40, 40))
    for o in osm:
        ident = str(2 ** 45 + o['way'])
        if action.get(ident, '').startswith('report'):
            d.polygon(px(polygon(o['outline']).exterior.coords), fill=MISSING, outline=(40, 40, 40))
    d.line(px(parts['centreline'].coords), fill=(0, 0, 0), width=2)
    img.save(HERE / 'plan.png')
    print(img.size)


if __name__ == '__main__':
    main()
