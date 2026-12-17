"""The crossover's original cabin in a player pack.

The fixed trim is in the suspended body frame. The wheel and both needles are in
their own local frames, with upright neutral needles and +Z rotation axes. The
player places the pivots below (metres), applies the X tilt, then the reading
from CabinReadings.cs around local +Z. Geometry here is authored in millimetres.
"""
from math import cos, radians, sin, tau
from pathlib import Path
import sys

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Cabin'))
from forms import Model, unit  # noqa: E402


WHEEL_PIVOT = (-.37065, .833, .599)
TACH_PIVOT = (-.44965, .948, .837)
SPEED_PIVOT = (-.29165, .948, .837)
WHEEL_TILT = 34
DIAL_TILT = 24

# Cloth and satin polymer keep the raised cockpit distinct from the GT's
# timber and chrome. The green-white markings sit above dark dial faces.
PLASTIC = 'ebonite'
SATIN = 'alloy'
MARKING = 'bulb'
CHARCOAL = '303841'
DARK = '202730'
SEAL = '20242b'
FABRIC = '627382'
CANVAS = '536472'
THREAD = '8595a0'
COPPER = 'a67a60'
METAL = '858d91'
INK = 'cadbca'
RED = 'cf6550'
FLOOR = '303439'


def surface(frame, color, points, hint):
    """A smoothly shaded grid facing into the cabin (or up on ledges)."""
    p = np.asarray(points)
    row, col = np.gradient(p, axis=(0, 1))
    n = unit(np.cross(row, col))
    hint = unit(np.broadcast_to(hint, p.shape))
    n = np.where(np.sum(n * hint, axis=-1, keepdims=True) < 0, -n, n)
    n = np.where(np.linalg.norm(n, axis=-1, keepdims=True) < .5, hint, n)
    frame.grid(PLASTIC, color, p, n)


def chamfer(frame, material, color, xyz, width, height, depth, corner):
    """An eight-sided plate with a small cut at each corner."""
    x, y, c = width / 2, height / 2, corner
    frame.at(xyz).plate(material, color, [
        (-x, -y + c), (-x + c, -y), (x - c, -y), (x, -y + c),
        (x, y - c), (x - c, y), (-x + c, y), (-x, y - c),
    ], depth)


def band(frame, material, color, profile, segments=36):
    """Lathe around local Z through a list of (radius, z) points."""
    a = np.linspace(0, tau, segments + 1)
    radial = np.stack((np.cos(a), np.sin(a), np.zeros_like(a)), axis=1)
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        p = np.array([r0 * radial + [0, 0, z0], r1 * radial + [0, 0, z1]])
        n = unit((z0 - z1) * radial + [0, 0, r1 - r0])
        frame.grid(material, color, p, np.broadcast_to(n, p.shape))


def line(frame, material, swatch, p0, p1, width, z):
    """A stroke lying on an instrument's flat face, visible to the driver."""
    p0, p1 = np.asarray(p0), np.asarray(p1)
    dx, dy = unit(p1 - p0)
    n = np.array([-dy, dx]) * width / 2
    xy = np.array([p0 + n, p1 + n, p0 - n, p1 - n])
    frame.add(material, swatch, np.column_stack((xy, np.full(4, z))),
              (0, 0, -1), [0, 1, 2, 2, 1, 3])


# Instrument transfers as simple monoline outlines. This small alphabet bakes
# straight into the pack and stays sharp without an additional texture atlas.
GLYPHS = {
    '0': [[(.18, 0), (.82, 0), (1, .18), (1, .82), (.82, 1), (.18, 1), (0, .82), (0, .18), (.18, 0)]],
    '1': [[(.16, .75), (.52, 1), (.52, 0)], [(.12, 0), (.88, 0)]],
    '2': [[(0, .8), (.19, 1), (.79, 1), (1, .81), (1, .63), (0, .1), (0, 0), (1, 0)]],
    '3': [[(0, .94), (.2, 1), (.81, 1), (1, .82), (.78, .56), (.42, .53), (.81, .48),
           (1, .25), (1, .17), (.81, 0), (.18, 0), (0, .08)]],
    '4': [[(.78, 0), (.78, 1), (0, .34), (1, .34)]],
    '5': [[(1, 1), (.04, 1), (0, .53), (.78, .56), (1, .43), (1, .17), (.79, 0), (.18, 0), (0, .09)]],
    '6': [[(.92, .94), (.73, 1), (.19, 1), (0, .8), (0, .18), (.19, 0), (.81, 0), (1, .18),
           (1, .39), (.81, .58), (.18, .58), (0, .43)]],
    '7': [[(0, 1), (1, 1), (.29, 0)]],
    '8': [[(.49, .54), (.08, .69), (0, .83), (.19, 1), (.8, 1), (1, .82), (.93, .68), (.49, .54),
           (.08, .38), (0, .19), (.19, 0), (.81, 0), (1, .19), (.91, .38), (.49, .54)]],
    'P': [[(0, 0), (0, 1), (.81, 1), (1, .82), (1, .66), (.81, .49), (0, .49)]],
    'R': [[(0, 0), (0, 1), (.81, 1), (1, .82), (1, .66), (.81, .49), (0, .49)], [(.46, .49), (1, 0)]],
    'M': [[(0, 0), (0, 1), (.5, .45), (1, 1), (1, 0)]],
    'K': [[(0, 0), (0, 1)], [(1, 1), (0, .43), (1, 0)]],
    'H': [[(0, 0), (0, 1)], [(0, .52), (1, .52)], [(1, 0), (1, 1)]],
    'k': [[(0, 0), (0, 1)], [(.94, .68), (0, .29), (1, 0)]],
    'm': [[(0, 0), (0, .69), (.23, .73), (.48, .58), (.5, 0)],
          [(.48, .58), (.75, .73), (1, .57), (1, 0)]],
    'h': [[(0, 0), (0, 1)], [(0, .56), (.26, .73), (.76, .73), (1, .57), (1, 0)]],
    '/': [[(0, 0), (1, 1)]],
    '×': [[(.15, .13), (.85, .75)], [(.85, .13), (.15, .75)]],
    ' ': [],
}


def label(frame, value, centre, height, swatch=INK, z=-1):
    x, y = centre
    width, advance = .59 * height, .81 * height
    start = x - ((len(value) - 1) * advance + width) / 2
    for i, ch in enumerate(value):
        for stroke in GLYPHS[ch]:
            xy = np.array(stroke) * [width, height] + [start + i * advance, y - height / 2]
            for a, b in zip(xy, xy[1:]):
                line(frame, MARKING, swatch, a, b, height * .13, z)


def dial_point(fraction, radius):
    angle = radians(132 - 264 * fraction)
    return np.array([-sin(angle), cos(angle)]) * radius


def gauge(frame, scale, speed):
    """Satin bevel, inset face, minor divisions and major numbers."""
    band(frame, PLASTIC, SEAL, [(70, 46), (74, 25), (74, 6), (68, -4), (63, -5)])
    band(frame, SATIN, METAL, [(66, -5), (65, -6), (63, -6), (61, -3)])
    band(frame, PLASTIC, DARK, [(61, -3), (59, -1), (57, 1)])
    frame.disc(PLASTIC, '172026', (0, 0, 1.65), 58, .7, 36)

    # 0-120 km/h in 5 km/h steps (the crossover tops out at 88 km/h), with a
    # longer tick every 10 and a number every 20. Tach 0-7 ×1000 as before.
    divisions, major = (SPEED_LIMIT // 5, 4) if speed else (35, 5)
    for k in range(divisions + 1):
        f = k / divisions
        large = k % major == 0
        medium = speed and not large and k % 2 == 0
        color = RED if (not speed and k >= 30) else INK
        line(scale, MARKING, color, dial_point(f, 53.6),
             dial_point(f, 47.9 if large else 49.8 if medium else 50.8),
             1.35 if large else .9 if medium else .64, -1)
        if large:
            value = k * 5 if speed else k // major
            label(scale, str(value), dial_point(f, SPEED_NUMERAL_RADIUS if speed else 38.6), 8.6, color)
    if speed:
        label(scale, 'km/h', SPEED_UNIT, 6.2)
        chamfer(frame, PLASTIC, '10171b', (*GEAR_CENTRE, -.6), 13.2, 11, .75, 1.8)
    else:
        label(scale, '×1000 RPM', TACH_UNIT, 4.8)


SPEED_LIMIT = 120
SPEED_NUMERAL_RADIUS = 35.3
SPEED_UNIT = (-8, -21.9)
TACH_UNIT = (-1, -21.7)
# Telltales in each dial's lower wedge, in dial millimetres: part, centre,
# lit colour and shape. Dim copies stay in the fixed cabin batch.
TELLTALES = {
    False: (('telltaleL', (-17, -35.5), '5fe07a', 'left'), ('telltaleBrake', (-4, -30.6), 'ff5a3c', 'brake')),
    True: (('telltaleLights', (4, -31), '5fe07a', 'lights'), ('telltaleR', (17, -35.5), '5fe07a', 'right')),
}
GEARS = ('R', '1', '2', '3', '4')
GEAR_CENTRE = (10, -21)
DIM_Z, LIT_Z, GEAR_Z = -.6, -1.4, -1.9


def fan(frame, swatch, outline, z):
    """A flat convex polygon facing the driver."""
    xy = np.asarray(outline, float)
    points = np.column_stack((xy, np.full(len(xy), z)))
    indices = [i for k in range(1, len(xy) - 1) for i in (0, k, k + 1)]
    frame.add(MARKING, swatch, points, (0, 0, -1), indices)


def symbol(frame, shape, centre, swatch, z):
    """Original monoline telltale symbols about 10 mm across."""
    x, y = centre
    if shape in ('left', 'right'):
        s = -1 if shape == 'left' else 1
        fan(frame, swatch, [(x + s * 5.5, y), (x + s * .5, y + 4.5), (x + s * .5, y - 4.5)], z)
        fan(frame, swatch, [(x - s * 5, y - 1.8), (x + s * .5, y - 1.8),
                            (x + s * .5, y + 1.8), (x - s * 5, y + 1.8)], z)
    elif shape == 'brake':
        angles = np.linspace(0, tau, 19)
        radial = np.column_stack((np.cos(angles), np.sin(angles)))
        outer, inner = [np.array([x, y]) + radius * radial for radius in (5.5, 4.2)]
        for i in range(len(angles) - 1):
            fan(frame, swatch, (outer[i], outer[i+1], inner[i+1], inner[i]), z)
        line(frame, MARKING, swatch, (x, y + 3), (x, y - .4), 1.3, z)
        fan(frame, swatch, [(x - .65, y - 1.7), (x + .65, y - 1.7), (x + .65, y - 3), (x - .65, y - 3)], z)
    else:
        arc = [np.array([x + 1, y]) + 3.6 * np.array([cos(a), sin(a)]) for a in np.linspace(-tau / 4, tau / 4, 10)]
        for a, b in zip(arc, arc[1:]):
            line(frame, MARKING, swatch, a, b, 1.1, z)
        line(frame, MARKING, swatch, (x + 1, y - 3.6), (x + 1, y + 3.6), 1.1, z)
        for dy in (-2.6, 0, 2.6):
            line(frame, MARKING, swatch, (x - .8, y + dy), (x - 5, y + dy - 1), 1.0, z)


def telltales(model, frame, pivot, speed):
    """Dim symbols on the fixed face and lit copies in their own parts."""
    for part, centre, lit, shape in TELLTALES[speed]:
        symbol(frame, shape, centre, '24302b' if lit != 'ff5a3c' else '3a2622', DIM_Z)
        symbol(model.frame(part).at(np.array(pivot) * 1000, x=DIAL_TILT), shape, centre, lit, LIT_Z)
    if speed:
        for gear in GEARS:
            label(model.frame('gear' + gear).at(np.array(pivot) * 1000, x=DIAL_TILT),
                  gear, GEAR_CENTRE, 8.4, 'f2c46a', GEAR_Z)


def needle(model, part):
    p = model.frame(part)
    p.disc(PLASTIC, '293139', (0, 0, -2.6), 8.0, 5, 20)
    # The tip stays below the bezel at all positions. Pop the needle off the
    # gauge face by a few millimetres so the two meshes never fight for depth.
    p.at((0, 0, -4)).plate(MARKING, RED,
                           [(-3.6, -12), (3.6, -12), (3.3, 18), (.8, 47), (-.8, 47), (-3.3, 18)], 1.1)
    p.disc(SATIN, '768287', (0, 0, -5.5), 4.2, 2, 16)


def wheel(model, frame):
    p = model.frame('cabinWheel')
    # The soft rim fattens at the thumb rests and flattens very slightly along
    # the bottom. Its curves rotate with the wheel as a single moulding.
    along, section = np.meshgrid(np.linspace(0, tau, 49), np.linspace(0, tau, 9))
    radial = np.stack((np.cos(along), np.sin(along), 0 * along), axis=-1)
    grip = 15 + 3.7 * np.maximum(0, np.cos(2 * along - tau / 6)) ** 5
    n = radial * np.cos(section)[..., None]
    n[..., 2] = np.sin(section)
    shell = 166 * radial + grip[..., None] * n
    shell[..., 1] = np.maximum(shell[..., 1], -178)
    p.grid(PLASTIC, '30353a', shell, n)
    p.ring(PLASTIC, '44474a', (0, 0, -5), 153.5, .85, 48, 4)

    lobe = [(-52, 10), (-105, -3), (-142, 37), (-158, 35), (-158, 1),
            (-97, -39), (-52, -42)]
    for s in (-1, 1):
        p.at((0, 0, -6)).plate(PLASTIC, '343b42', [(s * x, y) for x, y in lobe], 19)
        trim = [(-64, -17), (-104, -14), (-141, 11), (-149, 11), (-145, 4), (-105, -25), (-62, -29)]
        p.at((0, 0, -7)).plate(SATIN, '7c8a91', [(s * x, y) for x, y in trim], 2)
    p.at((0, -5, 0)).plate(PLASTIC, '363b42',
                            [(-39, -25), (-24, -149), (0, -159), (24, -149), (39, -25)], 17)
    p.at((0, 0, -3)).plate(SATIN, '77838b',
                           [(-25, -63), (-10, -128), (0, -136), (10, -128), (25, -63)], 4)
    p.box(PLASTIC, SEAL, (0, -13, -4), (130, 89, 39), 16)
    p.box(PLASTIC, '363b42', (0, -10, -23), (117, 72, 14), 6)
    chamfer(p, SATIN, '7e8b94', (0, -7, -31), 37, 23, 3, 6)
    chamfer(p, PLASTIC, '292f37', (0, -7, -32), 34, 20, 2, 5)
    # A small relief motif, derived from two overlapping ridge profiles.
    for offset in (-4, 1):
        for a, b in [((-11, -6 + offset), (-4, -1 + offset)),
                     ((-4, -1 + offset), (2, -4 + offset)),
                     ((2, -4 + offset), (11, 1 + offset))]:
            line(p, SATIN, 'a8b8ba', a, b, 1.1, -33)

    column = frame.at(np.array(WHEEL_PIVOT) * 1000, x=WHEEL_TILT)
    column.disc(PLASTIC, '343c46', (0, 0, 57), 40, 98, 24)
    column.box(PLASTIC, DARK, (0, -30, 106), (108, 77, 85), 17)
    for s in (-1, 1):
        stalk = column.at((s * 46, -16, 54), z=s * 8)
        stalk.pipe(PLASTIC, '414a53', [(0, 0, 0), (s * 42, 1, -1), (s * 97, 12, -15)], 5.5, 8)
        stalk.at((s * 94, 12, -14), z=s * 13).box(PLASTIC, CHARCOAL, (0, 0, 0), (35, 15, 16), 5)
        line(stalk, MARKING, 'c4c8be', (s * 97, 9), (s * 97, 16), .8, -23)


def fascia(frame, car):
    # Cross sections of the padded dashboard, between the belt ends and the
    # windscreen base. Its front edge overlaps the bonnet by 8 mm at the join.
    widths = np.array([-769, -747, -697, -581, -443, -300, -167, -92, 0, 112, 226, 490, 668, 733, 769])
    t = widths / (car.wtop * car.scale * 1000)
    bonnet_z = car.front * car.scale * 1000
    cowl_y = (car.top(car.front) + car.crown * (1 - t * t)) * car.scale * 1000
    tail = np.array([755, 747, 746, 750, 759, 760, 773, 778, 776, 777, 791, 793, 782, 769, 754])
    crest = np.array([861, 872, 887, 913, 914, 913, 907, 904, 901, 902, 889, 882, 866, 858, 849])
    rows = [
        (tail + 72, crest - 182),
        (tail + 35, crest - 114),
        (tail + 2, crest - 74),
        (tail - 5, crest - 42),
        (tail, crest - 16),
        (tail + 18, crest),
        (tail + 64, .7 * crest + .3 * cowl_y + 4),
        ((tail + bonnet_z) / 2 + 25, .5 * (crest + cowl_y) + 1),
        (np.full(len(t), bonnet_z + 8), cowl_y - 2),
        (np.full(len(t), bonnet_z + 8), cowl_y - 37),
        (tail + 96, crest - 184),
    ]
    profiles = np.array([np.column_stack((widths, y, z)) for z, y in rows])
    surface(frame, '394651', profiles[:5], [0, -.2, -1])
    surface(frame, CHARCOAL, profiles[4:9], [0, 1, -.3])
    surface(frame, DARK, profiles[8:], [0, -.8, .55])
    surface(frame, DARK, profiles[[0, -1]], [0, -1, 0])
    for edge in (0, -1):
        end = profiles[:, edge]
        cap = shapely.Polygon(end[:, (2, 1)] * [-1, 1]).buffer(-.5, join_style='mitre')
        frame.at((end[0, 0], 0, 0), y=90).plate(PLASTIC, DARK, cap.exterior.coords[:-1], 2)

    # Demister grilles follow the crown at the foot of the windscreen.
    for centre in (-400, 380):
        cuts = np.linspace(centre - 99, centre + 99, 13)
        for left, right in zip(cuts[:-1], cuts[1:]):
            x = (left + 3, right - 3)
            vent_rows = []
            z0, y0 = (np.interp(x, widths, key) for key in rows[7])
            z1, y1 = (np.interp(x, widths, key) for key in rows[8])
            for depth in (bonnet_z - 75, bonnet_z - 56):
                y = y0 + (y1 - y0) * (depth - z0) / (z1 - z0) + 1.2
                vent_rows.append(np.column_stack((x, y, [depth, depth])))
            surface(frame, '262f37', vent_rows, [0, 1, 0])

    # Narrow shoulder highlight on the crease, with the instrument pod and
    # centre stack interrupting it. It is a geometric inlay, not a decal.
    seam = profiles[3].copy()
    seam[:, 2] -= 1.2
    surface(frame, COPPER, [seam - [0, 2, 0], seam + [0, 2, 0]], [0, 0, -1])

    for x in (-630, 615):
        vent = frame.at((x, 844, 760), x=15)
        vent.box(PLASTIC, '242d34', (0, 0, 12), (111, 56, 30), 7)
        chamfer(vent, SATIN, '74818a', (0, 0, -5), 88, 39, 4, 7)
        chamfer(vent, PLASTIC, '171e24', (0, 0, -6), 82, 32, 2, 6)
        for y in (-9, 0, 9):
            vent.box(PLASTIC, '55636d', (0, y, -7.5), (74, 2.6, 2.4))
        vent.box(SATIN, '909a9d', (-4, 0, -9), (14, 5, 2))

    # Passenger fascia drawer, inset under the dashboard lip.
    drawer = frame.at((390, 775, 783), x=-9)
    chamfer(drawer, PLASTIC, '29333b', (0, 0, -7), 308, 67, 22, 13)
    chamfer(drawer, PLASTIC, '414c55', (0, 0, -8), 300, 59, 3, 11)
    drawer.box(PLASTIC, '26343c', (75, 9, -10), (52, 14, 4), 1.8)
    drawer.box(SATIN, '778185', (75, 10, -13), (43, 4, 2))

    for part, pivot, speed in (('cabinTach', TACH_PIVOT, False), ('cabinSpeed', SPEED_PIVOT, True)):
        centre = np.array(pivot) * 1000
        face = frame.at(centre, x=DIAL_TILT)
        gauge(face, frame.model.frame('clusterScale').at(centre, x=DIAL_TILT), speed)
        telltales(frame.model, face, pivot, speed)
        needle(frame.model, part)

    # A shaped bridge ties together the two round pods and shades their tops
    # without raising the centre of the dashboard or filling the windscreen.
    pod = frame.at((-370.65, 946, 865), x=DIAL_TILT)
    chamfer(pod, PLASTIC, '272f37', (0, 4, -23), 310, 138, 18, 23)
    hood = [(-156, -53), (-158, 18), (-149, 42), (-131, 64), (-105, 74),
            (105, 74), (131, 64), (149, 42), (158, 18), (156, -53)]
    peak = np.array([[x, y, -28 + 11 * (1 - abs(x) / 158)] for x, y in hood])
    rear = np.array([[x * .95, y - 7, 48] for x, y in hood])
    surface(pod, '313942', [peak, rear], np.array([[x, y + 30, 0] for x, y in hood]))
    surface(pod, '212a32', [peak + [0, -5, 0], peak], [0, 0, -1])
    surface(pod, '282f37', [peak + [0, -5, 0], rear + [0, -5, 0]],
            np.array([[-x, -y - 30, 0] for x, y in hood]))


def centre_console(frame):
    # A raised centre pad for the vents and heater knobs, narrowing into a
    # rubberised tunnel with the selector, a hand brake and a small tray.
    stack = frame.at((38, 784, 755), x=13)
    chamfer(stack, PLASTIC, SEAL, (0, 1, -31), 274, 211, 95, 23)
    chamfer(stack, PLASTIC, '47535d', (0, 1, -33), 260, 196, 5, 22)
    chamfer(stack, PLASTIC, '222b32', (0, 1, -35), 242, 179, 3, 16)
    for x in (-64, 64):
        box = stack.at((x, 49, -38))
        chamfer(box, SATIN, '7f8f94', (0, 0, 0), 106, 42, 4, 7)
        chamfer(box, PLASTIC, '131e23', (0, 0, -1), 98, 33, 2, 6)
        for y in (-10, -3, 4, 11):
            box.box(PLASTIC, '49545c', (0, y, -2), (90, 3.8, 2.9))
        box.box(SATIN, '8a9594', (-8, 0, -4), (15, 5.2, 3))
    chamfer(stack, PLASTIC, '52372e', (0, 10, -41), 25, 20, 4, 3.3)
    stack.at((0, 10, -42)).plate(MARKING, 'e89371', [(-5, -3), (5, -3), (0, 5)], 1)
    line(stack, PLASTIC, '5d6b72', (-103, -9), (103, -9), 1.6, -38)
    for x in (-66, 0, 66):
        knob = stack.at((x, -46, -41))
        band(knob, SATIN, '829090', [(24, 4), (24, 0), (21, -2), (19, -2)], 20)
        band(knob, PLASTIC, CHARCOAL, [(18, 1), (19, -6), (17, -9)], 16)
        knob.disc(PLASTIC, '364049', (0, 0, -8), 17, 2, 18)
        line(knob, MARKING, 'b3c3b6', (0, 8), (0, 13), 1.6, -9.6)
        for k in range(7):
            tint = ('7fa7a8' if k < 2 else RED if k > 4 else 'a0aca7') if x == -66 else 'a0aca7'
            line(knob, MARKING, tint, dial_point(k / 6, 27), dial_point(k / 6, 28.8), 1.2, 2)
    stack.box(PLASTIC, '1c252d', (0, -79, -38), (138, 6, 5), 1.5)
    frame.box(PLASTIC, '343b42', (38, 553, 669), (232, 282, 220), 25)
    frame.box(PLASTIC, '384048', (38, 452, 263), (248, 220, 687), 35)
    frame.box(PLASTIC, '46515a', (38, 563, 246), (223, 41, 630), 12)
    selector = frame.at((38, 580, 410), x=90)
    chamfer(selector, SATIN, '859496', (0, 0, -4), 118, 154, 6, 15)
    chamfer(selector, PLASTIC, '202a31', (0, 0, -6), 111, 147, 3, 13)
    for i, (w, h) in enumerate(((90, 114), (67, 88), (48, 58))):
        chamfer(selector, PLASTIC, '343d44' if i % 2 == 0 else '2d353d',
                (0, -i * 3, -7 - i * 8), w, h, 11, 11)
    frame.pipe(SATIN, '78868a', [(38, 604, 407), (38, 656, 396), (38, 681, 391)], 8, 10)
    frame.box(PLASTIC, '333a42', (38, 681, 388), (58, 40, 47), 14)
    trim = frame.at((38, 702, 388), x=90)
    chamfer(trim, SATIN, '808c94', (0, 0, 0), 33, 23, 3, 5)
    # Shift gate pattern, raised as a tiny inlay.
    for x in (-8, 0, 8):
        line(trim, PLASTIC, '2e3840', (x, -5), (x, 5), 1.4, -.8)
    line(trim, PLASTIC, '2e3840', (-8, 0), (8, 0), 1.4, -.8)

    frame.box(PLASTIC, '1f282e', (-14, 585, 163), (44, 9, 177), 3)
    frame.at((-14, 608, 166), x=-10).box(PLASTIC, '3c444a', (0, 0, 0), (30, 30, 153), 8)
    frame.box(SATIN, '85898b', (-14, 621, 246), (12, 12, 12), 3)
    cup = frame.at((84, 587, 178), x=90)
    band(cup, PLASTIC, '7a858a', [(37, 13), (37, 0), (34, -2), (31, 0), (29, 16)], 22)
    cup.disc(PLASTIC, '192229', (0, 0, 1), 32, 1, 22)
    frame.box(PLASTIC, '3d484e', (38, 605, 2), (209, 57, 187), 18)


def floor_and_seats(frame):
    # Footwells and rails run to the inside of the rocker; only the rear
    # cargo bay tapers past the wheel wells. The pedal footwell is boxed in.
    rails = np.array([
        (520, 349, -1523), (570, 349, -1130), (583, 343, -842), (711, 333, -800),
        (721, 322, -399), (721, 322, 339), (721, 322, 722), (652, 380, 806), (451, 413, 895),
    ])
    floor = np.array([[row * [-1, 1, 1], [0, row[1], row[2]], row] for row in rails])
    surface(frame, FLOOR, floor, [0, 1, 0])
    bulkhead = floor[-1] + np.array([[-264, 303, 21], [0, 303, 21], [264, 303, 21]])
    surface(frame, '2d353d', [floor[-1], bulkhead], [0, 0, -1])
    for s in (-1, 1):
        cheek = rails[-3:] * [s, 1, 1]
        surface(frame, '343c43', [cheek, cheek + np.array([[0, 426, 0], [s * 54, 369, 0], [s * 264, 303, 21]])],
                [-s, 0, -.4])
        lower = rails[3:5] * [s, 1, 1]
        surface(frame, DARK, [lower, lower + [s * 18, 245, 0]], [-s, 0, 0])
        frame.box(PLASTIC, '3a4147', (s * 713, 335, 141), (17, 26, 1104), 7)
        frame.box(PLASTIC, '2c3439', (s * 372, 327, 535), (366, 14, 441), 6)
        mat = frame.at((s * 372, 335, 535), x=90)
        chamfer(mat, PLASTIC, '3c454b', (0, 0, -1), 357, 429, 4, 22)
        for dz in (-35, -20, -5, 10, 25):
            mat.box(PLASTIC, '465054', (-25, 29 + dz, -3), (161, 1.5, 1.5))

        for dx in (-151, 151):
            frame.box(SATIN, '4a5157', (s * 371 + dx, 360, 238), (24, 36, 455), 4)
            frame.box(PLASTIC, DARK, (s * 371 + dx, 409, 242), (27, 87, 312), 6)
        frame.box(PLASTIC, '333c46', (s * 371, 481, 230), (384, 104, 403), 30)
        front_seat(frame, s * 371)

    for x, dim in ((-522, (41, 73)), (-401, (56, 52)), (-292, (34, 88))):
        pedal = frame.at((x, 472, 794), x=-20)
        pedal.box(PLASTIC, DARK, (0, 61, 14), (13, 105, 11), 2)
        pedal.box(PLASTIC, '4c565a', (0, 0, 0), (*dim, 9), 2.5)
        for y in (-.26 * dim[1], 0, .26 * dim[1]):
            pedal.box(PLASTIC, '656e72', (0, y, -5), (.79 * dim[0], 2.5, 2))

    # The rear bench is visible through the end glass and over an open door.
    frame.box(PLASTIC, CHARCOAL, (0, 490, -770), (1176, 240, 528), 53)
    frame.box(PLASTIC, CANVAS, (0, 619, -751), (1173, 103, 470), 36)
    frame.box(PLASTIC, DARK, (0, 557, -1307), (1170, 106, 527), 19)
    for x in (-394, 0, 394):
        back = frame.at((x, 793, -964), x=-13)
        back.box(PLASTIC, CHARCOAL, (0, 0, 0), (397, 387, 127), 41)
        back.box(PLASTIC, CANVAS, (0, 5, 52), (303, 343, 30), 11)
        if x:
            back.box(PLASTIC, DARK, (0, 209, 1), (151, 35, 74), 9)
            back.box(PLASTIC, FABRIC, (0, 265, 0), (221, 144, 107), 31)


def front_seat(frame, x):
    pan = frame.at((x, 622, 241), x=-5)
    pan.box(PLASTIC, CHARCOAL, (0, 0, 0), (436, 179, 460), 51)
    pan.box(PLASTIC, CANVAS, (0, 75, 12), (284, 53, 379), 19)
    for side in (-1, 1):
        pan.at((side * 165, 56, 0), z=side * 13).box(PLASTIC, '46535e', (0, 0, 28), (102, 70, 373), 30)
        pan.box(PLASTIC, THREAD, (side * 116, 103, 22), (1.6, 1.6, 280))
    back = frame.at((x, 883, 41), x=-12)
    back.box(PLASTIC, CHARCOAL, (0, 0, 0), (425, 435, 147), 44)
    back.box(PLASTIC, CANVAS, (0, 1, 68), (285, 378, 35), 10)
    shoulder_x = np.array([-127, -98, -58, 0, 58, 98, 127])
    for y, tint in ((-106, '647582'), (-40, '657482'), (26, '667685'), (92, '687987')):
        dy = np.array([9, 5, 1, 0, 1, 5, 9])
        surface(back, tint, [
            np.column_stack((shoulder_x, y + dy + d, np.full(7, 86.1 + relief)))
            for d, relief in ((-18, 0), (0, 3.3), (18, 0))
        ], [0, 0, 1])
    for side in (-1, 1):
        back.at((side * 160, 5, 54), z=-side * 5).box(PLASTIC, '4b5865', (0, 0, 0), (96, 310, 81), 31)
        back.box(SATIN, '6d777d', (side * 53, 220, 13), (12, 90, 12), 3)
        back.box(PLASTIC, THREAD, (side * 124, 0, 87), (1.5, 220, 1.5))
    back.box(PLASTIC, DARK, (0, 277, 10), (245, 169, 129), 37)
    back.box(PLASTIC, FABRIC, (0, 279, 67), (210, 128, 39), 13)
    back.box(PLASTIC, '535d68', (0, 259, -43), (167, 59, 25), 9)
    back.box(PLASTIC, '252c34', (0, -98, -77), (311, 133, 19), 7)
    back.box(PLASTIC, '586471', (0, -36, -87), (301, 13, 6), 2)


def belt_and_roof(frame, car):
    """Follow the coach apertures, keeping the inside as open as the outside."""
    mm = car.scale * 1000

    def side_point(u, v, sign, inset):
        w, y, z = car.opening(u, v)
        return np.array([sign * (w * mm - inset), y * mm, z * mm])

    def screen(t, v, end):
        w, y, z = car.opening(1 if end == 1 else 0, v)
        return np.array([t * w, y + car.crown * (1 - t * t), z]) * mm

    # The liner and its edge welt wrap below the full roof rather than
    # covering the windshield with an inward-facing wall.
    span = (-1., -.77, -.48, 0, .48, .77, 1.)
    sections = (0., .064, .20, .42, .67, .89, .956, 1.)
    lining = []
    for u in sections:
        w, y, z = car.opening(u, 1)
        lining.append(np.array([(t * (w * mm - 15), (y + car.crown * (1 - t * t)) * mm - 20,
                                 z * mm) for t in span]))
    surface(frame, '636d76', lining, [0, -1, 0])
    frame.box(PLASTIC, '545d65', (54, 1423, 161), (149, 33, 110), 11)
    frame.box(PLASTIC, 'b7a899', (54, 1405, 160), (67, 6, 59), 2.5)

    windshield_rows = (.042, .094, .211, .413, .6, .781, .914, .957)
    sills = (.0, .032, .054)
    for end in (-1, 1):
        header = np.array([[screen(t, v, end) - [0, 2, end * 11] for t in span]
                           for v in (.911, .951, .986, 1)])
        header[..., 0] -= np.asarray(span) * 15
        header[-1, :, 1] -= 18
        surface(frame, '535e66', header, [0, -.65, -end])
        for s in (-1, 1):
            pillar = []
            for v in windshield_rows:
                u = (v - .042) / .912
                rim = (.939 if end == 1 else .90) - .064 * abs(2 * u - 1) ** 5
                inner = screen(s * (rim * .968), v, end)
                outer = screen(s, v, end)
                pillar.append([inner - [s * 3, 1, end * 6], inner * .22 + outer * .78 + [-s * 23, -3, -end * 14],
                               outer + [-s * 32, -3, -end * 32]])
            surface(frame, '535f68', pillar, [-s * .33, -.1, -end])
            surface(frame, SEAL, np.array(pillar)[:, :2] +
                    np.array([[[0, 0, -end], [0, 0, end * 5]]]), [-s * .33, 0, -end])

    start = (-.16 - car.back) / (car.front - car.back)
    for s in (-1, 1):
        surface(frame, '555f68', [[side_point(u, v, s, inset) for u in sections]
                                  for v, inset in ((.921, 20), (.953, 24), (1, 15))], [-s, -1, 0])
        for u0, u1 in ((.071, .112), (.222, .247), (start - .020, start + .021)):
            surface(frame, '515e6a', [[side_point(u, v, s, inset) for u, inset in
                                      ((u0, 23), ((u0 + u1) / 2, 30), (u1, 23))]
                                     for v in (.033, .054, .22, .42, .62, .82, .951)], [-s, 0, 0])
        # Rear quarter panelling and its lower glass ledge. The forward door
        # panels move with the doors and are supplied by the exterior finish.
        rear_u = (0, .15, .27, .38, start)
        rim = np.array([[side_point(u, v, s, inset) for u in rear_u]
                        for v, inset in zip(sills, (62, 24, 7))])
        surface(frame, '46535a', rim, [-s, 1, 0])
        quarter = rim[0].copy()
        quarter[:, 1] = 714
        surface(frame, '353e48', [quarter, rim[0]], [-s, 0, 0])
        # The rear wheel housings rise above the tread and meet the narrow
        # luggage floor. Their vertical faces clear both sides of the tyres.
        arch_z = np.array([-1656, -1541, -1290, -1057, -843, -800, -566, quarter[-1, 2]])
        quarter_x = np.interp(arch_z, quarter[:, 2], quarter[:, 0])
        inner_x = s * np.array([583, 583, 583, 583, 583, 702, 706, 719])
        side_rows = [
            np.column_stack((quarter_x, np.full(len(arch_z), 714), arch_z)),
            np.column_stack((inner_x, np.full(len(arch_z), 707), arch_z)),
            np.column_stack((inner_x, np.full(len(arch_z), 343), arch_z)),
        ]
        surface(frame, '3f4851', side_rows[:2], [0, 1, 0])
        surface(frame, '353e48', side_rows[1:], [-s, 0, 0])
        cowl = np.array([[side_point(u, v, s, inset) for u in (.907, .948, 1.)]
                         for v, inset in ((0, 34), (.032, 29), (.054, 26))])
        surface(frame, '4a555e', cowl, [-s, 1, 0])
        surface(frame, DARK, [cowl[0] - [0, 155, 0], cowl[0]], [-s, 0, 0])
        # Close the light path through the shut line from behind the dash.
        # This return sits inboard of the moving door card and joins the sill.
        kick = frame.at((s * 702, 0, 0), y=90)
        kick.plate(PLASTIC, '323a43',
                   [(-693, 323), (-780, 336), (-801, 477), (-794, 727),
                    (-755, 850), (-711, 860), (-686, 797), (-681, 454)], 7)

    cover = np.array([[screen(t, .042, -1) for t in span], [screen(t, .042, -1) for t in span]])
    cover[0] += [0, -10, 7]
    cover[1] += [0, -345, 253]
    surface(frame, '454d53', cover, [0, 1, 1])


def finish(car, batches):
    """Replace the street-car cabin in an exterior-finished crossover."""
    model = Model()
    fixed = model.frame('cabin')
    fascia(fixed, car)
    centre_console(fixed)
    wheel(model, fixed)
    floor_and_seats(fixed)
    belt_and_roof(fixed, car)
    return [b for b in batches if b['part'] != 'cabin'] + list(model.meshes())
