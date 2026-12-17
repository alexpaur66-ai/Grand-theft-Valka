"""Matched close views of the current and refined style-2 resident.

Reads the posed meshes written by `node check.mjs --dump DIR` and draws them
with a small z-buffer rasteriser (flat Lambert light on the vertex colours,
no texture atlas, no Unity shader). Usage: python3 preview.py DIR OUT.png
"""
import json, sys
import numpy as np
from PIL import Image

def load(path):
    d = json.load(open(path))
    p = np.array(d['positions'], np.float64).reshape(-1, 3)
    c = np.array(d['colors'], np.float64).reshape(-1, 4)[:, :3]
    return p, c, np.array(d['indices'], np.int64).reshape(-1, 3)

def render(mesh, eye, target, fov, size, light=(.4, .7, .6)):
    p, c, tri = mesh
    w, h = size
    f = np.array(target) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    q = p - eye
    x, y, z = q @ r, q @ u, q @ f
    k = (h / 2) / np.tan(np.radians(fov) / 2)
    sx, sy = w / 2 + k * x / z, h / 2 - k * y / z
    img = np.full((h, w, 3), 236.0); zb = np.full((h, w), np.inf)
    a, b, cc = p[tri[:, 0]], p[tri[:, 1]], p[tri[:, 2]]
    n = np.cross(b - a, cc - a); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    view = (a + b + cc) / 3 - eye
    n[(n * view).sum(1) > 0] *= -1  # double-sided
    L = np.array(light) / np.linalg.norm(light)
    shade = .35 + .65 * np.clip(n @ L, 0, 1)
    col = c[tri].mean(1) * shade[:, None]
    for t in range(len(tri)):
        i = tri[t]
        X, Y, Z = sx[i], sy[i], z[i]
        if (Z <= .05).any(): continue
        x0, x1 = max(int(X.min()), 0), min(int(X.max()) + 1, w - 1)
        y0, y1 = max(int(Y.min()), 0), min(int(Y.max()) + 1, h - 1)
        if x0 > x1 or y0 > y1: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
        if abs(d) < 1e-9: continue
        l1 = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / d
        l2 = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / d
        l3 = 1 - l1 - l2
        m = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
        zz = l1 * Z[0] + l2 * Z[1] + l3 * Z[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m &= zz < sub
        sub[m] = zz[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = col[t]
    return img.clip(0, 255).astype(np.uint8)

def main(folder, out):
    old, new = load(f'{folder}/old.json'), load(f'{folder}/new.json')
    top, ground = old[0][:, 1].max(), old[0][:, 1].min()
    chest = ground + .78 * (top - ground)
    views = [  # conversation distance, upper body; then the shoes
        (np.array([.62, chest + .22, 1.0]), [0, chest, .02], 40),
        (np.array([.5, ground + .3, .62]), [.0, ground + .07, .12], 34),
    ]
    rows = []
    for eye, target, fov in views:
        rows.append(np.concatenate([render(old, eye, target, fov, (420, 420)),
                                    np.full((420, 8, 3), 255, np.uint8),
                                    render(new, eye, target, fov, (420, 420))], 1))
    Image.fromarray(np.concatenate(rows, 0)).save(out)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
