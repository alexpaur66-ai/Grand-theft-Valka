"""Photographer's work corner for the Anděl city flat (tasks 116–118).

Original fictional designs in cream, petrol blue and walnut. Standalone: call
``build(key, m)`` with key ``desk``, ``chair`` or ``bookcase`` and a mesh
writer ``m`` that offers ``box``, ``rod``, ``oval`` and ``face``.

Local Unity metres: origin at the centre of the item on the floor, +Y up,
+X to the viewer's right, +Z toward the back wall. The viewer stands at -Z.
``build`` returns a dict of named positions (same frame) for lighting and
animation hooks. ``ANCHORS`` holds the same values without building.
"""
from math import cos, radians, sin, sqrt, pi
import random

KEYS = ('desk', 'chair', 'bookcase')
SIZES = {  # maximum width × depth × height in metres (brief)
    'desk': (1.55, 0.71, 1.42),
    'chair': (0.49, 0.53, 0.92),
    'bookcase': (1.26, 0.38, 2.24),
}

CREAM = '#efe5cc'
CREAM_DARK = '#d8c9a6'
PETROL = '#1f5560'
PETROL_DARK = '#163f48'
WALNUT = '#5b3a24'
WALNUT_DARK = '#432a19'
WALNUT_LIGHT = '#7a5233'
BRASS = '#b8954a'
BLACK = '#1b1b1b'
CHROME = '#c9c9c4'
LEATHER = '#262422'
CANE = '#d6c08a'
NEG = '#3b2a1c'
SPINES = ('#1f5560', '#8c2f2f', '#d8c9a6', '#2e2b28', '#6b7d5b', '#b5832f', '#efe5cc',
          '#43566e', '#7a5233', '#a34d2f', '#5a4a6a', '#c9b48a', '#2f4a3e')
PRINT_TONES = ('#8a8378', '#5d574f', '#a99f8c', '#3f3b36', '#b7ab93', '#6f6556')

# Named positions, kept in step with the geometry below.
LAMP_BASE = (-0.56, 0.76, 0.22)
ELBOW = (-0.47, 1.17, 0.17)
HEAD_PIVOT = (-0.24, 1.25, -0.01)
LAMP_AXIS = (0.25, -0.80, -0.40)   # shade opening direction (normalised in code)
CAMERA = (0.12, 0.801, -0.07)     # centre of the camera body
CAMERA_YAW = 22.0


def _norm(a):
    n = sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    return (a[0] / n, a[1] / n, a[2] / n)


def _lamp_points():
    ax = _norm(LAMP_AXIS)
    mouth = tuple(HEAD_PIVOT[i] + ax[i] * 0.12 for i in range(3))
    bulb = tuple(HEAD_PIVOT[i] + ax[i] * 0.06 for i in range(3))
    return ax, mouth, bulb


_AX, _MOUTH, _BULB = _lamp_points()
ANCHORS = {
    'desk': {'lamp_head': tuple(round(c, 4) for c in _MOUTH),
             'lamp_bulb': tuple(round(c, 4) for c in _BULB),
             'lamp_aim': tuple(round(c, 4) for c in _AX),
             'camera_centre': CAMERA,
             'desk_top': (0.0, 0.76, 0.0)},
    'chair': {'seat_top': (0.0, 0.4715, 0.0)},
    'bookcase': {},
}


# ---------------------------------------------------------------- helpers
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _mean(pts):
    n = float(len(pts))
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)


def _face(m, pts, color, material, away):
    pts = [tuple(float(c) for c in p) for p in pts]
    n = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
    if _dot(n, _sub(_mean(pts), away)) < 0:
        pts = pts[::-1]
    m.face(pts, color, material)


def _hexa(m, c, color, material):
    inside = _mean(c)
    for q in (c[0:4], c[4:8], (c[0], c[1], c[5], c[4]), (c[1], c[2], c[6], c[5]),
              (c[2], c[3], c[7], c[6]), (c[3], c[0], c[4], c[7])):
        _face(m, q, color, material, inside)


def _leg(m, foot, top, r_foot, r_top, color, material='wood', sides=10):
    """Tapered leg whose tilted foot cap rests exactly on y = 0."""
    x, _, z = foot
    y = 0.0
    for _ in range(4):
        d = _norm(_sub(top, (x, y, z)))
        y = r_foot * sqrt(max(0.0, 1.0 - d[1] * d[1]))
    m.rod((x, y, z), top, r_foot, color, material, sides, r_top)


def _path(m, pts, r, color, material='wood', sides=8):
    for a, b in zip(pts, pts[1:]):
        m.rod(a, b, r, color, material, sides)


def _frustum(m, base, axis, r0, r1, length, n, outer, inner, material='metal'):
    axis = _norm(axis)
    side = _norm(_cross(axis, (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0)))
    up = _cross(side, axis)
    top = _add(base, _mul(axis, length))

    def ring(c, r, a):
        return _add(c, _add(_mul(side, r * cos(a)), _mul(up, r * sin(a))))
    for i in range(n):
        a0, a1 = 2 * pi * i / n, 2 * pi * (i + 1) / n
        for out, (ra, rb), color in ((True, (r0, r1), outer), (False, (r0 - 0.002, r1 - 0.002), inner)):
            q = [ring(base, ra, a0), ring(base, ra, a1), ring(top, rb, a1), ring(top, rb, a0)]
            mid = _mean(q)
            radial = _sub(mid, _add(base, _mul(axis, _dot(_sub(mid, base), axis))))
            _face(m, q, color, material, _sub(mid, radial) if out else _add(mid, radial))


class _Place:
    """Local group: yaw about +Y (+90 turns local +Z toward +X), then move."""

    def __init__(self, m, origin, yaw=0.0):
        self.m, self.o, self.yaw = m, origin, yaw
        self.c, self.s = cos(radians(yaw)), sin(radians(yaw))

    def p(self, q):
        return (self.o[0] + q[0] * self.c + q[2] * self.s, self.o[1] + q[1],
                self.o[2] - q[0] * self.s + q[2] * self.c)

    def box(self, c, size, color, material='paint', turn=0, radius=0):
        self.m.box(self.p(c), size, color, material, turn + self.yaw, radius)

    def rod(self, a, b, r, color, material='metal', sides=12, top=None):
        self.m.rod(self.p(a), self.p(b), r, color, material, sides, top)

    def oval(self, c, radii, color, material='fabric', turn=0):
        self.m.oval(self.p(c), radii, color, material, turn + self.yaw)


def _rangefinder(g, scale=1.0):
    """Original 1950s-style rangefinder; local origin at body centre, lens toward -Z."""
    k = scale
    g.box((0, 0, 0), (0.138 * k, 0.062 * k, 0.034 * k), LEATHER, 'fabric', 0, 0.006 * k)
    g.box((0, 0.0405 * k, 0), (0.140 * k, 0.019 * k, 0.036 * k), CHROME, 'metal', 0, 0.004 * k)
    g.box((0, -0.0345 * k, 0), (0.137 * k, 0.007 * k, 0.0335 * k), CHROME, 'metal')
    g.rod((0.008 * k, -0.002 * k, -0.017 * k), (0.008 * k, -0.002 * k, -0.034 * k), 0.025 * k, CHROME, 'metal', 24)
    g.rod((0.008 * k, -0.002 * k, -0.034 * k), (0.008 * k, -0.002 * k, -0.052 * k), 0.021 * k, BLACK, 'metal', 24, 0.022 * k)
    g.rod((0.008 * k, -0.002 * k, -0.052 * k), (0.008 * k, -0.002 * k, -0.0535 * k), 0.015 * k, '#2c3d44', 'glass', 20)
    for x, w in ((-0.05, 0.016), (0.04, 0.012)):
        g.box((x * k, 0.042 * k, -0.0186 * k), (w * k, 0.010 * k, 0.002 * k), '#38454a', 'glass')
    g.rod((0.045 * k, 0.050 * k, 0.004 * k), (0.045 * k, 0.057 * k, 0.004 * k), 0.010 * k, CHROME, 'metal', 16)
    g.rod((-0.048 * k, 0.050 * k, 0.004 * k), (-0.048 * k, 0.059 * k, 0.004 * k), 0.008 * k, CHROME, 'metal', 14)
    g.rod((0.025 * k, 0.050 * k, 0.004 * k), (0.025 * k, 0.054 * k, 0.004 * k), 0.004 * k, BLACK, 'metal', 8)


def _twin_lens(g):
    """Box twin-lens reflex camera; origin at body centre, lenses toward -Z."""
    g.box((0, 0, 0), (0.08, 0.13, 0.085), LEATHER, 'fabric', 0, 0.004)
    g.box((0, 0.069, 0), (0.078, 0.008, 0.08), BLACK, 'metal')
    g.box((0, 0.012, -0.0445), (0.07, 0.10, 0.004), CHROME, 'metal')
    for y in (0.035, -0.020):
        g.rod((0, y, -0.0465), (0, y, -0.066), 0.019, BLACK, 'metal', 20)
        g.rod((0, y, -0.066), (0, y, -0.0672), 0.013, '#2c3d44', 'glass', 18)
    g.rod((0.0405, -0.005, 0.0), (0.053, -0.005, 0.0), 0.011, CHROME, 'metal', 16)


def _box_camera(g):
    """Plain box camera with a petrol leatherette band."""
    g.box((0, 0, 0), (0.10, 0.075, 0.07), BLACK, 'paint', 0, 0.004)
    g.box((0, -0.005, 0), (0.1005, 0.03, 0.0705), PETROL, 'fabric')
    g.rod((0.0, 0.0, -0.035), (0.0, 0.0, -0.047), 0.016, CHROME, 'metal', 18)
    g.rod((0.0, 0.0, -0.047), (0.0, 0.0, -0.048), 0.011, '#2c3d44', 'glass', 16)
    g.rod((0.035, 0.0375, 0.02), (0.035, 0.0465, 0.02), 0.006, CHROME, 'metal', 10)


# ---------------------------------------------------------------- desk
def _desk(m):
    rng = random.Random(116)
    # Frame: tapered legs, apron, top with a petrol writing inlay.
    for sx in (-1, 1):
        for sz in (-1, 1):
            _leg(m, (sx * 0.705, 0.0, sz * 0.305), (sx * 0.68, 0.70, sz * 0.285), 0.016, 0.024, WALNUT)
    m.box((0.0, 0.70, 0.0), (1.32, 0.06, 0.58), WALNUT_DARK, 'wood')
    m.box((0.0, 0.745, 0.0), (1.50, 0.03, 0.68), WALNUT, 'wood', 0, 0.008)
    m.box((-0.12, 0.7615, -0.02), (0.66, 0.003, 0.44), PETROL, 'fabric')
    m.box((-0.28, 0.70, -0.293), (0.62, 0.042, 0.008), WALNUT_LIGHT, 'wood', 0, 0.002)
    m.rod((-0.30, 0.70, -0.297), (-0.30, 0.70, -0.31), 0.008, BRASS, 'metal', 12)
    # Drawer pedestal hanging under the right side.
    m.box((0.42, 0.62, 0.0), (0.46, 0.20, 0.60), WALNUT_DARK, 'wood')
    for y, h in ((0.672, 0.088), (0.572, 0.096)):
        m.box((0.42, y, -0.302), (0.44, h, 0.008), PETROL, 'paint', 0, 0.002)
        m.rod((0.37, y, -0.312), (0.47, y, -0.312), 0.005, BRASS, 'metal', 10)
        for x in (0.37, 0.47):
            m.rod((x, y, -0.306), (x, y, -0.312), 0.004, BRASS, 'metal', 8)
        m.box((0.42, y + 0.028, -0.3065), (0.04, 0.014, 0.001), CREAM, 'paper')
    # Articulated lamp, back left.
    bx, by, bz = LAMP_BASE
    m.rod((bx, by, bz), (bx, by + 0.022, bz), 0.075, PETROL_DARK, 'metal', 28, 0.068)
    m.rod((bx, by + 0.022, bz), (bx, by + 0.06, bz), 0.012, CHROME, 'metal', 12)
    m.oval((bx, by + 0.065, bz), (0.016, 0.016, 0.016), CHROME, 'metal')
    m.rod((bx, by + 0.065, bz), ELBOW, 0.0065, PETROL, 'metal', 10)
    m.rod((bx + 0.018, by + 0.075, bz), (ELBOW[0] + 0.018, ELBOW[1] - 0.06, ELBOW[2]), 0.003, CHROME, 'metal', 6)
    m.oval(ELBOW, (0.013, 0.013, 0.013), CHROME, 'metal')
    m.rod(ELBOW, HEAD_PIVOT, 0.0065, PETROL, 'metal', 10)
    m.rod((ELBOW[0] + 0.03, ELBOW[1] + 0.02, ELBOW[2]), (HEAD_PIVOT[0] - 0.03, HEAD_PIVOT[1] + 0.012, HEAD_PIVOT[2]),
          0.003, CHROME, 'metal', 6)
    m.oval(HEAD_PIVOT, (0.012, 0.012, 0.012), CHROME, 'metal')
    back = _sub(HEAD_PIVOT, _mul(_AX, 0.015))
    m.rod(back, _add(HEAD_PIVOT, _mul(_AX, 0.035)), 0.022, PETROL, 'metal', 16)
    # Collar grips the rear ring and the base of the bulb.
    m.rod(_add(HEAD_PIVOT, _mul(_AX, 0.029)), _add(HEAD_PIVOT, _mul(_AX, 0.044)),
          0.031, PETROL, 'metal', 20, 0.030)
    _frustum(m, _add(HEAD_PIVOT, _mul(_AX, 0.035)), _AX, 0.03, 0.075, 0.085, 20, PETROL, CREAM)
    m.oval(_BULB, (0.022, 0.022, 0.022), '#fff0c4', 'glow')
    # Camera on the inlay.
    _rangefinder(_Place(m, CAMERA, CAMERA_YAW))
    # Prints fanned out on the inlay, each with its image area.
    y = 0.763
    for k in range(5):
        cx, cz, yaw = -0.30 + 0.07 * k + rng.uniform(-0.01, 0.01), -0.05 + rng.uniform(-0.04, 0.04), rng.uniform(-25, 25)
        w, d = (0.178, 0.128) if k % 2 == 0 else (0.128, 0.178)
        m.box((cx, y + 0.0005, cz), (w, 0.001, d), '#f3eee2', 'paper', yaw)
        m.box((cx, y + 0.0013, cz), (w - 0.016, 0.0006, d - 0.016), rng.choice(PRINT_TONES), 'paper', yaw)
        y += 0.0018
    # Negative strips and a loupe.
    for k, (cx, cz, yaw) in enumerate(((-0.36, 0.13, 8), (-0.34, 0.17, -4), (0.0, 0.16, 15))):
        m.box((cx, 0.7636 + 0.0012 * k, cz), (0.24, 0.0008, 0.035), NEG, 'paper', yaw)
        for f in range(6):
            fx = -0.10 + 0.04 * f
            p = (cx + fx * cos(radians(yaw)), 0.7643 + 0.0012 * k, cz - fx * sin(radians(yaw)))
            m.box(p, (0.034, 0.0004, 0.024), '#8f6a3c', 'paper', yaw)
    m.rod((-0.10, 0.763, 0.10), (-0.10, 0.795, 0.10), 0.02, BLACK, 'metal', 18, 0.016)
    m.rod((-0.10, 0.795, 0.10), (-0.10, 0.797, 0.10), 0.014, '#9fb4b8', 'glass', 16)
    # Tools: film canisters, a blower brush, scissors, pencil cup.
    for k, (cx, cz) in enumerate(((0.26, 0.15), (0.30, 0.17), (0.285, 0.115))):
        m.rod((cx, 0.76, cz), (cx, 0.81, cz), 0.0155, BLACK, 'paint', 14)
        m.rod((cx, 0.81, cz), (cx, 0.815, cz), 0.0165, '#8a8a86', 'paint', 14)
    m.oval((0.10, 0.781, 0.20), (0.02, 0.02, 0.03), BLACK, 'paint')
    m.rod((0.10, 0.781, 0.17), (0.10, 0.781, 0.12), 0.005, CHROME, 'metal', 8, 0.003)
    m.rod((0.10, 0.781, 0.12), (0.10, 0.781, 0.10), 0.006, CREAM_DARK, 'fabric', 8, 0.009)
    for yaw in (-12, 12):
        m.box((0.36, 0.7612 + (0.001 if yaw > 0 else 0.0), -0.12), (0.006, 0.001, 0.15), CHROME, 'metal', yaw)
    m.oval((0.36, 0.762, -0.205), (0.016, 0.003, 0.012), BLACK, 'paint')
    m.rod((0.55, 0.76, 0.18), (0.55, 0.86, 0.18), 0.038, CREAM, 'ceramic', 20)
    for k in range(5):
        a = 2 * pi * k / 5 + 0.3
        tip = (0.55 + 0.018 * cos(a) + 0.02 * cos(a), 0.93 + 0.012 * (k % 3), 0.18 + 0.018 * sin(a) + 0.02 * sin(a))
        m.rod((0.55 + 0.018 * cos(a), 0.80, 0.18 + 0.018 * sin(a)), tip, 0.0035,
              ('#c9a227', PETROL, '#8c2f2f', BLACK, '#6b7d5b')[k], 'wood', 6)
    return dict(ANCHORS['desk'])


# ---------------------------------------------------------------- chair
def _chair(m):
    seat_y = 0.445
    m.rod((0.0, seat_y, 0.0), (0.0, 0.47, 0.0), 0.205, WALNUT, 'wood', 32)
    m.rod((0.0, 0.47, 0.0), (0.0, 0.4715, 0.0), 0.172, CANE, 'fabric', 32)
    m.rod((0.0, 0.436, 0.0), (0.0, seat_y, 0.0), 0.196, WALNUT_DARK, 'wood', 32)
    # Front legs.
    for sx in (-1, 1):
        _leg(m, (sx * 0.19, 0.0, -0.175), (sx * 0.15, 0.436, -0.125), 0.013, 0.017, WALNUT, 'wood', 10)
    # Back legs run on up as the bentwood back posts.

    def z_back(y):
        return 0.17 + (y - seat_y) * 0.12

    for sx in (-1, 1):
        _leg(m, (sx * 0.17, 0.0, 0.232), (sx * 0.155, seat_y, 0.17), 0.013, 0.016, WALNUT, 'wood', 10)
        _path(m, [(sx * 0.155, seat_y, 0.17), (sx * 0.152, 0.62, z_back(0.62)), (sx * 0.146, 0.80, z_back(0.80))],
              0.0155, WALNUT, 'wood', 10)
    # Outer hoop over the top.
    hoop = []
    for i in range(15):
        t = pi * i / 14
        y = 0.80 + 0.10 * sin(t)
        hoop.append((-0.146 * cos(t), y, z_back(y)))
    _path(m, hoop, 0.0155, WALNUT, 'wood', 10)
    # Inner loop, joined to both rear posts at its widest point.
    loop = []
    for i in range(19):
        t = 2 * pi * i / 18
        y = 0.70 + 0.125 * sin(t)
        loop.append((0.129 * cos(t), y, z_back(y) + 0.002))
    _path(m, loop, 0.011, WALNUT, 'wood', 8)
    # Leg ring.
    ring = [(0.222 * cos(2 * pi * i / 24), 0.26, 0.028 + 0.222 * sin(2 * pi * i / 24) * 0.98) for i in range(25)]
    _path(m, ring, 0.0085, WALNUT_DARK, 'wood', 8)
    return dict(ANCHORS['chair'])


# ---------------------------------------------------------------- bookcase
def _book_run(m, rng, x0, x1, y, depth_front=-0.165, tall=0.30, lean_end=False):
    """Upright books from x0 to x1 on shelf top y; returns where the run ended."""
    x = x0
    while x < x1:
        t = rng.uniform(0.018, 0.045)
        if x + t > x1:
            break
        h = rng.uniform(0.62, 1.0) * tall
        d = rng.uniform(0.15, 0.23)
        zf = depth_front + rng.uniform(0.0, 0.015)
        m.box((x + t / 2, y + h / 2, zf + d / 2), (t - 0.0008, h, d), rng.choice(SPINES), 'paper')
        if rng.random() < 0.35:
            m.box((x + t / 2, y + h * 0.82, zf - 0.0006), (t - 0.004, 0.012, 0.0012), BRASS, 'paper')
        x += t
    if lean_end:
        t, h, d = 0.03, 0.80 * tall, 0.20
        lean = 0.35 * h
        zf = depth_front + 0.005
        col = rng.choice(SPINES)
        bottom = x + 0.002 + lean
        _hexa(m, [(bottom, y, zf), (bottom + t, y, zf), (bottom + t, y, zf + d), (bottom, y, zf + d),
                  (x + 0.002, y + h, zf), (x + 0.002 + t, y + h - t * 0.4, zf),
                  (x + 0.002 + t, y + h - t * 0.4, zf + d), (x + 0.002, y + h, zf + d)], col, 'paper')
        x = bottom + t
    return x


def _book_stack(m, rng, cx, y, n, front=-0.16):
    for k in range(n):
        w, t, d = rng.uniform(0.20, 0.27), rng.uniform(0.022, 0.04), rng.uniform(0.15, 0.20)
        m.box((cx + rng.uniform(-0.01, 0.01), y + t / 2, front + d / 2 + rng.uniform(0, 0.01)), (w, t, d),
              rng.choice(SPINES), 'paper', rng.uniform(-4, 4))
        y += t
    return y


def _photo_box(m, cx, y, color, w=0.22, h=0.12, d=0.30):
    m.box((cx, y + h / 2, -0.155 + d / 2), (w, h, d), color, 'paper', 0, 0.002)
    m.box((cx, y + h - 0.011, -0.155 + d / 2), (w + 0.006, 0.026, d + 0.006), color, 'paper', 0, 0.002)
    m.box((cx, y + h * 0.45, -0.1586), (0.06, 0.03, 0.001), CREAM, 'paper')


def _bookcase(m):
    rng = random.Random(118)
    # Carcass.
    for sx in (-1, 1):
        m.box((sx * 0.615, 1.09875, 0.0), (0.025, 2.1975, 0.36), WALNUT, 'wood')
    m.box((0.0, 2.21, 0.0), (1.26, 0.025, 0.37), WALNUT, 'wood', 0, 0.004)
    m.box((0.0, 2.2305, -0.003), (1.24, 0.019, 0.355), WALNUT_DARK, 'wood', 0, 0.003)
    m.box((0.0, 0.04, 0.0), (1.20, 0.08, 0.33), WALNUT_DARK, 'wood')
    m.box((0.0, 1.14, 0.175), (1.21, 2.12, 0.012), PETROL, 'paint')
    shelves = (0.0925, 0.4925, 0.8925, 1.2925, 1.6925)
    for y in shelves:
        m.box((0.0, y, -0.003), (1.205, 0.025, 0.344), WALNUT_LIGHT if y == 0.0925 else WALNUT, 'wood')
    tops = [y + 0.0125 for y in shelves]
    # Shelf 1 (bottom): archive boxes and tall books.
    x = -0.585
    for color in (CREAM_DARK, PETROL, CREAM_DARK):
        _photo_box(m, x + 0.11, tops[0], color, h=0.15)
        x += 0.232
    _book_run(m, rng, x + 0.02, 0.585, tops[0], tall=0.36)
    # Shelf 2: a long run ending in a leaning book, a camera and a stack.
    x = _book_run(m, rng, -0.585, 0.05, tops[1], tall=0.30, lean_end=True)
    _twin_lens(_Place(m, (0.21, tops[1] + 0.065, -0.02), -10))
    y = _book_stack(m, rng, 0.45, tops[1], 4)
    # Shelf 3: two cameras on a stack, books and photo boxes.
    y = _book_stack(m, rng, -0.45, tops[2], 3)
    _rangefinder(_Place(m, (-0.45, y + 0.0381, -0.06), 15), 1.0)
    _book_run(m, rng, -0.27, 0.12, tops[2], tall=0.28)
    _photo_box(m, 0.26, tops[2], PETROL, w=0.24, h=0.10)
    _photo_box(m, 0.26, tops[2] + 0.102, CREAM, w=0.24, h=0.10)
    _box_camera(_Place(m, (0.48, tops[2] + 0.0375, -0.05), -20))
    # Shelf 4: books in two groups with a framed print propped between.
    _book_run(m, rng, -0.585, -0.20, tops[3], tall=0.30)
    fx0, fx1, fy0, fy1 = -0.16, 0.12, tops[3], tops[3] + 0.21
    _hexa(m, [(fx0, fy0, 0.08), (fx1, fy0, 0.08), (fx1, fy0, 0.098), (fx0, fy0, 0.098),
              (fx0, fy1, 0.135), (fx1, fy1, 0.135), (fx1, fy1, 0.153), (fx0, fy1, 0.153)], WALNUT_DARK, 'wood')
    _hexa(m, [(fx0 + 0.025, fy0 + 0.025, 0.0795), (fx1 - 0.025, fy0 + 0.025, 0.0795),
              (fx1 - 0.025, fy0 + 0.025, 0.0815), (fx0 + 0.025, fy0 + 0.025, 0.0815),
              (fx0 + 0.025, fy1 - 0.025, 0.1265), (fx1 - 0.025, fy1 - 0.025, 0.1265),
              (fx1 - 0.025, fy1 - 0.025, 0.1285), (fx0 + 0.025, fy1 - 0.025, 0.1285)], '#e9e2d0', 'paper')
    _book_run(m, rng, 0.17, 0.585, tops[3], tall=0.27)
    # Shelf 5 (top): boxes, a short run and a stack.
    _photo_box(m, -0.46, tops[4], PETROL, w=0.24, h=0.14)
    _book_run(m, rng, -0.31, 0.20, tops[4], tall=0.30, lean_end=True)
    _book_stack(m, rng, 0.45, tops[4], 5)
    return dict(ANCHORS['bookcase'])


_BUILDERS = {'desk': _desk, 'chair': _chair, 'bookcase': _bookcase}


def build(key, m):
    """Write the item ``key`` into ``m`` and return its named positions."""
    if key not in _BUILDERS:
        raise KeyError('unknown city item %r, expected one of %s' % (key, ', '.join(KEYS)))
    return _BUILDERS[key](m)
