"""Offline flat-shaded views of the coachwork (software render, not a Unity frame).

    python3 unity/Tools/PlayerSaloon/Coachwork/views.py OUT.png    # needs Pillow
"""
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coachwork as cw  # noqa: E402
sys.path.insert(0, str(HERE.parents[1]/'MotorPool'/'CitySaloon'))
from preview import render  # noqa: E402  study renderer (#280)

# (paint, door angle, yaw, pitch, scale, centre offset) – design choices for the sheet
VIEWS = [('pine', 0, 300, 12, 120, 0), ('pine', 68, 270, 8, 120, 0),
         ('cream', 0, 140, 14, 120, 0), ('cream', 0, 0, 2, 520, .585)]


def sheet(out):
    tiles = []
    for k, (paint, deg, yaw, pitch, scale, dx) in enumerate(VIEWS):
        bs = cw.assembled(paint, deg)
        if dx:   # close-up of the left headlamp: shift the car sideways in view
            bs = [dict(b, positions=(b['positions'].astype(float)+[dx, .06, 0]).astype('<f4')) for b in bs]
        tmp = f'{out}.{k}.png'
        render(bs, math.radians(yaw), math.radians(pitch), tmp, scale=scale)
        tiles.append(Image.open(tmp).convert('RGB'))
        Path(tmp).unlink()
    img = Image.new('RGB', (1280, 800))
    for k, t in enumerate(tiles):
        img.paste(t, (640*(k % 2), 400*(k//2)))
    img.save(out)


if __name__ == '__main__':
    sheet(sys.argv[1] if len(sys.argv) > 1 else 'views.png')
