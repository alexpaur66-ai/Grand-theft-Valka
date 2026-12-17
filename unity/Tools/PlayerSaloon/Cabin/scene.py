"""Assemble the pinned saloon body and this cabin as triangles in the body frame.

Shared by checks.py and views.py. Nothing here writes files.
"""
import math

import numpy as np

import cabin as cb


def place(batch, matrix=None, offset=(0, 0, 0)):
    p = batch['positions'].astype(float)
    n = batch['normals'].astype(float)
    if matrix is not None:
        p, n = p @ matrix.T, n @ matrix.T
    return p + offset, n


def wheel_matrix(wheel_deg):
    return cb.rot_x(cb.WHEEL_TILT) @ cb.rot_z(wheel_deg)


def dial_matrix(angle):
    return cb.rot_x(cb.DIAL_TILT) @ cb.rot_z(angle)


def pedal_matrix(pressed):
    """`pressed` 0..1; the pad swings forward (+Z)."""
    return cb.rot_x(-cb.PEDAL_TRAVEL*pressed)


def assemble(wheel_deg=0.0, kmh=0.0, fuel=.5, temp=.5, pedals=0.0, include_body=True, cabin_batches=None):
    """Return a dict of arrays: tri (N,3,3), col (N,3), kind (N,) and part (N,) labels.

    kind: 0 opaque, 1 glass (transparent), 2 unlit markings (opaque).
    """
    tris, cols, kinds, parts = [], [], [], []

    def add(b, matrix=None, offset=(0, 0, 0), kind=0, label=''):
        p, _ = place(b, matrix, offset)
        t = p[b['indices']]
        c = b['colors'][b['indices']][:, :, :3].mean(1) if b.get('colors') is not None else np.full((len(t), 3), 128.)
        tris.append(t)
        cols.append(c)
        kinds.append(np.full(len(t), kind))
        parts.append(np.full(len(t), label, dtype=object))

    if include_body:
        hubs = cb.cs.hubs()
        for b in cb.shell_batches():
            name = b['name']
            if name in hubs:
                add(b, offset=hubs[name], label='body:' + name)
            else:
                add(b, kind=1 if b['mode'] == 'glass' else 0, label='body:' + name)
    for b in (cabin_batches or cb.batches()):
        name = b['name']
        if name == 'wheel':
            add(b, wheel_matrix(wheel_deg), cb.WHEEL_PIVOT, label='cabin:wheel')
        elif name == 'needleSpeed':
            add(b, dial_matrix(cb.speed_angle(kmh)), cb.SPEED_PIVOT, label='cabin:' + name)
        elif name == 'needleFuel':
            add(b, dial_matrix(cb.combi_angle(fuel, True)), cb.COMBI_PIVOT, label='cabin:' + name)
        elif name == 'needleTemp':
            add(b, dial_matrix(cb.combi_angle(temp, False)), cb.COMBI_PIVOT, label='cabin:' + name)
        elif name in cb.PEDALS:
            add(b, pedal_matrix(pedals), cb.PEDALS[name], label='cabin:' + name)
        else:
            kind = 1 if name == 'Glass' else (2 if name == 'Markings' else 0)
            add(b, kind=kind, label='cabin:' + name)
    return dict(tri=np.concatenate(tris), col=np.concatenate(cols), kind=np.concatenate(kinds),
                part=np.concatenate(parts))


def first_hits(origins, targets, tri, chunk=4096):
    """Möller–Trumbore: parameter t in (1e-6, 1) of the first hit on each segment, inf if none,
    plus the index of the triangle hit (-1)."""
    o = np.atleast_2d(origins).astype(float)
    d = np.atleast_2d(targets).astype(float) - o
    if len(o) == 1 and len(d) > 1:
        o = np.repeat(o, len(d), 0)
    best = np.full(len(d), np.inf)
    who = np.full(len(d), -1)
    v0 = tri[:, 0]
    e1 = tri[:, 1] - v0
    e2 = tri[:, 2] - v0
    for s in range(0, len(tri), chunk):
        a, b, c = v0[s:s + chunk], e1[s:s + chunk], e2[s:s + chunk]
        for r0 in range(0, len(d), 256):
            D = d[r0:r0 + 256, None, :]
            O = o[r0:r0 + 256, None, :]
            pvec = np.cross(D, c[None])
            det = np.sum(b[None]*pvec, -1)
            ok = np.abs(det) > 1e-12
            inv = np.where(ok, 1/np.where(ok, det, 1), 0)
            tvec = O - a[None]
            u = np.sum(tvec*pvec, -1)*inv
            qvec = np.cross(tvec, b[None])
            v = np.sum(D*qvec, -1)*inv
            t = np.sum(c[None]*qvec, -1)*inv
            hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6) & (t < 1 - 1e-6)
            t = np.where(hit, t, np.inf)
            j = np.argmin(t, 1)
            tm = t[np.arange(len(t)), j]
            better = tm < best[r0:r0 + 256]
            best[r0:r0 + 256] = np.where(better, tm, best[r0:r0 + 256])
            who[r0:r0 + 256] = np.where(better, j + s, who[r0:r0 + 256])
    return best, who


def point_triangle_distance(p, tri):
    """Distance from one point to each triangle (Ericson, closest point)."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = np.sum(ab*ap, 1), np.sum(ac*ap, 1)
    bp = p - b
    d3, d4 = np.sum(ab*bp, 1), np.sum(ac*bp, 1)
    cp = p - c
    d5, d6 = np.sum(ab*cp, 1), np.sum(ac*cp, 1)
    vc = d1*d4 - d3*d2
    vb = d5*d2 - d1*d6
    va = d3*d6 - d5*d4
    denom = np.where(np.abs(va + vb + vc) > 1e-18, va + vb + vc, 1e-18)
    v, w = vb/denom, vc/denom
    q = a + ab*v[:, None] + ac*w[:, None]
    # Region tests.
    q = np.where(((d1 <= 0) & (d2 <= 0))[:, None], a, q)
    q = np.where(((d3 >= 0) & (d4 <= d3))[:, None], b, q)
    q = np.where(((d6 >= 0) & (d5 <= d6))[:, None], c, q)
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
    q = np.where(m[:, None], a + ab*(d1/np.where(d1 - d3 != 0, d1 - d3, 1))[:, None], q)
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
    q = np.where(m[:, None], a + ac*(d2/np.where(d2 - d6 != 0, d2 - d6, 1))[:, None], q)
    m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
    t = (d4 - d3)/np.where((d4 - d3) + (d5 - d6) != 0, (d4 - d3) + (d5 - d6), 1)
    q = np.where(m[:, None], b + (c - b)*t[:, None], q)
    return np.linalg.norm(q - p, axis=1), q


def view_basis(yaw_deg=0.0, pitch_deg=cb.EYE_PITCH):
    """Unity-style camera: forward, right, up in the body frame (pitch positive = down)."""
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    f = np.array((math.sin(y)*math.cos(p), -math.sin(p), math.cos(y)*math.cos(p)))
    r = np.array((math.cos(y), 0, -math.sin(y)))
    u = np.cross(f, r)
    return f, r, u


def near_corner_distance(aspect, vfov=cb.VFOV, near=cb.NEAR_PLANE):
    t = math.tan(math.radians(vfov/2))
    return near*math.sqrt(1 + t*t + (t*aspect)**2)
