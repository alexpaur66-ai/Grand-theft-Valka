"""Draw plan.png, a top view of court.json over the baked ground.

    python3 unity/Tools/Smichov/SouthCourt/plan.py

    python3 unity/Tools/Smichov/SouthCourt/plan.py --exits   # also draw each GT exit sweep

Grey is baked asphalt, light grey pavement and green grass in the current
Ground.bytes. The proposed apron is dark and outlined in blue, unpaved
islands in green, the keep-clear aisle hatched yellow, candidate bays outlined
with the largest Fleet envelope in red and a black arrow for the nose, wheel
stops in black and paint in white. The GT's tested exit sweeps are thin
orange outlines. This is a diagram, not a render.
"""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import court as sc  # noqa: E402

OUT = HERE / 'plan.png'
X0, X1, Z0, Z1 = -93.0, -47.0, -428.0, -392.0
SCALE = 22                          # pixels per metre
KIND = {0: (118, 118, 120), 2: (196, 194, 188), 3: (148, 178, 120), 1: (150, 140, 130), 4: (200, 180, 150)}


def px(x, z):
    return ((x - X0)*SCALE, (Z1 - z)*SCALE)


def ring(coords):
    return [px(x, z) for x, z in coords]


def main():
    plan = json.loads(sc.PLAN.read_text(encoding='utf-8'))
    img = Image.new('RGB', (int((X1-X0)*SCALE), int((Z1-Z0)*SCALE)), (235, 235, 230))
    d = ImageDraw.Draw(img, 'RGBA')
    for kind, tris in sc.read_ground():
        tris = np.asarray(tris, float)
        keep = ((tris[:, :, 0].max(1) > X0) & (tris[:, :, 0].min(1) < X1)
                & (tris[:, :, 2].max(1) > Z0) & (tris[:, :, 2].min(1) < Z1))
        for t in tris[keep]:
            d.polygon(ring(t[:, [0, 2]]), fill=KIND.get(kind, (0, 0, 0)))
    apron = plan['apron']
    d.polygon(ring(apron['outline']), fill=(70, 70, 76, 150), outline=(40, 90, 200), width=3)
    for hole in apron['holes']:
        d.polygon(ring(hole), fill=(110, 160, 90, 230), outline=(40, 90, 200), width=2)
    for group in plan['unpaved'].values():
        for g in group:
            d.polygon(ring(g['outline']), outline=(60, 130, 40), width=2)
    for g in plan['keep_clear']:
        area = sh.Polygon(g['outline'], g['holes'])
        d.polygon(ring(g['outline']), outline=(240, 200, 40), width=2)
        for k in np.arange(X0 - (Z1 - Z0), X1, .8):
            cut = area.intersection(sh.LineString([(k, Z0), (k + (Z1 - Z0), Z1)]))
            for part in sh.get_parts(cut):
                if part.geom_type == 'LineString':
                    d.line(ring(part.coords), fill=(240, 200, 40, 120), width=2)
    d.line(ring(plan['aisle_centreline']), fill=(240, 200, 40), width=2)
    court = sc.Court() if '--exits' in sys.argv else None
    hw, hl = plan['vehicles']['fleet_envelope_half']
    for bay in plan['bays']:
        d.polygon(ring(bay['corners']), outline=(225, 225, 225), width=1)
        car = sc.car(bay['x'], bay['z'], bay['yaw'], hw, hl)
        d.polygon(ring(car.exterior.coords), fill=(200, 80, 60, 120))
        f = sc.heading(bay['yaw'])
        c = np.array([bay['x'], bay['z']])
        d.line([px(*c), px(*(c + f*1.6))], fill=(20, 20, 20), width=3)
        d.ellipse([px(*(c + f*1.6))[0]-4, px(*(c + f*1.6))[1]-4, px(*(c + f*1.6))[0]+4, px(*(c + f*1.6))[1]+4], fill=(20, 20, 20))
        d.text(px(*(c - f*1.4 + np.array([.2, .3]))), bay['id'], fill=(255, 255, 255))
        if bay['wheel_stop']:
            stop = sc.box(*bay['wheel_stop'])
            d.polygon(ring(stop.exterior.coords), fill=(30, 30, 30))
    if court:
        for bay in court.bays:
            body = sc.swept(bay['exit'][2])
            d.polygon(ring(body.exterior.coords), outline=(250, 130, 20), width=1)
    for a, b in plan['paint_lines']:
        d.line([px(*a), px(*b)], fill=(250, 250, 250), width=max(2, int(sc.LINE_W*SCALE)))
    for t in plan['report']['trunks']:
        x, z = t['xz']
        r = t['radius']*SCALE
        d.ellipse([px(x, z)[0]-r, px(x, z)[1]-r, px(x, z)[0]+r, px(x, z)[1]+r], fill=(90, 60, 30))
    housing = sc.box(*json.loads(sc.EDGE_ROWS.read_text(encoding='utf-8'))['lift_gate'][0])
    d.polygon(ring(housing.exterior.coords), fill=(200, 40, 40))
    d.text((8, 8), 'South court plan, metres: +X east (right), +Z north (up). 1 m = %d px' % SCALE, fill=(0, 0, 0))
    img.save(OUT, optimize=True)


if __name__ == '__main__':
    main()
