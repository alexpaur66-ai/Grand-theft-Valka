"""Glazed main entrance of Nový Smíchov on Plzeňská (tasks 176–178).

The main entrance in the Smíchov house generator (`unity/Tools/Smichov/buildings.py`).
The previous generic `mall` style drew the mapped
main entrance as one timber shop door and a shop window under the same dark
cladding as the rest of the 15 m block. A 2006 photograph from the tram stop
shows a full-height glass bay there, with a sloping glass top that leans out
over the pavement and a recessed ground-floor entrance under a dark band.
See README.md for the evidence and for what is measured, photographed or estimated.

Dispatch in the production bake (three lines, no new random draws):

1. End of `Building.__init__`:  ``self.entrance = entrance.fit(self, record['id'])``
2. In `Building.bake()`, first line inside ``for face, grade, direction in self.regular_walls():``
   ``if self.entrance and entrance.owns(self.entrance, face): face = entrance.scratch(face)``
   The generic drawing of the two walls still runs, so every seeded stream
   advances exactly as before, but it lands in a throwaway batch set.
3. End of `Building.bake()`:  ``if self.entrance: entrance.build(self, sys.modules[__name__])``

`build()` uses the generator's own `Wall` API and existing `FacadeLime` and
`FacadeBays` batches. The fitted wall chain follows the jambs and rear
glazing, allowing access to the recessed entrance on the existing pavement.
"""
from __future__ import annotations

import math
from collections import defaultdict

# Game id = 2**45 + OSM way id 382843342 (name=Nový Smíchov, shop=mall,
# building=retail, building:levels=4, height=15, start_date=2001; way v34).
KEY = '35184754932174'

# Measured: two consecutive outline edges in game metres (+X east, +Z north),
# taken from Smichov/data/buildings.json (OSM outline, Protomaps extract
# 2026-10-07). The ring runs counter-clockwise, so the outward side faces
# south toward Plzeňská. The OSM main entrance node 4739515581
# (entrance=main, door=sliding, wheelchair=yes) projects to (-93.95, 14.54),
# on the shared corner of the two edges.
WEST = ((-98.34, 14.395), (-93.924, 14.586))     # 4.42 m
EAST = ((-93.924, 14.586), (-88.547, 15.544))    # 5.46 m
SIDES = ('west', 'east')
DOOR_NODE = (-93.95, 14.54)

SPEC = {
    'faces': {'west': WEST, 'east': EAST},
    # Estimates, read from photograph proportions (no dimension is stated
    # anywhere) or chosen to fit the generator's 15 m envelope.
    'recess': 1.60,        # vestibule glazing behind the mapped line
    'head': 3.40,          # vestibule glazing head above the local pavement
    'fascia_top': 5.00,    # dark band over the entrance, above the building base
    'transom': 2.50,       # horizontal bars in the glass bay
    'mullion': 1.50,       # vertical module of the glass bay
    'mullion_width': .08,
    'mullion_out': .12,    # mullion caps stand proud of the mapped line
    'wall_out': .03,       # glass plane just outside the mapped line
    'canopy_drop': 1.60,   # sloping glass starts this far below the street-wall top
    'canopy_depth': 2.40,  # and leans out this far over the pavement
    'canopy_rise': .45,    # to this height above the street-wall top
    'leaf': 1.10,          # each sliding leaf, one either side of the mapped node
    'threshold': .03,      # vestibule floor above the pavement
    # Colours: approximate, read by eye from photographs of unknown white
    # balance. Glass tints multiply the existing office and shop tiles.
    'dark': '34383a',
    'metal': 'a7adb0',
    'soffit': '3d4244',
    'office_tile': 3,      # office atlas tile seen through the upper glass
    'shop_tile': 22,       # unbranded shop interior behind the vestibule glass
}
MATCH = .05


def _near(a, b):
    return math.dist(a, b) <= MATCH


def _half_turn(spec):
    """tan(turn/2) at the shared corner: the offset per metre of depth that
    makes the two faces meet on the corner's bisector."""
    (a, b), (_, c) = spec['edges']['west'], spec['edges']['east']
    ux, uz = b[0]-a[0], b[1]-a[1]
    vx, vz = c[0]-b[0], c[1]-b[1]
    turn = math.atan2(ux*vz - uz*vx, ux*vx + uz*vz)
    return math.tan(turn/2)


def frontage(ring):
    """Locate the two consecutive entrance edges on the CCW building outline."""
    a, b = SPEC['faces']['west']
    c, d = SPEC['faces']['east']
    if not _near(b, c):
        raise ValueError('The Nový Smíchov edge anchors must share a corner')
    for i, point in enumerate(ring):
        j, k = (i + 1) % len(ring), (i + 2) % len(ring)
        if all(_near(p, q) for p, q in zip((point, ring[j], ring[k]), (a, b, d))):
            return i, {'west': (point, ring[j]), 'east': (ring[j], ring[k])}
    raise ValueError('Nový Smíchov outline changed; recheck anchors')


def fit(building, key):
    """Return the spec for the mall, None for every other building. No random draw."""
    if key != KEY:
        return None
    from NovySmichov.contact import pavement_height

    _, found = frontage(list(building.shape.exterior.coords)[:-1])
    top = building.eaves
    if building.rise or top - building.base < SPEC['fascia_top'] + SPEC['canopy_drop'] + SPEC['transom']:
        raise ValueError('Nový Smíchov no longer has a flat roof over a 15 m wall')
    # Use the installed street surface at the mapped door. It extends all
    # the way into the recess, so an additional floor would fight the paving.
    ground, = pavement_height([DOOR_NODE])
    spec = {'edges': found, 'base': building.base, 'bottom': building.bottom, 'top': top,
            'ground': ground}
    spec['k'] = _half_turn(spec)
    if not 0 < spec['k'] < .2:
        raise ValueError('The two entrance faces must meet at a shallow outward corner')
    return spec


def owns(spec, face):
    """True for the two walls this module draws."""
    a = (face.x, face.z)
    b = (face.x + face.tx*face.length, face.z + face.tz*face.length)
    return any(_near(a, p) and _near(b, q) for p, q in spec['edges'].values())


def scratch(face):
    """The same wall bound to throwaway batches, for the generic pass."""
    return type(face)((face.x, face.z),
                      (face.x + face.tx*face.length, face.z + face.tz*face.length),
                      defaultdict(face.lime.__class__))


def span(spec, side, depth):
    """(u0, u1) of a layer at this depth, meeting the other face on the bisector."""
    a, b = spec['edges'][side]
    w = math.dist(a, b)
    k = spec['k']
    return (-depth*k, w) if side == 'east' else (0, w + depth*k)


def xy(edge, u, depth):
    """Match Wall.xz in the offset entrance and collision plans."""
    (x, z), (end_x, end_z) = edge
    length = math.dist(*edge)
    tx, tz = (end_x - x) / length, (end_z - z) / length
    return x + u * tx + depth * tz, z + u * tz - depth * tx


def vestibule_run(edges):
    """From frontage to rear glazing and back, joined at the corner bisector."""
    spec = {'edges': edges}
    spec['k'] = _half_turn(spec)
    west, east = (edges[side] for side in SIDES)
    depth = -SPEC['recess']
    w0, w1 = span(spec, 'west', depth)
    _, e1 = span(spec, 'east', depth)
    return [west[0], xy(west, w0, depth), xy(west, w1, depth), xy(east, e1, depth), east[1]]


def contact_outline(ring):
    """Replace the two original frontage edges with the visible jambs and doors."""
    i, edges = frontage(ring)
    # The ring can start anywhere; rotate it only if the entrance crosses
    # its storage seam so the rest of the existing collision rows keep order.
    if i + 2 >= len(ring):
        ring = ring[i:] + ring[:i]
        i = 0
    return [*ring[:i], *vestibule_run(edges), *ring[i + 3:]]


def bars(length):
    n = max(1, round(length / SPEC['mullion']))
    return [length*i/n for i in range(n+1)]


def rows(spec):
    """(low, high) of the glass rows above the base, up to the sloping top."""
    S = SPEC
    stop = spec['top'] - spec['base'] - S['canopy_drop']
    edges = [S['fascia_top']]
    while edges[-1] + S['transom'] < stop - .5:
        edges.append(edges[-1] + S['transom'])
    edges.append(stop)
    return list(zip(edges, edges[1:]))


def door(spec, side):
    """(u0, u1) of the sliding leaf on this face, at the vestibule plane."""
    u0, u1 = span(spec, side, -SPEC['recess'])
    return (u1 - SPEC['leaf'], u1) if side == 'west' else (u0, u0 + SPEC['leaf'])


def layout(spec):
    """Pure data: (side, kind, u0, u1, low, high, d0, d1), heights above base.

    Depth d points out of the wall (negative = inside the mapped line).
    Used by build(), the tests and the anchors.
    """
    S = SPEC
    top = spec['top'] - spec['base']
    g = spec['ground'] - spec['base']
    out = []
    for side in SIDES:
        a, b = spec['edges'][side]
        w = math.dist(a, b)
        g0, g1 = span(spec, side, S['wall_out'])
        for low, high in rows(spec):
            out.append((side, 'vision', g0, g1, low, high, S['wall_out'], S['wall_out']))
            out.append((side, 'transom', *span(spec, side, S['mullion_out']), high - .04, high + .04,
                        S['wall_out'], S['mullion_out']))
        for u in bars(w):
            if (side == 'west' and u >= w - 1e-6) or (side == 'east' and u <= 1e-6):
                continue  # the shared corner bar belongs to `corner`
            u0, u1 = max(0, u - S['mullion_width']/2), min(w, u + S['mullion_width']/2)
            out.append((side, 'mullion', u0, u1, S['fascia_top'], top - S['canopy_drop'],
                        S['wall_out'], S['mullion_out']))
        if side == 'west':
            out.append((side, 'corner', w - S['mullion_width'], w + S['mullion_out']*spec['k'],
                        S['fascia_top'], top - S['canopy_drop'], S['wall_out'], S['mullion_out']))
        out.append((side, 'fascia', *span(spec, side, S['wall_out'] + .05), g + S['head'],
                    S['fascia_top'], 0, S['wall_out'] + .05))
        out.append((side, 'canopy', *span(spec, side, S['canopy_depth']), top - S['canopy_drop'],
                    top + S['canopy_rise'], S['wall_out'], S['canopy_depth']))
        out.append((side, 'backing', *span(spec, side, 0), top - S['canopy_drop'],
                    top + S['canopy_rise'], 0, 0))
        r0, r1 = span(spec, side, -S['recess'])
        out.append((side, 'vestibule', r0, r1, g + S['threshold'], g + S['head'], -S['recess'], -S['recess']))
        out.append((side, 'leaf', *door(spec, side), g + S['threshold'], g + S['head'] - .35,
                    -S['recess'] + .06, -S['recess'] + .06))
        out.append((side, 'soffit', r0, g1, g + S['head'], g + S['head'], -S['recess'], 0))
    return out


def _quad(batch, points, color, want, uv=None):
    """Add a quad so its winding normal points along `want` (x, y, z)."""
    a, b, c = points[0], points[1], points[2]
    n = [(b[1]-a[1])*(c[2]-a[2]) - (b[2]-a[2])*(c[1]-a[1]),
         (b[2]-a[2])*(c[0]-a[0]) - (b[0]-a[0])*(c[2]-a[2]),
         (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])]
    if sum(p*q for p, q in zip(n, want)) < 0:
        points = points[::-1]
    if uv is None:
        batch.face(points, color)
    else:
        batch.face(points, color, uv)


def build(building, art):
    """Draw both walls of the entrance bay. Returns the triangle count added."""
    spec = building.entrance
    S = SPEC
    base = spec['base']
    before = sum(len(b.indices) for b in building.batches.values())
    pane = building.batches[art.PANE]
    for side in SIDES:
        a, b = spec['edges'][side]
        face = art.Wall(a, b, building.batches)
        w = face.length
        for _, kind, u0, u1, low, high, d0, d1 in [e for e in layout(spec) if e[0] == side]:
            y0, y1 = base + low, base + high
            if kind == 'vision':
                ms = bars(w)
                ms[0], ms[-1] = u0, u1
                for i, (m0, m1) in enumerate(zip(ms, ms[1:])):
                    tile = (S['office_tile'] + i + (2 if side == 'east' else 0)) % 4 + 1
                    face.panel(m0, m1, y0, y1, d1, (188, 192, 197), ('office', tile))
            elif kind in ('transom', 'mullion', 'corner'):
                face.ledge(u0, u1, y0, y1, d1, S['metal'], inset=d0)
            elif kind == 'fascia':
                face.ledge(u0, u1, y0, y1, d1, S['dark'], inset=d0)
            elif kind == 'backing':
                face.panel(u0, u1, y0, y1, d0, S['dark'])
            elif kind == 'canopy':
                _canopy(face, side, spec, u0, u1, y0, y1, d0, d1, art, pane)
            elif kind == 'vestibule':
                lo, hi = y0, y1
                face.panel(u0, u1, spec['bottom'], lo, d0, S['dark'])
                ms = [u0, *[m for m in bars(w) if u0 + .3 < m < u1 - .3], u1]
                for i, (m0, m1) in enumerate(zip(ms, ms[1:])):
                    face.panel(m0, m1, lo, hi, d0, (226, 224, 217), ('shop', S['shop_tile'] + i % 3))
                for m in ms[1:-1]:
                    face.ledge(m - .03, m + .03, lo, hi, d0 + .06, S['dark'], inset=d0)
                face.ledge(u0, u1, hi - .06, hi, d0 + .06, S['dark'], inset=d0)
                # Jamb across the recess at the outer end of the bay.
                end = 0 if side == 'west' else w
                jamb = (face.at(end, spec['bottom'], d0), face.at(end, hi, d0),
                        face.at(end, hi, 0), face.at(end, spec['bottom'], 0))
                inward = (face.tx, 0, face.tz) if side == 'west' else (-face.tx, 0, -face.tz)
                _quad(face.lime, jamb, S['dark'], inward)
            elif kind == 'leaf':
                lo, hi = y0, y1
                # A slid-open leaf: frame, rail and a tall pull, in front of the glazing.
                for x0, x1 in ((u0, u0 + .05), (u1 - .05, u1)):
                    face.ledge(x0, x1, lo, hi, d0 + .05, S['metal'], inset=d0)
                face.ledge(u0, u1, lo, lo + .1, d0 + .05, S['metal'], inset=d0)
                face.ledge(u0, u1, hi, hi + .14, d0 + .1, S['metal'], inset=d0)
                mid = u0 + .12 if side == 'west' else u1 - .12
                face.ledge(mid - .015, mid + .015, lo + .8, lo + 1.9, d0 + .1, S['metal'], inset=d0 + .05)
            elif kind == 'soffit':
                y = y0
                pts = _plate(face, spec, side, y, d0, d1)
                _quad(face.lime, pts, S['soffit'], (0, -1, 0))
    count = sum(len(b.indices) for b in building.batches.values()) - before
    building.city.stats['novy smichov entrance triangles'] += count
    return count


def _plate(face, spec, side, y, d0, d1):
    """Corners of a horizontal plate between two depths: square at the outer
    end of the bay, on the bisector at the shared corner."""
    a0, a1 = span(spec, side, d0)
    b0, b1 = span(spec, side, d1)
    return (face.at(a0, y, d0), face.at(b0, y, d1), face.at(b1, y, d1), face.at(a1, y, d0))


def _canopy(face, side, spec, u0, u1, y0, y1, d0, d1, art, pane):
    """Sloping glass from the wall up and out, double-sided, with ribs and cheeks."""
    S = SPEC
    w = face.length
    lo = span(spec, side, d0)
    hi = span(spec, side, d1)
    pts = (face.at(lo[0], y0, d0), face.at(hi[0], y1, d1), face.at(hi[1], y1, d1), face.at(lo[1], y0, d0))
    # Normal of the sloping plane, facing up and out.
    run, rise = d1 - d0, y1 - y0
    up = (face.tz*-rise, run, -face.tx*-rise)
    # Both sides of the sloping roof reflect the sky. Use the clear glass
    # in a glazed door tile, away from its frame and handle. The ribs are
    # already geometry, and there is no office behind the canopy.
    uv = art.tile_region('door', 8, 25, 90, 214, 212)
    _quad(pane, pts, (205, 212, 214), up, uv)
    under = tuple((p[0], p[1] - .02, p[2]) for p in pts)
    _quad(pane, under, (176, 184, 188), tuple(-c for c in up), uv)
    # Ribs over the bars, a front rail and the cheek at the outer end of the bay.
    lime = face.lime
    for u in bars(w):
        if (side == 'west' and u >= w - 1e-6) or (side == 'east' and u <= 1e-6):
            continue
        r0, r1 = u - .04, u + .04
        top = (face.at(r0, y0 + .03, d0), face.at(r0, y1 + .03, d1), face.at(r1, y1 + .03, d1), face.at(r1, y0 + .03, d0))
        _quad(lime, top, S['metal'], up)
        bot = tuple((p[0], p[1] - .09, p[2]) for p in top)
        _quad(lime, bot, S['metal'], tuple(-c for c in up))
    face.ledge(hi[0], hi[1], y1 - .1, y1 + .06, d1 + .06, S['metal'], inset=d1 - .04)
    if side == 'west':
        x = lo[0]
        tri = (face.at(x, y0, d0), face.at(x, y1, d0), face.at(x, y1, d1))
        cheek_out = (-face.tx, 0, -face.tz)
    else:
        x = lo[1]
        tri = (face.at(x, y0, d0), face.at(x, y1, d0), face.at(x, y1, d1))
        cheek_out = (face.tx, 0, face.tz)
    _tri(lime, tri, S['dark'], cheek_out)
    _tri(lime, tri, S['dark'], tuple(-c for c in cheek_out))


def _tri(batch, points, color, want):
    a, b, c = points
    n = [(b[1]-a[1])*(c[2]-a[2]) - (b[2]-a[2])*(c[1]-a[1]),
         (b[2]-a[2])*(c[0]-a[0]) - (b[0]-a[0])*(c[2]-a[2]),
         (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])]
    if sum(p*q for p, q in zip(n, want)) < 0:
        points = points[::-1]
    batch.face(points, color)


def anchors(spec):
    """Game-coordinate anchors for placement checks and dressing."""
    S = SPEC
    out = {}
    for side in SIDES:
        (ax, az), (bx, bz) = spec['edges'][side]
        w = math.dist((ax, az), (bx, bz))
        tx, tz = (bx-ax)/w, (bz-az)/w
        nx, nz = tz, -tx
        d0, d1 = door(spec, side)
        mid = (d0 + d1)/2
        out[side] = {
            'start': (round(ax, 3), round(spec['base'], 3), round(az, 3)),
            'end': (round(bx, 3), round(spec['base'], 3), round(bz, 3)),
            'outward': (round(nx, 4), 0.0, round(nz, 4)),
            'length_m': round(w, 3),
            'leaf_centre': (round(ax + mid*tx - S['recess']*nx, 3), round(az + mid*tz - S['recess']*nz, 3)),
            'fascia_top_y': round(spec['base'] + S['fascia_top'], 3),
            'canopy_edge_y': round(spec['top'] + S['canopy_rise'], 3),
            'canopy_reach_m': S['canopy_depth'],
        }
    return out
