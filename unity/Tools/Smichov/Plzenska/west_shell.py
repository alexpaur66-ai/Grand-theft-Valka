"""Reversible roof trial for Plzeňská 232/4, one door west of 23/2 (tasks 86–88, issue #7).

The seeded generator gives 232/4 (game id 35184401000471, OSM way 28911639)
a period block: shop floor, four upper rows with belt courses, quoins and
classical surrounds, and a tiled hip roof (eaves 16.25 m, ridge 20.0 m above
its ground). Next door, 23/2 already carries the photographed upper shell of
tasks 65–67: a fifth upper row, a long fifth-row balcony, a set-back top
floor behind a terrace rail and a flat roof (19.32 m street wall).

Dated open imagery taken along Plzeňská in 2025 shows the coping, the long
top-row balcony and the terrace rail of the set-back floor running on from
23/2 along the 232/4 front to the glass building west of it, at one height,
with no pitched roof, and one plain render across both fronts. IPR Praha's
3D building model (2009) has a flat roof on 232/4 too. WEST-SHELL.md lists
the sources and which values are measured, photographed or estimated.

This module changes no shared file. Inside `trial()` it lends the upper
shell of 23/2 to 232/4:

- `upper_shell.fit()` also accepts 232/4: flat roof, one more upper row,
  street wall raised to the same storey levels as 23/2. The shop floor,
  every storey below, the seeded bays, doors, entrances and four random
  streams stay as they were. The render takes the 23/2 colour.
- `upper_shell.build()` dispatches 232/4 to `build()` below, which sets the
  top floor back from the Plzeňská front only. `buildings.py` names the wall
  after the front `turn` whenever a shell is fitted; on 232/4 that wall is
  the party wall with 23/2, so it gets no rail, balcony or setback.

Outside `trial()` nothing changes. Importing it into the bake is left to the
integrator, for example by applying the same three patches in `buildings.py`.
"""
from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import patch

from shapely import Polygon, get_parts, orient_polygons

from Plzenska import upper_shell

# Game id 2**45 + OSM way 28911639 (Plzeňská 232/4).
WEST = '35184401000471'
EAST = '35184401000472'           # 23/2, whose upper shell is lent here
_EAST = upper_shell.SHELL[EAST]
SPEC = {
    'key': WEST,
    'upper_rows': _EAST['upper_rows'],   # photographed 2025: same rows as 23/2
    'envelope': _EAST['envelope'],
    'setback': _EAST['setback'],         # estimate, kept equal to 23/2
    'attic': _EAST['attic'],             # estimate, kept equal to 23/2
    'rail': _EAST['rail'],               # estimate, kept equal to 23/2
    'skip': {},                          # no stacked balconies on 232/4
    'roof': _EAST['roof'],
    # One plain render across both fronts in the 2025 frames. The 23/2 value
    # is itself approximate (Plzenska/README.md); sharing it removes the
    # seeded grey-beige seam at the party wall, it does not measure a colour.
    'render': 'd3b9a2',
}


def attic_outline(building, spec):
    """The footprint less a strip along the Plzeňská front only."""
    shape = building.shape
    face, far, s = building.primary, 400, spec['setback']
    keep = Polygon([face.xz(-far, -s), face.xz(face.length+far, -s),
                    face.xz(face.length+far, -far), face.xz(-far, -far)])
    parts = [p for p in get_parts(shape.intersection(keep)) if isinstance(p, Polygon) and p.area > 1]
    if len(parts) != 1:
        raise ValueError('The set-back top floor of 232/4 must be a single outline')
    return orient_polygons(parts[0])


def balcony_runs(building, spec):
    """(face, left, right) of the long fifth-row balcony on the front only."""
    face = building.primary
    bays = [(middle, pitch) for f, _, i, middle, pitch, *_ in upper_shell.row_openings(building, spec)
            if f is face and i not in spec['skip'].get('front', ())]
    if not bays:
        return []
    left = min(m-p/2 for m, p in bays)
    right = max(m+p/2 for m, p in bays)
    return [(face, max(.33, left+.14), min(face.length-.33, right-.14))]


def build(b, art):
    """Fifth row, long front balcony, set-back top floor, its roof and the front rail."""
    spec = b.shell
    y = b.level(b.stories)
    top = b.eaves
    runs = balcony_runs(b, spec)
    covered = {id(face): (left, right) for face, left, right in runs}
    stats = b.city.stats
    openings = upper_shell.row_openings(b, spec)
    for face, name, i, middle, pitch, width, tile, wall in openings:
        span = covered.get(id(face))
        door = span is not None and span[0]-.01 <= middle <= span[1]+.01
        low = y+.12 if door else y+min(.82, b.pitch*.29)
        high = min(y+b.pitch-.49, top-.28)
        group, index = tile
        shifted = (group, index - index % 4 + (index+1+i) % 4)
        art.aperture(face, middle, width, low, high, shifted, upper_shell.GLASS, b.trim, 2, False, wall=wall)
        stats['shell windows'] += 1
    for face, left, right in runs:
        upper_shell.long_balcony(art, face, left, right, y+.04, b.trim, b.steel, b.walls, spec['rail'])
        stats['shell balconies'] += 1
    upper_shell.terrace_rail(art, b.primary, top, b.steel, spec['rail'])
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
        for face, name, i, middle, pitch, width, tile, _ in openings:
            if face is not b.primary:
                continue
            x, z = face.xz(middle, -spec['setback'])
            u = (x-wall.x)*wall.tx + (z-wall.z)*wall.tz
            d = (x-wall.x)*wall.tz - (z-wall.z)*wall.tx
            half = min(width, 1.4)/2
            if abs(d) > .05 or u-half < .45 or u+half > wall.length-.45:
                continue
            art.aperture(wall, u, half*2, top+.8, head-.5, ('window', b.window+i % 4),
                         upper_shell.GLASS, b.trim, 2, False, wall=b.walls)
            stats['shell attic windows'] += 1
    art.roof(b.batches, attic, head, 0, 'flat', b.walls, spec['roof'], False)
    b.attic_outline, b.attic_top = attic, head


@contextmanager
def trial(enabled=True):
    """Lend the 23/2 upper shell to 232/4 while the context is open."""
    if not enabled:
        yield
        return
    table = {**upper_shell.SHELL, WEST: SPEC}
    fit0, build0 = upper_shell.fit, upper_shell.build

    def fit(building, key):
        spec = fit0(building, key)
        if spec is SPEC:
            # After every seeded draw of __init__, so no stream moves.
            building.walls = spec['render']
        return spec

    def dispatch(building, art):
        if building.shell is SPEC:
            return build(building, art)
        return build0(building, art)

    with patch.object(upper_shell, 'SHELL', table), patch.object(upper_shell, 'fit', fit), \
            patch.object(upper_shell, 'build', dispatch):
        yield


def heights(building):
    """Street wall, rail and top-floor heights above the building's own ground (m)."""
    spec = building.shell
    return dict(street_wall=round(building.eaves-building.base, 3),
                rail=round(building.eaves+spec['rail']-building.base, 3),
                top=round(building.attic_top+.04-building.base, 3),
                absolute_coping=round(building.eaves+.047, 3))


__all__ = ['WEST', 'SPEC', 'trial', 'build', 'attic_outline', 'balcony_runs', 'heights']
