"""Ženské domovy on foot (Astra tasks 251–253).

251 · Survey. Sample the walkable ground within 18 m of the complex on a 1 m
grid. A cell is *dead* when no upright game geometry (0.15–4 m above the
baked ground, from every Smichov pack except Ground and Street surfaces)
lies within 3 m. The largest connected dead patch is ranked first. Two
human viewpoints are chosen from walkable cells: the one that sees most of
the patch in plan within 30 m, and the best second one at least 60° away.

252 · Layer. The only mapped public, street-scale object inside that patch
is the recycling point OSM node 938281565 (amenity=recycling,
recycling_type=container, location=overground). This draws a small
container group on a flush sett pad at the mapped point, joined to the
Stroupežnického pavement, with proposed PG01 obstacle rows.

    python3 -I unity/Tools/Smichov/DomovyLife/domovy_life.py           # write outputs
    python3 -I unity/Tools/Smichov/DomovyLife/domovy_life.py --check   # rebuild and compare

Map features © OpenStreetMap contributors, ODbL 1.0 (sources.json).
Container count, sizes, colours, pad size and orientation are estimates.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
sys.path.insert(0, str(HERE.parent / 'DomovyEdge'))
from geometry import DATA, RES, write_pack  # noqa: E402
import domovy  # noqa: E402
from edge import Mesh, block, fit_row, unit  # noqa: E402

PACK = HERE / 'DomovyLife.bytes'          # copy to Resources/Smichov/ on integration
ROWS = HERE / 'proposed-collisions.json'
SURVEY = HERE / 'survey.json'
SOURCES = HERE / 'sources.json'
PROMENADES = RES.parent / 'Crowd' / 'Promenades.csv'

# Survey settings
REACH = 18.0          # metres from the outline
CELL = 1.0
DEAD = 3.0            # no upright geometry within this distance
UPRIGHT = (.15, 4.0)
SIGHT = 30.0
VIEW_MIN = 12.0      # a viewpoint stands back from the patch it looks at
SKIP = {'Ground.bytes', 'Street.bytes'}   # surfaces; upright filter handles decals in others
WALKABLE = (1, 2, 3, 4)                   # setts, pavement, grass, gravel

# Layer settings (all estimates)
CONTAINERS = [                         # colour, label; order north to south
    ('2f63b0', 'paper'),               # recycling:paper / cardboard
    ('e3c12a', 'plastic'),             # recycling:plastic / PET / packaging
    ('2f7a3e', 'glass'),               # recycling:glass / glass_bottles
    ('8b9094', 'cans and cartons'),    # recycling:cans / beverage_cartons
]
BOX = (1.45, 1.15, 1.30)               # along the street, across, body height
LID = .14                              # lid rise toward the back
PITCH = 1.60
PAD_MARGIN = .35
PAD_LIFT = .005
PAD_TONE = (176, 174, 168)
FACING = np.array([1., 0.])            # container fronts face the street (east)
MIN_PATH = 1.5                         # target clear pavement; the baked strip here is ~1.4 m
WALKER = .67                           # crowd clearance (Crowd/routes.py)


# ---------------------------------------------------------------- inputs

def sources():
    return json.loads(SOURCES.read_text(encoding='utf-8'))


def node(role):
    found = [n for n in sources()['nodes'] if n['role'] == role]
    if len(found) != 1:
        raise KeyError(role)
    return found[0]


def complex_polygon():
    return sh.Polygon(domovy.outline('buildings.json', domovy.COMPLEX))


def uprights(ground, bounds, packs=None):
    """Triangle centroids of upright geometry inside bounds, from the game packs."""
    x0, z0, x1, z1 = bounds
    names = packs if packs is not None else sorted(
        n for n in os.listdir(RES) if n.endswith('.bytes') and n not in SKIP)
    out = []
    for name in names:
        for batch in domovy.read_pack(RES / name):
            if name == 'Domovy.bytes' and 'plaster' in batch['name']:
                continue          # bare render is the thing we are looking for
            if name == 'Houses.bytes' and batch['texture'] != 'Smichov/FacadeBays':
                continue
            c = batch['positions'][batch['indices']].astype(float).mean(1)
            c = c[(c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 2] > z0) & (c[:, 2] < z1)]
            if len(c):
                out.append(c)
    c = np.concatenate(out)
    y, _ = ground.height(c[:, 0], c[:, 2])
    lift = c[:, 1] - y
    return c[(lift > UPRIGHT[0]) & (lift < UPRIGHT[1])]


def buildings_near(bounds):
    box = sh.box(*bounds)
    shapes = []
    for record in json.loads((DATA / 'buildings.json').read_text(encoding='utf-8')):
        p = sh.Polygon(np.reshape(record['outline'], (-1, 2)))
        if p.is_valid and p.intersects(box):
            shapes.append(p)
    return sh.union_all(shapes)


# ---------------------------------------------------------------- 251 survey

def components(cells):
    keys = {(int(i), int(j)) for i, j in cells}
    seen, comps = set(), []
    for key in sorted(keys):
        if key in seen:
            continue
        stack, comp = [key], []
        seen.add(key)
        while stack:
            i, j = stack.pop()
            comp.append((i, j))
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (i+di, j+dj)
                if q in keys and q not in seen:
                    seen.add(q)
                    stack.append(q)
        comps.append(sorted(comp))
    comps.sort(key=lambda c: (-len(c), c[0]))
    return comps


def survey(ground=None, extra=None):
    from scipy.spatial import cKDTree
    ground = ground or domovy.Ground()
    poly = complex_polygon()
    x0, z0, x1, z1 = poly.buffer(REACH + DEAD + SIGHT).bounds
    up = uprights(ground, (x0, z0, x1, z1))
    gx0, gz0, gx1, gz1 = poly.buffer(REACH).bounds
    ii, jj = np.meshgrid(np.arange(math.floor(gx0), math.ceil(gx1)), np.arange(math.floor(gz0), math.ceil(gz1)))
    ii, jj = ii.ravel(), jj.ravel()
    X, Z = ii + CELL/2, jj + CELL/2
    near = sh.contains_xy(poly.buffer(REACH), X, Z) & ~sh.contains_xy(poly.buffer(.3), X, Z)
    _, kind = ground.height(X, Z)
    walk = near & np.isin(kind, WALKABLE)
    dist, _ = cKDTree(up[:, [0, 2]]).query(np.c_[X, Z])
    dead = walk & (dist > DEAD)
    if extra is not None:
        dist2, _ = cKDTree(extra).query(np.c_[X, Z])
        after = dead & (dist2 > DEAD)
    else:
        after = dead
    comps = components(np.c_[ii[dead], jj[dead]])
    walls = buildings_near((x0, z0, x1, z1))
    patch = np.array(comps[0], float) + CELL/2
    kinds = {int(k): int(v) for k, v in zip(*np.unique(
        ground.height(patch[:, 0], patch[:, 1])[1], return_counts=True))}
    centre = patch.mean(0)
    # viewpoints: walkable pavement or setts cells outside the patch
    ok = walk & np.isin(kind, (1, 2)) & ~dead
    cand = np.c_[X[ok], Z[ok]]
    far = np.hypot(*(cand - centre).T)
    cand = cand[(far >= VIEW_MIN) & (far < SIGHT)]
    sample = patch[::max(1, len(patch)//150)]
    seen = []
    for p in cand:
        d = np.hypot(*(sample - p).T)
        lines = sh.linestrings([[[p[0], p[1]], [q[0], q[1]]] for q in sample])
        clear = ~sh.intersects(lines, walls) & (d < SIGHT)
        seen.append(clear.mean())
    seen = np.array(seen)
    first = int(np.argmax(seen))
    bearing = np.degrees(np.arctan2(*(centre - cand).T))       # clockwise from +Z
    gap = np.abs((bearing - bearing[first] + 180) % 360 - 180)
    score = np.where(gap >= 60, seen, -1)
    second = int(np.argmax(score))
    views = []
    for k in (first, second):
        views.append(dict(x=round(float(cand[k, 0]), 2), z=round(float(cand[k, 1]), 2),
                          sees=round(float(seen[k]), 3), bearing=round(float(bearing[k]), 1),
                          distance=round(float(np.hypot(*(centre - cand[k]))), 2)))
    ranking = []
    for comp in comps[:6]:
        a = np.array(comp, float) + CELL/2
        ranking.append(dict(area_m2=len(comp), centre=[round(float(v), 2) for v in a.mean(0)],
                            min=[round(float(v), 2) for v in a.min(0)], max=[round(float(v), 2) for v in a.max(0)]))
    in_patch = set(map(tuple, comps[0]))
    keep = [(int(i), int(j)) in in_patch for i, j in zip(ii, jj)]
    revived = int((dead & ~after & np.array(keep)).sum())
    return dict(walkable_cells=int(walk.sum()), dead_cells=int(dead.sum()), revived_in_largest=revived,
                patches=ranking, largest_kinds={'pavement' if k == 2 else 'grass' if k == 3 else str(k): v
                                                 for k, v in kinds.items()},
                viewpoints=views, upright_samples=int(len(up)))


# ---------------------------------------------------------------- 252 layer

def promenade_segments():
    rows = PROMENADES.read_text(encoding='utf-8').splitlines()[1:]
    segs = []
    for line in rows:
        f = line.split(',')
        segs.append(((float(f[6]), float(f[7])), (float(f[8]), float(f[9]))))
    return segs


def layout(ground):
    """Container centres, pad polygon and the pavement link."""
    point = np.array(node('recycling')['xz'], float)
    along = np.array([-FACING[1], FACING[0]])        # north for an east facing
    n = len(CONTAINERS)
    offsets = (np.arange(n) - (n-1)/2) * PITCH
    centres = [point + o*along for o in offsets]
    half_along = (n-1)/2*PITCH + BOX[0]/2 + PAD_MARGIN
    back = BOX[1]/2 + PAD_MARGIN
    # reach east until the pad meets baked pavement (kind 2) beside the road
    front = BOX[1]/2 + PAD_MARGIN
    for step in np.arange(front, 8.0, .05):
        _, k = ground.height([point[0] + step*FACING[0]], [point[1] + step*FACING[1]])
        if k[0] == 2:
            front = float(step) + .05
            break
    else:
        raise ValueError('No pavement east of the recycling point')
    corners = [point - back*FACING - half_along*along, point + front*FACING - half_along*along,
               point + front*FACING + half_along*along, point - back*FACING + half_along*along]
    return point, along, centres, sh.Polygon(corners)


def pad_mesh(mesh, ground, pad):
    """Flush sett decal on a 0.25 m grid, each vertex PAD_LIFT above the ground."""
    x0, z0, x1, z1 = pad.bounds
    step = .25
    xs = np.arange(x0, x1 + 1e-6, step)
    zs = np.arange(z0, z1 + 1e-6, step)
    for a, b in zip(xs[:-1], xs[1:]):
        for c, d in zip(zs[:-1], zs[1:]):
            cell = sh.box(a, c, b, d)
            if not pad.contains(cell.centroid):
                continue
            pts = np.array([(a, c), (b, c), (b, d), (a, d)])
            y, _ = ground.height(pts[:, 0], pts[:, 1])
            mesh.polygon([(p[0], float(h) + PAD_LIFT, p[1]) for p, h in zip(pts, y)], [PAD_TONE]*4,
                         [(p[0]/2.2, p[1]/2.2) for p in pts], facing=(0, 1, 0))


def container(mesh, ground, centre, along, colour):
    """Box container: body, sloped lid, two dark apertures on the front, plinth feet."""
    y, _ = ground.height([centre[0]], [centre[1]])
    base = float(y[0]) + PAD_LIFT
    w, dpt, h = BOX
    block(mesh, centre, along, w, dpt, base + .06, base + h, colour)
    # lid: a slab that rises toward the back
    f, b = centre + FACING*dpt/2, centre - FACING*dpt/2
    lid = []
    for side in (-1, 1):
        lid.append((f + side*along*w/2, base + h))
        lid.append((b + side*along*w/2, base + h + LID))
    (fl, yfl), (bl, ybl), (fr, yfr), (br, ybr) = lid
    tone = domovy.tint(colour, 1.08)
    mesh.polygon([(fl[0], yfl, fl[1]), (fr[0], yfr, fr[1]), (br[0], ybr, br[1]), (bl[0], ybl, bl[1])],
                 tone, facing=(0, 1, 0))
    mesh.polygon([(br[0], ybr, br[1]), (bl[0], ybl, bl[1]), (bl[0], base + h, bl[1]), (br[0], base + h, br[1])],
                 domovy.tint(colour, .85), facing=(-FACING[0], 0, -FACING[1]))
    for side in (-1, 1):
        p, q = (fl, bl) if side < 0 else (fr, br)
        mesh.polygon([(p[0], base + h, p[1]), (q[0], base + h, q[1]), (q[0], base + h + LID, q[1])],
                     domovy.tint(colour, .9), facing=(side*along[0], 0, side*along[1]))
    # apertures: two dark slots on the front face, 5 mm proud
    for u in (-.3, .3):
        c = centre + FACING*(dpt/2 + .005) + along*u*w
        pts = [c - along*.22, c + along*.22]
        mesh.polygon([(pts[0][0], base + h - .32, pts[0][1]), (pts[1][0], base + h - .32, pts[1][1]),
                      (pts[1][0], base + h - .18, pts[1][1]), (pts[0][0], base + h - .18, pts[0][1])],
                     '1e1f20', facing=(FACING[0], 0, FACING[1]))
    # feet
    for s in (-1, 1):
        block(mesh, centre + along*s*(w/2 - .12), along, .12, dpt - .1, base - .02, base + .06, '3a3d3f', solid=False)


def build(ground=None):
    ground = ground or domovy.Ground()
    point, along, centres, pad = layout(ground)
    pad_m = Mesh('DomovyLife · recycling pad', 'Smichov/Setts', .1)
    pad_mesh(pad_m, ground, pad)
    bins = Mesh('DomovyLife · recycling containers', '', .35, .05)
    rows = []
    for centre, (colour, _) in zip(centres, CONTAINERS):
        start = len(bins.points)
        container(bins, ground, centre, along, colour)
        p = np.asarray(bins.points[start:])
        rows.append([round(v, 4) for v in fit_row(p[:, [0, 2]], along)])
    batches = [pad_m.export(), bins.export()]
    report = dict(osm_node=node('recycling')['id'], point=[round(float(v), 3) for v in point],
                  containers=[label for _, label in CONTAINERS], pad_m2=round(pad.area, 2),
                  triangles=pad_m.triangles() + bins.triangles(), batches=len(batches))
    return batches, rows, pad, report


# ---------------------------------------------------------------- outputs

def outputs():
    ground = domovy.Ground()
    batches, rows, _, report = build(ground)
    added = np.concatenate([b['positions'][b['indices']].astype(float).mean(1) for b in batches[1:]])
    data = survey(ground, added[:, [0, 2]])
    data['layer'] = report
    note = {'note': 'Proposed obstacles for street.py. Not baked; the integrator adds them to Ground.bytes.',
            'units': 'Each row is [x, z, half width, half length, yaw] as in DomovyEdge/proposed-collisions.json.'}
    return batches, {**note, 'recycling': rows}, data


def dump(obj):
    return json.dumps(obj, indent=1, ensure_ascii=False) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    batches, rows, data = outputs()
    if args.check:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PACK.name
            write_pack(path, batches)
            stale = [p.name for p, new in ((PACK, path.read_bytes()), (ROWS, dump(rows).encode()),
                                           (SURVEY, dump(data).encode())) if p.read_bytes() != new]
        if stale:
            raise SystemExit('Rebuild ' + ', '.join(stale))
        print('DomovyLife outputs current')
    else:
        write_pack(PACK, batches)
        ROWS.write_text(dump(rows), encoding='utf-8')
        SURVEY.write_text(dump(data), encoding='utf-8')
    print(json.dumps({k: data[k] for k in ('patches', 'viewpoints', 'layer')}, ensure_ascii=False)[:1500])


if __name__ == '__main__':
    main()
