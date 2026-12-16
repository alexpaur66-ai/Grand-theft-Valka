"""Bake the hills visible from Na Konvářce into a small linear-data sky texture.

Uses the local map extracts only. No aerial or photographic textures are used.
See RIDGE.md for attribution, local projection and interpretation limits.
"""
import argparse
import json
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw

import ridge

HERE = Path(__file__).resolve().parent
ATLAS = HERE.parents[2] / 'Assets/PragueDrive/Resources/Smichov/ValleyAtlas.png'
W, H, SS = 4096, 120, 4
X = (1150, 1390, 1620, 1850)
# Use an actual street eye to align models within each plane. Moving away
# changes depth between planes, but cannot resolve occlusion inside a layer.
EYE = 34.2, 54.157, -2108.19


def read(name):
    return json.loads((HERE / name).read_text(encoding='utf-8'))


def header(atlas):
    # The upper rows are numeric data. UNORM8 + linear filtering reads
    # a height between radar posts or a bank between water transects.
    radar = np.frombuffer(ridge.samples(), dtype=np.uint8).reshape((8, 172))
    atlas[:8, :172, 0] = radar
    atlas[:8, :171, 1] = radar[:,1:]
    atlas[:8, 171, 1] = radar[:,-1]
    atlas[:8, :172, 3] = 255
    rows = read('river-profile.json')['rows']
    if [r['z'] for r in rows] != list(range(1100, -3901, -50)):
        raise ValueError('Unexpected river spacing')
    for col, row in enumerate(rows):
        channels = row['channel_x'][::-1]
        if not 1 <= len(channels) <= 4:
            raise ValueError('Too many river intervals')
        channels += [[row['west_x']]*2] * (4-len(channels))
        for i, pair in enumerate(channels):
            lo, hi = pair
            if not 0 <= lo < hi + .001 <= 1147.5:
                raise ValueError('River bounds do not fit the texture')
            atlas[8, col, i] = round(lo/4.5)
            atlas[9, col, i] = round(hi/4.5)


def shoreline():
    """Illustrative tree groups sampled along the mapped east shore in the shader."""
    rng = random.Random(8012)
    trees = Image.new('RGBA', (W*SS, 22*SS))
    draw = ImageDraw.Draw(trees)
    for _ in range(960):
        x = rng.randrange(W*SS)
        height = rng.uniform(4.5, 14)
        for j in range(4):
            root = x+rng.uniform(-6, 6)*SS
            crown = 21*SS-height*rng.uniform(.52, .9)*SS
            r = rng.uniform(1,3.4)*SS
            draw.rectangle((root, crown, root+1, 21*SS), fill=colour(70))
            for h in range(6):
                xx = root+r*rng.uniform(-.62,.62)
                yy = crown-h*.23*r
                size = rng.uniform(.41, .99)*r
                draw.ellipse((xx-size, yy-size, xx+size, yy+size), fill=colour(rng.randint(41,104), 81))
    data = np.asarray(trees).reshape(22, SS, W, SS, 4)
    return ((data.sum(axis=(1,3), dtype=np.uint16) + SS*SS//2)//(SS*SS)).astype('uint8')


def colour(tone, warmth=115, lights=0):
    return round(tone), round(warmth), round(lights), 255


def wall(draw, a, b, levels, paint, randoms):
    x, y = a
    end, top = b
    if end <= x or top >= y:
        return
    draw.rectangle((x, top, end, y), fill=paint)
    # Downsample small marks to hints of floors and lit windows.
    n = round((end-x)/(3.5*SS*.8))
    if n < 1:
        return
    width, rise = (end-x)/n, (y-top)/levels
    for i in range(n):
        xx = x+width*(i+.33)
        for floor in range(levels):
            yy = top+rise*(floor+.25)
            lit = randoms.random() < .19
            draw.rectangle((xx, yy, xx+width*.29, yy+.46*rise),
                           fill=colour(paint[0]*.37, 104, 232 if lit else 0))


def low_block(draw, record, plane, ground, randoms):
    x, z, ident, _, _, _, height, _, _, offsets = record
    # Project actual plan edges, preserving the placement of facades seen
    # obliquely from the hill. Courtyards are invisible at this distance.
    def project(xp, zp):
        north = EYE[2] + (zp-EYE[2])*(plane-EYE[0])/(xp-EYE[0])
        return (1180-north)*.8*SS
    screen = [project(x+a/10, z+b/10) for a,b in zip(offsets[::2], offsets[1::2])]
    centre = project(x, z)
    if max(screen) <= 0 or min(screen) >= W*SS:
        return
    # SRTM is a radar surface. Sink the first few metres into the local
    # silhouette to soften duplicate roof or canopy height.
    h = height if height is not None else 9
    scale = SS*.8*(plane-EYE[0])/(x-EYE[0])
    base = ground[round(np.clip(centre, 0, W*SS-1))] + min(5, h*.35)*scale
    flat = h >= 19 or randoms.random() < .44
    ridge_y = base-h*scale
    eave = ridge_y if flat else ridge_y + min(3.2, .28*h)*scale
    levels = max(1, round((base-eave)/(3.1*scale)))
    plaster, warmth = randoms.uniform(143, 233), randoms.uniform(124, 164)
    for i, start in enumerate(screen):
        end = screen[(i+1) % len(screen)]
        if end <= start:
            continue
        length = ((offsets[2*i]-offsets[(2*i+2)%len(offsets)])**2 +
                  (offsets[2*i+1]-offsets[(2*i+3)%len(offsets)])**2)**.5/10
        sun = min(1., (end-start)/(max(length, .05)*scale))
        tone = plaster*(.50 + .50*sun)
        wall(draw, (start, base), (end, eave), levels, colour(tone, warmth), randoms)
    left, right = min(screen), max(screen)
    inset = min((right-left)*.29, (eave-ridge_y)*1.6)
    tile = colour(randoms.randint(80, 139), randoms.randrange(157, 241) if not flat else 118)
    draw.polygon([(left-1,eave+1), (left+inset,ridge_y-1),
                  (right-inset,ridge_y-1), (right+1,eave+1)], fill=tile)
    draw.line([(left,eave+1), (right,eave+1)], fill=colour(75), width=2)


def crowns(draw, ground, phase, randoms):
    # Layered penumbras break up the tree line. Density and shape are
    # illustrative, including on the steep, wooded lower bank.
    for _ in range(round(len(ground)/SS*(.42 if phase else .60))):
        x = randoms.randrange(len(ground))
        base = ground[x]
        rad = SS*randoms.uniform(.8, 3.9)
        y = base + (randoms.uniform(.4, 2.8) if phase else randoms.uniform(-1.3, .7))*rad
        tint = randoms.randrange(68, 109)
        tone = randoms.randrange(44, 91)
        for i in range(8):
            r = rad*randoms.uniform(.34, .82)
            xx, yy = x+rad*randoms.uniform(-.66, .66), y-i*rad*.13
            draw.ellipse((xx-r, yy-r, xx+r, yy+r), fill=colour(tone+5*i, tint))


def brush(width, layer):
    """Fixed-seed broken light at four scales for the wooded bank."""
    rng = np.random.default_rng(33542+layer)
    shade = np.zeros((H,width), dtype=np.int16)
    for span, gain in ((16,19), (7,17), (3,19), (1,14)):
        grid = rng.integers(0, 2*gain+1, (H//span,width//span), dtype=np.uint8)
        tone = Image.fromarray(grid).resize((width,H), Image.Resampling.BICUBIC)
        shade += np.asarray(tone, dtype=np.int16)-gain
    return shade


def pixels(block, i):
    width = block.width//SS
    # Average premultiplied components, including transparent black.
    rgba = np.asarray(block).reshape(H, SS, width, SS, 4)
    data = ((rgba.sum(axis=(1,3), dtype=np.uint16) + SS*SS//2)//(SS*SS)).astype('int16')
    shade = brush(width, i)
    green = np.clip((127-data[...,1])/18, 0, 1)
    data[...,0] = np.clip(data[...,0] + shade*(.24+.95*green), 0, data[...,3])
    return data.astype('uint8')


def basilica():
    """A small separate plane over the river, at the west spire fronts."""
    landmark = read('vysehrad.json')
    building = landmark['basilica']
    frame = Image.new('RGBA', (256*SS, H*SS))
    draw = ImageDraw.Draw(frame)
    level = building['base_y']
    rng = random.Random(622)

    def horizontal(x, z):
        north = EYE[2] + (z-EYE[2])*(982-EYE[0])/(x-EYE[0])
        return (-674-north)/1.5*SS

    def vertical(y):
        return (128-y)*.8*SS

    edge = landmark['hill']['bare_rock']['geometry']['coordinates'][0]
    rock = [horizontal(x,z) for x,z in edge]
    top = vertical(level)
    draw.rectangle((0, top, frame.width, frame.height), fill=colour(70, 91))
    for _ in range(150):
        x, y = rng.uniform(min(rock), max(rock)), rng.uniform(top+19, vertical(6))
        lean = rng.uniform(2, 18)
        draw.polygon([(x,y), (x+lean,vertical(-6)), (x+lean+19,vertical(-6)), (x+10,y-3)],
                     fill=colour(rng.randint(71, 139), rng.randint(114, 134)))
    ground = np.full(frame.width, top)
    crowns(draw, ground, False, rng)
    for part in building['masses']:
        axis = [horizontal(x,z) for x,z in part['geometry']['coordinates'][0]]
        a, b = min(axis), max(axis)
        mid, peak = (a+b)/2, vertical(part['top_y'])
        spire = 'spire' in part['label']
        eave = peak + (vertical(0)-vertical(19 if spire else 6))
        draw.rectangle((a,eave,b,top), fill=colour(78,133))
        draw.rectangle((mid,eave,b,top), fill=colour(47,114))
        inset = (b-a)*(.5 if spire else .16)
        draw.polygon([(a-2,eave), (a+inset,peak), (b-inset,peak), (b+2,eave)], fill=colour(35,97))
        if spire:
            draw.rectangle((a-1,eave,b+1,eave+4), fill=colour(109,131))
            draw.rectangle((a+2,eave+8,mid,eave+19), fill=colour(22,116,188))
    crowns(draw, ground, True, rng)
    return pixels(frame, 4)


def terrace(i, posts, buildings):
    line = np.asarray(posts) & 127
    u = (np.arange(W*SS)+.5)/(SS*.8*40)
    ground = (144-np.interp(u, np.arange(128), line))*.8*SS
    rng = random.Random(7731+i)
    block = Image.new('RGBA', (W*SS, H*SS))
    draw = ImageDraw.Draw(block)
    points = list(zip(range(0, W*SS, 6), map(round, ground[::6])))
    draw.polygon([(0,H*SS), *points, (W*SS,round(ground[-1])), (W*SS,H*SS)],
                 fill=colour(81, 87))
    # Texture the exposed lower slope, without extending past the crest.
    for _ in range(W*4):
        x = rng.randrange(W*SS)
        r = rng.randrange(1, 4)*SS
        y = ground[x] + rng.random()*180 + r
        draw.ellipse((x-r, y-r, x+r, y+r), fill=colour(rng.randrange(50, 116), rng.randrange(76, 116)))
    crowns(draw, ground, False, rng)
    for b in reversed(buildings):
        low_block(draw, b, X[i], ground, rng)
    crowns(draw, ground, True, rng)
    return pixels(block, i)


def build():
    atlas = np.zeros((512, W, 4), dtype=np.uint8)
    header(atlas)
    atlas[10:32] = shoreline()
    valley = read('vltava.json')
    sites = read('lowrise.json')
    if (tuple(valley['x_m']) != X or tuple(sites['x_m']) != X or
            valley['z_start_m'] != 1180 or valley['z_step_m'] != -40):
        raise ValueError('The near profiles no longer match the atlas')
    for i, (posts, houses) in enumerate(zip(valley['values'], sites['sections'], strict=True)):
        y = 32+i*H
        atlas[y:y+H] = terrace(i, posts, houses)
    # Z > 860 m is outside the first layer's feathered mask.
    atlas[32:32+H, :256] = basilica()
    return atlas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare decoded texels with installed asset')
    args = parser.parse_args()
    pixels = build()
    if args.check:
        with Image.open(ATLAS) as image:
            if image.mode != 'RGBA' or not np.array_equal(image, pixels):
                raise ValueError('The installed ValleyAtlas.png needs a rebuild')
    else:
        Image.fromarray(pixels).save(ATLAS, compress_level=9)
    print(f'{ATLAS.name}: {W} × {len(pixels)}, {pixels.nbytes // 1048576} MiB in RGBA8')


if __name__ == '__main__':
    main()
