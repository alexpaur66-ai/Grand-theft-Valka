"""Original artwork using the same Barlow type and lettering as the rest of Prague Drive."""
from math import cos, radians, sin

import numpy as np
from PIL import Image, ImageDraw, ImageFont

TACH = (0, 0, 512, 512)
SPEED = (512, 0, 512, 512)
OIL = (0, 512, 256, 256)
STEREO = (264, 520, 752, 158)
BADGE = (264, 696, 512, 91)
HORN = (792, 704, 224, 224)


def noise(rng, w, h, cols, rows):
    image = Image.fromarray(rng.normal(0, 1, (rows, cols)).astype('f4'))
    return np.asarray(image.resize((w, h), Image.Resampling.BICUBIC))


def surfaces(folder):
    # Long dark interlocking ribbons with a low-frequency curl, then open grain.
    rng = np.random.default_rng(1974)
    w, h = 1536, 256
    y, x = np.mgrid[:h, :w]/np.array([h, w])[:, None, None]
    field = y*163 + 4*noise(rng, w, h, 8, 3) + 2*noise(rng, w, h, 28, 6)
    for a, b in [(.145, .13), (.825, .75), (.694, .43), (.495, .37)]:
        field += 21*np.exp(-((x-a)*17)**2-((y-b)*4)**2)
    grain = np.sin(field)+.6*np.sin(field*.21)+.43*np.cos(2.16*field)
    burl = 1 - np.exp(-np.sin(2.7*field)**8)
    value = (132 + 15*grain - 12*burl + 13*noise(rng, w, h, 45, 62)
             + 9*noise(rng, w, h, 183, h) + 5*noise(rng, w, h, w, h))
    value *= .64 + .36*np.sin(y*np.pi)**.44
    pixels = value[..., None]*[1.18, .67, .379] - [0, 6, 12]
    Image.fromarray(pixels.clip(0, 255).astype('u1')).save(folder / 'Walnut.png')

    w, h = 1024, 256
    hide = noise(rng, w, h, 481, 126)
    values = (55 + 4*noise(rng, w, h, 139, 31) + 9*hide - 6*np.roll(hide, 1, axis=0)
              + 3*noise(rng, w, h, w, h))
    grain = values[..., None] + [1, 0, 2]
    Image.fromarray(grain.clip(0, 255).astype('u1')).save(folder / 'Hide.png')


def transfers(folder):
    sheet = Image.new('RGB', (1024, 1024), '#17191a')

    def text(p, at, value, size, color='#fff2cb', style='SemiBold', align='mm'):
        name = 'Barlow-Medium' if style == 'Medium' else 'BarlowCondensed-'+style
        face = ImageFont.truetype(str(folder.parent/'Hud'/(name+'.ttf')), size)
        p.text(at, value, fill=color, font=face, anchor=align)

    def instrument(rect, limit, major, minor, units, label):
        small = rect == OIL
        tach = rect == TACH
        # A pressed face is darkest underneath the rolled metal lip.
        y, x = np.mgrid[-256:256, -256:256]
        r = np.hypot(x, y)
        level = 36 - np.clip((r-179)*.32, 0, 27) + 6*np.sin(x*.012) + y*.028
        image = Image.fromarray((level[..., None] + [-3, 0, 1]).clip(0, 255).astype('u1'))
        p = ImageDraw.Draw(image)

        def point(value, radius):
            angle = radians(-132 + value*264/limit)
            return 256+radius*sin(angle), 256-radius*cos(angle)

        if tach:
            p.arc((14, 14, 498, 498), -222+264*5.5/7, 42, '#bc3515', 22)
            p.arc((10, 10, 502, 502), -222+264*5.5/7, 42, '#ff9b44', 3)
        else:
            p.arc((19, 19, 493, 493), -222, 42, '#aa9c80', 3)
        for value in range(0, limit+1, minor):
            bold = value % major == 0
            ink = '#ff8a59' if tach and value >= 5800 else '#fff6dd'
            p.line([point(value, 237), point(value, 201 if bold else 219)], ink, 9 if bold else 4)
            if bold:
                number = value//1000 if tach else value
                text(p, point(value, 162 if tach or small else 160), str(number),
                     64 if small else 61 if tach else 53, ink)
        for x in (176, 336):
            p.ellipse((x-9, 247, x+9, 265), '#161719', '#817967', 2)
            p.line((x-5, 254, x+5, 258), '#837e74', 3)
        if not small:
            text(p, (256, 170), 'V L T A V A', 25, '#d3c7ac')
            text(p, (256, 350), units, 39, '#ffedc8', 'Medium')
            if tach:
                text(p, (256, 406), label, 32, '#d3c7ac')
            else:
                p.rounded_rectangle((155, 385, 357, 440), 5, '#0c0c0b', '#5c5a4f', 2)
                for i, digit in enumerate('19742'):
                    white = i == 4
                    p.rectangle((160+39*i, 389, 195+39*i, 436), '#efe5c5' if white else '#232624')
                    text(p, (178+39*i, 411), digit, 44, '#32271c' if white else '#e8dcc1')
        else:
            text(p, (256, 167), label, 54)
            text(p, (256, 362), units, 55)
            p.arc((10, 10, 502, 502), -222, -184, '#f04b1e', 14)
        sheet.paste(image.resize(rect[2:], Image.Resampling.LANCZOS), rect[:2])

    instrument(TACH, 7000, 1000, 200, '×1000', 'ot/min')
    instrument(SPEED, 160, 20, 5, 'km/h', '')
    instrument(OIL, 6, 1, 1, 'bar', 'OLEJ')

    # The long wave and FM tick marks sit behind a separate raised red cursor.
    image = Image.new('RGB', STEREO[2:], '#2e261b')
    p = ImageDraw.Draw(image)
    for i in range(65):
        x = 79+i*9.7
        p.line((x, 12, x, 42 if i%8 == 0 else 33 if i%4 == 0 else 25), '#fec576', 4 if i%8 == 0 else 2)
        if i%8 == 0:
            text(p, (x, 62), str(88+i//8*2), 37)
    text(p, (39, 61), 'FM', 24, '#f4a36b')
    p.line((19, 85, 730, 85), '#c38e54', 3)
    text(p, (369, 119), 'P R A H A     •     S T E R E O', 32, '#ffa85b', 'Medium')
    sheet.paste(image, STEREO[:2])
    image = Image.new('RGB', BADGE[2:], '#1e2020')
    p = ImageDraw.Draw(image)
    p.rectangle((377, 4, 508, 87), '#b42c12')
    text(p, (190, 41), 'V L T A V A', 68, '#efdec6', 'Medium')
    text(p, (440, 39), 'GT', 94, '#fff8dc', 'BoldItalic')
    sheet.paste(image, BADGE[:2])

    image = Image.new('RGB', HORN[2:], '#151718')
    p = ImageDraw.Draw(image)
    p.ellipse((6, 6, 218, 218), outline='#977457', width=4)
    p.polygon([(39, 62), (87, 62), (112, 132), (137, 62), (185, 62), (112, 187)], fill='#eedabb')
    p.polygon([(60, 68), (80, 68), (112, 147), (144, 68), (164, 68), (112, 171)], fill='#ad2913')
    sheet.paste(image, HORN[:2])

    p = ImageDraw.Draw(sheet)
    for i, value in enumerate('R1234'):
        x = 80+110*i
        p.rounded_rectangle((x-49, 830, x+49, 955), 12, '#0b0c0b', '#594f41', 3)
        text(p, (x, 886), value, 131, '#ff5b25' if i == 0 else '#ffebbe')
    sheet.save(folder / 'Transfers.png')
