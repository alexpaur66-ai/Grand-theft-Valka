"""A small z-buffer rasterizer for offline layout views (no Unity shaders).

Flat Lambert shading from vertex colours, near-plane clipping, glass blended
over the opaque result. It shows layout and occlusion, not the final look.
"""
import math

import numpy as np


class Camera:
    def __init__(self, eye, forward, right, up, vfov, width, height, near=.08, far=400.):
        self.eye = np.asarray(eye, float)
        self.f, self.r, self.u = (np.asarray(v, float) for v in (forward, right, up))
        self.t = math.tan(math.radians(vfov/2))
        self.w, self.h = width, height
        self.aspect = width/height
        self.near, self.far = near, far

    def to_camera(self, p):
        d = p - self.eye
        return np.stack((d @ self.r, d @ self.u, d @ self.f), -1)


def clip_near(tc, near):
    """Clip camera-space triangles (N,3,3) against z = near. Returns triangles and source index."""
    z = tc[:, :, 2]
    inside = z >= near
    keep = inside.all(1)
    out, src = [tc[keep]], [np.flatnonzero(keep)]
    for i in np.flatnonzero(inside.any(1) & ~keep):
        poly = []
        t = tc[i]
        for k in range(3):
            a, b = t[k], t[(k + 1) % 3]
            ia, ib = a[2] >= near, b[2] >= near
            if ia:
                poly.append(a)
            if ia != ib:
                s = (near - a[2])/(b[2] - a[2])
                poly.append(a + (b - a)*s)
        for k in range(1, len(poly) - 1):
            out.append(np.array([[poly[0], poly[k], poly[k + 1]]]))
            src.append(np.array([i]))
    return np.concatenate(out), np.concatenate(src)


def rasterize(cam, tri, col, ids=None, zbuf=None, image=None, idbuf=None, light=(.35, .8, -.45), unlit=None):
    """Draw opaque triangles. Returns (image, zbuf, idbuf)."""
    H, W = cam.h, cam.w
    if zbuf is None:
        zbuf = np.full((H, W), np.inf)
        image = np.zeros((H, W, 3))
        idbuf = np.full((H, W), -1, np.int64)
    if ids is None:
        ids = np.arange(len(tri))
    tc = cam.to_camera(tri.reshape(-1, 3)).reshape(-1, 3, 3)
    far = (tc[:, :, 2] > cam.far).all(1)
    tc, ids2 = tc[~far], np.flatnonzero(~far)
    tc, src = clip_near(tc, cam.near)
    src = ids2[src]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    L = np.asarray(light, float)
    L /= np.linalg.norm(L)
    shade = .45 + .55*np.abs(n @ L)
    if unlit is not None:
        shade = np.where(unlit, 1.0, shade)
    shaded = np.clip(col*shade[:, None], 0, 255)
    sx = (tc[:, :, 0]/tc[:, :, 2]/(cam.t*cam.aspect) + 1)*W/2
    sy = (1 - tc[:, :, 1]/tc[:, :, 2]/cam.t)*H/2
    iz = 1/tc[:, :, 2]
    x0 = np.clip(np.floor(sx.min(1)), 0, W).astype(int)
    x1 = np.clip(np.ceil(sx.max(1)), 0, W).astype(int)
    y0 = np.clip(np.floor(sy.min(1)), 0, H).astype(int)
    y1 = np.clip(np.ceil(sy.max(1)), 0, H).astype(int)
    vis = (x1 > x0) & (y1 > y0)
    for i in np.flatnonzero(vis):
        xs = np.arange(x0[i], x1[i]) + .5
        ys = np.arange(y0[i], y1[i]) + .5
        X, Y = np.meshgrid(xs, ys)
        p0, p1, p2 = sx[i]
        q0, q1, q2 = sy[i]
        d = (p1 - p0)*(q2 - q0) - (p2 - p0)*(q1 - q0)
        if abs(d) < 1e-12:
            continue
        w1 = ((X - p0)*(q2 - q0) - (p2 - p0)*(Y - q0))/d
        w2 = ((p1 - p0)*(Y - q0) - (X - p0)*(q1 - q0))/d
        w0 = 1 - w1 - w2
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not m.any():
            continue
        z = 1/(w0*iz[i, 0] + w1*iz[i, 1] + w2*iz[i, 2])
        sub = zbuf[y0[i]:y1[i], x0[i]:x1[i]]
        m &= z < sub
        if not m.any():
            continue
        sub[m] = z[m]
        image[y0[i]:y1[i], x0[i]:x1[i]][m] = shaded[src[i]]
        idbuf[y0[i]:y1[i], x0[i]:x1[i]][m] = ids[src[i]]
    return image, zbuf, idbuf


def blend_glass(cam, tri, col, image, zbuf, alpha=.22):
    """Tint pixels where glass lies in front of the opaque depth. Returns a mask of glass pixels."""
    gz = np.full_like(zbuf, np.inf)
    gi = np.zeros_like(image)
    gi, gz, _ = rasterize(cam, tri, col, zbuf=gz, image=gi, idbuf=np.full(zbuf.shape, -1, np.int64))
    m = gz < zbuf
    image[m] = image[m]*(1 - alpha) + gi[m]*alpha
    return m
