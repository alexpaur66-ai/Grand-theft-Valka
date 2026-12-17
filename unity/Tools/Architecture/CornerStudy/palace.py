"""Glass street front for Palác Anděl on Plzeňská (tasks 131–133).

A drop-in for the Smíchov house generator (`unity/Tools/Smichov/buildings.py`).
The generic generator would draw this 2002 commercial block as a cream 19th-century
townhouse with balconies. Two dated photographs show a glass curtain wall
over a shop floor with a dark fascia band. See README.md for the evidence,
the dates and what is measured, photographed or estimated.

The production bake wires this frontage in without random draws, following `Smichov/Plzenska/upper_shell.py`:

1. End of `Building.__init__`:   ``self.palace = palace.fit(self, record['id'])``
2. In `Building.bake()`, before `exterior()` / `windows()` for each face:
   ``if self.palace and palace.owns(self.palace, face): continue``
3. End of `Building.bake()`:     ``if self.palace: palace.build(self, sys.modules[__name__])``

`fit()` flattens the roof (the generator then draws a flat roof over the
whole outline at the street-wall top) and keeps the 20 m envelope, the
footprint, the seeded streams and every collision row. `build()` draws only
on the two street walls named in SPEC, through the generator's own `Wall`
API and its existing `FacadeLime` and `FacadeBays` batches (office glazing
tiles), so no texture, atlas or material changes.
"""
from __future__ import annotations

import math

# Game id = 2**45 + OSM way id 30635555 (name=Palác Anděl, building=commercial,
# building:levels=6, roof:shape=flat, start_date=2002-06-26; OSM v6 2018-01-30).
KEY = '35184402724387'

# Measured: outline vertices in game metres (+X east, +Z north), taken from
# Smichov/data/buildings.json (OSM outline, Protomaps extract 2026-10-07).
# Each face runs counter-clockwise, so its outward side is +Z for the front.
FRONT = ((-93.349, -21.987), (-140.201, -26.965))   # Plzeňská, 47.11 m
RETURN = ((-90.469, -38.072), (-93.349, -21.987))   # east end, 16.34 m

SPEC = {
    'faces': {'front': FRONT, 'return': RETURN},
    # Estimates (not measured). Read from photograph proportions or chosen
    # to fit the generator's 20 m height (OSM 6 levels, 3 m x levels + 2).
    'ground': 4.60,        # shop floor, glazing head below the fascia
    'fascia': (4.00, 4.60),  # dark band over the shop floor, above local base
    'floor': 3.08,         # five upper rows: 4.60 + 5 x 3.08 = 20.0 m
    'spandrel': .86,       # dark glass band at each slab
    'mullion': 1.35,       # vertical module of the curtain wall
    'mullion_width': .07,
    'mullion_out': .12,    # mullion caps stand proud of the footprint line
    'wall_out': .03,       # glass plane just outside the mapped line
    'coping': .34,         # aluminium coping over the street-wall top
    'attic_height': 23.0,  # mapped building:part height (OSM via Protomaps), not measured
    'columns': 6,          # bays on the front; 7 round columns incl. both ends
    'column_radius': .28,
    'column_inset': .36,   # column centre behind the mapped line
    'recess': .95,
    'end': .12,            # solid jamb at each end of the shop recess         # shop glazing set back behind the columns
    # Colours: approximate, read by eye from photographs of unknown white
    # balance. Glass tints multiply the existing office glazing tiles.
    'spandrel_tint': '495660',
    'metal': 'a4aaac',
    'dark': '2c3133',
    'soffit': '3a3f41',
}
SIDES = ('front', 'return')
MATCH = .05  # metres; anchors must match the generator outline this closely


def _near(a, b):
    return math.dist(a, b) <= MATCH


def _skew(p, q, r):
    """|cot| of the corner at q between walls p-q and q-r (0 for a right angle)."""
    ux, uz = q[0]-p[0], q[1]-p[1]
    vx, vz = r[0]-q[0], r[1]-q[1]
    dot = ux*vx + uz*vz
    cross = abs(ux*vz - uz*vx)
    return abs(dot)/max(cross, 1e-9)


def _clearance(building, a, b):
    """Margins (start, end) in metres that keep every depth from -1.0 to +0.15 m
    out of the neighbouring footprints. The mapped outlines overlap in thin
    slivers at party walls; the neighbour's wall is the visible one there."""
    from shapely import Point
    w = math.dist(a, b)
    tx, tz = (b[0]-a[0])/w, (b[1]-a[1])/w
    others = [shape for record, shape in building.city.parcels
              if shape is not building.shape and shape.distance(building.shape) < 1]

    def blocked(u):
        for d in (-1.0, -.5, 0, .15):
            p = Point(a[0] + u*tx + d*tz, a[1] + u*tz - d*tx)
            if any(o.contains(p) for o in others):
                return True
        return False

    margins = []
    for direction in (1, -1):
        m = 0.0
        for step in range(101):
            u = step/100
            if blocked(u if direction > 0 else w - u):
                m = u + .01
        margins.append(round(m, 2))
    return tuple(margins)


def fit(building, key):
    """Flat roof at the existing street-wall top. Returns the spec or None. No random draw."""
    if key != KEY:
        return None
    # The mapped 23 m building:part (a set-back top storey with a rounded
    # east end) is drawn here as glass too, so the generator's generic
    # upper_storeys() must not draw it a second time.
    parts = [(h, shape) for h, shape in building.parts]
    if len(parts) != 1 or abs(parts[0][0] - SPEC['attic_height']) > .01:
        raise ValueError('Palác Anděl expects one mapped 23 m section')
    found = {name: None for name in SIDES}
    skew = {}
    ring = list(building.shape.exterior.coords)[:-1]
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i+1) % n]
        for name, (p, q) in SPEC['faces'].items():
            if _near(a, p) and _near(b, q):
                found[name] = (a, b)
                # How far a wall end must step in per metre of depth so that
                # recessed parts stay inside the skewed neighbouring walls.
                skew[name] = (_skew(ring[i-1], a, b), _skew(a, b, ring[(i+2) % n]))
    if None in found.values():
        raise ValueError(f'Palác Anděl outline changed; recheck anchors: {found}')
    clear = {name: _clearance(building, *found[name]) for name in SIDES}
    top = building.base + building.height
    if abs(SPEC['ground'] + 5*SPEC['floor'] - building.height) > .02:
        raise ValueError('Curtain-wall rows no longer fill the generator height')
    building.rise = 0
    building.eaves = top
    building.top = top
    building.parts = []
    return {'edges': found, 'skew': skew, 'clear': clear, 'top': top, 'base': building.base, 'bottom': building.bottom, 'attic': parts[0][1],
            'attic_top': building.base + parts[0][0]}


def owns(spec, face):
    """True for the two walls this module draws (the generator skips them)."""
    a = (face.x, face.z)
    b = (face.x + face.tx*face.length, face.z + face.tz*face.length)
    return any(_near(a, p) and _near(b, q) for p, q in spec['edges'].values())


def rows(spec):
    """(low, high) of the five upper rows above the base, metres."""
    g, f = SPEC['ground'], SPEC['floor']
    return [(g + i*f, g + (i+1)*f) for i in range(5)]


def mullions(length):
    """U of the mullion centres, ends included, evenly spread at about SPEC['mullion']."""
    n = max(1, round(length / SPEC['mullion']))
    return [length*i/n for i in range(n+1)]


def columns(length):
    """U of the round column centres along the front."""
    n = SPEC['columns']
    edge = SPEC['column_radius'] + .12
    return [edge + (length - 2*edge)*i/n for i in range(n+1)]


def layout(spec):
    """Pure data: every element as (side, kind, u0, u1, low, high, d0, d1) in face metres above base.

    d is depth outward from the mapped line (negative = inside). Used by
    build() and by the tests; anchors are derived from it.
    """
    out = []
    S = SPEC
    for side in SIDES:
        a, b = spec['edges'][side]
        w = math.dist(a, b)
        top = spec['top'] - spec['base']
        sole = spec['bottom'] - spec['base']   # below the lowest ground on the outline
        ms = mullions(w)
        for low, high in rows(spec):
            out.append((side, 'spandrel', 0, w, low, low + S['spandrel'], 0, S['wall_out']))
            out.append((side, 'vision', 0, w, low + S['spandrel'], high, 0, S['wall_out']))
            out.append((side, 'transom', 0, w, low + S['spandrel'] - .04, low + S['spandrel'] + .04,
                        S['wall_out'], S['mullion_out']))
        for u in ms:
            u0 = max(0, u - S['mullion_width']/2)
            u1 = min(w, u + S['mullion_width']/2)
            out.append((side, 'mullion', u0, u1, S['ground'], top, S['wall_out'], S['mullion_out']))
        out.append((side, 'coping', 0, w, top - .05, top + S['coping'] - .05, -.25, S['mullion_out']))
        f0, f1 = S['fascia']
        out.append((side, 'fascia', 0, w, f0, f1, 0, S['wall_out'] + .05))
        if side == 'front':
            for u in columns(w):
                out.append((side, 'column', u - S['column_radius'], u + S['column_radius'],
                            sole, f0, -S['column_inset'] - S['column_radius'],
                            -S['column_inset'] + S['column_radius']))
            out.append((side, 'shop', 0, w, sole, f0, -S['recess'], -S['recess']))
            out.append((side, 'soffit', 0, w, f0, f0, -S['recess'], 0))
        else:
            # No photograph shows this end at street level: plain dark cladding.
            out.append((side, 'cladding', 0, w, sole, f0, 0, .02))
    clipped = []
    for side, kind, u0, u1, low, high, d0, d1 in out:
        a, b = spec['edges'][side]
        w = math.dist(a, b)
        k0, k1 = spec['skew'][side]
        c0, c1 = spec['clear'][side]
        inside = max(0, -d0) + .01 if d0 < 0 else 0
        u0 = max(u0, c0, inside*k0 + (S['end'] if kind in ('shop', 'soffit') else 0))
        u1 = min(u1, w - c1, w - inside*k1 - (S['end'] if kind in ('shop', 'soffit') else 0))
        if u1 - u0 > .005:
            clipped.append((side, kind, u0, u1, low, high, d0, d1))
    return clipped


def _column(face, u, low, high, d, radius, color, art, sides=12):
    """Upright cylinder in face coordinates, closed at the top under the soffit."""
    # Clockwise in (u, d), so Wall.panel's winding faces away from the axis.
    ring = [(u + radius*math.cos(t), d + radius*math.sin(t))
            for t in (-2*math.pi*k/sides for k in range(sides))]
    lime = face.lime
    for (u0, d0), (u1, d1) in zip(ring, ring[1:] + ring[:1]):
        lime.face((face.at(u0, low, d0), face.at(u0, high, d0),
                   face.at(u1, high, d1), face.at(u1, low, d1)), color,
                  bottom=art.tint(color, .82))


def office_glass(side, floor, pane):
    """Adjacent windows share a room light while retaining separate blinds."""
    group = (pane + floor % 2) // (2 + floor % 2)
    key = 173 * group + 43 * floor + (101 if side == 'front' else 47)
    # The shader reads the neutral red/green byte as a window seed. A positive
    # green offset instead denotes the special gradient glazing on the hill.
    # The EveningRooms hash gives each tuple the same brightness and
    # dominant lamp across the glazing, with slightly different fabrics.
    # Index = office atlas tile, followed by the neutral seed per module.
    shades = ((2, 185, 188, 191), (3, 184, 185, 186), (4, 192, 193, 189),
              (3, 189, 192, 189), (2, 197, 200, 202), (4, 185, 188, 185),
              (2, 187, 201, 187), (4, 196, 194, 200), (3, 187, 193, 197),
              (3, 198, 199, 200), (2, 183, 189, 186), (4, 187, 195, 187))
    row = shades[(key + 2 * group * floor) % len(shades)]
    value = row[1 + pane % 3]
    return (value, value, value + 6), ('office', row[0])


def storefront(face, left, right, low, top, recess, bay):
    """Illustrative display lighting behind the photographed dark colonnade."""
    width = right - left
    dark, metal = SPEC['dark'], SPEC['metal']
    transom = top - .66
    # Distinct unbranded stock, alternating displays from the existing atlas.
    styles = (6, 22, 7, 2, 18, 14, 30, 4, 20, 15, 31, 12, 28, 8, 24, 0, 16, 5)
    display = styles[bay % len(styles)]
    entry = bay in (1, 7, 13) and width > 1.8
    sill = low + (.045 if entry else .3)
    face.panel(left, right, low, sill, recess, dark)
    face.panel(left, right, sill, transom, recess, 'e2e0d9', ('shop', display))
    face.panel(left, right, transom, top, recess, '939ba0', ('office', 1))
    face.ledge(left, right, transom-.03, transom+.035, recess+.062, dark, inset=recess)
    face.ledge(left, min(right, left+.06), sill, top, recess+.065, dark, inset=recess)
    face.ledge(left, right, sill-.04, sill+.014, recess+.064, metal, inset=recess)
    if entry:
        mid = (left+right)*.5
        face.ledge(mid-.018, mid+.018, sill, transom, recess+.038, dark, inset=recess)
        for door in (-1, 1):
            u = mid+.12*door
            face.ledge(u-.016, u+.016, sill+.71, sill+1.52, recess+.104, metal, inset=recess+.069, back=True)
            for y in (sill+.79, sill+1.44):
                face.ledge(u-.015, u+.015, y-.018, y+.018, recess+.07, metal, inset=recess)


def build(building, art):
    """Draw both street walls. Returns the triangle count added."""
    spec = building.palace
    S = SPEC
    base = spec['base']
    count = 0
    for side in SIDES:
        a, b = spec['edges'][side]
        face = art.Wall(a, b, building.batches)
        w = face.length
        before = sum(len(batch.indices) for batch in building.batches.values())
        for _, kind, u0, u1, low, high, d0, d1 in [e for e in layout(spec) if e[0] == side]:
            y0, y1 = base + low, base + high
            if kind == 'vision':
                floor = round((low - S['spandrel'] - S['ground']) / S['floor'])
                ms = mullions(w)
                for i, (m0, m1) in enumerate(zip(ms, ms[1:])):
                    m0, m1 = max(m0, u0), min(m1, u1)
                    if m1 - m0 > .01:
                        face.panel(m0, m1, y0, y1, d1, *office_glass(side, floor, i))
            elif kind == 'spandrel':
                # Opaque cladding over the slab. Using an office texture here
                # made one virtual room stretch across the entire 47 m wall.
                face.panel(u0, u1, y0, y1, d1, S['spandrel_tint'], bottom='36434c')
            elif kind in ('transom', 'mullion', 'coping'):
                face.ledge(u0, u1, y0, y1, d1, S['metal'], inset=d0, back=d0 < 0)
            elif kind == 'fascia':
                face.ledge(u0, u1, y0, y1, d1, S['dark'], inset=d0)
            elif kind == 'column':
                _column(face, (u0+u1)/2, y0, y1, (d0+d1)/2, S['column_radius'], S['dark'], art)
            elif kind == 'shop':
                ms = [m for m in mullions(w)[::2] if u0 < m < u1]
                ms = [u0, *ms, u1]
                for bay, (m0, m1) in enumerate(zip(ms, ms[1:])):
                    if m1 - m0 < .2:
                        continue
                    ground = art.elevation(*face.xz((m0+m1)/2, d0))
                    lo = float(ground) + .04
                    face.panel(m0, m1, spec['bottom'], lo, d0, S['dark'])
                    storefront(face, m0, m1, lo, y1, d0, bay)
            elif kind == 'soffit':
                lime = face.lime
                lime.face((face.at(u0, y0, d1), face.at(u1, y0, d1),
                           face.at(u1, y0, d0), face.at(u0, y0, d0)), S['soffit'])
                # Jambs: solid wall from each corner to the recess, and its side.
                for a0, a1 in ((0, u0), (u1, w)):
                    face.panel(a0, a1, spec['bottom'], y0, 0, S['dark'])
                for u, flip in ((u0, True), (u1, False)):
                    lo = spec['bottom']
                    quad = (face.at(u, lo, d0), face.at(u, y0, d0), face.at(u, y0, d1), face.at(u, lo, d1))
                    lime.face(quad[::-1] if flip else quad, S['dark'])
            elif kind == 'cladding':
                face.panel(u0, u1, y0, y1, d1, S['dark'], bottom=art.tint(S['dark'], .8))
        after = sum(len(batch.indices) for batch in building.batches.values())
        count += after - before
    before = sum(len(batch.indices) for batch in building.batches.values())
    attic(building, spec, art)
    count += sum(len(batch.indices) for batch in building.batches.values()) - before
    building.city.stats['palace triangles'] += count
    return count


def attic(building, spec, art):
    """The set-back glass storey on the mapped 23 m section, with its flat roof."""
    S = SPEC
    low, high = spec['top'], spec['attic_top']
    shape = spec['attic']
    boundary = building.shape.exterior
    for index, (start, end) in enumerate(art.edges(shape)):
        face = art.Wall(start, end, building.batches)
        w = face.length
        if w < .05:
            continue
        mid = art.Point((start[0]+end[0])/2, (start[1]+end[1])/2)
        if boundary.distance(mid) < .3:
            # Over a side or rear wall shared with the neighbour: closed, no glass.
            face.panel(0, w, low, high, 0, S['dark'])
            continue
        ms = mullions(w)
        for i, (m0, m1) in enumerate(zip(ms, ms[1:])):
            face.panel(m0, m1, low, high - .3, 0, *office_glass('attic', 5, i+index))
        face.panel(0, w, high - .3, high, 0, S['metal'])
        for u in ms:
            u0, u1 = max(0, u - S['mullion_width']/2), min(w, u + S['mullion_width']/2)
            if u1 - u0 > .01:
                face.ledge(u0, u1, low, high - .3, .06, S['metal'])
    art.roof(building.batches, shape, high, 0, 'flat', S['metal'], '727976', False)


def anchors(spec):
    """Game-coordinate anchors (x, y, z) for placement checks and dressing."""
    S = SPEC
    out = {}
    base = spec['base']
    for side in SIDES:
        (ax, az), (bx, bz) = spec['edges'][side]
        w = math.dist((ax, az), (bx, bz))
        tx, tz = (bx-ax)/w, (bz-az)/w
        nx, nz = tz, -tx
        out[side] = {
            'start': (round(ax, 3), round(base, 3), round(az, 3)),
            'end': (round(bx, 3), round(base, 3), round(bz, 3)),
            'outward': (round(nx, 4), 0.0, round(nz, 4)),
            'length_m': round(w, 3),
            'fascia_top_y': round(base + S['fascia'][1], 3),
            'coping_top_y': round(spec['top'] + S['coping'] - .05, 3),
            'outermost_m': S['mullion_out'],
        }
        if side == 'front':
            out[side]['columns'] = [
                (round(ax + u*tx - (S['column_inset'])*nx, 3), round(base, 3),
                 round(az + u*tz - (S['column_inset'])*nz, 3)) for u in columns(w)]
    return out
