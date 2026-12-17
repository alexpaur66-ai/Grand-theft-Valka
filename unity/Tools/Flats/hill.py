"""Reading nook furniture for the Na Konvářce hill flat (tasks 113–115).

Original fictional designs in oak, brick red and moss. Standalone: call
``build(key, m)`` with key ``armchair``, ``turntable`` or ``floor_lamp`` and a
mesh writer ``m`` that offers ``box``, ``rod``, ``oval`` and ``face``.

Local Unity metres: origin at the centre of the item on the floor, +Y up,
+X to the viewer's right, +Z toward the back wall. The viewer stands at -Z.
``build`` returns a dict of named positions (same frame) for lighting and
animation hooks. ``ANCHORS`` holds the same values without building.
"""
from math import cos, radians, sin, sqrt, pi
import random

KEYS = ('armchair', 'turntable', 'floor_lamp')
SIZES = {  # maximum width × depth × height in metres (brief)
    'armchair': (0.94, 0.91, 1.15),
    'turntable': (1.34, 0.49, 1.10),
    'floor_lamp': (0.50, 0.50, 1.72),
}

OAK = '#a8773f'
OAK_DARK = '#7d5428'
OAK_LIGHT = '#c39457'
BRICK = '#9b3d2b'
BRICK_DARK = '#7a2e21'
MOSS = '#5d6a3a'
MOSS_LIGHT = '#77834c'
MOSS_DARK = '#46512b'
LINEN = '#ddd0b0'
BRASS = '#b08d45'
BLACK = '#171513'
ALU = '#c4c4bf'
SMOKE = '#5a4a3a'
SLEEVES = ('#c9452f', '#e0b84a', '#2f5d6e', '#efe3c8', '#3c3a37', '#7f9a5a',
           '#b86c3a', '#5b4a7a', '#d9d4c6', '#8c2f39', '#406b4d', '#c98f6b')

# Named positions, kept in step with the geometry below.
PLATTER = (0.19, 0.745, -0.03)          # top of the platter at its centre
BULB = (0.0, 1.47, 0.0)                 # centre of the lamp bulb
ANCHORS = {
    'armchair': {'seat_top': (0.0, 0.41, -0.04)},
    'turntable': {'platter_centre': PLATTER, 'record_top': (PLATTER[0], 0.7475, PLATTER[2]),
                  'tonearm_pivot': (0.40, 0.765, 0.08)},
    'floor_lamp': {'bulb': BULB, 'shade_bottom_centre': (0.0, 1.34, 0.0)},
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


def _norm(a):
    n = sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _mean(pts):
    n = float(len(pts))
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)


def _face(m, pts, color, material, away):
    """Emit a planar face whose normal points away from the point ``away``."""
    pts = [tuple(float(c) for c in p) for p in pts]
    n = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
    if _dot(n, _sub(_mean(pts), away)) < 0:
        pts = pts[::-1]
    m.face(pts, color, material)


def _hexa(m, c, color, material):
    """Closed six-sided solid. c[0:4] bottom loop, c[4:8] top loop, same order."""
    inside = _mean(c)
    for q in (c[0:4], c[4:8], (c[0], c[1], c[5], c[4]), (c[1], c[2], c[6], c[5]),
              (c[2], c[3], c[7], c[6]), (c[3], c[0], c[4], c[7])):
        _face(m, q, color, material, inside)


def _skew(m, x0, x1, y0, y1, zf0, zb0, zf1, zb1, color, material):
    """Slab whose front and back lean in Y-Z: planar on every side."""
    _hexa(m, [(x0, y0, zf0), (x1, y0, zf0), (x1, y0, zb0), (x0, y0, zb0),
              (x0, y1, zf1), (x1, y1, zf1), (x1, y1, zb1), (x0, y1, zb1)], color, material)


def _leg(m, foot, top, r_foot, r_top, color, material='wood', sides=10, length=None):
    """Tapered splayed leg whose tilted foot cap rests exactly on y = 0.

    With ``length`` only the first part of the leg (a ferrule) is drawn.
    """
    x, _, z = foot
    y = 0.0
    for _ in range(4):
        d = _norm(_sub(top, (x, y, z)))
        y = r_foot * sqrt(max(0.0, 1.0 - d[1] * d[1]))
    end = top if length is None else _add((x, y, z), _mul(d, length))
    m.rod((x, y, z), end, r_foot, color, material, sides, r_top)
    return (x, y, z)


def _path(m, pts, r, color, material='metal', sides=8):
    for a, b in zip(pts, pts[1:]):
        m.rod(a, b, r, color, material, sides)


def _frustum(m, base, axis, r0, r1, length, n, outer, inner, material='fabric'):
    """Open double-sided shade from ``base`` along unit ``axis``."""
    axis = _norm(axis)
    side = _norm(_cross(axis, (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0)))
    up = _cross(side, axis)
    top = _add(base, _mul(axis, length))
    for i in range(n):
        a0, a1 = 2 * pi * i / n, 2 * pi * (i + 1) / n
        for radial_out, (ra, rb), color in ((True, (r0, r1), outer), (False, (r0 - 0.003, r1 - 0.003), inner)):
            def ring(c, r, a):
                return _add(c, _add(_mul(side, r * cos(a)), _mul(up, r * sin(a))))
            q = [ring(base, ra, a0), ring(base, ra, a1), ring(top, rb, a1), ring(top, rb, a0)]
            mid = _mean(q)
            radial = _sub(mid, _add(base, _mul(axis, _dot(_sub(mid, base), axis))))
            away = _sub(mid, radial) if radial_out else _add(mid, radial)
            _face(m, q, color, material, away)


# ---------------------------------------------------------------- armchair
def _armchair(m):
    rng = random.Random(113)
    # Splayed oak legs with brass ferrules.
    for sx in (-1, 1):
        for front, (fz, tz) in ((True, (-0.385, -0.25)), (False, (0.395, 0.235))):
            top = (sx * 0.30, 0.235, tz)
            foot = _leg(m, (sx * 0.385, 0.0, fz), top, 0.0135, 0.0135, BRASS, 'metal', 10, length=0.035)
            d = _norm(_sub(top, foot))
            m.rod(_add(foot, _mul(d, 0.035)), top, 0.0145, OAK, 'wood', 10, 0.022)
    # Seat frame and side rails.
    m.box((0.0, 0.265, -0.01), (0.66, 0.075, 0.60), OAK, 'wood', 0, 0.008)
    for sx in (-1, 1):
        m.box((sx * 0.365, 0.262, -0.02), (0.06, 0.06, 0.60), OAK_DARK, 'wood', 0, 0.006)
    # Deck and seat cushion with a piped front edge.
    m.box((0.0, 0.312, 0.0), (0.62, 0.03, 0.60), BRICK_DARK, 'fabric')
    m.box((0.0, 0.355, -0.04), (0.64, 0.11, 0.56), BRICK, 'fabric', 0, 0.035)
    m.rod((-0.29, 0.398, -0.318), (0.29, 0.398, -0.318), 0.006, BRICK_DARK, 'fabric', 6)
    # Back: upholstered panel leaning back, framed by oak stiles and rail.
    y0, y1, zf0, zf1, zb0, zb1 = 0.31, 1.00, 0.20, 0.355, 0.28, 0.43

    def zf(y):
        return zf0 + (y - y0) / (y1 - y0) * (zf1 - zf0)

    def zb(y):
        return zb0 + (y - y0) / (y1 - y0) * (zb1 - zb0)
    _skew(m, -0.30, 0.30, y0, y1, zf0, zb0, zf1, zb1, BRICK_DARK, 'fabric')
    for sx in (-1, 1):
        xa, xb = sorted((sx * 0.30, sx * 0.334))
        _skew(m, xa, xb, 0.24, 1.0, zf(0.24) - 0.004, zb(0.24) + 0.004, zf1 - 0.004, zb1 + 0.004, OAK, 'wood')
    _skew(m, -0.337, 0.337, 0.995, 1.03, zf(0.995) - 0.007, zb(0.995) + 0.007,
          zf(1.03) - 0.007, zb(1.03) + 0.007, OAK, 'wood')
    # Loose back cushion with buttons.
    c0, c1 = 0.42, 0.97
    cb0, cb1 = zf(c0) + 0.005, zf(c1) + 0.005
    _skew(m, -0.285, 0.285, c0, c1, cb0 - 0.075, cb0, cb1 - 0.06, cb1, BRICK, 'fabric')
    for row, y in enumerate((0.58, 0.80)):
        for x in (-0.15, 0.0, 0.15):
            front = zf(y) + 0.005 - (0.075 + (y - c0) / (c1 - c0) * (0.06 - 0.075))
            m.oval((x, y, front + 0.002), (0.011, 0.011, 0.006), BRICK_DARK, 'fabric')
    # Arms: upholstered side panels under oak arm boards.
    for sx in (-1, 1):
        m.box((sx * 0.37, 0.445, 0.0), (0.045, 0.30, 0.52), BRICK, 'fabric', 0, 0.012)
        m.box((sx * 0.395, 0.60, -0.03), (0.075, 0.032, 0.64), OAK, 'wood', 0, 0.01)
        m.rod((sx * 0.395, 0.292, -0.305), (sx * 0.395, 0.584, -0.30), 0.019, OAK, 'wood', 10, 0.017)
    # Moss throw over the left arm: knit ribs, hanging side and fringe.
    n = 8
    w = 0.38 / n
    for i in range(n):
        z = -0.18 + w * (i + 0.5)
        lift = 0.003 * (i % 2)
        shade = MOSS if i % 2 == 0 else MOSS_LIGHT
        m.box((-0.394, 0.622 + lift, z), (0.098, 0.012, w - 0.001), shade, 'fabric')
        m.box((-0.439 - 0.002 * (i % 2), 0.47, z), (0.012, 0.30, w - 0.003), shade, 'fabric')
        m.box((-0.342 + 0.002 * (i % 2), 0.53, z), (0.012, 0.18, w - 0.005), shade, 'fabric')
        for t in (-0.25, 0.25):
            x = -0.441 - rng.uniform(0.0, 0.003)
            m.rod((x, 0.322, z + t * w), (x, 0.282 - rng.uniform(0, 0.01), z + t * w), 0.0028, MOSS_DARK, 'fabric', 4)
    # Lumbar pillow.
    m.oval((0.13, 0.52, 0.10), (0.17, 0.11, 0.055), MOSS, 'fabric', 8)
    m.oval((0.13, 0.52, 0.10 - 0.05), (0.04, 0.04, 0.008), LINEN, 'fabric', 8)
    return dict(ANCHORS['armchair'])


# ---------------------------------------------------------------- turntable
def _turntable(m):
    rng = random.Random(114)
    # Short splayed legs.
    for sx in (-1, 1):
        for sz in (-1, 1):
            _leg(m, (sx * 0.60, 0.0, sz * 0.175), (sx * 0.55, 0.165, sz * 0.15), 0.014, 0.02, OAK_DARK)
    # Carcass.
    m.box((0.0, 0.175, 0.0), (1.30, 0.03, 0.44), OAK, 'wood')
    m.box((0.0, 0.625, 0.0), (1.32, 0.03, 0.46), OAK, 'wood', 0, 0.006)
    for sx in (-1, 1):
        m.box((sx * 0.635, 0.40, 0.0), (0.03, 0.42, 0.44), OAK, 'wood')
    m.box((0.0, 0.40, 0.205), (1.24, 0.42, 0.02), OAK_DARK, 'wood')
    m.box((-0.12, 0.40, -0.01), (0.025, 0.42, 0.39), OAK, 'wood')
    # Sliding brick doors on the right.
    m.box((0.12, 0.40, -0.208), (0.37, 0.40, 0.012), BRICK, 'paint', 0, 0.003)
    m.box((0.39, 0.40, -0.222), (0.37, 0.40, 0.012), BRICK, 'paint', 0, 0.003)
    for x, z in ((0.0, -0.2155), (0.51, -0.2295)):
        m.box((x, 0.40, z), (0.022, 0.12, 0.006), OAK_LIGHT, 'wood', 0, 0.002)
    # LP sleeves standing in the open left bay, in partial groups.
    x = -0.612
    i = 0
    while x < -0.17:
        if i in (17, 31):
            x += 0.05  # a gap where records were pulled
        t = rng.choice((0.004, 0.005, 0.006))
        pull = -0.03 if i in (9, 24) else 0.0
        m.box((x + t / 2, 0.19 + 0.1575 + 0.0005, -0.025 + pull + rng.uniform(-0.004, 0.004)),
              (t - 0.0004, 0.315, 0.315), rng.choice(SLEEVES), 'paper')
        x += t
        i += 1
    # Three sleeves lying on the cabinet and one leaning against the wall.
    for k, (yaw, col) in enumerate(((4, SLEEVES[2]), (-7, SLEEVES[0]), (2, SLEEVES[3]))):
        m.box((-0.42 + 0.01 * k, 0.6425 + 0.004 * k, -0.02 + 0.006 * k), (0.315, 0.0035, 0.315), col, 'paper', yaw)
    lx0, lx1, ly0, ly1 = -0.215, 0.10, 0.6405, 0.955
    _hexa(m, [(lx0, ly0, 0.12), (lx1, ly0, 0.12), (lx1, ly0, 0.125), (lx0, ly0, 0.125),
              (lx0, ly1, 0.206), (lx1, ly1, 0.206), (lx1, ly1, 0.211), (lx0, ly1, 0.211)], SLEEVES[1], 'paper')
    # Record player.
    px, py, pz = PLATTER
    m.box((0.25, 0.68, -0.03), (0.44, 0.08, 0.34), OAK_DARK, 'wood', 0, 0.008)
    m.box((0.25, 0.7225, -0.03), (0.42, 0.005, 0.32), ALU, 'metal')
    m.rod((px, 0.725, pz), (px, py, pz), 0.15, ALU, 'metal', 40)
    m.rod((px, py, pz), (px, py + 0.002, pz), 0.149, BLACK, 'paint', 40)
    m.rod((px, py + 0.002, pz), (px, py + 0.0025, pz), 0.045, BRICK, 'paper', 24)
    m.rod((px, py + 0.0025, pz), (px, py + 0.017, pz), 0.0035, ALU, 'metal', 8)
    pv = ANCHORS['turntable']['tonearm_pivot']
    m.rod((pv[0], 0.725, pv[2]), pv, 0.02, BLACK, 'metal', 16)
    tip = (0.265, 0.759, -0.095)
    m.rod(pv, tip, 0.004, ALU, 'metal', 8)
    m.rod(pv, (0.42, 0.765, 0.115), 0.013, BLACK, 'metal', 12)
    m.box((0.262, 0.756, -0.11), (0.018, 0.007, 0.034), BLACK, 'metal', -36)
    m.rod((0.43, 0.725, -0.04), (0.43, 0.758, -0.04), 0.004, ALU, 'metal', 8)
    for kx in (0.38, 0.43):
        m.rod((kx, 0.725, -0.16), (kx, 0.737, -0.16), 0.012, ALU, 'metal', 16)
    # Smoked dust lid, open at 80 degrees about the back hinge.
    hz, hy, a = 0.135, 0.7255, radians(80)

    def lid(x, depth, up):
        return (x, hy + depth * sin(a) + up * cos(a), hz - depth * cos(a) + up * sin(a))
    _hexa(m, [lid(0.035, 0, 0.004), lid(0.465, 0, 0.004), lid(0.465, 0, 0.0), lid(0.035, 0, 0.0),
              lid(0.035, 0.33, 0.004), lid(0.465, 0.33, 0.004), lid(0.465, 0.33, 0.0), lid(0.035, 0.33, 0.0)],
          SMOKE, 'glass')
    for x in (0.09, 0.41):
        m.box((x, 0.735, 0.138), (0.03, 0.02, 0.012), BLACK, 'metal')
    return dict(ANCHORS['turntable'])


# ---------------------------------------------------------------- floor lamp
def _floor_lamp(m):
    hub = (0.0, 0.62, 0.0)
    for k in range(3):
        a = radians(90 + 120 * k)
        foot = (0.225 * cos(a), 0.0, 0.225 * sin(a))
        top = (0.022 * cos(a), hub[1], 0.022 * sin(a))
        _leg(m, foot, top, 0.012, 0.018, OAK)
    m.rod((0.0, 0.585, 0.0), (0.0, 0.665, 0.0), 0.031, BRASS, 'metal', 16)
    m.rod((0.0, 0.665, 0.0), (0.0, 1.30, 0.0), 0.011, BRASS, 'metal', 12)
    m.rod((0.0, 1.30, 0.0), (0.0, 1.405, 0.0), 0.018, BLACK, 'metal', 12)
    m.oval(BULB, (0.03, 0.045, 0.03), '#fff1c8', 'glow')
    # Shade: moss linen outside, pale lining inside, brass rims and spider.
    y0, y1, r0, r1 = 1.34, 1.68, 0.21, 0.13
    _frustum(m, (0.0, y0, 0.0), (0.0, 1.0, 0.0), r0, r1, y1 - y0, 20, MOSS, LINEN)
    for y, r in ((y0, r0 - 0.0015), (y1, r1 - 0.0015)):
        ring = [(r * cos(2 * pi * i / 20), y, r * sin(2 * pi * i / 20)) for i in range(21)]
        _path(m, ring, 0.0035, BRASS, 'metal', 6)
    for k in range(3):
        a = radians(30 + 120 * k)
        m.rod((0.0, 1.40, 0.0), (0.125 * cos(a), y1 - 0.002, 0.125 * sin(a)), 0.0025, BRASS, 'metal', 6)
    # Pull chain with a wooden bead.
    _path(m, [(0.02, 1.37, 0.0), (0.03, 1.28, 0.0), (0.03, 1.22, 0.0)], 0.0012, BRASS, 'metal', 4)
    m.oval((0.03, 1.21, 0.0), (0.008, 0.011, 0.008), OAK_DARK, 'wood')
    # Cable to the floor behind the lamp.
    _path(m, [(0.0, 0.60, 0.028), (0.0, 0.35, 0.09), (0.0, 0.10, 0.16), (0.0, 0.006, 0.22)], 0.004, BLACK, 'fabric', 6)
    return dict(ANCHORS['floor_lamp'])


_BUILDERS = {'armchair': _armchair, 'turntable': _turntable, 'floor_lamp': _floor_lamp}


def build(key, m):
    """Write the item ``key`` into ``m`` and return its named positions."""
    if key not in _BUILDERS:
        raise KeyError('unknown hill item %r, expected one of %s' % (key, ', '.join(KEYS)))
    return _BUILDERS[key](m)
