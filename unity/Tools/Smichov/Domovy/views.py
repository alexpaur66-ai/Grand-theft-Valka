"""Offline before/after views of the Domovy layer (not Unity captures).

    python3 unity/Tools/Smichov/Domovy/views.py            # write views/*.jpg
    python3 unity/Tools/Smichov/Domovy/views.py --only west

A small numpy z-buffer rasterizer draws the baked PD01 packs near the block
with their own textures and vertex colours, flat sun shading and haze. There
is no glass reflection, shadow, lightmap, tonemapping or distant skyline, so
compare the left and right halves with each other, not with the game.
Each image pairs the same camera without (left) and with (right) Domovy.bytes.
"""
import argparse
import csv
import glob
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from geometry import RES  # noqa: E402
import domovy  # noqa: E402

RESOURCES = RES.parent
OUT = HERE / 'views'
PACKS = ('Houses', 'Street', 'Foliage', 'Fixtures', 'Gardens', 'Details', 'Bank', 'Tactile', 'Terminal')

_tex = {}


def texture(name):
    if not name:
        return None
    if name not in _tex:
        hits = sorted(glob.glob(str(RESOURCES) + '/' + name + '.*'))
        hits = [h for h in hits if not h.endswith('.meta')]
        if not hits:
            _tex[name] = None
        else:
            im = Image.open(hits[0]).convert('RGBA')
            if im.width > 1024:
                im = im.resize((im.width // 2, im.height // 2), Image.BILINEAR)
            _tex[name] = np.asarray(im).astype(np.float32) / 255
    return _tex[name]


def camera(eye, yaw, pitch=0., hfov=70., size=(960, 540)):
    """yaw: compass bearing clockwise from north (+Z)."""
    y, p = np.radians(yaw), np.radians(pitch)
    fwd = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
    right = np.array([np.cos(y), 0, -np.sin(y)])
    up = np.cross(fwd, right)
    f = size[0] / 2 / np.tan(np.radians(hfov) / 2)
    return dict(eye=np.asarray(eye, float), fwd=fwd, right=right, up=up, f=f, size=size)


def render(cam, batches, sun=(-.45, .78, -.43), far=260.):
    W, H = cam['size']
    sun = np.asarray(sun) / np.linalg.norm(sun)
    color = np.zeros((H, W, 3), np.float32)
    # sky gradient
    t = np.linspace(0, 1, H)[:, None]
    color[:] = (np.array([.62, .74, .88]) * (1 - t) + np.array([.86, .89, .92]) * t)[:, None, :]
    depth = np.full((H, W), np.inf, np.float32)
    E, F, R, U, f = cam['eye'], cam['fwd'], cam['right'], cam['up'], cam['f']
    for b in batches:
        tri = b['indices']
        P = b['positions'].astype(np.float64) - E
        cz = P @ F
        cx = P @ R
        cy = P @ U
        # cull: fully behind near plane or beyond far
        tz = cz[tri]
        keep = (tz.max(1) > .3) & (tz.min(1) < far)
        tri = tri[keep]
        if not len(tri):
            continue
        sx = W / 2 + f * cx / np.maximum(cz, .3)
        sy = H / 2 - f * cy / np.maximum(cz, .3)
        tx, ty = sx[tri], sy[tri]
        keep = (tx.max(1) >= 0) & (tx.min(1) < W) & (ty.max(1) >= 0) & (ty.min(1) < H)
        keep &= cz[tri].min(1) > .3  # simple: drop triangles crossing near plane
        tri = tri[keep]
        if not len(tri):
            continue
        tex = texture(b['texture'])
        cutout = b['mode'] == 'cutout'
        glass = b['mode'] == 'glass'
        nrm = b['normals'].astype(np.float64)
        vc = b['colors'].astype(np.float32) / 255 if b['colors'] is not None else None
        uv = b['uvs']
        for t3 in tri:
            xs, ys = sx[t3], sy[t3]
            x0, x1 = int(max(0, np.floor(xs.min()))), int(min(W - 1, np.ceil(xs.max())))
            y0, y1 = int(max(0, np.floor(ys.min()))), int(min(H - 1, np.ceil(ys.max())))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            (ax, bx, cx_), (ay, by, cy_) = xs, ys
            den = (by - cy_) * (ax - cx_) + (cx_ - bx) * (ay - cy_)
            if abs(den) < 1e-9:
                continue
            l0 = ((by - cy_) * (gx - cx_) + (cx_ - bx) * (gy - cy_)) / den
            l1 = ((cy_ - ay) * (gx - cx_) + (ax - cx_) * (gy - cy_)) / den
            l2 = 1 - l0 - l1
            inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
            if not inside.any():
                continue
            iz = 1 / cz[t3]
            w = l0 * iz[0] + l1 * iz[1] + l2 * iz[2]
            z = 1 / w
            sub = depth[y0:y1 + 1, x0:x1 + 1]
            m = inside & (z < sub)
            if glass:
                m &= False
            if not m.any():
                continue
            p0, p1, p2 = l0 * iz[0] * z, l1 * iz[1] * z, l2 * iz[2] * z
            n = nrm[t3].mean(0)
            n /= max(np.linalg.norm(n), 1e-9)
            if b.get('doubleSided') and n @ (b['positions'][t3].mean(0) - E) > 0:
                n = -n
            shade = .55 + .45 * max(0., float(n @ sun))
            if tex is not None and uv is not None:
                u = p0 * uv[t3[0], 0] + p1 * uv[t3[1], 0] + p2 * uv[t3[2], 0]
                v = p0 * uv[t3[0], 1] + p1 * uv[t3[1], 1] + p2 * uv[t3[2], 1]
                th, tw = tex.shape[:2]
                iu = (np.mod(u, 1) * tw).astype(int) % tw
                iv = ((1 - np.mod(v, 1)) * th).astype(int) % th
                tc = tex[iv, iu]
                if cutout:
                    m &= tc[..., 3] > .5
                rgb = tc[..., :3]
            else:
                rgb = np.ones(gx.shape + (3,), np.float32)
            if vc is not None:
                c = (p0[..., None] * vc[t3[0], :3] + p1[..., None] * vc[t3[1], :3] + p2[..., None] * vc[t3[2], :3])
                rgb = rgb * c
            sub[m] = z[m]
            color[y0:y1 + 1, x0:x1 + 1][m] = rgb[m] * shade
    # distance haze
    fog = 1 - np.exp(-np.where(np.isfinite(depth), depth, 1e4) / 900)
    color = color * (1 - fog[..., None]) + np.array([.80, .85, .90]) * fog[..., None]
    return np.clip(color, 0, 1), depth


def crop(batches, cx, cz, radius):
    out = []
    for b in batches:
        p = b['positions']
        tri = b['indices']
        c = p[tri].mean(1)
        m = np.hypot(c[:, 0] - cx, c[:, 2] - cz) < radius
        if m.any():
            out.append(dict(b, idx=tri[m]))
    return out


def save(img, path):
    Image.fromarray((img * 255 + .5).astype(np.uint8)).save(path)


def stations():
    with (RES / 'Route.csv').open(encoding='utf-8-sig', newline='') as f:
        return np.array([[float(r[k]) for k in ('s', 'x', 'z')] for r in csv.DictReader(f)])


# name: (description, eye from route station s or fixed x/z, eye height, yaw, pitch, hfov)
VIEWS = {
    'approach': ('GT eye at 535 m on Radlická, south past Ostrovského', 535, None, 1.085, 150, -2, 62),
    'radlicka': ('GT eye at 605 m, looking left at the Radlická front', 605, None, 1.085, 75, 4, 70),
    'junction': ('GT eye at 548 m, looking east across the junction along Ostrovského', 548, None, 1.085, 103, 1, 62),
    'za-zenskymi': ('GT eye at 668 m, looking north-east up Za Ženskými domovy', 668, None, 1.085, 60, 2, 66),
    'north-door': ('On foot by the north end of the west wing', None, (-127, -356), 1.6, 120, 8, 60),
    'courtyard': ('On foot on the Ostrovského pavement, looking into the north court', None, (-79, -346.5), 1.6, 186, 6, 70),
    'entrance': ('On foot on the courtyard path at the mapped main entrance', None, (-77.5, -363.5), 1.6, 190, 6, 62),
    'ostrovskeho': ('On foot on Ostrovského by Stroupežnického, looking west', None, (-30, -341), 1.6, 255, 3, 66),
}


def eye(view, ground, route):
    _, s, fixed, height, yaw, pitch, fov = view
    if fixed is None:
        x, z = (np.interp(s, route[:, 0], route[:, i]) for i in (1, 2))
    else:
        x, z = fixed
    y, _ = ground.height([x], [z])
    return [float(x), float(y[0]) + height, float(z)], yaw, pitch, fov


def scene(extra=()):
    packs = [domovy.read_pack(RES / f'{name}.bytes') for name in PACKS]
    packs += [domovy.read_pack(path) for path in extra]
    return crop([b for pack in packs for b in pack], -90, -390, 200)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', help='comma-separated view names')
    args = parser.parse_args()
    names = args.only.split(',') if args.only else list(VIEWS)
    ground, route = domovy.Ground(), stations()
    before, after = scene(), scene([domovy.PACK])
    OUT.mkdir(exist_ok=True)
    for name in names:
        position, yaw, pitch, fov = eye(VIEWS[name], ground, route)
        halves = []
        for label, batches in (('before', before), ('with Domovy', after)):
            image, _ = render(camera(position, yaw, pitch, fov, (640, 360)), batches)
            tile = Image.fromarray((image*255 + .5).astype(np.uint8))
            draw = ImageDraw.Draw(tile)
            draw.rectangle((0, 0, 640, 15), fill=(20, 20, 20))
            draw.text((4, 2), f'Offline geometry check · {label} · {name}', fill=(255, 255, 255))
            halves.append(tile)
        pair = Image.new('RGB', (1280, 360))
        pair.paste(halves[0], (0, 0))
        pair.paste(halves[1], (640, 0))
        pair.save(OUT / f'{name}.jpg', quality=84)
        print(name, VIEWS[name][0], [round(v, 2) for v in position], yaw)


if __name__ == '__main__':
    main()
