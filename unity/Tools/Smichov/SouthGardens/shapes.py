"""Small mesh primitives in a local plan frame, all faces wound outwards.

The winding follows the PD01 convention used by Konvarce/layer.py and
buildings.Batch: the face normal is cross(b-a, c-a). Every closed solid omits
its bottom face, which stays below the grass.
"""
from __future__ import annotations

import math

import numpy as np

from buildings import Batch, tint


class Frame:
    """Plan frame: u along `along`, v along `away`, both unit, origin in metres."""

    def __init__(self, origin, along, away):
        self.o = np.asarray(origin, float)
        self.a = np.asarray(along, float)/np.linalg.norm(along)
        self.w = np.asarray(away, float)/np.linalg.norm(away)

    def xz(self, u, v):
        return self.o + self.a*u + self.w*v

    def at(self, u, v, y):
        x, z = self.xz(u, v)
        return np.array([x, y, z])

    def rotated(self, origin_uv, degrees):
        """A child frame at a local point, turned by `degrees` from u towards v."""
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        a = self.a*c + self.w*s
        w = -self.a*s + self.w*c
        return Frame(self.xz(*origin_uv), a, w)

    def yaw(self):
        """Yaw of the u axis, degrees clockwise from north."""
        return math.degrees(math.atan2(self.a[0], self.a[1]))

    def row(self, u0, u1, v0, v1):
        """Collision row [x, z, half width, half length, yaw]: length along u."""
        x, z = self.xz((u0+u1)/2, (v0+v1)/2)
        return [round(float(x), 5), round(float(z), 5), round(abs(v1-v0)/2, 5),
                round(abs(u1-u0)/2, 5), round(self.yaw(), 5)]

    def corners(self, u0, u1, v0, v1):
        return [tuple(self.xz(u, v)) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]


class Mesh:
    """One vertex-coloured batch built from oriented faces."""

    def __init__(self):
        self.batch = Batch()
        self.footprints = []   # plan polygons of every closed solid, for checks

    def face(self, pts, color, outward, corners=None):
        pts = [np.asarray(p, float) for p in pts]
        a, b, c = pts[:3]
        if np.cross(b-a, c-a) @ np.asarray(outward, float) < 0:
            pts = pts[::-1]
            corners = corners[::-1] if corners else None
        if corners:
            self.batch.face([tuple(p) for p in pts], color, corners=corners)
        else:
            self.batch.face([tuple(p) for p in pts], color)

    def block(self, f, u0, u1, v0, v1, low, high, color, *, shade=.78, top=None):
        """Closed box over a local rectangle. `low` and `high` are scalars or
        four heights at (u0,v0), (u1,v0), (u1,v1), (u0,v1)."""
        low = np.broadcast_to(np.asarray(low, float), (4,))
        high = np.broadcast_to(np.asarray(high, float), (4,))
        q = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        bottom = [f.at(u, v, y) for (u, v), y in zip(q, low)]
        upper = [f.at(u, v, y) for (u, v), y in zip(q, high)]
        centre = np.mean(bottom + upper, axis=0)
        foot = tint(color, shade)
        for i in range(4):
            j = (i+1) % 4
            quad = (bottom[i], bottom[j], upper[j], upper[i])
            mid = np.mean(quad, axis=0)
            out = mid - centre
            out[1] = 0
            self.face(quad, color, out, corners=[foot, foot, color, color])
        self.face(upper, top or tint(color, 1.07), (0, 1, 0))
        self.footprints.append(f.corners(u0, u1, v0, v1))

    def pyramid(self, f, u0, u1, v0, v1, base, apex, color):
        """Four sloping faces from a level rectangle to a centre apex (caps)."""
        q = [f.at(u, v, base) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        tip = f.at((u0+u1)/2, (v0+v1)/2, apex)
        for i in range(4):
            j = (i+1) % 4
            out = (q[i]+q[j])/2 - tip
            out[1] = max(out[1], 0) + .05
            self.face((q[i], q[j], tip), tint(color, .93+.04*(i % 2)), out)

    def gable(self, f, u0, u1, v0, v1, eave, ridge, color, under):
        """Pitched roof with the ridge along u, both slopes and the two gable triangles."""
        vm = (v0+v1)/2
        e = [f.at(u, v, eave) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        r0, r1 = f.at(u0, vm, ridge), f.at(u1, vm, ridge)
        mid = f.at((u0+u1)/2, vm, (eave+ridge)/2)
        for quad in ((e[0], e[1], r1, r0), (e[3], e[2], r1, r0)):
            n = np.mean(quad, axis=0) - mid
            n[1] = abs(n[1]) + .3
            self.face(quad, color, n)
            self.face(quad, under, -n)
        for tri, u in (((e[0], e[3], r0), u0), ((e[1], e[2], r1), u1)):
            n = np.asarray(f.at(u, vm, 0)) - np.asarray(f.at((u0+u1)/2, vm, 0))
            self.face(tri, under, n)
            self.face(tri, under, -n)

    def export(self, name):
        mesh = self.batch.export(('South gardens', name), 'FacadeLime')
        mesh['name'] = f'Na Konvářce south gardens · {name}'
        return mesh
