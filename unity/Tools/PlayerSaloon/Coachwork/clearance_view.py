"""Plan-view proof of the driver-door clearances (offline drawing, not a Unity frame).

    python3 unity/Tools/PlayerSaloon/Coachwork/clearance_view.py OUT.png   # needs Pillow

Left: open road. Right: a wall 0.30 m from the stock box (blocked door), with the
right-side fallback point. Grey: stock parked box; dark: coachwork footprint;
orange: door swept 0..max (padded); red: door at its last angle; blue squares:
the player at 0 and 45 degrees; blue circle: the any-yaw disc.
"""
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clearance as cl  # noqa: E402

S, W, H = 130, 640, 820          # px per metre, panel size


def panel(scene, wall_x, pts):
    img = Image.new('RGB', (W, H), (245, 244, 240))
    d = ImageDraw.Draw(img)
    ox, oz = W*0.55, H*0.5

    def xy(x, z):
        return (ox+x*S, oz-z*S)

    def poly(g, fill, outline=None):
        for p in getattr(g, 'geoms', [g]):
            if p.is_empty:
                continue
            d.polygon([xy(x, z) for x, z in p.exterior.coords], fill=fill, outline=outline)
    s = cl.solve(scene, wall_x)
    if wall_x is not None:
        d.rectangle([xy(wall_x-3, 3)[0], 0, xy(wall_x, 0)[0], H], fill=(170, 160, 150))
    poly(scene.box, (215, 215, 215), (120, 120, 120))
    poly(scene.body, (70, 78, 74))
    poly(s['swept'], (246, 196, 140))
    poly(scene.door(s['max_door_deg']), (200, 60, 50))
    for c in pts:
        for yaw in (0, 45):
            sq = cl.square(c, yaw)
            d.line([xy(x, z) for x, z in sq.exterior.coords], fill=(40, 90, 200), width=2)
        r = cl.DISC*S
        cx, cz = xy(*c)
        d.ellipse([cx-r, cz-r, cx+r, cz+r], outline=(40, 90, 200))
        d.ellipse([cx-3, cz-3, cx+3, cz+3], fill=(40, 90, 200))
    d.text((10, 10), f'door max {s["max_door_deg"]:.0f} deg' + ('' if wall_x is None else f', wall x {wall_x:.3f}'), fill=0)
    return img


def main(out):
    sc = cl.Scene()
    r = cl.analyse()
    e = tuple(r['sequence']['after_exit_appear']['point'][::2])
    w = tuple(r['sequence']['before_entry_waiting']['point'][::2])
    f = tuple(r['fallback']['point'][::2])
    a = panel(sc, None, [e, w])
    b = panel(sc, -(cl.BOX_HALF[0]+0.30), [f])
    img = Image.new('RGB', (2*W, H))
    img.paste(a, (0, 0))
    img.paste(b, (W, 0))
    img.save(out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else str(HERE/'clearance.png'))
