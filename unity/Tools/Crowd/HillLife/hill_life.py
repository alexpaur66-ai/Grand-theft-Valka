"""Hill life (tasks 215-217): extra residents for Na Konvářce and Pod Děvínem.

Reads the baked district and the shipped Promenades.csv without changing them.
Writes, in this folder:
  gaps.csv      empty walks on the hill, measured on the clear pavement
  HillLife.csv  stable rows in the Promenades.csv format, to append at the end
  report.json   placement evidence, scratch replay and draw cost
Run with --check to rebuild in memory and compare all three byte for byte.

Coordinates are metres, +X east, +Z north, as Promenades.csv. Map sources and
attribution follow Tools/Smichov/data/SOURCES.md (OpenStreetMap contributors,
ODbL 1.0). The routines, poses and groupings are artistic choices.
"""
import csv
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh
import shapely.ops  # noqa: F401
from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / 'Smichov'))
import routes  # noqa: E402  (shared crowd generator, read only)
from Domovy.domovy import Ground, read_pack  # noqa: E402
from geometry import RES  # noqa: E402
from surfaces import layer  # noqa: E402

HEADER = 'style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase'
CROWD = RES.parent / 'Crowd'
FLAT_DOOR = (21.80, -2068.60)              # DistrictDirectory garden flat arrival
GT_STATION = 2542.0                        # parked GT kerb space on Pod Děvínem (route metres)
BODY = .23                                 # StreetLife body radius used in the bench study
CANOPY = .50                               # Umbrellas.Radius
SPACING = .98                              # routes.add: gap to every other resident span
EMPTY = 15.0                               # a pavement cell this far from anyone is empty
HILL_FROM = 2075.0                         # route metres: foot of the Na Konvářce climb


def hill_area():
    """Na Konvářce from the foot of the climb, Pod Děvínem and the south continuation."""
    road = LineString(routes.samples()[:, [1, 3]])
    climb = sh.ops.substring(road, HILL_FROM, road.length)
    return sh.union(climb.buffer(49, quad_segs=8), sh.box(-40, -2110, 50, -1950))


HILL = None


def fmt(v):
    return f'{v:.4f}'.rstrip('0').rstrip('.')


def load_rows(path=CROWD / 'Promenades.csv'):
    with open(path, newline='') as f:
        r = csv.reader(f)
        assert ','.join(next(r)) == HEADER
        return [[float(v) for v in row] for row in r]


def span(row):
    a, b = (row[6], row[7]), (row[8], row[9])
    return LineString([a, b]) if a != b else Point(a)


def walk_steps():
    with open(RES / 'WalkSteps.csv', newline='') as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        x, z, w, h, yaw = (float(r[k]) for k in ('x', 'z', 'halfWidth', 'halfLength', 'yaw'))
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        pts = [(x + c*u + s*v, z - s*u + c*v) for u, v in ((-w, -h), (w, -h), (w, h), (-w, h))]
        out.append(sh.Polygon(pts))
    return np.array(out)


def gaps(clear, people):
    """Grid the clear hill pavement at 2 m and group cells far from every resident."""
    area = clear.intersection(HILL)
    x0, z0, x1, z1 = HILL.bounds
    xs, zs = np.meshgrid(np.arange(math.floor(x0), x1, 2.), np.arange(math.floor(z0), z1, 2.))
    pts = sh.points(xs.ravel(), zs.ravel())
    pts = pts[sh.covers(area, pts)]
    lines = [span(r) for r in people]
    d = np.min([sh.distance(pts, l) for l in lines], axis=0)
    empty = pts[d >= EMPTY]
    blobs = sh.get_parts(sh.union_all(sh.buffer(empty, 1.5, quad_segs=2)))
    road = LineString(routes.samples()[:, [1, 3]]) if hasattr(routes, 'samples') else None
    out = []
    for g in blobs:
        inside = empty[sh.covers(g, empty)]
        if len(inside) < 6:
            continue
        c = g.centroid
        far = float(d[sh.covers(g, pts)].max())
        out.append(dict(cells=len(inside), area_m2=4.0*len(inside), x=round(c.x, 2), z=round(c.y, 2),
                        route_m=round(road.project(c), 1), farthest_resident_m=round(far, 1), shape=g))
    out.sort(key=lambda g: -g['cells'])
    for i, g in enumerate(out, 1):
        g['rank'] = i
    return out


def candidates(base, clear):
    """Straight spans on mapped footways and road-parallel pavement, as routes.py."""
    road = LineString(routes.samples()[:, [1, 3]])
    proposals = [LineString(o['xz']) for o in layer('roads')['features']
                 if not o['tunnel'] and o['detail'] in ('footway', 'sidewalk', 'pedestrian')]
    for side in (-1, 1):
        for width in (3.78, 4.32, 4.85, 5.4, 6.1, 7.3, 8.2, 9.5):
            proposals.append(road.offset_curve(width*side))
    out = []
    for trail in proposals:
        for part in sh.get_parts(clear.intersection(trail).intersection(HILL)):
            if not isinstance(part, LineString) or part.length < 6:
                continue
            for i in range(math.ceil(part.length/22)):
                a = part.interpolate(i*22 + .19)
                b = part.interpolate(min((i+1)*22, part.length) - .19)
                line = LineString([a, b])
                if line.length >= 6 and clear.covers(line):
                    out.append(line)
    return road, out


def profile(ground, line, step=.25):
    n = max(2, int(line.length/step) + 1)
    p = [line.interpolate(t, normalized=True) for t in np.linspace(0, 1, n)]
    y, kind = ground.height([q.x for q in p], [q.y for q in p])
    return y, kind


def near_gap(geom, holes, reach=12.0):
    return any(h['shape'].distance(geom) < reach for h in holes)


def place(base, clear):
    ground = Ground()
    people = load_rows()
    taken = [span(r) for r in people]
    steps = walk_steps()
    blocks = routes.colliders()
    road, spans = candidates(base, clear)
    gt = road.interpolate(GT_STATION)
    door = Point(FLAT_DOOR)
    holes = gaps(clear, people)
    rows, notes = [], []

    def free(line, extra=()):
        return (all(l.distance(line) > SPACING for l in taken + list(extra))
                and line.distance(door) >= 4 and line.distance(gt) >= 6
                and not any(sh.intersects(steps, line.buffer(BODY))))

    def add(style, role, a, b, heading, start, speed, phase, why):
        line = LineString([a, b]) if a != b else Point(a)
        assert clear.covers(line), why
        assert free(line), why
        taken.append(line)
        sizes = [1.04, .966, 1.057, .989, 1.012, .95, 1.046, 1.002, 1.037, .974, 1.017, .966]
        rows.append([style, role, sizes[style], .932 if style % 2 else 1.03, speed, start,
                     *a, *b, heading, phase])
        notes.append(why)

    # 1. A climb that uses the rise: the steepest walkable span in the largest gap.
    best = None
    for line in spans:
        if not free(line) or not near_gap(line, holes[:3]):
            continue
        y, kind = profile(ground, line)
        if np.any(kind < 0) or np.any(kind == 0):
            continue                      # off the baked surface or on asphalt
        jump = np.abs(np.diff(y)).max()
        grade = abs(y[-1]-y[0]) / line.length
        if jump > .06 or grade > .14:
            continue
        score = abs(y[-1]-y[0])
        if best is None or score > best[0]:
            best = (score, line, grade, jump)
    assert best, 'no climbing span'
    _, line, grade, jump = best
    (a, b) = line.coords
    ya, yb = ground.height([a[0], b[0]], [a[1], b[1]])[0]
    if ya > yb:                            # start at the top, so the first view is a descent
        a, b = b, a
    a, b = tuple(round(v, 2) for v in a), tuple(round(v, 2) for v in b)
    add(5, 0, a, b, 0, .31, 1.08, .413,
        f'rise walk {line.length:.1f} m, {abs(yb-ya):.2f} m height, grade {grade*100:.1f}%, '
        f'largest 25 cm step {jump*100:.1f} cm')

    # 2. An overlook: a pause facing the biggest drop that is open in plan.
    best = None
    for line in spans:
        for t in np.linspace(.15, .85, 8):
            p = line.interpolate(t, normalized=True)
            if not near_gap(p, holes[:6]) or not free(p, ()):
                continue
            y0 = ground.height([p.x], [p.y])[0][0]
            for hd in range(0, 360, 10):
                r = math.radians(hd)
                ray = LineString([(p.x, p.y), (p.x+30*math.sin(r), p.y+30*math.cos(r))])
                if sh.intersects(blocks, ray.buffer(.3)).any():
                    continue
                far = ray.interpolate(25)
                y1 = ground.height([far.x], [far.y])[0][0]
                if not np.isfinite(y1):
                    continue
                drop = y0 - y1
                if best is None or drop > best[0]:
                    best = (drop, p, hd)
    assert best and best[0] > 1.5, 'no open overlook'
    drop, p, hd = best
    add(9, 1, (round(p.x, 2), round(p.y, 2)), (round(p.x, 2), round(p.y, 2)), hd, 0, 0, .684,
        f'overlook pause, ground falls {drop:.1f} m over 25 m ahead, plan ray clear for 30 m')

    # 3. A pair at a garden opening from the Konvářce planting survey.
    pas = json.loads((HERE.parents[1] / 'Smichov/Konvarce/passable.json').read_text())
    best = None
    for o in pas['openings']:
        if o['clear_m'] is None or o['clear_m'] < 1.4:
            continue
        mid = road.interpolate(sum(o['stations'])/2)
        for side in (-1, 1):
            for off in (3.0, 3.6, 4.2, 4.8, 5.4):
                q = road.interpolate(road.project(mid))
                tan = road.interpolate(road.project(mid)+.5)
                dx, dz = tan.x-q.x, tan.y-q.y
                L = math.hypot(dx, dz)
                nx, nz = -dz/L*side, dx/L*side
                c = (q.x+nx*off, q.y+nz*off)
                u = (c[0]-dx/L*.62, c[1]-dz/L*.62)
                v = (c[0]+dx/L*.62, c[1]+dz/L*.62)
                pair = [Point(u), Point(v)]
                if not all(clear.covers(x) and free(x) for x in pair):
                    continue
                # Leave a 0.9 m passage for the player beside the pair.
                width = clear.intersection(LineString([(c[0]-nx*3, c[1]-nz*3), (c[0]+nx*3, c[1]+nz*3)])).length
                if width < 2*BODY + .9 + .5:
                    continue
                score = o['clear_m'] - abs(off-4.2)
                if best is None or score > best[0]:
                    best = (score, u, v, o, width)
    assert best, 'no garden opening pair'
    _, u, v, o, width = best
    u = tuple(round(t, 2) for t in u)
    v = tuple(round(t, 2) for t in v)
    hd = math.degrees(math.atan2(v[0]-u[0], v[1]-u[1]))
    why = (f"pair by the {o['side']} garden opening at route {o['stations'][0]:.1f}-{o['stations'][1]:.1f} m "
           f"({o['clear_m']} m clear), pavement {width:.1f} m wide across the pair")
    add(2, 2, u, u, round(hd+7, 2), 0, 0, .227, why)
    taken.pop()
    add(10, 3, v, v, round(hd+173, 2), 0, 0, .771, why)

    # 4. A second climber towards Pod Děvínem in the next gap, on another span.
    best = None
    for line in spans:
        if not free(line) or not near_gap(line, holes[1:6]):
            continue
        if line.distance(span(rows[0])) < 20:
            continue
        y, kind = profile(ground, line)
        if np.any(kind < 0) or np.any(kind == 0):
            continue
        jump = np.abs(np.diff(y)).max()
        grade = abs(y[-1]-y[0]) / line.length
        if jump > .06 or grade > .14:
            continue
        if best is None or line.length > best[0]:
            best = (line.length, line, grade, jump, abs(y[-1]-y[0]))
    assert best, 'no second span'
    _, line, grade, jump, rise = best
    a, b = (tuple(round(v, 2) for v in c) for c in line.coords)
    add(7, 0, a, b, 0, .66, 1.26, .058,
        f'second climb {line.length:.1f} m, {rise:.2f} m height, grade {grade*100:.1f}%, '
        f'largest 25 cm step {jump*100:.1f} cm')
    return rows, notes, holes, ground, people, blocks


def replay(rows, people, ground, seconds=240.0, hz=30):
    """Scratch ping-pong replay: walkers at their pace without yielding, as an upper bound."""
    allrows = people + rows
    new = range(len(people), len(allrows))
    near = [i for i, r in enumerate(allrows)
            if min(span(r).distance(span(allrows[j])) for j in new) < 60]

    def pos(r, t):
        a, b = np.array(r[6:8]), np.array(r[8:10])
        L = np.linalg.norm(b-a)
        if r[1] != 0 or L == 0:
            return a
        s = (r[5]*L + r[4]*t) % (2*L)
        s = s if s <= L else 2*L - s
        return a + (b-a)/L*s
    minpair, rise, sink = 99.0, 0.0, 0.0
    prev = {}
    for k in range(int(seconds*hz)):
        t = k/hz
        P = {i: pos(allrows[i], t) for i in near}
        for i in new:
            for j in near:
                if j != i and not (allrows[i][1] in (2, 3) and allrows[j][1] in (2, 3) and abs(i-j) == 1):
                    minpair = min(minpair, float(np.linalg.norm(P[i]-P[j])))
        if k % 3 == 0:
            for i in new:
                if allrows[i][1] == 0:
                    y = ground.height([P[i][0]], [P[i][1]])[0][0]
                    assert np.isfinite(y), 'walker left the baked surface'
                    if i in prev:
                        rise = max(rise, abs(y-prev[i]))
                    prev[i] = y
    return dict(seconds=seconds, hz=hz, residents_in_range=len(near),
                min_body_gap_m=round(minpair - 2*BODY, 3), max_ground_change_per_0_1s_m=round(rise, 3))


def draw_cost(rows):
    pack = read_pack(CROWD / 'Residents.bytes')
    tris = {}
    for m in pack:
        _, style, lod = m['name'].split()
        tris.setdefault(int(style), {})[lod] = m['ni']//3
    near = sum(max(tris[int(r[0])].values()) for r in rows)
    far = sum(min(tris[int(r[0])].values()) for r in rows)
    return dict(skinned_renderers=len(rows), umbrellas_when_wet=sum(r[1] in (0, 1) for r in rows),
                triangles_all_near=near, triangles_all_far=far,
                umbrella_triangles_near_far=[2550, 136],
                note='one SkinnedMeshRenderer per resident (StreetCrowd); umbrella counts from Crowd/README.md')


def build():
    global HILL
    HILL = hill_area()
    road, base, clear = routes.surroundings()
    rows, notes, holes, ground, people, blocks = place(base, clear)
    canopy = [round(float(sh.distance(blocks, span(r)).min()), 3) for r in rows]
    for r, c in zip(rows, canopy):
        if r[1] in (0, 1):
            assert c >= CANOPY + .05, 'umbrella canopy would touch an obstacle box'
    steps = walk_steps()
    door = Point(FLAT_DOOR)
    gt = road.interpolate(GT_STATION)
    others = [span(r) for r in people]
    rep = dict(base_rows=len(people), added=len(rows), first_new_index=len(people),
               rows=[dict(index=len(people)+i, why=n, nearest_box_m=c,
                          route_m=round(road.project(span(r).centroid), 1),
                          from_route_centre_m=round(road.distance(span(r)), 2),
                          nearest_resident_m=round(min(o.distance(span(r)) for o in others), 2),
                          nearest_step_m=round(float(sh.distance(steps, span(r)).min()), 2),
                          from_flat_door_m=round(door.distance(span(r)), 1),
                          from_parked_gt_m=round(gt.distance(span(r)), 1))
                     for i, (r, n, c) in enumerate(zip(rows, notes, canopy))],
               flat_door=FLAT_DOOR, gt_station_m=GT_STATION,
               replay=replay(rows, people, ground), draw=draw_cost(rows))
    g = io.StringIO()
    g.write('rank,cells,area_m2,x,z,route_m,farthest_resident_m,nearest_new_row_m\n')
    for h in holes:
        new = min(h['shape'].distance(span(r)) for r in rows)
        g.write(f"{h['rank']},{h['cells']},{h['area_m2']:.0f},{h['x']},{h['z']},{h['route_m']},"
                f"{h['farthest_resident_m']},{new:.1f}\n")
    c = io.StringIO()
    c.write(HEADER + '\n')
    for r in rows:
        c.write(','.join(fmt(v) for v in r) + '\n')
    return {'gaps.csv': g.getvalue(), 'HillLife.csv': c.getvalue(),
            'report.json': json.dumps(rep, indent=1, ensure_ascii=False) + '\n'}


if __name__ == '__main__':
    out = build()
    if '--check' in sys.argv:
        stale = [n for n, t in out.items() if (HERE/n).read_text() != t]
        assert not stale, f'stale: {stale}'
        print('HillLife outputs are current')
    else:
        for n, t in out.items():
            (HERE/n).write_text(t)
        print(out['HillLife.csv'])
