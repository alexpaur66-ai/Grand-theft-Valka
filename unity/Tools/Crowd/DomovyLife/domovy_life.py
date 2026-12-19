"""Additional crowd routines around Ženské domovy (tasks 185–187).

Writes rows.csv: the three Promenades.csv rows that follow the original 213
production rows (indices 213-215, appended by Tools/Crowd/routes.py since tasks
224-226). The script reads the committed Promenades.csv, requires rows 213-220
to equal the literal rows routes.py appends, validates the shipped 213 original
rows against today's clear pavement and spacing, re-derives the three rows
against the other residents and fails if they differ at indices 213–215.
(It no longer compares a fresh seeded routes.py run byte for byte: since the
Ground.bytes collider change in 8b51e3f that run yields 214 original rows.)

    python3 -I unity/Tools/Crowd/DomovyLife/domovy_life.py           # write rows.csv, print coverage
    python3 -I unity/Tools/Crowd/DomovyLife/domovy_life.py --check   # fail if rows.csv is stale

Coordinates are metres, x east and z north, as in Promenades.csv. Mapped
points come from Tools/Smichov/DomovyEdge/sources.json (OpenStreetMap
contributors, ODbL 1.0). People, poses and timings are artistic choices.
"""
import csv
import io
import json
import math
from pathlib import Path
import random
import sys

import shapely as sh
from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / 'Crowd'))
import routes  # noqa: E402

RESOURCES = TOOLS.parent / 'Assets/PragueDrive/Resources'
PRODUCTION = RESOURCES / 'Crowd/Promenades.csv'
BASE = 213  # residents before the Ženské domovy rows; indices must not move
COUNT = 3
HEADER = 'style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase'
EDGE = json.loads((TOOLS / 'Smichov/DomovyEdge/sources.json').read_text(encoding='utf-8'))
COLLISIONS = json.loads((TOOLS / 'Smichov/DomovyEdge/proposed-collisions.json').read_text(encoding='utf-8'))

# Mapped anchors (DomovyEdge/README.md and DomovyStudy/README.md).
MAIN_ENTRANCE = (-76.58, -373.87)          # node 3808331000, entrance=main
E1_MOUTH = ((-34.05, -361.77), 3.57)       # open-end midpoint, measured width
E2_MOUTH = ((-38.60, -420.79), 3.75)
CYCLE_STANDS = (-65.78, -373.06)           # middle stand of bicycle_parking
LIFT_GATE = (-63.08, -419.27)
ANCHORS = {
    'main entrance': MAIN_ENTRANCE,
    'E1 metro opening': E1_MOUTH[0],
    'E2 metro opening': E2_MOUTH[0],
    'cycle stands': CYCLE_STANDS,
    'lift gate': LIFT_GATE,
}
SPACING = .98        # routes.py: minimum gap between any two residents' spans
SEAT_GAP = 1.0       # stricter than the bench study's 0.33 m body allowance
STEP_GAP = 1.0       # keep clear of every WalkSteps tread
LANE_DEPTH = 2.0     # keep this much of each stair mouth's apron free


def way(osm_id):
    for w in EDGE['ways']:
        if w['id'] == osm_id:
            return w['xz']
    raise KeyError(osm_id)


def stair_keepout(name, mouth):
    """The U walls, the stairwell inside them and a free apron in front."""
    (mx, mz), width = mouth
    walls = sh.union_all([box_polygon(*row) for row in COLLISIONS[name]])
    well = walls.convex_hull
    # Outward direction: from the well centre through the mouth midpoint.
    c = well.centroid
    dx, dz = mx - c.x, mz - c.y
    n = math.hypot(dx, dz)
    dx, dz = dx / n, dz / n
    sx, sz = -dz * width / 2, dx * width / 2
    apron = sh.Polygon([(mx + sx, mz + sz), (mx - sx, mz - sz),
                        (mx - sx + dx * LANE_DEPTH, mz - sz + dz * LANE_DEPTH),
                        (mx + sx + dx * LANE_DEPTH, mz + sz + dz * LANE_DEPTH)])
    return well.union(apron).convex_hull


def box_polygon(x, z, hw, hl, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return sh.Polygon([(x + c * u + s * v, z - s * u + c * v)
                       for u, v in ((-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl))])


def seats():
    """Bench seat roots and stand points near the block (Benches.csv and seated rows)."""
    out = []
    with open(RESOURCES / 'Smichov/Benches.csv', encoding='ascii') as f:
        for r in csv.DictReader(f):
            if r['id'].startswith('ZD'):
                out.append((r['id'], Point(float(r['x']), float(r['z'])),
                            Point(float(r['stand_x']), float(r['stand_z']))))
    return out


def steps():
    with open(RESOURCES / 'Smichov/WalkSteps.csv', encoding='ascii') as f:
        return [box_polygon(float(r['x']), float(r['z']), float(r['halfWidth']),
                            float(r['halfLength']), float(r['yaw'])) for r in csv.DictReader(f)]


def shape(row):
    a, b = (row[6], row[7]), (row[8], row[9])
    return LineString([a, b]) if a != b else Point(a)


def fmt(row):
    return ','.join(f'{v:.4f}'.rstrip('0').rstrip('.') for v in row)


ZONES = {
    'court central path': sh.box(-84, -375, -74, -350),
    'E2 surroundings': sh.box(-50, -432, -25, -405),
}


def coverage(rows, clear):
    """Nearest resident and count within 10 m at each anchor, plus the largest
    gap from any 0.5 m cell of clear pavement in each zone to a resident."""
    shapes = [shape(r) for r in rows]
    table = {}
    for name, at in ANCHORS.items():
        d = sorted(s.distance(Point(at)) for s in shapes)
        table[name] = (round(d[0], 2), sum(v < 10 for v in d))
    tree = sh.STRtree(shapes)
    for name, zone in ZONES.items():
        x0, z0, x1, z1 = zone.bounds
        cells = [Point(x0 + .25 + .5*i, z0 + .25 + .5*j)
                 for i in range(int((x1-x0)/.5)) for j in range(int((z1-z0)/.5))]
        cells = [c for c in cells if clear.covers(c)]
        _, gaps = tree.query_nearest(cells, return_distance=True)
        table[name] = (round(float(max(gaps)), 2), len(cells))
    return table


def routines(rng, sizes):
    """The new residents. Each tuple is a row before size, build and phase."""
    court = way(377460101)          # Ostrovského to the mapped main entrance
    sidewalk = way(141693320)       # Stroupežnického, past E2 and round its west end
    path = LineString(court[1:3])
    walk_a = (path.interpolate(.1).coords[0], path.interpolate(path.length - .5).coords[0])
    past = LineString(sidewalk[4:6])
    walk_b = (past.interpolate(.5).coords[0], past.interpolate(past.length - .75).coords[0])
    # Waiting beside the E2 mouth on the strip west of it, facing the opening.
    wait = (-41.3, -422.8)
    (mx, mz), _ = E2_MOUTH
    facing = math.degrees(math.atan2(mx - wait[0], mz - wait[1]))
    return [
        # 185 · Court: to and from the main door along the central path.
        dict(name='court-entrance walker', style=9, role=0, a=walk_a[0], b=walk_a[1],
             speed=1.24, start=.35, heading=0),
        # 186 · Metro E2: along the north side of the stairhead to its mouth.
        dict(name='E2 metro walker', style=10, role=0, a=walk_b[0], b=walk_b[1],
             speed=1.31, start=.6, heading=0),
        dict(name='E2 metro wait', style=7, role=1, a=wait, b=wait,
             speed=0, start=0, heading=facing),
    ]


def production_rows():
    """The shipped table as float rows (header dropped)."""
    text = PRODUCTION.read_text(encoding='ascii').splitlines()
    assert text[0] == HEADER, 'Promenades.csv header changed'
    return [[float(v) for v in line.split(',')] for line in text[1:]]


def validate_base(rows, clear):
    """Check the shipped 213 original rows against the rules routes.py applies.

    routes.py draws the original rows from a seeded random sequence over the
    collision boxes in Ground.bytes. Since the south-crossing call button
    (8b51e3f) moved one box, a fresh seeded run no longer reproduces the
    shipped rows (it yields 214 and re-rolls from row 31), and a rebake would
    move every later index. So the shipped rows are kept and tested instead:
    each span must lie on today's clear pavement, and no two spans may be
    closer than routes.py's SPACING, except a chatting pair and seated rows
    (whose contact boxes the seated() check owns).
    """
    shapes = [shape(r) for r in rows]
    for i, (r, g) in enumerate(zip(rows, shapes)):
        if r[1] == 4:
            continue
        if not clear.covers(g):
            raise SystemExit(f'shipped row {i} is off the clear pavement; rebuild the crowd')
    tree = sh.STRtree(shapes)
    for i, g in enumerate(shapes):
        for j in tree.query(g.buffer(SPACING)):
            j = int(j)
            if j <= i or rows[i][1] == 4 or rows[j][1] == 4:
                continue
            if rows[i][1] in (2, 3) and rows[j][1] in (2, 3) and j == i + 1:
                continue
            if g.distance(shapes[j]) < SPACING:
                raise SystemExit(f'shipped rows {i} and {j} are {g.distance(shapes[j]):.2f} m apart')


def build():
    road, base, clear = routes.surroundings()
    produced = routes.place(road, base, clear)
    rows = production_rows()
    # The literal Ženské domovy rows at the end of routes.place() must be the
    # shipped rows 213-215, and the HillLife rows must follow them.
    if [fmt(r) for r in rows[BASE:BASE + COUNT]] != [fmt(r) for r in produced[-(COUNT + 5):-5]]:
        raise SystemExit('Promenades.csv rows 213–215 differ from routes.py; rebuild the crowd first')
    if [fmt(r) for r in rows[BASE + COUNT:BASE + COUNT + 5]] != [fmt(r) for r in produced[-5:]]:
        raise SystemExit('Promenades.csv hill rows differ from routes.py; rebuild the crowd first')
    validate_base(rows[:BASE], clear)
    appended = rows[BASE:BASE + COUNT]
    baseline = rows[:BASE] + rows[BASE + COUNT:]
    before = coverage(baseline, clear)
    space = [shape(r) for r in baseline]
    keepouts = [stair_keepout('stairhead_e1', E1_MOUTH), stair_keepout('stairhead_e2', E2_MOUTH)]
    treads = steps()
    benches = seats()
    rng = random.Random(185)
    sizes = [1.04, .966, 1.057, .989, 1.012, .95, 1.046, 1.002, 1.037, .974, 1.017, .966]
    report, extra = [], []
    for spec in routines(rng, sizes):
        geom = LineString([spec['a'], spec['b']]) if spec['a'] != spec['b'] else Point(spec['a'])
        assert clear.covers(geom), f"{spec['name']}: off the clear pavement"
        people = min(s.distance(geom) for s in space)
        assert people > SPACING, f"{spec['name']}: {people:.2f} m from another resident"
        stair = min(k.distance(geom) for k in keepouts)
        assert stair > 0, f"{spec['name']}: in a stairwell or its apron"
        tread = min(t.distance(geom) for t in treads)
        assert tread > STEP_GAP, f"{spec['name']}: on a step"
        seat = min(min(p.distance(geom), s.distance(geom)) for _, p, s in benches)
        assert seat > SEAT_GAP, f"{spec['name']}: {seat:.2f} m from a bench"
        space.append(geom)
        style = spec['style']
        size = sizes[style] + rng.uniform(-.019, .019)
        build = (.932 if style % 2 else 1.03) + rng.uniform(-.034, .034)
        row = [style, spec['role'], size, build, spec['speed'], spec['start'],
               *spec['a'], *spec['b'], spec['heading'], rng.random()]
        extra.append(row)
        report.append((spec['name'], geom.length, people, stair, seat))
    if [fmt(r) for r in appended] != [fmt(r) for r in extra]:
        raise SystemExit('routes.py rows 213–215 differ from the derived Ženské domovy rows')
    after = coverage(baseline + extra, clear)
    return rows[:BASE], extra, before, after, report


def render(extra):
    return HEADER + '\n' + ''.join(fmt(r) + '\n' for r in extra)


def main(argv):
    rows, extra, before, after, report = build()
    text = render(extra)
    target = HERE / 'rows.csv'
    if '--check' in argv:
        if target.read_text(encoding='ascii') != text:
            raise SystemExit('rows.csv is stale')
        print(f'rows.csv current, {len(extra)} rows after {len(rows)} production rows')
        return
    target.write_text(text, encoding='ascii', newline='')
    print('Coverage: nearest resident (m) and residents within 10 m, before -> after')
    for name in ANCHORS:
        print(f'  {name:18s} {before[name][0]:6.2f} / {before[name][1]}  ->  {after[name][0]:6.2f} / {after[name][1]}')
    print('Largest gap (m) from clear pavement to a resident, before -> after')
    for name in ZONES:
        print(f'  {name:18s} {before[name][0]:6.2f}  ->  {after[name][0]:6.2f}  ({before[name][1]} cells of 0.5 m)')
    for name, length, people, stair, seat in report:
        print(f'  {name:22s} span {length:5.2f} m, next resident {people:.2f} m, '
              f'stair keep-out {stair:.2f} m, bench {seat:.2f} m')
    print(f'Wrote {len(extra)} rows to {target.name}')


if __name__ == '__main__':
    main(sys.argv[1:])
