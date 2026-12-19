"""Offline approach views of the corner, day and dusk (tasks 458–460). Writes views.jpg.

A small NumPy z-buffer rasterizer with the shipped Smíchov textures sampled by UV
(nearest) and Lambert sun; dusk darkens everything and lights the glazing warm.
Not a Unity frame: no URP lighting, shadows, fog or the evening-room shader.
Neighbours are grey blocks at their heights.json tops; paving is the pinned #324
prototype. Usage: render.py --route <pinned prototype.geojson>
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, shape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corner  # noqa: E402
import corner_site  # noqa: E402

RES = HERE.parents[2] / 'Assets/PragueDrive/Resources/Smichov'
W, H = 560, 350
SUN = np.array([-.45, .75, -.48])
SUN /= np.linalg.norm(SUN)
VIEWS = {
    # name: eye (x, y, z), target (x, y, z), vertical fov
    'Driver on Svornosti, 30 m before the right turn': ((354.2, 1.15, -114.7), (340.0, 6.0, -139.5), 60),
    'Pavement on Jindricha Plachty, 28 m west': ((316.0, 1.6, -146.6), (342.0, 6.5, -134.0), 60),
}


def texture(name):
    path = RES / name
    img = Image.open(path).convert('RGB')
    if img.width > 1024:
        img = img.resize((1024, img.height * 1024 // img.width))
    return np.asarray(img, np.float32) / 255


def scene(route):
    model = corner.build()
    tex = {'FacadeLime': texture('FacadeLime.png'), 'FacadeBays': texture('FacadeBays.png'),
           'RoofTile': texture('RoofTile.jpg')}
    tris = []
    for m in model['meshes']:
        kind = m['name'].split()[-1]
        p, uv, col = np.asarray(m['positions'], float), np.asarray(m['uvs'], float), np.asarray(m['colors'], float)[:, :3] / 255
        for i in np.asarray(m['indices']).reshape(-1, 3):
            tris.append((p[i], uv[i], col[i], tex[kind], kind == 'FacadeBays'))
    data = corner_site.snapshot()
    heights = {r['target_id']: float(r['top_m']) for r in json.loads((HERE / 'heights.json').read_text())['rows'] if r.get('top_m')}
    grey = np.array([.62, .6, .57])
    for way in corner_site.OPPOSITE:
        ring = corner_site.way_points(data, way)[:-1]
        top = heights.get(str(2 ** 45 + way), 18.0)
        if not Polygon(ring).exterior.is_ccw:
            ring = ring[::-1]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            q = [np.array([a[0], 0, a[1]]), np.array([a[0], top, a[1]]), np.array([b[0], top, b[1]]), np.array([b[0], 0, b[1]])]
            for t in ((0, 1, 2), (0, 2, 3)):
                tris.append((np.array([q[k] for k in t]), None, np.tile(grey, (3, 1)), None, False))
    feats = json.loads(Path(route).read_text())['features']
    colours = {'road': (.33, .33, .34), 'stone': (.4, .38, .36), 'footway': (.55, .54, .52)}
    lift = {'road': 0.0, 'stone': 0.0, 'footway': .02}
    for f in feats:
        kind = f['properties']['kind']
        if kind not in colours:
            continue
        g = shape(f['geometry'])
        for poly in getattr(g, 'geoms', [g]):
            import shapely
            for t in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
                c = np.asarray(t.exterior.coords[:3])
                pts = np.array([[x, lift[kind], z] for x, z in c])
                if math.dist(pts[0][[0, 2]], (340, -135)) > 90:
                    continue
                tris.append((pts, None, np.tile(colours[kind], (3, 1)), None, False))
    return tris


def camera(eye, target, fov):
    eye, target = np.array(eye, float), np.array(target, float)
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    k = (H / 2) / math.tan(math.radians(fov) / 2)
    return eye, f, r, u, k


def draw(tris, cam, dusk):
    eye, f, r, u, k = cam
    sky = np.array([.36, .4, .55]) if dusk else np.array([.72, .8, .9])
    img = np.tile(sky * (1 - np.linspace(0, .3, H))[:, None, None], (1, W, 1)).astype(np.float32)
    ground = np.array([.42, .44, .36]) * (.3 if dusk else 1)
    img[H // 2:] = img[H // 2:] * 0 + ground
    zbuf = np.full((H, W), np.inf, np.float32)
    for pts, uv, col, tex, glass in tris:
        rel = pts - eye
        depth = rel @ f
        if (depth < .2).any():
            continue
        sx = W / 2 + k * (rel @ r) / depth
        sy = H / 2 - k * (rel @ u) / depth
        x0, x1 = int(max(0, math.floor(sx.min()))), int(min(W - 1, math.ceil(sx.max())))
        y0, y1 = int(max(0, math.floor(sy.min()))), int(min(H - 1, math.ceil(sy.max())))
        if x0 > x1 or y0 > y1:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        den = (sy[1] - sy[2]) * (sx[0] - sx[2]) + (sx[2] - sx[1]) * (sy[0] - sy[2])
        if abs(den) < 1e-9:
            continue
        l0 = ((sy[1] - sy[2]) * (X - sx[2]) + (sx[2] - sx[1]) * (Y - sy[2])) / den
        l1 = ((sy[2] - sy[0]) * (X - sx[2]) + (sx[0] - sx[2]) * (Y - sy[2])) / den
        l2 = 1 - l0 - l1
        inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        if not inside.any():
            continue
        inv = l0 / depth[0] + l1 / depth[1] + l2 / depth[2]
        z = 1 / inv
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        take = inside & (z < sub)
        if not take.any():
            continue
        w0, w1, w2 = (l0 / depth[0]) * z, (l1 / depth[1]) * z, (l2 / depth[2]) * z
        base = col[0] * w0[..., None] + col[1] * w1[..., None] + col[2] * w2[..., None]
        if tex is not None:
            uu = uv[0, 0] * w0 + uv[1, 0] * w1 + uv[2, 0] * w2
            vv = uv[0, 1] * w0 + uv[1, 1] * w1 + uv[2, 1] * w2
            th, tw = tex.shape[:2]
            tx = np.mod(np.floor(uu * tw).astype(int), tw)
            ty = np.mod(np.floor((1 - vv) * th).astype(int), th)
            base = base * tex[ty, tx]
        nrm = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        nrm /= np.linalg.norm(nrm)
        light = (.45 + .55 * max(0.0, float(nrm @ SUN))) if not dusk else (.22 + .1 * max(0.0, float(nrm @ SUN)))
        shade = base * light
        if dusk and glass:
            lum = base.mean(-1, keepdims=True)
            shade = shade + np.array([1.0, .74, .45]) * (.25 + .6 * lum)
        sub[take] = z[take]
        img[y0:y1 + 1, x0:x1 + 1][take] = shade[take]
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--route', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=HERE / 'views.jpg')
    args = parser.parse_args(argv)
    tris = scene(args.route)
    panels = []
    for name, (eye, target, fov) in VIEWS.items():
        for dusk in (False, True):
            im = Image.fromarray(draw(tris, camera(eye, target, fov), dusk))
            ImageDraw.Draw(im).text((8, 6), f"{name} · {'dusk' if dusk else 'day'}", fill=(255, 255, 255))
            panels.append(im)
    sheet = Image.new('RGB', (2 * W, 2 * H))
    for i, im in enumerate(panels):
        sheet.paste(im, ((i % 2) * W, (i // 2) * H))
    sheet.save(args.out, quality=82)
    print(args.out, sheet.size)


if __name__ == '__main__':
    raise SystemExit(main())
