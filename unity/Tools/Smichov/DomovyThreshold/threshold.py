"""Measure the installed Stroupežnického entrance and its exterior route.

    python3 -I unity/Tools/Smichov/DomovyThreshold/threshold.py
    python3 -I unity/Tools/Smichov/DomovyThreshold/threshold.py --check

Writes cluster.json next to the checked-in evidence. Domovy/domovy.py is
responsible for the game mesh. All geometry is read from that generator,
the current Ground.bytes, and the pedestrian paths.
"""
import argparse
from collections import deque
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
sys.path.insert(0, str(HERE))
from geometry import RES  # noqa: E402
import domovy as D  # noqa: E402
from side_door import DOOR_H, HALF, JAMB, MAT_REACH  # noqa: E402

CLUSTER = HERE / 'cluster.json'
SOURCES = HERE / 'sources.json'
GROUP = HERE / 'stop-group.json'
PROMENADES = RES.parent / 'Crowd' / 'Promenades.csv'

# These are checks on the game model, with no statutory clearance claim.
WALK_CLEAR = .5
GROUP_CLEAR = 3.0
PANE_GAP = .08


# ---------------------------------------------------------------- inputs

def sources():
    return json.loads(SOURCES.read_text(encoding='utf-8'))


def node(role):
    hits = [n for n in sources()['nodes'] if n['role'] == role]
    assert len(hits) == 1, role
    return hits[0]


def promenades():
    with PROMENADES.open(encoding='utf-8', newline='') as f:
        return [(i + 2, sh.LineString([(float(r['x0']), float(r['z0'])), (float(r['x1']), float(r['z1']))]))
                for i, r in enumerate(csv.DictReader(f))]


def group():
    data = json.loads(GROUP.read_text(encoding='utf-8'))
    return sh.MultiPoint(data['people']), sh.MultiLineString(data['walks'])


# ---------------------------------------------------------------- survey

def survey(layer):
    """Rank the complex's long walls by how a pedestrian is received there.

    A wall is a public frontage when baked pavement runs along it within 1 m
    for most of its length. A door is a mapped entrance or a door the shell
    already draws. The weakest approach is the longest connected run of
    public frontage without any door, and within that run the wall closest
    to the mapped stop and recycling point from #221/#252.
    """
    body = layer.body
    doors = {b.face for b in layer.bays if b.kind == 'door'}
    main_face, _ = layer.entrance()
    doors.add(main_face.index)
    rows = []
    for f in body:
        u = np.linspace(.5, f.length - .5, max(3, int(f.length)))
        xz = np.array([f.xz(s, .8) for s in u])
        _, kind = layer.ground.height(xz[:, 0], xz[:, 1])
        public = float(np.mean(kind == 2))
        rows.append(dict(face=f.index, length=round(f.length, 2), public=round(public, 2),
                         door=f.index in doors, normal=[round(float(v), 3) for v in f.n]))
    # Frontages: consecutive long public walls facing the same way. Notches
    # under 3 m between them belong to the run; any other wall ends it.
    n = len(body)
    long_ = [i for i in range(n) if body[i].length >= 3]
    runs, current = [], []
    first = long_[0]
    # Start the scan just after a turn so no run wraps around the ring.
    for k in range(len(long_)):
        a, b = long_[k - 1], long_[k]
        if body[a].n @ body[b].n < .85:
            first = k
            break
    order = long_[first:] + long_[:first]
    for i in order:
        f = body[i]
        public = rows[i]['public'] >= .6
        if current and public and body[current[-1]].n @ f.n >= .85:
            # Include the notches between the previous wall and this one.
            j = (current[-1] + 1) % n
            while j != i:
                current.append(j)
                j = (j + 1) % n
            current.append(i)
            continue
        if current:
            runs.append(current)
        current = [i] if public else []
    if current:
        runs.append(current)
    scored = []
    for run in runs:
        length = sum(body[i].length for i in run)
        with_door = any(rows[i]['door'] for i in run)
        scored.append(dict(faces=sorted(run), length=round(length, 2), door=with_door))
    doorless = [r for r in scored if not r['door']]
    weakest = max(doorless, key=lambda r: r['length'])
    stop, bins = (sh.Point(node(r)['xz']) for r in ('bus stop W', 'recycling point'))
    long_walls = [i for i in weakest['faces'] if body[i].length >= 10]
    target = min(long_walls, key=lambda i: sh.LineString([body[i].a, body[i].b]).distance(stop)
                 + sh.LineString([body[i].a, body[i].b]).distance(bins))
    return dict(faces=rows, runs=sorted(scored, key=lambda r: -r['length']), weakest=weakest, face=target)


def address_evidence(layer, weakest):
    """The Stroupežnického address exists (RÚIAN via OSM) yet no wall facing that street has a door."""
    point = node('Stroupežnického address point')
    p = sh.Point(point['xz'])
    nearest = sorted((sh.LineString([f.a, f.b]).distance(p), f.index) for f in layer.body)[:3]
    return dict(node=point['id'], ruian=point['tags']['ref:ruian:addr'],
                inside_outline=bool(sh.Polygon([f.a for f in layer.body]).contains(p)),
                nearest_walls=[dict(face=i, distance=round(d, 2)) for d, i in nearest],
                street_walls_with_door=[i for i in weakest['faces'] if i in
                                        {b.face for b in layer.bays if b.kind == 'door'}])


# ---------------------------------------------------------------- placement

def ground_row(layer, face):
    """Ground-row window centres on this wall, as Layer.facades lays them out."""
    bays = [b for b in layer.bays if b.face == face.index and b.kind == 'sash']
    head = min(b.y1 for b in bays)
    row = [b for b in bays if b.y1 == head]
    centres = []
    for b in row:
        width = b.u1 - b.u0
        centres += [b.u0 + (i + .5) * width / b.modules for i in range(b.modules)]
    return sorted(centres)


def choose(layer, face):
    centres = ground_row(layer, face)
    people, walks = group()
    stop = np.array(node('bus stop W')['xz'])
    out = []
    for c in centres:
        if c - HALF - JAMB < .5 or c + HALF + JAMB > face.length - .5:
            continue
        door = sh.Point(face.xz(c, .3))
        to_group = min(door.distance(people), door.distance(walks))
        v = stop - face.xz(c, 0)
        facing = float(v @ face.n / np.linalg.norm(v))
        out.append(dict(u=round(c, 3), to_group=round(to_group, 2), to_stop=round(float(np.linalg.norm(v)), 2),
                        stop_cos=round(facing, 3), ok=to_group >= GROUP_CLEAR))
    pick = max((c for c in out if c['ok']), key=lambda c: (c['stop_cos'], -c['to_stop']))
    return pick, out


# ---------------------------------------------------------------- checks

def solids(batches):
    """All triangles except the flush threshold, as (n, 3, 3)."""
    return np.concatenate([b['positions'][b['indices']] for b in batches if 'threshold' not in b['name']])


def checks(layer, cluster, batches):
    f, u, g = cluster.face, cluster.u, cluster.ground
    out = {}
    tri = solids(batches)
    p = tri.reshape(-1, 3).astype(float)
    uu, dd = f.local(p[:, 0], p[:, 2])
    low = p[:, 1] < g + D.HEADROOM
    out['max_depth_below_2_5m'] = round(float(dd[low].max()), 4)
    out['min_depth'] = round(float(dd.min()), 4)
    # Clearance to the retained Domovy window glass on this wall: the other
    # ground-row windows beside it (1.22 m wide, Domovy WINDOW_WIDTH) and the
    # sills of the row above (head + 0.64 m, as Layer.facades).
    centres = ground_row(layer, f)
    others = [c for c in centres if abs(c - u) > .01]
    out['nearest_pane_gap'] = round(min(abs(c - u) - D.WINDOW_WIDTH / 2 for c in others) - HALF - JAMB, 3)
    bays = [b for b in layer.bays if b.face == f.index and b.kind == 'sash']
    second = min(b.y0 for b in bays if b.y0 > cluster.head) + .6 - .065
    out['gap_to_sill_above'] = round(second - (cluster.head + .15), 3)
    # Ground: decals 4–12 mm above the baked pavement; jambs start below it.
    mat = np.concatenate([b['positions'] for b in batches if 'threshold' in b['name']]).astype(float)
    y, kind = layer.ground.height(mat[:, 0], mat[:, 2])
    lift = mat[:, 1] - y
    out['threshold_lift_mm'] = [round(float(lift.min()) * 1000, 1), round(float(lift.max()) * 1000, 1)]
    out['threshold_on_pavement'] = bool((kind == 2).all())
    xs = np.linspace(u - HALF, u + HALF, 9)
    door_line = np.array([f.xz(s, .06) for s in xs])
    yy, kinds = layer.ground.height(door_line[:, 0], door_line[:, 1])
    out['sill_on_pavement'] = bool((kinds == 2).all())
    out['sill_line_fall_mm'] = round(float((yy.max() - yy.min()) * 1000), 1)
    out['sill_above_paving_mm'] = round(float((g - yy.min()) * 1000), 1)
    out['threshold_coverage_pct'] = round(100 * cluster.mat_laid / cluster.mat_area.area, 1)
    out['jamb_foot_below_ground'] = bool(p[:, 1].min() < yy.min())
    # Walkers: Promenades lines and the #252 group.
    footprint = sh.MultiPoint(p[:, [0, 2]][p[:, 1] < g + 2.2]).convex_hull
    near = [(round(line.distance(footprint), 3), row) for row, line in promenades()
            if line.distance(footprint) < 6]
    out['promenades_within_6m'] = sorted(near)
    out['min_walker_clearance'] = min((d for d, _ in near), default=None)
    people, walks = group()
    out['group_to_threshold'] = round(min(cluster.mat_area.distance(people), cluster.mat_area.distance(walks)), 2)
    out['group_to_solids'] = round(min(footprint.distance(people), footprint.distance(walks)), 2)
    return out


def access_route(layer, cluster):
    """Pavement-only walk from the threshold to the stop kerb, E2 and Ostrovského.

    A 0.25 m grid over baked pavement and setts (kinds 1 and 2) minus the
    PG01 obstacle boxes and the complex outline. Width is an estimate from
    the distance to the nearest blocked cell. Also measure grade over 2 m,
    individual height changes, and the distance between each landmark and
    the closest sampled patch of pavement wide enough to walk on.
    """
    sys.path.insert(0, str(HERE.parents[1] / 'Crowd'))
    import routes  # noqa: E402
    step = .25
    x0, x1, z0, z1 = -95., 0., -440., -340.
    xs = np.arange(x0, x1, step) + step / 2
    zs = np.arange(z0, z1, step) + step / 2
    X, Z = np.meshgrid(xs, zs)
    y, kind = layer.ground.height(X.ravel(), Z.ravel())
    walk = np.isin(kind, (1, 2)).reshape(X.shape)
    pts = sh.points(X.ravel(), Z.ravel())
    blocks = sh.union_all(np.concatenate([routes.colliders(), [sh.Polygon([f.a for f in layer.body])]]))
    sh.prepare(blocks)
    blocked = sh.intersects(blocks, pts).reshape(X.shape)
    free = walk & ~blocked
    from scipy import ndimage
    clear = ndimage.distance_transform_edt(free) * step
    ok = clear >= .45
    H = y.reshape(X.shape)

    aa, bb = np.where(ok)

    def cell(p):
        d = np.hypot(xs[bb] - p[0], zs[aa] - p[1])
        closest = d.argmin()
        return (int(aa[closest]), int(bb[closest])), float(d[closest])

    start, snap = cell(cluster.face.xz(cluster.u, .7))
    if snap > .25:
        raise ValueError('No clear paved approach at the Stroupežnického threshold')
    prev = {start: None}
    q = deque([start])
    while q:
        a, b = q.popleft()
        for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c = (a + da, b + db)
            if 0 <= c[0] < ok.shape[0] and 0 <= c[1] < ok.shape[1] and ok[c] and c not in prev:
                prev[c] = (a, b)
                q.append(c)
    targets = {'stop W kerb strip': (-18.3, node('bus stop W')['xz'][1]),
               'E2 mouth': node('E2 subway entrance')['xz'],
               'E1 mouth': node('E1 subway entrance')['xz'],
               'main entrance (north court)': tuple(node('main entrance')['xz'])}
    out = {}
    for name, p in targets.items():
        c, snap = cell(p)
        if snap > 1.5 or c not in prev:
            out[name] = None
            continue
        path = []
        while c is not None:
            path.append(c)
            c = prev[c]
        path = path[::-1]
        xy = np.array([[xs[b], zs[a]] for a, b in path])
        h = np.array([H[a, b] for a, b in path])
        seg = np.hypot(*np.diff(xy, axis=0).T)
        # Grade over 2 m windows (8 cells) to ignore triangle seams.
        k = 8
        grades = np.abs(h[k:] - h[:-k]) / np.maximum(np.cumsum(np.r_[0, seg])[k:] -
                                                    np.cumsum(np.r_[0, seg])[:-k], 1e-6)
        # Widest route: the largest clear width at which the two ends stay connected.
        widest = None
        for r in np.arange(1.5, .44, -.05):
            labels, _ = ndimage.label(clear >= r)
            if labels[start] and labels[start] == labels[path[-1]]:
                widest = round(float(2 * r), 2)
                break
        out[name] = dict(length=round(float(seg.sum()), 1), widest_route_clear_width=widest,
                         steepest_grade_pct=round(float(grades.max() * 100), 1) if len(grades) else 0.,
                         max_rise_per_cell_mm=round(float(np.abs(np.diff(h)).max(initial=0)) * 1000, 1),
                         target_snap_m=round(snap, 2))
    return out


def nearest_lowered_kerb(cluster):
    specs = json.loads((HERE.parent / 'KerbRamps' / 'ramps.json').read_text(encoding='utf-8'))
    centre = cluster.face.xz(cluster.u)
    fitted = ((float(np.linalg.norm(centre - (r['x'], r['z']))), r['node'])
              for site in specs['sites'] if site['chosen'] for r in site['ramps'] if r['usable'])
    distance, node_id = min(fitted)
    return dict(node=node_id, distance_m=round(distance, 1))


def generate():
    _, layer = D.generate()
    found = survey(layer)
    face = layer.body[found['face']]
    pick, candidates = choose(layer, face)
    cluster = layer.side_door
    if face != cluster.face or abs(pick['u'] - cluster.u) >= .01:
        raise ValueError('Recheck the evidence for the Stroupežnického sash slot')
    batches = cluster.batches()
    return dict(
        survey=found, address=address_evidence(layer, found['weakest']),
        candidates=candidates, chosen=pick,
        cluster=dict(face=face.index, u=round(cluster.u, 3), ground=round(cluster.ground, 3),
                     opening_width=2 * HALF, head=round(cluster.head, 3),
                     door_head=round(cluster.ground + DOOR_H, 3),
                     lamp_anchor=np.round(cluster.anchor, 3).tolist(),
                     threshold_m2=round(cluster.mat_laid, 2),
                     triangles={b['name']: len(b['indices']) for b in batches}),
        checks=checks(layer, cluster, batches), access=access_route(layer, cluster),
        nearest_lowered_kerb=nearest_lowered_kerb(cluster)), layer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result, _ = generate()
    text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
    if args.check:
        if text != CLUSTER.read_text(encoding='utf-8'):
            raise SystemExit('Rebuild ' + str(CLUSTER))
        print('Current Stroupežnického fit and route checks')
    else:
        CLUSTER.write_text(text, encoding='utf-8')
        print(json.dumps(result['checks'], ensure_ascii=False))


if __name__ == '__main__':
    main()
