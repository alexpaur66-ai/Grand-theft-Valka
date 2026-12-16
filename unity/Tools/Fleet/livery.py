"""Draw the shared sRGB accessory atlas. No vehicle photographs or brand marks."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from parking import RESOURCE

SIZE = 2048
FONT = RESOURCE.parent / "Hud/BarlowCondensed-SemiBold.ttf"


@lru_cache
def font(height):
    return ImageFont.truetype(str(FONT), height)


def disk(kind):
    """Radial sidewall, double rim, directional machined spokes and drilled rotor."""
    yy, xx = np.mgrid[-245:245, -245:245].astype(float) / 244
    r = np.hypot(xx, yy)
    angle = np.arctan2(yy, xx)
    shade = np.clip((-yy - .45*xx) / np.maximum(.04, r), -1, 1)
    grey = np.zeros_like(r) + 24
    for inner, value in [(.99, 35+shade*4), (.95, 42+shade*8), (.912, 22), (.90, 37+shade*5),
                         (.817, 28), (.80, 35+5*shade), (.77, 17), (.752, 85-32*shade),
                         (.735, 206-21*shade), (.707, 135+37*shade), (.687, 53-20*shade),
                         (.665, 22), (.56, 60+12*shade+8*np.sin(r*294)), (.33, 37)]:
        grey[r < inner] = np.broadcast_to(value, r.shape)[r < inner]
    perforation = (np.sin(angle*21 + 11*r)**2 + ((r-.482)/.052)**2 < .13)
    grey[perforation] = 19
    count = (5, 8, 6, 11)[kind]
    a = (angle*count/math.tau + .5 + (.06 if kind == 2 else .13*r)) % 1 - .5
    edge = (abs(a) if kind != 1 else abs(abs(a)-.131)) - (.12 + .018/np.maximum(.17, r))
    if kind == 1:
        edge += .088
    if kind == 2:
        edge += (r-.52)*.39
    spoke = np.where(edge < -.047, 174+30*shade,
                     np.where(a < 0, 224, 102))
    if kind == 1:
        spoke = spoke*.66 + shade*18
    grey = np.where((edge < 0) & (r < .71), spoke, grey)
    grey = np.where((edge >= 0) & (edge < .047) & (r < .68), 21, grey)
    for inner, value in [(.258, 148+41*shade), (.218, 115-38*shade), (.153, 59),
                         (.127, 201+23*shade), (.11, 134-41*shade), (.083, 86+17*shade)]:
        grey = np.where(r < inner, value, grey)
    for a in np.linspace(0, math.tau, 6)[:-1]:
        d = np.hypot(xx-.185*math.sin(a), yy-.185*math.cos(a))
        grey = np.where(d < .038, 45, grey)
        grey = np.where(d < .022, 165, grey)
    # Raised sidewall markers, no maker's name.
    grey += ((r > .853) & (r < .9) & (np.sin(85*angle) > .11) &
             (np.cos(3*angle) > .44)) * 9
    return Image.fromarray(np.clip(grey[...,None]*[.97, .993, 1.04], 0, 255).astype('u1'))


def lens(tail, thin):
    """Separate daylight, projector, reversing and turn-signal elements."""
    h, w = 220, 482
    y, x = np.mgrid[:h, :w]
    rake = (y - 40*x/w) / h
    spec = np.exp(-((rake-.11)/.14)**2)
    base = (83 + 45*spec - .25*y + 12*np.cos(.6*y))[:, :, None]
    panel = (np.array([1.17, .27, .28]) if tail else np.array([.89, .97, 1.1])) * base
    if tail:
        panel += np.array([88, 0, 0])
    d = ImageDraw.Draw(image := Image.fromarray(panel.astype('u1')))
    if tail:
        for i in range(1 if thin else 2):
            y0 = i*70+42
            d.line([(16, y0), (373, y0+17), (421, y0-3), (467, y0-7)], fill='#740e13', width=44)
            d.line([(18, y0), (373, y0+17), (421, y0-3), (467, y0-7)], fill='#e53132', width=29)
            d.line([(20, y0-8), (373, y0+9), (421, y0-11), (467, y0-15)], fill='#fe7466', width=5)
        d.rectangle((40, 151, 202, 196), fill='#d8c9c4')
        d.rectangle((333, 151, 457, 196), fill='#e26725')
        for xx in list(range(44,202,10)) + list(range(336,457,10)):
            d.line((xx, 153, xx, 194), '#794643', width=3)
    else:
        for xx, size in [(125, 76), (287, 86)]:
            for r, col in [(1, '#1d252b'), (.92, '#7a868a'), (.80, '#d5dfe0'), (.73, '#595e65'),
                           (.57, '#a1b1b2'), (.42, '#36404b'), (.32, '#6d8094')]:
                v = r*size
                d.ellipse((xx-v, 109-v, xx+v, 109+v), fill=col)
            d.arc((xx-38, 71, xx+38, 147), 200, 315, '#f5eddf', width=12)
            d.ellipse((xx-20, 75, xx+15, 97), fill='#faf1db')
        d.polygon([(391, 79), (465, 43), (450, 176), (377, 162)], fill='#bd6122')
        for xx in range(394, 450, 9):
            d.line((xx, 86, xx-7, 151), '#f5c184', width=4)
        led = [(22, 171), (47, 190), (367, 190), (462, 134)] if thin else [(24, 22), (358, 20), (461, 42)]
        d.line(led, fill='#d0dce0', width=21)
        d.line(led, fill='#f8f7e9', width=7)
    d.rectangle((0, 0, w-1, h-1), outline='#251b1a' if tail else '#171d24', width=9)
    return image


def grille(vertical):
    im = Image.new('RGB', (482, 186), '#111820')
    draw = ImageDraw.Draw(im)
    if vertical:
        for x in range(9, 470, 19):
            draw.line((x, 8, x-6, 184), '#555c66', width=7)
            draw.line((x, 8, x-6, 184), '#272f35', width=3)
    else:
        for y in range(15, 182, 37):
            draw.line((0, y, 482, y), '#626667', width=11)
            draw.line((0, y-4, 482, y-4), '#9a9d9e', width=3)
            draw.line((0, y+6, 482, y+6), '#1f2428', width=13)
    draw.rectangle((0, 0, 481, 185), outline='#242a32', width=9)
    return im


def sign(kind):
    # Decorative Czech shop lettering on two small delivery vehicles.
    text, title, sub, paper, decoration = [
        ('PEKÁRNA', 'Ranní chléb', 'PRAHA   •   SMÍCHOV', '#eadab1', '#993c26'),
        ('ROZVOZ KVĚTIN', 'Luční kvítí', '5    /    PRAHA', '#d0ded5', '#186057')
    ][kind]
    im = Image.new('RGB', (482, 186), paper)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((5, 5, 476, 180), 7, width=4, outline=decoration)
    for y in (63, 131):
        d.line((41, y, 75, y), decoration, width=5)
        d.line((405, y, 439, y), decoration, width=5)
    for y, label, h in [(33, text, 31), (88, title, 74), (152, sub, 26)]:
        d.text((241, y), label, font=font(h), anchor='mm', fill=decoration)
    return im


def plate(i):
    """Invented region-style marks. A short nonstandard fleet serial avoids real IDs."""
    txt = f'{1+(i*5)%8}A   {100+(i*109+17)%900} V'
    im = Image.new('RGB', (234, 50), '#e3e5de')
    d = ImageDraw.Draw(im)
    d.rectangle((2, 2, 231, 47), outline='#2c312f', width=3)
    d.rectangle((3, 3, 25, 46), fill='#1b4692')
    d.text((14, 33), 'CZ', font=font(14), fill='white', anchor='mm')
    d.text((126, 22), txt, font=font(44), fill='#1e2324', stroke_width=1, anchor='mm')
    d.ellipse((95, 20, 107, 32), fill='#ab3935')
    return im


def atlas(count):
    if count > 128:
        raise ValueError("No free plate cells")
    output = Image.new('RGB', (SIZE, SIZE), '#16191f')
    cells = {}

    def put(key, x, y, image):
        w, h = image.size
        # Duplicate edge texels into the gutter to keep mips clean.
        pad = 6
        tile = np.pad(np.array(image), ((pad,pad), (pad,pad), (0,0)), mode='edge')
        output.paste(Image.fromarray(tile), (x-pad, y-pad))
        cells[key] = np.array([[x, y+h], [x+w, y]]) / SIZE
        cells[key][:,1] = 1-cells[key][:,1]

    for i in range(4):
        x = 512*i+12
        put(f'rim{i}', x, 11, disk(i))
        put(f'lamp{i}', x, 525, lens(i >= 2, i % 2))
        put(f'grille{i}' if i < 2 else f'sign{i-2}', x, 776,
            grille(i) if i < 2 else sign(i-2))
    for i in range(count):
        # Preserve the first 64 UV cells. The spare band above them starts
        # below the accessory tiles and fits another eight rows.
        y = 1536 + (i // 8) * 64 if i < 64 else 1024 + ((i - 64) // 8) * 64
        put(f'plate{i}', 256*(i%8)+10, y+7, plate(i))
    output.save(RESOURCE/'Coachwork.png', compress_level=9)
    return cells
