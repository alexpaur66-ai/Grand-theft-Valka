"""Plan view of layout.json on the pinned route: plan.png (needs Pillow).

Grey carriageway, pale footway, white zebra footprints, red plates, blue
IP 4b and dark red B 2 (optional layer), thin black line the corner sweep's
mid-axle path. Plan only; not a game frame.

  python3 -B plan.py
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import checks  # noqa: E402
import return_markings as rm  # noqa: E402

SCALE, PAD = 2.0, 12


def main():
    route = rm.Route()
    doc = json.loads((HERE / 'layout.json').read_text(encoding='utf-8'))
    x0, z0, x1, z1 = route.footway.union(route.road).bounds
    w, h = int((x1 - x0) * SCALE) + 2 * PAD, int((z1 - z0) * SCALE) + 2 * PAD
    img = Image.new('RGB', (w, h), 'white')
    d = ImageDraw.Draw(img)

    def px(x, z):
        return (PAD + (x - x0) * SCALE, PAD + (z1 - z) * SCALE)

    def poly(g, fill):
        for p in getattr(g, 'geoms', [g]):
            d.polygon([px(*c) for c in p.exterior.coords], fill=fill)
    poly(route.footway, '#e6e1d3')
    poly(route.road, '#9a9a96')
    for r in doc['items']:
        if r['kind'] == 'zebra':
            poly(checks.zebra_shape(r), '#ffffff')
    path = [px(x, z) for x, z, *_ in checks.simulate(route)[::20]]
    d.line(path, fill='black', width=1)
    colour = {'street_plate': '#b52d29', 'one_way_entry': '#1f4fa0', 'no_entry': '#6b0f12'}
    for r in doc['items']:
        if r['kind'] in colour:
            x, y = px(r['x'], r['z'])
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=colour[r['kind']])
            a, b = rm.polar(r['yaw'])
            d.line((x, y, x + a * 10, y - b * 10), fill=colour[r['kind']], width=2)
    img.save(HERE / 'plan.png')
    print('plan.png', img.size)


if __name__ == '__main__':
    main()
