"""Pack the nearby buildings' original windows into low-cost tiled elevations."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw

from distance_map import RES
from buildings import tile_box, PAD

ART = RES.parent / 'Architecture'
SIZE = 2048
# Rows span eight bays. Vertical UVs are inset to keep adjacent stories out
# of the first mip levels. Long façades wrap horizontally.
REGIONS = {
    'office': (0, 224),
    'flats': (224, 1280),
    'entry': (1280, 1584),
    'garage': (1584, 1832),
    'stone': (1832, 1952),
    'eave': (1952, 2016),
    'zinc': (2016, 2048),
}


def paint():
    rng = random.Random(427)
    atlas = Image.open(RES / 'FacadeBays.png').convert('RGB')
    lime = Image.open(RES / 'FacadeLime.png').convert('RGB')
    screen = Image.new('RGB', (SIZE, SIZE))
    for x in range(0, SIZE, lime.width):
        for y in range(0, SIZE, lime.height):
            screen.paste(lime, (x, y))
    d = ImageDraw.Draw(screen, 'RGBA')

    def pane(kind, number, x, y, w, h):
        u, v, s, t = tile_box(kind, number)
        tile = atlas.crop((u+PAD, v+PAD, u+s-PAD, v+t-PAD))
        screen.paste(tile.resize((w, h), Image.Resampling.LANCZOS), (x, y))

    def lintel(x, y, w, h, ornate):
        d.rectangle((x-8, y+5, x+w+14, y+h+16), fill=(47, 42, 37, 67))
        d.rectangle((x-7, y-8, x+w+6, y+h+3), fill='#fbf6ed')
        d.rectangle((x-4, y-4, x+w+3, y+h+2), fill='#938a7a')
        d.rectangle((x-11, y+h+3, x+w+10, y+h+11), fill='#a59b8c')
        d.rectangle((x-11, y+h+3, x+w+10, y+h+6), fill='#fffaf1')
        if ornate:
            d.rectangle((x-10, y-13, x+w+12, y-8), fill='#fff8e9')
            d.rectangle((x-13, y-7, x+w+15, y-4), fill='#a69783')
            d.rectangle((x+w//2-8, y-17, x+w//2+8, y-1), fill='#f1e8d6')

    for i in range(8):
        x = i*256
        d.rectangle((x, 0, x+255, 223), fill='#9a9b97')
        pane('office', i, x+4, 28, 248, 166)
        d.rectangle((x, 3, x+255, 19), fill='#586264')
        d.rectangle((x, 204, x+255, 217), fill='#e8e0cb')
        for floor in range(4):
            y = 224 + floor*264
            d.rectangle((x, y, x+255, y+11), fill='#b9b1a3')
            d.rectangle((x, y+12, x+255, y+16), fill='#fffdf6')
            left = x + 70
            lintel(left, y+47, 116, 164, floor % 2 == 1)
            pane('window', (i*3+floor*7) % 32, left, y+47, 116, 164)
            if (i*7+floor) % 9 == 0:
                for j in range(8):
                    u = left-6+j*18
                    d.line((u, y+153, u, y+218), fill='#343b3c', width=3)
                for v in [y+149, y+201]:
                    d.rectangle((left-8, v, left+124, v+4), fill='#454842')
        d.rectangle((x, 1280, x+255, 1293), fill='#746b62')
        for v in range(1294, 1584, 41):
            d.rectangle((x, v, x+255, v+3), fill='#b8ad9d')
        d.rectangle((x, 1543, x+255, 1583), fill='#9b9184')
        if i in (0, 4):
            lintel(x+58, 1330, 140, 238, True)
            pane('door', i+2, x+58, 1330, 140, 240)
            d.rectangle((x+44, 1570, x+212, 1577), fill='#e3ddcf')
            d.rectangle((x+44, 1577, x+212, 1583), fill='#665c55')
        elif i in (1, 7):
            lintel(x+29, 1319, 198, 208, False)
            pane('shop', i+1, x+29, 1319, 198, 208)
        else:
            lintel(x+68, 1341, 120, 164, True)
            pane('window', i+11, x+68, 1341, 120, 164)
        d.rectangle((x, 1584, x+255, 1614), fill='#c1bbad')
        pane('garage', i, x+13, 1614, 230, 205)
        d.rectangle((x, 1819, x+255, 1831), fill='#756f62')
    for j in range(3):
        y = 1832+j*40
        d.rectangle((0, y, SIZE, y+39), fill='#847c70')
        for i in range(-1, 16):
            x = i*128+64*(j % 2)
            v = rng.randrange(145, 179)
            d.rectangle((x+1, y+1, x+126, y+37), fill=(v, v-6, v-13))
            d.line((x+1, y+1, x+126, y+1), fill='#c1b6a4', width=2)
    for i in range(64):
        v = int(191+53*math.cos(i*.265))
        d.line((0, 1952+i, SIZE, 1952+i), fill=(v, v-4, v-11))
    d.rectangle((0, 2016, SIZE, 2048), fill='#e5e3d8')
    for i in range(150):
        x = rng.randrange(SIZE)
        y = rng.randrange(2040)
        d.rectangle((x, y, x+rng.randrange(1, 9), y+rng.randrange(12, 118)), fill=(44, 32, 24, 11))
    grains = np.random.default_rng(59).normal(0, 3.2, (SIZE, SIZE, 1))
    canvas = Image.fromarray(np.clip(np.asarray(screen)+grains, 0, 255).astype('uint8'))
    canvas.save(ART / 'DistanceWalls.jpg', quality=91, subsampling=0, optimize=True)


if __name__ == '__main__':
    paint()
