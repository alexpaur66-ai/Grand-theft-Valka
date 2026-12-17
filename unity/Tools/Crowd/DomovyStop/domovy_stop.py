"""A waiting group for bus stop Na Knížecí W beside Ženské domovy (tasks 293–295).

Measures where the mapped stop sits against the baked ground, picks the
nearest clear pavement on the stop's own kerb, places three standing people
and the walk they take to and from the E2 metro mouth. Writes the full survey
and the compact Unity resource. Promenades.csv is unchanged.

    python3 -I unity/Tools/Crowd/DomovyStop/domovy_stop.py           # write stop.json, print the survey
    python3 -I unity/Tools/Crowd/DomovyStop/domovy_stop.py --check   # fail if stop.json is stale

Coordinates are metres, x east and z north, as in Promenades.csv. The stop node
is from the OpenStreetMap editing API (sources.json, © OpenStreetMap
contributors, ODbL 1.0). People, poses and timings are artistic choices.
"""
import csv
import json
import math
from pathlib import Path
import sys

import shapely as sh
from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / 'Crowd'))
import routes  # noqa: E402
from surfaces import layer, make_layers  # noqa: E402  (Tools/Smichov via routes)

RESOURCES = TOOLS.parent / 'Assets/PragueDrive/Resources'
SOURCES = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))
COLLISIONS = json.loads((TOOLS / 'Smichov/DomovyEdge/proposed-collisions.json').read_text(encoding='utf-8'))
OUT = HERE / 'stop.json'
RUNTIME = RESOURCES / 'Crowd/DomovyStop.csv'

STOP = Point(*SOURCES['stop']['xz'])
E2_MOUTH = (-38.60, -420.79)          # DomovyLife / DomovyStudy, measured mouth midpoint
SPACING = .98       # routes.py: minimum gap between residents' spans
GROUP_GAP = 1.05    # between two people of the group, shoulder to shoulder plus a little
SIDE_X = -31.5      # the walk out keeps to the building side of the group
RADIUS = 9.0        # a waiting person stands within this of the mapped stop
LANE_MIN = .9       # free walking width left past the group
LOOK = (-17.6, -400.0)  # the kerb of Stroupežnického across the grass, a little up the street
# Across the south end of resident 207's walk, then onto resident 214's line
# 1.3 m west of its east end and along it past its west end, round the west
# end of the stairhead and in past the mouth (DomovyLife's mapped approach,
# its last points moved 0.3 m north of the unidentified 0.96 m box at the mouth).
LINK = [(-29.0, -408.5), (-28.7, -410.0), (-28.4, -412.0), (-28.5, -413.6), (-29.66, -414.97)]
APPROACH = [(-41.73, -417.68), (-41.16, -421.57), (-40.0, -420.3), (-36.5, -419.7)]
# Where the walk meets another resident's line: [direction (1 out, -1 back),
# waypoint where the person waits, first and last waypoint of the shared stretch,
# mode]. Mode 0 waits until everyone near the stretch is moving away from it, or
# standing 0.9 m clear of it and 1.6 m from the end the person steps on at (so
# resident 214, pausing 1.3 m past the junction, counts). Mode 1 also lets the
# person follow someone walking the same way 1.2–2.0 m ahead, so they leave the
# line at the junction before 214 turns round 1.3 m further on. Coming back, the
# person waits at the west end of 214's line, 0.75 m from where 214 pauses.
GATES = [[1, 2, 2, 4, 0], [-1, 4, 2, 4, 0], [1, 6, 7, 8, 0], [-1, 8, 7, 8, 1]]
BODY = .23          # StreetLife.BodyHalfSize
PLAYER = .28        # half size of the on-foot player box in the Crowd replays
SEARCH = .25        # grid step of the candidate search
HIDE_DEPTH = 3.4    # how far down the E2 stair a leaving person walks before hiding


def stroupeznickeho():
    """The game's Stroupežnického centreline that passes the stop."""
    for o in layer('roads')['features']:
        line = LineString(o['xz'])
        if o['name'] == 'Stroupežnického' and line.distance(Point(-15, -405)) < 5:
            return line
    raise SystemExit('Stroupežnického centreline not found near the stop')


def residents():
    with open(RESOURCES / 'Crowd/Promenades.csv', encoding='ascii') as f:
        rows = [[float(v) for v in r] for r in list(csv.reader(f))[1:] if r]
    return [LineString([(r[6], r[7]), (r[8], r[9])]) if (r[6], r[7]) != (r[8], r[9])
            else Point(r[6], r[7]) for r in rows]


def cross_section(layers, z):
    line = LineString([(-45, z), (5, z)])
    out = []
    for name in ('sidewalk', 'grass', 'asphalt'):
        for part in sh.get_parts(layers[name].intersection(line)):
            if part.length > 0:
                out.append([round(part.bounds[0], 2), round(part.bounds[2], 2), name])
    return sorted(out)


def lane_width(clear, people, a=(-31.2, -393.5), b=(-28.6, -411.5)):
    """Widest walking lane (step 5 cm) that still links a and b past the people."""
    bodies = sh.union_all([Point(g).buffer(BODY, quad_segs=6) for g in people])
    local = clear.intersection(sh.box(-38, -416, -24, -388)).buffer(.48)   # back to the full pavement
    lane = local.difference(bodies)
    best = 0
    for w in [x / 100 for x in range(10, 300, 5)]:
        eroded = lane.buffer(-w / 2, quad_segs=4)
        if any(g.distance(Point(a)) < 1 and g.distance(Point(b)) < 1 for g in sh.get_parts(eroded)):
            best = w
        else:
            break
    return best


def well_inward():
    """Unit vector from the E2 mouth into its stairwell (the hull of the U walls)."""
    walls = sh.union_all([box(*row) for row in COLLISIONS['stairhead_e2']])
    c = walls.convex_hull.centroid
    dx, dz = c.x - E2_MOUTH[0], c.y - E2_MOUTH[1]
    n = math.hypot(dx, dz)
    return dx / n, dz / n, walls.convex_hull


def box(x, z, hw, hl, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return sh.Polygon([(x + c*u + s*v, z - s*u + c*v) for u, v in ((-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl))])


def build():
    road, base, clear = routes.surroundings()
    layers = make_layers()
    asphalt = layers['asphalt']
    street = stroupeznickeho()
    others = residents()
    tree = sh.STRtree(others)

    # 293 · Where the mapped stop lands in the game.
    kerb_strip = [s for s in cross_section(layers, STOP.y) if s[2] == 'sidewalk' and s[0] > STOP.x]
    strip = kerb_strip[0]
    blocking = [i for i, s in enumerate(others) if s.distance(Point((strip[0] + strip[1]) / 2, STOP.y)) < SPACING]
    survey = dict(
        stop_surface=[n for n in ('sidewalk', 'grass', 'asphalt') if layers[n].covers(STOP)],
        to_asphalt=round(asphalt.distance(STOP), 2),
        to_centreline=round(street.distance(STOP), 2),
        section_at_stop=cross_section(layers, STOP.y),
        kerb_strip_width=round(strip[1] - strip[0], 2),
        kerb_strip_clear_width=round(max(0, strip[1] - strip[0] - 2 * .48), 2),
        kerb_strip_residents=blocking,
    )

    # Width of the corner pavement where the kerb strip meets Za Ženskými domovy.
    corner = layers['sidewalk'].intersection(sh.box(-22, -420, -14, -413))
    survey['corner_pavement_width'] = round(2 * sh.maximum_inscribed_circle(corner).length, 2)

    # 294 · Neither the kerb strip nor the corner leaves a passing lane beside
    # a waiting group, so the group stands on the nearest wide pavement: the
    # Stroupežnického sidewalk by E2, across the grass from the mapped point.
    cells = []
    x0, z0 = STOP.x - 12, STOP.y - 12
    for i in range(int(24 / SEARCH)):
        for j in range(int(24 / SEARCH)):
            p = Point(x0 + i*SEARCH, z0 + j*SEARCH)
            if p.distance(STOP) > RADIUS or not clear.covers(p):
                continue
            close = tree.query(p.buffer(3))
            near = min((others[k].distance(p) for k in close), default=9)
            if near <= SPACING:
                continue
            cells.append((round(p.distance(STOP), 3), round(p.x, 3), round(p.y, 3)))
    cells.sort()
    assert cells, 'no clear pavement near the stop'

    # Greedy group: nearest cell to the mapped point first, then neighbours
    # at least GROUP_GAP apart, keeping a walking lane past them.
    group = []
    for _, x, z in cells:
        p = Point(x, z)
        if any(p.distance(Point(g)) < GROUP_GAP for g in group):
            continue
        trial = group + [(x, z)]
        if lane_width(clear, trial) < LANE_MIN:
            continue
        group.append((x, z))
        if len(group) == 3:
            break
    assert len(group) == 3, f'only {len(group)} standing places fit'

    # Facing: across the grass toward the mapped stop and the kerb beyond it,
    # turned a little up the street, where a southbound bus would come from.
    people = []
    styles = [(4, 1.012, .98), (11, .97, .93), (6, 1.046, 1.02)]   # routes.py sizes; builds within ±.034
    for k, (x, z) in enumerate(group):
        facing = math.degrees(math.atan2(LOOK[0] - x, LOOK[1] - z)) + (8, -10, 16)[k]
        people.append(dict(style=styles[k][0], size=styles[k][1], build=styles[k][2],
                           x=x, z=z, heading=round(facing, 2)))

    # 295 · The walk to and from the metro: down the sidewalk, along the
    # mapped approach round the west end of E2 (DomovyLife), and down the
    # stair until the head is below the lip. Shared with resident 214's line.
    ix, iz, well = well_inward()
    hide = (round(E2_MOUTH[0] + ix*HIDE_DEPTH, 3), round(E2_MOUTH[1] + iz*HIDE_DEPTH, 3))
    paths = []
    for g in group:
        pts = [g, (SIDE_X, g[1]), (SIDE_X, -407.4)] + LINK + APPROACH + [hide]
        paved = LineString(pts[:4])   # the rest is checked on Ground and obstacle boxes in Replay
        bad = [i for i in range(3) if not clear.covers(LineString(pts[i:i+2]))]
        assert not bad, f"path from {g} leaves the clear pavement on legs {bad}: {[pts[i] for i in bad]}"
        paths.append(dict(points=[[round(a, 3), round(b, 3)] for a, b in pts],
                          length=round(LineString(pts).length, 2),
                          gates=GATES,
                          shared_with=[i for i, s in enumerate(others) if s.distance(LineString(pts[:-1])) < SPACING]))
    assert well.buffer(.05).covers(Point(hide)), 'hide point outside the stairwell'

    # Checks reported in stop.json.
    stand = [Point(p['x'], p['z']) for p in people]
    track = []
    with open(RESOURCES / 'Transit/Track.csv', encoding='ascii') as f:
        for r in list(csv.reader(f))[1:]:
            if r:
                track.append((float(r[0]), float(r[1])))
    tram = LineString(track)
    mapped_tram = [LineString(o['xz']) for o in layer('roads')['features']
                   if o['kind'] == 'rail' and o['detail'] == 'tram' and LineString(o['xz']).distance(STOP) < 40]
    benches = []
    with open(RESOURCES / 'Smichov/Benches.csv', encoding='ascii') as f:
        for r in csv.DictReader(f):
            benches.append((r['id'], round(Point(float(r['x']), float(r['z'])).distance(STOP), 1)))
    crossings = [o for o in layer('roads')['features']
                 if o['detail'] == 'crossing' and LineString(o['xz']).distance(stand[0]) < 15]
    lane = lane_width(clear, group)
    empty = lane_width(clear, [])
    checks = dict(
        to_mapped_stop=[round(s.distance(STOP), 2) for s in stand],
        to_asphalt=[round(asphalt.distance(s), 2) for s in stand],
        nearest_other_resident=[round(min(o.distance(s) for o in others), 2) for s in stand],
        group_gaps=sorted(round(a.distance(b), 2) for i, a in enumerate(stand) for b in stand[i+1:]),
        passing_lane_width=[empty, lane],
        game_tram_track=round(min(tram.distance(s) for s in stand), 1),
        mapped_tram_rail=round(min(t.distance(s) for t in mapped_tram for s in stand), 1) if mapped_tram else None,
        nearest_game_bench=min(benches, key=lambda b: b[1]),
        mapped_crossings_within_15m=len(crossings),
    )
    return dict(source=SOURCES['stop'], survey=survey, candidates=len(cells),
                people=people, leave=paths, checks=checks)


def runtime_csv(data):
    lines = ['style,size,build,x,z,heading,phase,path,gates']
    # Different idle phases give the two outer neighbours different existing
    # umbrella palettes and rain thresholds.
    for person, leave, phase in zip(data['people'], data['leave'], (.21, .47, .73), strict=True):
        path = ' '.join(f'{x}:{z}' for x, z in leave['points'])
        gates = ' '.join(str(value) for gate in leave['gates'] for value in gate)
        row = (person['style'], person['size'], person['build'], person['x'],
               person['z'], person['heading'], phase, path, gates)
        lines.append(','.join(map(str, row)))
    return '\n'.join(lines) + '\n'


def main():
    data = build()
    text = json.dumps(data, indent=1, ensure_ascii=False) + '\n'
    runtime = runtime_csv(data)
    if '--check' in sys.argv:
        for file, expected in ((OUT, text), (RUNTIME, runtime)):
            if not file.is_file() or file.read_text(encoding='utf-8') != expected:
                raise SystemExit(f'{file.name} is stale: run domovy_stop.py')
        print('stop.json and DomovyStop.csv are current')
        return
    OUT.write_text(text, encoding='utf-8')
    RUNTIME.write_text(runtime, encoding='utf-8')
    print(json.dumps(data['survey'], ensure_ascii=False))
    print(json.dumps(data['checks'], ensure_ascii=False))
    for p in data['people']:
        print(p)


if __name__ == '__main__':
    main()
