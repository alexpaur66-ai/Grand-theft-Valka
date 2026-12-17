"""Street shell for the Smíchov synagogue on Plzeňská (tasks 179–181).

The synagogue in the Smíchov house generator (`unity/Tools/Smichov/buildings.py`).
The previous bake drew OSM way 8111177 as an 8 m "villa" under the ARCADE art
direction (a camera shop, café and florist with display cases on the
Plzeňská wall) and stacks the three mapped building:part ways on it as flat
boxes of 18, 20 and 23 m. README.md has the evidence for each number below.

What this module draws instead, without random draws:

* the low wings at the mapped 8 m (OSM `height=8`);
* the hall (OSM part 462553991) to its measured eave, with a gabled roof
  whose ridge runs along Plzeňská, and a stepped (sawtooth) parapet along
  the street wall;
* the west block (parts 462553992/462553993) to its measured eave with a
  pyramidal roof on the mapped 23 m part, flat elsewhere;
* plain grey render with tall narrow round-arched windows on the street
  wall, no shop windows, display cases, signs or awnings;
* one plain portal at the generator's own seeded door bay, so entrances
  keep their position.

Integration (same three hooks as palace.py):

1. End of `Building.__init__`: ``self.landmark = synagogue.fit(self, record['id'])``
2. In `Building.regular_walls()`: skip ``face`` when
   ``self.landmark and synagogue.owns(self.landmark, face)`` (every outline wall).
3. End of `Building.bake()`: ``if self.landmark: synagogue.build(self, sys.modules[__name__])``

`fit()` lowers the generator's own flat roof to the 8 m wings, clears
`building.parts` so `upper_storeys()` draws nothing, and turns off the
ARCADE flag. Footprint, ground pad and every collision row stay unchanged.
"""
from __future__ import annotations

import math

# Game id = 2**45 + OSM way 8111177 (building=synagogue, height=8,
# ref:ruian:building=21913684; way v13, 2026-03-01).
KEY = '35184380200009'
PARTS = {18.0: 'hall', 20.0: 'block', 23.0: 'lantern'}   # OSM ways 462553991/2/3

# Measured: the Plzeňská wall in game metres (+X east, +Z north), from
# Smichov/data/buildings.json. Runs east -> west, outward side north.
FRONT = ((-40.352, -16.243), (-67.042, -19.115))   # 26.84 m
MATCH = .05

SPEC = {
    # Heights above the generator base (median ground on the outline).
    # wings: OSM height=8. Others: IPR Budovy 3D (model 2009-08) against
    # DMR 5G lidar ground, see README.md "Heights".
    'wings': 8.0,           # mapped (OSM); IPR lowest roof edge on the outline 8.27
    'hall_eave': 10.0,      # measured (IPR, lowest roof point over part 462553991: 9.99)
    'hall_ridge': 13.57,    # measured (IPR, highest roof point over the same part)
    'block_eave': 14.16,    # measured (IPR, lowest edge of the pyramid faces)
    'block_top': 16.88,     # measured (IPR, highest roof point over 462553992)
    # Estimates, not measured. Proportions only; see README.md.
    'render': 'a4a6a2',     # "plain grey render" (photographs 2015), read by eye
    'trim': '8c8f8b',
    'plinth': '6f716d',
    'roof': '7a6a5c',       # OSM roof:colour=copper; the exact tone is not known
    'tooth': 1.10,          # sawtooth parapet: tooth pitch along the wall
    'tooth_height': .55,
    'parapet_depth': .30,
    'window_width': 1.05,
    'window_sill': 3.10,
    'hall_windows': 5,
    'block_windows': 2,
    'window_head_gap': .90, # wall left between the arch crown and the eave
    'reveal': .14,          # how far the glass sits behind the render
    'surround': .12,        # width of the raised render band around each arch
    'surround_out': .05,
    'portal_width': 1.60,
    'portal_height': 3.10,
    'portal_trim': .18,
    'over_portal': .80,     # wall between the portal head and a window above it
    'plinth_height': .45,
    'plinth_out': .04,
}
OUTERMOST = max(SPEC['surround_out'], SPEC['plinth_out'], .06)


def _near(a, b):
    return math.dist(a, b) <= MATCH


def _ring(shape):
    return list(shape.exterior.coords)


def fit(building, key):
    """Return the drawing spec for the synagogue, None for any other building. No random draw."""
    if key != KEY:
        return None
    heights = sorted(h for h, _ in building.parts)
    if heights != sorted(PARTS):
        raise ValueError(f'Synagogue expects mapped parts {sorted(PARTS)}, found {heights}')
    volumes = {PARTS[h]: shape for h, shape in building.parts}
    ring = _ring(building.shape)
    front = None
    for a, b in zip(ring, ring[1:]):
        if _near(a, FRONT[0]) and _near(b, FRONT[1]):
            front = (a, b)
    if front is None:
        raise ValueError('Synagogue outline changed; recheck FRONT')
    if abs(building.height - SPEC['wings']) > .01:
        raise ValueError('Synagogue height is no longer the mapped 8 m')
    S = SPEC
    base = building.base
    building.rise = 0
    building.eaves = building.top = base + S['wings']
    building.parts = []
    building.arcade = False
    return {
        'front': front,
        'edges': list(zip(ring, ring[1:])),
        'hall': volumes['hall'],
        'block': volumes['block'],
        'lantern': volumes['lantern'],
        'base': base,
        'bottom': building.bottom,
        'doors': [],
    }


def owns(spec, face):
    """Every wall of the outline: the generator draws none of them."""
    a = (face.x, face.z)
    b = (face.x + face.tx*face.length, face.z + face.tz*face.length)
    return any(_near(a, p) and _near(b, q) for p, q in spec['edges'])


def front_join(spec):
    """Nearest points on the frontage and on the mapped hall/block join."""
    from shapely import LineString
    from shapely.ops import nearest_points

    line = LineString(spec['front'])
    join = spec['hall'].boundary.intersection(spec['block'].boundary)
    if join.is_empty or line.distance(join) > .05:
        raise ValueError('Hall and block no longer meet at the front')
    return nearest_points(line, join)


def front_spans(spec):
    """(name, u0, u1) of the hall and the west block along the Plzeňská wall."""
    from shapely import LineString

    line = LineString(spec['front'])
    point, _ = front_join(spec)
    split = line.project(point)
    if not 0 < split < line.length:
        raise ValueError('Hall and block do not span the front')
    return [('hall', 0.0, split), ('block', split, line.length)]


def windows(spec):
    """Round-arched windows on the street wall: (u_centre, width, sill, spring, crown) above base."""
    S = SPEC
    out = []
    for name, u0, u1 in front_spans(spec):
        n = S['hall_windows'] if name == 'hall' else S['block_windows']
        eave = S['hall_eave'] if name == 'hall' else S['block_eave']
        crown = eave - S['window_head_gap']
        if name == 'block':
            # The block wall rises above the hall: keep its arches in the
            # same row as the hall's, so the street wall reads as one front.
            crown = S['hall_eave'] - S['window_head_gap']
        r = S['window_width']/2
        pitch = (u1 - u0)/n
        for i in range(n):
            u = u0 + pitch*(i + .5)
            sill = S['window_sill']
            for door, width in spec['doors']:
                # A window over the portal starts above the portal's head band.
                jambs = (width + S['window_width']) / 2 + S['portal_trim'] + S['surround']
                if abs(door - u) < jambs + .205:
                    sill = S['portal_height'] + S['over_portal']
            out.append((name, round(u, 4), S['window_width'], sill, crown - r, crown))
    return out


def teeth(spec):
    """Sawtooth parapet on the hall's street wall: list of (u0, u1) per tooth."""
    S = SPEC
    for name, u0, u1 in front_spans(spec):
        if name != 'hall':
            continue
        n = max(1, round((u1 - u0)/S['tooth']))
        step = (u1 - u0)/n
        return [(u0 + step*i, u0 + step*(i+1)) for i in range(n)]
    return []


def _arch_ring(u, width, spring, crown, sides=12):
    r = width/2
    return [(u - r*math.cos(math.pi*k/sides), spring + (crown - spring)*math.sin(math.pi*k/sides))
            for k in range(sides + 1)]


def _round_arch(face, art, u, width, sill, spring, crown, base, glazing):
    """Opening glazed behind a reveal, with a raised render band round the head."""
    S = SPEC
    y0, ys, yc = base + sill, base + spring, base + crown
    left, right = u - width/2, u + width/2
    d = -S['reveal']
    # Glass: rectangle plus a fan of triangles for the head (PANE batch).
    pane = face.batches[art.PANE]
    (tu, tv), (_, tv1), (tu1, _), _ = glazing

    def uv(x, y):
        return tu + (tu1-tu)*(x-left)/width, tv + (tv1-tv)*(y-y0)/(yc-y0)

    quad = [(left, y0), (left, ys), (right, ys), (right, y0)]
    pane.face([face.at(x, y, d) for x, y in quad], 'dcdedb', [uv(x, y) for x, y in quad])
    ring = [(x, base + y) for x, y in _arch_ring(u, width, spring, crown)]
    for (x0, y0_), (x1, y1_) in zip(ring, ring[1:]):
        tri = [(u, ys), (x0, y0_), (x1, y1_)]
        pane.face([face.at(x, y, d) for x, y in tri], 'dcdedb', [uv(x, y) for x, y in tri])
    lime = face.lime
    wall = S['render']
    shade = art.tint(wall, .72)
    # Reveal: jambs, sill and the curved soffit, all facing into the opening.
    lime.face((face.at(left, y0, d), face.at(left, y0, 0), face.at(left, ys, 0), face.at(left, ys, d)), shade)
    lime.face((face.at(right, y0, d), face.at(right, ys, d), face.at(right, ys, 0), face.at(right, y0, 0)), shade)
    lime.face((face.at(left, y0, 0), face.at(left, y0, d), face.at(right, y0, d), face.at(right, y0, 0)),
              art.tint(wall, .86))
    for (x0, y0_), (x1, y1_) in zip(ring, ring[1:]):
        lime.face((face.at(x0, y0_, d), face.at(x1, y1_, d), face.at(x1, y1_, 0), face.at(x0, y0_, 0)), shade)
    # Raised render band round the arch head and down to the spring line.
    band, out = S['surround'], S['surround_out']
    outer = [(x, base + y) for x, y in _arch_ring(u, width + 2*band, spring, crown + band)]
    for (a, b), (c, e) in zip(zip(ring, ring[1:]), zip(outer, outer[1:])):
        lime.face((face.at(*a, out), face.at(*c, out), face.at(*e, out), face.at(*b, out)), S['trim'])
        lime.face((face.at(*c, 0), face.at(*e, 0), face.at(*e, out), face.at(*c, out)), art.tint(S['trim'], .8))
    face.ledge(left - band, right + band, y0 - .12, y0, out + .03, S['trim'])


def _wall_with_openings(face, art, u0, u1, low, high, base, openings):
    """Render wall from low to high between u0 and u1, cut round each arched opening."""
    S = SPEC
    color = S['render']
    x = u0
    for u, width, sill, spring, crown in sorted(openings):
        left, right = u - width/2, u + width/2
        if right <= u0 or left >= u1:
            continue
        face.panel(x, left, low, high, 0, color)
        if base + sill > low + .005:
            face.panel(left, right, low, base + sill, 0, color)
        # Above the head: fill between the arch and the top of the wall,
        # in vertical slices that follow the semicircle.
        ring = [(xx, base + yy) for xx, yy in _arch_ring(u, width, spring, crown)]
        for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
            lime = face.lime
            lime.face((face.at(x0, y0, 0), face.at(x0, high, 0), face.at(x1, high, 0), face.at(x1, y1, 0)), color)
        x = right
    face.panel(x, u1, low, high, 0, color)


def layout(spec):
    """Pure data used by build() and the tests: every element above base, in metres."""
    S = SPEC
    out = []
    a, b = spec['front']
    for name, u0, u1 in front_spans(spec):
        top = S['hall_eave'] if name == 'hall' else S['block_eave']
        out.append(('wall', name, u0, u1, 0.0, top))
    for name, u, width, sill, spring, crown in windows(spec):
        out.append(('window', name, u - width/2, u + width/2, sill, crown))
    for t0, t1 in teeth(spec):
        out.append(('tooth', 'hall', t0, t1, S['hall_eave'], S['hall_eave'] + S['tooth_height']))
    for u, width in spec['doors']:
        out.append(('portal', 'front', u - width/2, u + width/2, 0.0, S['portal_height']))
    return out


def _tooth(face, art, t0, t1, low, high, depth, color):
    """One stepped tooth: a full-height step over the first half, a low step over the second."""
    mid = (t0 + t1)/2
    for u0, u1, top in ((t0, mid, high), (mid, t1, low + (high - low)*.45)):
        face.ledge(u0, u1, low, top, .02, color, inset=-depth, back=True)


def build(building, art):
    """Draw the synagogue. Returns the triangle count added."""
    from shapely import Point
    spec = building.landmark
    S = SPEC
    base, bottom = spec['base'], spec['bottom']
    before = sum(len(batch.indices) for batch in building.batches.values())
    # The generator's own seeded bays give the portal position, so any
    # entrance that the street or crowd tables expect stays where it was.
    fa, fb = spec['front']
    front = art.Wall(fa, fb, building.batches)
    grade, direction = building.visible(front)
    if not spec['doors']:
        for bay in building.bays(front, grade, direction, base, building.eaves):
            if bay.entry in ('door', 'shop'):
                spec['doors'].append((round(bay.center, 4), S['portal_width']))
                break
    hall, block, lantern = spec['hall'], spec['block'], spec['lantern']
    openings = [(u, w, s, sp, c) for _, u, w, s, sp, c in windows(spec)]
    # The portal is a flat-headed opening cut through the same wall.
    openings += [(u, w, bottom - base, S['portal_height'], S['portal_height']) for u, w in spec['doors']]
    for p, q in spec['edges']:
        face = art.Wall(p, q, building.batches)
        if face.length < .05:
            continue
        is_front = _near(p, fa) and _near(q, fb)
        # Which volume stands behind this wall, sampled just inside it.
        def behind(u):
            pt = Point(face.xz(u, -.3))
            if block.contains(pt):
                return S['block_eave']
            if hall.contains(pt):
                return S['hall_eave']
            return S['wings']
        if is_front:
            for name, u0, u1 in front_spans(spec):
                top = S['hall_eave'] if name == 'hall' else S['block_eave']
                own = [o for o in openings if u0 <= o[0] <= u1]
                _wall_with_openings(face, art, u0, u1, bottom, base + top, base, own)
        else:
            # Split the wall where the volume behind it changes height.
            n = max(1, math.ceil(face.length/.5))
            cuts = [0.0]
            level = behind(face.length*.5/n)
            for k in range(1, n):
                h = behind(face.length*(k+.5)/n)
                if h != level:
                    cuts.append(face.length*k/n)
                    level = h
            cuts.append(face.length)
            for u0, u1 in zip(cuts, cuts[1:]):
                top = behind((u0+u1)/2)
                face.panel(u0, u1, bottom, base + top, 0, S['render'], bottom=art.tint(S['render'], .9))
        cuts = [0.0]
        if is_front:
            for u, width in sorted(spec['doors']):
                cuts += [u - width/2, u + width/2]
        cuts.append(face.length)
        for u0, u1 in zip(cuts[::2], cuts[1::2]):
            face.ledge(u0, u1, bottom, base + S['plinth_height'], S['plinth_out'], S['plinth'])
    # Plain portal at the seeded door bay: a dark recessed door under a render band.
    for u, width in spec['doors']:
        h = base + S['portal_height']
        l, r, d = u - width/2, u + width/2, -.20
        front.panel(l, r, bottom, h, d, '3b3630', ('door', 3))
        shade = art.tint(S['render'], .72)
        lime = front.lime
        lime.face((front.at(l, bottom, d), front.at(l, bottom, 0), front.at(l, h, 0), front.at(l, h, d)), shade)
        lime.face((front.at(r, bottom, d), front.at(r, h, d), front.at(r, h, 0), front.at(r, bottom, 0)), shade)
        lime.face((front.at(l, h, d), front.at(l, h, 0), front.at(r, h, 0), front.at(r, h, d)), art.tint(shade, .8))
        trim = S['portal_trim']
        front.ledge(u - width/2 - trim, u + width/2 + trim, h, h + .22, .08, S['trim'])
    # Keep one run of frosted glazing across the hall and west block,
    # including the two shorter arches above the portal. Use just the
    # grille between the entrance tile's transom and handle. The mask
    # retains sky reflections without projecting apartment interiors.
    grille = art.tile_region('door', 7, 13, 88, 227, 218)
    for _, u, width, sill, spring, crown in windows(spec):
        _round_arch(front, art, u, width, sill, spring, crown, base, grille)
    for t0, t1 in teeth(spec):
        _tooth(front, art, t0, t1, base + S['hall_eave'], base + S['hall_eave'] + S['tooth_height'],
               S['parapet_depth'], S['render'])
    # The mapped party wall stops just behind the straight street wall.
    # Carry its exposed return forward to the shared front junction.
    outer, inner = front_join(spec)
    gap = outer.distance(inner)
    if gap > 1e-4:
        start = tuple(a + .015 * (a - b) / gap for a, b in zip(inner.coords[0], outer.coords[0]))
        return_wall = art.Wall(start, outer.coords[0], building.batches)
        return_wall.panel(0, return_wall.length, base + S['wings'], base + S['block_eave'], 0, S['render'])
    # Walls of the raised volumes above the 8 m wings, where they face a lower roof.
    outline = building.shape.exterior
    for name, shape, low, high in (('hall', hall.difference(block.buffer(.02)), S['wings'], S['hall_eave']),
                                   ('block', block, S['wings'], S['block_eave'])):
        for poly in getattr(shape, 'geoms', [shape]):
            for p, q in art.edges(poly):
                face = art.Wall(p, q, building.batches)
                if face.length < .05:
                    continue
                mid = Point(face.xz(face.length/2, 0))
                if outline.distance(mid) < .05:
                    continue    # on the outline: already drawn full height above
                if name == 'hall' and block.buffer(.05).contains(Point(face.xz(face.length/2, .3))):
                    continue    # faces into the taller block
                face.panel(0, face.length, base + low, base + high, 0, S['render'])
    # Roofs: gabled hall (ridge along its long axis, which is Plzeňská),
    # pyramid on the mapped lantern part, flat on the rest of the block.
    art.roof(building.batches, hall.difference(block.buffer(.02)), base + S['hall_eave'],
             S['hall_ridge'] - S['hall_eave'], 'gable', S['render'], S['roof'], False,
             gable_overlap=.035)
    art.roof(building.batches, block, base + S['block_eave'], 0, 'flat', S['render'], '727976', False)
    art.roof(building.batches, lantern, base + S['block_eave'] + .02,
             S['block_top'] - S['block_eave'] - .02, 'pyramidal', S['render'], S['roof'], False)
    count = sum(len(batch.indices) for batch in building.batches.values()) - before
    building.city.stats['synagogue triangles'] += count
    return count
