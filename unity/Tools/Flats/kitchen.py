"""Compact kitchen units shared by both flats (tasks 119–121).

Original fictional designs. Standalone: call ``build(key, m)`` with key
``stove``, ``sink``, ``fridge`` or ``breakfast`` and a mesh writer ``m`` that
offers ``box``, ``rod``, ``oval`` and ``face``. ``build(key, m, tint=1)``
selects the alternate unit tint: 0 = cream and brick (hill flat), 1 = pale
mint and petrol (city flat). Only colours change between tints.

Local Unity metres: origin at the centre of the item on the floor, +Y up,
+X to the viewer's right, +Z toward the back wall. The viewer stands at -Z.
``build`` returns a dict of named positions (same frame). ``ANCHORS`` holds
the same values without building.
"""
from math import cos, sin, sqrt, pi
import random

KEYS = ('stove', 'sink', 'fridge', 'breakfast')
SIZES = {  # maximum width × depth × height in metres (brief)
    'stove': (0.60, 0.60, 1.27),
    'sink': (1.20, 0.60, 1.30),
    'fridge': (0.64, 0.64, 1.78),
    'breakfast': (1.14, 0.72, 1.02),
}

TINTS = (
    {'enamel': '#efe8d6', 'trim': '#9b3d2b', 'unit': '#e6dcc3', 'door': '#efe8d6', 'mug': '#9b3d2b',
     'mug2': '#e9c46a', 'check': '#9b3d2b', 'kettle': '#9b3d2b', 'table': '#a8773f'},
    {'enamel': '#e3ece4', 'trim': '#1f5560', 'unit': '#d3e0d8', 'door': '#e3ece4', 'mug': '#1f5560',
     'mug2': '#efe5cc', 'check': '#1f5560', 'kettle': '#1f5560', 'table': '#5b3a24'},
)

STEEL = '#b9bcbb'
CHROME = '#d2d2cd'
BLACK = '#1a1a1a'
DARK = '#2b2a28'
WHITE = '#f4f2ec'
GLASS = '#8fa6a8'
WOOD = '#b98a55'
CRUST = '#9a5b25'
CRUMB = '#e6cf9c'
COFFEE = '#3a2416'
MAGNETS = ('#c9452f', '#e0b84a', '#2f5d6e', '#6b8f4e', '#e07a5f', '#3d405b', '#f2cc8f')

ANCHORS = {
    'stove': {'kettle_spout': (-0.025, 1.035, -0.12), 'oven_window': (0.0, 0.50, -0.2675),
              'hob_top': (0.0, 0.90, 0.02)},
    'sink': {'tap_outlet': (0.275, 1.07, 0.075), 'bowl_bottom': (0.275, 0.71, 0.0)},
    'fridge': {'handle': (0.235, 1.30, -0.302), 'door_hinge_bottom': (-0.30, 0.20, -0.255)},
    'breakfast': {'table_top': (0.0, 0.76, 0.0), 'mug_a': (-0.16, 0.861, -0.16), 'mug_b': (0.30, 0.861, 0.22),
                  'bread': (0.10, 0.83, 0.02)},
}


# ---------------------------------------------------------------- helpers
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norm(a):
    n = sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    return (a[0] / n, a[1] / n, a[2] / n)


def _path(m, pts, r, color, material='metal', sides=8):
    for a, b in zip(pts, pts[1:]):
        m.rod(a, b, r, color, material, sides)


def _leg(m, foot, top, r_foot, r_top, color, material='wood', sides=10):
    """Tapered leg whose tilted foot cap rests exactly on y = 0."""
    x, _, z = foot
    y = 0.0
    for _ in range(4):
        d = _norm(_sub(top, (x, y, z)))
        y = r_foot * sqrt(max(0.0, 1.0 - d[1] * d[1]))
    m.rod((x, y, z), top, r_foot, color, material, sides, r_top)


def _arc(c, r, a0, a1, n, plane='yz'):
    """Points on an arc; plane 'yz' sweeps from +Z (a=0) through +Y, 'xy' from +X."""
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        if plane == 'yz':
            pts.append((c[0], c[1] + r * sin(a), c[2] + r * cos(a)))
        else:
            pts.append((c[0] + r * cos(a), c[1] + r * sin(a), c[2]))
    return pts


# ---------------------------------------------------------------- stove
def _stove(m, t):
    zc = 0.02                     # body centre in Z: back at 0.29, front at -0.25
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.rod((sx * 0.24, 0.0, zc + sz * 0.22), (sx * 0.24, 0.04, zc + sz * 0.22), 0.018, BLACK, 'metal', 12)
    m.box((0.0, 0.46, zc), (0.56, 0.84, 0.54), t['enamel'], 'ceramic', 0, 0.02)
    m.box((0.0, 0.89, zc), (0.58, 0.02, 0.56), t['enamel'], 'ceramic', 0, 0.006)
    # Back guard with a timer dial.
    m.box((0.0, 1.06, 0.27), (0.58, 0.32, 0.04), t['enamel'], 'ceramic', 0, 0.008)
    m.box((0.0, 1.20, 0.2485), (0.56, 0.02, 0.003), t['trim'], 'paint')
    m.rod((0.0, 1.07, 0.25), (0.0, 1.07, 0.244), 0.045, CHROME, 'metal', 24)
    m.rod((0.0, 1.07, 0.244), (0.0, 1.07, 0.2425), 0.039, WHITE, 'glass', 24)
    m.box((0.0, 1.084, 0.242), (0.003, 0.024, 0.001), BLACK, 'paint')
    # Burners with cast pan supports.
    for bx in (-0.14, 0.14):
        for bz in (-0.12 + zc, 0.12 + zc):
            m.rod((bx, 0.90, bz), (bx, 0.911, bz), 0.075, BLACK, 'metal', 24)
            m.rod((bx, 0.911, bz), (bx, 0.918, bz), 0.034, STEEL, 'metal', 20)
            m.rod((bx - 0.09, 0.925, bz), (bx + 0.09, 0.925, bz), 0.006, BLACK, 'metal', 6)
            m.rod((bx, 0.9235, bz - 0.09), (bx, 0.9235, bz + 0.09), 0.006, BLACK, 'metal', 6)
    # Control strip and knobs.
    front = zc - 0.27
    m.box((0.0, 0.80, front - 0.003), (0.54, 0.08, 0.006), t['trim'], 'paint')
    for i, x in enumerate((-0.20, -0.07, 0.07, 0.20)):
        m.rod((x, 0.80, front - 0.006), (x, 0.80, front - 0.03), 0.021, WHITE, 'ceramic', 18, 0.018)
        m.box((x, 0.80, front - 0.0305), (0.004, 0.024, 0.002), BLACK, 'paint', 0)
    # Oven door with window and bar handle.
    m.box((0.0, 0.47, front - 0.008), (0.50, 0.44, 0.016), t['enamel'], 'ceramic', 0, 0.004)
    m.box((0.0, 0.50, front - 0.0175), (0.30, 0.17, 0.003), GLASS, 'glass')
    m.box((0.0, 0.50, front - 0.01625), (0.33, 0.20, 0.0025), DARK, 'paint')
    m.rod((-0.20, 0.665, front - 0.038), (0.20, 0.665, front - 0.038), 0.01, CHROME, 'metal', 12)
    for x in (-0.18, 0.18):
        m.rod((x, 0.665, front - 0.016), (x, 0.665, front - 0.038), 0.007, CHROME, 'metal', 10)
    # Storage drawer.
    m.box((0.0, 0.14, front - 0.006), (0.50, 0.16, 0.012), t['enamel'], 'ceramic', 0, 0.003)
    m.rod((-0.08, 0.17, front - 0.024), (0.08, 0.17, front - 0.024), 0.008, CHROME, 'metal', 10)
    for x in (-0.07, 0.07):
        m.rod((x, 0.17, front - 0.012), (x, 0.17, front - 0.024), 0.005, CHROME, 'metal', 8)
    # Kettle on the front-left burner.
    kx, kz, ky = -0.14, -0.12 + zc, 0.931
    m.rod((kx, ky, kz), (kx, ky + 0.012, kz), 0.07, BLACK, 'metal', 20)
    m.oval((kx, ky + 0.085, kz), (0.10, 0.08, 0.10), t['kettle'], 'ceramic')
    m.rod((kx, ky + 0.158, kz), (kx, ky + 0.168, kz), 0.045, t['kettle'], 'ceramic', 20)
    m.rod((kx, ky + 0.168, kz), (kx, ky + 0.19, kz), 0.012, BLACK, 'wood', 12)
    spout = ANCHORS['stove']['kettle_spout']
    m.rod((kx + 0.075, ky + 0.06, kz), spout, 0.018, t['kettle'], 'ceramic', 12, 0.009)
    handle = [(kx - 0.06, ky + 0.15, kz)] + [(kx + 0.06 * cos(a), ky + 0.15 + 0.10 * sin(a), kz)
                                             for a in (pi * 0.85, pi * 0.7, pi * 0.5, pi * 0.3, pi * 0.15)] + \
        [(kx + 0.06, ky + 0.15, kz)]
    _path(m, handle, 0.007, BLACK, 'wood', 8)
    return dict(ANCHORS['stove'])


# ---------------------------------------------------------------- sink
def _sink(m, t):
    rng = random.Random(120)
    # Base unit with recessed plinth (toe kick).
    m.box((0.0, 0.035, 0.07), (1.12, 0.07, 0.44), DARK, 'paint')
    m.box((0.0, 0.385, 0.02), (1.16, 0.63, 0.54), t['unit'], 'paint', 0, 0.004)
    # Upper carcass framed around the bowl so its opening stays clear.
    for (xa, xb, za, zb) in ((-0.58, 0.05, -0.25, 0.29), (0.50, 0.58, -0.25, 0.29),
                             (0.05, 0.50, -0.25, -0.17), (0.05, 0.50, 0.17, 0.29)):
        m.box(((xa + xb) / 2, 0.785, (za + zb) / 2), (xb - xa, 0.17, zb - za), t['unit'], 'paint')
    for sx in (-1, 1):
        m.box((sx * 0.287, 0.44, -0.256), (0.562, 0.64, 0.012), t['door'], 'paint', 0, 0.003)
        m.rod((sx * 0.04, 0.68, -0.268), (sx * 0.04, 0.58, -0.268), 0.007, CHROME, 'metal', 10)
        for y in (0.67, 0.59):
            m.rod((sx * 0.04, y, -0.262), (sx * 0.04, y, -0.268), 0.005, CHROME, 'metal', 8)
        m.box((sx * 0.287, 0.815, -0.256), (0.562, 0.075, 0.012), t['door'], 'paint', 0, 0.003)
        m.rod((sx * 0.25, 0.815, -0.268), (sx * 0.32, 0.815, -0.268), 0.006, CHROME, 'metal', 10)
    m.box((0.0, 0.7745, -0.257), (1.14, 0.006, 0.010), t['trim'], 'paint')
    # Steel top around a bowl opening (x 0.05..0.50, z -0.17..0.17), drainer on the left.
    y0, y1 = 0.87, 0.90
    for (xa, xb, za, zb) in ((-0.60, 0.05, -0.27, 0.30), (0.50, 0.60, -0.27, 0.30),
                             (0.05, 0.50, -0.27, -0.17), (0.05, 0.50, 0.17, 0.30)):
        m.box(((xa + xb) / 2, (y0 + y1) / 2, (za + zb) / 2), (xb - xa, y1 - y0, zb - za), STEEL, 'metal')
    m.box((0.0, 0.94, 0.295), (1.20, 0.08, 0.01), STEEL, 'metal')
    for k in range(9):
        x = -0.53 + 0.06 * k
        m.box((x, 0.9015, -0.03), (0.012, 0.003, 0.36), CHROME, 'metal')
    # Bowl: floor, four inner walls and the drain.
    m.box((0.275, 0.705, 0.0), (0.45, 0.01, 0.34), STEEL, 'metal')
    for (cx, cz, sx, sz) in ((0.0525, 0.0, 0.005, 0.34), (0.4975, 0.0, 0.005, 0.34),
                             (0.275, -0.1675, 0.435, 0.005), (0.275, 0.1675, 0.435, 0.005)):
        m.box((cx, 0.79, cz), (sx, 0.16, sz), STEEL, 'metal')
    m.rod((0.275, 0.71, 0.0), (0.275, 0.7112, 0.0), 0.032, DARK, 'metal', 20)
    m.rod((0.275, 0.7112, 0.0), (0.275, 0.7125, 0.0), 0.012, CHROME, 'metal', 12)
    # Gooseneck tap with two cross handles.
    tx, tz = 0.275, 0.235
    m.rod((tx, y1, tz), (tx, 0.95, tz), 0.024, CHROME, 'metal', 16, 0.02)
    neck = [(tx, 0.95, tz), (tx, 1.08, tz)] + _arc((tx, 1.08, 0.155), 0.08, 0.0, pi, 8)[1:]
    neck[-1] = (tx, 1.08, 0.075)
    _path(m, neck, 0.011, CHROME, 'metal', 12)
    out = ANCHORS['sink']['tap_outlet']
    m.rod((tx, 1.08, 0.075), out, 0.013, CHROME, 'metal', 12)
    for sx in (-1, 1):
        hx = tx + sx * 0.09
        m.rod((hx, y1, tz), (hx, 0.935, tz), 0.018, CHROME, 'metal', 12)
        m.rod((hx - 0.025, 0.94, tz), (hx + 0.025, 0.94, tz), 0.005, CHROME, 'metal', 8)
        m.rod((hx, 0.94, tz - 0.025), (hx, 0.94, tz + 0.025), 0.005, CHROME, 'metal', 8)
        m.oval((hx, 0.947, tz), (0.008, 0.006, 0.008), t['trim'], 'ceramic')
    # Wire drying rack with plates, cups, a glass and a cutlery pot.
    ry = 0.906
    for z in (-0.20, 0.20):
        m.rod((-0.56, ry, z), (-0.07, ry, z), 0.004, CHROME, 'metal', 6)
    for x in (-0.56, -0.07):
        m.rod((x, ry, -0.20), (x, ry, 0.20), 0.004, CHROME, 'metal', 6)
    # Crossbars carry the cups, the upright plates and both rows of tines.
    for z in (-0.125, 0.02, 0.07, 0.12):
        m.rod((-0.56, ry, z), (-0.07, ry, z), 0.0045, CHROME, 'metal', 8)
    for k in range(12):
        x = -0.54 + 0.04 * k
        m.rod((x, ry, 0.02), (x, 0.99, 0.02), 0.0025, CHROME, 'metal', 4)
        m.rod((x, ry, 0.12), (x, 1.02, 0.12), 0.0025, CHROME, 'metal', 4)
    for k in range(6):
        x = -0.52 + 0.04 * k + 0.02
        r = 0.115 if k % 3 else 0.10
        col = WHITE if k % 2 == 0 else t['enamel']
        m.rod((x - 0.006, ry + 0.004 + r, 0.07), (x + 0.006, ry + 0.004 + r, 0.07), r, col, 'ceramic', 32)
    for k, x in enumerate((-0.20, -0.11)):
        m.rod((x, ry + 0.004, -0.12), (x, ry + 0.094, -0.12), 0.038, (t['mug'], WHITE)[k], 'ceramic', 18, 0.042)
    m.rod((-0.42, ry + 0.004, -0.13), (-0.42, ry + 0.124, -0.13), 0.032, GLASS, 'glass', 18, 0.036)
    m.rod((-0.30, ry + 0.004, -0.12), (-0.30, ry + 0.12, -0.12), 0.045, CHROME, 'metal', 16)
    for k in range(6):
        a = 2 * pi * k / 6
        b = (-0.30 + 0.025 * cos(a), ry + 0.10, -0.12 + 0.025 * sin(a))
        m.rod(b, (b[0] + 0.01 * cos(a), ry + 0.20 + 0.01 * rng.random(), b[2] + 0.01 * sin(a)), 0.0035,
              (CHROME, WOOD)[k % 2], 'metal' if k % 2 == 0 else 'wood', 6)
    # Tea towel over the left door handle.
    m.box((-0.04, 0.623, -0.279), (0.16, 0.12, 0.003), t['trim'], 'fabric')
    m.box((-0.04, 0.679, -0.2745), (0.158, 0.012, 0.014), t['trim'], 'fabric')
    for k in range(3):
        m.box((-0.04, 0.57 + 0.03 * k, -0.2808), (0.16, 0.006, 0.0006), WHITE, 'fabric')
    return dict(ANCHORS['sink'])


# ---------------------------------------------------------------- fridge
def _fridge(m, t):
    rng = random.Random(121)
    m.box((0.0, 0.02, 0.06), (0.52, 0.04, 0.48), DARK, 'paint')
    m.box((0.0, 0.91, 0.04), (0.60, 1.74, 0.55), t['enamel'], 'ceramic', 0, 0.05)
    # Door slab, badge strip, kick grille.
    m.box((0.0, 0.95, -0.255), (0.59, 1.50, 0.04), t['enamel'], 'ceramic', 0, 0.018)
    m.box((0.0, 1.735, -0.2365), (0.30, 0.05, 0.003), t['trim'], 'paint')
    m.box((0.0, 1.735, -0.2385), (0.10, 0.014, 0.001), CHROME, 'metal')
    m.box((0.0, 0.12, -0.238), (0.50, 0.10, 0.006), DARK, 'paint')
    for k in range(4):
        y = 0.085 + 0.023 * k
        m.rod((-0.23, y, -0.243), (0.23, y, -0.243), 0.004, CHROME, 'metal', 6)
    # Hinge covers on the left, lever handle on the right.
    for y in (0.21, 1.69):
        m.box((-0.297, y, -0.255), (0.012, 0.04, 0.045), CHROME, 'metal', 0, 0.003)
    hx, hy, hz = ANCHORS['fridge']['handle']
    m.rod((hx, hy - 0.15, hz), (hx, hy + 0.15, hz), 0.009, CHROME, 'metal', 14)
    for y in (hy - 0.13, hy + 0.13):
        m.rod((hx, y, -0.275), (hx, y, hz), 0.007, CHROME, 'metal', 10)
    m.box((hx - 0.005, hy + 0.17, -0.282), (0.05, 0.03, 0.014), CHROME, 'metal', 0, 0.004)
    # Magnets and a child's drawing on the door.
    zf = -0.275
    m.box((-0.07, 1.30, zf - 0.0006), (0.16, 0.21, 0.001), WHITE, 'paper', 0)
    for k, (dx, dy, c) in enumerate(((-0.10, 1.34, '#e0b84a'), (-0.03, 1.27, '#6b8f4e'), (-0.11, 1.24, '#2f5d6e'))):
        m.box((dx, dy, zf - 0.0013), (0.05 + 0.01 * k, 0.03, 0.0004), c, 'paper', 0)
    m.rod((-0.07, 1.395, zf - 0.0012), (-0.07, 1.395, zf - 0.009), 0.012, MAGNETS[0], 'paint', 14)
    for k in range(9):
        x = rng.uniform(-0.24, 0.17)
        y = rng.uniform(0.70, 1.62)
        if -0.17 < x < 0.03 and 1.18 < y < 1.42:
            y += 0.30
        c = MAGNETS[k % len(MAGNETS)]
        kind = k % 3
        if kind == 0:
            m.rod((x, y, zf), (x, y, zf - 0.008), rng.uniform(0.010, 0.016), c, 'paint', 14)
        elif kind == 1:
            m.box((x, y, zf - 0.004), (0.035, 0.025, 0.008), c, 'paint', 0, 0.003)
        else:
            m.oval((x, y, zf - 0.002), (0.018, 0.02, 0.008), c, 'paint')
            m.rod((x, y + 0.02, zf - 0.004), (x + 0.004, y + 0.03, zf - 0.004), 0.002, '#4a7a3a', 'paint', 4)
    return dict(ANCHORS['fridge'])


# ---------------------------------------------------------------- breakfast
def _breakfast(m, t):
    rng = random.Random(119)
    for sx in (-1, 1):
        for sz in (-1, 1):
            _leg(m, (sx * 0.50, 0.0, sz * 0.30), (sx * 0.48, 0.73, sz * 0.28), 0.019, 0.026, t['table'])
    m.box((0.0, 0.70, 0.0), (0.92, 0.06, 0.52), t['table'], 'wood')
    m.box((0.0, 0.745, 0.0), (1.10, 0.03, 0.70), t['table'], 'wood', 0, 0.008)
    m.box((-0.25, 0.70, -0.262), (0.30, 0.045, 0.006), t['table'], 'wood', 0, 0.002)
    m.rod((-0.25, 0.70, -0.265), (-0.25, 0.70, -0.28), 0.008, WOOD, 'wood', 10)
    # Gingham runner, hanging over the front and back edges.
    x0, x1, n_x, n_z = -0.19, 0.19, 6, 10
    cw, cd = (x1 - x0) / n_x, 0.70 / n_z
    for i in range(n_x):
        for j in range(n_z):
            col = t['check'] if (i + j) % 2 == 0 else WHITE
            m.box((x0 + cw * (i + 0.5), 0.7615, -0.35 + cd * (j + 0.5)), (cw, 0.003, cd), col, 'fabric')
    for sz in (-1, 1):
        for i in range(n_x):
            col = t['check'] if i % 2 == 0 else WHITE
            m.box((x0 + cw * (i + 0.5), 0.712, sz * 0.3515), (cw, 0.10, 0.003), col, 'fabric')
    # Cutting board with a loaf, two slices and a knife.
    m.box((0.10, 0.7745, 0.02), (0.36, 0.02, 0.24), WOOD, 'wood', 8, 0.006)
    m.box((0.31, 0.7745, 0.05), (0.07, 0.017, 0.06), WOOD, 'wood', 8, 0.006)
    bx, by, bz = ANCHORS['breakfast']['bread']
    m.oval((bx - 0.03, by, bz), (0.10, 0.052, 0.075), CRUST, 'paper', 8)
    for k in range(3):
        m.oval((bx - 0.09 + 0.05 * k, by + 0.048, bz), (0.008, 0.004, 0.05), '#7a4519', 'paper', 8)
    m.box((bx + 0.07, by - 0.002, bz), (0.012, 0.09, 0.12), CRUMB, 'paper', 8, 0.005)
    m.box((0.17, 0.7865, -0.05), (0.11, 0.008, 0.10), CRUMB, 'paper', 20, 0.003)
    m.box((0.19, 0.7945, -0.06), (0.11, 0.008, 0.10), CRUMB, 'paper', 35, 0.003)
    m.box((0.03, 0.7865, -0.075), (0.18, 0.002, 0.025), STEEL, 'metal', -8)
    m.box((-0.12, 0.79, -0.096), (0.11, 0.016, 0.022), DARK, 'wood', -8, 0.005)
    # Two mugs of coffee.
    for k, name in enumerate(('mug_a', 'mug_b')):
        mx, my, mz = ANCHORS['breakfast'][name]
        col = (t['mug'], t['mug2'])[k]
        base_y = 0.763 if k == 0 else ANCHORS['breakfast']['table_top'][1]
        m.rod((mx, base_y, mz), (mx, my - 0.001, mz), 0.04, col, 'ceramic', 24, 0.042)
        m.rod((mx, my - 0.001, mz), (mx, my, mz), 0.036, COFFEE, 'paint', 20)
        side = 1 if k == 0 else -1
        handle = [(mx + side * (0.04 + 0.03 * sin(a)), my - 0.05 + 0.03 * cos(a), mz) for a in
                  (0.0, pi / 4, pi / 2, 3 * pi / 4, pi)]
        _path(m, handle, 0.0055, col, 'ceramic', 8)
    # Milk jug and a vase of sprigs.
    table_y = ANCHORS['breakfast']['table_top'][1]
    m.rod((-0.36, table_y, 0.15), (-0.36, 0.85, 0.15), 0.04, WHITE, 'ceramic', 20, 0.032)
    m.rod((-0.36, 0.85, 0.15), (-0.40, 0.858, 0.15), 0.01, WHITE, 'ceramic', 8, 0.006)
    m.rod((0.40, table_y, -0.14), (0.40, 0.87, -0.14), 0.035, t['trim'], 'ceramic', 20, 0.024)
    for k in range(5):
        a = 2 * pi * k / 5
        tip = (0.40 + 0.05 * cos(a), 0.95 + 0.04 * rng.random(), -0.14 + 0.05 * sin(a))
        m.rod((0.40, 0.85, -0.14), tip, 0.0025, '#5d6a3a', 'paint', 4)
        m.oval(tip, (0.012, 0.010, 0.012), ('#f2cc8f', '#e07a5f', WHITE)[k % 3], 'paper')
    return dict(ANCHORS['breakfast'])


_BUILDERS = {'stove': _stove, 'sink': _sink, 'fridge': _fridge, 'breakfast': _breakfast}


def build(key, m, tint=0):
    """Write the item ``key`` into ``m`` in tint 0 or 1; return its named positions."""
    if key not in _BUILDERS:
        raise KeyError('unknown kitchen item %r, expected one of %s' % (key, ', '.join(KEYS)))
    return _BUILDERS[key](m, TINTS[tint])
