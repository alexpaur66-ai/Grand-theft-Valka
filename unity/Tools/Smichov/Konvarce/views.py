#!/usr/bin/env python3
"""Offline painter's-algorithm renders of the Konvářce layer (not Unity captures).

Draws the installed Ground.bytes (flat colour per surface kind), Houses.bytes,
Gardens.bytes and Konvarce.bytes with vertex colours and one sun. Foliage,
banks, textures, shadows and the sky model are left out, so the pictures only
judge placement, scale, slope fit and repetition.

    python3 -I unity/Tools/Smichov/Konvarce/views.py   # writes views/*.jpg
"""
import argparse
import gzip
import math
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from geometry import RES, samples  # noqa: E402
from layer import read_pack  # noqa: E402

W, H, SS = 640, 360, 2
EYE = 1.085 + .03
VFOV = 50.0
SUN = np.array([-.45, .8, -.35])
SUN /= np.linalg.norm(SUN)
KINDS = {0: (92, 92, 96), 1: (128, 122, 116), 2: (176, 172, 166), 3: (112, 138, 80),
         4: (170, 158, 132)}


def ground(centre, radius):
    data = gzip.decompress((RES/'Ground.bytes').read_bytes())
    _, groups, _ = struct.unpack_from('<4sII', data)
    offset, out = 12, []
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', data, offset)
        offset += 5
        tri = np.frombuffer(data, '<f4', n*9, offset).reshape(n, 3, 3).astype(float)
        offset += 36*n
        keep = np.hypot(tri[:, :, 0].mean(1)-centre[0], tri[:, :, 2].mean(1)-centre[1]) < radius
        col = np.tile(KINDS.get(kind, (150, 150, 150)), (int(keep.sum()), 1))
        out.append((tri[keep], col.astype(float), False))
    return out


def pack(name, centre, radius, cull=True):
    out = []
    for m in read_pack(RES/name):
        if m['mode'] == 'cutout' or m['colors'] is None:
            continue
        tri = m['positions'][m['indices'].reshape(-1, 3)].astype(float)
        col = m['colors'][m['indices'].reshape(-1, 3), :3].astype(float).mean(1)
        keep = np.hypot(tri[:, :, 0].mean(1)-centre[0], tri[:, :, 2].mean(1)-centre[1]) < radius
        out.append((tri[keep], col[keep]*.93, cull and not m['doubleSided']))
    return out


def render(parts, eye, yaw, pitch, label):
    fy = 1/math.tan(math.radians(VFOV)/2)
    aspect = W/H
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    fwd = np.array([sy*cp, sp, cy*cp])
    right = np.array([cy, 0, -sy])
    up = np.cross(fwd, right)
    polys, depth, colour = [], [], []
    for tri, col, cull in parts:
        rel = tri - eye
        cam = np.stack([rel@right, rel@up, rel@fwd], axis=-1)
        normal = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
        length = np.linalg.norm(normal, axis=1)
        ok = length > 1e-9
        normal[ok] /= length[ok, None]
        facing = (normal*(eye-tri[:, 0])).sum(1)
        if cull:
            ok &= facing > 0
        else:
            normal[facing < 0] *= -1
        ok &= (cam[:, :, 2] > .25).any(1) & (cam[:, :, 2].min(1) < 260)
        light = .42 + .58*np.clip(normal@SUN, 0, 1)
        shade = np.clip(col*light[:, None], 0, 255)
        dist = np.linalg.norm(rel.mean(1), axis=1)
        fog = np.clip((dist-60)/260, 0, .6)[:, None]
        shade = shade*(1-fog) + np.array([200, 208, 216])*fog
        for k in np.nonzero(ok)[0]:
            poly = clip_near(cam[k])
            if len(poly) < 3:
                continue
            p = np.asarray(poly)
            x = (p[:, 0]/p[:, 2]*fy/aspect*.5+.5)*W*SS
            y = (.5-p[:, 1]/p[:, 2]*fy*.5)*H*SS
            if x.max() < 0 or x.min() > W*SS or y.max() < 0 or y.min() > H*SS:
                continue
            polys.append(list(zip(x, y)))
            depth.append(float(np.linalg.norm(p, axis=1).max()*.5 + np.linalg.norm(p.mean(0))*.5))
            colour.append(tuple(int(c) for c in shade[k]))
    image = Image.new('RGB', (W*SS, H*SS), (196, 210, 226))
    draw = ImageDraw.Draw(image)
    for i in np.argsort(depth)[::-1]:
        draw.polygon(polys[i], fill=colour[i])
    image = image.resize((W, H), Image.LANCZOS)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, W, 16), fill=(20, 20, 20))
    draw.text((4, 3), label + '  |  OFFLINE RENDER, not a Unity capture', fill=(255, 255, 255))
    return image


def clip_near(points, near=.25):
    out = []
    for i in range(3):
        a, b = points[i], points[(i+1) % 3]
        if a[2] >= near:
            out.append(a)
        if (a[2] >= near) != (b[2] >= near):
            t = (near-a[2])/(b[2]-a[2])
            out.append(a+(b-a)*t)
    return out


def camera(route, s, direction, side_look, lane=1.6, eye_height=EYE):
    """Eye over the travel lane at station s; direction +1 uphill, -1 back down."""
    st = route[:, 0]
    x, y, z = (np.interp(s, st, route[:, i]) for i in (1, 2, 3))
    x2, z2 = (np.interp(s+direction*2, st, route[:, i]) for i in (1, 3))
    yaw = math.atan2(x2-x, z2-z)
    rx, rz = math.cos(yaw), -math.sin(yaw)
    eye = np.array([x+rx*lane, y+eye_height, z+rz*lane])
    return eye, yaw+math.radians(side_look)


# Walking-eye details from the pavement edge (lane offset, eye 1.6 m).
DETAILS = [('left', 'stone piers at the path gate, walking downhill', 2236, -1, 30, -.2, 3.6),
           ('left', 'bed, lawn and hedge, walking uphill', 2104, 1, -35, -.2, -3.6),
           ('right', 'path gate, walking uphill', 2333, 1, 40, -.22, 3.4),
           ('right', 'bed trimmed before the junction, walking downhill', 2436, -1, -60, -.2, -3.4)]

# Driving height. 'stone' is the left of the climb (2108-2234 m), 'garden'
# the right of the descent (2333-2427 m); file names kept from tasks 36-38.
SHOTS = {
    'stone': [('close uphill, opening at the 2144 m trunk', 2122, 1, -40, -.12),
              ('close uphill, garage and drive', 2170, 1, -40, -.12),
              ('close downhill', 2200, -1, 38, -.12),
              ('close downhill, opening at the 2201 m trunk', 2226, -1, 30, -.12)],
    'garden': [('approach uphill', 2305, 1, 10, -.07), ('close uphill', 2345, 1, 42, -.14),
               ('approach downhill', 2448, -1, -8, -.07), ('close downhill', 2418, -1, -45, -.14)],
}


# Street walls (walls.py): free standing views from the kerb, eye 1.7 m over the
# local paving. (label, eye x, eye z, look-at x, look-at z)
WALL_SHOTS = [('buff brick and slat wall, Pod Zaverkou', -106.5, -1906.5, -122.0, -1890.0),
              ('retaining wall with piers before the 3a-3e row', -128.0, -1884.0, -150.0, -1860.0),
              ('palisade and timber-infill walls, upper Na Konvarce', -60.5, -1908.0, -82.0, -1866.0),
              ('OSM retaining wall 542664297 above the bend', 86.0, -1865.0, 100.0, -1840.0)]


def wall_views(out):
    tiles = []
    for label, ex, ez, lx, lz in WALL_SHOTS:
        parts = ground((ex, ez), 170)
        near = np.concatenate([t[np.hypot(t[:, :, 0].mean(1)-ex, t[:, :, 2].mean(1)-ez) < 4] for t, _, _ in parts])
        eye = np.array([ex, float(near[:, :, 1].mean())+1.7, ez])
        yaw = math.atan2(lx-ex, lz-ez)
        parts += pack('Houses.bytes', (ex, ez), 170) + pack('Gardens.bytes', (ex, ez), 120)
        parts += pack('Konvarce.bytes', (ex, ez), 140)
        tiles.append(render(parts, eye, yaw, -.06, label))
        print('walls', label, flush=True)
    sheet = Image.new('RGB', (W*2, H*2))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 2)*W, (i//2)*H))
    sheet.save(out/'walls.jpg', quality=84)


def main():
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('--out', type=Path, default=HERE/'views')
    cli.add_argument('--without', action='store_true', help='leave the new layer out (before)')
    cli.add_argument('--walls', action='store_true', help='only render views/walls.jpg')
    args = cli.parse_args()
    args.out.mkdir(exist_ok=True)
    if args.walls:
        return wall_views(args.out)
    route = samples()
    for site, shots in SHOTS.items():
        tiles = []
        for label, s, direction, look, pitch in shots:
            eye, yaw = camera(route, s, direction, look)
            centre = (eye[0], eye[2])
            parts = ground(centre, 170) + pack('Houses.bytes', centre, 170)
            parts += pack('Gardens.bytes', centre, 120)
            if not args.without:
                parts += pack('Konvarce.bytes', centre, 140)
            tag = 'before ' if args.without else ''
            tiles.append(render(parts, eye, yaw, pitch,
                                f'{tag}{site} · {label} · station {s} m'))
            print(site, label, flush=True)
        sheet = Image.new('RGB', (W*2, H*2))
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % 2)*W, (i//2)*H))
        name = f'{site}-before.jpg' if args.without else f'{site}.jpg'
        sheet.save(args.out/name, quality=84)
    if args.without:
        return
    tiles = []
    for site, label, s, direction, look, pitch, lane in DETAILS:
        # Pavement eye: route height plus the 0.14 m kerb and a standing eye.
        eye, yaw = camera(route, s, direction, look, lane, 1.6+.14)
        centre = (eye[0], eye[2])
        parts = ground(centre, 120) + pack('Houses.bytes', centre, 120)
        parts += pack('Gardens.bytes', centre, 80) + pack('Konvarce.bytes', centre, 80)
        tiles.append(render(parts, eye, yaw, pitch, f'{site} · {label} · {s} m'))
    sheet = Image.new('RGB', (W*2, H*2))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 2)*W, (i//2)*H))
    sheet.save(args.out/'details.jpg', quality=84)
    wall_views(args.out)


if __name__ == '__main__':
    main()
