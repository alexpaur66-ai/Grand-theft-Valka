"""Draw sightline.png: side and plan views of the crossover with the mirror's
reflected rays (game image: the car is hidden during capture, so rays continue
through it; physically blocked rays are drawn grey).

    python3 -I unity/Tools/Cabin/ReverseView/sightline.py /tmp/reverse-view.json
"""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reverse_view as rv  # noqa: E402

S = 34          # pixels per metre
W, H = 760, 520


def main():
    shape = json.loads(Path(sys.argv[1]).read_text())
    c = rv.car()
    img = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(img)
    pts = c['opaque'].reshape(-1, 3)[::7]
    samples, n = rv.glass_samples(shape, 9, 3)
    R = rv.reflected_rays(shape, samples, n)
    d_op = rv.hits(samples + R * 1e-3, R, c['opaque'])
    views = (('Side view (left = rear)', 0, lambda p: (p[..., 2], p[..., 1]), 40),
             ('Plan view (left = rear)', 1, lambda p: (p[..., 2], p[..., 0]), 300))
    for title, k, proj, top in views:
        ox, oy = 600, top + (190 if k == 0 else 90)
        def xy(p):
            a, b = proj(np.asarray(p, float))
            return ox + a * S, oy - b * S
        d.text((10, top), title, fill='black')
        if k == 0:
            d.line([xy([0, 0, -16])[0], oy, W, oy], fill=(150, 150, 150))
        px, py = xy(pts)
        for x, y in zip(px, py):
            d.point((x, y), fill=(120, 140, 170))
        for s, r, blocked in zip(samples, R, d_op):
            t = -s[1] / r[1] if r[1] < 0 else 15
            t = min(t, 15 / max(-r[2], 1e-3))
            e = s + r * t
            d.line([xy(s), xy(e)], fill=(190, 190, 190) if np.isfinite(blocked) else (200, 60, 40))
        ex, ey = xy(shape['eye'])
        d.ellipse([ex - 3, ey - 3, ex + 3, ey + 3], fill='black')
        mx, my = xy(shape['centre'])
        d.rectangle([mx - 2, my - 2, mx + 2, my + 2], fill=(20, 120, 40))
        # Bay rear edges at the final pose: 1.02 m (kerb places) and 0.52 m (SC03) behind the bumper.
        for gap in (0.52, 1.02):
            x, _ = xy([0, 0, c['rear'] - gap])
            d.line([x, oy - 4 if k == 0 else oy - 40, x, oy + 4 if k == 0 else oy + 40], fill=(40, 40, 200))
        for m in (5, 10):
            x, _ = xy([0, 0, c['rear'] - m])
            d.text((x - 8, (oy + 8) if k == 0 else (oy + 60)), f'{m} m', fill='black')
    d.text((10, H - 40), 'red: reflected sightlines reaching the street; grey: a real mirror would show the cabin there '
           '(game image shows the street)', fill='black')
    d.text((10, H - 24), 'black dot: driver eye; green: mirror; blue ticks: bay rear edges at the final pose', fill='black')
    img.save(HERE / 'sightline.png')


if __name__ == '__main__':
    main()
