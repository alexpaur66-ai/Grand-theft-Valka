"""Planar interior-mirror lens: NumPy twin of Runtime/PlanarMirrorLens.cs.

Saloon body frame: metres, origin on the road midway between the axles,
+X right, +Y up, +Z forward. Same construction as the crossover's
ReverseMirrorShape (main, unity/Assets/PragueDrive/Cabin): the camera sits at
the driver's eye reflected in the glass plane, looks at the middle of the
glass's projected outline and clips at the glass.
"""
import math

import numpy as np

# Pinned cabin: PR #311 head 4001b7a, unity/Tools/PlayerSaloon/Cabin/cabin.py.
EYE = (-0.380, 1.130, -0.020)          # cabin.EYE (Coachwork contract v1)
MOUNT_CENTRE = (0.000, 1.270, 0.365)   # cabin.MIRROR_CENTRE
GLASS_Z_OFFSET = 0.002                 # #311 glass sits 2 mm ahead of MIRROR_CENTRE, facing -Z
GLASS_W, GLASS_H = 0.216, 0.052        # #311 glass grid +-0.108 x +-0.026
CASE = dict(half_w=0.115, half_h=0.032, front=0.030, back=0.004)  # #311 case box, z offsets from MOUNT_CENTRE
STALK_END = (0.000, 1.290, 0.385)      # #311 stalk starts at (x, y + .02, z + .02)
# This packet's change (design value): turned in place, the case's left rear
# corner would come within 0.5 mm of the windscreen, so the aimed head sits
# 20 mm further back (11 mm clearance; see results.json head_clearance).
HEAD_SHIFT_Z = -0.020

# This packet's choice (design value): aim the centre reflection through the
# middle of the back window (pinned body: back-glass centroid x 0.00, z -1.18),
# high enough that the horizon sits in the upper part of the image and no
# cabin part shows (see the aim sweep in README).
AIM = (0.000, 1.230, -1.180)

PIXEL_WIDTH = 384                      # same width as the GT and crossover mirrors
MARGIN = 0.02                          # frustum margin, as the crossover
COLUMNS, ROWS = 12, 4


def unit(v):
    v = np.asarray(v, float)
    return v/np.linalg.norm(v)


class Lens:
    def __init__(self, eye=EYE, centre=None, aim=AIM, width=GLASS_W, height=GLASS_H,
                 pixel_width=PIXEL_WIDTH, margin=MARGIN, normal=None):
        self.eye = np.asarray(eye, float)
        self.centre = np.asarray(centre if centre is not None else
                                 (MOUNT_CENTRE[0], MOUNT_CENTRE[1], MOUNT_CENTRE[2] + GLASS_Z_OFFSET + HEAD_SHIFT_Z), float)
        self.width, self.height = width, height
        if normal is None:
            normal = unit(unit(self.eye - self.centre) + unit(np.asarray(aim, float) - self.centre))
        self.normal = unit(normal)
        n = self.normal
        self.virtual_eye = self.eye - 2*np.dot(self.eye - self.centre, n)*n
        self.forward = self._fit_forward()
        tx, ty = self._fit_frustum()
        self.pixel_width = pixel_width
        self.pixel_height = 2*int(round(pixel_width*ty/tx/2))
        self.tan_x = tx*(1 + margin)
        self.tan_y = self.tan_x*self.pixel_height/pixel_width
        self.vertical_fov = 2*math.degrees(math.atan(self.tan_y))
        self.horizontal_fov = 2*math.degrees(math.atan(self.tan_x))
        f, r, up = self.basis()
        self.near = min(np.dot(c - self.virtual_eye, f) for c in self.corners()) - .01
        self.clip_plane = np.array((np.dot(n, r), np.dot(n, up), -np.dot(n, f),
                                    np.dot(n, self.virtual_eye - self.centre) + .003))

    def axes(self):
        n = self.normal
        u = unit(np.cross((0, 1, 0), n))
        v = np.cross(n, u)
        return n, u, v

    def corners(self):
        _, u, v = self.axes()
        return [self.centre + u*self.width*sx/2 + v*self.height*sy/2 for sy in (-1, 1) for sx in (-1, 1)]

    @staticmethod
    def _basis(f):
        r = unit(np.cross((0, 1, 0), f))
        return f, r, np.cross(f, r)

    def basis(self):
        return self._basis(self.forward)

    def _plane(self, p, f, r, up):
        d = np.asarray(p, float) - self.virtual_eye
        z = d @ f
        return np.stack((d @ r/z, d @ up/z), -1)

    def _fit_forward(self):
        f = unit(self.centre - self.virtual_eye)
        for _ in range(4):
            f, r, up = self._basis(f)
            q = np.array([self._plane(c, f, r, up) for c in self.corners()])
            f = unit(f + r*(q[:, 0].min() + q[:, 0].max())/2 + up*(q[:, 1].min() + q[:, 1].max())/2)
        return f

    def _fit_frustum(self):
        f, r, up = self.basis()
        q = np.abs(np.array([self._plane(c, f, r, up) for c in self.corners()]))
        return q[:, 0].max(), q[:, 1].max()

    def uv(self, p):
        f, r, up = self.basis()
        q = self._plane(p, f, r, up)
        return np.stack((.5 + .5*q[..., 0]/self.tan_x, .5 + .5*q[..., 1]/self.tan_y), -1)

    def glass_grid(self):
        _, u, v = self.axes()
        pts = [self.centre + u*self.width*(i/COLUMNS - .5) + v*self.height*(j/ROWS - .5)
               for j in range(ROWS + 1) for i in range(COLUMNS + 1)]
        return np.array(pts)

    def reflect(self, d):
        n = self.normal
        d = np.asarray(d, float)
        return d - 2*(d @ n)[..., None]*n

    def summary(self):
        return dict(normal=self.normal.round(6).tolist(), centre=self.centre.round(6).tolist(),
                    virtual_eye=self.virtual_eye.round(6).tolist(), forward=self.forward.round(6).tolist(),
                    horizontal_fov=round(self.horizontal_fov, 4), vertical_fov=round(self.vertical_fov, 4),
                    pixels=[self.pixel_width, self.pixel_height], near=round(float(self.near), 5),
                    clip_plane=self.clip_plane.round(6).tolist())


def as_built():
    """#311 as committed: flat glass facing straight back (-Z), not moved."""
    return Lens(centre=(MOUNT_CENTRE[0], MOUNT_CENTRE[1], MOUNT_CENTRE[2] + GLASS_Z_OFFSET), normal=(0, 0, -1))


def aimed():
    return Lens()
