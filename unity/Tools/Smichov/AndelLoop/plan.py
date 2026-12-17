"""Plan view of the connection: shipped paving (grey), new road (dark), cobble
(brown), new footway (light), building outlines (red) and the two replay paths.
  python3 -B plan.py [out.png]      # default plan.png beside this file
"""
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from AndelLoop import loop, replay  # noqa: E402

X0, X1, Z0, Z1, S = 120.0, 250.0, -60.0, 60.0, 6   # metres and pixels per metre


def px(c):
    c = np.asarray(c)
    return [((x - X0) * S, (Z1 - z) * S) for x, z in c]


def fill(d, geom, colour):
    for p in sh.get_parts(geom):
        if p.geom_type == 'Polygon' and not p.is_empty:
            d.polygon(px(p.exterior.coords), fill=colour)
            for r in p.interiors:
                d.polygon(px(r.coords), fill=(246, 244, 238))


def main(out):
    img = Image.new('RGB', (int((X1 - X0) * S), int((Z1 - Z0) * S)), (246, 244, 238))
    d = ImageDraw.Draw(img)
    shipped, _ = replay.paved_union()
    road, side, stone = loop.paving()
    fill(d, side, (214, 210, 200))
    fill(d, shipped.difference(road), (170, 170, 170))
    fill(d, road, (95, 98, 104))
    fill(d, stone, (128, 104, 84))
    for _, poly in loop.buildings():
        d.line(px(poly.exterior.coords), fill=(190, 60, 50), width=2)
    for colour, path in zip(((40, 160, 90), (60, 110, 210)), replay.routes().values()):
        d.line(px(sh.get_coordinates(path)), fill=colour, width=2)
    img.save(out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE / 'plan.png')
