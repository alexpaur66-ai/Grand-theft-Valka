"""Ženské domovy street edge: find the weakest public approach and fit one
entrance cluster there (Astra tasks 308–310).

    python3 -I unity/Tools/Smichov/DomovyThreshold/threshold.py          # write the pack and cluster.json
    python3 -I unity/Tools/Smichov/DomovyThreshold/threshold.py --check  # rebuild and compare both

Writes only inside this folder: DomovyThreshold.bytes (PD01) and
cluster.json. Reads the committed Resources/Smichov packs, Ground.bytes,
Crowd/Promenades.csv, sources.json (OSM, ODbL 1.0), stop-group.json (#252)
and the Domovy generator, which it imports but does not change.

The cluster needs a hole in the Domovy plaster. recipe.py applies that edit
to a scratch copy of Domovy/domovy.py and measures it. Positions on the wall
come from the game shell; every size, colour and the existence of the door
itself are estimates. See README.md.
"""
import argparse
from collections import deque
import csv
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
sys.path.insert(0, str(HERE))
from geometry import RES, write_pack  # noqa: E402
from buildings import tint  # noqa: E402
import domovy as D  # noqa: E402
import portal as P  # noqa: E402

PACK = HERE / 'DomovyThreshold.bytes'
CLUSTER = HERE / 'cluster.json'
SOURCES = HERE / 'sources.json'
GROUP = HERE / 'stop-group.json'
PROMENADES = RES.parent / 'Crowd' / 'Promenades.csv'

# ---------------------------------------------------------------- estimates
HALF = .90            # half of the clear opening (1.80 m), replaces one ground-row window
JAMB = .24            # stone jamb width, as the Domovy door surrounds
FRONT = P.FRONT       # stone face .155 m, inside Domovy's 0.16 m below head height
BACKING = .045        # dark vestibule plane behind the glass
GLASS_D = .065        # door and transom glass
FRAME_D0, FRAME_D1 = .05, .09
DOOR_H = 2.30         # door head above the threshold
LINTEL_H = .20        # stone lintel between the door and the transom light
FRAME_W, STILE_W = .07, .10
KICK_H = .30
LAMP_HALF, LAMP_D0, LAMP_D1, LAMP_T = .36, .095, .145, .02
LAMP_LUMENS = 800.    # assumed downlight output for the illuminance check
MAT_EXTRA, MAT_REACH = .30, 1.60
WALK_CLEAR = .5       # Domovy README: walks stay more than 0.5 m clear
GROUP_CLEAR = 3.0     # keep the threshold away from the #252 waiting group
PANE_GAP = .08        # stone edge to the nearest retained window glass
VESTIBULE = '1d2124'

STONE, JOINT = P.STONE, P.JOINT
FRAME, STEEL = P.DOOR_FRAME, P.STEEL
WARM = 'fff1d6'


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
    return sorted(centres), min(b.y0 for b in row) + .78, head - .2


def choose(layer, face):
    centres, sill, head = ground_row(layer, face)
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
    return pick, out, sill, head


# ---------------------------------------------------------------- geometry

class Cluster:
    def __init__(self, layer, face, u, sill, head):
        self.layer, self.face, self.u, self.head = layer, face, u, head
        y, kind = layer.ground.height([face.xz(u, .3)[0]], [face.xz(u, .3)[1]])
        assert kind[0] == 2, 'The door must open onto baked pavement'
        self.ground = float(y[0])
        self.stone = D.Mesh('DomovyThreshold · stone', 'Smichov/FacadeLime')
        self.glass = D.Mesh('DomovyThreshold · glazing', 'Smichov/FacadeBays', .38, .045)
        self.metal = D.Mesh('DomovyThreshold · metal', '', .42, .55)
        self.lamp = D.Mesh('DomovyThreshold · lamp', '')
        self.paving = D.Mesh('DomovyThreshold · threshold', 'Smichov/Setts', .1)
        self.report = {}

    def build(self):
        f, u, g = self.face, self.u, self.ground
        a, b = u - HALF, u + HALF
        top = self.head
        foot = g - .05
        # Stone surround: two jambs and a head band at the old window head.
        for u0, u1 in ((a - JAMB, a), (b, b + JAMB)):
            P._part(self.stone, f, u0, u1, foot, top + .15, 0., FRONT, STONE)
        D.box(self.stone, f, a, b, top, top + .15, 0., FRONT, STONE)
        # Base course: a darker stone plinth on each jamb, 0.35 m high.
        for u0, u1 in ((a - JAMB - .005, a), (b, b + JAMB + .005)):
            D.box(self.stone, f, u0, u1, foot, g + .35, FRONT, FRONT + .004, tint(JOINT, .95))
        # Lintel between door and transom.
        lintel0 = g + DOOR_H
        D.box(self.stone, f, a, b, lintel0, lintel0 + LINTEL_H, BACKING, FRONT, STONE)
        # Dark vestibule behind all glass.
        D.rect(self.metal, f, a, b, foot, top, BACKING, VESTIBULE)
        uv = P._glass_uv()
        # Door: outer frame, centre stile, two leaves, kick plates, pulls.
        self.frame(a, b, g, lintel0, centre=True)
        mid = u
        for l0, l1 in ((a + FRAME_W, mid - STILE_W / 2), (mid + STILE_W / 2, b - FRAME_W)):
            D.rect(self.glass, f, l0, l1, g + KICK_H, lintel0 - FRAME_W, GLASS_D, 'ffffff', uv)
            D.box(self.metal, f, l0, l1, g + .005, g + KICK_H, FRAME_D0, FRAME_D1 - .01, STEEL)
        for side in (-1, 1):
            c = mid + side * (STILE_W / 2 + .09)
            D.box(self.metal, f, c - .016, c + .016, g + .85, g + 1.95, FRAME_D1, FRAME_D1 + .045, STEEL)
        # Call panel on the north frame, inside the reveal.
        D.box(self.metal, f, b - FRAME_W - .14, b - FRAME_W - .02, g + 1.15, g + 1.45, FRAME_D1,
              FRAME_D1 + .012, STEEL)
        # Transom light: three panes up to the old window head.
        t0 = lintel0 + LINTEL_H
        self.frame(a, b, t0, top, centre=False)
        third = (b - a - 2 * FRAME_W) / 3
        for i in range(3):
            l0 = a + FRAME_W + i * third + (STILE_W / 2 if i else 0)
            l1 = a + FRAME_W + (i + 1) * third - (STILE_W / 2 if i < 2 else 0)
            D.rect(self.glass, f, l0, l1, t0 + FRAME_W, top - FRAME_W, GLASS_D, 'ffffff', uv)
            if i < 2:
                m = a + FRAME_W + (i + 1) * third
                D.box(self.metal, f, m - STILE_W / 2, m + STILE_W / 2, t0, top, FRAME_D0, FRAME_D1, FRAME)
        # Downlight diffuser under the lintel soffit, lighting-ready anchor.
        D.box(self.lamp, f, u - LAMP_HALF, u + LAMP_HALF, lintel0 - LAMP_T, lintel0, LAMP_D0, LAMP_D1,
              WARM, under=WARM)
        self.anchor = [round(v, 3) for v in f.at(u, lintel0 - LAMP_T, (LAMP_D0 + LAMP_D1) / 2)]
        # Flush sett threshold on the pavement in front.
        self.mat(a - MAT_EXTRA, b + MAT_EXTRA, MAT_REACH)
        self.report.update(u=round(u, 3), ground=round(g, 3), opening=[round(a, 3), round(b, 3)],
                           head=round(top, 3), door_head=round(lintel0, 3), lamp_anchor=self.anchor)
        meshes = [self.stone, self.glass, self.metal, self.lamp, self.paving]
        self.report['triangles'] = {m.name: m.triangles() for m in meshes}
        return [dict(m.export(), mode='solid') for m in meshes if m.triangles()]

    def frame(self, a, b, y0, y1, centre):
        f = self.face
        for u0, u1 in ((a, a + FRAME_W), (b - FRAME_W, b)):
            D.box(self.metal, f, u0, u1, y0, y1, FRAME_D0, FRAME_D1, FRAME)
        D.box(self.metal, f, a + FRAME_W, b - FRAME_W, y1 - FRAME_W, y1, FRAME_D0, FRAME_D1, FRAME)
        if centre:
            D.box(self.metal, f, self.u - STILE_W / 2, self.u + STILE_W / 2, y0, y1 - FRAME_W,
                  FRAME_D0, FRAME_D1, FRAME)
        else:
            D.box(self.metal, f, a + FRAME_W, b - FRAME_W, y0, y0 + FRAME_W, FRAME_D0, FRAME_D1, FRAME)

    def mat(self, u0, u1, reach):
        """As Layer.mat: setts laid flush (6 mm) on the baked pavement only."""
        f, ground = self.face, self.layer.ground
        area = sh.Polygon([f.xz(u0, .02), f.xz(u1, .02), f.xz(u1, reach), f.xz(u0, reach)])
        laid = 0.
        for i in sorted(ground.tree.query(area, predicate='intersects')):
            if ground.kinds[i] != 2:
                continue
            piece = ground.shapes[i].intersection(area)
            a, b, c = ground.tris[i]
            n = np.cross(b - a, c - a)
            for part in getattr(piece, 'geoms', [piece]):
                if part.geom_type != 'Polygon' or part.area < 1e-4:
                    continue
                xz = np.asarray(sh.orient_polygons(part).exterior.coords)[:-1]
                y = a[1] - (n[0] * (xz[:, 0] - a[0]) + n[2] * (xz[:, 1] - a[2])) / n[1] + D.FLUSH
                self.paving.polygon(np.column_stack([xz[:, 0], y, xz[:, 1]]), (214, 210, 202), xz / 2.85,
                                    facing=(0, 1, 0))
                laid += part.area
        self.report['threshold m²'] = round(laid, 2)
        self.mat_area = area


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
    centres, _, _ = ground_row(layer, f)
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
    yy, _ = layer.ground.height(door_line[:, 0], door_line[:, 1])
    out['sill_line_fall_mm'] = round(float((yy.max() - yy.min()) * 1000), 1)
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
    PG01 obstacle boxes and building outlines. A cell is passable when it is
    at least 0.45 m from anything not walkable, so the route keeps 0.9 m of
    clear width. Reports the shortest such route's length and steepest grade
    over 2 m, and the widest clear width at which any route still connects.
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

    def cell(p):
        i, j = int((p[1] - z0) / step), int((p[0] - x0) / step)
        best = None
        for di in range(-20, 21):
            for dj in range(-20, 21):
                a, b = i + di, j + dj
                if 0 <= a < ok.shape[0] and 0 <= b < ok.shape[1] and ok[a, b]:
                    d = di * di + dj * dj
                    if best is None or d < best[0]:
                        best = (d, (a, b))
        return None if best is None else best[1]

    start = cell(cluster.face.xz(cluster.u, .7))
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
        c = cell(p)
        if c is None or c not in prev:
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
                         steepest_grade_pct=round(float(grades.max() * 100), 1) if len(grades) else 0.)
    return out


def illuminance(cluster):
    """Direct illuminance on the threshold from the lintel downlight.

    Assumes a Lambertian downward emitter of LAMP_LUMENS (I0 = Φ/π cd).
    Illustrates the lighting hook; not a measured fitting.
    """
    f = cluster.face
    src = np.array(cluster.anchor, float)
    i0 = LAMP_LUMENS / math.pi
    rows = {}
    for reach in (.3, 1.0, 1.6):
        vals = []
        for s in np.linspace(cluster.u - HALF, cluster.u + HALF, 7):
            x, z = f.xz(s, reach)
            y, _ = cluster.layer.ground.height([x], [z])
            v = np.array([x, float(y[0]), z]) - src
            r = np.linalg.norm(v)
            cos = -v[1] / r
            vals.append(i0 * cos * cos / (r * r))
        rows[f'{reach:.1f} m'] = [round(min(vals), 1), round(max(vals), 1)]
    return rows


def read_views(layer, cluster, batches, cfg):
    """Day contrast and dusk visibility from three walking eyes (offline renders).

    Weber contrast of the mean luminance inside the door opening against the
    wall either side at the same heights (0.5–2.0 m, the plinth band below
    the ground-row windows), before and after. lamp_pixels counts pixels
    where the diffuser is the nearest surface at 640 × 360, 50° wide.
    """
    import views as base  # Domovy/views.py rasterizer
    import recipe
    extra = [D.RES / 'DomovyEdge.bytes', D.RES / 'DomovyLife.bytes']
    before = base.scene([D.PACK, *extra])
    after = base.scene(extra) + recipe.patched_batches(cfg) + batches
    f, u, g = cluster.face, cluster.u, cluster.ground
    eyes = {'stop W kerb strip': (-18.3, node('bus stop W')['xz'][1]),
            'Stroupežnického pavement, north': tuple(f.xz(u + 14, 2.0)),
            'by the recycling point': (-23.0, -412.0)}
    out = {}
    for name, (x, z) in eyes.items():
        y, _ = layer.ground.height([x], [z])
        eye = np.array([x, float(y[0]) + 1.6, z])
        v = np.array(f.at(u, g + 1.6, 0.)) - eye
        cam = base.camera(eye, math.degrees(math.atan2(v[0], v[2])), 0., 50, (640, 360))

        def lum(img, points):
            vals = []
            for pnt in points:
                rel = np.asarray(pnt) - eye
                zc = rel @ cam['fwd']
                px = int(cam['size'][0] / 2 + cam['f'] * (rel @ cam['right']) / zc)
                py = int(cam['size'][1] / 2 - cam['f'] * (rel @ cam['up']) / zc)
                if zc > 0 and 0 <= px < cam['size'][0] and 0 <= py < cam['size'][1]:
                    vals.append(float(img[py, px] @ [.2126, .7152, .0722]))
            return float(np.mean(vals))
        heights = np.linspace(g + .5, g + 2.0, 7)
        inside = [f.at(s, h, .12) for s in np.linspace(u - HALF + .15, u + HALF - .15, 7) for h in heights]
        beside = [f.at(s, h, .12) for s in (u - HALF - JAMB - .8, u + HALF + JAMB + .8) for h in heights]
        row = dict(distance=round(float(np.linalg.norm(v)), 1),
                   opening_deg=round(math.degrees(2 * math.atan(HALF / float(np.linalg.norm(v)))), 2))
        for label, scene in (('before', before), ('after', after)):
            img, _ = base.render(cam, scene)
            a, b = lum(img, inside), lum(img, beside)
            row[f'weber_{label}'] = round((a - b) / b, 2)
            if label == 'after':
                magenta = [dict(b, colors=np.tile([255, 0, 255, 255], (len(b['positions']), 1)).astype(np.uint8))
                           for b in batches if 'lamp' in b['name']]
                lit, _ = base.render(cam, scene + magenta)
                row['lamp_pixels'] = int((np.abs(lit - img).sum(-1) > .3).sum())
        out[name] = row
    return out


# ---------------------------------------------------------------- main

def generate():
    layer = D.Layer()
    found = survey(layer)
    face = layer.body[found['face']]
    pick, candidates, sill, head = choose(layer, face)
    cluster = Cluster(layer, face, pick['u'], sill, head)
    batches = cluster.build()
    result = dict(
        survey=found, address=address_evidence(layer, found['weakest']),
        candidates=candidates, chosen=pick, cluster=cluster.report,
        checks=checks(layer, cluster, batches), access=access_route(layer, cluster),
        lamp_lux=illuminance(cluster),
        recipe=dict(face=face.index, u=pick['u'], half=HALF, head=round(head, 3)))
    return batches, result, layer, cluster


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--views', action='store_true', help='also run the offline read checks (slow)')
    args = parser.parse_args()
    batches, result, layer, cluster = generate()
    if args.views or not args.check:
        result['read'] = read_views(layer, cluster, batches, result['recipe'])
    else:
        result['read'] = json.loads(CLUSTER.read_text(encoding='utf-8')).get('read')
    text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
    if args.check:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PACK.name
            write_pack(path, batches)
            if path.read_bytes() != PACK.read_bytes():
                raise SystemExit('Rebuild ' + str(PACK))
        if text != CLUSTER.read_text(encoding='utf-8'):
            raise SystemExit('Rebuild ' + str(CLUSTER))
        print('current')
        return
    write_pack(PACK, batches)
    CLUSTER.write_text(text, encoding='utf-8')
    print(json.dumps(dict(chosen=result['chosen'], triangles=result['cluster']['triangles']), ensure_ascii=False))


if __name__ == '__main__':
    main()
