"""Bake the real Smíchov building outlines and original streetscape art for Prague Drive."""
from __future__ import annotations

import argparse
import csv
import filecmp
import io
import json
import math
import random
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from shapely import (LineString, Point, Polygon, STRtree, constrained_delaunay_triangles,
                     get_parts, orient_polygons, segmentize)

from geometry import RES, elevation, samples, write_pack
from survey import garages, style_for
from massing import Massing, load as hillside_massing
from Plzenska import upper_shell
from HillGarage import garage as hill_garage

sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "Architecture"))
from CornerStudy import palace
from RadlickaCorner import corner
from NovySmichov import entrance
from PlzenskaLandmark import synagogue
from AndelFronts import streetfront
from KonvarceHouse import frontage as hill_frontage

DATA = Path(__file__).with_name('data')
MODEL_HEIGHTS = DATA / 'model-heights.csv'
MODEL_ROOFS = DATA / 'model-roofs.csv'
FONT = Path(__file__).resolve().parents[3] / 'node_modules/@fontsource/barlow-condensed/files'
ANDEL = {'35184402725535', '35184402725536'}  # owned by Architecture/Andel
MALL = entrance.KEY
# The original arcade treatment is retained for the before/after survey.
ARCADE = synagogue.KEY
CORNER = '35184402746001'
# Reuse the existing fictional Fotografie on the south face of way 28911641.
# The three original synagogue displays fit this single window as one case.
FOTOGRAFIE = '35184401000473'
FOTOGRAFIE_BAY = 9
FOTOGRAFIE_CASE = -1
# Plzeňská 232/4 and 23/2 (OSM ways 28911639 and 28911640) face the tram
# stop. OSM maps only food service in them, so their ground floors carry
# original eatery displays. Per primary-face bay index: (glazing tile, sign).
# Tile 8 is the dark-framed dining room. Sign 10 reads BISTRO (fast food),
# 8 RESTAURACE, None is a plain fascia. Plzenska/README.md has the evidence,
# dates and the estimated tenant extents.
EATERY_CASES = upper_shell.EAST
EATERIES = {
    upper_shell.WEST: {0: (8, None), 1: (8, None), 3: (8, 10), 4: (8, None),
                       5: (8, None), 6: (8, None)},
    EATERY_CASES: {0: (8, 8), 1: (8, None), 3: (8, None), 4: (8, 10),
                   5: (8, None), 6: (8, None)},
}
EATERY_TRIM = '3a3e40'
# The Štefánikova return of 23/2 (tasks 62–64, Plzenska/README.md). Its
# ground floor, plinth, cornice and belt courses continue the Plzeňská front
# round the corner. U is metres from the corner along the return, floor 0
# is the shop floor. Only drawing changes: no random draw, door, threshold,
# path or collision moves.
RETURN = {
    EATERY_CASES: {
        'glazing': (.47, 16.09),     # flat graphite glazing under the dark fascia
        'balconies': (2, 3, 4),      # stacked in the east bay of the Plzeňská front
        'stack': -1,                 # that bay: the last front bay, next to the corner
        'corner': .47,               # slab ends at the bay edge, short of the corner
        'render': upper_shell.RENDER,
    },
}
DOMOVY = '35184402714333'
# Cool pale grey-white mineral render on Ženské domovy (#127 F7, R1/R3/P1,
# approximate: read by eye, camera white balance unknown). Domovy/domovy.py
# draws its infill in the same value so no warm shell edge shows around it.
DOMOVY_RENDER = 'dadedc'
# Retain the old procedural silhouettes and finishes when removing villa
# windows (their RNG calls affected these roofs). No new surveyed roof data.
GARAGE_ROOFS = {
    '35184538896352': (False, 'b9694d'),
    '35185747734297': (True, 'a65337'),
    '35185747734303': (True, 'b9694d'),
}
# Way 166807513 on the Na Konvářce bank. Finished thresholds in local metres,
# sampled on the two ends of each opening over the shipped terrain. Recheck
# these against PG01 in check_garages.py when editing the surrounding grade.
BANK_SILLS = {'35184538896345': ((31.140, 31.257), (31.271, 31.704))}


@dataclass(frozen=True)
class WindowBox:
    bay: int
    width: float
    pot: str
    blooms: str
    seed: int


@dataclass(frozen=True)
class GardenFrontage:
    opening: tuple[float, float]
    sill: float
    door_width: float
    door_tile: int
    plaster: str
    trim: str
    metal: str
    boxes: tuple[WindowBox, ...]

    def along(self, face):
        dx, dz = self.opening[0]-face.x, self.opening[1]-face.z
        depth = dx*face.tz-dz*face.tx
        along = dx*face.tx+dz*face.tz
        if abs(depth) < .02 and .86 < along < face.length-.86:
            return along


# Original entrances on the walls facing SouthGardens W1 and W3. The mapped
# outlines give no door locations. Sills fit the installed PG01 and the
# exterior landings in SouthGardens. Keep the 0.18 m stone projection shared.
GARDEN_FRONTAGES = {
    # W1 · OSM way 50215349. Ochre limewash, fir door and warm stone.
    '35184422304181': GardenFrontage((-9.703920, -2055.588327), 58.480, 1.10,
                                    4, 'dcc5a0', 'eae0ca', '514b40',
                                    (WindowBox(0, .94, '945943', 'da615c', 35),
                                     WindowBox(3, .67, '6f6455', 'cb6f82', 216))),
    # W3 · OSM way 50215346. Pale grey render, red-brown door and zinc.
    '35184422304178': GardenFrontage((2.626735, -2081.719824), 59.720, 1.06,
                                    3, 'dad9cc', 'ece8da', '616d6b',
                                    (WindowBox(0, 1.02, '77644f', 'd25f7b', 93),)),
}

# A single atlas keeps apartments, shop windows and large office glazing in the
# same draw call. All art is generated at build time. Keep a gutter for mipmaps.
SIZE, PAD = 4096, 8
TILES = {
    # Y, width, height, count
    'window': (0, 256, 512, 32),
    'shop': (1024, 512, 256, 32),
    'sign': (2048, 512, 128, 16),
    'accent': (2304, 256, 256, 16),
    'garage': (2560, 512, 512, 8),
    'door': (3072, 256, 512, 16),
    'office': (3584, 512, 512, 8),
}
SHOPS = (
    ('KAVÁRNA', '234949', 'f4dfb8'), ('PEKAŘSTVÍ', '944733', 'ffe7b6'),
    ('KNIHY', '274762', 'ffe8bd'), ('KVĚTINY', '435746', 'f1ebc8'),
    ('FOTOGRAFIE', '24292a', 'f7f1e0'), ('CUKRÁRNA', 'e4bfb0', '522833'),
    ('GALERIE', 'e6d9ba', '24272b'), ('PAPÍRNICTVÍ', '853535', 'f1e1c4'),
    ('RESTAURACE', '3b302b', 'f6c379'), ('VINOTÉKA', '502a35', 'ffeac3'),
    ('BISTRO', 'c64b29', 'fff3da'), ('POTRAVINY', '375534', 'ffedd2'),
    ('ČAJOVNA', 'dfc99e', '402f27'), ('ANTIK', '393127', 'f2d794'),
    ('OPTIKA', '234564', 'f8eedc'), ('PASÁŽ', '2b3134', 'f2ece1')
)
TINTS = ('fce8bc', 'e7d0ac', 'd4a47b', 'b96d51', 'cc9f75', 'f1d6a5',
         'cba08b', 'd4cbb9', 'f2e7ca', 'c2cace', 'd6d3bc', 'e4c698')


def rgb(value):
    return tuple(bytes.fromhex(value.removeprefix('#'))) if isinstance(value, str) else value


def tint(value, k):
    return tuple(max(0, min(255, round(t*k))) for t in rgb(value))


def tile_box(kind, index):
    y, width, height, count = TILES[kind]
    assert 0 <= index < count
    row, col = divmod(index, SIZE // width)
    return col * width, y + row * height, width, height


@lru_cache(None)
def tile_uv(kind, index):
    x, y, w, h = tile_box(kind, index)
    return uv_box((x+PAD)/SIZE, 1-(y+h-PAD)/SIZE, (x+w-PAD)/SIZE, 1-(y+PAD)/SIZE)


def tile_region(kind, index, left, top, right, bottom):
    """A detail in the packed artwork, in pixels from inside the top-left gutter."""
    x, y, w, h = tile_box(kind, index)
    if not (0 <= left < right <= w-2*PAD and 0 <= top < bottom <= h-2*PAD):
        raise ValueError(f'Detail outside {kind} tile {index}')
    x += PAD
    y += PAD
    return uv_box((x+left)/SIZE, 1-(y+bottom)/SIZE, (x+right)/SIZE, 1-(y+top)/SIZE)


def uv_box(x0, y0, x1, y1):
    return (x0, y0), (x0, y1), (x1, y1), (x1, y0)


@lru_cache(None)
def font_subset(subset, size):
    # The game's own open font. The Czech glyphs span the two Unicode subsets.
    from fontTools.ttLib import TTFont
    from PIL import ImageFont
    with TTFont(FONT / f'barlow-condensed-{subset}-700-normal.woff') as source:
        chars = source.getBestCmap().keys()
        stream = io.BytesIO()
        source.flavor = None
        source.save(stream)
        stream.seek(0)
        return ImageFont.truetype(stream, size), chars


def label(art, word, baseline, width, fg, size):
    for pt in range(size, 9, -4):
        latin, chars = font_subset('latin', pt)
        extended, extra = font_subset('latin-ext', pt)
        assert all(ord(c) in chars or ord(c) in extra for c in word)
        fonts = [latin if ord(c) in chars else extended for c in word]
        widths = [font.getlength(c) + pt*.065 for c, font in zip(word, fonts)]
        if sum(widths) <= width-28:
            break
    x = (width-sum(widths))*.5
    for char, face, spacing in zip(word, fonts, widths):
        art.text((x+2, baseline+3), char, fill=(12, 14, 14, 96), font=face, anchor='ls')
        art.text((x, baseline), char, fill=fg, font=face, anchor='ls')
        x += spacing


def draw_sign(d, i, w, h):
    word, bg, fg = SHOPS[i]
    d.rectangle((0, 0, w, h), fill=rgb(bg))
    d.rectangle((3, 3, w-4, h-4), outline=tint(bg, .54), width=4)
    d.rectangle((10, 9, w-11, h-10), outline=(*rgb(fg), 180), width=2)
    label(d, word, int(h*.746), w, rgb(fg), 78)


def glass(d, w, h, rng, strength, horizon=.36):
    """The opposite roofline in the glass. Reflections are baked and inexpensive."""
    skyline = [(0, 0)]
    x = -rng.randint(0, 120)
    while x < w:
        y = int(h*rng.uniform(horizon-.11, horizon+.11))
        size = rng.randint(48, 225)
        skyline.extend(((x, y), (x+12, y-18), (x+22, y-18), (x+22, y-34),
                        (x+32, y-34), (x+32, y-18), (x+size-12, y-18), (x+size, y)))
        if y < h:
            d.rectangle((x, y, x+size-1, h), fill=(51, 61, 58, strength))
        d.polygon(skyline[-8:], fill=(91, 67, 55, strength))
        for xp in range(x+6, x+size-11, 23):
            for yp in range(y+8, h, 38):
                d.rectangle((xp, yp, xp+11, yp+21), fill=(17, 26, 34, strength))
        x += size
    # Insert the sky last to obtain a continuous, gently sloping silhouette.
    d.polygon(skyline + [(x, 0)], fill=(144, 186, 212, min(230, int(strength*1.6))))
    for offset in range(0, h, 9):
        d.rectangle((0, offset, w, offset+8), fill=(144, 186, 212, round(32*(1-offset/h))))
    for i in range(3):
        x = rng.randrange(-w//2, w)
        width = rng.randrange(5, 65)
        d.polygon([(x, h), (x+width, h), (x+w*.48+width, 0), (x+w*.48, 0)],
                  fill=(209, 224, 225, 7+i*3))


def bevel(d, rect, color, size):
    x0, y0, x1, y1 = rect
    d.rectangle(rect, fill=rgb(color))
    d.line(((x0, y1), (x0, y0), (x1, y0)), fill=tint(color, 1.24), width=size)
    d.line(((x1, y0), (x1, y1), (x0, y1)), fill=tint(color, .52), width=size)


def frame(d, w, h, col, s):
    d.rectangle((0, 0, w-1, h-1), outline=tint(col, .32), width=s+6)
    d.rectangle((2, 2, w-3, h-3), outline=rgb(col), width=s)
    d.rectangle((4, 4, w-5, h-5), outline=tint(col, 1.2), width=2)
    d.rectangle((s, s, w-s-1, h-s-1), outline=tint(col, .63), width=3)
    d.rectangle((s+4, s+4, w-s-5, h-s-5), outline=(0, 0, 0, 62), width=8)


def plant(d, rng, x, y, radius):
    for j in range(16):
        a = rng.uniform(-1.32, 1.32)
        px, py = x+math.sin(a)*radius, y-math.cos(a)*rng.uniform(.5, 1.8)*radius
        leaf = rgb(rng.choice(('38592f', '708152', '879258', '3a613c')))
        d.line((x, y, px, py), fill=leaf, width=2)
        d.ellipse((px-4, py-6, px+5, py+6), fill=leaf)
        if j % 3 == 2:
            d.ellipse((px-3, py-10, px+6, py), fill=rgb(rng.choice(('ea6447', 'efe3c1', 'e39a84'))))
    d.polygon(((x-11, y), (x+11, y), (x+8, y+15), (x-8, y+15)), fill=(150, 73, 42))
    d.rectangle((x-13, y, x+13, y+3), fill=(208, 122, 74))


def draw_accent(d, i, w, h):
    """Small repeating reliefs. No image or decal downloads are required."""
    if i < 6:
        # Hinged timber shutters and painted ventilation louvers.
        color = ('49665b', '704a3f', 'b0b3a9', '3e505d', '666e6e', 'a49d86')[i]
        d.rectangle((0, 0, w, h), fill=tint(color, .41))
        for y in range(8, h-14, 7 if i < 4 else 16):
            d.rectangle((11, y, w-12, y+5), fill=rgb(color))
            d.line((11, y, w-12, y), fill=tint(color, 1.31))
        frame(d, w, h, color, 13)
        if i < 4:
            bevel(d, (14, h/2-6, w-15, h/2+6), color, 2)
            for y in (22, h-29):
                bevel(d, (2, y, 61, y+5), '36332a', 1)
        else:
            for x in (8, w-9):
                for y in (8, h-9):
                    d.ellipse((x-3, y-3, x+3, y+3), fill=(52, 49, 44))
    elif i < 10:
        # Greyscale mouldings tint to the local stone in the mesh.
        bevel(d, (0, 0, w-1, h-1), 'b6b6b6', 8)
        bevel(d, (12, 14, w-13, h-15), 'e5e5e5', 5)
        if i in (6, 7):
            for angle in range(0, 360, 45 if i == 6 else 30):
                a = math.radians(angle)
                pts = [(120+math.cos(a+da)*r, 120+math.sin(a+da)*r)
                       for r, da in ((13, 0), (65, -.21), (91, 0), (65, .21))]
                d.polygon([(x, y+8) for x, y in pts], fill=(139, 139, 139))
                d.polygon(pts, fill=(248, 248, 248))
                d.polygon(pts[:3], fill=(196, 196, 196))
            for r, v in ((31, 140), (26, 237), (19, 189), (13, 250)):
                d.ellipse((120-r, 120-r, 120+r, 120+r), fill=(v, v, v))
        else:
            columns = 4 if i == 8 else 9
            for x in np.linspace(27, w-28, columns):
                d.rounded_rectangle((x-7, 21, x+8, h-22), radius=7, fill=(148, 148, 148))
                d.rounded_rectangle((x-5, 24, x+5, h-22), radius=5, fill=(195, 195, 195))
                d.line((x+7, 29, x+7, h-28), fill=(254, 254, 254), width=4)
    else:
        # Printed postcards for shop fascia inserts, set in painted brass frames.
        tone = ('482e36', '2b534d', '31455b', '725443', '43563f', '342d27')[i-10]
        gold = 'f3d6a3'
        word = ('VÍNO', 'KÁVA', 'KNIHY', 'PEČIVO', 'ČAJ', 'FOTO')[i-10]
        d.rectangle((0, 0, w, h), fill=rgb(tone))
        d.rectangle((9, 9, w-10, h-10), outline=rgb(gold), width=3)
        d.ellipse((71, 20, 169, 118), outline=rgb(gold), width=3)
        d.polygon(((89, 89), (105, 60), (117, 73), (130, 48), (153, 89)), fill=rgb(gold))
        d.ellipse((103, 40, 115, 52), fill=rgb(gold))
        label(d, word, 191, w, rgb(gold), 65)
        d.line((43, 210, 197, 210), fill=rgb(gold), width=2)


def sash_fittings(d, w, h):
    """Thin lock stile, concealed hinge caps and brass fastener."""
    cx, y = w//2, int(h*.62)
    d.line((cx+3, 15, cx+3, h-15), fill=(23, 19, 16, 156), width=2)
    d.line((cx+5, 15, cx+5, h-15), fill=(242, 228, 203, 100))
    for x in (9, w-12):
        for top in (int(.41*h), h-70):
            bevel(d, (x-2, top, x+2, top+22), 'b0a692', 1)
            d.line((x-2, top+9, x+2, top+9), fill=rgb('53453b'))
    bevel(d, (cx-6, y-9, cx+1, y+13), '685345', 1)
    bevel(d, (cx-5, y-1, cx+7, y+5), 'c3965f', 1)
    d.line((cx-3, y, cx+6, y), fill=rgb('ffdfa4'))


def draw_window(d, i, w, h, rng):
    office = i >= 32
    color = rng.choice(('e8e4d7', 'cfc4b0', 'fdf1db') if i < 12 else
                       ('563a2d', '583e2c', '3b493c') if i < 20 else
                       ('ded8ce', 'd1d1c9', 'c8c4bd') if i < 28 else ('324344', '465051'))
    d.rectangle((0, 0, w, h), fill=rgb('655039' if i in (0, 14, 22, 33) else '192128'))
    if i % 4 == 2 or office and i % 2:
        for j in range(24, rng.randrange(110, 475), 11):
            d.rectangle((0, j, w, j+7), fill=(192, 180, 161, 130))
    elif i % 5 != 3 and not office:
        for side in (-1, 1):
            fold = rng.uniform(.14, .45)
            for x in range(0, int(fold*w), 4):
                sx = x if side == 1 else w-x
                value = int(130+60*math.cos(x*.29)+rng.randrange(12))
                d.line((sx, 10, sx-side*x*.18, h), fill=(value, value, value-12, 144), width=4)
    if i in (0, 14, 22, 33):
        x = w*.63
        d.line((x, 0, x, 127), fill=(42, 33, 18), width=3)
        d.polygon(((x-12, 121), (x+12, 121), (x+36, 166), (x-36, 166)),
                  fill=(252, 205, 124))
        d.ellipse((x-11, 158, x+11, 175), fill=(255, 243, 181))
    if i % 3 == 1 and not office:
        for x in (45, w-70):
            plant(d, rng, x, h-38, 17)
    horizon = ((.24, .38, .52, .66, .71, .86, .98, 1.12)[i-32] if office else
               (.32, .47, .21, .61)[i % 4])
    glass(d, w, h, rng, rng.randint(48, 83) if not office else rng.randint(86, 122), horizon)
    frame(d, w, h, color, 12 if not office else 8)
    if not office:
        bevel(d, (w*.5-7, 9, w*.5+7, h-8), color, 2)
        if i < 20:
            bevel(d, (10, h*.29-7, w-10, h*.29+7), color, 3)
            if i % 4 == 0:
                for y in (h*.535, h*.77):
                    bevel(d, (10, y-3, w-10, y+3), color, 1)
        elif i % 2:
            bevel(d, (w*.5, h*.39-4, w-10, h*.39+4), color, 2)
        if i >= 16:
            sash_fittings(d, w, h)
        else:
            bevel(d, (w*.5-7, h*.62, w*.5+11, h*.62+6), '957246', 2)
    else:
        for x in (w/3, w*2/3):
            bevel(d, (x-4, 5, x+4, h-5), color, 2)
        if i % 3 == 0:
            bevel(d, (4, h*.77, w-5, h*.77+10), color, 2)


TRADITIONAL_DOOR_SLOT = (144, 267, 208, 288)


def draw_door(d, i, w, h, rng):
    color = ('533726', '5c402c', '3c4943', '743f32', '455044', '544a40', '3c4248', '292f35')[i%8]
    d.rectangle((0, 0, w, h), fill=rgb('20272b'))
    if i >= 8:
        d.rectangle((12, 12, w-13, h-13), fill=(141, 130, 105, 78))
    glass(d, w, h, rng, 70)
    frame(d, w, h, color, 18)
    bevel(d, (13, 69, w-13, 85), color, 3)
    if i < 8:
        bevel(d, (w//2-9, 75, w//2+9, h-11), color, 3)
        for x in (16, w//2+9):
            bevel(d, (x, h//2, x+94, h-12), color, 3)
            for y in (h//2+10, h-112):
                bevel(d, (x+10, y, x+84, y+84), tint(color, .72), 5)
            if i % 3 == 1:
                for v in range(x+22, x+92, 26):
                    d.line((v, 83, v, h//2), fill=rgb('28241f'), width=4)
    else:
        bevel(d, (16, h-54, w-16, h-12), color, 2)
    x = w//2-24 if i < 8 else w-28
    bevel(d, (x-4, 225, x+6, 298), '302f29', 1)
    bevel(d, (x-6, 230, x+2, 289), 'cd9959', 2)
    d.line((x-4, 230, x-4, 289), fill=(243, 223, 167), width=2)
    d.rectangle((19, 20, 80, 52), fill=(225, 218, 183, 166))
    if i < 8:
        # Recessed timber fields with a raised inner panel and moulded edge.
        for x in (16, w//2+9):
            for y in (h//2+10, h-112):
                d.rectangle((x+13, y+3, x+81, y+81), outline=tint(color, .5), width=2)
                bevel(d, (x+18, y+9, x+76, y+75), tint(color, 1.02), 4)
                bevel(d, (x+21, y+12, x+73, y+72), tint(color, .9), 2)
            bevel(d, (x, h-34, x+94, h-14), '645644', 2)
            for v in (x+6, x+87):
                d.ellipse((v-2, h-26, v+2, h-22), fill=rgb('a89c7c'))
        # Letter slot in the fixed leaf, cylinder below the pull.
        bevel(d, TRADITIONAL_DOOR_SLOT, '896d4a', 2)
        bevel(d, (149, 271, 203, 284), '48382c', 2)
        d.line((151, 272, 201, 272), fill=rgb('d7b278'), width=2)
        d.ellipse((88, 303, 101, 318), fill=rgb('b49762'), outline=rgb('463a30'), width=2)
        d.line((94, 308, 94, 314), fill=rgb('332621'), width=2)
        for x in (9, w-12):
            for y in (112, 361):
                bevel(d, (x-3, y, x+3, y+24), '716457', 1)
        bevel(d, (20, 21, 79, 51), '927f5b', 2)
        d.rectangle((24, 25, 75, 47), fill=rgb('686557'))
        for y in range(28, 47, 4):
            d.line((26, y, 73, y), fill=rgb('aaa085'), width=2)


def counter(d, i, rng):
    """Alternative warm displays for multi-bay tenants."""
    # An open interior, plaster returns and the edge of the shop counter.
    d.rectangle((19, 174, 477, 385), fill=(85, 56, 39))
    for x in range(24, 476, 14):
        d.line((x, 175, x, 384), fill=(46, 31, 24, 93), width=2)
    bevel(d, (20, 352, 476, 387), '674734', 3)
    bevel(d, (19, 339, 477, 353), 'b79669', 3)
    for x in (44, 435):
        plant(d, rng, x, 321, 41)
    if i in (0, 8, 10, 12):
        # Espresso machine, a brass gauge, stacked cups and jars.
        bevel(d, (65, 207, 294, 335), '6f4c39', 3)
        bevel(d, (83, 245, 277, 317), '38291d', 4)
        bevel(d, (62, 210, 297, 255), 'c48b57', 4)
        for x in (108, 187, 256):
            d.ellipse((x-12, 219, x+12, 243), fill=(50, 43, 39))
            d.ellipse((x-8, 223, x+8, 239), fill=(230, 216, 185))
            d.line((x, 231, x+3, 225), fill=(39, 36, 33), width=2)
            bevel(d, (x-11, 253, x+11, 265), '996337', 2)
            d.line((x, 260, x+35, 273), fill=(49, 35, 27), width=7)
            for y in (295, 287, 192, 182):
                d.rounded_rectangle((x-17, y, x+17, y+16), radius=6, fill=(234, 218, 184))
                d.ellipse((x+12, y+3, x+24, y+11), outline=(214, 191, 152), width=3)
        for x in (336, 389):
            d.rounded_rectangle((x-21, 256, x+20, 338), radius=9, fill=(50, 35, 29))
            bevel(d, (x-18, 252, x+18, 264), 'b78f56', 2)
            d.rectangle((x-17, 281, x+17, 308), fill=(203, 185, 139))
    elif i in (1, 5, 11):
        for x in (128, 254, 378):
            # Baskets of baguettes and croissants.
            for _ in range(9):
                u = x+rng.randrange(-41, 41)
                v = rng.randrange(181, 258)
                d.line((u, v, x, 320), fill=rgb(rng.choice(('d69b52', 'b8793b', 'e8b76d'))),
                       width=16)
                d.line((u-5, v+14, u+4, v+20), fill=(254, 218, 159), width=4)
            d.polygon(((x-59, 271), (x+59, 271), (x+51, 338), (x-50, 338)), fill=(144, 86, 45))
            for y in range(275, 331, 8):
                d.line((x-53, y, x+53, y), fill=(203, 142, 82), width=3)
            bevel(d, (x-26, 285, x+26, 321), 'dfcfaf', 2)
            d.line((x-18, 302, x+15, 302), fill=(55, 43, 35), width=3)
    elif i in (4, 6, 13):
        # Camera bodies, viewfinders and nested lens rings, with a print behind.
        for x, y in ((117, 264), (242, 229), (368, 265)):
            d.rectangle((x-53, 175, x+52, 319), fill=(194, 181, 156))
            d.rectangle((x-48, 181, x+47, 309), fill=(106, 109, 105))
            bevel(d, (x-54, y, x+54, y+65), '242222', 3)
            bevel(d, (x-52, y, x+52, y+19), 'a59a85', 2)
            bevel(d, (x-19, y-14, x+19, y+11), 'c1b8a3', 3)
            for r, c in ((33, '141211'), (29, '887861'), (26, '231f1e'), (19, '36474a'),
                         (15, '0c131a')):
                d.ellipse((x-r, y+37-r, x+r, y+37+r), fill=rgb(c))
            d.ellipse((x-11, y+24, x-4, y+30), fill=(164, 207, 206))
            if y < 250:
                bevel(d, (x-56, 296, x+56, 339), '7a5440', 4)
    elif i in (3, 9):
        for x in (91, 210, 350):
            plant(d, rng, x, 295, rng.randint(40, 77))
            bevel(d, (x-27, 296, x+27, 338), '997357', 3)
    else:
        for x, y in ((100, 206), (211, 181), (324, 214)):
            c = rgb(rng.choice(('8e533d', '366763', 'bf9358', 'c8c0ae', '57697a')))
            bevel(d, (x, y, x+85, y+114), c, 3)
            d.rectangle((x+9, y+11, x+76, y+50), fill=(212, 199, 165))
            d.polygon(((x+15, y+89), (x+58, y+50), (x+78, y+93)), fill=(35, 40, 46))
            for j in range(4):
                bevel(d, (x-4, 322+j*5, x+84, 327+j*5), c, 1)


def draw_shop(d, i, w, h, rng):
    alternate = i >= 16
    i %= 16
    tone = SHOPS[i][1]
    d.rectangle((0, 0, w, h), fill=(39, 33, 26) if not alternate else (68, 51, 37))
    # Warm lamps, shelf shadows and stock behind the glass.
    for x in (range(103, w, 149) if alternate else range(72, w, 114)):
        y = rng.randrange(92, 147)
        d.line((x, 0, x, y), fill=(114, 99, 73), width=3)
        for k in range(8, 0, -1):
            d.ellipse((x-11*k, y-10*k, x+11*k, y+19*k), fill=(255, 158, 53, 10))
        d.polygon(((x-8, y-14), (x+8, y-14), (x+34, y+12), (x-34, y+12)),
                  fill=(197, 149, 73))
        d.ellipse((x-26, y+8, x+26, y+18), fill=(255, 238, 193))
    for j in range(0 if alternate else 3):
        y = 225+76*j
        if i in (0, 8, 10, 12) and j < 2:
            if j == 0:
                # Behind the front counter, a framed chalk menu and a row
                # of café chairs break up the repeating display shelving.
                bevel(d, (109, 165, w-109, 267), '9a6e42', 5)
                d.rectangle((116, 172, w-116, 260), fill=(37, 51, 41))
                for dy in (185, 202, 219, 236, 251):
                    for x in (132, 264):
                        for k in range(rng.randrange(7, 16)):
                            d.line((x+5*k, dy, x+5*k+2, dy-rng.randrange(2, 8)),
                                   fill=(215, 213, 200), width=2)
                        d.line((x+91, dy-3, x+101, dy-3), fill=(222, 209, 195), width=3)
                for x in (62, 187, 309, 433):
                    d.rounded_rectangle((x-39, 291, x+39, 377), radius=17,
                                        outline=(145, 90, 53), width=7)
                    for dx in (-20, 0, 20):
                        d.line((x+dx, 293, x+dx, 363), fill=(122, 76, 46), width=5)
            continue
        bevel(d, (15, y, w-15, y+7), '835637', 1)
        if i in (0, 10, 12):
            for x in (88, 241, 397):
                d.ellipse((x-21, y-5, x+21, y+1), fill=(190, 185, 158))
                d.ellipse((x+6, y-19, x+23, y-6), outline=(222, 215, 195), width=3)
                d.rounded_rectangle((x-13, y-21, x+13, y-3), radius=6, fill=(232, 224, 201))
                plant(d, rng, x+40, y-14, 14)
            continue
        x = 26
        while x < w-36:
            c = rgb(rng.choice(('844939', '43635a', 'ce9949', 'c8c0ae', 'c5774d', '57697a')))
            if i in (1, 5, 11):
                if i == 11:
                    # Group fruit in shallow wood crates.
                    fruit = ('8baf47', 'd15732', 'e29428', 'b2a434')[(x//110+j) % 4]
                    for dx, dy in ((8, -26), (24, -26), (0, -14), (15, -14), (30, -14)):
                        d.ellipse((x+dx, y+dy-8, x+dx+17, y+dy+9), fill=tint(fruit, rng.uniform(.8, 1.1)))
                        d.line((x+dx+4, y+dy-2, x+dx+8, y+dy-5), fill=(251, 202, 126), width=2)
                    d.rectangle((x, y-11, x+47, y), fill=(160, 114, 78))
                    x += 50
                else:
                    length = rng.choice((44, 52, 68))
                    y0 = y-rng.randrange(20, 37)
                    d.ellipse((x, y0, x+length, y-2), fill=rgb(rng.choice(('d6a652', 'bf863d', 'b47531'))))
                    for cut in range(x+9, x+length-7, 11):
                        d.line((cut, y0+7, cut+6, y-9), fill=(245, 207, 141), width=4)
                    x += length+4
            elif i in (2, 7):
                book, rise = rng.randrange(6, 15), rng.randrange(23, 45)
                d.rectangle((x, y-rise, x+book, y), fill=c)
                d.line((x+1, y-rise+5, x+book-1, y-rise+5), fill=(211, 191, 157), width=2)
                x += book+2
            elif i in (3, 12):
                plant(d, rng, x+20, y-15, 23)
                x += 52
            elif i in (4, 6, 13):
                d.rectangle((x, y-58, x+43, y-2), fill=(216, 205, 176))
                d.rectangle((x+4, y-53, x+39, y-6), fill=c)
                d.polygon([(x+5, y-20), (x+13, y-34), (x+40, y-19), (x+40, y-6), (x+5, y-6)],
                          fill=(31, 45, 50, 180))
                x += 59
            elif i == 14:
                d.ellipse((x, y-34, x+31, y-12), outline=c, width=4)
                d.ellipse((x+40, y-34, x+71, y-12), outline=c, width=4)
                d.line((x+30, y-26, x+40, y-26), fill=c, width=4)
                x += 88
            elif i in (8, 9):
                d.rectangle((x+5, y-53, x+10, y-33), fill=c)
                d.rounded_rectangle((x, y-38, x+15, y-2), radius=4, fill=c)
                d.rectangle((x+1, y-24, x+14, y-11), fill=(225, 204, 148))
                x += 23
            else:
                d.rounded_rectangle((x, y-18, x+26, y-2), radius=5, fill=c)
                x += 36
    if alternate:
        counter(d, i, rng)
    elif i in (4, 6, 13):
        # One gallery hanging with mats, railway bridge and skyline.
        d.rectangle((17, 146, w-18, h-108), fill=(73, 59, 49))
        for x, y, side in ((36, 206, 102), (159, 162, 170), (355, 214, 106)):
            bevel(d, (x-4, y-4, x+side+4, y+side+4), '2b231f', 4)
            d.rectangle((x, y, x+side, y+side), fill=(221, 207, 176))
            s = side/100
            def point(u, v):
                return x+s*u, y+s*v
            d.rectangle((point(9, 9), point(91, 91)), fill=rng.choice(((137, 157, 168),
                        (199, 154, 103), (162, 134, 127))))
            d.ellipse((point(56, 22), point(74, 40)), fill=(244, 213, 165))
            d.polygon([point(u, v) for u, v in ((9, 62), (31, 38), (63, 57), (87, 47),
                                                (91, 60), (91, 87), (9, 87))], fill=(86, 87, 81))
            for u in (15, 55):
                d.rectangle((point(u, 49), point(u+7, 66)), fill=(42, 43, 45))
                d.polygon([point(a, b) for a, b in ((u-2, 49), (u+3, 32), (u+9, 49))],
                          fill=(42, 43, 45))
            d.rectangle((point(9, 65), point(91, 74)), fill=(42, 43, 45))
            d.rectangle((point(9, 82), point(91, 91)), fill=(136, 152, 154))
        bevel(d, (13, h-146, w-16, h-135), '9c7045', 3)
    glass(d, w, h, rng, 49)
    frame(d, w, h, tone, 14)
    bevel(d, (10, h-90, w-10, h-11), tone, 3)
    for x in (20, w//2+4):
        bevel(d, (x, h-81, x+w//2-24, h-22), tint(tone, .82), 5)
    bevel(d, (10, 58, w-10, 72), tone, 3)
    if i % 2:
        bevel(d, (w*.5-7, 12, w*.5+7, h-86), tone, 3)


def garage_panes(i, w):
    """Clear rectangles inside the gaskets. Both paint and the pane mask use these."""
    count = {1: 4, 5: 3, 7: 5}.get(i, 0)
    for j in range(count):
        a, b = 16+j*(w-32)//count, 16+(j+1)*(w-32)//count
        yield a+14, 28, b-14, 81 if i == 5 else 70


def draw_garage(d, i, w, h, rng):
    """Closed sheet-steel leaves, sectional doors and a rolling shutter."""
    c = ('adb49f', '917454', '677e72', '9a5d48', '758186', 'd4cbbb', 'b6846d', '535e63')[i]
    m = w//2
    hinged = i % 3 == 0
    # Keep the original 19 or 8 colour draws so that other atlas tiles stay identical.
    paint = [tint(c, rng.uniform(.94, 1.05)) for _ in range(19 if hinged else 8)]
    d.rectangle((0, 0, w, h), fill=tint(c, .32))

    # Runoff from the bolts uses a separate stream from the rest of the atlas.
    patina = random.Random(177+i)

    def bolt(x, y):
        for _ in range(8):
            u = x+patina.randint(-4, 4)
            d.line((u, y, u, y+patina.randint(3, 51)), fill=(124, 59, 22, patina.randrange(22, 92)))
        d.ellipse((x-4, y-4, x+4, y+6), fill=(17, 16, 13, 160))
        d.ellipse((x-3, y-3, x+3, y+3), fill='#868478')
        d.line((x-2, y-2, x+1, y-2), fill='#e7e3cf')

    def vent(x, y):
        bevel(d, (x-49, y-7, x+49, y+30), tint(c, .75), 2)
        for row in range(y, y+27, 9):
            d.rounded_rectangle((x-43, row, x+43, row+5), 3, fill='#24231f')
            d.line((x-40, row, x+40, row), fill=tint(c, 1.36), width=2)

    if hinged:
        for leaf in (0, 1):
            a, b = leaf*m+8, (leaf+1)*m-8
            bevel(d, (a, 8, b, h-10), paint[leaf], 3)
            # Folded ribs in the sheet, with a stiffener across each leaf.
            count = {0: 9, 3: 5, 6: 7}[i]
            for j in range(count):
                x = a+7+j*(b-a-14)//count
                end = a+7+(j+1)*(b-a-14)//count
                bevel(d, (x, 19, end-3, h-22), paint[leaf*9+j], 2)
                d.line((end-6, 20, end-6, h-23), fill=(12, 10, 7, 42), width=3)
            if i == 3:
                # Welded diagonals run up from the bottom hinge.
                lower, upper = (a, b) if leaf == 0 else (b, a)
                d.line((lower, h-38, upper, 43), fill=tint(c, .49), width=18)
                d.line((lower, h-43, upper, 38), fill=tint(c, 1.17), width=14)
                d.line((lower, h-40, upper, 41), fill=tint(c, 1.02), width=11)
            for y in (39, 266, h-45):
                bevel(d, (a, y-9, b, y+9), paint[18], 2)
                for x in (a+12, b-12):
                    bolt(x, y)
            if i != 3:
                vent((a+b)//2, 74 if i == 0 else h-107)
        bevel(d, (m-12, 10, m+5, h-11), tint(c, .86), 3)
    elif i == 2:
        for j in range(24):
            y = 7+j*20
            bevel(d, (7, y, w-7, y+19), paint[j//3], 2)
            d.line((8, y+14, w-8, y+14), fill=(5, 12, 17, 55), width=4)
            if j in (2, 3):
                for x in range(27, w-38, 32):
                    d.rounded_rectangle((x, y+5, x+20, y+10), 2, fill='#222922')
    else:
        for j in range(5):
            y = 10+j*94
            bevel(d, (7, y, w-7, y+91), paint[j], 3)
            if j == 0 and i != 4:
                continue
            if i in (1, 4):
                # Pressed rectangular panels inside a recessed channel.
                pitch = 114 if i == 1 else 152
                for x in range(24, w-70, pitch):
                    end = x+pitch-9
                    bevel(d, (x, y+13, end, y+78), tint(c, .81), 2)
                    bevel(d, (x+4, y+17, end-4, y+74), paint[j], 3)
            else:
                for v in (y+31, y+62):
                    d.line((10, v, w-10, v), fill=tint(c, .61), width=2)
                    d.line((10, v+2, w-10, v+2), fill=tint(c, 1.26), width=2)
        for a, top, b, bottom in garage_panes(i, w):
            d.rounded_rectangle((a-9, top-9, b+9, bottom+9), 8, fill='#28292a', outline='#777873')
            d.rounded_rectangle((a-3, top-3, b+3, bottom+3), 4, fill='#26373d', outline='#585651')
            for y in range(top, bottom):
                d.line((a, y, b, y), fill=tint('a2bbc4', .23+.72*(y-top)/(bottom-top)))
            d.rectangle((a, bottom-10, b, bottom), fill=(20, 25, 25, 132))
            d.line((a, bottom+8, b, bottom+8), fill=tint(c, 1.19), width=2)
    # Guides, rubber foot and a cylinder below the existing projecting pull.
    for x in (7, w-18):
        bevel(d, (x, 8, x+10, h-9), tint(c, .72), 2)
    bevel(d, (7, h-18, w-7, h-6), '3f403d', 2)
    y = round(.62*h)
    if hinged:
        bevel(d, (m-10, y-8, m+10, y+26), '54514b', 2)
    else:
        d.ellipse((m-12, y-10, m+12, y+24), fill='#2c3031', outline='#777873', width=2)
    d.ellipse((m-4, y+9, m+4, y+18), fill='#cab78c' if hinged else '#afb4ae', outline='#37352d')
    d.line((m, y+12, m, y+16), fill='#393932', width=2)
    bevel(d, (m-17, y-3, m+17, y+3), 'aaa59a', 2)


def weather_garage(diffuse, glass, i):
    """Chalky enamel, vertical runoff and chipped primer near the damp sill."""
    h, w = glass.shape
    y, x = np.ogrid[:h, :w]
    edge = np.minimum(x, w-1-x)
    age = 1 if i % 3 == 0 else .62
    rng = np.random.default_rng(581+i)
    wash = noise(rng, w, 1, 9, 8) + noise(rng, w, .65, 37, 27)
    rain = noise(rng, w, 1, 99, 6) + noise(rng, w, .56, 183, 15)
    splash = np.exp((y-h)/57)
    grain = noise(rng, w, 1, 311)
    # Deepest shadow by the lintel and guide channels. Leave the panes clear.
    shade = (1-.43*np.exp(-y/38)) * (1-.35*np.exp(-edge/18))
    bloom = .046*wash + .032*rain + .026*grain - splash*(.31+.22*rain)
    # Keep the fine grain neutral and quantize its contribution in sRGB.
    # Independent channel noise would dominate the PNG at this scale.
    change = (shade*(1+age*bloom)-1)*diffuse.mean(axis=2)
    diffuse += np.where(glass, 0, np.rint(change/3)*3)[..., None]
    # Let a broken line of oxidized metal show through the older doors.
    rust = wash*.42 + rain*.45 + grain*.68 + 2.6*splash + .8*np.exp(-edge/23)
    enamel = (edge > 6) & (y < h-18) & ~glass
    chips = np.where(enamel, np.clip(rust-2.12, 0, 1)*age, 0)
    diffuse += (np.array([117, 70, 43])-diffuse)*chips[..., None]


def noise(rng, size, amplitude, nx, ny=None):
    """Periodic, band-limited variation. Adjacent walls use metre-scaled UVs."""
    ny = nx if ny is None else ny
    a = rng.standard_normal((ny, nx))
    x, y = np.arange(size)*nx/size, np.arange(size)*ny/size
    i, j = x.astype(int), y.astype(int)
    row = a[:, i] * (1-(x-i)) + a[:, (i+1) % nx] * (x-i)
    return amplitude * (row[j].T * (1-(y-j)) + row[(j+1) % ny].T * (y-j)).T


def room_corner(w, h, i):
    """Quiet sill details behind the clear sash. Keep the house RNG independent."""
    from PIL import Image, ImageDraw, ImageFilter

    rng = random.Random(5630+i)
    art = Image.new('RGB', (w, h), '#13161a')
    pen = ImageDraw.Draw(art)
    # A corner catches light on a short return wall and bookcase.
    edge = (47, 74, 51, 65)[(i-16)//4]
    pen.polygon(((0, 0), (edge, 62), (edge, h), (0, h)), fill='#6e5945')
    pen.rectangle((edge, 62, w, h), fill='#43372c')
    pen.rectangle((edge, 268, w, h), fill='#251e1a')
    for shelf in (353, 438):
        x = edge-13
        for _ in range(rng.randint(3, 7)):
            b = x+rng.randint(5, 15)
            top = shelf-rng.randint(33, 65)
            spine = rng.choice(('93634d', '7b8977', 'c5b18a', '485455', '6e463d'))
            pen.rectangle((x, top, b, shelf), fill=rgb(spine))
            pen.line((x, top+8, b, top+8), fill=tint(spine, 1.24), width=2)
            x = b+2
        pen.rectangle((0, shelf, w, shelf+5), fill='#916e51')
        pen.rectangle((0, shelf+6, w, shelf+13), fill='#181718')
    if i == 27:
        # Brass table lamp with an unprinted pleated shade.
        cx, y = 174, 280
        pen.ellipse((cx-22, 345, cx+22, 353), fill='#ad8960')
        pen.line((cx, y, cx, 350), fill='#b69964', width=4)
        for t in range(-32, 33):
            level = .87+.09*math.cos(t*1.1)-.18*(t/32)**2
            pen.line((cx+t*.61, y-29, cx+t, y+20), fill=tint('ffe0a2', level), width=2)
        pen.line((cx-32, y+20, cx+32, y+20), fill='#ffeec0', width=3)
    elif i != 19:
        plant(pen, rng, 164, 337, 33)
    plant(pen, rng, 61 if i in (19, 31) else 175, h-42, 28)
    if i in (23, 27):
        art = art.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return np.asarray(art.filter(ImageFilter.GaussianBlur(1.45)), dtype=float)


def dress_window(room, glass, i, rng):
    """Mix the reflected garden with one of four interiors per sash family."""
    h, w = glass.shape
    y, x = np.ogrid[:h, :w]
    u, v = x/w, y/h
    family, style = divmod(i-16, 4)
    if style == 2:
        # Blinds lift independently on each leaf. Retain the weighted bottom
        # rail, ladder tapes and the gap under each slat against the darker room.
        left, right = ((390, 166), (234, 431), (137, 303), (450, 377))[family]
        hem = np.where(x < w/2, left, right)
        slat = (hem-y+.85*np.sin(u*math.tau)) % 14
        light = 133+2.9*slat-75*(slat < 2)+31*(slat > 12)
        light = np.where(y < hem, light, np.where(y < hem+6, 179, 78))
        tape = abs(abs(x-w/2)-58)
        light *= np.where(tape < 2, .79, np.where(tape < 3, 1.1, 1))
        color = ((1, .91, .75), (.79, .88, .91), (.76, .83, .73), (1, .94, .84))[family]
        room += np.where(y < hem+9, light, 0)[..., None]*color
    elif style == 3:
        # Keep the glimpse of the room faint, especially on repeated floors.
        # The existing per-window tint controls whether it lights up at dusk.
        room += room_corner(w, h, i) * ((.51 if i == 19 else .73)-.14*v)[..., None]
    else:
        # A pair of gathered side curtains or a drawn sheer with an uneven hem.
        if style == 0:
            left, right = ((.39, .25), (.19, .47), (.39, .38), (.27, .32))[family]
            cloth = ((1, .76, .54), (.73, .85, .79), (1, .88, .77), (.65, .76, .84))[family]
            gather = 1-.29*np.exp(-((v-.64)/.24)**2)
        else:
            left, right = ((.51, .49), (.39, .55), (.56, .41), (.47, .54))[family]
            cloth = ((1, .94, .81), (.82, .91, .92), (1, .83, .70), (.95, .89, .78))[family]
            gather = 1-.034*np.sin(v*2.7)**2
        for side, reach in ((u, left), (1-u, right)):
            t = side/gather
            phase = t*rng.uniform(60, 89)+1.2*np.sin(t*23+v*2)+rng.uniform(0, 6)
            fold = 140+47*np.sin(phase)+13*np.sin(2*phase-.6)
            hem = y-2*np.cos(phase)
            border = np.where((abs(hem-447) < 3) | (abs(hem-435) < 1.5), .70, 1)
            light = (.7+.3*np.sin(v*3.1))*border
            opacity = np.clip(140*(reach-t), 0, 1)*(hem < 467)
            room += (fold*light*opacity)[..., None]*cloth
    # A thin bead catches light below and right. The opposite edges shade
    # the inner sash. The 15 px matte border keeps both offsets inside the tile.
    inset = np.roll(glass, (10, 5), axis=(0, 1))
    bead = ~np.roll(glass, (-5, -3), axis=(0, 1))
    room *= np.where(inset, 1., .42)[..., None]
    room += bead[..., None]*[38, 35, 29]


def residential_glass(diffuse, glass, kind, i):
    """Dress the four window variants per house. Keep the original room layer
    faintly visible and the exact sash mask for reflections and evening light."""
    from PIL import Image, ImageFilter

    h, w = glass.shape
    v = np.arange(h)[:, None]/h
    rng = np.random.default_rng(9123+i)
    door = kind == 'door'
    # A soft irregular tree line blends with the existing roofline and
    # the shader's street reflection. Vary light across individual leaves.
    branch = noise(rng, h, 1, 6) + noise(rng, h, .69, 17) + noise(rng, h, .52, 54)
    leaves = branch[:, :w] + noise(rng, h, .56, 152)[:, :w]
    sky = np.clip(.46 + .77*leaves + (.53-v)*5, 0, 1)
    sky = np.asarray(Image.fromarray((sky*255).astype('uint8')).filter(
        ImageFilter.GaussianBlur(1.35)), dtype=float) / 255
    sky_light = (1-v)*sky
    reflection = sky_light[..., None]*[66, 85, 102] + (1-sky[..., None])*[16, 22, 15]
    room = diffuse * (.15 if door else .06) + reflection
    if not door:
        dress_window(room, glass, i, rng)
    # The glazing bead casts a narrow shadow into the recess. A wider blur
    # shades the reveals and mullions at walking distance.
    mask = Image.fromarray(glass.astype('uint8')*255)
    for radius, depth in ((1, .86), (7, .69)):
        light = np.asarray(mask.filter(ImageFilter.BoxBlur(radius)), dtype=float)/255
        room *= (1-depth*(1-light))[..., None]
    diffuse[glass] = room[glass]


def finish_bay(pane, kind, i):
    """Encode recessed glazing in alpha. Matte frames stay fully opaque in the shader."""
    w, h = pane.size
    y, x = np.ogrid[:h, :w]
    dx, dy = np.minimum(x, w-1-x), np.minimum(y, h-1-y)
    glass = np.zeros((h, w), dtype=bool)
    if kind == 'window':
        glass = (dx > 14) & (dy > 14) & (abs(x-w/2) > 8)
        if i < 20:
            glass &= abs(y-h*.29) > 9
            if i % 4 == 0:
                glass &= (abs(y-h*.535) > 4) & (abs(y-h*.77) > 4)
        elif i % 2:
            glass &= (abs(y-h*.39) > 5) | (x < w/2)
    elif kind == 'office':
        glass = (dx > 10) & (dy > 10) & (abs(x-w/3) > 5) & (abs(x-w*2/3) > 5)
        if (i+32) % 3 == 0:
            glass &= (y < h*.77-1) | (y > h*.77+11)
    elif kind == 'door':
        glass = (dx > 20) & (dy > 20) & ((y < 68) | (y > 86))
        if i < 8:
            glass &= (y < h/2) & ((y < 68) | (abs(x-w/2) > 10))
            if i % 3 == 1:
                for bar in (38, 64, 90, 151, 177, 203):
                    glass &= (y < 85) | (abs(x-bar) > 3)
        else:
            glass &= y < h-55
        lever = w//2-24 if i < 8 else w-28
        glass &= (y < 224) | (y > 299) | (abs(x-lever) > 7)
        glass &= (x > 81) | (y > 53)
    elif kind == 'shop':
        glass = (dx > 15) & (y > 15) & (y < h-91) & ((y < 57) | (y > 73))
        if i % 2:
            glass &= abs(x-w/2) > 8
    # Local occlusion is baked in sRGB. Save the view-dependent highlights for the shader.
    rgba = np.empty((h, w, 4), dtype=np.uint8)
    diffuse = np.asarray(pane, dtype=np.float32)
    if (kind == 'window' and i >= 16) or (kind == 'door' and i < 8):
        residential_glass(diffuse, glass, kind, i)
    if kind in ('window', 'door', 'office', 'shop'):
        cavity = (1-.34*np.exp(-y/47)) * (1-.22*np.exp(-dx/18)) * (1-.16*np.exp(-dy/12))
        diffuse *= cavity[:, :, None]
        cool = (1-y/h) * (17 if kind in ('window', 'office') else 7)
        diffuse += (glass*cool)[:, :, None]*np.array([.50, .79, 1.0])
    if (kind == 'door' and i < 8) or (kind == 'accent' and i < 4):
        # Vertical grain in painted timber and deeper shade at the reveal.
        wood = np.random.default_rng(357+i)
        grain = noise(wood, h, .038, 113, 6) + noise(wood, h, .026, 37, 3)
        wear = 1 + np.where(glass, 0, grain[:, :w]) - .36*np.exp(-dx/15) - .25*np.exp(-dy/22)
        diffuse *= wear[..., None]
    elif kind == 'garage':
        for a, top, b, bottom in garage_panes(i, w):
            glass[top:bottom+1, a:b+1] = True
        weather_garage(diffuse, glass, i)
    rgba[:, :, :3] = diffuse.clip(0, 255)
    rgba[:, :, 3] = np.where(glass, 38, 255)
    return rgba


def textures(output):
    from PIL import Image, ImageDraw

    rng = random.Random(1903)
    grid = np.random.default_rng(1903)
    atlas = Image.new('RGBA', (SIZE, SIZE))
    cursor = 0
    for kind, (start, width, height, count) in TILES.items():
        if start != cursor or SIZE % width or (count*width) % SIZE:
            raise ValueError(f'Incomplete or overlapping atlas rows at {kind}')
        cursor += height*(count*width // SIZE)
        for i in range(count):
            x, y, w, h = tile_box(kind, i)
            w, h = w-2*PAD, h-2*PAD
            # Wide displays use two unique paintings per business. Work square for
            # small details, then filter into the 2:1 atlas footprint.
            packed_h = h
            if kind == 'shop':
                h = w
            pane = Image.new('RGB', (w, h))
            pen = ImageDraw.Draw(pane, 'RGBA')
            if kind in ('window', 'office'):
                draw_window(pen, i+(32 if kind == 'office' else 0), w, h, rng)
            elif kind == 'accent':
                draw_accent(pen, i, w, h)
            elif kind == 'sign':
                draw_sign(pen, i, w, h)
            else:
                painters = {'garage': draw_garage, 'door': draw_door, 'shop': draw_shop}
                painters[kind](pen, i, w, h, rng)
            # Extend edge texels through the margin. A black border would show
            # around distant shop lettering after mipmap generation.
            finished = finish_bay(pane, kind, i)
            if packed_h != h:
                # Filter colour separately to keep the two material codes exact.
                packed = Image.fromarray(finished[:, :, :3]).resize((w, packed_h), Image.Resampling.LANCZOS)
                mask = Image.fromarray(finished[:, :, 3]).resize((w, packed_h), Image.Resampling.NEAREST)
                packed.putalpha(mask)
                finished = np.asarray(packed)
            pixels = np.pad(finished, ((PAD, PAD), (PAD, PAD), (0, 0)), mode='edge')
            assert pixels.shape == (height, width, 4)
            atlas.paste(Image.fromarray(pixels), (x, y))
    if cursor != SIZE:
        raise ValueError('Incomplete façade atlas')
    atlas.save(output/'FacadeBays.png', compress_level=8)
    # Four metres of lime render. Fine grain, coarser drying patches, vertical
    # runoff and small pits. Using periodic fields avoids seams at corners.
    size = 1024
    wash = noise(grid, size, 1, 13, 8) + noise(grid, size, .51, 57, 44)
    run = noise(grid, size, 1, 82, 5) + noise(grid, size, .73, 191, 11)
    grain = noise(grid, size, 1, size)
    lime = (237 + wash*5 + run*4 + grain*6 + noise(grid, size, 5.6, 297)
            - 17*np.maximum(0, wash+run*.62-.96)**1.32
            - 32*np.maximum(0, grain+wash*.66-1.95))
    # Worn limewash. Diffuse stains under fine chalky peaks and tiny pocks.
    # Use separate periodic fields to keep both the four-metre seam and the
    # downstream roof seed unchanged.
    chalk = np.random.default_rng(907)
    relief = noise(chalk, size, 1, 127) + noise(chalk, size, .67, 411)
    aggregate = np.roll(relief, 1, axis=0) - relief
    stains = noise(chalk, size, 1, 21, 15) + .53*relief
    lime += (10*aggregate - 11*np.maximum(0, stains+.28*run-.51)
             - 23*np.maximum(0, grain*.58+relief-1.26))
    Image.fromarray(lime.clip(98, 255).astype('uint8')).convert('RGB').save(output/'FacadeLime.png')
    # A field of interlocking clay pantiles. Twelve courses every 3.6 m.
    size = 1024
    v, u = np.indices((size, size))/size
    x, y = (u*16) % 1, (v*12) % 1
    tile = (211 + 35*np.cos((x-.28)*math.tau) - 16*np.sin(x*math.tau*2)
            + 22*y - 90*np.exp(-y*10) - 55*(y < .035)
            + grid.normal(0, 14, (12, 16))[(v*12).astype(int), (u*16).astype(int)]
            + noise(grid, size, 8, size) + noise(grid, size, 5, 60)
            - np.maximum(0, noise(grid, size, 18, 11)+noise(grid, size, 9, 102)))
    Image.fromarray(tile.clip(33, 255).astype('uint8')).convert('RGB').save(
        output/'RoofTile.jpg', quality=89)


# Mesh primitives -----------------------------------------------------------

LIME = 'FacadeLime'
PANE = 'FacadeBays'
TILE = 'RoofTile'
WHITE = (255, 255, 255)
UNIT = uv_box(0, 0, 1, 1)
# The six cases share one glass sheet batch, one for the original Prague
# prints, and one for fixtures lit inside the cases, all in the start zone.
DISPLAY_MATERIALS = {
    'ShopGlass': ('', 'glass', .81),
    'Prints': ('Architecture/Prints', 'unlit', .13),
    'Showcase': ('', 'unlit', .13),
}


class Batch:
    """One indexed material batch per neighbourhood, not one object per window."""

    def __init__(self):
        self.points = []
        self.colors = []
        self.uv = []
        self.indices = []

    def face(self, points, color, uv=UNIT, bottom=None, *, corners=None):
        n = len(self.points)
        count = len(points)
        self.points.extend(points)
        self.uv.extend(uv[:count])
        rgba = (*rgb(color), 255)
        if corners is not None:
            self.colors.extend((*rgb(c), 255) for c in corners)
        elif bottom is not None:
            base = (*rgb(bottom), 255)
            self.colors.extend((base, rgba, rgba, base))
        else:
            self.colors.extend([rgba] * count)
        self.indices.append((n, n+1, n+2))
        if count == 4:
            self.indices.append((n, n+2, n+3))

    def export(self, zone, material):
        pts = np.asarray(self.points, dtype=np.float32)
        ids = np.asarray(self.indices, dtype=np.uint32)
        a, b, c = np.moveaxis(pts[ids], 1, 0)
        normal = np.cross(b-a, c-a)
        area = np.linalg.norm(normal, axis=1)
        # Intersecting arbitrary roofs with millimetre-rounded outlines can
        # produce hairline slivers. Drop only faces that collapse in float32.
        keep = area > 1e-7
        ids = ids[keep]
        normal = normal[keep] / area[keep, None]
        used, order = np.unique(ids, return_inverse=True)
        normals = np.empty_like(pts)
        for corner in ids.T:
            normals[corner] = normal
        if np.min(np.sum(normals[ids]*normal[:, None, :], axis=2)) <= .999:
            raise ValueError(f'Nonplanar or inverted face in {zone} {material}')
        texture, mode, smoothness = DISPLAY_MATERIALS.get(
            material, (f'Smichov/{material}', 'solid', .38 if material == PANE else .13))
        colors = np.asarray(self.colors, dtype=np.uint8)[used]
        if mode == 'glass':
            colors[:, 3] = 61
        return dict(name=f'Smíchov {zone[0]} {zone[1]} {material}', part='static',
                    texture=texture, mode=mode, smoothness=smoothness,
                    metallic=.045 if material == PANE else 0,
                    positions=pts[used], normals=normals[used],
                    colors=colors,
                    uvs=np.asarray(self.uv, dtype=np.float32)[used], indices=order.ravel())


class Wall:
    """Local U follows a CCW ring, local depth points outwards. Up × U = out."""

    def __init__(self, a, b, batches):
        self.x, self.z = a
        self.length = math.dist(a, b)
        self.tx = (b[0]-a[0])/self.length
        self.tz = (b[1]-a[1])/self.length
        self.batches = batches
        self.lime = batches[LIME]
        self.openings = []

    def at(self, u, y, d=0):
        return self.x+u*self.tx+d*self.tz, y, self.z+u*self.tz-d*self.tx

    def xz(self, u, d=0):
        return self.x+u*self.tx+d*self.tz, self.z+u*self.tz-d*self.tx

    def panel(self, left, right, low, high, depth, color, bay=None, bottom=None):
        points = (self.at(left, low, depth), self.at(left, high, depth),
                  self.at(right, high, depth), self.at(right, low, depth))
        if bay:
            self.batches[PANE].face(points, color, tile_uv(*bay), bottom)
        else:
            uv = uv_box(left/4, low/4, right/4, high/4)
            self.lime.face(points, color, uv, bottom)

    def band(self, low, high, depth, color, bottom=None, *, end=None):
        """Clip plaster bands at the closed rectangular cases in left-to-right order."""
        end = self.length if end is None else end
        if not self.openings:
            self.panel(0, end, low, high, depth, color, bottom=bottom)
            return
        x = 0
        def tone(y):
            t = (y-low)/(high-low)
            return tuple(round(a*(1-t)+b*t) for a, b in zip(rgb(bottom or color), rgb(color)))
        for left, right, sill, head in self.openings:
            if sill >= high or head <= low:
                continue
            self.panel(x, left, low, high, depth, color, bottom=bottom)
            if low < sill:
                self.panel(left, right, low, sill, depth, tone(sill), bottom=bottom)
            if high > head:
                self.panel(left, right, head, high, depth, color, bottom=tone(head))
            x = right
        self.panel(x, end, low, high, depth, color, bottom=bottom)

    def ledge(self, left, right, low, high, depth, color, *, inset=0, back=False, close=True, adjoining=None):
        """Stonework and other rectangular relief. The wall closes the rear."""
        a, b = self.at(left, low, depth), self.at(right, low, depth)
        c, d = self.at(right, high, depth), self.at(left, high, depth)
        e, f = self.at(left, low, inset), self.at(right, low, inset)
        g, h = self.at(right, high, inset), self.at(left, high, inset)
        if adjoining is not None:
            # At the non-square corner on Štefánikova, snap the block's
            # inner edge to the front ledge instead of leaving a slit.
            e = adjoining.at(adjoining.length, low, depth)
            h = adjoining.at(adjoining.length, high, depth)
        self.lime.face((a, d, c, b), color, uv_box(left/4, low/4, right/4, high/4))
        self.lime.face((h, g, c, d), color)
        self.lime.face((a, b, f, e), tint(color, .79))
        if close:
            self.lime.face((e, h, d, a), color)
            self.lime.face((b, c, g, f), color)
        if back:
            self.lime.face((f, g, h, e), color)

@lru_cache(None)
def model_heights(path=MODEL_HEIGHTS):
    """Measured roof tops, and optionally eaves, keyed by footprint id: (top, eave or None).

    Each value replaces the height above the median ground after the tile height has
    chosen the style, the colours, the pad and the ground storey. See retop().
    An absent file imports nothing.
    """
    if not path.is_file():
        return {}
    lines = [line for line in path.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
    rows = list(csv.DictReader(lines))
    if not rows or list(rows[0]) != ['id', 'height_m', 'eave_m', 'source']:
        raise ValueError(f'Unexpected columns in {path.name}')
    table = {}
    for row in rows:
        value = float(row['height_m'])
        eave = float(row['eave_m']) if row['eave_m'] else None
        if row['id'] in table or not 2 <= value <= 60 or (eave is not None and not 2 <= eave <= value):
            raise ValueError(f'Duplicate or implausible model height for {row["id"]}')
        table[row['id']] = value, eave
    return table


@lru_cache(None)
def model_roofs(path=MODEL_ROOFS):
    """Roof shapes read from aerial photos, keyed by footprint id: 'gable', 'hip' or 'flat'.

    A shape here replaces a mapped roof:shape hint and the random hip-or-gable pick. A
    surveyed roof_shape in facades.json still wins. The random draw is kept, so every
    later draw stays the same. An absent file sets nothing.
    """
    if not path.is_file():
        return {}
    lines = [line for line in path.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
    rows = list(csv.DictReader(lines))
    if not rows or list(rows[0]) != ['id', 'roof_shape', 'source']:
        raise ValueError(f'Unexpected columns in {path.name}')
    table = {}
    for row in rows:
        if row['id'] in table or row['roof_shape'] not in ('gable', 'hip', 'flat') or not row['source'].strip():
            raise ValueError(f'Duplicate or invalid roof shape for {row["id"]}')
        table[row['id']] = row['roof_shape']
    return table

def source(name):
    for record in json.loads((DATA / f'{name}.json').read_text(encoding='utf-8')):
        outer = np.reshape(record['outline'], (-1, 2))
        holes = [np.reshape(r, (-1, 2)) for r in record['holes']]
        shape = orient_polygons(Polygon(outer, holes))
        if not shape.is_valid or shape.area < 1:
            raise ValueError(f'Bad source footprint {record["id"]}')
        yield record, shape


def edges(polygon):
    for ring in [polygon.exterior, *polygon.interiors]:
        points = ring.coords[:]
        yield from zip(points, points[1:])


def roof_frame(polygon):
    """Oriented local frame, U along the ridge and V across the short axis."""
    obb = polygon.minimum_rotated_rectangle
    corners = list(edges(obb))
    a, b = max(corners, key=lambda edge: math.dist(*edge))
    half_u = math.dist(a, b)*.5
    half_v = obb.area/(4*half_u)
    ux, uz = (b[0]-a[0])/(half_u*2), (b[1]-a[1])/(half_u*2)
    cx, cz = obb.centroid.coords[0]

    def local(x, z):
        return (x-cx)*ux + (z-cz)*uz, (z-cz)*ux - (x-cx)*uz

    def world(u, v):
        return cx + u*ux - v*uz, cz + u*uz + v*ux

    return half_u, half_v, local, world


def hip_caps(batches, polygon, frame, hip, height, finish):
    """Fold the clay cap over the join between adjacent pitches."""
    a, b, local, world = frame
    inside = polygon.buffer(-.14)
    for end in (-1, 1):
        for side in (-1, 1):
            line = LineString([world(end*(a-hip), 0), world(end*a, side*b)])
            for section in get_parts(inside.intersection(line)):
                if not isinstance(section, LineString) or section.length < .6:
                    continue
                ridge = Wall(section.coords[0], section.coords[-1], batches)

                # Sample the cross-section midway down the seam. At
                # the apex an offset can fall on a different roof plane.
                mid = ridge.length*.5
                crown = height(*local(*ridge.xz(mid)))

                def edge(offset, lift):
                    delta = height(*local(*ridge.xz(mid, offset)))-crown+lift
                    return [ridge.at(u, height(*local(*ridge.xz(u)))+delta, offset)
                            for u in (0, ridge.length)]

                left, right = edge(-.12, -.02), edge(.12, -.02)
                cap = edge(0, .092)
                ridge.lime.face((*left, *cap[::-1]), tint(finish, .86))
                ridge.lime.face((*cap, *right[::-1]), tint(finish, .91))


def attic_openings(batches, polygon, frame, hip, eaves, rise, mansard, levels, stack):
    """Place zinc dormers and upper rooflights within a single clipped slope."""
    a, b, _, world = frame
    planes = [(Wall(world(-s*a, -s*b), world(s*a, -s*b), batches), b, hip)
              for s in (-1, 1)]
    if hip:
        planes.extend((Wall(world(s*a, -s*b), world(s*a, s*b), batches), hip, b)
                      for s in (-1, 1))
    zinc, rim, trim = '465255', '889190', 'ded4bd'
    dormer_count = light_count = 0
    for face, span, taper in planes:
        # Width narrows towards the ridge. Leave the entire casing on
        # one plane, away from returns, the chimney and hip seams.
        def positions(front, back, half_width, spacing):
            middle = face.length*.5
            room = middle - taper*back/span
            count = max(1, round(2*room/spacing))
            for i in range(count):
                u = middle + room*((i+.5)*2/count-1)
                if abs(u-middle)+half_width > room:
                    continue
                patch = Polygon([face.xz(u+du, -d) for du, d in
                                 ((-half_width, front), (half_width, front),
                                  (half_width, back), (-half_width, back))])
                if polygon.contains(patch) and (stack is None or patch.distance(stack) > .65):
                    yield u

        # The lower mansard plane is steeper than a straight hip.
        slope = rise/span * (3.4 if mansard else 1)
        front = .52/slope
        back = 2.16/slope
        head = eaves+1.97
        for x in positions(front-.115, back, .96, 4.55):
            face.ledge(x-.78, x+.78, eaves, head, -front, zinc, inset=-back)
            face.ledge(x-.88, x+.88, head, head+.095, .11-front, rim, inset=-back)
            face.panel(x-.72, x+.72, eaves+.58, head-.04, .012-front, trim)
            face.panel(x-.61, x+.61, eaves+.7, head-.15, .023-front,
                       WHITE, ('window', 8+dormer_count % 4))
            face.ledge(x-.76, x+.76, eaves+.61, eaves+.68, .10-front, rim, inset=-front)
            dormer_count += 1
        if levels != 2:
            continue
        for x in positions(.60*span, .81*span, .7, 5.4):
            def pane(half, margin, height, color, tile=None):
                low, high = .60*span+margin, .81*span-margin
                points = [face.at(x+du, eaves+d*slope+height, -d)
                          for du, d in ((-half, low), (-half, high), (half, high), (half, low))]
                if tile is not None:
                    batches[PANE].face(points, color, tile_uv('window', tile))
                else:
                    batches[LIME].face(points, color)
            pane(.61, 0, .025, zinc)
            pane(.53, .058, .042, rim)
            pane(.49, .10, .063, 'dce3ea', 24+light_count % 4)
            light_count += 1
    return dormer_count, light_count


def roof(batches, polygon, eaves, rise, shape, plaster, finish, chimney, attic=None,
         *, gable_overlap=0):
    """Clip each pitched plane against the actual footprint including courtyards."""
    frame = roof_frame(polygon)
    a, b, local, world = frame
    # The pyramid has a single apex. The mansard changes pitch at
    # 20% of the run, 68% of the way up from the gutter.
    mansard = shape == 'mansard'
    hip = min(b*.82, a*.72) if shape in ('hip', 'mansard') else 0
    if shape == 'pyramidal':
        hip = a

    def height(u, v):
        if not rise:
            return eaves
        factor = min(1-abs(v)/b, (a-abs(u))/hip if hip else 1)
        if mansard:
            factor = min(3.4*factor, .6+.4*factor)
        return eaves + rise*max(0, factor)

    material = batches[TILE if rise else LIME]
    if rise:
        # Extend the outer line a centimetre to contain the footprint even on
        # oblique walls. Each trapezoid meets the next exactly at the ridge.
        side = b+.01
        reach = a+.01*hip/b if hip else a+.01
        ridge = a-hip
        planes = []
        for sign in (-1, 1):
            planes.append([(-reach, sign*side), (reach, sign*side),
                           (ridge, 0), (-ridge, 0)])
            if hip:
                planes.append([(sign*reach, -side), (sign*reach, side), (sign*ridge, 0)])
        sections = [piece for plane in planes
                    for piece in get_parts(polygon.intersection(Polygon([world(*v) for v in plane])))
                    if isinstance(piece, Polygon) and piece.area > 1e-6]
        if mansard:
            # Split all four planes along the same break line before
            # triangulating. No triangle spans two roof pitches.
            inner = Polygon([world(s*(a-.2*hip), t*.8*b)
                             for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            sections = [piece for section in sections
                        for half in (section.intersection(inner), section.difference(inner))
                        for piece in get_parts(half)
                        if isinstance(piece, Polygon) and piece.area > 1e-6]
    else:
        sections = [polygon]
    if not math.isclose(sum(s.area for s in sections), polygon.area, abs_tol=.001):
        raise ValueError('Roof coverage differs from its footprint')
    for section in sections:
        # Keep identical tile orientation on both triangles of a roof plane,
        # including vertices shared with the ridge and the hipped end.
        center = local(*section.representative_point().coords[0])
        end_cap = hip and (a-abs(center[0]))/hip < 1-abs(center[1])/b
        # A clockwise triangle on a north-up map is upward in numeric XYZ.
        triangles = constrained_delaunay_triangles(section)
        if not math.isclose(sum(t.area for t in triangles.geoms), section.area, abs_tol=.001):
            raise ValueError('Triangulation changed roof area')
        for triangle in triangles.geoms:
            points = []
            uvs = []
            ring = orient_polygons(triangle, exterior_cw=True).exterior.coords
            for x, z in ring[:3]:
                u, v = local(x, z)
                y = height(u, v)
                points.append((x, y, z))
                if end_cap:
                    u, v = v, u
                if mansard:
                    # Follow the tile course across the change in pitch.
                    span = hip if end_cap else b
                    run = (a if end_cap else b)-abs(v)
                    v = (math.hypot(1, 3.4*rise/span)*min(run, .2*span)
                         + math.hypot(1, .4*rise/span)*max(0, run-.2*span))
                elif rise:
                    v = -abs(v)
                uvs.append((u/3.6, v/3.6))
            material.face(points, finish, uvs)
        if rise:
            boundary = polygon.boundary
            for start, end in edges(orient_polygons(section)):
                # Close the gable and any concave returns above the eaves.
                midpoint = Point(*(sum(pair)*.5 for pair in zip(start, end)))
                if boundary.distance(midpoint) > 1e-5:
                    continue
                ya, yb = height(*local(*start)), height(*local(*end))
                if max(ya, yb)-eaves < 1e-5:
                    continue
                wall = Wall(start, end, batches)
                pts = [wall.at(0, eaves)]
                if ya-eaves > 1e-5:
                    pts.append(wall.at(0, ya))
                if yb-eaves > 1e-5:
                    pts.append(wall.at(wall.length, yb))
                pts.append(wall.at(wall.length, eaves))
                batches[LIME].face(pts, plaster)
                if gable_overlap:
                    # Back the butt joint without leaving coplanar plaster.
                    # Independently mapped walls can differ by a few mm.
                    wall.panel(0, wall.length, eaves - gable_overlap, eaves + gable_overlap / 2,
                               -gable_overlap / 2, plaster)
    if rise and (shape == 'pyramidal' or (shape == 'hip' and attic)):
        hip_caps(batches, polygon, frame, hip, height, finish)
    if chimney and hip < a:
        centerline = LineString((world(hip-a, 0), world(a-hip, 0)))
        for segment in get_parts(polygon.intersection(centerline)):
            if not isinstance(segment, LineString) or segment.length < .7:
                continue
            ridge = Wall(segment.coords[0], segment.coords[-1], batches)
            ridge.ledge(0, ridge.length, eaves+rise-.09, eaves+rise+.09,
                        .1, tint(finish, .85), inset=-.1, back=True)
    flue = None
    if chimney:
        center = polygon.buffer(-.85)
        if not center.is_empty:
            flue = center.representative_point()
            u, v = local(*flue.coords[0])
            stack = Wall(world(u-.32, v), world(u+.32, v), batches)
            top = height(u, v)+1.08
            stack.ledge(0, .64, eaves-.1, top, .26, 'b88a6e', inset=-.26, back=True)
            stack.ledge(-.07, .71, top, top+.12, .33, '6c6358', inset=-.33, back=True)
            for x in (.12, .41):
                stack.ledge(x, x+.16, top+.12, top+.38, .1, '995f45', inset=-.1, back=True)

    if rise > 2.2 and (attic or (mansard and attic is None)):
        return attic_openings(batches, polygon, frame, hip, eaves, rise, mansard, attic, flue)
    return 0, 0


def dormers(face, polygon, eaves, rise, trim, steel):
    """Small zinc-roofed dormers, limited to a clear patch of a pitched plane."""
    a, span, local, _ = roof_frame(polygon)
    if span < 3.65:
        return 0
    front = .86
    u0, v0 = local(*face.xz(0))
    u1, v1 = local(*face.xz(face.length))
    if abs(v0-v1) > face.length*.025 or abs(v0) < span-.4:
        return 0
    count = max(1, round(face.length/5.15))
    fitted = 0
    for i in range(count):
        middle = (i+.5)*face.length/count
        x, z = face.xz(middle, -front)
        u, v = local(x, z)
        if abs(u) > a-min(a*.72, span*.82)-.78:
            continue
        clearance = Polygon([face.xz(middle+dx, -offset)
                             for dx, offset in ((-.78, .65), (.78, .65), (.78, 3.16), (-.78, 3.16))])
        if not polygon.contains(clearance):
            continue
        base = eaves+rise*(1-abs(v)/span)
        head = base+1.3
        face.ledge(middle-.68, middle+.68, eaves, head, -front, trim, inset=-2.88, back=True)
        face.ledge(middle-.76, middle+.76, head, head+.1, -.73, steel, inset=-2.96, back=True)
        face.panel(middle-.52, middle+.52, base+.16, head-.12, -.829,
                   WHITE, ('window', 8+i % 4))
        face.ledge(middle-.57, middle+.57, base+.08, base+.16, -.73, steel, inset=-front)
        fitted += 1
    return fitted


def shade_line(face, left, right, top, fall, wall, depth=.008, strength=.58):
    """A short diffuse occlusion gradient in the same UV space as the plaster."""
    face.panel(left, right, top-fall, top, depth, tint(wall, strength), bottom=wall)


def blade_sign(face, x, high, style):
    # A hanging enamel panel on two short iron links with a double-sided motif.
    motif = {0: 11, 1: 13, 2: 12, 4: 15, 9: 10, 12: 14}.get(style)
    w, h = (.61, .61) if motif else (.94, .32)
    drop = .145
    a, b = face.xz(x, .21), face.xz(x, .21+w)
    blade = Wall(a, b, face.batches)
    face.ledge(x-.03, x+.03, high-.055, high+.012, .32+w, '31302b')
    for d in (.31, .11+w):
        face.ledge(x-.014, x+.014, high-drop-.032, high-.042,
                   d+.031, '393936', inset=d, back=True)
    blade.ledge(0, w, high-h-drop, high-drop, .042, '846239', inset=-.042, back=True)
    for panel in (blade, Wall(b, a, face.batches)):
        panel.panel(.021, w-.021, high-h-drop+.018, high-drop-.018, .047, WHITE,
                    ('accent', motif) if motif else ('sign', style))


def canopy(face, left, right, bar, color, shallow):
    """Pleated canvas, hem and two folding brackets, clear of the footway."""
    width = right-left
    reach, drop = (.86, .135) if shallow else (1.23, .246)
    count = 2*round(width/.44)+1
    for stripe in range(count):
        x1, x2 = left+stripe*width/count, left+(stripe+1)*width/count
        fabric = color if stripe % 2 == 0 else 'e4d6b6'
        a, b = face.at(x1, bar-drop, reach), face.at(x2, bar-drop, reach)
        c, d = face.at(x2, bar, .12), face.at(x1, bar, .12)
        face.lime.face((a, d, c, b), fabric)
        face.lime.face((b, c, d, a), tint(fabric, .72))
        face.panel(x1, x2, bar-drop-.118, bar-drop, reach, tint(fabric, .88),
                   bottom=tint(fabric, .73))
    face.ledge(left, right, bar-drop-.042, bar-drop-.009, reach-.01, '6b6251',
               inset=reach-.055, back=True)
    for x in (left+.07, right-.07):
        side = Wall(face.xz(x, .12), face.xz(x, reach-.05), face.batches)
        side.ledge(0, side.length, bar-drop-.046, bar-drop-.016, .022, '6e6b63',
                   inset=-.022, back=True)


class Showcase:
    """Illustrative closed cases. Local x starts at the middle of the window, y at the sill."""

    def __init__(self, face, index):
        self.face, self.index = face, index
        self.lit = face.batches['Showcase']
        self.photo = face.batches['Prints']

    def build(self, left, right, ground, head, cornice, door, color):
        face = self.face
        # Clear the corner pilaster at the first camera window.
        a = max(.46, left+door+.13)
        b = right-.13
        sill, top = ground+.18*(head-ground), head-.08
        face.openings.append((a, b, sill, top))
        self.x, self.y = (a+b)*.5, sill
        self.w, self.h = w, h = (b-a)*.5, top-sill
        # Keep the entrance and its hardware in the old plane. Return the
        # painted surround to a separate pane just inside the brass beading.
        paint = tint(color, .75)
        face.panel(left, a, ground-.16, cornice, .055, paint)
        face.panel(b, right, ground-.16, cornice, .055, paint)
        face.panel(a, b, top, cornice, .055, paint)
        face.panel(a, b, ground-.16, sill, .055, paint)
        for x in (a, b):
            face.ledge(x-.034, x+.034, ground, head, .124, color)
            face.panel(x-.009, x+.009, sill, top, .126, 'caad70')
        face.ledge(a-.05, b+.05, sill-.035, sill+.032, .163, tint(color, 1.11))
        face.panel(a-.05, b+.05, sill-.025, sill-.014, .165, 'b7985c')
        face.ledge(a+.056, b-.056, ground+.08, sill-.064, .092, tint(color, .93))
        face.panel(a+.09, b-.09, ground+.111, sill-.095, .095, paint)
        self.panel(-w, w, 0, h, .069, '405763', batch=face.batches['ShopGlass'])

        # Return the sill, head and jambs to the lining behind the merchandise.
        self.box(-w, w, -.045, 0, -.84, .066, '8b6145')
        self.box(-w, w, h, h+.05, -.84, .066, '47342c')
        for x in (-w-.025, w):
            self.box(x, x+.025, 0, h, -.84, .066, '715043')
        self.lights()
        if self.index < 4:
            self.gallery()
        else:
            self.pastry()

    def at(self, x, y, d):
        return self.face.at(self.x+x, self.y+y, d)

    def panel(self, a, b, y, top, d, color, bottom=None, *, batch=None, uv=UNIT):
        (batch or self.lit).face((self.at(a, y, d), self.at(a, top, d),
                                  self.at(b, top, d), self.at(b, y, d)), color, uv, bottom)

    def box(self, a, b, y, top, back, front, color):
        self.face.ledge(self.x+a, self.x+b, self.y+y, self.y+top, front, color, inset=back, back=True)

    def lights(self):
        # A warm falloff on the back lining, dimmer at the sides and under
        # the counter. Bake it into the vertices instead of adding point lights.
        w, h = self.w, self.h
        cake = self.index >= 4
        spots = (-w*.56, w*.56) if w > 1 else (0,)
        drop = .56 if cake else .15
        def lining(x, y):
            fall = h-y-drop
            energy = .23+.19*y/h
            for lamp in spots:
                width = .19+.38*max(0, fall)
                energy += .88*math.exp(-((x-lamp)/width)**2-((fall-.43)/.73)**2)
            return tint('b57746' if cake else '805032', energy)
        widths, heights = np.linspace(-w, w, 24), np.linspace(0, h, 8)
        for left, right in zip(widths, widths[1:]):
            for lo, hi in zip(heights, heights[1:]):
                corners = ((left, lo), (left, hi), (right, hi), (right, lo))
                self.lit.face([self.at(x, y, -.84) for x, y in corners], WHITE,
                              corners=[lining(x, y) for x, y in corners])
        for x in spots:
            if cake:
                # An opaline globe under a spun brass cap, on a textile cord.
                self.box(x-.005, x+.005, h-drop+.17, h, -.337, -.327, '312820')
                self.turned(x, h-drop, -.332,
                            ((0, .046, 'ffe9bc'), (.04, .094, 'fff4d9'), (.12, .095, 'ffe1a9'),
                             (.17, .045, 'd9a85c'), (.19, .054, 'a37131'), (.242, .024, 'c38b44')), 12)
            else:
                self.box(x-.099, x+.099, h-.068, h, -.56, -.36, '473a2d')
                self.panel(x-.092, x+.092, h-.078, h-.056, -.357, 'ffe7bb')

    def framed(self, number, x, y, width, d):
        # One numbered Prague illustration from Architecture/Prints per frame.
        row, col = divmod(number-1, 3)
        uv = uv_box((col+.02)/3, 1-(row+.98)/2, (col+.98)/3, 1-(row+.02)/2)
        half = width*.5
        top = y+width*1.27
        self.box(x-half-.043, x+half+.043, y-.04, top+.04, d-.06, d, '3a271e')
        self.panel(x-half-.024, x+half+.024, y-.022, top+.022, d+.003, 'b39257', '6a462d')
        self.panel(x-half, x+half, y, top, d+.005, 'f6e6cb', 'c2ad90', batch=self.photo, uv=uv)
        for u in (x-half*.78, x+half*.78):
            self.box(u-.004, u+.004, top+.04, self.h, d-.035, d-.027, 'a08b68')

    def turned(self, x, y, depth, profile, sides=16, *, lens=False):
        """Closed surfaces of revolution with baked cabinet light. Each ring specifies
        height, radius and the finish of the strip up to the following ring."""
        def ring(height, radius):
            for i in range(sides):
                u = math.tau*i/sides
                a, b = radius*math.cos(u), radius*math.sin(u)
                yield self.at(x+a, y-b, depth+height) if lens else self.at(x+a, y+height, depth+b)
        rings = [list(ring(h, r)) for h, r, _ in profile]
        for j, (lower, upper) in enumerate(zip(rings, rings[1:])):
            for i in range(sides):
                angle = math.tau*(i-.5)/sides
                light = .68+.33*math.cos(angle+(1.02 if lens else -2.27))
                self.lit.face((lower[i-1], lower[i], upper[i], upper[i-1]), tint(profile[j][2], light))
        for i in range(2, sides):
            self.lit.face((rings[0][0], rings[0][i], rings[0][i-1]), tint(profile[0][2], .45))
            self.lit.face((rings[-1][0], rings[-1][i-1], rings[-1][i]), profile[-1][2])

    def albums(self, x, base, count):
        for i in range(count):
            y = base+i*.048
            u = x+.029*(i % 2)
            self.box(u-.18, u+.18, y, y+.047, -.48, -.19, '823e31' if i % 2 else '23615c')
            self.panel(u-.165, u+.175, y+.009, y+.038, -.185, 'eed2a6', 'bf9879')
        # A small mounted tram print beside the stack.
        self.box(x+.25, x+.467, base, base+.255, -.41, -.37, '45322a')
        self.panel(x+.257, x+.46, base+.005, base+.25, -.367, 'f8dfb1', batch=self.photo,
                   uv=uv_box(.34, .513, .66, .985))

    def gallery(self):
        if self.index == FOTOGRAFIE_CASE:
            self.compact_gallery()
            return
        # Vary the hang across the three camera windows. The single print in
        # the gallery opposite has its own wall and broader mat.
        layouts = (
            ((1, -.59, .32, .67, -.65), (3, .53, .49, .56, -.45)),
            ((4, -.69, .49, .55, -.60), (6, .69, .39, .56, -.60)),
            ((5, .30, .23, .84, -.55),),
            ((2, 0, .61, .85, -.60),),
        )
        for print_info in layouts[self.index]:
            self.framed(*print_info)
        if self.index == 3:
            self.box(-.55, .55, .31, .39, -.83, -.16, '94623f')
            self.panel(-.53, .53, .35, .377, -.156, 'c5a46c')
            self.albums(-.16, .39, 3)
            return
        if self.index == 0:
            self.albums(-.16, 0, 4)
            return
        x, lift = (0, .77) if self.index == 1 else (-.78, .48)
        self.camera_pedestal(x, lift)
        if self.index == 2:
            self.reflex_camera(x, lift)
        else:
            self.folding_camera(x, lift)

    def compact_gallery(self):
        # Hang the same five Prague prints above both models in one window.
        for number, x, y, width, setback in (
            (1, -.29, 1.32, .42, -.63), (3, .29, 1.49, .37, -.58),
            (4, -.425, .91, .232, -.63), (5, .02, .895, .26, -.61),
            (6, .405, 1.015, .245, -.58),
        ):
            self.framed(number, x, y, width, setback)
        self.camera_pedestal(-.30, .35)
        self.folding_camera(-.30, .35)
        self.camera_pedestal(.31, .48)
        self.reflex_camera(.31, .48)

    def camera_pedestal(self, x, lift):
        self.box(x-.25, x+.25, 0, lift, -.53, -.094, '4b3730')
        self.panel(x-.225, x+.225, .023, lift-.018, -.09, '674833', '392b25')
        self.panel(x-.08, x+.08, lift-.082, lift-.038, -.085, 'b18d58')

    def reflex_camera(self, x, lift):
        self.box(x-.095, x+.095, lift, lift+.312, -.41, -.215, '16161a')
        for dy in (.04, .29):
            self.panel(x-.088, x+.088, lift+dy, lift+dy+.007, -.213, 'cbac7c')
        for dy in (.092, .216):
            self.turned(x, lift+dy, -.213,
                        ((0, .06, '82817b'), (.039, .06, 'f2d4ad'), (.047, .046, '253143'),
                         (.041, .028, '223c4d')), 12, lens=True)

    def folding_camera(self, x, lift):
        # A tabletop folding camera with a brass barrel, bellows and ground glass.
        self.box(x-.19, x+.19, lift, lift+.034, -.49, -.11, 'b78b5f')
        self.box(x-.174, x+.174, lift+.034, lift+.34, -.48, -.42, '926443')
        for k in range(5):
            a, d = .148-.009*k, -.42+.036*k
            self.box(x-a, x+a, lift+.186-a, lift+.186+a, d, d+.036, '34282a')
            self.box(x-a-.01, x+a+.01, lift+.176-a, lift+.196+a, d, d+.011, '181516')
        self.box(x-.128, x+.128, lift+.057, lift+.314, -.24, -.21, '815234')
        self.panel(x-.11, x+.11, lift+.075, lift+.295, -.205, '281d1b')
        self.turned(x, lift+.186, -.203,
                    ((0, .087, 'd6af65'), (.018, .087, '6f482b'), (.021, .068, 'ac8344'),
                     (.077, .068, 'edc987'), (.082, .078, '916643'), (.097, .078, 'e9c28b'),
                     (.097, .064, '151c26'), (.091, .048, '29435c')), lens=True)
        self.turned(x-.016, lift+.202, -.107, ((0, .009, 'a7bbc2'), (.002, .009, 'a7bbc2')), 8, lens=True)

    def cake(self, x, d, base, radius, icing, sponge, tiers=1):
        # Flared porcelain stand with a gold lip, visible sponge layers and cherries.
        cream = 'efdcb3'
        r = radius+.035
        self.turned(x, base, d,
                    ((.002, .126, '372124'), (.005, .106, 'ad7854'), (.017, .106, cream),
                     (.06, .033, 'c5aa7b'), (.11, .033, cream), (.13, r, 'c4924f'), (.147, r, cream)))
        for level in range(tiers):
            y = base+.147+.169*level
            r = radius-.054*level
            self.turned(x, y, d, ((0, r, sponge), (.038, r, cream), (.055, r, sponge),
                                  (.092, r, icing), (.107, r, sponge), (.142, r, icing),
                                  (.158, r+.004, icing), (.169, r-.008, icing)))
        for i in range(7):
            t = math.tau*i/7
            self.turned(x+(r-.027)*math.cos(t), y+.169, d+(r-.027)*math.sin(t),
                        ((0, .013, '77122a'), (.014, .022, 'bd2340'), (.036, .011, 'ee6557')), 6)

    def ticket(self, x, price):
        # Hand-letter a few Czech prices on small cream cards in brass clips.
        strokes = {
            '4': ((3, 6), (0, 2), (4, 2)),
            '|': ((3, 5), (3, 0)),
            '5': ((4, 6), (1, 6), (.5, 3), (3, 3.5), (4, 2), (3, .5), (1, 0), (0, .7)),
            '9': ((3.5, 4), (3, 6), (1, 5.6), (0, 4), (1, 3), (3.5, 3.6), (3, 1), (1, 0)),
            '0': ((2, 6), (0, 5), (0, 1), (1, 0), (3, .6), (4, 4), (3, 6), (2, 6)),
            ',': ((1, .7), (0, -1)),
            '-': ((0, 2.4), (4, 2.4)),
        }
        self.box(x-.058, x+.058, .43, .442, -.176, -.088, 'bf8643')
        self.panel(x-.079, x+.079, .44, .516, -.117, 'f5e7c5', 'dec293')
        def point(u, v):
            return self.at(x+.0061*(u+.19*v-11.8), .458+.007*v, -.114)
        for i, digit in enumerate(price+',-'):
            for path in (('4', '|') if digit == '4' else (digit,)):
                line = strokes[path]
                for (a, b), (c, d) in zip(line, line[1:]):
                    k = .43/math.hypot(c-a, d-b)
                    dx, dy = k*(b-d), k*(c-a)
                    u = (0, 5, 10, 15, 18)[i]
                    self.lit.face([point(u+p+s*dx, q+s*dy) for p, q, s in
                                   ((a, b, -1), (a, b, 1), (c, d, 1), (c, d, -1))], '402a22')

    def pastry(self):
        # Fluted wood and a pair of staggered counters in the confectioner's
        # colours. Keep the stock below eye height so the lamps read above it.
        w = self.w
        for x in np.arange(-w+.06, w, .096):
            self.panel(x-.004, x+.004, .05, self.h-.08, -.833, '4d3728', '391a13')
        self.box(-w, w, .01, .43, -.80, -.066, '643d39')
        self.panel(-w, w, .025, .435, -.061, '915b4e', '3b2830')
        self.panel(-w, w, .38, .418, -.056, 'd1a774', '946539')
        self.box(-w, w, .43, .66, -.8, -.461, '896e53')
        self.panel(-w, w, .53, .657, -.455, '8f6143', '663e34')
        if self.index == 4:
            self.ticket(.04, '490')
            self.cake(-.24, -.59, .66, .179, 'f4dec5', 'bd8457', 2)
            self.cake(.255, -.22, .43, .144, 'ebc2a0', '67372b')
        else:
            self.ticket(-.53, '590')
            self.ticket(.52, '490')
            self.cake(-.82, -.24, .43, .148, 'f7dab3', '965034')
            self.cake(.03, -.59, .66, .184, 'ea9395', 'f4d49d', 2)
            self.cake(.82, -.24, .43, .165, '864635', '673127')
            for side in (-1, 1):
                x = side*.57
                for i in range(2 if side == 1 else 3):
                    y = .66+i*.14
                    self.box(x-.16, x+.16, y, y+.14, -.79, -.49, 'e5bf9b')
                    self.panel(x-.16, x+.16, y, y+.14, -.485, 'd9b394', 'a07067')
                    self.panel(x-.024, x+.024, y, y+.14, -.48, '732c36')
                    self.box(x-.17, x+.17, y+.102, y+.14, -.798, -.473, 'a34444')


def shopfront(face, left, right, y, top, style, entrance, shade, rng, *,
              marquee=False, blade=False, secondary=False, display_case=None,
              eatery=False, lettering=None):
    """Three-dimensional timber reveals, a glazed shop bay and raised lettering.

    With eatery, a flat graphite aluminium front with a plain or lettered
    fascia replaces the timber, brass, rail, blade and canopy. It draws no
    extra random numbers, so doors and paths stay where they were."""
    if eatery:
        return modern_front(face, left, right, y, top, style, entrance, rng,
                            secondary=secondary, display_case=display_case, lettering=lettering)
    color = SHOPS[style][1]
    width = right-left
    door_width = min(width*.53, 1.17) if entrance else 0
    compact = top-y < 2.75
    cornice = top-(.094 if compact else .16)
    head = cornice-(.42 if compact else .64)
    if display_case is None:
        face.panel(left, right, y-.16, cornice, .055, tint(color, .75))
    if entrance:
        face.panel(left+.04, left+door_width, y, head, .076, WHITE, ('door', rng.randrange(8, 16)))
        face.ledge(left-.04, left+door_width+.05, y-.29, y+.025, .24, 'a3937d')
    display = style+(16 if secondary else 0)
    if display_case is not None:
        Showcase(face, display_case).build(left, right, y, head, cornice, door_width, color)
    else:
        face.panel(left+door_width+.03, right-.03, y, head, .073, WHITE, ('shop', display))
    if display_case is None and width-door_width > 2.08:
        # Exterior mullions catch side light and shelter the window base.
        for fraction in ((.5,) if style % 2 else (1/3, 2/3)):
            x = left+door_width+(width-door_width)*fraction
            face.ledge(x-.024, x+.024, y+.021, head, .115, tint(color, .95), inset=.071)
        rail = y+(head-y)*.18
        face.ledge(left+door_width+.01, right-.01, rail-.027, rail+.033, .163, tint(color, 1.11))
    if entrance or marquee:
        face.panel(left+.04, right-.04, head+.025, cornice, .129, WHITE, ('sign', style))
    else:
        face.panel(left+.04, right-.04, head+.025, cornice, .129, tint(color, .92))
        for height in (head+.094, cornice-.059):
            face.panel(left+.086, right-.086, height, height+.014, .135, 'c09b62')
    if blade or (entrance and not shade and cornice-y > 3.37 and style % 3 == 1):
        blade_sign(face, left+.066, max(y+3.08, cornice+.105), style)
    # Recessed kick plates, shallow turned capitals and a bright brass arris.
    for x in (left+.10, right-.10):
        face.ledge(x-.076, x+.076, head-.135, head+.019, .194, tint(color, .84))
        face.panel(x-.017, x+.017, y+.12, head-.14, .169, 'b1945f')
    face.ledge(left+door_width+.014, right-.03, y-.20, y+.049, .169, tint(color, .77))
    face.ledge(left-.025, left+.07, y-.15, cornice, .155, color)
    face.ledge(right-.07, right+.025, y-.15, cornice, .155, color)
    face.ledge(left-.055, right+.055, cornice, cornice+.105, .21, tint(color, .84))
    face.ledge(left, right, head-.07, head+.025, .18, tint(color, 1.13))
    if shade and (head-y > 2.58 or compact and cornice-y > 2.35):
        canopy(face, left+(.143 if blade else .03), right-.03, cornice+.01 if compact else head, color, compact)


def modern_front(face, left, right, y, top, style, entrance, rng, *,
                 secondary=False, display_case=None, lettering=None, room=None):
    """Flat aluminium glazing and a deep fascia, as photographed on Plzeňská 23/2.

    The proportions and door width follow shopfront(), so the seeded door,
    threshold and path stay at the same place. The colours are graphite, not a
    tenant's livery. Lettering is a generic category word or nothing."""
    color = EATERY_TRIM
    width = right-left
    door_width = min(width*.53, 1.17) if entrance else 0
    compact = top-y < 2.75
    cornice = top-(.094 if compact else .16)
    head = cornice-(.42 if compact else .64)
    if display_case is not None:
        room = Eatery(face, display_case)
    if room is None:
        face.panel(left, right, y-.16, cornice, .055, tint(color, .9))
    if entrance:
        face.panel(left+.04, left+door_width, y, head, .076, WHITE, ('door', rng.randrange(8, 16)))
        face.ledge(left-.04, left+door_width+.05, y-.29, y+.025, .24, 'a3937d')
        face.ledge(left+door_width-.005, left+door_width+.045, y, head, .112, color)
    if room is not None:
        room.build(left, right, y, head, cornice, door_width, color)
    else:
        glazed = width-door_width
        face.panel(left+door_width+.03, right-.03, y+.06, head, .073, WHITE,
                   ('shop', style+(16 if secondary else 0)))
        count = max(1, round(glazed/1.4))
        for k in range(1, count):
            x = left+door_width+glazed*k/count
            face.ledge(x-.022, x+.022, y+.06, head, .108, color, inset=.07)
        face.ledge(left+door_width+.014, right-.03, y-.20, y+.06, .14, tint(color, .8))
    # Slim outer jambs, a transom bar and a deep plain or lettered fascia.
    face.ledge(left-.02, left+.05, y-.15, cornice, .13, color)
    face.ledge(right-.05, right+.02, y-.15, cornice, .13, color)
    face.ledge(left+.02, right-.02, head-.035, head+.04, .12, tint(color, 1.18))
    face.ledge(left-.04, right+.04, head+.04, cornice, .135, tint(color, .86))
    if lettering is not None:
        face.panel(left+.06, right-.06, head+.075, cornice-.035, .137, WHITE, ('sign', lettering))
    face.ledge(left-.055, right+.055, cornice, cornice+.06, .17, tint(color, .7))


class Eatery(Showcase):
    """Illustrative food-service rooms behind the Plzeňská glazing.

    No tenant, logo, livery, menu text or price is drawn. Menu boards are
    blank lit panels with abstract colour fields. Local x starts at the middle
    of the window, y at the pavement and depth points out of the wall."""

    DEPTH = 2.4
    PLINTH = .07  # level indoor floor clears the sloping exterior pavement

    def build(self, left, right, ground, head, cornice, door, color):
        face = self.face
        a = max(.46, left+door+.13)
        b = right-.13
        sill, top = ground+.3, head-.05
        face.openings.append((a, b, sill, top))
        self.x, self.y = (a+b)*.5, ground
        self.w = w = (b-a)*.5
        self.h = h = top-ground
        paint = tint(color, .9)
        face.panel(left, a, ground-.16, cornice, .055, paint)
        face.panel(b, right, ground-.16, cornice, .055, paint)
        face.panel(a, b, top, cornice, .055, paint)
        face.panel(a, b, ground-.16, sill, .055, paint)
        for x in (a, b):
            face.ledge(x-.03, x+.03, sill, top, .11, color)
        face.ledge(a-.03, b+.03, sill-.035, sill+.02, .12, tint(color, 1.12))
        self.panel(-w, w, sill-ground, h, .069, '405763', batch=face.batches['ShopGlass'])
        self.y += self.PLINTH
        self.h = top-self.y
        self.furnish()

    def furnish(self):
        w, h = self.w, self.h
        self.lamps = [(x, h-.55, -.9) for x in ((-w*.5, w*.5) if w > 1 else (0,))]
        self.room()
        (self.window_bar, self.counter, self.tables)[self.index-3]()
        for x, y, d in self.lamps:
            self.pendant(x, y, d)

    # Orientation in world space: along the wall, out of it and up.
    def axes(self):
        face = self.face
        return np.array((face.tx, 0, face.tz)), np.array((face.tz, 0, -face.tx)), np.array((0, 1, 0))

    def quad(self, corners, colors, want):
        points = [self.at(*c) for c in corners]
        p = np.asarray(points)
        if np.cross(p[1]-p[0], p[2]-p[0]) @ want < 0:
            points, colors = points[::-1], colors[::-1]
        self.lit.face(points, WHITE, corners=colors)

    def glow(self, color, x, y, d, floor=.34):
        energy = floor
        for lx, ly, ld in self.lamps:
            energy += .86*math.exp(-((x-lx)**2+(y-ly)**2*.6+(d-ld)**2)/1.2)
        return tint(color, energy)

    def surface(self, corner, du, dv, steps, color, want):
        """A lit grid: corner + i*du + j*dv in local (x, y, d)."""
        corner, du, dv = (np.asarray(v, float) for v in (corner, du, dv))
        nu, nv = steps
        for i in range(nu):
            for j in range(nv):
                c = [corner+du*(i+p)/nu+dv*(j+q)/nv for p, q in ((0, 0), (0, 1), (1, 1), (1, 0))]
                self.quad([tuple(v) for v in c], [self.glow(color, *v) for v in c], want)

    def room(self):
        w, h, D = self.w, self.h, self.DEPTH
        t, out, up = self.axes()
        self.surface((-w, 0, -D), (2*w, 0, 0), (0, 0, D+.05), (8, 4), '7d5a40', up)
        self.surface((-w, h+.04, -D), (2*w, 0, 0), (0, 0, D+.05), (8, 4), 'd6b07c', -up)
        self.surface((-w, 0, -D), (2*w, 0, 0), (0, h+.04, 0), (8, 5), 'c98d55', out)
        for side, want in ((-w, t), (w, -t)):
            self.surface((side, 0, -D), (0, 0, D+.05), (0, h+.04, 0), (4, 5), 'b97f4c', want)
        # Timber wainscot along the back wall.
        self.block(-w, w, 0, 1.05, -D, -D+.025, '7a5236')
        # Pick out the capping and uprights of the oak panels. Keep the
        # darker toe board continuous so the furniture reads against it.
        self.block(-w, w, 0, .105, -D+.025, -D+.048, '332621')
        self.block(-w, w, 1.02, 1.065, -D+.025, -D+.061, 'c89555')
        for x in np.linspace(-w+.05, w-.05, max(3, round(2*w/.33))):
            self.block(x-.018, x+.018, .105, 1.02, -D+.025, -D+.042, 'a77855')

    def block(self, x0, x1, y0, y1, d0, d1, color):
        """A lit box. Front, top and both ends face the street; the back is hidden."""
        t, out, up = self.axes()
        for corners, want, k in (
                (((x0, y0, d1), (x0, y1, d1), (x1, y1, d1), (x1, y0, d1)), out, 1),
                (((x0, y1, d0), (x0, y1, d1), (x1, y1, d1), (x1, y1, d0)), up, 1.12),
                (((x0, y0, d0), (x0, y1, d0), (x0, y1, d1), (x0, y0, d1)), -t, .8),
                (((x1, y0, d0), (x1, y1, d0), (x1, y1, d1), (x1, y0, d1)), t, .8)):
            self.quad(corners, [self.glow(tint(color, k), *c, floor=.62) for c in corners], want)

    def pendant(self, x, y, d):
        h = self.h
        self.block(x-.007, x+.007, y+.285, h+.04, d-.007, d+.007, '2d2a27')
        # Warm opaline globe under a spun shade with a brass rolled edge.
        self.turned(x, y, d, ((0, .043, 'ffdfa2'), (.042, .097, 'fff7d9'),
                            (.096, .101, 'fff2b5'), (.108, .195, 'f6c37c'),
                            (.124, .195, '422f21'), (.222, .067, '745333'),
                            (.24, .041, 'b88d55'), (.285, .035, '362b24')), 12)

    def artwork(self, x0, x1, y0, y1, d):
        # Neutral abstract colour fields where no evidence shows the walls.
        self.block(x0-.03, x1+.03, y0-.03, y1+.03, d-.03, d, '2f2c2a')
        fields = ('b9784f', '7f9277', 'd9b56a', '5f6f7d')
        step = (x1-x0)/len(fields)
        for k, color in enumerate(fields):
            self.block(x0+k*step+.012, x0+(k+1)*step-.012, y0+.02+.05*(k % 2), y1-.02-.04*(k % 3),
                       d, d+.008, color)

    def stool(self, x, d):
        self.block(x-.018, x+.018, 0, .74, d-.018, d+.018, '303234')
        self.turned(x, 0, d, ((0, .157, '282e2d'), (.022, .15, '625849'), (.045, .031, '363636')), 10)
        self.turned(x, .74, d, ((0, .17, '6e5b49'), (.04, .17, 'a66945'), (.06, .15, 'bc734c')), 12)
        self.block(x-.135, x+.135, .295, .312, d+.132, d+.148, 'bba584')
        self.block(x-.009, x+.009, .295, .312, d, d+.132, '786451')

    def breakfast(self):
        # Two porcelain saucers, a blue cup, and a koláč with a plum centre.
        # Keep the outline legible from the tram stop through reflected glass.
        y, d, x = 1.04, -.27, self.w*.50
        for u in (-x, x):
            self.turned(u, y, d, ((0, .064, 'c2b9ae'), (.017, .13, 'f8eed8'),
                                  (.025, .134, 'ffefd3')), 10)
        self.turned(x, y+.025, d, ((0, .038, '21636a'), (.04, .068, '397883'),
                                  (.104, .072, 'e7dab9'), (.11, .069, '55331e')), 10)
        self.block(x+.069, x+.115, y+.062, y+.079, d-.011, d+.011, '488490')
        self.block(x+.069, x+.115, y+.109, y+.125, d-.011, d+.011, '488490')
        self.block(x+.106, x+.122, y+.079, y+.109, d-.011, d+.011, '39808a')
        self.turned(-x, y+.025, d, ((0, .098, 'b76727'), (.032, .115, 'e59844'),
                                    (.06, .082, 'fff0b2'), (.064, .052, '782b2a')), 12)
        # Simple brushed metal holder and a small fan of folded paper.
        self.block(-.083, .083, y, y+.105, -.402, -.32, '9c7057')
        for k in range(4):
            self.block(-.071+k*.006, .054+k*.006, y+.105, y+.195-k*.012,
                       -.394+.016*k, -.384+.016*k, 'f3e7d4')

    def chair(self, x, d, facing):
        # Four beech legs, upholstered pad, open spindle back and broad crest.
        for side in (-1, 1):
            u = x+side*.165
            for v in (d-.16, d+.16):
                self.block(u-.018, u+.018, 0, .455, v-.018, v+.018, '995731')
        self.block(x-.20, x+.20, .455, .49, d-.20, d+.20, 'b67443')
        self.block(x-.19, x+.19, .49, .515, d-.14, d+.14, '377873')
        back = d-facing*.16
        for i in range(-2, 3):
            u = x+i*.0825
            r = .017 if abs(i) == 2 else .009
            self.block(u-r, u+r, .49, .83, back-r, back+r, 'c48750')
        self.block(x-.2, x+.2, .83, .889, back-.02, back+.02, 'be7b46')

    def window_bar(self):
        # A ledge for eating standing or on stools, along the glass.
        w = self.w
        self.block(-w, w, 1.0, 1.04, -.5, -.08, 'b89a72')
        self.block(-w+.04, w-.04, 0, 1.0, -.46, -.44, '45403c')
        self.block(-w, w, .942, .998, -.17, -.09, '7e482d')
        self.breakfast()
        for x in ((-w*.5, w*.5) if w > .5 else (0,)):
            self.stool(x, -.72)
        self.artwork(-w*.6, w*.6, 1.55, 2.25, -self.DEPTH+.035)

    def espresso(self, x, y):
        # Twin-group enamel machine. The recessed drip tray leaves room for
        # two cups under the brass brew heads and a slim wand at the right.
        steel, wine, brass = 'c0bbbb', 'a03929', 'd5a261'
        self.block(x-.28, x+.28, y, y+.055, -.92, -.48, '313434')
        self.block(x-.27, x+.27, y+.055, y+.074, -.69, -.49, steel)
        self.block(x-.27, x+.27, y+.055, y+.35, -.91, -.69, '444540')
        for side in (-1, 1):
            u = x+side*.247
            self.block(u-.022, u+.022, y+.074, y+.35, -.69, -.567, wine)
        self.block(x-.285, x+.285, y+.35, y+.53, -.93, -.503, wine)
        self.block(x-.291, x+.291, y+.53, y+.55, -.933, -.495, steel)
        # Visible underside of the overhanging boiler, seen from the GT.
        self.quad([(x+u, y+.35, d) for u, d in ((-.285, -.93), (.285, -.93),
                                                (.285, -.503), (-.285, -.503))],
                  ['483328']*4, -self.axes()[2])
        self.panel(x-.276, x+.276, y+.357, y+.383, -.499, brass, '8e5732')
        # A dial between two dark control knobs and small status lamps.
        self.turned(x, y+.454, -.502, ((0, .058, brass), (.019, .058, '3f3631'),
                                     (.023, .048, 'fff3d4')), 12, lens=True)
        self.panel(x-.005, x+.005, y+.446, y+.488, -.476, '482d21')
        for side in (-1, 1):
            u = x+side*.209
            self.turned(u, y+.451, -.502, ((0, .033, steel), (.018, .033, '25282a'),
                                          (.055, .028, '383535')), 8, lens=True)
            self.panel(u-.004, u+.004, y+.451, y+.471, -.444, 'efe0b3')
            for k, color in enumerate(('ffe2a1', '96b699')):
                a = x+side*(.097+k*.03)
                self.panel(a-.01, a+.01, y+.44, y+.463, -.498, color)
            u = x+side*.107
            self.turned(u, y+.26, -.585, ((0, .017, steel), (.033, .017, brass),
                                         (.039, .05, 'ab875c'), (.089, .05, 'dab775')), 8)
            self.block(u-.013, u+.013, y+.303, y+.335, -.541, -.416, '262323')
            self.turned(u, y+.074, -.584, ((0, .036, 'f8eed8'), (.105, .055, 'fdf1dd'),
                                          (.116, .056, '723e24')), 9)
        self.block(x+.221, x+.234, y+.155, y+.35, -.539, -.524, steel)
        # A low retaining rail in front of the cups on the warmer.
        for u in (x-.263, x+.263):
            self.block(u-.007, u+.007, y+.55, y+.604, -.552, -.538, steel)
        self.block(x-.27, x+.27, y+.604, y+.616, -.552, -.538, steel)
        # Nested paper cups on the warming rack, staggered rim heights.
        for u, h in ((x-.168, .18), (x-.045, .134), (x+.136, .214)):
            self.turned(u, y+.55, -.685, ((0, .036, 'fff0cc'), (.035, .041, 'b66737'),
                                         (.094, .048, 'fff0cc'), (h-.014, .053, 'd4b992'),
                                         (h, .058, 'f3debc')), 8)

    def hot_case(self, x, y):
        # Two shallow brass trays under a warm hood. The counter, cabinet
        # and goods are separate layers behind the existing shop glass.
        self.block(x-.272, x+.272, y, y+.596, -.925, -.899, '572f1b')
        for u in (x-.258, x+.258):
            self.block(u-.014, u+.014, y, y+.596, -.899, -.48, '885737')
            self.panel(u-.011, u+.011, y+.015, y+.584, -.476, 'deaa69', 'a16b3a')
        for level in (.0, .268, .552):
            self.block(x-.244, x+.244, y+level, y+level+.044, -.899, -.473, '734527')
            self.panel(x-.241, x+.241, y+level+.006, y+level+.022, -.469,
                       'ffe19c' if level else 'cd9459')
        for u in (x-.116, x+.116):
            # Rounded toasted rolls, greens, tomato, cheese and a golden dome.
            self.turned(u, y+.312, -.62,
                        ((0, .084, 'ab5621'), (.037, .095, '779e3a'), (.055, .106, 'bd3d24'),
                         (.079, .095, 'f2bc4d'), (.095, .102, '994320'), (.128, .099, 'e19841'),
                         (.168, .075, 'ffbf60'), (.18, .042, 'ffcd80')), 9)
        for u in (x-.151, x, x+.151):
            # Paper wraps and glazed pastries on the lower shelf.
            self.turned(u, y+.044, -.607, ((0, .051, 'd7995d'), (.072, .062, '904323'),
                                          (.095, .066, 'c97336'), (.128, .05, 'ebae6b'),
                                          (.137, .028, 'ffdf9c')), 8)

    def counter(self):
        w, d = self.w, -self.DEPTH+.05
        # Recessed plinth, oak battens and a projecting pale worktop.
        self.block(-w, w, 0, .98, -1.16, -.495, '2b4141')
        for i in range(14):
            u = w*((i+.5)/7-1)
            self.block(u-.034, u+.034, .16, .91, -.495, -.463, '9f6039' if i % 3 else 'bb784b')
        self.block(-w, w, .98, 1.02, -1.19, -.391, 'e2d4b7')
        self.block(-w, w, .912, .943, -.495, -.46, 'd9ad64')
        self.espresso(-.335, 1.02)
        self.hot_case(.244, 1.02)
        # Two unlettered menu boards. Small cup and sandwich pictograms
        # lead the ruled lines. Vary their colours down the menu.
        for side in (-1, 1):
            u = side*.274
            self.block(u-.258, u+.258, 1.862, 2.551, d-.035, d, '8b5b39')
            self.panel(u-.242, u+.242, 1.879, 2.534, d+.004, '263638', '172628')
            self.panel(u-.213, u+.213, 2.443, 2.493, d+.009, 'd3a868' if side < 0 else 'be7756')
            for j, color in enumerate(('ce8042', '9bad74', 'cd5d43')):
                y = 1.923+j*.169
                if side < 0:
                    self.panel(u-.216, u-.094, y, y+.012, d+.009, 'f2dbb4')
                    self.panel(u-.197, u-.122, y+.013, y+.083, d+.009, color)
                    self.panel(u-.121, u-.105, y+.039, y+.067, d+.009, color)
                    self.panel(u-.206, u-.113, y+.084, y+.096, d+.009, 'f2dbb4')
                else:
                    self.panel(u-.216, u-.094, y+.009, y+.029, d+.009, 'e2a95b')
                    self.panel(u-.22, u-.09, y+.034, y+.059, d+.009, color)
                    self.panel(u-.216, u-.094, y+.064, y+.09, d+.009, 'f3be71')
                    self.panel(u-.199, u-.111, y+.09, y+.104, d+.009, 'f3be71')
                self.panel(u-.064, u+.205, y+.067, y+.085, d+.009, 'f6ead1')
                self.panel(u-.064, u+.147-.04*((side+j) % 3), y+.024, y+.037, d+.009, 'bcb29f')

    def place_setting(self, x, d, side, drink):
        # Blue-rimmed porcelain, folded napkin and polished cutlery.
        y, v = .81, d+side*.17
        self.turned(x, y, v, ((0, .086, 'bbc5bf'), (.021, .133, '2e7381'),
                              (.028, .133, 'ffeed4'), (.022, .10, 'e2d9bf')), 8)
        # Small filled rolls paired with a tomato and greens on the far plate.
        if side > 0:
            self.turned(x, y+.022, v,
                        ((0, .068, 'd38039'), (.025, .078, '7faa34'), (.038, .081, '773f28'),
                         (.062, .072, 'e45324'), (.075, .073, 'ec9c42'), (.099, .063, 'ffc067'),
                         (.112, .039, 'ffcc7b')), 8)
        else:
            for a, b, color in ((-.028, -.025, '77af47'), (.037, .005, '98c844'), (-.027, .04, 'f55836')):
                self.turned(x+a, y+.022, v+b, ((0, .027, tint(color, .76)), (.044, .034, color),
                                               (.054, .021, tint(color, 1.15))), 5)
        u = x-side*.209
        self.block(u-.045, u+.045, y, y+.009, v-.106, v+.106, 'c64730')
        self.block(u-.006, u+.006, y+.009, y+.013, v-.086, v+.086, 'f8dec5')
        u = x+side*.18
        self.block(u-.009, u+.009, y, y+.005, v-.093, v+.093, 'c8d6cd')
        # Tall tumblers with a pale rim and a narrow reflected highlight.
        u, v = x+side*.238, d+side*.056
        self.turned(u, y, v, ((0, .038, 'b2bbb5'), (.015, .041, drink),
                              (.155, .05, 'd4e4dc'), (.17, .05, '8eaaab')), 8)
        self.block(u-.004, u+.004, y+.032, y+.151, v+.04, v+.051, 'fff3d8')

    def palm(self, x, d):
        # Glazed terracotta pot, three canes and folded leaves with pale midribs.
        self.turned(x, 0, d, ((0, .126, '9f452c'), (.36, .175, 'de8450'),
                              (.375, .189, 'ae5433'), (.41, .189, '392d25')), 10)
        for stem, (dx, height) in enumerate(((-.08, 1.33), (.035, 1.80), (.088, 1.04))):
            a = x+dx
            self.block(a-.016, a+.016, .41, height, d-.016, d+.016, '8c8449')
            for i in range(9):
                angle = i*2.4+stem
                length = .302-.011*i
                reach = np.array((math.cos(angle), 0, math.sin(angle)))
                across = np.array((-reach[2], 0, reach[0]))*.051
                root = np.array((a, height-.037*i, d))
                fold = root+reach*length*.53+(0, .163-.006*i, 0)
                tip = root+reach*length+(0, .257-.043*i, 0)
                green = ('77a446', '447943', '579149', '96b542')[i % 4]
                for sign in (-1, 1):
                    edge = fold+sign*across-(0, .034, 0)
                    # Flat blades can be seen from either side through the window.
                    for end in (root, tip):
                        points = [self.at(*p) for p in (end, fold, edge)]
                        colors = [tint(green, .62 if end is root else 1.06),
                                  tint(green, 1.18), tint(green, .7 if sign == 1 else .89)]
                        self.lit.face(points, WHITE, corners=colors)
                        self.lit.face(points[::-1], WHITE, corners=colors[::-1])

    def tables(self):
        w, D = self.w, self.DEPTH
        for x, d, juice in ((-w*.5, -1.01, 'ffb32f'), (w*.5, -1.12, 'bd3940')):
            self.block(x-.178, x+.178, 0, .081, d-.178, d+.178, '35363a')
            self.block(x-.04, x+.04, .081, .756, d-.04, d+.04, '414544')
            self.block(x-.323, x+.323, .756, .777, d-.323, d+.323, 'b57036')
            self.block(x-.33, x+.33, .777, .81, d-.33, d+.33, 'efce94')
            # A dark glass cruet sits clear of the tumblers on a brass coaster.
            self.turned(x-.143, .81, d, ((0, .043, 'c29b55'), (.01, .043, '326150'),
                                          (.143, .043, '659e77'), (.174, .018, '205647'),
                                          (.226, .018, 'dca655'), (.248, .02, 'f4ce81')), 7)
            for side in (-1, 1):
                self.chair(x, d+side*.55, -side)
                self.place_setting(x, d, side, juice if side > 0 else '458397')
        self.block(-w, w, .9, .94, -D, -D+.06, '6b5040')
        self.artwork(-w*.35, w*.35, 1.45, 2.15, -D+.035)
        self.palm(w-.405, -D+.345)


class SideDining(Eatery):
    """The four deep windows on Štefánikova, numbered from Plzeňská."""

    def furnish(self):
        # Warm light follows the furniture, with a pair of lamps over the bar.
        h = self.h
        self.lamps = {
            0: [(.35, h-.63, -.86)],
            1: [(-.22, h-.85, -1.24)],
            3: [(-.58, h-.59, -.92), (.58, h-.59, -.92)],
            5: [(.06, h-.78, -1.15)],
        }[self.index]
        self.room()
        {0: self.host, 1: self.booth, 3: self.bar, 5: self.coffee}[self.index]()
        for x, y, d in self.lamps:
            self.pendant(x, y, d)

    def host(self):
        # A fluted oak host stand and a brass-framed menu on the corner.
        self.palm(-.64, -.79)
        self.block(-.09, .82, 0, 1.04, -1.16, -.56, '634132')
        for x in np.linspace(-.06, .79, 13):
            self.block(x-.018, x+.018, .075, 1.04, -.56, -.543, 'ad794c')
        self.block(-.13, .86, 1.04, 1.10, -1.20, -.51, 'e2bd82')
        self.block(.04, .52, 1.10, 1.68, -.76, -.72, 'bc905a')
        self.panel(.058, .502, 1.12, 1.66, -.718, '252e2e')
        for j in range(6):
            y = 1.56-.074*j
            self.panel(.10, .45-.043*(j % 3), y, y+.018, -.715, 'ebcc92')
        self.artwork(-.58, .77, 1.36, 2.16, -self.DEPTH+.035)

    def table(self, x, d):
        self.block(x-.2, x+.2, 0, .057, d-.20, d+.20, '36383a')
        self.block(x-.05, x+.05, .057, .75, d-.05, d+.05, '605142')
        self.block(x-.39, x+.39, .75, .81, d-.36, d+.36, 'e8bd86')

    def booth(self):
        # A stitched oxblood banquette and a single loose chair.
        self.block(-1.11, .96, 0, .39, -2.29, -1.69, '5d3831')
        self.block(-1.13, .98, .39, .5, -2.19, -1.67, 'a24436')
        for x in np.linspace(-.99, .83, 8):
            self.block(x-.125, x+.125, .50, 1.26, -2.30, -2.12, '8e3f36')
        self.table(-.22, -1.24)
        self.chair(-.22, -.61, -1)
        for side in (-1, 1):
            self.place_setting(-.22, -1.24, side, 'e69933')

    def bar(self):
        # Recessed drink shelves with a brass lip and coloured bottles.
        for i, y in enumerate((1.08, 1.63)):
            self.block(-.98, .98, y-.052, y, -2.4, -2.08, '905e3e')
            self.panel(-.98, .98, y-.023, y, -2.077, 'dbb475')
            for j, x in enumerate((-.79, -.58, -.37, .25, .48, .72)):
                if i and j in (0, 4):
                    continue
                glass = ('417d69', 'ab5c34', '6f853f', '692735')[(j+i) % 4]
                h = .21+.032*((j+2*i) % 4)
                self.turned(x, y, -2.23, ((0, .059, glass), (.08, .059, 'd4b992'),
                            (.17, .059, glass), (h, .059, glass), (h+.044, .024, glass),
                            (h+.11, .024, 'bb9762'), (h+.13, .024, '866345')), 6)
        self.block(-1.08, 1.08, 0, 1.03, -1.53, -1.22, '315759')
        self.block(-1.13, 1.13, 1.03, 1.09, -1.58, -.92, 'eece97')
        for x in (-.58, .58):
            self.stool(x, -.62)

    def coffee(self):
        # Two chairs at the north end, folded newspaper, coffee and milk.
        self.table(.06, -1.15)
        self.chair(.06, -1.78, 1)
        self.chair(.15, -.52, -1)
        self.block(-.28, .01, .81, .825, -1.32, -.91, 'd7c6a9')
        self.block(-.25, 0, .825, .829, -1.24, -1.20, '484641')
        self.turned(.26, .81, -1.04, ((0, .067, '356477'), (.08, .084, 'e1d3bb'),
                    (.10, .083, '432519'), (.097, .067, '56311a')), 10)
        self.turned(.21, .81, -1.36, ((0, .048, 'ece1cf'), (.10, .061, '52818b'),
                    (.14, .032, 'ece1cf'), (.18, .036, 'e6d6c5')), 8)
        self.palm(-.73, -1.80)


def dining_shade(face, left, right, head, drop):
    # A folded fabric shade behind the two graphite mullions.
    lit = face.batches['Showcase']
    for i in range(round(drop/.10)):
        y = head-.047-.10*i
        lit.face([face.at(x, v, .082) for x, v in
                  ((left+.05, y-.10), (left+.05, y), (right-.05, y), (right-.05, y-.10))],
                 'a99370', bottom='746147')


def balcony(face, left, right, y, trim, steel):
    face.ledge(left-.14, right+.14, y-.12, y+.055, .75, trim)
    face.ledge(left-.12, right+.12, y+.91, y+.98, .73, steel, inset=.66, back=True)
    for x in (left-.12, right+.06):
        face.ledge(x, x+.06, y+.91, y+.98, .67, steel)
    for x in np.linspace(left-.09, right+.09, 10):
        face.ledge(x-.019, x+.019, y+.044, y+.94, .706, steel, inset=.665, back=True)
    for x in (left-.09, right+.09):
        for d in (.16, .33, .5):
            face.ledge(x-.016, x+.016, y+.055, y+.94, d+.04, steel, inset=d, back=True)


def planter(face, middle, width, sill, rng, close=False):
    # Geraniums and small leaves on three planes. The pots sit on the sill.
    half = width*.36
    face.ledge(middle-half, middle+half, sill, sill+.18, .222,
               rng.choice(('93553c', '915b45', '795043')), inset=.045)
    face.ledge(middle-half-.018, middle+half+.018, sill+.16, sill+.2, .236, 'b87c59')
    petals = rng.choice(('cd4c47', 'e2b87b', 'c64a66', 'f1d4ad'))
    for x in np.linspace(middle-half+.04, middle+half-.04, 7):
        high = sill+rng.uniform(.25, .39)
        leaf = rng.choice(('5c763b', '6b7b46', '3b5630', '8d9548'))
        face.lime.face((face.at(x, sill+.18, .194), face.at(x-.115, high, .194),
                        face.at(x+.017, high+.06, .194), face.at(x+.131, high-.04, .194)),
                       leaf)
        pigment = tint(petals, rng.uniform(.84, 1.08))
        if close:
            # Overlapping petals around each flower head on eye-level planters.
            for j in range(5):
                a = j*math.tau/5
                ring = [(x+.079*math.sin(a+da), high+.023+.067*math.cos(a+da))
                        for da in (-.46, .46)]
                face.lime.face((face.at(x, high+.023, .249), face.at(*ring[0], .231),
                                face.at(*ring[1], .231)), tint(pigment, 1+.15*math.cos(a)))
            face.lime.face((face.at(x-.013, high+.011, .252), face.at(x-.009, high+.035, .252),
                            face.at(x+.014, high+.031, .252), face.at(x+.009, high+.01, .252)),
                           'f6cd78')
        else:
            face.lime.face((face.at(x, high-.027, .225), face.at(x-.055, high+.027, .225),
                            face.at(x+.016, high+.086, .225), face.at(x+.069, high+.028, .225)),
                           pigment)


def garden_window_box(face, middle, sill, box):
    """Soil, hardy foliage and small geranium clusters over a stone sill."""
    half = box.width*.5
    left, right = middle-half, middle+half
    soil = sill+.114
    # The base sits entirely on the 0.194 m stone sill. Leave the trough's
    # center open at the rim so the soil and plant roots are visible from above.
    face.ledge(left+.028, right-.028, sill, soil, .174, box.pot, inset=.056)
    rim = tint(box.pot, 1.17)
    for rear, front in ((.046, .066), (.172, .191)):
        face.ledge(left, right, soil-.015, soil+.017, front, rim, inset=rear)
    for a, b in ((left, left+.025), (right-.025, right)):
        face.ledge(a, b, soil-.015, soil+.017, .172, rim, inset=.066)
    face.lime.face((face.at(left+.025, soil+.001, .066), face.at(right-.025, soil+.001, .066),
                    face.at(right-.025, soil+.001, .172), face.at(left+.025, soil+.001, .172)),
                   '494032')

    rng = random.Random(box.seed)
    greens = ('4b6638', '627f47', '778c51', '415936')
    # Irregular clumps leave quiet soil gaps. Fold each leaf at its midrib
    # and keep the flowers low enough to leave the sash legible.
    count = round(box.width*7)
    for i, u in enumerate(np.linspace(left+.08, right-.08, count)):
        x = u+rng.uniform(-.026, .026)
        d = rng.uniform(.097, .140)
        phase = rng.uniform(0, math.tau)
        face.ledge(x-.004, x+.004, soil, soil+.059, d+.004, '546d40', inset=d-.004, back=True)
        for j in range(5):
            angle = phase+j*2.39
            dx, dz = math.sin(angle), math.cos(angle)
            length = rng.uniform(.059, .102)
            height = rng.uniform(.096, .172)
            y = soil+rng.uniform(.012, .045)
            root = face.at(x, y, d)
            fold = face.at(x+dx*length*.48, y+height*.68, d+dz*length*.48)
            edge = face.at(x+dx*length*.52-dz*.031, y+height*.53, d+dz*length*.52+dx*.031)
            tip = face.at(x+dx*length, y+height, d+dz*length)
            green = rng.choice(greens)
            for points, tone in (((root, fold, edge), green), ((tip, edge, fold), tint(green, 1.12))):
                face.lime.face(points, tone)
                face.lime.face(points[::-1], tint(tone, .83))
        if i % 3 == 2:
            continue
        bloom_x = x+rng.uniform(-.031, .031)
        y = soil+rng.uniform(.159, .218)
        bloom_d = d+rng.uniform(.066, .096)
        stem = (face.at(x-.006, soil, d), face.at(bloom_x-.004, y, bloom_d),
                face.at(bloom_x+.004, y, bloom_d), face.at(x+.006, soil, d))
        face.lime.face(stem, '586c3d')
        face.lime.face(stem[::-1], '59663b')
        # Five small overlapping petals around the flower center. Vary head
        # size and color so the silhouettes differ among the three boxes.
        r = rng.uniform(.030, .047)
        color = tint(box.blooms, rng.uniform(.85, 1.09))
        center = face.at(bloom_x, y, bloom_d+.012)
        for j in range(5):
            angle = phase+j*math.tau/5
            petals = [face.at(bloom_x+r*math.sin(angle+a), y+r*math.cos(angle+a), bloom_d)
                      for a in (-.58, .58)]
            face.lime.face((center, *petals), tint(color, 1+.08*math.cos(angle)))


def pediment(face, middle, width, y, trim):
    a, b = middle-width*.5-.19, middle+width*.5+.19
    # The beveled edges return to the wall at each end of the lintel.
    aprons = [face.at(a, y, .125), face.at(middle, y+.216, .125), face.at(b, y, .125)]
    face.lime.face(aprons, tint(trim, .78))
    for edge in range(2):
        x1 = a if edge == 0 else middle
        x2 = middle if edge == 0 else b
        y1 = y if edge == 0 else y+.216
        y2 = y+.216 if edge == 0 else y
        p = face.at(x1, y1, .17)
        q = face.at(x2, y2, .17)
        r = face.at(x2, y2+.052, .17)
        s = face.at(x1, y1+.052, .17)
        face.lime.face((p, s, r, q), trim)
        face.lime.face((face.at(x1, y1+.052), face.at(x2, y2+.052), r, s), trim)


def arch(face, center, width, low, high, tile, color, stone):
    """A shallow segmental arch, with a clipped glazed face and stone soffit."""
    radius = width*.5
    rise = min(.54, width*.295, (high-low)*.30)
    spring = high-rise
    depth = .157
    left, right = center-radius, center+radius
    # Cut the same texture between a rectangular lower pane and a curved fanlight.
    (u, v), (_, v1), (u1, _), _ = tile_uv(*tile)
    def uv(x, y):
        return u+(u1-u)*(x-left)/width, v+(v1-v)*(y-low)/(high-low)

    base = (face.at(left, low, .039), face.at(left, spring, .039),
            face.at(right, spring, .039), face.at(right, low, .039))
    pane = face.batches[PANE]
    pane.face(base, color, uv_box(u, v, u1, uv(right, spring)[1]))
    sides = 9
    # With an odd number of voussoirs the middle stone spans the crown.
    def point(i, offset=0):
        a = math.pi*i/sides
        return center-(radius+offset)*math.cos(a), spring+(rise+offset)*math.sin(a)

    frame = SHOPS[tile[1] % 16][1] if tile[0] == 'shop' else '594c3e'
    if tile[0] == 'shop':
        face.ledge(left, right, spring-.048, spring+.025, .093, frame, inset=.038)
        face.ledge(center-.029, center+.029, low, spring-.032, .081, frame, inset=.038)
    for i in range(sides):
        key = i == sides//2
        front = depth + (.048 if key else 0)
        trim = tint(stone, 1.05 if key else .92 if i % 2 else 1)
        x, y = point(i)
        xx, yy = point(i+1)
        # End quads collapse to triangles. Use explicit triangles there.
        cut = [(x, spring), (x, y), (xx, yy), (xx, spring)]
        if i == 0:
            cut.pop(0)
        if i == sides-1:
            cut.pop()
        pane.face([face.at(a, b, .039) for a, b in cut], color, [uv(*p) for p in cut])
        p, q = point(i, .16), point(i+1, .16)
        a, b = face.at(x, y, front), face.at(xx, yy, front)
        c, d = face.at(*p, front), face.at(*q, front)
        face.lime.face((a, c, d, b), trim)
        face.lime.face((face.at(*point(i, -.042), .057), face.at(x, y, .057),
                        face.at(xx, yy, .057), face.at(*point(i+1, -.042), .057)), frame)
        face.lime.face((a, b, face.at(xx, yy, .037), face.at(x, y, .037)), tint(stone, .63))
        face.lime.face((face.at(*p), face.at(*q), d, c), trim)
        if key:
            face.lime.face((face.at(x, y, depth), face.at(*p, depth), c, a), stone)
            face.lime.face((b, d, face.at(*q, depth), face.at(xx, yy, depth)), stone)
    for x in (left-.08, right+.08):
        face.ledge(x-.08, x+.08, low, spring, depth, stone)
        face.ledge(x-.12, x+.12, spring-.093, spring+.006, .196, stone)
    face.ledge(left-.20, right+.20, low-.116, low+.009, .223, stone)


def aperture(face, center, width, low, high, tile, color, trim, level, classic,
             *, wall=None, arched=False):
    left, right = center-width*.5, center+width*.5
    if level >= 2 and wall is not None:
        shade_line(face, left-.16, right+.16, low-.087, .28, wall, .009, .49)
    if arched:
        arch(face, center, width, low, high, tile, color, trim)
        return
    face.panel(left, right, low, high, .039, color, tile)
    if level == 0:
        return
    face.panel(left-.095, right+.095, low-.06, high+.075, .017, tint(trim, .48))
    if level == 1:
        face.panel(left-.12, right+.12, low-.12, low, .055, trim)
        return
    face.ledge(left-.16, right+.16, low-.108, low+.006, .194, trim)
    if classic:
        face.ledge(left-.118, left+.008, low, high+.08, .141, trim)
        face.ledge(right-.008, right+.118, low, high+.08, .141, trim)
        face.ledge(left-.13, right+.13, high, high+.123, .151, trim)
        if level == 3:
            face.ledge(left-.205, right+.205, high+.12, high+.194, .217, tint(trim, .91))
            face.ledge(center-.115, center+.115, high-.055, high+.131, .182, trim)
            face.panel(left-.105, right+.105, high+.051, high+.123, .154, tint(trim, .72))
    elif wall is not None:
        # Splayed jambs for rendered villa walls or metal office frames.
        for outside, inside in ((left-.088, left+.006), (right+.088, right-.006)):
            face.lime.face((face.at(outside, low, .118), face.at(outside, high, .118),
                            face.at(inside, high, .038), face.at(inside, low, .038))
                           if outside < inside else
                           (face.at(inside, low, .038), face.at(inside, high, .038),
                            face.at(outside, high, .118), face.at(outside, low, .118)),
                           tint(trim, .71))
        face.ledge(left-.099, right+.099, high-.004, high+.075, .126, trim)


def apron(face, center, width, sill, stone, wall, carving):
    """Relieved spandrel and sill brackets for the principal floor."""
    half = width*.5-.115
    left, right = center-half, center+half
    face.panel(left, right, sill-.585, sill-.105, .04, tint(wall, .81))
    face.ledge(left-.043, right+.043, sill-.59, sill-.53, .079, stone)
    if carving:
        face.ledge(center-.199, center+.199, sill-.51, sill-.126, .074, tint(stone, .86))
        face.panel(center-.188, center+.188, sill-.502, sill-.131, .079, stone,
                   ('accent', 6+carving%2))
    for x in (left, right):
        face.ledge(x-.073, x+.073, sill-.527, sill-.107, .103, stone)
        face.ledge(x-.087, x+.087, sill-.239, sill-.11, .169, stone)


def shutters(face, center, width, low, high, pitch, variant):
    wing = min(width*.42, (pitch-width)*.5-.187)
    if wing < .298:
        return
    for left in (center-width*.5-wing-.103, center+width*.5+.103):
        face.ledge(left, left+wing, low+.042, high-.023, .089, '3f413e', inset=.01)
        face.panel(left+.009, left+wing-.009, low+.052, high-.037, .097, WHITE,
                   ('accent', variant))

def porch(face, middle, width, ground, head, trim, steel, space, pitch):
    """Entry fittings stay inside the frontage, clear of the pavement."""
    right = middle+width*.5
    if pitch > width+.84:
        x = right+.24
        face.ledge(x-.079, x+.079, ground+1.25, ground+1.53, .125, steel)
        face.panel(x-.049, x+.049, ground+1.39, ground+1.50, .14, 'b8b2a1')
        face.ledge(x-.026, x+.026, ground+1.30, ground+1.34, .156, 'c5ae6a')
        # A frosted lens in a dark wall light, without a runtime light.
        face.ledge(x-.091, x+.091, ground+1.9, ground+2.19, .145, steel)
        face.ledge(x-.064, x+.064, ground+1.94, ground+2.15, .175, 'eee1b9')
    high = max(ground+2.92, head+.29)
    if space > high+.25 and pitch > width+.7:
        left = middle-width*.5
        face.ledge(left-.27, right+.27, high-.067, high+.032, .81, steel)
        face.ledge(left-.225, right+.225, high-.11, high-.067, .764, trim)
        for x in (left-.14, right+.14):
            face.ledge(x-.053, x+.053, high-.21, high-.11, .234, trim)
            brace = Wall(face.xz(x, .108), face.xz(x, .58), face.batches)
            for side in (-.029, .029):
                corners = (brace.at(0, high-.398, side), brace.at(0, high-.106, side),
                           brace.at(brace.length, high-.106, side))
                face.lime.face(corners if side > 0 else corners[::-1], steel)


def garden_front(face, center, entry, bottom, base, eaves):
    """A recessed exterior door under a wall-bracketed porch, clear at grade."""
    sill, head = entry.sill, entry.sill+2.16
    half = entry.door_width/2
    left, right = center-half, center+half
    recess = -.11
    at = face.at

    # Cut the plaster and model the jambs. The closed door backs the recess.
    face.openings.append((left, right, sill, head))
    dado = base+.37
    stone = tint(entry.trim, .72)
    face.band(bottom, dado, 0, tint(entry.plaster, .75), bottom=tint(entry.plaster, .59))
    face.band(dado, eaves, 0, entry.plaster, bottom=tint(entry.plaster, .93))
    face.band(dado-.04, dado+.016, .018, stone)
    face.panel(left, right, sill, head, recess, WHITE, ('door', entry.door_tile))
    jamb = tint(entry.trim, .79)
    for x, reverse in ((left, False), (right, True)):
        corners = (at(x, sill), at(x, sill, recess), at(x, head, recess), at(x, head))
        face.lime.face(corners[::-1] if reverse else corners, jamb)
        trim_x = x+(.047 if reverse else -.047)
        face.ledge(trim_x-.047, trim_x+.047, sill, head+.083, .083, entry.trim)
    face.lime.face((at(left, head, recess), at(left, head),
                    at(right, head), at(right, head, recess)), jamb)
    face.ledge(left-.097, right+.097, head, head+.088, .09, entry.trim)
    face.ledge(center-.68, center+.68, sill-.28, sill, .18, stone, inset=recess)

    # The gutter and downpipe hug the wall. The porch has wall
    # brackets and leaves the space between the sill and its cap unobstructed.
    shade_line(face, .045, face.length-.045, eaves-.11, .26, entry.plaster, strength=.72)
    face.ledge(.045, face.length-.045, eaves-.16, eaves-.071, .122, entry.trim)
    face.ledge(.045, face.length-.045, eaves-.072, eaves, .158, entry.metal)
    x = face.length-.27 if center < face.length/2 else .27
    face.ledge(x-.034, x+.034, bottom, eaves-.038, .103, entry.metal, inset=.028)
    for y in (dado+.21, eaves-.55):
        face.ledge(x-.042, x+.042, y-.022, y+.022, .109, tint(entry.metal, .76), inset=.019)
    porch(face, center, entry.door_width, sill, head, entry.trim, entry.metal, eaves, 2.8)


def choose_style(record, shape, chain, rng):
    area = shape.area
    height = record['height']
    if record['id'] == MALL:
        return 'mall', height
    if not height:
        if area < 60:
            height = rng.uniform(2.78, 3.25)
        elif area < 240:
            height = rng.choice((6.3, 7.6, 8.3, 10.1))
        else:
            height = rng.choice((8.2, 11.2, 14.3))
    if area < 65 and height <= 5:
        return 'garage', height
    if (area > 600 and height < 9) or (area > 7100 and shape.centroid.x > 0):
        return 'workshop', height
    if area > 2100 or (area > 750 and 230 < chain < 1420 and rng.random() < .39):
        return 'office', height
    if chain < 1180 and height >= 11:
        return 'period', height
    if height < 12:
        return 'villa', height
    return 'flats', height


@dataclass(frozen=True)
class Bay:
    center: float
    width: float
    ground: float
    index: int
    count: int
    entry: str
    shop: int


class Building:
    def __init__(self, record, shape, parts, city, batches, *, palace_front=True,
                 surveyed_fronts=True, radlicka_front=True):
        self.city, self.batches = city, batches
        self.shape = shape
        # Way 1375645462 records only a building outline. The small-volume
        # garage template fits the shell, but its vehicle openings are unverified.
        self.plain_outbuilding = record['id'] == '35185747734294'
        self.stair_entry = record['id'] == '35184422304426'
        self.bank_sills = BANK_SILLS.get(record['id'])
        self.domovy = record['id'] == DOMOVY
        self.arcade = record['id'] == ARCADE
        self.fotografie = record['id'] == FOTOGRAFIE
        self.eatery = EATERIES.get(record['id'], {})
        self.cases = record['id'] == EATERY_CASES
        self.stefanikova = RETURN.get(record['id'])
        self.turn = None
        self.decor = random.Random(int(record['id'])+404)
        self.corner = record['id'] == CORNER
        self.stroupeznickeho = record['id'] == streetfront.KEY
        self.konvarce_terrace = record['id'] == hill_frontage.KEY
        self.parts = parts
        self.rng = rng = random.Random(int(record['id']))
        # A separate stream keeps entries and their paths fixed if the
        # decorating pass adds visual variations to the windows.
        self.layout = random.Random(int(record['id'])+41)
        self.details = random.Random(int(record['id'])+90)
        self.ornate = self.details.randrange(4)
        # Survey/garages.csv confirms use only. Keep the existing site plan
        # (garage flag, heights, entrance_paths and garden clearances) intact.
        self.mapped_garage = record['id'] in garages()
        self.open_bay = self.mapped_garage and record['id'] == hill_garage.TARGET
        self.garage_roof = GARAGE_ROOFS.get(record['id']) if self.mapped_garage else None
        self.survey = style_for(record['id'])
        if self.survey:
            city.stats['surveyed facades'] += 1
        if 'height_m' in self.survey:
            record = {**record, 'height': self.survey['height_m']}
        elif 'floors' in self.survey and not record['height']:
            record = {**record, 'height': self.survey['floors']*3.1 + 1.5}
        self.chain = city.route.project(shape.centroid)
        self.distance = shape.distance(city.route)
        self.style, self.height = choose_style(record, shape, self.chain, rng)
        self.modern = self.style in ('office', 'mall', 'workshop')
        self.period = self.style == 'period'
        self.garage = self.style == 'garage'
        self.walls = (rng.choice(('d6d5ca', 'c5c6c2', 'c1bdb5', 'baafa4', 'b2bec0'))
                      if self.modern else rng.choice(TINTS))
        if self.arcade:
            self.walls = 'd3bd99'
        elif self.garage or self.mapped_garage:
            self.walls = ('b8b7aa', 'ccc6b8', 'bbb2a3', 'cbc2ae')[self.ornate]
        if self.domovy:
            self.walls = DOMOVY_RENDER
            self.domovy_bays = []
        self.walls = self.survey.get('wall', self.walls)
        self.garden_frontage = GARDEN_FRONTAGES.get(record['id'])
        if self.garden_frontage:
            self.walls = self.garden_frontage.plaster
        self.trim = (rng.choice(('857f73', '555b5d', '5c6564')) if self.modern
                     else rng.choice(('eee0be', 'f6ead6', 'ead9bd', 'd4c0a3')))
        self.steel = rng.choice(('3c4441', '51443a', '485456', '414a49'))
        self.window = rng.choice((0, 4, 8, 12, 16) if self.period else (16, 20, 24, 28))
        self.balconies = not self.modern and not self.garage and rng.random() < .56
        # Sample long segments as well as corners. A low corner alone can miss
        # a dip on the street-facing wall. The plinth goes below every sample.
        boundary = segmentize(shape.boundary, 2.5)
        ground = np.array([p for ring in get_parts(boundary) for p in ring.coords])
        heights = elevation(*ground.T)
        self.base = float(np.median(heights))
        self.bottom = min(heights)-.61
        self.top = self.base+self.height
        if self.top < max(heights)+2.35:
            # Very steep sections are uncertain away from the mapped spine.
            # Raise the pad only when terrain would otherwise meet the roof.
            city.stats['raised pads'] += 1
            self.base += max(heights)+2.35-self.top
            self.top = self.base+self.height
        self.rise = 0
        # Use the map for volume only. Keep structural sections, observed
        # street fronts, explicit heights and garage layouts authoritative.
        hint = hillside_massing().get(record['id'], Massing()) if not parts else Massing()
        # Shape before the aerial roof file: it decides whether the bake draws hip or gable.
        self.mapped_shape = self.survey.get('roof_shape', hint.roof_shape)
        self.roof_shape = self.survey.get('roof_shape', model_roofs().get(record['id'], hint.roof_shape))
        self.attic = hint.roof_levels if self.roof_shape == hint.roof_shape else None
        pitched = (not (self.modern or self.garage)
                   and (self.period or (self.style == 'villa' and rng.random() < .86)
                        or rng.random() < .48))
        if self.roof_shape:
            pitched = self.roof_shape != 'flat'
        if pitched and not parts:
            _, span, _, _ = roof_frame(shape)
            self.rise = min(span*.49, self.height*.23, 3.75, self.top-max(heights)-2.34)
        self.eaves = self.top-self.rise
        stories = max(1, round((self.height-self.rise)/(3.42 if self.period else 3.14)))
        self.stories = 1 if self.garage else stories
        if 'floors' in self.survey:
            floors = self.survey['floors']
            if self.height >= floors*2.35:
                self.rise = min(self.rise, self.height-floors*2.35)
                self.eaves = self.top-self.rise
                self.stories = floors
        # Preserve the portal and porch dimensions from the site layout.
        portal_pitch = (self.eaves-self.base)/self.stories
        mapped_levels = (hint.levels and 'floors' not in self.survey
                         and self.eaves-self.base >= hint.levels*2.35)
        if mapped_levels:
            self.stories = hint.levels
            city.stats['mapped level counts'] += 1
        if self.rise and 'height_m' not in self.survey and (
                self.attic or self.roof_shape in ('mansard', 'pyramidal')):
            # Tile heights here follow 3*levels+2 and leave too little
            # room for a second roof storey. Keep the gutter and pad fixed.
            if self.attic:
                self.rise = max(self.rise, 3.25 if self.attic == 1 else 5.60)
            else:
                self.rise = max(self.rise, 3.45 if self.roof_shape == 'mansard' else 2.55)
            self.top = self.eaves+self.rise
            self.height = self.top-self.base
        self.pitch = (self.eaves-self.base)/self.stories
        self.parapet = self.roof_shape == 'flat' and self.stories == 1 and self.pitch > 4.3
        if self.chain < 1300 and self.stories > 1:
            # Shops and covered gateways have a taller ground floor.
            remaining = self.eaves-self.base - (self.stories-1)*2.65
            self.entry_pitch = max(self.pitch, min(3.98, remaining))
            self.pitch = (self.eaves-self.base-self.entry_pitch)/(self.stories-1)
        else:
            self.entry_pitch = self.pitch
        self.portal_pitch = portal_pitch if hint.levels else self.entry_pitch
        self.layout_height = self.height
        # A surveyed height_m stays authoritative over a model height.
        self.retopped = record['id'] in model_heights() and 'height_m' not in self.survey
        if self.retopped:
            top, eave = model_heights()[record['id']]
            # With a measured eave the storeys follow it. A mapped level count is not used.
            fixed = 'floors' in self.survey or self.garage or (eave is None and bool(mapped_levels))
            self.retop(top, eave, max(heights), fixed=fixed)
        self.entrances = 0
        self.cladding = self.rng.choice(('6a7779', '66564e', '595e5a', '637879'))
        self.primary = None
        # Plzeňská 23/2 and 232/4 share a flat roof profile and
        # a fifth upper row. No random draw, level or bay changes.
        self.shell = upper_shell.fit(self, record['id'])
        self.palace = palace.fit(self, record['id']) if palace_front else None
        self.radlicka = corner.fit(self, record['id']) if radlicka_front else None
        self.landmark = synagogue.fit(self, record['id']) if surveyed_fronts else None
        self.entrance = entrance.fit(self, record['id']) if surveyed_fronts else None
        if self.retopped and (parts or self.bespoke()):
            raise ValueError(f'{record["id"]} has a drawn front or mapped parts. Import no model height')

    def bespoke(self):
        """Fronts and fittings drawn for the tile geometry of this footprint."""
        return [name for name, on in (
            ('upper shell', self.shell), ('palace', self.palace), ('Radlická corner', self.radlicka),
            ('synagogue', self.landmark), ('Nový Smíchov entrance', self.entrance), ('Domovy', self.domovy),
            ('arcade', self.arcade), ('Fotografie', self.fotografie), ('eatery', self.eatery),
            ('eatery cases', self.cases), ('Štefánikova return', self.stefanikova), ('Anděl corner', self.corner),
            ('Stroupežnického front', self.stroupeznickeho), ('Na Konvářce terrace', self.konvarce_terrace),
            ('garden frontage', self.garden_frontage), ('bank sills', self.bank_sills),
            ('hill garage bay', self.open_bay), ('garage roof', self.garage_roof)) if on]

    def retop(self, height, eave, high_ground, *, fixed):
        """Model height import. Keep the pad, the style, every random draw and the ground
        storey. Without an eave, keep the roof rise and move the gutter and the roof by the
        change in height. With an eave, put the gutter at the measured eave and the roof
        from there to the measured top. Fit upper storeys up to the gutter with the storey
        rule above. A surveyed storey count and a garage keep their count, and so does a
        mapped one when there is no eave."""
        delta = height-self.height
        top, eaves = self.top+delta, self.eaves+delta
        stories = self.stories
        if eave is not None:
            eaves, rise = self.base+eave, height-eave
            if (rise > .5) != (self.rise > 0):
                raise ValueError(f'The model roof rises {rise:.1f} m and the generator roof '
                                 f'{self.rise:.1f} m. Decide the roof shape first')
            if eaves < high_ground+2.34:
                # The pitched-roof limit above: the gutter stays clear of the uphill ground.
                raise ValueError('The measured eave meets the uphill ground')
            if rise <= .5:
                top, rise = eaves, 0
        if top < high_ground+2.35 or eaves-self.base < (self.entry_pitch if stories > 1 else 0)+2.35:
            raise ValueError('A model height this low needs a pad or storey change')
        # The ground storey stays. A one-storey shell keeps its wall as the ground storey
        # only up to the 3.98 m shop limit used above.
        entry = self.entry_pitch if stories > 1 else min(self.entry_pitch, 3.98)
        if not fixed:
            # The storey rule above, applied to the walls between the gutter and the ground storey.
            upper = round((eaves-self.base-entry)/(3.42 if self.period else 3.14))
            stories = 1+max(1 if stories > 1 else 0, upper)
        if stories > 1:
            pitch = (eaves-self.base-entry)/(stories-1)
        else:
            pitch = entry = eaves-self.base
        if not 2.35 <= pitch <= 4.3:
            # 2.35 m is the lowest storey above. 4.3 m is where the parapet rule sees a tall shell.
            raise ValueError(f'{stories} storeys of {pitch:.2f} m. Decide the storey count first')
        self.height, self.top, self.eaves, self.stories = top-self.base, top, eaves, stories
        self.pitch, self.entry_pitch, self.rise = pitch, entry, top-eaves

    def level(self, floor):
        return (self.base+self.pitch*floor if floor <= 0 else
                self.base+self.entry_pitch+self.pitch*(floor-1))

    def returning(self, face):
        """The Štefánikova return, while the Plzeňská eatery table is in use."""
        return bool(self.stefanikova and self.eatery) and face is not None and face is self.turn

    def turn_bays(self, face):
        """(left, right, ground) of the glazed return bays. No random draws."""
        a, b = self.stefanikova['glazing']
        count = max(1, round((b-a)/2.74))
        pitch = (b-a)/count
        for k in range(count):
            left = a+k*pitch
            x, z = face.xz(left+pitch*.5, .1)
            yield left, left+pitch, float(elevation(np.array([x]), np.array([z]))[0])+.14

    def fascia_corner(self, face, start, end, ground, top):
        """Carry the dark fascia and its cap across the corner pier.

        Same heights and depths as modern_front(). A negative start reaches
        round the corner to close the outside angle between the two walls."""
        color = EATERY_TRIM
        cornice = top-(.094 if top-ground < 2.75 else .16)
        head = cornice-(.42 if top-ground < 2.75 else .64)
        adjoining = self.primary if face is self.turn else None
        face.ledge(start, end, head+.04, cornice, .135, tint(color, .86),
                   adjoining=adjoining, back=adjoining is not None)
        face.ledge(start-(.035 if start < 0 else 0), end, cornice, cornice+.06, .17, tint(color, .7),
                   adjoining=adjoining, back=adjoining is not None)

    def stefanikova_return(self, face, dining):
        """Glazing, fascia and closed profile corners on the Štefánikova return.

        The plaster, frieze, cornice, belts, pilaster and quoins come from
        exterior() at the front's finish. Here only the parts that need the
        corner: the glazed bays, and short blocks at U < 0 that close the
        outside angle of every horizontal ledge the front ends at its corner."""
        top = self.eaves
        bays = list(self.turn_bays(face))
        for k, (left, right, ground) in enumerate(bays):
            head = min(self.level(1)-.13, ground+3.89)
            room = SideDining(face, k) if dining and k in (0, 1, 3, 5) else None
            modern_front(face, left, right, ground, head, 8, False, None, secondary=bool(k % 2), room=room)
            if dining and room is None:
                dining_shade(face, left, right, head-.8, 1.1 if k == 2 else 1.8)
        left, _, ground = bays[0]
        self.fascia_corner(face, -.135, left-.04, ground, min(self.level(1)-.13, ground+3.89))
        trim = self.trim
        rows = [(top-.256, top-.222, .112, tint(trim, .82)), (top-.155, top-.103, .218, tint(trim, .91)),
                (top-.22, top-.06, .16, trim), (top-.081, top+.047, .25, self.steel)]
        for floor in (1,) if self.shell else (1, self.stories-1):
            y = self.level(floor)
            rows += [(y-.06, y+.118, .145, trim), (y+.087, y+.145, .208, tint(trim, .91)),
                     (y-.145, y-.078, .116, tint(trim, .74))]
        for low, high, depth, color in rows:
            face.ledge(-depth, 0, low, high, depth, color, adjoining=self.primary)
        self.city.stats['return bays'] += len(bays)

    def visible(self, face):
        m = Point(face.xz(face.length*.5))
        route = self.city.route
        target = route.interpolate(route.project(m))
        distance = m.distance(target)
        direction = ((target.x-m.x)*face.tz-(target.y-m.y)*face.tx)/max(.001, distance)
        prominent = distance < 34 and direction > .07
        secondary = distance < 65 or (self.distance < 10 and distance < 85)
        return (2 if prominent else 1 if secondary else 0), direction

    def finish_grade(self, face, grade, direction):
        # The camera looks past the route endpoint and along narrow returns.
        # Upgrade visible end walls here, without moving a single layout bay.
        x, z = face.xz(face.length*.5)
        if grade and -215 < x < 82 and -57 < z < 52 and direction > -.075:
            return 3
        return grade

    def garage_row(self, face, direction):
        # Long blank garage wall at 2768 m. Extra closed doors are
        # illustrative and create no additional paths, gates or collision.
        return (self.mapped_garage and self.garage and face is self.primary
                and face.length >= 8 and direction > .9)

    def garage_wall(self, face):
        """Steel coping and a side vent break up the exposed garage walls uphill."""
        top, w = self.eaves, face.length
        zinc = tint(self.steel, 1.24)
        # The coping's shade normally lies against a solid wall. Stop it
        # at the lintel on the open front so it never hangs in the doorway.
        fall = .19 if self.open_bay and face is self.primary else .36
        shade_line(face, 0, w, top-.068, fall, self.walls)
        face.ledge(0, w, top-.112, top+.012, .098, zinc)
        face.panel(0, w, top-.044, top-.018, .101, tint(zinc, 1.38))
        # Perpendicular walls are often the first surface visible as the car
        # climbs. Leave sides that can hold doors clear of electrical equipment.
        _, direction = self.visible(face)
        if self.mapped_garage and (self.garage_row(face, direction)
                                   or (not self.garage and direction > .13)):
            if len(self.city.tree.query(Point(face.xz(w*.5, .24)), predicate='within')):
                return
            # Keep side-wall utility boxes and vents out of the door run.
            face.ledge(0, w, top-.127, top-.069, .149, self.steel)
            face.panel(0, w, top-.092, top-.074, .152, tint(zinc, 1.42))
            if self.layout_height > 4:
                # A high strip of louvers breaks up the retained tall shells.
                n = max(1, round((w-.28)/3.08))
                pitch = (w-.38)/n
                if self.layout_height > 9:
                    # Long wall behind the hedge on Na Konvářce. Keep the
                    # existing portal clear between the concrete piers.
                    for i in range(n+1):
                        x = .19+i*pitch
                        face.ledge(x-.091, x+.091, self.bottom, top-.13, .093, tint(self.walls, .91))
                        face.panel(x+.091, x+.156, self.bottom, top-.13, .012, tint(self.walls, .67))
                        if i % 5 == 0 or i == n:
                            face.ledge(x-.056, x+.056, self.bottom, top-.11, .184, zinc, inset=.085)
                            for y in np.arange(top-.54, self.bottom, -2.34):
                                face.ledge(x-.071, x+.071, y-.037, y+.037, .197, self.steel)
                        if i < n:
                            # Clerestory panes below the beam. Reuse the office
                            # glazing, with deeper shade at the top of the frame.
                            a, b = x+.21, x+pitch-.21
                            face.panel(a-.065, b+.065, top-5.11, top-3.99, .021, self.steel)
                            face.panel(a, b, top-5.05, top-4.05, .045, 'b4bcbf',
                                       ('office', i % 2), bottom='dee1d4')
                            face.ledge(a-.09, b+.09, top-5.17, top-5.08, .148, zinc)
                            shade_line(face, a-.09, b+.09, top-5.17, .36, self.walls)
                    face.ledge(0, w, top-3.52, top-3.34, .133, tint(self.walls, .83))
                    shade_line(face, 0, w, top-3.52, .52, self.walls)
                for i in range(n):
                    x = .19+(i+.5)*pitch
                    face.panel(x-.85, x+.85, top-1.41, top-.66, .02,
                               WHITE, ('accent', 4))
                    face.ledge(x-.92, x+.92, top-1.49, top-1.41, .12, zinc)
                    shade_line(face, x-.92, x+.92, top-1.49, .39, self.walls)
            return
        # A plain utility wall can use the side-wall louvers and downpipe
        # even on its narrow street face. There are no doors to obstruct.
        if w < 4.38 or (w < 5.85 and direction > .13 and not self.plain_outbuilding) or self.distance > 32:
            return
        if len(self.city.tree.query(Point(face.xz(w*.5, .24)), predicate='within')):
            return
        for x in np.linspace(.15, w-.15, max(3, round(w/3)+1)):
            face.ledge(x-.086, x+.086, self.bottom, top-.113, .077, tint(self.walls, .91))
            face.panel(x+.078, x+.137, self.bottom, top-.127, .009, tint(self.walls, .67))
        for x in (.48, w*.5+.38):
            # A cast lintel and weather streaks beneath the louvers.
            shade_line(face, x, x+.82, top-.748, .67, tint(self.walls, .90), .019, .72)
            face.ledge(x-.04, x+.86, top-.82, top-.339, .044, '928b7d')
            face.panel(x, x+.82, top-.781, top-.38, .053, WHITE, ('accent', 4+self.ornate%2))
            face.ledge(x-.065, x+.89, top-.34, top-.289, .109, zinc)
        face.ledge(w-.38, w-.26, self.bottom, top-.019, .168, zinc, inset=.04)
        for y in (top-.37, top-2.29):
            face.ledge(w-.393, w-.247, y-.034, y+.034, .183, tint(zinc, .68))
        if self.ornate > 1:
            x = w-.94
            face.ledge(x-.027, x+.027, self.bottom, top-1.71, .101, zinc)
            face.ledge(x-.224, x+.224, top-1.71, top-1.168, .151, '646965')
            face.panel(x-.206, x+.206, top-1.683, top-1.181, .157, 'a3a498')
            face.panel(x-.127, x+.127, top-1.392, top-1.254, .164, '343937')
            face.ledge(x-.11, x+.11, top-1.57, top-1.532, .186, '696d67')

    def frieze(self, face, top):
        """Stepped cornice and cornice-supported dentils on street-facing walls."""
        w = face.length
        shade_line(face, 0, w, top-.165, .38, self.walls, strength=.39)
        face.ledge(0, w, top-.256, top-.222, .112, tint(self.trim, .82))
        face.ledge(0, w, top-.155, top-.103, .218, tint(self.trim, .91))
        if (self.period or self.arcade) and not self.shell:
            for x in np.linspace(.22, w-.22, max(2, round(w/.55))):
                face.ledge(x-.077, x+.077, top-.365, top-.202, .143, self.trim)

    def exterior(self, face, grade):
        w = face.length
        top = self.eaves
        # Slight contact darkening at the pavement line. The gradient is
        # continuous on adjoining segments at the same elevation.
        base = min(top-.22, self.base+.61)
        foot = tint(self.walls, .66 if self.period or self.garage else .73)
        face.band(self.bottom, base, 0, foot, bottom=tint(foot, .58))
        dado = min(self.level(1)-.05, top)
        eatery = bool(self.eatery) and face is self.primary
        turn = self.returning(face)
        if turn and self.stories > 1:
            # The dark cladding follows the glazing round the Štefánikova
            # corner, then plain render continues to the neighbour.
            end = self.stefanikova['glazing'][1]+.33
            face.band(base, dado, 0, tint(EATERY_TRIM, 1.25), bottom=EATERY_TRIM, end=end)
            face.panel(end, w, base, dado, 0, self.walls, bottom=tint(self.walls, .84))
            face.panel(0, w, dado, top, 0, self.walls, bottom=tint(self.walls, .92))
        elif eatery and grade >= 2 and self.stories > 1:
            # Plzeňská 23/2 and 232/4: dark cladding between the shop glazing.
            face.band(base, dado, 0, tint(EATERY_TRIM, 1.25), bottom=EATERY_TRIM)
            face.panel(0, w, dado, top, 0, self.walls, bottom=tint(self.walls, .92))
        elif grade >= 2 and (self.period or self.arcade) and self.stories > 1:
            # Heavier stone at the pavement, softer plaster above the belt course.
            face.band(base, dado, 0, tint(self.trim, .91), bottom=tint(self.trim, .72))
            face.panel(0, w, dado, top, 0, self.walls, bottom=tint(self.walls, .92))
        else:
            face.panel(0, w, base, top, 0, self.walls, bottom=tint(self.walls, .84))
        if w < .6 or not grade:
            return
        if self.garage or self.mapped_garage:
            self.garage_wall(face)
            return
        if grade >= 2:
            if grade == 3 and w > 2:
                self.frieze(face, top)
            else:
                shade_line(face, 0, w, top-.162, .34, self.walls)
            face.band(base-.073, base+.035, .012, tint(self.trim, .86))
            face.ledge(0, w, top-.22, top-.06, .16, self.trim)
            face.ledge(0, w, top-.081, top+.047, .25, self.steel)
            if w > 4 and not self.modern:
                x = w-.19
                face.ledge(x-.053, x+.053, self.bottom, top-.05, .159, self.steel, inset=.048)
                for j in range(1, self.stories):
                    y = self.level(j)
                    face.ledge(x-.07, x+.07, y-.04, y+.04, .172, tint(self.steel, .67))
            if (self.period or self.arcade) and w > 5:
                for x in (.05, w-.43):
                    face.ledge(x, x+.38, self.base-.17, dado if self.shell else top-.12, .083,
                               tint(self.trim, .94))
                for i in range(1, 0 if eatery or turn else min(12, int((self.entry_pitch-.18)/.36))):
                    y = self.base+.20+i*.36
                    face.band(y, y+.023, .014, tint(self.trim, .50))
                    if grade == 3:
                        face.band(y+.023, y+.049, .015, self.trim)
                if grade != 3 and self.ornate in (1, 3):
                    count = round(w/.63)
                    for x in np.linspace(.53, w-.53, count):
                        face.ledge(x-.087, x+.087, top-.35, top-.192, .136, self.trim)
                if self.ornate in (2, 3) or self.corner:
                    for y in np.arange(self.base+.68, dado if self.shell else top-.61, .46):
                        for x in (.035, w-.452):
                            face.ledge(x, x+.417, y, y+.39, .105, self.trim)
        else:
            face.panel(0, w, top-.21, top, .074, self.trim)
        if self.parapet and grade >= 2:
            # A pale projecting fascia above the single line of windows.
            y = self.base+3.55
            shade_line(face, 0, w, y-.092, .28, self.walls)
            face.ledge(0, w, y-.092, y+.10, .184, self.trim)
            face.ledge(0, w, y+.10, y+.154, .203, self.steel)
        if self.domovy:
            return  # Keep plinth and coping, omit the curtain-wall grid.
        if self.modern and w > 4.2:
            count = round(w/4.2)
            for i in range(1, count):
                x = w*i/count
                face.panel(x-.048, x+.048, base, top, .023, self.cladding)
        for floor in range(1, self.stories):
            y = self.level(floor)
            if self.modern:
                face.panel(0, w, y-.22, y+.13, .029, self.cladding)
            elif self.shell and floor > 1:
                continue  # plain render above the first-floor belt (Plzenska/upper_shell.py)
            elif (self.period or self.arcade) and grade >= 2 and floor in (1, self.stories-1):
                base_tone = tint(self.trim, .89) if floor == 1 else tint(self.walls, .96)
                shade_line(face, 0, w, y-.056, .28, base_tone)
                face.ledge(0, w, y-.06, y+.118, .145, self.trim)
                face.ledge(0, w, y+.087, y+.145, .208, tint(self.trim, .91))
                if grade == 3:
                    face.ledge(0, w, y-.145, y-.078, .116, tint(self.trim, .74))
            elif grade >= 2 or self.period:
                face.panel(0, w, y-.055, y+.046, .022, tint(self.walls, 1.17))

    def bays(self, face, grade, direction, start, end, extra=False, *, closed_row=False):
        w = face.length
        if self.plain_outbuilding or w < 1.72:
            return
        rng = self.layout
        factory = self.style == 'workshop'
        common = 4.15 if self.modern else 2.86 if self.period else 3.08
        count = max(1, round((w-.28)/common))
        margin = .47 if self.period and grade and w > 5 else .19
        if face is self.primary and 'bays' in self.survey:
            if (w-2*margin)/self.survey['bays'] >= 1.35:
                count = self.survey['bays']
        pitch = (w-2*margin)/count
        retail = (not extra and grade == 2 and direction > .34 and self.layout_height >= 8
                  and (self.chain < 520 or (self.chain < 1300 and rng.random() < .30)))
        business = rng.randrange(len(SHOPS))
        stocks = rng.choice((2, 3)) if self.style != 'mall' else 4
        door = count//2 if rng.random() > .47 else 0
        if retail and count >= 5:
            door = min(count-2, stocks)
        centers = (np.arange(count)+.5)*pitch+margin
        x, z = face.xz(centers, .1)
        grades = elevation(x, z)+.14 if not extra else np.full(count, start)
        for i, (middle, ground) in enumerate(zip(centers, grades)):
            middle = float(middle)
            # Avoid apertures on shared walls and in very narrow return corners.
            if len(self.city.tree.query(Point(face.xz(middle, .23)), predicate='within')):
                self.city.stats['blocked bays'] += 1
                continue
            if closed_row:
                yield Bay(middle, pitch, ground, i, count, '', -1)
                continue
            if self.garage:
                if direction > .13 and pitch > 1.8 and w < 5.85 and self.eaves-ground > 1.88:
                    yield Bay(middle, pitch, ground, i, count, 'garage', -1)
                continue
            store = (retail and pitch >= 2.01 and self.level(1)-ground > 2.91
                     and (i != door or count < 5))
            if store:
                entrance = i % stocks == 0 or i == door+1 and count >= 5
                yield Bay(middle, pitch, ground, i, count, 'shop' if entrance else '', business)
                if (i+1) % stocks == 0:
                    business = (business+rng.randint(1, 15)) % 16
                continue
            is_door = (not extra and not store and grade and direction > .13 and i == door
                       and pitch > 1.49 and self.entrances < 3 and end-ground > 2.5)
            if is_door:
                self.entrances += 1
                entry = 'door'
            elif (factory and not extra and direction > .12 and pitch > 2.6
                  and grade and i % 3 == 0 and self.eaves-ground > 1.88):
                entry = 'garage'
            else:
                entry = ''
            yield Bay(middle, pitch, ground, i, count, entry, -1)

    def door_size(self, bay, end, landmark):
        width = min(bay.width-.34, 1.53 if self.period else 1.25)
        cap = 3.04 if landmark else 2.63
        height = min(cap, max(2.11, self.portal_pitch*.79), end-bay.ground-.21)
        return width, height

    def windows(self, face, grade, direction, start, end, extra=False, *, garden_door=None):
        rng = self.rng
        balcony_bay = rng.randrange(2)
        garage_style = rng.randrange(8)
        craft = 2 if garden_door is not None else self.finish_grade(face, grade, direction)
        trim = self.garden_frontage.trim if garden_door is not None else self.trim
        landmark = craft == 3 and (self.period or self.arcade)
        row = self.garage_row(face, direction)
        for bay in self.bays(face, grade, direction, start, end, extra, closed_row=row):
            middle, pitch, ground = bay.center, bay.width, bay.ground
            i, count = bay.index, bay.count
            if self.mapped_garage:
                if (bay.entry or row) and not extra:
                    self.mapped_door(face, bay, (garage_style + i*3) % 8)
                elif not extra and direction > .13 and 4 < self.layout_height <= 9 and pitch > 2.4:
                    # High, narrow daylight screens beside the workshop doors.
                    x = middle
                    y = ground+1.65
                    face.panel(x-.93, x+.93, y, y+.54, .021, self.steel)
                    face.panel(x-.88, x+.88, y+.05, y+.49, .04, 'c6cccc', ('office', 1))
                    face.ledge(x-.97, x+.97, y-.05, y+.02, .137, self.steel)
                    shade_line(face, x-.97, x+.97, y-.05, .28, self.walls)
                continue
            store = bay.shop >= 0
            is_door = bay.entry in ('door', 'garage')
            if store:
                top = min(self.level(1)-.13, ground+3.89)
                # The eatery table only replaces art. The seeded bay, door and
                # its random draws stay exactly as before.
                eatery = self.eatery.get(i) if face is self.primary else None
                style, lettering = eatery or (bay.shop, None)
                display = None
                if face is self.primary:
                    if self.cases and (i, bay.shop) in ((3, 6), (4, 5), (5, 5)):
                        display = i
                    if self.fotografie and i == FOTOGRAFIE_BAY and not extra:
                        if bay.shop != 4 or bay.entry != 'shop':
                            raise ValueError('Recheck the Fotografie display and door against the seeded bay')
                        display = FOTOGRAFIE_CASE
                shopfront(face, middle-pitch/2, middle+pitch/2, ground, top, style,
                          bay.entry == 'shop',
                          not eatery and (bay.shop % 3 == 0 or bay.shop == 1 and i % 2 == 1), rng,
                          secondary=bool(i % 2),
                          display_case=display,
                          eatery=bool(eatery), lettering=lettering)
                if eatery and i == count-1 and self.returning(self.turn):
                    self.fascia_corner(face, middle+pitch/2+.04, face.length, ground, top)
                self.city.stats['shop bays'] += 1
            if bay.entry == 'door':
                width, door_height = self.door_size(bay, end, landmark)
                texture = rng.randrange(8, 16) if self.modern else rng.randrange(8)
                aperture(face, middle, width, ground, ground+door_height, ('door', texture),
                         WHITE, self.trim, min(2, craft), True,
                         arched=landmark and pitch > width+.56 and self.level(1)-ground > 3.26)
                face.ledge(middle-width*.5-.19, middle+width*.5+.19, ground-.33, ground+.014,
                           .242, 'ab9e8a')
                if craft >= 2:
                    porch(face, middle, width, ground, ground+door_height, self.trim, self.steel,
                          min(self.base+self.portal_pitch+.32, self.eaves-.18), pitch)
            elif bay.entry == 'garage':
                width = min(3.12, pitch*.98) if self.garage else min(3.29, pitch-.22)
                self.garage_bay(face, middle, width, ground, garage_style)
                if self.garage:
                    continue
            rows = max(1, round((end-start)/self.pitch)) if extra else self.stories
            floor_step = (end-start)/rows
            if floor_step < 1.24:
                continue
            first = (0 if extra else 1 if store or is_door else
                     min(0, math.floor((ground-start+.75)/self.pitch)))
            for floor in range(first, rows):
                if extra:
                    y = start+floor*floor_step
                else:
                    y = self.level(floor)
                    floor_step = self.level(floor+1)-y
                    if floor == 0 and self.parapet:
                        floor_step = 3.55
                if is_door and y < ground+2.35:
                    continue
                if y+floor_step < ground+.99:
                    continue
                broad = self.modern and pitch > 2.1
                width = min(pitch*(.92 if broad else .63),
                            4.75 if broad else 1.49 if self.period else 1.70)
                rail = (grade == 2 and self.balconies and not extra and floor in (1, 2, 3)
                        and floor < rows-1 and count >= 3 and i % 3 == balcony_bay
                        and pitch > 2.15 and y-ground > 2.91)
                principal = (landmark and not extra and floor == 1 and count >= 5 and pitch > 2.29
                             and (self.corner or self.arcade) and i in (1, count-2))
                rail = rail or principal
                low = max(ground+.37, y+(.12 if rail else .34 if broad else min(.82, floor_step*.29)))
                high = min(y+floor_step-(.3 if broad else .49), end-.28)
                if high-low < .63:
                    continue
                if not rail:
                    low = max(low, high-(2.56 if broad else 2.13))
                tinting = rng.randrange(224, 256)
                glass_tint = (tinting, tinting, min(255, tinting+4))
                if broad:
                    band = min(6, max(0, round((y-self.base)/self.height*7)))
                    tile = ('office', band+rng.randrange(2))
                else:
                    tile = ('window', self.window+rng.randrange(4))
                # Replace one ground-floor window after the seeded draws so
                # every later window and the roof retain their original choices.
                if garden_door is not None and abs(middle-garden_door) < .02:
                    continue
                # HouseEntries fits the middle bay on the north wall. Skip
                # after the draws so all other panes and the roof keep their tint.
                if (self.stair_entry and not extra and floor == 0 and i == 1 and
                        (round(face.x, 3), round(face.z, 3)) == (-6.367, -1936.794)):
                    continue
                detail = 3 if craft >= 2 and floor in (1, 2) else min(craft, 2)
                if self.arcade and not extra and floor == 0 and grade == 2 and direction > .7:
                    # A camera shop, café and florist share the stepped block's
                    # shallow ground floor and its single original portal.
                    style = 4 if i < 3 else 0 if i < 7 else 3
                    shopfront(face, middle-pitch/2, middle+pitch/2, ground, self.level(1)-.14,
                              style, False, i in (4, 6, 8), rng, marquee=i in (1, 5, 7),
                              blade=i in (0, 4), secondary=bool(i % 2),
                              display_case=i if face is self.primary and style == 4 else None)
                    self.city.stats['display bays'] += 1
                    continue
                arched = (landmark and not extra and floor == 0 and pitch > width+.54
                          and high-low > 1.74)
                if arched:
                    self.city.stats['arched windows'] += 1
                    width = min(width+.24, pitch-.51)
                    high += .068
                if landmark:
                    dark = (floor == 1 and not extra) if self.arcade else self.window >= 12
                    tile = ('window', self.decor.randrange(12, 20) if dark else self.decor.randrange(12))
                wall = tint(self.walls, .94)
                if not extra and floor == 0:
                    wall = tint(self.trim, .76) if self.period or self.arcade else tint(self.walls, .84)
                if arched and self.corner:
                    # The corner bookshop continues into arched street displays.
                    tile = ('shop', (2 if i < count//2 else 13) + 16*(i % 2))
                    low = ground+.38
                    wall = tint(self.walls, .53)
                    if i == 0:
                        blade_sign(face, middle-width*.5-.24, high-.04, 2)
                    self.city.stats['display bays'] += 1
                if not extra and floor == 0 and self.returning(face):
                    a, b = self.stefanikova['glazing']
                    if a-.2 < middle < b+.2:
                        continue  # the glazed return replaces this window
                if self.domovy and broad:
                    # Keep all seeded layout and tint draws above: later doors
                    # and the roof depend on them. Domovy draws the sashes.
                    self.domovy_bays.append((face, middle-width/2, middle+width/2, low, high))
                    continue
                corner = (not extra and face is self.primary and self.returning(self.turn)
                          and i == self.stefanikova['stack'] % count
                          and floor in self.stefanikova['balconies'])
                if corner:
                    low = y+.12  # a balcony door, as the rail windows above
                aperture(face, middle, width, low, high, tile, glass_tint, trim,
                         detail, (self.period or self.arcade) and not (self.shell and floor >= 1),
                         wall=wall, arched=arched)
                if self.shell and not extra and floor == rows-1:
                    self.shell_rows.append((face, i, count, middle, pitch, width, tile, wall))
                if garden_door is not None and floor == 0:
                    for box in self.garden_frontage.boxes:
                        if i == box.bay:
                            garden_window_box(face, middle, low+.006, box)
                            self.city.stats['garden window boxes'] += 1
                if corner:
                    # Across the whole bay beside the Štefánikova corner, as
                    # photographed (Plzenska/README.md, tasks 83–85).
                    right = min(middle+pitch/2, face.length-self.stefanikova['corner'])
                    balcony(face, 2*middle-right+.14, right-.14, y+.04, self.trim, self.steel)
                    self.city.stats['balconies'] += 1
                if (self.period and detail == 3 and floor == 1 and not extra and not self.shell
                        and (self.ornate in (1, 2) or landmark and i % 2 == 0)):
                    pediment(face, middle, width, high+.192, self.trim)
                if (landmark and floor in (1, 2) and not extra and not rail and low-y > .69
                        and not self.shell):
                    apron(face, middle, width, low, self.trim, self.walls,
                          1+i%2 if floor == 1 else 0)
                if (self.style == 'villa' and not self.arcade and craft >= 2 and not rail
                        and self.ornate in (1, 3) and high-low > 1):
                    shutters(face, middle, width, low, high, pitch, self.window//4 % 4)
                if broad and craft == 3 and pitch-width > .17:
                    x = middle-width*.5-.058
                    face.ledge(x-.045, x+.045, y+.006, y+floor_step, .206, self.cladding)
                if rail:
                    balcony(face, middle-width/2, middle+width/2, y+.04, self.trim, self.steel)
                    self.city.stats['balconies'] += 1
                elif (grade == 2 and not self.modern and not arched and self.details.random() < .19):
                    planter(face, middle, width, low+.006, self.details,
                            close=craft == 3 and floor <= 2 and not extra)
                    self.city.stats['planters'] += 1
                self.city.stats['windows'] += 1

    def bank_sill(self, face, left, right, ends, low, depth):
        """Pitch the sill across the grass bank, keeping the shutter rails square."""
        y0, y1 = ends
        at = face.at
        a, b = at(left, y0, depth), at(right, y1, depth)
        c, d = at(left, y0), at(right, y1)
        e, f = at(left, y0-.18, depth), at(right, y1-.18, depth)
        stone = '908980'
        face.lime.face((e, a, b, f), stone)
        face.lime.face((c, d, b, a), stone)
        face.lime.face((at(left, y0-.18), c, a, e), stone)
        face.lime.face((f, b, d, at(right, y1-.18)), stone)
        # Folded metal kick plate and recessed bottom seal between the
        # sloping concrete and the level lower edge of the shutter.
        face.lime.face((at(left, y0, .034), at(left, low+.012, .034),
                        at(right, low+.012, .034), at(right, y1, .034)),
                       tint(self.steel, 1.24), bottom=tint(self.steel, .68))
        face.lime.face((at(left, y0, .037), at(left, y0+.028, .037),
                        at(right, y1+.028, .037), at(right, y1, .037)), tint(self.steel, .57))

    def mapped_door(self, face, bay, style):
        """Illustrative steel doors. All relief stays within the old 225 mm sill."""
        paint = ('b5dbcd', 'fcf3ee', 'effbfe', 'fef1ed', 'ebf3ff', 'bcd4df', 'f0c1ae', 'f0f4ff')[style]
        if self.open_bay and face is self.primary:
            from HillGarage.bay import draw
            draw(self, face, bay, paint)
            self.city.stats['garage doors'] += 1
            self.city.stats['mapped garage doors'] += 1
            self.city.stats['open garage bays'] += 1
            return
        ends = self.bank_sills[bay.index] if self.bank_sills and face is self.primary else None
        low = max(ends)+.045 if ends else bay.ground
        high = min(low+2.42, self.eaves-.27)
        half = min(1.56, bay.width*.5-.12)
        left, right = bay.center-half, bay.center+half
        frame = tint(self.walls, 1.09 if self.ornate % 2 else .93)
        zinc = tint(self.steel, 1.48)
        # Painted channels in a dark reveal, with separate cast jambs,
        # a lintel and a folded drip cap. Leave clearance between neighbours.
        face.panel(left-.066, right+.066, low, high+.06, .018, tint(self.steel, .49))
        face.panel(left, right, low, high, .033, paint, ('garage', style), bottom=tint(paint, .75))
        for x in (left-.073, right+.073):
            face.ledge(x-.043, x+.043, low+.36, high, .145, frame)
            foot = min(ends)-.18 if ends else low-.26
            face.ledge(x-.043, x+.043, foot, low+.36, .151, tint(frame, .68))
        face.ledge(left-.116, right+.116, high, high+.087, .151, frame)
        face.ledge(left-.116, right+.116, high+.087, high+.121, .193, zinc)
        sill = .225 if bay.entry else .143
        if ends:
            self.bank_sill(face, left, right, ends, low, sill)
        else:
            face.ledge(left-.04, right+.04, low-.31, low+.012, sill, '908980')
        face.panel(left, right, low+.012, low+.069, .04, self.steel)
        if style % 3 == 0:
            # Two hinged leaves with iron straps.
            for x in (left, right-.244):
                for y in (low+.22, high-.19):
                    face.ledge(x, x+.244, y-.03, y+.03, .062, self.steel, inset=.033)
        else:
            # Box-section rails shade the edges of the rolling shutters.
            for x in (left, right-.036):
                face.ledge(x, x+.036, low+.012, high, .071, self.steel, inset=.033)
        y = low+.38*(high-low)
        face.ledge(bay.center-.114, bay.center+.114, y-.018, y+.018, .096, zinc, inset=.034)
        if self.eaves-high > 3 and self.layout_height <= 9:
            # A short overhang and downspout beside the taller openings.
            shade_line(face, left-.12, right+.12, high+.42, .25, self.walls)
            face.ledge(left-.12, right+.12, high+.42, high+.57, .164, frame)
            x = bay.center-bay.width*.5-.07
            face.ledge(x-.054, x+.054, self.bottom, self.eaves-.13, .155, zinc)
            for y in (high-.15, low+.33):
                face.ledge(x-.066, x+.066, y-.038, y+.038, .166, self.steel)
        self.city.stats['garage doors'] += 1
        self.city.stats['mapped garage doors'] += 1

    def garage_bay(self, face, middle, width, ground, style):
        high = min(ground+2.42, self.eaves-.13)
        if high-ground > 1.75:
            aperture(face, middle, width, ground, high, ('garage', style), WHITE, self.trim, 2, False)
            left, right = middle-width*.5, middle+width*.5
            face.ledge(left-.095, left, ground-.30, high, .107, self.trim)
            face.ledge(right, right+.095, ground-.30, high, .107, self.trim)
            face.ledge(left-.095, right+.095, high, high+.12, .133, self.trim)
            face.ledge(left-.064, right+.064, ground-.24, ground+.015, .225, '908980')
            self.city.stats['garage doors'] += 1


    def descriptors(self):
        faces = [Wall(a, b, self.batches) for a, b in edges(self.shape)]
        descriptors = [(face, *self.visible(face)) for face in faces]
        self.primary = max(descriptors, key=lambda x: (x[1], x[0].length*max(0, x[2])))[0]
        if self.stefanikova or (self.shell and self.shell['turn']):
            # The wall that leaves the front's far corner, along Štefánikova.
            self.turn = faces[(faces.index(self.primary)+1) % len(faces)]
        return descriptors

    def regular_walls(self):
        # Keep the actual exterior for layout queries, including the walls
        # drawn by the palace, the Radlická corner and the synagogue.
        for face, grade, direction in self.descriptors():
            if self.palace and palace.owns(self.palace, face):
                continue
            if self.radlicka and corner.owns(self.radlicka, face):
                continue
            if self.landmark and synagogue.owns(self.landmark, face):
                continue
            yield face, grade, direction

    def bake(self, *, dining=True):
        if self.konvarce_terrace:
            hill_frontage.build(self, sys.modules[__name__])
            return
        frontage = streetfront.fit(self, sys.modules[__name__]) if self.stroupeznickeho else {}
        if self.stefanikova and self.eatery and self.stefanikova.get('render'):
            # Both photographs show a warmer beige render than the seeded
            # tint. Set after every draw, so no random stream moves.
            self.walls = self.stefanikova['render']
        for face, grade, direction in self.regular_walls():
            if (face.x, face.z) in frontage or (self.entrance and entrance.owns(self.entrance, face)):
                # Consume the same layout and detail draws so the other
                # 38 mall walls retain their existing bays and finishes.
                face = entrance.scratch(face)
            if self.garden_frontage:
                center = self.garden_frontage.along(face)
                if center is not None:
                    garden_front(face, center, self.garden_frontage, self.bottom, self.base, self.eaves)
                    self.windows(face, grade, direction, self.base, self.eaves, garden_door=center)
                    continue
            # On the two display walls, gather the openings in the regular bay
            # pass before drawing the plaster. Never sample the seeded layout twice.
            displays = (self.arcade or self.cases or self.fotografie) and face is self.primary
            finish = self.finish_grade(face, grade, direction)
            if self.returning(face):
                # Continue the front's profile. windows() keeps the seeded grade.
                finish = 3
                self.stefanikova_return(face, dining)
            if not displays and not (self.open_bay and face is self.primary):
                self.exterior(face, finish)
            self.windows(face, grade, direction, self.base, self.eaves)
            if displays:
                self.exterior(face, finish)
            if (self.rise > 2.35 and grade == 2 and face.length > 7.5
                    and self.period and self.ornate > 0):
                self.city.stats['dormers'] += dormers(
                    face, self.shape, self.eaves, self.rise, self.trim, self.steel)
        rng = self.rng
        roof_color = (rng.choice(('c96a47', 'b85d3e', 'b9694d', 'a65337', '934c39', 'd67b53'))
                      if self.rise else rng.choice(('797975', '858784', '656361', '6e7677')))
        drawn = None if self.mapped_shape else ('hip' if rng.random() < .61 else 'gable')
        shape = self.roof_shape or drawn
        if self.garage_roof and self.rise and not self.roof_shape:
            hips, roof_color = self.garage_roof
            shape = 'hip' if hips else 'gable'
        roof_color = self.survey.get('roof', roof_color)
        deck_y = self.eaves
        if frontage:
            deck_y, roof_color = self.base + streetfront.DECK, '686b66'
        dormer_count, lights = roof(
            self.batches, self.shape, deck_y, self.rise, shape, self.walls,
            roof_color, self.rise and self.distance < 90 and self.shape.area > 82, self.attic)
        self.city.stats['dormers'] += dormer_count
        self.city.stats['rooflights'] += lights
        if self.shell:
            upper_shell.build(self, sys.modules[__name__])
        if self.parts:
            self.upper_storeys()
        if self.palace:
            palace.build(self, sys.modules[__name__])
        if self.radlicka:
            corner.build(self, sys.modules[__name__])
        if self.landmark:
            synagogue.build(self, sys.modules[__name__])
        if self.entrance:
            entrance.build(self, sys.modules[__name__])
        if frontage:
            streetfront.build(self, frontage, sys.modules[__name__])

    def upper_storeys(self):
        """Draw rising mapped parts as nested steps, never add their heights."""
        from shapely import union_all
        low = self.top
        for height in sorted({h for h, shape in self.parts if self.base+h > self.top+.01}):
            high = self.base+height
            joined = union_all([shape for h, shape in self.parts if h >= height])
            for shape in get_parts(orient_polygons(joined)):
                if not isinstance(shape, Polygon):
                    continue
                roof(self.batches, shape, high, 0, 'flat', self.walls, '727976', False)
                for start, end in edges(shape):
                    face = Wall(start, end, self.batches)
                    grade, direction = self.visible(face)
                    face.panel(0, face.length, low, high, 0, self.walls)
                    self.windows(face, grade, direction, low, high, extra=True)
                    if grade:
                        face.panel(0, face.length, high-.16, high, .052, self.steel)
                    if self.finish_grade(face, grade, direction) == 3 and face.length > 2:
                        self.frieze(face, high)
                        face.ledge(0, face.length, high-.13, high, .229, self.steel)
            low = high


class City:
    def __init__(self):
        self.route = LineString(samples()[:, (1, 3)])
        self.parcels = list(source('buildings'))
        self.tree = STRtree([shape for _, shape in self.parcels])
        self.stats = Counter()
        self.parts = defaultdict(list)
        for record, section in source('parts'):
            if not record['height']:
                continue
            candidates = self.tree.query(section, predicate='intersects')
            if not len(candidates):
                continue
            overlap, owner = max((self.parcels[i][1].intersection(section).area, i)
                                 for i in candidates)
            parcel, _ = self.parcels[owner]
            if (parcel['id'] not in ANDEL and overlap/section.area > .85
                    and record['height'] > parcel['height']):
                self.parts[owner].append((record['height'], section))
                self.stats['raised mapped sections'] += 1

    def bake(self, output):
        zones = defaultdict(lambda: defaultdict(Batch))
        for index, (record, shape) in enumerate(self.parcels):
            if record['id'] in ANDEL:
                continue
            x, z = shape.centroid.coords[0]
            key = math.floor((x+120)/220), math.floor((z+120)/160)
            house = Building(record, shape, self.parts[index], self, zones[key])
            house.bake()
            self.stats['garage' if house.mapped_garage else house.style] += 1
            self.stats['footprints'] += 1
            self.stats['courtyards'] += len(shape.interiors)
            self.stats['pitched roofs'] += int(house.rise > 0)
        if self.stats['footprints'] != len(self.parcels)-len(ANDEL):
            raise ValueError('Missing or duplicated landmark')
        meshes = [batch.export(key, material)
                  for key, group in sorted(zones.items())
                  for material, batch in sorted(group.items()) if batch.indices]
        print(dict(sorted(self.stats.items())))
        write_pack(output/'Houses.bytes', meshes)


def entrance_paths(road):
    """Return short inferred drives and paths ending on the existing road.

    The street and collision baker call this before merging paved surfaces.
    No input files are generated or modified here. The exact same seeded bay
    layout is used by the art pass so thresholds and paths stay aligned.
    """
    boundaries = STRtree([LineString(pair) for ring in get_parts(road.boundary)
                          for pair in zip(ring.coords[:-1], ring.coords[1:])])
    city = City()
    paths = []
    for index, (record, shape) in enumerate(city.parcels):
        if record['id'] in ANDEL or shape.distance(city.route) > 40:
            continue
        if city.route.project(shape.centroid) < 1120:
            continue
        house = Building(record, shape, city.parts[index], city, defaultdict(Batch))
        for face, grade, direction in house.descriptors():
            for bay in house.bays(face, grade, direction, house.base, house.eaves):
                if not bay.entry or direction < .22:
                    continue
                start = Point(face.xz(bay.center, .07))
                half = min(1.48, bay.width*.46) if bay.entry == 'garage' else .68
                reach = 13 if bay.entry == 'garage' else 17
                ray = LineString((start, face.xz(bay.center, reach)))
                hits = boundaries.query(ray, predicate='intersects')
                if not len(hits):
                    continue
                end = min(start.distance(ray.intersection(boundaries.geometries[i])) for i in hits)
                if end < 1.28:
                    continue  # the sidewalk already meets this threshold
                # Extend into the road before subtracting its exact edge in
                # surfaces.py. Abort if another building would block the way.
                segment = LineString((start, face.xz(bay.center, end+.62)))
                strip = segment.buffer(half, cap_style='flat')
                if len(city.tree.query(strip, predicate='intersects')):
                    continue
                paths.append(LineString((face.xz(bay.center, -.08), segment.coords[-1]))
                             .buffer(half, cap_style='flat'))
    return paths


def build(output, mesh_only):
    output.mkdir(parents=True, exist_ok=True)
    if not mesh_only:
        textures(output)
    City().bake(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mesh-only', action='store_true', help='Keep the existing generated textures')
    parser.add_argument('--check', action='store_true',
                        help='Rebuild in temporary storage and compare the selected outputs byte for byte')
    args = parser.parse_args()
    if args.check:
        with TemporaryDirectory() as tmp:
            build(Path(tmp), args.mesh_only)
            for file in sorted(Path(tmp).iterdir()):
                target = RES/file.name
                if not target.is_file() or not filecmp.cmp(file, target, shallow=False):
                    raise SystemExit(f'Rebuild differs from {target}. Check data and tool versions.')
                print(f'Matches {file.name}')
    else:
        build(RES, args.mesh_only)
