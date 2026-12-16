"""Original parcel lockers and drinks cabinet for a pre-positioned fixtures.Scene.

The origin is the centre of the base at ground height. +Z faces the customer.
Cabinet dimensions, finishes and hardware are illustrative.
"""
from math import hypot


DIMENSIONS = (
    (1.94, .72, 2.04),
    (2.44, .84, 2.12),
    (1.34, .68, 1.93),
    (.98, .84, 1.98),
)

# Fractions from the bottom of each column. The cabinet widths and the
# full-height control columns give the three units different silhouettes.
LOCKER_COLORS = (
    ('47564f', '6b8176', 'a4b0a1', 'c8c0aa'),
    ('4b4d50', '929592', '646b6b', 'caae7d'),
    ('55534b', '938779', 'b2a898', 'bbc2ae'),
)
DOORS = (
    ((.35, .24, .14, .12, .15), (.29, .17, .17, .17, .20), (.40, .22, .15, .23)),
    ((.37, .16, .15, .16, .16), (.30, .14, .14, .14, .14, .14),
     (.29, .23, .16, .16, .16), (.49, .19, .16, .16)),
    ((.48, .29, .23), (.32, .19, .16, .16, .17)),
)


def _shade(rgb, value):
    return ''.join(f'{max(0, min(255, round(channel * value))):02x}'
                   for channel in bytes.fromhex(rgb))


def _front(scene, x, y, z, width, height, color, mode='solid'):
    w, h = width / 2, height / 2
    scene.face([(x-w, y-h, z), (x+w, y-h, z), (x+w, y+h, z), (x-w, y+h, z)],
               color, mode=mode)


def _stroke(scene, a, b, z, weight, color):
    dx, dy = b[0]-a[0], b[1]-a[1]
    r = weight / (2 * hypot(dx, dy))
    u, v = -dy*r, dx*r
    scene.face([(a[0]-u, a[1]-v, z), (b[0]-u, b[1]-v, z),
                (b[0]+u, b[1]+v, z), (a[0]+u, a[1]+v, z)], color)


def _hood(scene, w, d, h, color):
    # Two folded sheets, with the wider lower lip shedding water away
    # from the doors and a narrow, lighter fold catching the sky.
    scene.box(0, h-.080, -.004, w, .054, d-.008, color)
    scene.box(0, h-.028, -.008, w-.024, .056, d-.034, _shade(color, 1.13))
    scene.box(0, h-.097, d/2-.006, w-.056, .010, .012, _shade(color, .75))


def _base(scene, w, d):
    scene.box(0, -.003, -.030, w-.104, .154, d-.139, '383e3c')


def _icon(scene, x, y, z, color):
    # An original open carton drawn in local X/Y. The joined strokes sit at
    # successively separated depths so mitred line ends cannot depth-fight.
    corners = ((-.061, .031), (0, .063), (.061, .031),
               (.061, -.036), (0, -.066), (-.061, -.036))
    lines = [(corners[i], corners[(i+1) % len(corners)]) for i in range(len(corners))]
    lines += [(corners[0], (0, 0)), ((0, 0), corners[2]), ((0, 0), corners[4])]
    for i, (a, b) in enumerate(lines):
        _stroke(scene, (x+a[0], y+a[1]), (x+b[0], y+b[1]), z+i*.0006, .007, color)


def _terminal(scene, x, y, z, accent):
    scene.box(x, y, z, .167, .276, .018, '303937')
    _front(scene, x, y+.044, z+.011, .122, .089, '172124')
    _front(scene, x, y+.052, z+.013, .100, .067, '41615f', mode='unlit')
    for row, width in enumerate((.054, .069, .037)):
        _front(scene, x-.035+width*.5, y+.070-row*.015, z+.014, width, .004,
               'c2ded2', mode='unlit')
    for i, width in enumerate((.047, .032, .040)):
        _front(scene, x-.035+width/2, y+.071-i*.014, z+.015, width, .004, 'afc7ae')
    for row in range(3):
        for col in range(3):
            _front(scene, x-.024+col*.020, y-.040-row*.018, z+.011, .013, .011, '818c84')
    _front(scene, x+.052, y-.073, z+.011, .015, .015, accent)


def locker(scene, variant):
    """Draw parcel cabinet variant 0, 1 or 2."""
    if variant not in range(len(LOCKER_COLORS)):
        raise ValueError(f'Unknown parcel locker variant {variant}')
    w, d, h = DIMENSIONS[variant]
    case, door, alternating, accent = LOCKER_COLORS[variant]
    datum = d / 2
    front = datum-.055
    # The exposed recess around the raised doors reads as dark gasket lines.
    scene.box(0, (h+.008)/2, -.025, w-.050, h-.108, d-.060, case)
    _base(scene, w, d)
    _hood(scene, w, d, h, case)
    _front(scene, 0, h-.208, front+.003, w-.116, .118, _shade(case, .87))
    _front(scene, 0, h-.279, front+.004, w-.116, .006, accent)

    control = .232 if variant != 1 else .275
    lo, hi = -w/2+.071, w/2-.071
    control_side = -1 if variant == 1 else 1
    panel_x = (w/2-.071-control/2)*control_side
    scene.box(panel_x, (h-.26+.151)/2, front+.006, control-.011, h-.26-.151, .021, _shade(case, .89))
    _icon(scene, panel_x, h-.44, front+.019, accent)
    # Short indicator inside the rain hood. The carton and metal doors
    # remain shaded. Its colour is distinct from the street lamp lenses.
    _front(scene, panel_x, h-.205, front+.005, control-.048, .013, 'a3bfb7', 'unlit')
    _terminal(scene, panel_x, h*.61, front+.022, accent)
    _front(scene, panel_x, .382, front+.018, control-.067, .313, _shade(case, .75))
    _front(scene, panel_x, .476, front+.020, .054, .009, '919990')
    lo += control if control_side < 0 else 0
    hi -= control if control_side > 0 else 0

    column_width = (hi-lo) / len(DOORS[variant])
    panel_height = h-.304-.153
    for col, sizes in enumerate(DOORS[variant]):
        x = lo + (col+.5)*column_width
        low = .153
        for row, fraction in enumerate(sizes):
            height = fraction*panel_height
            y = low + height/2
            pigment = alternating if (col+2*row+variant) % 4 == 2 else door
            pigment = _shade(pigment, (.93, 1.0, 1.04)[(col+row) % 3])
            scene.box(x, y, front+.009, column_width-.011, height-.010, .025, pigment)
            _front(scene, x, low+height-.013, front+.024, column_width-.029, .004,
                   _shade(pigment, 1.16))
            latch = x + column_width*.36
            _front(scene, latch, y, front+.025, .030, .018, _shade(case, .66))
            _front(scene, latch+.003, y+.004, front+.027, .020, .004, 'abb3ae')
            low += height


def vending(scene):
    """Draw a separate refrigerated drinks cabinet with a recessed display."""
    w, d, h = DIMENSIONS[-1]
    case, trim = '435359', '768689'
    front = d/2-.053
    _base(scene, w, d)
    _hood(scene, w, d, h, case)
    # Back and wrap-around shell leave a real recess in the product bay.
    scene.box(0, .954, -.102, w-.046, 1.764, d-.305, case)
    for x in (-.429, .426):
        scene.box(x, .954, front-.082, .078, 1.782, .164, case)
    scene.box(.294, .950, front-.072, .219, 1.747, .155, '526263')
    scene.box(-.093, 1.757, front-.040, .616, .171, .093, case)
    scene.box(-.096, .294, front-.052, .627, .443, .101, case)
    _front(scene, -.091, 1.770, front+.012, .512, .066, '526971')
    # A small abstract cup mark, drawn from the folded rim and vessel edges.
    _stroke(scene, (-.138, 1.790), (-.051, 1.790), front+.014, .009, 'b5c5bf')
    scene.face([(-.119, 1.751, front+.016), (-.069, 1.751, front+.016),
                (-.059, 1.782, front+.016), (-.131, 1.782, front+.016)], 'b5c5bf')

    left, right, bottom, top = -.399, .211, .516, 1.677
    _front(scene, (left+right)/2, (bottom+top)/2, front-.161,
           right-left, top-bottom, '374947', 'unlit')
    for x in (left, right):
        scene.box(x, (bottom+top)/2, front-.002, .025, top-bottom+.023, .039, trim)
    for y in (bottom, top):
        scene.box((left+right)/2, y, front-.008, right-left-.028, .020, .037, trim)
    drinks = ('8a685b', '9c755d', '96a389', '688d8d', '7f8195', 'ba9e72')
    for row in range(5):
        y = .558 + row*.215
        scene.box(-.092, y, front-.099, .555, .029, .104, '4c5d5c')
        _front(scene, -.092, y+.001, front-.045, .522, .009, '97b8ae', 'unlit')
        for col in range(5):
            x = -.310 + col*.109
            tall = (col+row*2) % 4 != 1
            height, radius = (.115, .027) if tall else (.085, .033)
            pigment = drinks[(col*2+row) % len(drinks)]
            z = front-.105 + (col % 2)*.012
            y0, y1 = y+.013, y+.013+height
            scene.tube((x, y0, z), (x, y1, z), radius, pigment, 8, end=radius*.86, caps=True)
            if tall:
                scene.tube((x, y1-.008, z), (x, y1+.020, z), .017, _shade(pigment, .68),
                           7, end=.014, caps=True)
            else:
                scene.tube((x, y1-.003, z), (x, y1+.004, z), radius*.88, 'a2ada7', 8, caps=True)
            _front(scene, x, y0+height*.48, z+radius+.001, radius*1.41, height*.24,
                   _shade(pigment, 1.17), 'unlit')
    # Internal worklight above the top shelf, with the original glass and
    # shaded bottles in front of the cool panel. No extra light slot.
    _front(scene, -.092, top-.026, front-.013, .530, .019, 'd5e5d7', 'unlit')

    # Thin reflection marks suggest glazing while keeping the open display
    # opaque and avoiding sorting with the drinks in the recess.
    _stroke(scene, (-.367, 1.526), (-.199, 1.642), front+.011, .010, 'a8bab4')
    _stroke(scene, (-.367, 1.490), (-.279, 1.552), front+.011, .006, '7d9392')
    _stroke(scene, (.088, .572), (.179, .634), front+.011, .005, '798f90')
    _terminal(scene, .303, 1.191, front+.013, 'a5a58b')
    scene.box(.302, .936, front+.019, .137, .061, .020, '344044')
    _front(scene, .302, .942, front+.031, .064, .009, '141c20')
    _front(scene, .329, .899, front+.018, .013, .009, 'b2a17a', mode='unlit')
    # The lower delivery flap sits behind a lipped frame.
    scene.box(-.092, .310, front+.006, .456, .216, .023, '334147')
    _front(scene, -.092, .315, front+.020, .399, .149, '263235')
    _front(scene, -.092, .375, front+.021, .370, .010, '627573')
