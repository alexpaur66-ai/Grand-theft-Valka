"""Offline night plan of the Anděl return: lamp diffuse on the ground, before and after.

Uses the PragueSurface lamp term (upward normal, no paint, no specular) and
LampField's eight-slot selection with the camera 1.6 m above each sample.
The original district lamps are the control: today none is within the
shader's 19.5 m reach of this route, so the "before" panel is dark.
This is not a Unity frame.

  python3 -B views.py   # writes night-plan.png
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import shapely as sh
from shapely.geometry import LineString, shape

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import return_lighting as rl  # noqa: E402
import pinned  # noqa: E402


def field(g3, lamps):
    if len(lamps) == 0:
        return np.zeros(len(g3))
    cam = g3 + (0, 1.6, 0)
    d2c = ((cam[:, None, :] - lamps[None]) ** 2).sum(-1)
    srt = np.sort(np.minimum(d2c, rl.FIELD_R ** 2), 1)
    ninth = srt[:, rl.SLOTS] if lamps.shape[0] > rl.SLOTS else np.full(len(g3), rl.FIELD_R ** 2)
    rank = d2c.argsort(1).argsort(1)
    t = np.clip((ninth[:, None] - d2c) / 650, 0, 1)
    w = t * t * (3 - 2 * t) * (rank < rl.SLOTS) * (d2c < rl.FIELD_R ** 2)
    off = lamps[None] - g3[:, None]
    d2 = np.maximum((off ** 2).sum(-1), .04)
    dy = off[..., 1] / np.sqrt(d2)
    fall = w * np.clip(.28 + dy, 0, 1) * np.clip(1 - d2 / rl.RANGE2, 0, None)
    return (fall * np.clip(dy, 0, None) * 20 / (11 + d2)).sum(1)


def main():
    from geometry import elevation
    c, kinds, *_ = rl.load()
    data = json.loads((HERE / 'placements.json').read_text(encoding='utf-8'))
    line = LineString(c['centreline_xz'])
    existing = rl.existing_lamps(line.buffer(60))
    new = rl.lamp_lights(data['placed'], data['doors'], lambda x, z: elevation(x, z))
    x0, x1, z0, z1, px = 50, 380, -200, -10, 1.0
    xs, zs = np.meshgrid(np.arange(x0, x1, px), np.arange(z1, z0, -px))
    g = np.column_stack([xs.ravel(), zs.ravel()])
    g3 = np.column_stack([g[:, 0], elevation(g[:, 0], g[:, 1]), g[:, 1]])
    paved = sh.contains_xy(sh.union_all([kinds['road'], kinds['footway']]), g[:, 0], g[:, 1])
    panels = []
    for lamps in (existing, np.vstack([existing, new])):
        v = field(g3, lamps)
        base = np.where(paved, 20, 6)
        lum = np.clip(v / .6, 0, 1)
        rgb = np.stack([base + 235 * lum, base + 150 * lum, base + 60 * lum], 1).reshape(*xs.shape, 3)
        img = Image.fromarray(rgb.astype(np.uint8)).resize((xs.shape[1] * 2, xs.shape[0] * 2), Image.NEAREST)
        d = ImageDraw.Draw(img)
        for p in data['placed']:
            u, w = (p['x'] - x0) * 2 / px, (z1 - p['z']) * 2 / px
            d.ellipse([u - 3, w - 3, u + 3, w + 3], outline=(120, 200, 255))
        panels.append(img)
    W, H = panels[0].size
    out = Image.new('RGB', (W, 2 * H + 30), (0, 0, 0))
    d = ImageDraw.Draw(out)
    d.text((6, 2), 'Before: original district lamps only (none within 19.5 m of the route)', fill=(220, 220, 220))
    out.paste(panels[0], (0, 15))
    d.text((6, H + 17), 'After: 19 route lamps (blue rings) + 2 door lenses; plan view, north up, 1 px = 0.5 m',
           fill=(220, 220, 220))
    out.paste(panels[1], (0, H + 30))
    out.save(HERE / 'night-plan.png')
    print('night-plan.png', out.size)


if __name__ == '__main__':
    main()
