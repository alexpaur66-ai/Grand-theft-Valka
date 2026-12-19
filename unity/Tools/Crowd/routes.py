"""Lay out pavement activity on the actual district in metres.

Requires the existing Smichov map dependencies. Run after rebuilding Ground.
The source maps and resulting coordinates retain the same attribution as
Tools/Smichov/data (OpenStreetMap contributors via Protomaps, ODbL).

The original 213 residents are frozen in BaseRows.csv, so a Ground, Houses or
Fixtures bake cannot move any index. Every run checks them against the current
clear pavement and spacing and stops if a bake has put a collision box on one.
`--reseed` runs the old seeded layout instead and writes a table whose indices
differ from the shipped one; use it only to study a new layout.
"""
import csv
import gzip
import math
from pathlib import Path
import random
import struct
import sys

import numpy as np
import shapely as sh
from shapely import LineString, Point

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Smichov'))
from Domovy.domovy import Ground, read_pack
from geometry import RES, samples
from surfaces import layer, make_layers, polygon

HEADER = 'style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase'
HILL_ROWS = Path(__file__).resolve().parent / 'HillLife/HillLife.csv'
BASE_ROWS = Path(__file__).resolve().parent / 'BaseRows.csv'   # the shipped original 213 residents, frozen
BASE_COUNT = 213
PAIR_ROWS = Path(__file__).resolve().parent / 'DomovyLife/Pavement/rows.csv'   # bench conversation, rows 221-222


def colliders():
    with gzip.open(RES / 'Ground.bytes', 'rb') as f:
        magic, groups, count = struct.unpack('<4sII', f.read(12))
        assert magic == b'PG01'
        for _ in range(groups):
            _, n = struct.unpack('<BI', f.read(5))
            f.seek(36 * n, 1)
        boxes = np.frombuffer(f.read(), dtype='<f4').reshape(count, 5).astype(float)
    x, z, w, h, yaw = (c[:, None] for c in boxes.T)
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    u, v = w * [-1, 1, 1, -1], h * [-1, -1, 1, 1]
    return sh.polygons(np.stack((x + c*u + s*v, z - s*u + c*v), axis=-1))


def clear_pavement(pavement, blocks):
    sh.prepare(pavement)
    near = blocks[sh.intersects(pavement, blocks)]
    # Leave space for a swinging satchel, shoe tips, and building trim.
    keepout = sh.union_all(sh.buffer(near, .67, quad_segs=4))
    clear = pavement.buffer(-.48, quad_segs=4).difference(keepout)
    sh.prepare(clear)
    return clear


def surroundings():
    road = LineString(samples()[:, [1, 3]])
    structures = np.array([polygon(site) for site in layer('buildings')])
    blocks = np.concatenate((structures, colliders()))
    # Seed the original routes on the original map. Even small differences
    # in the clipped paths can change the random choices for later streets.
    area = sh.union_all([road.buffer(49, quad_segs=8), sh.box(-110, -460, 30, -310),
                         sh.box(-40, -2110, 50, -1950)])
    base = make_layers(include_extensions=False)['sidewalk'].intersection(area)
    # Check every final span against the full map, including Na Knížecí.
    full = make_layers()['sidewalk'].intersection(area.union(sh.box(0, -420, 115, -307)))
    return road, clear_pavement(base, blocks), clear_pavement(full, blocks)


def check_holdall(mesh, root, right, forward, height, seat):
    """Keep the holdall beside the seated passenger on the three-bay island."""
    p = mesh['positions'].astype(float)
    offsets = p[:, [0, 2]] - root
    local = np.column_stack((offsets @ right, p[:, 1] - height, offsets @ forward))
    # Keep a free strip on each side for the passenger's sleeve and the
    # inner edge of the armrest. Read actual geometry in the passenger frame.
    region = ((local >= (.29, -.01, -.101)) & (local <= (.62, .32, .151))).all(axis=1)
    vertices = local[region]
    np.testing.assert_allclose(vertices.min(0), (.314, -.002, -.078), atol=.001)
    np.testing.assert_allclose(vertices.max(0), (.606, .30, .126), atol=.001)
    triangles = mesh['indices']
    inside = region[triangles]
    assert np.array_equal(inside.any(1), inside.all(1)), 'Strap or side crosses the clearance envelope'
    outline = sh.MultiPoint(p[region][:, [0, 2]]).convex_hull
    assert seat.contains(outline) and seat.boundary.distance(outline) > .12
    # The bag base is 2 mm below the timber top. Test support against the
    # actual seat triangles to catch a hovering bag or missing slats.
    base = sh.MultiPoint(vertices[vertices[:, 1] < -.001][:, [0, 2]]).convex_hull
    tops = local[triangles]
    flat = (np.abs(tops[:, :, 1]) < .001).all(axis=1)
    support = sh.union_all(sh.polygons(tops[flat][:, :, [0, 2]]))
    assert support.intersection(base).area > .80 * base.area


def seated(rows, space):
    """Match the slats in the baked meshes to their PG01 obstacle and pavement."""
    ground = Ground()
    boxes = colliders()
    for pack, seats in (
        # Third Radlická bench by Ženské domovy, then the bench north of Anděl.
        ('Fixtures', [(2, -126.523, -385.607, -108.02, .32), (11, 4.772, 20.139, 85.985, .86)]),
        # Na Knížecí north bus island, facing the boarding side.
        ('Terminal', [(10, 42.0078, -353.0768, 141.5407, .57)]),
    ):
        # Each seat has four or five flat timber slats with upward normals.
        solid = [m for m in read_pack(RES / f'{pack}.bytes') if m['mode'] == 'solid']
        slats = np.concatenate([m['positions'][m['normals'][:, 1] > .9999] for m in solid])
        for style, x, z, yaw, phase in seats:
            root = np.array([x, z])
            angle = math.radians(yaw)
            forward = np.array([math.sin(angle), math.cos(angle)])
            right = forward[::-1] * [1, -1]
            y, kind = ground.height(x, z)
            assert kind[0] == 2 and style in (2, 10, 11)
            # Ignore screw heads, brackets and posts. Read the actual seat height
            # over the local pavement, which slopes under these level benches.
            local = slats[:, [0, 2]] - root
            tops = slats[(abs(local @ right) > .84) & (abs(local @ right) < .89)
                         & (abs(local @ forward) < .28), 1] - y[0]
            tops = tops[(tops > .44) & (tops < .53)]
            assert len(tops) >= 16 and np.ptp(tops) < .001, (pack, root)
            shoes = sh.Polygon([root + a*forward + b*right
                                for a, b in ((.32,-.21), (.32,.21), (.73,.21), (.73,-.21))])
            faces = ground.tree.query(shoes, predicate='intersects')
            assert sh.union_all(ground.shapes[faces[ground.kinds[faces] == 2]]).covers(shoes)
            assert sh.contains(boxes, Point(root)).sum() == 1 and not sh.intersects(boxes, shoes).any()
            if style == 10:
                seat, = boxes[sh.contains(boxes, Point(root))]
                station, = [m for m in solid if m['name'] == 'Na Knížecí canopies solid']
                check_holdall(station, root, right, forward, y[0] + tops.mean(), seat)
            occupied = LineString([root, root+.73*forward])
            assert all(p.distance(occupied) > .98 for p in space)
            space.append(occupied)
            rows.append([style, 4, 1, 1, 0, float(tops.mean()), x, z, x, z, yaw, phase])


def place_seeded(road, base, clear):
    """The original 213 rows from the seeded random sequence (task 1-185 layout).

    Not used for the shipped table any more: the sequence depends on every
    collision box in Ground.bytes, and one moved box (8b51e3f) re-rolled it.
    `place()` reads the frozen rows from BaseRows.csv. Run `routes.py --reseed`
    only to study a new layout; its output moves every later index.
    """
    rng = random.Random(1483)
    rows, space = [], []
    sizes = [1.04, .966, 1.057, .989, 1.012, .95, 1.046, 1.002, 1.037, .974, 1.017, .966]

    def add(style, role, a, b, heading, start, speed=0):
        size = sizes[style] + rng.uniform(-.019, .019)
        build = (.932 if style % 2 else 1.03) + rng.uniform(-.034, .034)
        line = LineString([a, b]) if a != b else Point(a)
        assert clear.covers(line), f'Outside footway {a} {b}'
        assert all(box.distance(line) > .98 for box in space), f'Occupied footway {a} {b}'
        space.append(line)
        rows.append([style, role, size, build, speed, start, *a, *b, heading, rng.random()])

    def walk(style, a, b, start, speed):
        add(style, 0, a, b, 0, start, speed)

    def pause(style, a, heading):
        add(style, 1, a, a, heading, 0)

    def chat(first, second, a, b):
        heading = math.degrees(math.atan2(b[0]-a[0], b[1]-a[1]))
        add(first, 2, a, a, heading + 7, 0)
        add(second, 3, b, b, heading + 173, 0)

    # Anděl stop and the shops along Plzeňská. The camera can look either
    # way. Vary depth, orientation and pace instead of lining the kerb.
    walk(3, (-32.8,6.28), (-53,4.15), .119, 1.32)
    rows[-1][-1] = .527  # Near shopper at heel strike in the opening view.
    walk(6, (-65,8.3), (-6,14.45), .404, 1.52)
    walk(11, (-23,14.64), (-46,12.4), .136, 1.18)
    chat(0,7, (-18.3,10.74), (-17.1,11.22))
    chat(9,10, (-51.6,11.2), (-50.4,11.33))
    pause(2, (-37.6,8.15), 5)
    walk(8, (-68,5.31), (-54.4,6.8), .748, 1.22)
    walk(5, (2,8.45), (-7,9.33), .521, 1.07)
    walk(2, (-1.3,10.8), (-.74,30.2), .41, 1.48)
    pause(10, (1.04,6.79), 130)
    walk(1, (-50,-13.62), (-6,-8.86), .568, 1.38)
    walk(0, (-11,-11.19), (-53,-15.44), .821, 1.45)
    walk(4, (-54,-16.68), (-7,-12.18), .47, 1.05)
    chat(2,11, (-19.6,-15.55), (-18.48,-15.76))
    pause(8, (-32,-10.47), 18)
    walk(6, (-36.9,-18.73), (-33.17,-39.92), .157, 1.4)
    walk(7, (1.93,-16.65), (-2,-10.38), .193, 1.32)
    chat(4,1, (-3.84,-9.28), (-3.31,-10.47))
    walk(10, (-59.3,-15.48), (-79,-17.83), .312, 1.28)
    walk(3, (-78,-19.4), (-61,-17.04), .814, 1.34)
    walk(2, (-109,-3.14), (-83,.17), .67, 1.46)
    walk(5, (-68,8.22), (-103,3.96), .183, 1.17)
    walk(8, (-99,7.25), (-70,9.89), .871, 1.52)
    chat(9,6, (-78.19,1.62), (-77.07,1.88))
    pause(1, (-86.31,1.5), 162)

    # Build additional stretches from the mapped footways and the projected
    # edges of the main street. Reject spans through kiosk walls, trees, cars,
    # or other pedestrians. The suburbs thin out after the busy shopping area.
    proposals = []
    for obj in layer('roads')['features']:
        if not obj['tunnel'] and obj['detail'] in ('footway', 'sidewalk', 'pedestrian'):
            proposals.append(LineString(obj['xz']))
    for side in [-1, 1]:
        for width in [3.78, 4.32, 4.85, 5.4, 6.1, 7.3, 8.2, 9.5, 10.5, 12]:
            proposals.append(road.offset_curve(width * side))
    routes = []
    for trail in proposals:
        for part in sh.get_parts(base.intersection(trail)):
            if not isinstance(part, LineString) or part.length < 3:
                continue
            # Straighten only spans that remain on the footway.
            for i in range(math.ceil(part.length / 28)):
                a = part.interpolate(i*28 + .19)
                b = part.interpolate(min((i+1)*28, part.length) - .19)
                line = LineString([a, b])
                if line.length < 2 or not base.covers(line):
                    continue
                focus = line.interpolate(.5, normalized=True)
                if road.distance(focus) < 23:
                    routes.append((road.project(focus), line))

    random_stations = [124, 158, 218, 300, 358, 371, 490, 640, 870, 1230,
                       1438, 1530, 1910, 2153, 2514, 2690, 2920, 3171]
    random_stations += list(np.arange(104, 550, 11)) + list(np.arange(567, 1600, 29))
    random_stations += list(np.arange(1635, road.length, 47))
    for station in random_stations:
        available = []
        for distance, line in routes:
            if abs(distance-station) > 34:
                continue
            if any(box.distance(line) < 1.8 for box in space):
                continue
            weight = abs(distance-station) + 4*rng.random() + .45*road.distance(line)
            available.append((weight - .55*line.length, line))
        if not available:
            continue
        line = min(available, key=lambda p:p[0])[1]
        a, b = line.coords
        if rng.random() < .5:
            a, b = b, a
        style = rng.randrange(len(sizes))
        if line.length > 7 and rng.random() < .83:
            walk(style, a, b, rng.uniform(.09,.91), rng.uniform(1.1,1.54))
        elif station < 570 and rng.random() < .48:
            u = line.interpolate(.5*line.length - .62)
            v = line.interpolate(.5*line.length + .62)
            chat(style, (style+rng.randrange(1,12)) % 12, u.coords[0], v.coords[0])
        else:
            p = line.interpolate(.5, normalized=True)
            q = road.interpolate(road.project(p))
            heading = math.degrees(math.atan2(q.x-p.x, q.y-p.y)) + rng.uniform(-25,25)
            pause(style, p.coords[0], heading)

    # Append these local walks after the seeded selection to preserve the
    # existing residents. Keep each span on one side of its street.
    # Ostrovského and Stroupežnického around Ženské domovy.
    walk(1, (-102,-339.45), (-62,-331.42), .57, 1.31)
    walk(8, (-58,-345.22), (-90,-351.51), .83, 1.19)
    walk(4, (-45,-339.49), (-32,-337.53), .38, 1.45)
    walk(9, (-21.6,-384.7), (-28,-349.37), .74, 1.28)
    # Keep the walk west of the E1 stair wall near the north court.
    walk(3, (-38.8,-354.6), (-32.2,-386.5), .55, 1.52)
    walk(0, (-20.7,-389.8), (-16.45,-413.5), .24, 1.37)
    # Za Ženskými domovy, on the outside pavements of the paired roads.
    walk(2, (-82,-431.55), (-64,-427.63), .19, 1.18)
    walk(7, (-18,-433.96), (-38,-439.2), .73, 1.34)
    walk(6, (3,-413.4), (-5,-415.1), .47, 1.24)

    # Na Konvářce, across the hillside and around the hairpin.
    walk(10, (10,-1858.03), (-12,-1848.7), .63, 1.31)
    walk(6, (-56,-1904.36), (-74,-1874.57), .85, 1.46)
    # Continue south past the turn for Pod Děvínem.
    walk(3, (-23,-1968.7), (-15.5,-1993.9), .46, 1.18)
    walk(1, (-14,-2019.2), (-22,-1999.05), .48, 1.35)
    walk(9, (16,-2053.02), (0,-2027.88), .14, 1.51)
    walk(4, (23.5,-2083.3), (30.9,-2100.4), .39, 1.25)

    # Na Knížecí. Wait along the south-east side of each canopy, leaving
    # the central aisle open between the passengers and the benches.
    pause(1, (49.58,-390.44), 137)
    chat(8,11, (55.05,-386.07), (56.2,-385.56))
    pause(9, (62.87,-379.83), 154)

    pause(2, (39.11,-377.41), 145)
    pause(10, (44.6,-373.06), 126)
    chat(7,3, (52.44,-366.85), (53.54,-366.25))

    pause(4, (30.07,-365.94), 157)
    chat(0,5, (35.55,-361.59), (36.32,-360.52))
    pause(6, (48.86,-351.01), 131)
    pause(8, (57.48,-344.17), 145)

    # Tram platforms and the approach from the metro. Keep the two walks
    # on separate platforms, clear of the tracks and the waiting pair.
    chat(2,6, (79,-403.64), (77.8,-403.97))
    walk(4, (66,-396.1), (87,-391.5), .21, 1.29)
    walk(0, (106,-397.4), (86,-402), .46, 1.19)
    walk(10, (20,-402.65), (36,-399.13), .38, 1.38)

    # Three smaller waiting areas reached from Ostrovského. Allow space
    # both along the kerb and on the parallel walk behind the stop signs.
    pause(3, (20.15,-333.7), 327)
    chat(8,4, (45.82,-328.21), (44.52,-328.53))
    pause(7, (105.73,-317.43), 345)

    # Ženské domovy. Keep the centre path and the threshold clear, and
    # stagger the two long walks along the sides of the north court.
    walk(2, (-101.1,-356), (-98.4,-373.8), .42, 1.24)
    walk(5, (-56.4,-368.3), (-59.6,-348.7), .73, 1.36)
    walk(6, (-94,-376.9), (-79,-372.65), .47, 1.28)
    walk(11, (-74.6,-371.8), (-69.2,-371.1), .64, 1.12)
    pause(0, (-66.9,-371.76), 202)
    chat(8,3, (-60.2,-371.7), (-59,-371.06))

    # East pavement by E1 and the approach north of the E2 bend.
    walk(7, (-40.65,-351.2), (-37.7,-368.35), .78, 1.21)
    walk(1, (-29,-408), (-31.6,-392), .42, 1.37)
    # Radlická, just west of the first two benches. Leave the third seat clear.
    walk(4, (-133.07,-369), (-128.27,-383.85), .51, 1.27)
    seated(rows, space)
    # Face the control column of the diagonal Radlická locker from its apron.
    # The left fingertips meet the screen at 71 cm in both wardrobe meshes.
    x, z = -129.7792, -365.146
    customer = Point(x, z)
    assert clear.covers(customer) and sh.distance(customer, colliders()).min() >= .68
    assert all(p.distance(customer) > .98 for p in space)
    heading = 133.915
    angle = math.radians(heading)
    forward = np.array([math.sin(angle), math.cos(angle)])
    right = forward[::-1] * [1, -1]
    y = Ground().height(x, z)[0][0]
    panel = np.concatenate([m['positions'] for m in read_pack(RES / 'Terminal.bytes')
                            if 'Radlická' in m['name'] and m['mode'] == 'unlit'])
    delta = panel[:, [0, 2]] - [x, z]
    local = np.column_stack([delta @ right, panel[:, 1]-y, delta @ forward])
    # Check all four corners of the 100 × 67 mm display in the customer's
    # frame. The lit strokes on the display also have vertices in this area.
    for dx in (-.050, .050):
        for dy in (-.0335, .0335):
            corner = [-.156+dx, 1.212+dy, .710]
            assert np.count_nonzero(np.all(np.abs(local - corner) < .001, axis=1)) == 1, corner
    rows.append([6, 5, 1, 1, 0, 0, x, z, x, z, heading, .16])
    return rows


def appended():
    """Rows 213-222: three Ženské domovy rows, the five HillLife rows and the bench pair."""
    rows = []
    # Ženské domovy, Tools/Crowd/DomovyLife (tasks 185–187, 224–226): the
    # central court path to the main door and the E2 stair mouth. Appended
    # as literal rows so the 213 rows above keep their indices and the
    # random sequence that produced them.
    rows.append([9, 0, .9892, .9527, 1.24, .35, -80.2623, -353.4084, -76.7587, -372.8479, 0, .1517])
    rows.append([10, 0, 1.0094, 1.0363, 1.31, .6, -28.3878, -414.6797, -40.9983, -417.5155, 0, .4761])
    rows.append([7, 1, .9983, .8981, 0, 0, -41.3, -422.8, -41.3, -422.8, 53.3344, .5815])
    # HillLife follows Ženské domovy at 216–220. Keep the study CSV as the
    # source for these rows so regenerating either table cannot separate them.
    with HILL_ROWS.open(encoding='ascii', newline='') as f:
        assert f.readline().strip() == HEADER, HILL_ROWS
        hill = [[float(value) for value in row] for row in csv.reader(f)]
    assert len(hill) == 5 and all(len(row) == 12 for row in hill), HILL_ROWS
    rows.extend(hill)
    # The Radlická bench conversation (DomovyLife/Pavement, tasks 506-508)
    # follows the hill rows at 221-222.
    with PAIR_ROWS.open(encoding='ascii', newline='') as f:
        assert f.readline().strip() == HEADER, PAIR_ROWS
        pair = [[float(value) for value in row] for row in csv.reader(f)]
    assert len(pair) == 2 and all(len(row) == 12 for row in pair), PAIR_ROWS
    rows.extend(pair)
    return rows


def span(row):
    a, b = (row[6], row[7]), (row[8], row[9])
    return LineString([a, b]) if a != b else Point(a)


def frozen(clear):
    """The shipped original 213 rows, tested against today's clear pavement.

    Each walking, waiting or chatting span must lie on `clear` (the same rule
    add() applies) and keep 0.98 m from every other span, except the two
    speakers of a chat. Seated rows (role 4) and the locker customer are
    checked by seated() and place_seeded() against the baked furniture; here
    they only take part as neighbours, with the seat's leg space.
    """
    with BASE_ROWS.open(encoding='ascii', newline='') as f:
        assert f.readline().strip() == HEADER, BASE_ROWS
        rows = [[float(v) for v in row] for row in csv.reader(f)]
    assert len(rows) == BASE_COUNT and all(len(r) == 12 for r in rows), BASE_ROWS
    shapes = []
    for r in rows:
        if r[1] == 4:
            f = np.array([math.sin(math.radians(r[10])), math.cos(math.radians(r[10]))])
            shapes.append(LineString([(r[6], r[7]), tuple(np.array([r[6], r[7]]) + .73*f)]))
        else:
            shapes.append(span(r))
    for i, (r, g) in enumerate(zip(rows, shapes)):
        assert r[1] == 4 or clear.covers(g), f'BaseRows.csv row {i} is off the clear pavement {r[6:10]}'
    tree = sh.STRtree(shapes)
    for i, g in enumerate(shapes):
        for j in map(int, tree.query(g.buffer(.98))):
            if j > i and not (rows[i][1] in (2, 3) and rows[j][1] in (2, 3) and j == i + 1):
                assert g.distance(shapes[j]) >= .98, f'BaseRows.csv rows {i} and {j} are too close'
    return rows


def place(road, base, clear):
    """The production crowd: frozen original rows, then the appended rows."""
    return frozen(clear) + appended()


if __name__ == '__main__':
    network = surroundings()
    reseed = '--reseed' in sys.argv
    people = (place_seeded(*network) + appended()) if reseed else place(*network)
    output = RES.parent / 'Crowd/Promenades.csv'
    output.parent.mkdir(exist_ok=True)
    with output.open('w', encoding='ascii', newline='') as f:
        f.write(HEADER + '\n')
        for row in people:
            f.write(','.join(f'{v:.4f}'.rstrip('0').rstrip('.') for v in row)+'\n')
    print(f'Baked {len(people)} residents, {sum(p[1]==0 for p in people)} walking routes.')
