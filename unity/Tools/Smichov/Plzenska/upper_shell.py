"""Plzeňská 23/2 and 232/4 above the shops (tasks 65–67 and 86–88).

Both street fronts have five upper rows, a long balcony on the fifth,
a set-back floor behind a terrace rail and a flat roof. Only 23/2 wraps
around the Štefánikova corner. See README.md and WEST-SHELL.md for photo
observations, IPR measurements and estimated dimensions.

`buildings.py` calls two functions, both without any random draw:

- `fit()` at the end of `Building.__init__`: flattens the roof and lifts the
  street-wall top by one storey pitch. The shop floor, every storey level
  below it, the seeded bays, doors and streams stay as they were.
- `build()` at the end of `Building.bake()`: the fifth row, the long
  balconies, the set-back top floor, its flat roof and the terrace rail.

`buildings.py` reads `building.shell` to leave out the period ornament above
the shop floor (dentils, corner pilasters and quoins above the dado, the
upper belt course and the classical window surrounds).
"""
from __future__ import annotations

import math

import numpy as np
from shapely import Polygon, get_parts, orient_polygons

# Game ids are 2**45 + OSM way id. Both sites retain their own ground pad.
EAST = '35184401000472'  # 23/2, way 28911640
WEST = '35184401000471'  # 232/4, way 28911639
RENDER = 'd3b9a2'       # warm beige across both fronts, approximate
COMMON = {
    'upper_rows': 5,     # photographed on 23/2, inferred continuation on 232/4
    'envelope': 20.0,    # street walls stay inside the existing 20 m height
    'setback': 1.6,      # estimated depth behind each street wall
    'attic': 2.85,       # top-floor height above the main roof, estimate
    'rail': 1.06,        # terrace and balcony rail height, estimate
    'roof': '797975',    # flat roof finish, one of the generator's greys
}
SHELL = {
    # The east front bay of 23/2 has three stacked balconies (tasks 83–85).
    EAST: {**COMMON, 'turn': True, 'skip': {'front': (6,)}},
    WEST: {**COMMON, 'turn': False, 'skip': {}, 'render': RENDER},
}
GLASS = (240, 240, 244)


def fit(building, key):
    """Flat roof and a fifth upper row. Returns the spec or None. No random draw."""
    spec = SHELL.get(key)
    if spec is None:
        return None
    if building.parts or building.stories != spec['upper_rows']:
        # The generator must still give ground floor + four rows here.
        raise ValueError(f'Upper shell expects {spec["upper_rows"]} seeded storeys on {key}')
    # All seeded colour draws have finished. The 23/2 corner treatment
    # supplies its own render when the Štefánikova eatery is enabled.
    building.walls = spec.get('render', building.walls)
    building.shell_rows = []
    building.rise = 0
    building.eaves = building.level(building.stories) + building.pitch
    if building.eaves - building.base > spec['envelope']:
        raise ValueError('Street walls of the upper shell exceed the height envelope')
    return spec


def street_faces(building, spec):
    """The wall after the front is a party wall on 232/4."""
    return (building.primary, building.turn) if spec['turn'] else (building.primary,)


def attic_outline(building, spec):
    """The footprint less a strip along each street face."""
    shape = building.shape
    far = 400
    for face in street_faces(building, spec):
        s = spec['setback']
        keep = Polygon([face.xz(-far, -s), face.xz(face.length+far, -s),
                        face.xz(face.length+far, -far), face.xz(-far, -far)])
        shape = shape.intersection(keep)
    parts = [p for p in get_parts(shape) if isinstance(p, Polygon) and p.area > 1]
    if len(parts) != 1:
        raise ValueError('The set-back top floor must be a single outline')
    return orient_polygons(parts[0])


def row_openings(building, spec):
    """Fifth-row windows from the seeded fourth row: (face, name, i, middle, pitch, width, tile, wall)."""
    out = []
    for face, i, count, middle, pitch, width, tile, wall in building.shell_rows:
        name = 'front' if face is building.primary else 'turn' if face is building.turn else 'other'
        out.append((face, name, i, middle, pitch, width, tile, wall))
    return out


def balcony_runs(building, spec):
    """(face, left, right) of the long fifth-row balconies, one per street face."""
    runs = []
    for face in street_faces(building, spec):
        name = 'front' if face is building.primary else 'turn'
        skip = spec['skip'].get(name, ())
        bays = [(middle, pitch) for f, n, i, middle, pitch, *_ in row_openings(building, spec)
                if f is face and i not in skip]
        if bays:
            left = min(m-p/2 for m, p in bays)
            right = max(m+p/2 for m, p in bays)
            runs.append((face, max(.33, left+.14), min(face.length-.33, right-.14)))
    return runs


def long_balcony(art, face, left, right, y, trim, steel, walls, rail):
    """Slab, posts, two rails and returns to the wall at both ends."""
    art.shade_line(face, left-.14, right+.14, y-.12, .34, walls)
    face.ledge(left-.14, right+.14, y-.12, y+.055, .75, trim)
    face.ledge(left-.12, right+.12, y+rail-.15, y+rail-.08, .73, steel, inset=.66, back=True)
    face.ledge(left-.1, right+.1, y+.45, y+.48, .715, steel, inset=.675, back=True)
    count = max(2, math.ceil((right-left+.18)/1.2))
    for x in np.linspace(left-.09, right+.09, count+1):
        face.ledge(x-.022, x+.022, y+.055, y+rail-.15, .72, steel, inset=.67, back=True)
    for x in (left-.09, right+.09):
        # Side returns close each end against the render.
        face.ledge(x-.018, x+.018, y+rail-.15, y+rail-.08, .66, steel, inset=0, back=True)
        for d in (.16, .33, .5):
            face.ledge(x-.016, x+.016, y+.055, y+rail-.12, d+.04, steel, inset=d, back=True)


def terrace_rail(art, face, top, steel, rail):
    """Steel rail just inside the street wall, on the coping of the main roof."""
    w = face.length
    face.ledge(0, w, top+rail-.06, top+rail, -.03, steel, inset=-.09, back=True)
    face.ledge(0, w, top+.5, top+.53, -.045, steel, inset=-.075, back=True)
    for x in np.linspace(.06, w-.06, max(2, math.ceil(w/1.5))+1):
        face.ledge(x-.022, x+.022, top+.047, top+rail-.06, -.04, steel, inset=-.08, back=True)


def build(building, art):
    """Draw the fifth row, the balconies, the set-back top floor and its rail."""
    spec = building.shell
    b = building
    y = b.level(b.stories)                       # floor of the fifth upper row
    top = b.eaves                                # main roof and street-wall top
    fronts = street_faces(b, spec)
    openings = row_openings(b, spec)
    runs = balcony_runs(b, spec)
    covered = {id(face): (left, right) for face, left, right in runs}
    stats = b.city.stats
    for face, name, i, middle, pitch, width, tile, wall in openings:
        span = covered.get(id(face))
        door = span is not None and span[0]-.01 <= middle <= span[1]+.01
        low = y+.12 if door else y+min(.82, b.pitch*.29)
        high = min(y+b.pitch-.49, top-.28)
        group, index = tile
        shifted = (group, index - index % 4 + (index+1+i) % 4)
        art.aperture(face, middle, width, low, high, shifted, GLASS, b.trim, 2, False, wall=wall)
        stats['shell windows'] += 1
    for face, left, right in runs:
        long_balcony(art, face, left, right, y+.04, b.trim, b.steel, b.walls, spec['rail'])
        stats['shell balconies'] += 1
    for face in fronts:
        terrace_rail(art, face, top, b.steel, spec['rail'])
    attic = attic_outline(b, spec)
    head = top + spec['attic']
    boundary = b.shape.boundary
    for start, end in art.edges(attic):
        wall = art.Wall(start, end, b.batches)
        wall.panel(0, wall.length, top, head, 0, b.walls, bottom=art.tint(b.walls, .9))
        wall.ledge(0, wall.length, head-.1, head+.04, .14, b.steel)
        art.shade_line(wall, 0, wall.length, head-.1, .3, b.walls)
        mid = ((start[0]+end[0])/2, (start[1]+end[1])/2)
        if boundary.distance(art.Point(mid)) < .01:
            continue  # flush with a party or courtyard wall below
        # Windows over the fifth-row bays of the street face below.
        for face, name, i, middle, pitch, width, tile, _ in openings:
            if face not in fronts:
                continue
            x, z = face.xz(middle, -spec['setback'])
            u = (x-wall.x)*wall.tx + (z-wall.z)*wall.tz
            d = (x-wall.x)*wall.tz - (z-wall.z)*wall.tx
            half = min(width, 1.4)/2
            if abs(d) > .05 or u-half < .45 or u+half > wall.length-.45:
                continue
            art.aperture(wall, u, half*2, top+.8, head-.5, ('window', b.window+i % 4),
                         GLASS, b.trim, 2, False, wall=b.walls)
            stats['shell attic windows'] += 1
    art.roof(b.batches, attic, head, 0, 'flat', b.walls, spec['roof'], False)
    b.attic_outline, b.attic_top = attic, head
