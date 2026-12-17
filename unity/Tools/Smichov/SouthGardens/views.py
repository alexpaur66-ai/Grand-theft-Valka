#!/usr/bin/env python3
"""Offline driver-height renders of the south gardens, before and after (not Unity captures).

Uses the painter's renderer of Konvarce/views.py on the installed Ground.bytes,
Houses.bytes, Gardens.bytes, Terminal.bytes and Foliage.bytes, plus this pack.
Unlike that tool it also draws the cutout planting, as shrunken leaf cards
tinted green, so the existing hedges and meadow of Terminal.bytes show in
both pictures. No textures, shadows, sky model or Unity post-processing.

    python3 -I unity/Tools/Smichov/SouthGardens/views.py   # writes views/*.jpg
"""
import importlib.util
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from context import Site  # noqa: E402
from geometry import RES  # noqa: E402
from Konvarce.layer import read_pack  # noqa: E402

spec = importlib.util.spec_from_file_location('konvarce_views', HERE.parent/'Konvarce'/'views.py')
kv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kv)

EYE = kv.EYE           # 1.115 m over the lane, as the task 36-38 views
LANE = 1.6
LEAF = np.array([.42, .55, .30])


def pack(name, centre, radius, *, skip=()):
    out = []
    for m in read_pack(RES/name):
        if m['colors'] is None or m['name'] in skip:
            continue
        tri = m['positions'][m['indices'].reshape(-1, 3)].astype(float)
        col = m['colors'][m['indices'].reshape(-1, 3), :3].astype(float).mean(1)
        keep = np.hypot(tri[:, :, 0].mean(1)-centre[0], tri[:, :, 2].mean(1)-centre[1]) < radius
        tri, col = tri[keep], col[keep]
        if m['mode'] == 'cutout':
            # Leaf cards: shrink each towards its centre so the canopy reads as foliage.
            mid = tri.mean(1, keepdims=True)
            tri = mid + (tri-mid)*.55
            col = col*LEAF
            out.append((tri, col, False))
        else:
            out.append((tri, col*.93, not m['doubleSided']))
    return out


def camera(site, station, direction, look, lane, height, pitch):
    x, z = site.point(station, lane)
    ahead = site.point(station + 2*direction, lane)
    y = float(site.ground([(x, z)])[0]) + height
    yaw = math.atan2(ahead[0]-x, ahead[1]-z) + math.radians(look)
    return np.array([x, y, z]), yaw, pitch


# (label, station, direction +1 south / -1 north, look degrees, lane offset, eye height, pitch)
DRIVER = {
    'east': [('southbound, villa walks and the front fence ahead', 50, 1, -28, LANE, EYE, -.06),
             ('southbound, front fence and gate', 66, 1, -42, LANE, EYE, -.08),
             ('northbound, bin store and fence end', 94, -1, 38, -LANE, EYE, -.08),
             ('northbound, the two letterboxes', 70, -1, 40, -LANE, EYE, -.06)],
    'west': [('southbound, stair up the bank', 80, 1, 34, LANE, EYE, .02),
             ('southbound, washing line and picket fence on the bank', 100, 1, 36, LANE, EYE, .08),
             ('southbound, summerhouse and log store', 124, 1, 34, LANE, EYE, .08),
             ('northbound, log store and summerhouse', 156, -1, -30, -LANE, EYE, .06)],
}
# Standing on the pavement or the road edge (eye 1.6 m over the 0.14 m kerb).
DETAILS = [('east pavement, gate pier and letterbox', 74.5, 1, -62, -4.6, 1.74, -.12),
           ('west road edge, foot of the stair', 85.5, 1, 52, 4.0, 1.74, .05),
           ('east pavement, letterbox post at the north slab walk', 49, 1, -55, -4.4, 1.74, -.16),
           ('west road edge, summerhouse on the bank', 130, 1, 52, 4.0, 1.74, .22)]


def scene(site, eye, with_layer, *, skip_gardens=()):
    centre = (eye[0], eye[2])
    parts = kv.ground(centre, 170)
    for name, r in (('Houses.bytes', 170), ('Gardens.bytes', 120), ('Terminal.bytes', 120),
                    ('Foliage.bytes', 120), ('Fixtures.bytes', 120), ('Konvarce.bytes', 120)):
        parts += pack(name, centre, r)
    if with_layer:
        parts += pack('SouthGardens.bytes', centre, 140, skip=skip_gardens)
    return parts


def sheet(tiles):
    out = Image.new('RGB', (kv.W*2, kv.H*2))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % 2)*kv.W, (i//2)*kv.H))
    return out


def main():
    out = HERE/'views'
    out.mkdir(exist_ok=True)
    site = Site()
    for site_name, shots in [*DRIVER.items(), ('details', DETAILS)]:
        for with_layer in (False, True):
            tiles = []
            for label, s, direction, look, lane, height, pitch in shots:
                eye, yaw, pitch = camera(site, s, direction, look, lane, height, pitch)
                tag = '' if with_layer else 'before · '
                tiles.append(kv.render(scene(site, eye, with_layer), eye, yaw, pitch,
                                       f'{tag}{label} · {s} m'))
            name = f'{site_name}.jpg' if with_layer else f'{site_name}-before.jpg'
            sheet(tiles).save(out/name, quality=84)
            print(name, flush=True)


if __name__ == '__main__':
    main()
