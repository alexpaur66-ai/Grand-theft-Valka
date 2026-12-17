#!/usr/bin/env python3
"""Paired close views of the bedside lamp in low light (offline, not Unity).

Each view ray-casts the real room triangles from ``light.room()`` per
pixel, then shades the hit with sRGB albedo × (a dim night fill + the warm
lamp term). Three panels per view: installed term (no shadows), with the
six occluder boxes, and the 16-sample traced reference. Flat shading from
vertex colours only, no textures, no baked daylight, no tone curve.

    python3 -B unity/Tools/Flats/LampOcclusion/views.py   # writes views.jpg
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import occlusion as occ  # noqa: E402
from occlusion import light  # noqa: E402

# (name, eye, target) in the flat's local frame. Eye heights are estimates.
VIEWS = (("pillow from the bedside", (-1.25, 1.25, 7.35), (-2.25, .75, 8.45)),
         ("radio and console", (-2.0, 1.15, 7.30), (-1.15, .78, 8.55)))
W, H, FOV = 240, 150, 70


def coloured_room():
    from layout import CITY, Room
    from shell import walls
    from dressing import furnish
    r = Room(CITY)
    walls(r)
    furnish(r)
    p, n, idx, shade, colours = r.geometry()
    n = n / np.linalg.norm(n, axis=1)[:, None]
    srgb = colours[:, :3] / 255.0
    lin = np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)
    return p, n, idx, lin


def first_hit(origin, dirs, tris, far=6.0):
    """Nearest triangle along each ray, brute force in tiles of 64 rays."""
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    t_best = np.full(len(dirs), np.inf)
    i_best = np.full(len(dirs), -1)
    for s in range(0, len(dirs), 64):
        d = dirs[s:s + 64]
        ends = origin + d * far
        lo = np.minimum(origin, ends.min(0)) - 1e-3
        hi = np.maximum(origin, ends.max(0)) + 1e-3
        near = np.flatnonzero(np.all(tris.max(1) >= lo, 1) & np.all(tris.min(1) <= hi, 1))
        if not len(near):
            continue
        a, b, c = v0[near], e1[near], e2[near]
        p = np.cross(d[:, None], c[None])
        det = np.einsum("rtk,tk->rt", p, b)
        ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tv = (origin - a)[None]
        u = np.einsum("rtk,rtk->rt", np.broadcast_to(tv, p.shape), p) * inv
        q = np.cross(np.broadcast_to(tv, p.shape), b[None])
        v = np.einsum("rk,rtk->rt", d, q) * inv
        t = np.einsum("tk,rtk->rt", c, q) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4) & (t < far)
        t = np.where(hit, t, np.inf)
        j = t.argmin(1)
        tb = t[np.arange(len(d)), j]
        t_best[s:s + 64], i_best[s:s + 64] = tb, np.where(np.isfinite(tb), near[j], -1)
    return t_best, i_best


def camera(eye, target):
    eye, target = np.array(eye, float), np.array(target, float)
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 1, 0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    k = np.tan(np.radians(FOV) / 2)
    x = (np.arange(W) + .5) / W * 2 - 1
    y = 1 - (np.arange(H) + .5) / H * 2
    X, Y = np.meshgrid(x * k, y * k * H / W)
    d = f + X[..., None] * r + Y[..., None] * u
    d = d.reshape(-1, 3)
    return eye, d / np.linalg.norm(d, axis=1)[:, None]


def render(samples=16):
    p, n, idx, albedo = coloured_room()
    tris = p[idx]
    tri_n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    tri_n /= np.maximum(np.linalg.norm(tri_n, axis=1), 1e-12)[:, None]
    tri_c = albedo[idx].mean(1)
    rows = []
    for _name, eye, target in VIEWS:
        o, d = camera(eye, target)
        t, i = first_hit(o, d, tris)
        hit = i >= 0
        pts = o + d[hit] * t[hit, None]
        nn = tri_n[i[hit]]
        nn = np.where((np.einsum("ij,ij->i", nn, d[hit]) > 0)[:, None], -nn, nn)
        base = light.transfer(pts, nn)
        boxed = base * occ.shadow(pts, nn)
        traced = base * occ.visibility(pts, nn, tris, occ.bulb_samples(samples))
        panels = []
        for term in (base, boxed, traced):
            rgb = np.zeros((W * H, 3))
            fill = np.array(light.DAYLIGHT["night"][1]) * .6
            rgb[hit] = tri_c[i[hit]] * (fill + light.WARM * light.GAIN * term[:, None])
            rgb = np.clip(rgb * 1.6, 0, 1) ** (1 / 2.2)
            panels.append((rgb.reshape(H, W, 3) * 255).astype(np.uint8))
        rows.append(np.concatenate(panels, 1))
    return np.concatenate(rows, 0)


if __name__ == "__main__":
    Image.fromarray(render()).save(HERE / "views.jpg", quality=82)
