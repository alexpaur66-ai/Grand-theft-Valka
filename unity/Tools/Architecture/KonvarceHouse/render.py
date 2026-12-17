"""Offline proof views of the KonvarceHouse shell (task 421): uphill and downhill, sun and wet dusk.

    python3 render.py [out.jpg]    # default views.jpg here; needs numpy, shapely, Pillow

A flat-shaded software rasteriser with a sun shadow map. It shows only this
shell on the game's ground function (Smichov/geometry.elevation), not the
neighbouring houses, planting or the Unity renderer. Eyes sit 1.2 m above the
drive line at the stated stations, 68 degrees vertical field of view, 16:9.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import house  # noqa: E402

W, H = 640, 360
FOV = 68.0
VIEWS = (('uphill, station 2,312', 2312.0, +1), ('downhill, station 2,392', 2392.0, -1))
SUN = np.array([-0.55, 0.62, -0.56])      # from the south-west, afternoon (design)
SUN /= np.linalg.norm(SUN)


def ground_tris(ground, cx, cz, half=55.0, step=2.5):
    xs = np.arange(cx-half, cx+half+step, step)
    zs = np.arange(cz-half, cz+half+step, step)
    gy = np.array([[float(ground(x, z)) for x in xs] for z in zs])
    tris = []
    for j in range(len(zs)-1):
        for i in range(len(xs)-1):
            a = (xs[i], gy[j, i], zs[j]); b = (xs[i+1], gy[j, i+1], zs[j])
            c = (xs[i+1], gy[j+1, i+1], zs[j+1]); d = (xs[i], gy[j+1, i], zs[j+1])
            tris += [(a, c, b), (a, d, c)]
    return np.array(tris, float)


def road_tris(route, ground, half=3.0):
    pts = np.array([(x, z) for _, x, _, z in route])
    tris = []
    for p, q in zip(pts[:-1], pts[1:]):
        t = q-p
        n = np.array([-t[1], t[0]]) / max(np.linalg.norm(t), 1e-9) * half
        quad = [p+n, q+n, q-n, p-n]
        v = [(x, float(ground(x, z))+0.30, z) for x, z in quad]
        tris += [(v[0], v[2], v[1]), (v[0], v[3], v[2])]
    return np.array(tris, float)


def scene(h, ground):
    items = []
    mid = h['street']['mid']
    for k, (p, i) in h['mesh'].arrays().items():
        items.append((p[i], np.array(house.COLOURS[k], float)/255, k))
    items.append((ground_tris(ground, *mid), np.array((104, 120, 84), float)/255, 'grass'))
    items.append((road_tris(h['route'], ground), np.array((82, 82, 84), float)/255, 'asphalt'))
    return items


def look(eye, target):
    f = target-eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return f, r, u


def raster(tris, cols, eye, target, shade):
    f, r, u = look(eye, target)
    rel = tris - eye
    cam = np.stack([rel @ r, rel @ u, rel @ f], axis=-1)
    k = 1/np.tan(np.radians(FOV/2))
    img = np.zeros((H, W, 3)); img[:] = shade['sky']
    depth = np.full((H, W), np.inf)
    for t in range(len(cam)):
        c = cam[t]
        if (c[:, 2] < 0.2).any():
            continue
        sx = (c[:, 0]/c[:, 2]*k*(H/W)*0.5+0.5)*W
        sy = (0.5-c[:, 1]/c[:, 2]*k*0.5)*H
        x0, x1 = int(max(0, np.floor(sx.min()))), int(min(W-1, np.ceil(sx.max())))
        y0, y1 = int(max(0, np.floor(sy.min()))), int(min(H-1, np.ceil(sy.max())))
        if x0 > x1 or y0 > y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1+1)+.5, np.arange(y0, y1+1)+.5)
        d = (sy[1]-sy[2])*(sx[0]-sx[2])+(sx[2]-sx[1])*(sy[0]-sy[2])
        if abs(d) < 1e-9:
            continue
        l1 = ((sy[1]-sy[2])*(gx-sx[2])+(sx[2]-sx[1])*(gy-sy[2]))/d
        l2 = ((sy[2]-sy[0])*(gx-sx[2])+(sx[0]-sx[2])*(gy-sy[2]))/d
        l3 = 1-l1-l2
        m = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
        if not m.any():
            continue
        z = 1/(l1/c[0, 2]+l2/c[1, 2]+l3/c[2, 2])
        win = depth[y0:y1+1, x0:x1+1]
        m &= z < win
        win[m] = z[m]
        img[y0:y1+1, x0:x1+1][m] = cols[t]
    return img


def shadow_lit(tris, alb, kinds, shade):
    """Per-triangle colour with Lambert sun and a coarse shadow test against the shell."""
    n = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    cen = tris.mean(axis=1)
    occl = np.array([k not in ('grass', 'asphalt') for k in kinds])
    blockers = tris[occl]
    # shadow: ray from centroid toward the sun (Möller-Trumbore, vectorised over blockers)
    e1, e2 = blockers[:, 1]-blockers[:, 0], blockers[:, 2]-blockers[:, 0]
    pv = np.cross(SUN, e2)
    det = np.einsum('ij,ij->i', e1, pv)
    ok = np.abs(det) > 1e-9
    e1, e2, pv, det, v0 = e1[ok], e2[ok], pv[ok], det[ok], blockers[ok, 0]
    lit = np.ones(len(tris))
    for i, c in enumerate(cen):
        o = c + SUN*0.08
        tv = o - v0
        uu = np.einsum('ij,ij->i', tv, pv)/det
        qv = np.cross(tv, e1)
        vv = (qv @ SUN)/det
        tt = np.einsum('ij,ij->i', e2, qv)/det
        if ((uu >= 0) & (vv >= 0) & (uu+vv <= 1) & (tt > 0.02)).any():
            lit[i] = 0
    ndl = np.abs(n @ SUN)            # two-sided; the shadow test removes faces turned away
    col = alb*(shade['ambient'] + shade['sun']*ndl[:, None]*lit[:, None])
    if shade.get('wet'):
        up = np.abs(n[:, 1])
        col = col*np.where(np.array([k in ('grass', 'asphalt', 'coping') for k in kinds])[:, None], 0.6, 0.8)
        col += shade['sky_spec']*up[:, None]**8*0.35
        glass = np.array([k == 'glass' for k in kinds])
        col[glass] = shade['window']        # warm lit windows at dusk (design)
    return np.clip(col, 0, 1), lit


def render(out):
    from PIL import Image, ImageDraw
    ground = house.ground_fn()
    h = house.build(ground)
    items = scene(h, ground)
    tris = np.concatenate([t for t, _, _ in items])
    alb = np.concatenate([np.tile(c, (len(t), 1)) for t, c, _ in items])
    kinds = sum([[k]*len(t) for t, _, k in items], [])
    shades = {
        'sun': {'sky': (0.62, 0.74, 0.88), 'ambient': 0.38, 'sun': 0.75},
        'wet dusk': {'sky': (0.20, 0.24, 0.34), 'ambient': 0.20, 'sun': 0.10, 'wet': True,
                     'sky_spec': np.array((0.30, 0.34, 0.45)), 'window': (0.95, 0.72, 0.42)},
    }
    route = h['route']
    s_arr = np.array([r[0] for r in route])
    tiles, stats = [], {}
    for sname, shade in shades.items():
        cols, lit = shadow_lit(tris, alb, kinds, shade)
        stats[sname] = float(1-lit[[k == 'render' for k in kinds]].mean())
        for label, st, sign in VIEWS:
            i = int(np.argmin(abs(s_arr-st)))
            _, x, y, z = route[i]
            eye = np.array([x, y+1.2, z])
            mid = h['street']['mid']
            target = np.array([mid[0], h['base']+5.0, mid[1]])
            img = raster(tris, cols, eye, target, shade)
            im = Image.fromarray((img*255).astype(np.uint8))
            ImageDraw.Draw(im).text((8, 8), f'{label} · {sname} · {np.linalg.norm(eye[[0, 2]]-np.array(mid)):.1f} m', fill=(255, 255, 255))
            tiles.append(im)
    sheet = Image.new('RGB', (W*2, H*2))
    for k, im in enumerate(tiles):
        sheet.paste(im, ((k % 2)*W, (k//2)*H))
    sheet.save(out, quality=84)
    return stats


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else str(HERE / 'views.jpg')
    print(render(out))
