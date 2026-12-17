"""Offline views from the saloon driver's eye.

    python3 -B unity/Tools/PlayerSaloon/Cabin/seat_views.py --out DIR [--andel] [--scale 1]

Writes seat-tall.png (4:3), seat-wide.png (21:9), wheel-samples.png and, with
--andel, seat-andel.jpg: the cabin placed on the drive route near Anděl with
the baked street packs the player loads drawn outside. These are flat-shaded
software views (raster.py), not Unity frames; textures, lighting and glass
shaders are not reproduced.
"""
import argparse
import gzip
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cabin as cb  # noqa: E402
import raster  # noqa: E402
import scene  # noqa: E402

REPO = HERE.parents[3]
RES = REPO / 'unity/Assets/PragueDrive/Resources'
# The street packs as listed in Tools/PhotoWalk/world.py (the ones PragueGame.cs loads).
ANDEL_PACKS = ('Smichov/Street', 'Smichov/Details', 'Smichov/Tactile', 'Architecture/Andel',
               'Smichov/Houses', 'Architecture/Distance', 'Smichov/Fixtures', 'Smichov/Foliage', 'Smichov/Bank')
ROUTE = RES / 'Smichov/Route.csv'
ANDEL_S = 45.0          # metres along Route.csv, Plzeňská; the car faces back towards s = 0
SKY = np.array((178, 196, 212.))


def read_pack(path):
    data = gzip.decompress(Path(path).read_bytes())
    size = struct.unpack_from('<I', data, 4)[0]
    off = 8 + size
    out = []
    for b in json.loads(data[8:off])['batches']:
        nv, ni = b['nv'], b['ni']
        p = np.frombuffer(data, '<f4', 3*nv, off).reshape(-1, 3).astype(float); off += 24*nv
        if b['hasUV']:
            off += 8*nv
        c = None
        if b['hasColor']:
            c = np.frombuffer(data, 'u1', 4*nv, off).reshape(-1, 4)[:, :3].astype(float); off += 4*nv
        idx = np.frombuffer(data, '<u4', ni, off).reshape(-1, 3); off += 4*ni
        out.append((b, p, c, idx))
    return out


def route_pose(s):
    rows = [l.strip().split(',') for l in ROUTE.read_text(encoding='utf-8').splitlines()[1:] if l.strip()]
    S = np.array([float(r[0]) for r in rows])
    P = np.array([[float(r[1]), float(r[2]), float(r[3])] for r in rows])
    p = np.array([np.interp(s, S, P[:, k]) for k in range(3)])
    q = np.array([np.interp(s - 2, S, P[:, k]) for k in range(3)])
    d = q - p                        # facing back along the route, towards s = 0
    yaw = math.atan2(d[0], d[2])
    return p, yaw


def to_world(points, pos, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])   # local +Z -> (sin yaw, 0, cos yaw)
    return points @ R.T + pos, R


def camera(aspect_w, aspect_h, scale, yaw_deg=0.0, pitch=cb.EYE_PITCH, pose=None):
    f, r, u = scene.view_basis(yaw_deg, pitch)
    eye = np.array(cb.EYE)
    if pose is not None:
        pos, yaw = pose
        eye, R = to_world(eye[None], pos, yaw)
        eye = eye[0]
        f, r, u = f @ R.T, r @ R.T, u @ R.T
    h = int(360*scale)
    return raster.Camera(eye, f, r, u, cb.VFOV, int(h*aspect_w/aspect_h), h, near=cb.NEAR_PLANE)


def draw_car(cam, sc, pose=None, image=None, zbuf=None):
    tri = sc['tri']
    if pose is not None:
        tri = to_world(tri.reshape(-1, 3), *pose)[0].reshape(-1, 3, 3)
    opaque = sc['kind'] != 1
    if image is None:
        image = np.broadcast_to(SKY, (cam.h, cam.w, 3)).copy()
        zbuf = np.full((cam.h, cam.w), np.inf)
    idbuf = np.full((cam.h, cam.w), -1, np.int64)
    ids = np.flatnonzero(opaque)
    image, zbuf, idbuf = raster.rasterize(cam, tri[opaque], sc['col'][opaque], ids=ids, zbuf=zbuf, image=image,
                                          idbuf=idbuf, unlit=(sc['kind'][opaque] == 2))
    glass = raster.blend_glass(cam, tri[~opaque], sc['col'][~opaque], image, zbuf)
    return image, zbuf, idbuf, glass


def andel_world(cam_eye, radius=220.0):
    tris, cols = [], []
    for name in ANDEL_PACKS:
        path = RES/(name + '.bytes')
        if not path.exists():
            continue
        for b, p, c, idx in read_pack(path):
            t = p[idx]
            cen = t.mean(1)
            keep = np.linalg.norm(cen[:, [0, 2]] - cam_eye[[0, 2]], axis=1) < radius
            if not keep.any():
                continue
            t = t[keep]
            if c is not None:
                col = c[idx[keep]].mean(1)
            else:
                tone = 150. if 'Street' in name else 170.
                col = np.full((len(t), 3), tone)
            tris.append(t)
            cols.append(col)
    return np.concatenate(tris), np.concatenate(cols)


def save(image, path, quality=None):
    img = Image.fromarray(np.clip(image, 0, 255).astype(np.uint8))
    if quality:
        img.save(path, quality=quality)
    else:
        img.save(path)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='/tmp/saloon-cabin')
    ap.add_argument('--scale', type=float, default=1.0)
    ap.add_argument('--andel', action='store_true')
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sc = scene.assemble(wheel_deg=0, kmh=50, fuel=.6, temp=.5)
    for name, (aw, ah) in (('seat-tall.png', (4, 3)), ('seat-wide.png', (21, 9))):
        cam = camera(aw, ah, args.scale)
        image, *_ = draw_car(cam, sc)
        save(image, out/name)
    # Wheel at 0, 90, 180 and 270 degrees, close-up on the cluster through the rim.
    tiles = []
    for deg in (0, 90, 180, 270):
        s2 = scene.assemble(wheel_deg=deg, kmh=deg/270*160, fuel=deg/270, temp=deg/270)
        cam = camera(4, 3, args.scale*.6, pitch=24)
        cam.t = math.tan(math.radians(30/2))
        image, *_ = draw_car(cam, s2)
        img = save(image, out/'_tile.png')
        ImageDraw.Draw(img).text((6, 6), f'wheel {deg} deg', fill=(255, 255, 255))
        tiles.append(img)
    w, h = tiles[0].size
    sheet = Image.new('RGB', (w*2, h*2))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 2)*w, (i//2)*h))
    sheet.save(out/'wheel-samples.png')
    (out/'_tile.png').unlink()
    if args.andel:
        pose = route_pose(ANDEL_S)
        cam = camera(16, 9, args.scale, pose=pose)
        tri, col = andel_world(cam.eye)
        image = np.broadcast_to(SKY, (cam.h, cam.w, 3)).copy()
        image, zbuf, _ = raster.rasterize(cam, tri, col, image=image, zbuf=np.full((cam.h, cam.w), np.inf),
                                          idbuf=np.full((cam.h, cam.w), -1, np.int64), light=(.3, .8, .5))
        image, *_ = draw_car(cam, sc, pose=pose, image=image, zbuf=zbuf)
        save(image, out/'seat-andel.jpg', quality=88)
        print(json.dumps(dict(andel_pose=dict(route_s=ANDEL_S, position=[round(v, 3) for v in pose[0]],
                                              yaw_deg=round(math.degrees(pose[1]), 2)),
                              world_triangles=int(len(tri)))))


if __name__ == '__main__':
    main()
