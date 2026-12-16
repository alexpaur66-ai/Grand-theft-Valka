"""Original parked low-floor bus for the Smíchov terminal (artistic estimate).

build() returns local-space batches for geometry.write_pack. Metres, +Z nose,
+X doors, +Y up, pavement at zero. TYRES gives (x,z) contact centres. The
collision half-extents include the bumper and arches but omit the high mirror
arms. Allow 1.55 m to either side for those. Apply one rigid slope transform
per bus. All geometry, colours and letterforms are procedural.
"""
from math import cos, sin, pi

import numpy as np


HALF_WIDTH, HALF_LENGTH = 1.30, 6.03
AXLES = (-2.95, 3.05)
TYRES = tuple((s * 1.06, z) for z in AXLES for s in (-1, 1))
BLACK, TRIM, STEEL = '11171d', '252c33', 'a4acac'
CREAM, AMBER = 'ece5d2', 'e59030'
# Smoothness, metallic and shader mode
FINISHES = {
    'Enamel': (.71, .15, 'solid'),
    'Trim': (.30, .06, 'solid'),
    'Glass': (.82, .09, 'glass'),
    'Display': (.20, 0, 'unlit'),
}


def shade(hex_color, factor=1):
    return np.array(tuple(bytes.fromhex(hex_color))) * factor


class Mesh:
    """Rectangular patches with orientation hints. Batch by finish."""

    def __init__(self):
        self.parts = {key: [] for key in FINISHES}

    def grid(self, points, outward, color, finish='Trim'):
        p = np.asarray(points, float)
        rows, cols, _ = p.shape
        normals = np.cross(*np.gradient(p, axis=(0, 1)))
        normals *= np.where(np.sum(normals * outward, axis=2, keepdims=True) < 0, -1, 1)
        rgb = shade(color) if isinstance(color, str) else np.asarray(color)
        c = np.broadcast_to(rgb, (rows, cols, rgb.shape[-1])).reshape(rows*cols, -1)
        if c.shape[1] == 3:
            c = np.column_stack((c, np.full(len(c), 255)))
        self.parts[finish].append((p.reshape(-1, 3), normals.reshape(-1, 3), c, rows, cols))

    def export(self):
        for key, parts in self.parts.items():
            if not parts:
                continue
            smooth, metal, mode = FINISHES[key]
            p, n, c = [np.concatenate(a) for a in list(zip(*parts))[:3]]
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            indices, base = [], 0
            for _, _, _, rows, cols in parts:
                i = np.arange(rows * cols).reshape(rows, cols)[:-1, :-1]
                indices.append(base + i.reshape(-1, 1) + [0, cols, cols+1, 0, cols+1, 1])
                base += rows * cols
            tri = np.concatenate(indices).reshape(-1, 3)
            a, b, d = p[tri].transpose(1, 0, 2)
            reverse = np.sum(np.cross(b-a, d-a) * n[tri].sum(axis=1), axis=1) < 0
            tri[reverse] = tri[reverse, ::-1]
            yield dict(name='Terminal bus ' + key, mode=mode, part='static',
                       smoothness=smooth, metallic=metal, positions=p.astype('<f4'),
                       normals=n.astype('<f4'), colors=np.clip(np.rint(c), 0, 255).astype('u1'),
                       indices=tri.astype('<i4'))

    def box(self, center, size, color, finish='Trim'):
        dx, dy, dz = np.diag(size) * .5
        for d, u, v in ((dx, dy, dz), (dy, dz, dx), (dz, dx, dy)):
            for sign in (-1, 1):
                a = center + sign * d
                self.grid([[a-u-v, a-u+v], [a+u-v, a+u+v]], sign*d, color, finish)


def wheel(m, x, z):
    s = np.sign(x)
    angles = np.linspace(0, 2*pi, 29)

    def ring(profile, rgb, finish='Trim'):
        for (u, r), (v, t) in zip(profile, profile[1:]):
            # Profiles run from the inboard bead, over the tyre, down into the hub.
            grid = [[(s*d, max(0, .468+h*cos(a)), z+h*sin(a)) for a in angles]
                    for d, h in ((u, r), (v, t))]
            hint = [(s*(r-t), (v-u)*cos(a), (v-u)*sin(a)) for a in angles]
            m.grid(grid, hint, rgb, finish)

    ring([(.90, .28), (.90, .425), (.937, .474), (1.176, .474), (1.219, .444),
          (1.224, .386), (1.208, .304)], '202327')
    ring([(1.208, .304), (1.232, .292), (1.232, .27), (1.179, .248),
          (1.179, .153), (1.24, .13)], STEEL, 'Enamel')
    ring([(1.24, .13), (1.249, .108), (1.249, .001)], '707b81', 'Enamel')
    for i in range(10):
        a = i * pi/5
        for r, d, rad, rgb in ((.208, 1.183, .032, TRIM), (.097, 1.253, .014, 'c6c6ba')):
            cy, cz = .468+r*cos(a), z+r*sin(a)
            m.grid([[(s*d, cy+rad*cos(t), cz+rad*sin(t)) for t in (b, pi-b)]
                    for b in (-pi/3, 0, pi/3)], (s, 0, 0), rgb)


def flank(m, s, paint):
    """Cut arches in the skirts, then split the upper ribbon around the doors."""
    hint = (s, 0, 0)

    def panel(a, b, low, high, color, offset=0, finish='Trim'):
        m.grid([[(s*(1.26+offset), y, z) for z in (a, b)] for y in (low, high)],
               hint, color, finish)

    def aperture(lo, hi, bottom, top, tint):
        panel(lo, hi, bottom, top, tint, 0, 'Glass')
        for z, dz in ((lo, 1), (hi, -1)):
            m.grid([[(s*x, y, z) for x in (1.14, 1.26)] for y in (bottom, top)], (0, 0, dz), TRIM)
        for y, dy in ((bottom, 1), (top, -1)):
            m.grid([[(s*x, y, z) for x in (1.14, 1.26)] for z in (lo, hi)], (0, dy, 0), TRIM)

    for z in AXLES:
        # Semicircular flare, return and wheel well
        arc = [(z-.595, .238)] + [(z-.595*cos(t), .47+.595*sin(t))
                                for t in np.linspace(0, pi, 17)] + [(z+.595, .238)]

        def profile(x, scale):
            return [(s*x, max(.238, .47+(y-.47)*scale), z+(u-z)*scale) for u, y in arc]

        m.grid([profile(1.26, 1), profile(1.285, .97), profile(1.282, .92)], hint, TRIM)
        m.grid([profile(1.282, .92), profile(.84, .92)],
               [(0, .47-y, z-u) for u, y in arc], BLACK)
        upper = profile(1.26, 1)[1:-1]
        m.grid([upper, [(x, 1.15, u) for x, _, u in upper]], hint, CREAM, 'Enamel')
        panel(z-.595, z+.595, .245, 1.105, BLACK, -.425)
        for t in (-1, 1):
            panel(z+t*.595, z+t*.62, .238, 1.15, CREAM)

    windows = [-5.66, -4.23, -2.62, -.91, .73, 2.38, 4.13, 5.66] if s < 0 else [
        -5.66, -5.20, -3.88, -2.32, -.71, .69, 2.36, 4.14, 5.53, 5.66]
    doors = {1, 4, 7} if s > 0 else set()
    for i, (a, b) in enumerate(zip(windows, windows[1:])):
        mid = (a+b)/2
        if i in doors:
            for lo, hi in ((a, mid), (mid, b)):
                panel(lo, hi, .236, 2.51, BLACK, -.12)
                for start, end in ((lo, lo+.059), (hi-.059, hi)):
                    panel(start, end, .396, 2.297, '161c21')
                panel(lo, hi, .236, .396, TRIM)
                panel(lo, hi, 2.297, 2.51, TRIM)
                aperture(lo+.059, hi-.059, .396, 2.297, [36, 62, 73, 125])
                panel(lo, hi, 1.067, 1.131, BLACK, .002)
                panel(lo+.043, hi-.043, .305, .332, AMBER, .005)
                m.box((s*1.193, 1.30, (lo+hi)/2), (.031, 1.52, .031), 'ba873e')
                for y in (.553, 2.043):
                    m.box((s*1.193, y, lo+.15), (.028, .028, .30), TRIM)
                panel(lo+.006, lo+.019, .344, 2.37, '4d555b', .003)
            m.box((s*1.27, 1.086, b-.088), (.039, .124, .085), AMBER)
            m.box((s*1.29, 1.086, b-.088), (.015, .066, .059), '45847a')
            continue
        # Flat panels between wheel housings and entrances
        for p, q in ((-5.66, -3.57), (-2.33, 2.43), (3.67, 5.66)):
            lo, hi = max(p, a), min(q, b)
            if hi <= lo:
                continue
            for y0, y1, col in ((.238, .305, shade(paint, .62)), (.305, .768, paint),
                              (.768, .813, shade(paint, .84)), (.813, .85, CREAM),
                              (.85, .877, paint), (.877, 1.15, CREAM)):
                panel(lo, hi, y0, y1, col, 0, 'Enamel')
            panel(lo, lo+.009, .27, 1.12, '605051', .004)
            if hi-lo > .56:
                panel(lo+.07, lo+.16, .665, .694, TRIM, .006)
                panel(lo+.07, lo+.16, .680, .691, STEEL, .008)
        panel(a, b, 1.15, 1.231, BLACK)
        if b-a < .6:
            panel(a, b, 1.231, 2.51, BLACK)
            continue
        for lo, hi in ((a, a+.05), (b-.05, b)):
            panel(lo, hi, 1.231, 2.51, BLACK)
        aperture(a+.05, b-.05, 1.231, 2.51, [41, 61, 73, 118])
        if i%2:
            panel(a, b, 2.146, 2.176, TRIM, .001)
            panel(mid-.015, mid+.015, 2.176, 2.51, TRIM, .001)
    for z in (-5.53, -2.09, 2.23, 3.91, 5.584):
        panel(z-.057, z+.057, .432, .492, BLACK, .006)
        panel(z-.047, z+.047, .442, .482, AMBER, .01, 'Enamel')
    if s < 0:
        panel(-5.52, -4.39, .392, 1.072, TRIM, .008)
        for y in np.arange(.414, 1.07, .052):
            panel(-5.50, -4.41, y, y+.019, '838687', .013, 'Enamel')


def ends(m, paint):
    for e in (-1, 1):
        nose = e == 1

        def point(x, y, d=0):
            # Slightly bowed windscreen with a swept brow
            rake = .09*max(0, y-.96) if nose else 0
            return (x, y, e*(5.982+d-rake-(.058 if nose else .018)*x*x))

        def rounding(s, y):
            x, y, z = point(s*1.046, y)
            return [(x+s*.214*sin(a), y, e*5.66+(z-e*5.66)*cos(a))
                    for a in np.linspace(0, pi/2, 6)]

        def face(a, b, low, high, rgb, d=0, finish='Trim'):
            count = max(2, int(abs(a-b)*6)+1)
            m.grid([[point(x, y, d) for x in np.linspace(a, b, count)]
                    for y in (low, high)], (0, 0, e), rgb, finish)

        levels = [.238, .314, .813, .96, 1.15, 2.426, 2.51, 2.817, 2.91]
        for lo, hi in zip(levels, levels[1:]):
            glass = lo >= .96 and hi <= 2.426 and (nose or lo >= 1.15)
            rgb = BLACK if lo >= .96 else CREAM if lo >= .813 else paint
            if glass:
                face(-1.046, 1.046, lo, hi, [48, 75, 89, 103 if nose else 141], 0, 'Glass')
            else:
                face(-1.046, 1.046, lo, hi, rgb, 0, 'Enamel')
            for s in (-1, 1):
                m.grid([rounding(s, lo), rounding(s, hi)], (s, 0, e),
                       BLACK if hi > 1.15 else rgb, 'Enamel')
        # Window reveals meet the inner shell when viewed at grazing angles.
        sill = .96 if nose else 1.15
        for s in (-1, 1):
            m.grid([[point(1.046*s, y), (1.046*s, y, e*5.56)] for y in (sill, 2.426)],
                   (-s, 0, 0), TRIM)
        for y, dy in ((sill, 1), (2.426, -1)):
            m.grid([[point(x, y), (x, y, e*5.56)] for x in np.linspace(-1.046, 1.046, 13)],
                   (0, dy, 0), TRIM)
        # Reuse the perimeter of the highest belt for a closed rounded cap.
        for s in (-1, 1):
            border = [point(x, 2.91) for x in np.linspace(0, s*1.046, 7)] + rounding(s, 2.91)[1:]
            cap = [[(x*scale, y+rise, e*5.66+(z-e*5.66)*scale) for x, y, z in border]
                   for scale, rise in ROOF]
            m.grid(cap, (s, 1, e), CREAM, 'Enamel')
            # Horizontal return from the brow of the cap into the roof.
            center = [(x, y, e*5.56) for x, y, z in cap[-1]]
            m.grid([cap[-1], center], (0, 1, 0), CREAM, 'Enamel')
        face(-1.042, 1.042, .239, .31, shade(paint, .66), .012)
        face(-1.04, 1.04, .485, .512, TRIM, .008)
        face(-.35, .35, .326, .473, TRIM, .012)
        face(-.263, .263, .346, .46, 'd1d1c5', .018, 'Enamel')
        # Abstract registration marks as seen from across the bay.
        for x in (-.189, -.134, -.079, .012, .074, .136, .198):
            face(x-.016, x+.015, .374, .439, '4e5455', .022)
        face(-.259, -.218, .348, .456, '344965', .022)
        for s in (-1, 1):
            face(s*.888, s*1.015, 2.698, 2.736, AMBER if nose else 'a22430', .013, 'Enamel')
            if nose:
                # Swept headlamp pocket with twin lenses and a slim running strip.
                for d, c, lo, hi in ((.012, BLACK, .51, .792), (.017, '59646a', .540, .727),
                                  (.021, 'd0dede', .741, .763)):
                    m.grid([[point(s*x, y, d) for x in np.linspace(.90-.51*y, 1.036, 6)]
                            for y in (lo, hi)], (0, 0, 1), c, 'Enamel')
                for x in (.732, .904):
                    for r, d, c in ((.082, .021, TRIM), (.064, .025, 'c4d2d3'), (.041, .029, 'ecf0e2')):
                        m.grid([[point(s*(x+k*r*cos(t)), .633+r*sin(t), d) for k in (-1, 1)]
                                for t in np.linspace(-1.4, 1.4, 8)], (0, 0, 1), c, 'Enamel')
                face(s*.992, s*1.024, .564, .716, AMBER, .021, 'Enamel')
                face(s*.884, s*1.021, .336, .414, TRIM, .013)
                face(s*.897, s*.983, .365, .391, 'b7c8ce', .018, 'Enamel')
                face(s*.356, s*.405, .931, 1.016, BLACK, .019)
                # Wiper arms and blades follow the bow of the glass.
                for a, b, y, rise, h in ((.37, .68, 1.007, .132, .026), (.203, 1., 1.142, .022, .035)):
                    m.grid([[point(s*(a+t*(b-a)), y+t*rise+v, .032) for t in np.linspace(0, 1, 7)]
                            for v in (0, h)], (0, 0, 1), BLACK)
            else:
                face(s*.859, s*1.04, .422, 1.13, BLACK, .014)
                for y, c in ((.467, 'cad0cf'), (.644, 'ac1a2c'), (.817, AMBER), (.964, 'c62735')):
                    face(s*.88, s*1.019, y, y+.121, c, .02, 'Enamel')
        if nose:
            face(-.41, .41, .534, .633, BLACK, .006)
            face(-.404, .404, .58, .595, '566067', .01)
            face(-.871, .871, 2.452, 2.783, '131718', .006)
        else:
            face(-.69, .69, .586, 1.078, TRIM, .008)
            for y in np.arange(.61, 1.07, .05):
                face(-.68, .68, y, y+.019, '676b6a', .015)
            face(-.35, .35, 2.597, 2.655, 'a62a32', .015, 'Enamel')

        if nose:
            for s in (-1, 1):
                m.box((s*1.324, 2.476, 5.517), (.348, .084, .093), TRIM)
                m.box((s*1.454, 2.193, 5.517), (.165, .52, .139), BLACK)
                m.box((s*1.454, 2.19, 5.443), (.136, .432, .019), '647882', 'Enamel')


ROOF = [(1., 0.), (.983, .06), (.924, .105), (.803, .13)]


def roof(m, paint):
    for s in (-1, 1):
        section = [(1.26, 2.51), (1.26, 2.644), (1.26, 2.804)]
        section.extend((1.26*scale, 2.91+rise) for scale, rise in ROOF)
        section.append((0, 3.04))
        for a, b, c in zip(section, section[1:], [BLACK, paint, shade(paint, .84), CREAM, CREAM, CREAM, CREAM]):
            end = 5.56 if b[0] == 0 else 5.66
            m.grid([[(s*x, y, z) for x, y in (a, b)] for z in (-end, end)],
                   (s, 1, 0), c, 'Enamel')
        m.box((s*1.263, 2.83, 0), (.026, .037, 11.31), TRIM)
    # Air conditioning pod and shallow escape hatches
    m.box((0, 3.078, -.53), (1.64, .077, 3.79), TRIM)
    m.box((0, 3.174, -.53), (1.74, .139, 3.912), 'd9d7c8', 'Enamel')
    for s in (-1, 1):
        m.box((s*.48, 3.245, -.52), (.555, .028, 2.84), TRIM)
        for z in np.arange(-1.86, .89, .135):
            m.box((s*.48, 3.258, z), (.56, .024, .044), '797e7e')
        m.box((0, 3.065, s*4.12), (.823, .069, 1.004), 'b9b9ae')


def cabin(m):
    # Dark, inward-facing walls behind the real apertures keep the glass
    # single-layered from all directions. Lift the rear seats over the engine.
    for s in (-1, 1):
        for x, z in ((1.142, 5.672), (5.672, 1.142)):
            side = x < z
            hint = (-s, 0, 0) if side else (0, 0, -s)
            m.grid([[(s*x, y, t*z) if side else (t*z, y, s*x) for t in (-1, 1)]
                    for y in (.351, 1.87, 2.54)], hint,
                   np.array([[shade(c)] for c in ('242a30', '515f68', '222b34')]))
        m.box((s*.62, 2.152, 0), (.039, .039, 10.43), 'c09a52')
        for z in (-4.65, -3.39, -1.62, -.71, .69, 2.33, 4.14):
            m.box((s*.62, 1.25, z), (.045, 1.84, .045), 'bd9040')
        for i, z in enumerate((-5.29, -4.53, -3.77, -3.01, -2.25, -1.49, -.73, .03, .79, 1.55, 2.31, 3.07, 3.83)):
            if s > 0 and i in (0, 1, 6, 7, 8):
                continue
            y = 1.27 if i < 5 or i > 10 else 1.08
            for x in (.46, .905):
                m.box((s*x, y, z), (.416, .594, .122), '394c5a')
                m.box((s*x, y+.306, z), (.363, .055, .118), '847f69')
    m.box((0, .29, 0), (1.64, .21, 11.77), BLACK)
    m.box((0, 2.626, 0), (2.418, .185, 11.52), TRIM)
    m.box((-.553, 1.139, 4.582), (.615, .97, .162), TRIM)
    m.box((-.533, .862, 5.415), (1.153, .548, .629), BLACK)
    m.box((-.563, 1.192, 5.208), (.601, .188, .35), TRIM)


# Original five-column LED glyphs with Czech diacritics (one bit per dot)
GLYPHS = {
    'S': (0, 0, 15, 16, 16, 14, 1, 1, 30), 'M': (0, 0, 17, 27, 21, 21, 17, 17, 17),
    'Í': (2, 4, 14, 4, 4, 4, 4, 4, 14), 'C': (0, 0, 15, 16, 16, 16, 16, 16, 15),
    'H': (0, 0, 17, 17, 17, 31, 17, 17, 17), 'O': (0, 0, 14, 17, 17, 17, 17, 17, 14),
    'V': (0, 0, 17, 17, 17, 17, 17, 10, 4), 'P': (0, 0, 30, 17, 17, 30, 16, 16, 16),
    'Ř': (10, 4, 30, 17, 17, 30, 20, 18, 17), 'E': (0, 0, 31, 16, 16, 30, 16, 16, 31),
    'T': (0, 0, 31, 4, 4, 4, 4, 4, 4), 'Á': (2, 4, 14, 17, 17, 31, 17, 17, 17),
    'K': (0, 0, 17, 18, 20, 24, 20, 18, 17), 'A': (0, 0, 14, 17, 17, 31, 17, 17, 17),
}


def display(m, panel):
    # From in front looking down -Z in Unity, screen right is local -X.
    for i, letter in enumerate(panel):
        for row, mask in enumerate(GLYPHS[letter]):
            for col in range(5):
                if mask & (16 >> col):
                    x = ((len(panel)*6-2)/2-i*6-col)*.03
                    y = 2.728-row*.031
                    z = 5.982-.09*(y-.96)-.058*x*x+.014
                    m.grid([[(x+dx, y+dy, z) for dx in (-.012, .012)]
                            for dy in (-.012, .012)], (0, 0, 1), 'ffb344', 'Display')


def build(paint='b52e36', panel='SMÍCHOV'):
    """Pass a six-digit sRGB paint colour and 'SMÍCHOV', 'PŘESTÁVKA' or ''."""
    if len(paint) != 6 or len(bytes.fromhex(paint)) != 3:
        raise ValueError('Bus paint needs six hexadecimal digits')
    if panel not in ('SMÍCHOV', 'PŘESTÁVKA', ''):
        raise ValueError('Unknown bus destination panel')
    m = Mesh()
    for x, z in TYRES:
        wheel(m, x, z)
    for s in (-1, 1):
        flank(m, s, paint)
    ends(m, paint)
    roof(m, paint)
    cabin(m)
    display(m, panel)
    return list(m.export())
