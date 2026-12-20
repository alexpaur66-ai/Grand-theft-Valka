"""Plan view of the three legal returns (plan.png). Needs Pillow.

  python3 -B plan.py
"""
import csv
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import route  # noqa: E402
import study  # noqa: E402

BOX = (-80.0, -260.0, 380.0, 60.0)    # east min, north min, east max, north max
SCALE = 2.0


def px(p):
    return ((p[0] - BOX[0]) * SCALE, (BOX[3] - p[1]) * SCALE)


def main():
    img = Image.new('RGB', (int((BOX[2] - BOX[0]) * SCALE), int((BOX[3] - BOX[1]) * SCALE)), 'white')
    d = ImageDraw.Draw(img)
    for f in study.shipped_roads():
        d.line([px(p) for p in f['xz']], fill=(170, 170, 170), width=5)
    for _, p in study.shipped_buildings():
        if p.geom_type == 'Polygon':
            d.polygon([px(c) for c in p.exterior.coords], outline=(200, 90, 90))
    colours = {1: (20, 120, 40), 2: (40, 80, 200), 3: (200, 130, 20)}
    for r in reversed(study.routes()['legal']):
        line = study.route_line(r)
        d.line([px(c) for c in line.coords], fill=colours[r['rank']], width=3 if r['rank'] > 1 else 6)
    for row in csv.DictReader((HERE / 'marks.csv').open(encoding='utf-8')):
        x, y = px((float(row['x']), float(row['z'])))
        d.rectangle([x - 4, y - 4, x + 4, y + 4], outline=(0, 0, 0), width=2)
    for r in json.loads((HERE / 'routes.json').read_text(encoding='utf-8'))['rejected'].values():
        if not r['illegal_legs']:
            continue
        x, y = px(r['join_xz'])
        d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(220, 0, 0), width=2)
    x, y = px(route.START_CUT)
    d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(0, 0, 0))
    d.text((8, 8), 'grey: shipped streets  green: best legal return (652 m)  blue: alt 2  orange: alt 3\n'
                   'black dot: Na Bělidle cut  squares: sign marks  red rings: illegal short joins (Lidická)',
           fill=(0, 0, 0))
    img.save(HERE / 'plan.png')


if __name__ == '__main__':
    main()
