"""Fitted shell for the Plzeňská / Radlická corner block (tasks 203–205).

The previous Smíchov house generator drew OpenStreetMap way
30635554 as a 23 m period townhouse with a 3.75 m tiled roof. OSM maps it as a
7-level commercial building begun in 2003, and the IPR Praha *Budovy 3D* model
measures three flat roof levels over this outline (roof-levels.json, written by
measure.py). No dated view of its street fronts was found, so the elevations
here are an original, neutral design. See README.md for what is measured,
mapped or estimated.

Dispatch, mirroring CornerStudy/palace.py (no random draw is added or removed):

1. End of `Building.__init__`:  ``self.radlicka = corner.fit(self, record['id'])``
2. In `Building.regular_walls()`:
   ``if self.radlicka and corner.owns(self.radlicka, face): continue``
3. End of `Building.bake()`:    ``if self.radlicka: corner.build(self, sys.modules[__name__])``

`fit()` lowers the generator's flat roof to the lowest measured level, so the
generic walls that stay (the court and party walls) end there. `build()` draws
the street walls, the raised main block and the corner tower, and tops up
every outline wall that rises above the lowest level. Materials are the
generator's own `FacadeLime` and `FacadeBays` batches and atlas tiles.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from RadlickaShop import shop

HERE = Path(__file__).resolve().parent

# Game id = 2**45 + OSM way 30635554 (building=commercial, building:levels=7,
# start_date=2003-01-21, ref:ruian:building=25226304; way v6, 2017-08-17).
KEY = '35184402724386'
NEIGHBOUR = '35184402724387'   # Palác Anděl, CornerStudy/palace.py

# Measured: outline vertices in game metres from Smichov/data/buildings.json.
# Each street run follows the counter-clockwise ring, so outward is to its right.
STREET = {
    # Plzeňská, north side: 51.4 m in three edges, east to west.
    'plzenska': ((-140.201, -26.010), (-146.338, -26.580), (-146.146, -27.730), (-189.928, -32.516)),
    # The rounded corner, three edges.
    'corner': ((-189.928, -32.516), (-192.430, -34.430), (-193.197, -35.386), (-193.966, -38.256)),
    # Radlická, west side, north to south.
    'radlicka': ((-193.966, -38.256), (-188.973, -70.433), (-190.702, -70.622), (-189.936, -75.030),
                 (-188.398, -74.835), (-187.823, -78.664)),
}
MATCH = .05
FILL = 2.5   # metres; uncovered outline strips join the roof piece within this reach

SPEC = {
    # Estimates. Seven mapped levels inside the measured main level of 25.17 m.
    'shop': 4.40,          # ground floor including the slab, below the first spandrel
    'storey': 3.35,        # six upper storeys: 4.40 + 6 x 3.35 = 24.50 m
    'spandrel': 1.00,      # solid band at each slab
    'parapet_min': .30,    # a row is drawn only if it ends this far below the roof level
    'coping': .30,         # metal coping above each roof level
    'mullion': 1.50,       # glazing module of the ribbon windows
    'mullion_width': .06,
    'glass_in': .10,       # ribbon glass behind the cladding face
    'band_out': .04,       # cladding bands proud of the mapped line
    'pier': 5.40,          # target spacing of the ground-floor piers
    'pier_width': .55,
    'recess': .45,         # shopfront glazing behind the piers
    'fascia': (3.70, 4.40),
    # Colours: original choices, not read from any photograph.
    'cladding': 'c9c9c3',
    'cladding_low': 'b6b6b0',
    'metal': '8e9497',
    'dark': '34393b',
    'soffit': '4a4f51',
    'roof': '6f7472',
}


def _near(a, b):
    return math.dist(a, b) <= MATCH


def areal(geometry):
    """Only the polygon parts of a shapely result, as one (Multi)Polygon."""
    from shapely import MultiPolygon, get_parts
    parts = [p for p in get_parts(geometry) if p.geom_type == 'Polygon' and p.area > .05]
    deeper = [q for p in get_parts(geometry) if p.geom_type in ('MultiPolygon', 'GeometryCollection')
              for q in get_parts(areal(p)).tolist()]
    parts += deeper
    return parts[0] if len(parts) == 1 else MultiPolygon(parts)


def levels(path=None):
    """[(level_m, [polygon ring in game metres])] from roof-levels.json, lowest first."""
    data = json.loads((path or HERE / 'roof-levels.json').read_text(encoding='utf-8'))
    return [(lv['level_m'], lv['polygons']) for lv in data['levels']]


def street_edges():
    out = []
    for name, pts in STREET.items():
        out += [(name, a, b) for a, b in zip(pts, pts[1:])]
    return out


def fit(building, key):
    """Flat roof at the lowest measured level. Returns the spec or None. No random draw."""
    if key != KEY:
        return None
    from shapely import Polygon, make_valid, orient_polygons, union_all
    if building.parts:
        raise ValueError('The corner block expects no mapped building:part')
    ring = list(building.shape.exterior.coords)[:-1]
    n = len(ring)
    found = []
    for name, p, q in street_edges():
        hit = [(ring[i], ring[(i+1) % n]) for i in range(n) if _near(ring[i], p) and _near(ring[(i+1) % n], q)]
        if len(hit) != 1:
            raise ValueError(f'Corner outline changed at {name} {p}->{q}; recheck STREET')
        found.append((name, *hit[0]))
    lv = levels()
    low = lv[0][0]
    pieces = [(level, areal(union_all([make_valid(Polygon(r)).buffer(.02, join_style='mitre') for r in rings])
                     .intersection(building.shape))) for level, rings in lv]
    # The model roof leaves a strip up to about 2 m wide uncovered along the
    # street walls (outline vs model offset, see README). Give the strip to
    # the nearest roof piece instead of dropping it to the lowest level.
    bare = building.shape.difference(union_all([p for _, p in pieces]))
    shapes = []
    for level, piece in pieces[1:]:
        grown = piece.union(piece.buffer(FILL).intersection(bare))
        shapes.append((level, orient_polygons(areal(grown.simplify(.05)))))
    # Generic walls left to the generator (court, party walls) end at the lowest level.
    building.rise = 0
    building.top = building.eaves = building.base + low
    building.height = low
    building.pitch = (building.eaves - building.base) / building.stories
    building.entry_pitch = building.portal_pitch = building.pitch
    return {'edges': found, 'low': low, 'raised': shapes, 'base': building.base, 'bottom': building.bottom}


def owns(spec, face):
    a = (face.x, face.z)
    b = (face.x + face.tx*face.length, face.z + face.tz*face.length)
    return any(_near(a, p) and _near(b, q) for _, p, q in spec['edges'])


def level_at(spec, x, z):
    """Measured roof level above base at a plan point (the lowest level elsewhere)."""
    from shapely import Point
    point = Point(x, z)
    best = spec['low']
    for level, shape in spec['raised']:
        if shape.buffer(.05).contains(point):
            best = max(best, level)
    return best


def runs(spec, face, step=.25, inset=.35):
    """[(u0, u1, level)] along one wall: constant roof level sampled just inside it."""
    n = max(1, round(face.length / step))
    marks = []
    for i in range(n):
        u = (i + .5) * face.length / n
        marks.append(level_at(spec, *face.xz(u, -inset)))
    out = []
    for i, level in enumerate(marks):
        u0, u1 = i*face.length/n, (i+1)*face.length/n
        if out and out[-1][2] == level:
            out[-1] = (out[-1][0], u1, level)
        else:
            out.append((u0, u1, level))
    return out


def rows(top):
    """(low, high) of the upper storeys that fit under a roof level, above base."""
    S = SPEC
    out = []
    k = 0
    # Keep the window sills level across the setbacks. The top ribbon
    # under the 21.27 m roof fits with a 180 mm shorter pane.
    ceiling = top - S['parapet_min']
    while S['shop'] + k*S['storey'] + 3.0 <= ceiling + 1e-9:
        out.append((S['shop'] + k*S['storey'], min(S['shop'] + (k+1)*S['storey'], ceiling)))
        k += 1
    return out


def glass(key, pane):
    """Deterministic office tile and a neutral seed per pane, no random stream."""
    h = (key * 2654435761 + pane * 40503) & 0xffffffff
    value = 182 + (h >> 8) % 18
    return (value, value, value + 6), ('office', 2 + (h >> 4) % 3)


def mullions(u0, u1):
    n = max(1, round((u1 - u0) / SPEC['mullion']))
    return [u0 + (u1 - u0)*i/n for i in range(n+1)]


def ribbon(face, u0, u1, y0, y1, key, art):
    """One storey: cladding band over the slab, then a recessed ribbon window."""
    S = SPEC
    band = y0 + S['spandrel']
    face.ledge(u0, u1, y0, band, S['band_out'], S['cladding'], inset=-S['glass_in'])
    ms = mullions(u0, u1)
    for i, (m0, m1) in enumerate(zip(ms, ms[1:])):
        face.panel(m0, m1, band, y1, -S['glass_in'], *glass(key, i))
    for m in ms[1:-1]:
        face.ledge(m - S['mullion_width']/2, m + S['mullion_width']/2, band, y1, 0, S['metal'],
                   inset=-S['glass_in'])


def storefront(face, left, right, ground, bottom, head, display, entry, display_roofs):
    """Inset display bay or street entrance. All fittings stay behind the wall."""
    width = right - left
    z = -SPEC['recess']
    dark = SPEC['dark']
    # On the short facets of the rounded corner there is room for glass only.
    if width < 1.10:
        entry = False
    sill = ground + (.045 if entry else .24)
    transom = min(head - .25, ground + 2.58)
    face.panel(left, right, bottom, sill, z, '494948')
    if entry or not shop.build(face, left, right, sill, transom, z):
        face.panel(left, right, sill, transom, z, 'e2e0d9', ('shop', display))
    else:
        display_roofs.append(shop.roof(face, left, right, transom, z))
    # Keep the clerestory panes at the scale of the upper ribbons. A single
    # office tile across a broad span would stretch both the glass and light.
    rails = mullions(left, right)
    for a, b in zip(rails, rails[1:]):
        face.panel(a, b, transom, head, z, '526067', ('office', 1))
    for u in rails[1:-1]:
        face.ledge(u-.019, u+.019, transom+.035, head-.022, z+.038, dark, inset=z)
    face.ledge(left, right, head - .022, head, .0, SPEC['soffit'], inset=z)
    face.ledge(left, right, transom - .026, transom + .035, z+.055, dark, inset=z)
    face.ledge(left, right, sill - .045, sill+.012, z+.07, '929083', inset=z)
    # A thin polished cap catches the sun at the top of the otherwise dark rail.
    face.panel(left, right, transom+.018, transom+.03, z+.058, 'a9afad')
    mid = (left + right) / 2
    for u in (left + .03, right - .03):
        face.ledge(u-.025, u+.025, sill+.012, head-.022, z+.052, dark, inset=z)
    if entry:
        # Pair of 920 mm leaves, a kickplate and two offset rails with stand-offs.
        for u in (mid-.92, mid, mid+.92):
            face.ledge(u-.025, u+.025, sill+.012, transom-.026, z+.049, dark, inset=z)
        for direction in (-1, 1):
            u = mid + direction*.108
            l, r = sorted((mid+.03*direction, mid+.89*direction))
            face.ledge(l, r, sill+.012, sill+.135, z+.028, '969994', inset=z)
            face.panel(l, r, ground+1.44, ground+1.47, z+.004, 'c6c8c1')
            # Rear faces of the pull are visible from across the doorway.
            face.ledge(u-.017, u+.017, ground+.79, ground+1.41, z+.125,
                       'c9c0a9', inset=z+.089, back=True)
            for y in (ground+.85, ground+1.35):
                face.ledge(u-.014, u+.014, y-.014, y+.014, z+.089,
                           '888375', inset=z)
    elif width >= 2.8:
        for u in (left+width*.33, right-width*.33):
            face.ledge(u-.019, u+.019, sill+.012, transom-.026, z+.034,
                       '565855', inset=z)
    return int(entry)


def street_wall(face, spec, art, index):
    """Shop floor, ribbon storeys and coping on one street edge. Returns nothing."""
    S = SPEC
    spec.setdefault('entries', 0)
    base, bottom = spec['base'], spec['bottom']
    c0, c1 = spec['clear'].get(index, (0, 0))
    for r, (u0, u1, level) in enumerate(runs(spec, face)):
        # Keep every depth from -1.0 to +0.15 m out of a neighbouring footprint.
        u0, u1 = max(u0, c0), min(u1, face.length - c1)
        if u1 - u0 < .05:
            continue
        key = 97*index + r
        top = base + level
        # Ground floor: piers, recessed glazing, dark fascia. No sign, no tenant.
        f0, f1 = S['fascia']
        face.ledge(u0, u1, base + f0, base + f1, .08, S['dark'], inset=-S['recess'])
        width = u1 - u0
        bays = max(1, round(width / S['pier']))
        edges = [u0 + width*i/bays for i in range(bays+1)]
        for b, (e0, e1) in enumerate(zip(edges, edges[1:])):
            p0 = e0 + (S['pier_width']/2 if b else 0)
            p1 = e1 - (S['pier_width']/2 if b < bays-1 else 0)
            mid = (e0 + e1) / 2
            ground = float(art.elevation(*face.xz(mid, -S['recess'])))
            if p1 - p0 > .3:
                entry = p1 - p0 > 2.32 and (b + index) % 3 == 1
                spec['entries'] += storefront(face, p0, p1, ground, bottom, base + f0,
                                              (key*7 + b) % 32, entry, spec['display_roofs'])
        for e in edges:
            a0, a1 = max(u0, e - S['pier_width']/2), min(u1, e + S['pier_width']/2)
            if a1 - a0 > .05:
                face.ledge(a0, a1, bottom, base + f0, .02, S['dark'], inset=-S['recess'])
        # Upper storeys and the parapet to the measured roof level.
        last = S['shop']
        for y0, y1 in rows(level):
            ribbon(face, u0, u1, base + y0, base + y1, key, art)
            last = y1
        face.ledge(u0, u1, base + last, top, S['band_out'], S['cladding'], inset=-S['glass_in'])
        face.ledge(u0, u1, top, top + S['coping'], S['band_out'] + .03, S['metal'], inset=-.25)


def top_up(face, spec, art, index, party):
    """Outline walls the generator keeps: close them from the low roof to each raised level."""
    S = SPEC
    base, low = spec['base'], spec['low']
    for r, (u0, u1, level) in enumerate(runs(spec, face)):
        if level <= low + 1e-6:
            continue
        y0, top = base + low, base + level
        if party:
            face.panel(u0, u1, y0, top, 0, S['cladding_low'], bottom=S['cladding_low'])
        else:
            first = [row for row in rows(level) if row[0] >= low - 1e-6]
            last = low
            face.panel(u0, u1, y0, base + (first[0][0] if first else level), 0, S['cladding'])
            for a, b in first:
                ribbon(face, u0, u1, base + a, base + b, 53*index + r, art)
                last = b
            face.panel(u0, u1, base + max(last, first[0][0] if first else level), top, 0, S['cladding'])
        # Flush with the outline: these walls can meet a neighbour's footprint.
        face.ledge(u0, u1, top, top + S['coping'], 0, S['metal'], inset=-.25)


def step_walls(spec, art, batches, start=1000):
    """Walls where a raised level steps down inside the outline, then its flat roof."""
    S = SPEC
    base = spec['base']
    boundary = spec['outline'].exterior
    count = 0
    for index, (level, shape) in enumerate(spec['raised']):
        for part in getattr(shape, 'geoms', [shape]):
            for k, (a, b) in enumerate(art.edges(part)):
                face = art.Wall(a, b, batches)
                if face.length < .05:
                    continue
                mid = art.Point(*face.xz(face.length/2))
                if boundary.distance(mid) < .3:
                    continue          # on the outline: street_wall or top_up draws it
                below = level_at(spec, *face.xz(face.length/2, .4))
                if below >= level - 1e-6:
                    continue
                y0, top = base + below, base + level
                first = [row for row in rows(level) if row[0] >= below - 1e-6]
                last = below
                face.panel(0, face.length, y0, base + (first[0][0] if first else level), 0, S['cladding'])
                for a0, b0 in first:
                    ribbon(face, 0, face.length, base + a0, base + b0, start + 31*index + k, art)
                    last = b0
                face.panel(0, face.length, base + max(last, first[0][0] if first else level), top, 0,
                           S['cladding'])
                face.ledge(0, face.length, top, top + S['coping'], .03, S['metal'], inset=-.25)
                count += 1
            art.roof(batches, part, base + level, 0, 'flat', S['metal'], S['roof'], False)
    return count


def build(building, art):
    """Draw the street walls, top-ups, steps and raised roofs. Returns triangles added."""
    spec = building.radlicka
    spec['outline'] = building.shape
    spec['display_roofs'] = []
    batches = building.batches
    before = sum(len(b.indices) for b in batches.values())
    others = [shape for record, shape in building.city.parcels
              if shape is not building.shape and shape.distance(building.shape) < 1]
    spec['clear'] = {}
    for index, (a, b) in enumerate(art.edges(building.shape)):
        face = art.Wall(a, b, batches)
        if owns(spec, face):
            # CornerStudy/palace.py's party-wall margins, imported by the generator.
            spec['clear'][index] = art.palace._clearance(building, a, b)
            street_wall(face, spec, art, index)
        else:
            mid = art.Point(*face.xz(face.length/2))
            party = any(o.distance(mid) < .5 for o in others)
            top_up(face, spec, art, index, party)
    step_walls(spec, art, batches)
    added = sum(len(b.indices) for b in batches.values()) - before
    building.city.stats['radlicka triangles'] += added
    return added


def anchors(spec):
    """Game-coordinate anchors for dispatch and dressing checks."""
    S = SPEC
    out = {'base_y': round(spec['base'], 3), 'low_roof_y': round(spec['base'] + spec['low'], 3),
           'raised': [{'level_y': round(spec['base'] + lv, 3), 'area_m2': round(sh.area, 1)}
                      for lv, sh in spec['raised']],
           'fascia_top_y': round(spec['base'] + S['fascia'][1], 3), 'streets': {}}
    for name, p, q in spec['edges']:
        w = math.dist(p, q)
        tx, tz = (q[0]-p[0])/w, (q[1]-p[1])/w
        out['streets'].setdefault(name, []).append({
            'start': [round(p[0], 3), round(p[1], 3)], 'end': [round(q[0], 3), round(q[1], 3)],
            'outward': [round(tz, 4), round(-tx, 4)], 'length_m': round(w, 3)})
    return out
