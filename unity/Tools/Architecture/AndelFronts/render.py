"""Offline day and night views of the AndelFronts front (tasks 401–403).

A flat-shaded software z-buffer render of front.py's mesh with the neighbouring
mapped outlines as plain grey blocks at their current game heights. It is not
a Unity frame: no textures, shadows, fog, reflections or the production shader.
Writes views.jpg (three rows: walk view south from Plzeňská, opposite pavement,
mid-street silhouette;
left day, right night). Needs NumPy, Shapely and Pillow.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from shapely.geometry import Point, Polygon
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import front  # noqa: E402
W, H = 640, 360
# Eye 1.6 m above ground on public pavements (positions read from roads.json and the outlines).
VIEWS = {
    'walk': dict(eye=(-86.0, 1.6, -48.0), at=(-80.0, 6.0, -118.0), fov=62),
    'opposite': dict(eye=(-61.0, 1.6, -96.0), at=(-84.0, 8.0, -108.0), fov=70),
    # Silhouette check from mid-street at first-floor height (not a walkable eye point).
    'elevation': dict(eye=(-64.0, 6.0, -103.0), at=(-84.0, 11.0, -103.0), fov=96),
}
SUN = np.array([-0.45, 0.75, -0.48])
SUN = SUN / np.linalg.norm(SUN)
CONTEXT_REACH = 110.0


def context_triangles():
    """Neighbouring outlines (and this building's other walls) as flat-topped blocks."""
    records = json.loads((HERE.parents[1] / 'Smichov/data/buildings.json').read_text(encoding='utf-8'))
    centre = Point(-82, -105)
    tris = []
    for r in records:
        pts = list(zip(r['outline'][::2], r['outline'][1::2]))
        poly = Polygon(pts)
        if r['id'] == front.KEY or poly.distance(centre) > CONTEXT_REACH:
            continue   # front.py draws this building's own shell
        top = max(r['height'], 3.0)
        for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
            a, b, c, d = (ax, 0, az), (bx, 0, bz), (bx, top, bz), (ax, top, az)
            tris += [(a, b, c), (a, c, d)]
        cx, cz = poly.centroid.x, poly.centroid.y
        for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
            tris.append(((cx, top, cz), (ax, top, az), (bx, top, bz)))
    return np.array(tris, dtype=float)


def camera(eye, at, fov):
    eye, at = np.array(eye, float), np.array(at, float)
    f = at - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    scale = 1 / math.tan(math.radians(fov) / 2)
    return eye, f, r, u, scale


def rasterise(tris, colours, view):
    eye, f, r, u, scale = camera(**view)
    rel = tris - eye
    cx, cy, cz = rel @ r, rel @ u, rel @ f
    keep = (cz > 0.3).all(axis=1)
    cx, cy, cz, colours = cx[keep], cy[keep], cz[keep], colours[keep]
    sx = W / 2 + cx / cz * scale * H / 2
    sy = H / 2 - cy / cz * scale * H / 2
    depth = np.full((H, W), np.inf)
    image = np.zeros((H, W, 3))
    for i in range(len(sx)):
        x0, x1 = int(max(sx[i].min(), 0)), int(min(sx[i].max() + 1, W))
        y0, y1 = int(max(sy[i].min(), 0)), int(min(sy[i].max() + 1, H))
        if x0 >= x1 or y0 >= y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
        (ax, bx, qx), (ay, by, qy) = sx[i], sy[i]
        den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
        if abs(den) < 1e-9:
            continue
        w0 = ((by - qy) * (gx - qx) + (qx - bx) * (gy - qy)) / den
        w1 = ((qy - ay) * (gx - qx) + (ax - qx) * (gy - qy)) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not inside.any():
            continue
        z = 1 / (w0 / cz[i, 0] + w1 / cz[i, 1] + w2 / cz[i, 2])
        region = depth[y0:y1, x0:x1]
        hit = inside & (z < region)
        region[hit] = z[hit]
        image[y0:y1, x0:x1][hit] = colours[i]
    sky = np.isinf(depth)
    return image, sky


def shade(tris, base, emissive, night):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    if night:
        light = 0.35 + 0.25 * np.abs(n[:, 1])
        return np.where(emissive[:, None], base, base * light[:, None] + 0.01)
    lambert = np.abs(n @ SUN)
    return base * (0.42 + 0.62 * lambert[:, None])


def scene(night):
    _, _, _, mesh, _ = front.build()
    v = np.array(mesh.v, float)
    tris, base, emissive = [], [], []
    for mat, faces in mesh.f.items():
        if not faces:
            continue
        day, dark, glow = front.MATERIALS[mat]
        tris.append(v[np.array(faces)])
        base.append(np.tile(dark if night else day, (len(faces), 1)))
        emissive.append(np.full(len(faces), glow and night))
    ctx = context_triangles()
    tris.append(ctx)
    base.append(np.tile((0.06, 0.06, 0.07) if night else (0.62, 0.61, 0.60), (len(ctx), 1)))
    emissive.append(np.zeros(len(ctx), bool))
    ground = np.array([t for x in range(-200, 40, 8) for z in range(-260, 50, 8) for t in (
        [(x, -0.01, z), (x + 8, -0.01, z), (x + 8, -0.01, z + 8)],
        [(x, -0.01, z), (x + 8, -0.01, z + 8), (x, -0.01, z + 8)])], float)
    tris.append(ground)
    base.append(np.tile((0.03, 0.03, 0.035) if night else (0.33, 0.33, 0.34), (len(ground), 1)))
    emissive.append(np.zeros(len(ground), bool))
    tris, base, emissive = np.concatenate(tris), np.concatenate(base), np.concatenate(emissive)
    return tris, shade(tris, base, emissive, night)


def panel(view, night, cache):
    tris, colours = cache[night]
    image, sky = rasterise(tris, colours, VIEWS[view])
    rows = np.linspace(0, 1, H)[:, None]
    sky_colour = (np.array([0.02, 0.03, 0.06]) + rows[..., None] * 0.02) if night else \
        (np.array([0.55, 0.68, 0.82]) + rows[..., None] * 0.15)
    image[sky] = np.broadcast_to(sky_colour, (H, 1, 3)).repeat(W, axis=1)[sky]
    return (np.clip(image, 0, 1) ** (1 / 1.6) * 255).astype(np.uint8)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE / 'views.jpg')
    args = parser.parse_args(argv)
    cache = {False: scene(False), True: scene(True)}
    rows = [np.concatenate([panel(v, False, cache), panel(v, True, cache)], axis=1) for v in VIEWS]
    Image.fromarray(np.concatenate(rows, axis=0)).save(args.out, quality=86)
    print(f'wrote {args.out} ({len(cache[False][0])} triangles per frame)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
