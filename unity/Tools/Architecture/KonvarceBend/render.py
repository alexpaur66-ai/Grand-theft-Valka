"""Two matched offline views of the pair, before and after (task 511).

    python3 render.py views.jpg

Flat-shaded software z-buffer: game ground (Smichov/geometry.elevation) on a
1 m grid around the pair, plus either an approximation of today's generic shell
(an extrusion of each outline from the generator's pad rule to the seeded
generic height, 11.2 m and 2.94 m, see README) or this layer. Not Unity frames;
no neighbours, planting or cockpit. Eye 1.1 m over the Na Konvářce drive line, turned towards the pair.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bend  # noqa: E402

W, H, FOV = 480, 270, 68.0
STATIONS = (('uphill', 2185.0, 1), ('downhill', 2265.0, -1))
GENERIC = {'35184422304438': 11.2, '35184753018083': 2.94}   # seeded generic heights, README
SUN = np.array([-.5, .62, -.6]); SUN /= np.linalg.norm(SUN)


def camera(station, sign, target):
    import select_house as S
    st = S.resample(S.route())
    row = min(st, key=lambda r: abs(r[0]-station))
    from geometry import elevation
    _, x, z, hx, hz = row
    y = float(elevation(np.array([x]), np.array([z]))[0]) + 1.1
    eye = np.array([x, y, z])
    look = np.array([target[0]-x, 0, target[1]-z])
    return eye, look/np.linalg.norm(look)


def ground_tris(center):
    from geometry import elevation
    xs = np.arange(center[0]-70, center[0]+70, 2.0)
    zs = np.arange(center[1]-70, center[1]+70, 2.0)
    X, Z = np.meshgrid(xs, zs)
    Y = elevation(X.ravel(), Z.ravel()).reshape(X.shape)
    tris = []
    for i in range(len(zs)-1):
        for j in range(len(xs)-1):
            a = (X[i, j], Y[i, j], Z[i, j]); b = (X[i, j+1], Y[i, j+1], Z[i, j+1])
            c = (X[i+1, j+1], Y[i+1, j+1], Z[i+1, j+1]); d = (X[i+1, j], Y[i+1, j], Z[i+1, j])
            tris += [(np.array([a, c, b]), (120, 132, 98)), (np.array([a, d, c]), (120, 132, 98))]
    return tris


def generic_tris():
    out = []
    for rec in bend.records():
        flat = np.reshape(rec['outline'], (-1, 2))
        from geometry import elevation
        from shapely import Polygon
        pts = np.array(Polygon(flat).exterior.segmentize(2.5).coords)
        base = float(np.median(elevation(pts[:, 0], pts[:, 1])))
        top = base + GENERIC[rec['id']]
        ring = np.vstack([flat, flat[:1]])
        for a, b in zip(ring[:-1], ring[1:]):
            out += [(np.array([(a[0], base-2, a[1]), (b[0], base-2, b[1]), (b[0], top, b[1])]), (200, 190, 170)),
                    (np.array([(a[0], base-2, a[1]), (b[0], top, b[1]), (a[0], top, a[1])]), (200, 190, 170))]
        c = flat.mean(0)
        for a, b in zip(ring[:-1], ring[1:]):
            out.append((np.array([(c[0], top, c[1]), (a[0], top, a[1]), (b[0], top, b[1])]), (150, 90, 70)))
    return out


def layer_tris():
    mesh, _, _ = bend.build()
    return [(p, bend.COLORS[k.lower()]) for k, v in mesh.batches.items() for p, _ in v]


def draw(tris, eye, fwd):
    right = np.cross(fwd, [0, 1, 0]); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    f = (H/2)/np.tan(np.radians(FOV/2))
    img = np.zeros((H, W, 3), np.uint8); img[:] = (190, 205, 220)
    zb = np.full((H, W), np.inf)
    for p, col in tris:
        n = np.cross(p[1]-p[0], p[2]-p[0]); ln = np.linalg.norm(n)
        if ln < 1e-9: continue
        n /= ln
        shade = .45 + .55*abs(float(n @ SUN))
        v = p - eye
        d = v @ fwd
        if (d < .3).any(): continue
        sx = W/2 + f*(v @ right)/d; sy = H/2 - f*(v @ up)/d
        x0, x1 = int(max(0, np.floor(sx.min()))), int(min(W-1, np.ceil(sx.max())))
        y0, y1 = int(max(0, np.floor(sy.min()))), int(min(H-1, np.ceil(sy.max())))
        if x0 > x1 or y0 > y1: continue
        gx, gy = np.meshgrid(np.arange(x0, x1+1)+.5, np.arange(y0, y1+1)+.5)
        (ax, bx, cx), (ay, by, cy) = sx, sy
        den = (by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(den) < 1e-12: continue
        w0 = ((by-cy)*(gx-cx)+(cx-bx)*(gy-cy))/den
        w1 = ((cy-ay)*(gx-cx)+(ax-cx)*(gy-cy))/den
        w2 = 1-w0-w1
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        depth = w0*d[0]+w1*d[1]+w2*d[2]
        sub = zb[y0:y1+1, x0:x1+1]
        m &= depth < sub
        sub[m] = depth[m]
        img[y0:y1+1, x0:x1+1][m] = (np.array(col)*shade).clip(0, 255).astype(np.uint8)
    return img


def main(argv):
    out = argv[0] if argv else '/tmp/views.jpg'
    recs = bend.records()
    c = np.mean([np.reshape(r['outline'], (-1, 2)).mean(0) for r in recs], axis=0)
    ground = ground_tris(c)
    layers = {'today (approximation)': generic_tris(), 'this layer': layer_tris()}
    sheet = Image.new('RGB', (W*2, H*2+40), 'white')
    dr = ImageDraw.Draw(sheet)
    for r, (label, station, sign) in enumerate(STATIONS):
        eye, fwd = camera(station, sign, c)
        for col, (name, tris) in enumerate(layers.items()):
            sheet.paste(Image.fromarray(draw(ground + tris, eye, fwd)), (col*W, 20+r*(H+20)))
            dr.text((col*W+6, 4+r*(H+20)), f'{label} st {station:.0f}: {name}', fill='black')
    sheet.save(out, quality=82)
    print('wrote', out)


if __name__ == '__main__':
    main(sys.argv[1:])
