"""Five fitted hotel and retail walls in the shipping Smíchov house bake."""

import math

import numpy as np

from . import front
from AndelGlazing import bookwindow as glazing

KEY = front.KEY
STONE = 'b8aa96'
LIME = 'c9bead'
BASE = '77746e'
ZINC = '505b5e'
BRONZE = '6c604a'
SHOP = '383d3c'
RECESS = -.28
WINDOW = -.19
DECK = 20.55
FASCIA = (3.54, 4.06)


def fit(building, art):
    _, walls, points = front.load()
    doors = front.doors(walls, points)
    fitted = {}
    outline = list(art.edges(building.shape))
    for wall in walls:
        [(a, b)] = [(a, b) for a, b in outline if math.dist(a, wall['a']) < .015
                    and math.dist(b, wall['b']) < .015]
        if abs(math.dist(a, b) - wall['length']) > .015:
            raise ValueError('Stroupežnického frontage length changed')
        left, right = art.palace._clearance(building, a, b)
        fitted[a] = (wall['edge'], b, left, right,
                     [door for door in doors if door['edge'] == wall['edge']])
    if building.parts or building.rise or building.eaves >= building.base + DECK:
        raise ValueError('Recheck the Stroupežnického roof before fitting the frontage')
    return fitted


def bays(left, right, doors):
    """Fit the fixed thresholds first, then distribute display and wall modules."""
    def fill(start, end):
        count = max(1, round((end-start)/3.22))
        if end-start > 1e-5:
            marks = np.linspace(start, end, count+1)
            yield from ((a, b, None) for a, b in zip(marks, marks[1:]))

    start = left
    for door in sorted(doors, key=lambda d: d['u']):
        half = door['width']/2+(.48 if door['kind'] == 'hotel' else .34)
        a, b = door['u']-half, door['u']+half
        if a < start or b > right:
            raise ValueError('The surveyed storefront modules overlap')
        yield from fill(start, a)
        yield a, b, door
        start = b
    yield from fill(start, right)


def threshold_heights(points):
    """Sample the shipped PG01 top surface at the door approaches and plinths."""
    from foliage import surface_samples
    from NovySmichov.contact import read_ground

    pts = np.asarray(points)
    low, high = pts.min(axis=0), pts.max(axis=0)
    _, groups, _ = read_ground()
    nearby = []
    for _, xyz in groups:
        xz = xyz[:, :, [0, 2]]
        mask = ((xz.max(axis=1) >= low) & (xz.min(axis=1) <= high)).all(axis=1)
        nearby.append(xyz[mask])
    tris = np.concatenate(nearby).astype(float)
    item, heights, _, _ = surface_samples(pts, tris[:, :, [0, 2]], tris[:, :, 1])
    ids, first = np.unique(item, return_index=True)
    if not np.array_equal(ids, np.arange(len(points))):
        raise ValueError('Missing PG01 surface at the Stroupežnického frontage')
    return heights[first]


def glazed_door(face, left, right, sill, head, door, display):
    center = door['u']
    a, b = center-door['width']/2, center+door['width']/2
    hotel = door['kind'] == 'hotel'
    depth = RECESS-.035 if hotel else RECESS
    trim = BRONZE if hotel else ZINC
    glass = 'cdcdb8' if hotel else 'dbdbc0'
    # Narrow side strips are jamb infill, below the room shader's pane width.
    face.panel(left, a, sill, head, depth, trim)
    face.panel(b, right, sill, head, depth, trim)
    for lo, hi in ((a, center), (center, b)):
        face.panel(lo, hi, sill, head, depth+.003, glass, display)
        face.ledge(lo+.026, hi-.026, sill+.012, sill+.16, depth+.043, trim, inset=depth)
        # Wide bronze pulls with stand-offs and a manifestation stripe.
        u = center + (.115 if lo >= center else -.115)
        face.ledge(u-.029, u+.029, sill+.84, sill+1.30, depth+.123, 'b19c76',
                   inset=depth+.072, back=True)
        face.panel(lo+.029, hi-.029, sill+1.39, sill+1.434, depth+.015, 'bfb7a4')
    for u in (a, center, b):
        face.ledge(u-.026, u+.026, sill, head, depth+.061, trim, inset=depth)
    face.ledge(a, b, sill-.045, sill, 0, '9e9588', inset=depth)


def hotel_lettering(face, center, y):
    """Folded brass lettering on the recessed entrance fascia."""
    glyphs = (
        ((0, 0, 1, 5), (4, 0, 5, 5), (1, 2, 4, 3)),                  # H
        ((0, 1, 1, 4), (4, 1, 5, 4), (1, 0, 4, 1), (1, 4, 4, 5)),    # O
        ((2, 0, 3, 4), (0, 4, 5, 5)),                                # T
        ((0, 0, 1, 5), (1, 0, 5, 1), (1, 2, 4, 3), (1, 4, 5, 5)),    # E
        ((0, 0, 1, 5), (1, 0, 5, 1)),                                # L
    )
    pitch = .045
    for i, glyph in enumerate(glyphs):
        x = center+(i*6-14.5)*pitch
        for l, b, r, t in glyph:
            face.panel(x+l*pitch, x+r*pitch, y+b*pitch, y+t*pitch, -.014, 'c7b089')


def shopfront(face, start, end, door, grade, base, bottom, section, i, doors):
    top = base+FASCIA[0]
    pier = min(.245, (end-start)/4)
    left, right = start+pier, end-pier
    solid = right-left < .85 or (door is None and section == 7 and i % 3 == 1)
    if solid:
        face.panel(start, end, bottom, grade+.78, 0, BASE, bottom='696760')
        face.panel(start, end, grade+.78, top, 0, STONE)
        return
    sill = grade+(.037 if door else .34)
    head = min(grade+2.48, top-.31)
    face.ledge(start, left, bottom, top, 0, STONE, inset=RECESS)
    face.ledge(right, end, bottom, top, 0, STONE, inset=RECESS)
    face.panel(left, right, bottom, sill, RECESS, BASE)
    face.ledge(left, right, top-.047, top, 0, SHOP, inset=RECESS)
    tile = (i*5+section) % 8
    display = ('office', tile)
    if door:
        if door['kind'] == 'hotel':
            display = 'office', 1
        else:
            display = {'shop=books': ('shop', 2), 'tourism=museum': ('shop', 6)}.get(door['use'], display)
        glazed_door(face, left, right, sill, head, door, display)
    else:
        if section == 15:
            near = min(doors, key=lambda d: abs(d['u']-(start+end)/2))
            if abs(near['u']-(start+end)/2) < 3.1:
                display = 'shop', 2 if near['use'] == 'shop=books' else 6
        mid = (left+right)/2
        tint = 'b3b9b5' if display[0] == 'office' else 'cbc3b3'
        if not glazing.claim(face, section, start, end, left, right, sill, head, RECESS):
            for a, b in ((left, mid), (mid, right)):
                face.panel(a, b, sill, head, RECESS, tint, display)
        face.ledge(mid-.028, mid+.028, sill, head, RECESS+.064, ZINC, inset=RECESS)
        face.ledge(left, right, sill-.062, sill, -.063, BASE, inset=RECESS)
    face.panel(left, right, head, top-.047, RECESS, '788886', ('office', tile))
    face.ledge(left, right, head-.03, head+.034, RECESS+.059, ZINC, inset=RECESS)
    face.ledge(left, right, sill-.012, sill+.025, RECESS+.067, ZINC, inset=RECESS)
    if door:
        # Original Czech category plates from the existing atlas. The hotel
        # entry uses a bronze soffit wholly inside the collision footprint.
        sign = {'shop=books': 2, 'tourism=museum': 6}.get(door['use'])
        if sign is not None:
            u = door['u']
            face.panel(u-.76, u+.76, top+.117, top+.439, -.015, 'eee9db', ('sign', sign))
        elif door['kind'] == 'hotel':
            face.ledge(left-.09, right+.09, top-.105, top+.007, 0, BRONZE, inset=RECESS-.07)
            hotel_lettering(face, door['u'], top+.142)


def window_jamb(face, a, b, sill, head, *, left):
    face.panel(a, b, sill, head, 0, LIME)
    edge = b if left else a
    points = (face.at(edge, sill, 0), face.at(edge, head, 0),
              face.at(edge, head, WINDOW), face.at(edge, sill, WINDOW))
    face.lime.face(points if left else points[::-1], STONE)


def upper_wall(face, left, right, base, section):
    fascia = base+FASCIA[1]
    first = base+front.GROUND_FLOOR
    face.panel(left, right, fascia, first, 0, LIME)
    count = max(1, round((right-left)/2.95))
    divisions = np.linspace(left, right, count+1)
    for floor in range(front.LEVELS-1):
        bottom = first+floor*front.STOREY
        sill, head = bottom+.72, bottom+2.58
        top = bottom+front.STOREY
        face.panel(left, right, bottom, sill, .018, LIME, bottom=STONE)
        face.ledge(left+.034, right-.034, sill-.115, sill-.056, .057, STONE, inset=.018)
        face.panel(left, right, head, top, 0, LIME)
        for i, (a, b) in enumerate(zip(divisions, divisions[1:])):
            margin = min((b-a)*.245, .34 if section == 7 else .44)
            l, r = a+margin, b-margin
            window_jamb(face, a, l, sill, head, left=True)
            window_jamb(face, r, b, sill, head, left=False)
            mid = (l+r)/2
            face.ledge(l, r, head-.044, head, 0, STONE, inset=WINDOW, close=False)
            face.ledge(l, r, sill, sill+.045, .024, STONE, inset=WINDOW, close=False)
            for pane, (lo, hi) in enumerate(((l, mid), (mid, r))):
                seed = (section*263 + i*71 + floor*911) & 255
                value = 166 + ((seed + pane*5) % 15)
                face.panel(lo, hi, sill+.033, head-.025, WINDOW,
                           (value, value+4, value+5), ('office', (seed >> 4) % 8))
            face.panel(mid-.032, mid+.032, sill+.032, head-.022, WINDOW+.036, ZINC)
    roof_top = base+front.TOP
    face.ledge(left, right, first+(front.LEVELS-1)*front.STOREY, roof_top-.095,
               0, LIME, inset=-.18)
    face.ledge(left, right, roof_top-.095, roof_top, .043, ZINC,
               inset=-.23, back=True)


def build(building, fitted, art):
    base = building.base
    jobs, samples = [], []
    for a, (section, b, clear_l, clear_r, doors) in fitted.items():
        face = art.Wall(a, b, building.batches)
        left, right = clear_l, face.length-clear_r
        modules = list(bays(left, right, doors))
        for x0, x1, door in modules:
            u = door['u'] if door else (x0+x1)/2
            samples.append(face.xz(u, .20))
        jobs.append((face, section, left, right, doors, modules))

    grade = iter(threshold_heights(samples))
    for face, section, left, right, doors, modules in jobs:
        for i, (a, b, door) in enumerate(modules):
            ground = next(grade)
            shopfront(face, a, b, door, ground, base, min(building.bottom, ground-.45), section, i, doors)
        face.ledge(left, right, base+FASCIA[0], base+FASCIA[1], -.024, SHOP, inset=RECESS)
        upper_wall(face, left, right, base, section)

    # Leave every existing court and party wall in place. Close the small
    # band from its existing eave up to the raised roof deck.
    for a, b in art.edges(building.shape):
        if a in fitted:
            continue
        face = art.Wall(a, b, building.batches)
        face.panel(0, face.length, building.eaves, base+DECK, 0, building.walls)

    # Low standing seams break up the graphite deck. Keep the lines a metre
    # inside the footprint, including the returns and the party boundaries.
    from shapely import LineString, get_parts
    a, b, _, world = art.roof_frame(building.shape)
    inside = building.shape.buffer(-.95)
    for v in np.arange(-b+1.7, b-1, 1.55):
        line = LineString((world(-a, v), world(a, v)))
        for run in get_parts(line.intersection(inside)):
            if isinstance(run, LineString) and run.length >= .8:
                face = art.Wall(run.coords[0], run.coords[-1], building.batches)
                face.ledge(0, face.length, base+DECK, base+DECK+.021, .021, '777d79', inset=-.018)
