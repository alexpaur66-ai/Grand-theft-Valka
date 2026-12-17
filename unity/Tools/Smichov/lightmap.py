"""Bake ambient visibility, accumulated dirt and moisture into one world-space texture.

All inputs are our generated layout or the project's open geographic database.
The pass is entirely offline. It adds one lookup per road pixel in the shader.
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter
from shapely import get_parts, Polygon

from geometry import DATA, RES
from surfaces import district, OUTER, layer
from DriveLinks.corridor import paving

W, H = 1536, 4096
WEST, SOUTH, EAST, NORTH = OUTER
DX, DZ = (EAST-WEST)/W, (NORTH-SOUTH)/H
OUTPUT = RES.parent/'Shaders/StreetMask.png'


def screen(point):
    return round((point[0]-WEST)/DX-.5), round((NORTH-point[1])/DZ-.5)


def draw_rings(pen, ring, holes, value):
    pen.polygon([screen(pair) for pair in ring], fill=value)
    for hole in holes:
        pen.polygon([screen(pair) for pair in hole], fill=0)


def facades():
    canvas = Image.new('L', (W,H))
    pen = ImageDraw.Draw(canvas)
    far = json.loads((DATA.parents[1]/'Architecture/distance-sites.json').read_text(encoding='utf-8'))
    for block in far+layer('buildings')+layer('parts'):
        height = block['height'] or 7
        draw_rings(pen, np.reshape(block['outline'], (-1,2)),
                   [np.reshape(h, (-1,2)) for h in block.get('holes',())], round(max(2,min(80,height))))
    return np.asarray(canvas)


def curblines():
    canvas = Image.new('L', (W,H))
    pen = ImageDraw.Draw(canvas)
    # Retain the original painting order for unrelated streets. Reordering
    # a union can erase paved islands by drawing a containing hole last.
    for block in [*get_parts(district()['road']), paving()[0]]:
        if isinstance(block,Polygon):
            draw_rings(pen, block.exterior.coords, [h.coords for h in block.interiors], 255)
    return np.asarray(canvas) > 0


def distance(obstacles):
    d = distance_transform_edt(~obstacles, sampling=(DZ,DX))
    return np.maximum(0,d.astype('f')-.24)


def dots(name, extra=()):
    canvas = Image.new('L', (W,H))
    pen = ImageDraw.Draw(canvas)
    for x,z,rx,rz,yaw in [*layer(name), *extra]:
        s,c=math.sin(math.radians(yaw)),math.cos(math.radians(yaw))
        if max(rx,rz) < .3:
            pen.point(screen((x,z)),fill=255)
        else:
            pen.polygon([screen((x+c*a+s*b,z-s*a+c*b))
                         for a,b in [(-rx,-rz),(-rx,rz),(rx,rz),(rx,-rz)]],fill=255)
    return distance(np.asarray(canvas)>0)


def expand(arr, size=(W,H)):
    return np.asarray(Image.fromarray(arr).resize(size,Image.Resampling.BICUBIC))


def visibility(blocks):
    # Integrate the cosine-weighted visible hemisphere around street level.
    # Evaluate coarse rays for roofs, then restore fine contact using the
    # full-resolution Euclidean distance to walls and each local obstacle.
    coarse = blocks.reshape(H//2,2,W//2,2).max((1,3)).astype('f')
    padded = np.pad(coarse, 64)
    h,w = coarse.shape
    result = np.zeros_like(coarse)
    for angle in np.arange(20)*math.pi/10:
        occluded = np.zeros_like(coarse)
        for radius in (1,2,3,4,5.4,7.2,9.4,12,16,21,28,38,52,62):
            ix = 64+round(radius*math.sin(angle)/(2*DX))
            iy = 64+round(radius*math.cos(angle)/(2*DZ))
            plane = padded[iy:iy+h,ix:ix+w]
            height2 = plane*plane
            occluded = np.maximum(occluded, (height2/(height2+radius*radius))*(1-radius/96))
        result += occluded
    broad = np.clip(expand(gaussian_filter(result/20, 1.05)),0,1)
    building = distance(blocks>0)
    plants = dots('foliage-collisions')
    from LinkFurniture.link_furniture import contacts
    posts = np.minimum(dots('fixture-collisions', contacts()), dots('garden-collisions'))
    posts = np.minimum(posts, dots('terminal-collisions'))
    ambient = (1-.76*broad)*(1-.32*np.exp(-building*1.5))
    ambient *= (1-.33*np.exp(-plants*plants*2.4)-.14*np.exp(-plants*plants*.15))
    ambient *= 1-.34*np.exp(-posts*posts*3.8)
    # Open glass roofs admit diffuse light. Darken the actual footprints
    # very gently instead of projecting the former multi-storey façades.
    canopy = Image.new('L', (W, H))
    pen = ImageDraw.Draw(canopy)
    station = layer('terminal')
    for roof in station['bus'] + station['metro']:
        draw_rings(pen, np.reshape(roof['outline'], (-1, 2)), [], 1)
    ambient *= 1-.16*gaussian_filter(np.asarray(canopy, dtype='f'), 1.65)
    return np.clip(ambient,.31,1)


def build():
    rng=np.random.default_rng(74236)
    def field(metres):
        return expand(rng.standard_normal((int((NORTH-SOUTH)/metres),int((EAST-WEST)/metres)),dtype=np.float32))
    def ramp(x):
        t=np.clip(x,0,1)
        return t*t*(3-2*t)
    road=curblines()
    scene=visibility(facades())
    gap = distance(road) + distance(~road)
    smooth = gaussian_filter(gap,1.45)
    gutter = np.exp(-1.8*gap)
    wash=.54*field(3.75)+.25*field(1.9)+.18*field(.86)
    pits=.53*field(13)+.31*field(5.1)+.26*field(2.7)+.21*field(.94)
    # Mottling spans many texture tiles. A small crown drains towards the
    # gutter. Traffic scuffs are only visible along continuous carriageways.
    stripe = np.maximum(np.exp(-((smooth-.99)/.35)**2),
                        np.exp(-((smooth-2.54)/.37)**2))*road
    soil = np.clip(.98 + .079*wash + .031*pits - .16*gutter - .09*stripe, .63,1)
    damp = ramp((pits-.08)*.8 + wash*.19 + gutter*.43 + stripe*.14)
    damp = np.clip(.075+damp*.88,0,1)
    scene *= 1 - .17*gutter
    image=np.stack([scene,soil,damp],axis=-1)
    packed=np.uint8(np.clip(np.rint(image*255),0,255))
    for i,channel in enumerate(('sky visibility','surface tint','moisture')):
        print(channel, np.percentile(packed[:,:,i][road],[1,20,50,80,99]))
    Image.fromarray(packed).save(OUTPUT,compress_level=6)
    print(OUTPUT.name,OUTPUT.stat().st_size,'bytes')


if __name__ == '__main__':
    build()
