"""Measurements for report.json: dead ground, walker clearance, contact checks.

    python3 -I unity/Tools/Smichov/RadlickaEdge/measure.py           # write report.json
    python3 -I unity/Tools/Smichov/RadlickaEdge/measure.py --check   # fail if stale

Dead ground follows DomovyLife.survey(): walkable 1 m cells within 18 m of the
complex with no upright game geometry (0.15–4 m above the baked ground)
within 3 m. The verge patch is the connected dead area that contains the
centre of DomovyLife's fourth patch (−121.06, −387.2).
"""
import argparse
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
import domovy  # noqa: E402
from DomovyLife import domovy_life as life  # noqa: E402
import radlicka_edge as layer  # noqa: E402

REPORT = HERE / 'report.json'
VERGE = (-121.06, -387.2)
WALKER = .67      # crowd clearance, Crowd/routes.py
KEEP = {           # protected places named in the task, measured (DomovyEdge, DomovyLife, DomovyStudy)
    'mapped north entrance (node 3808331000)': (-76.58, -373.87),
    'E2 metro mouth (node 1119424623 approach)': (-38.60, -420.79),
    'E1 metro mouth (node 1119424644)': (-34.05, -361.77),
    'bus stop Na Knizeci W (node 25675275)': (-23.75, -403.32),
}


def dead_cells(ground, extra=None):
    poly = life.complex_polygon()
    x0, z0, x1, z1 = poly.buffer(life.REACH + life.DEAD + life.SIGHT).bounds
    up = life.uprights(ground, (x0, z0, x1, z1))
    if extra is not None:
        up = np.vstack([up, extra])
    from scipy.spatial import cKDTree
    gx0, gz0, gx1, gz1 = poly.buffer(life.REACH).bounds
    ii, jj = np.meshgrid(np.arange(math.floor(gx0), math.ceil(gx1)), np.arange(math.floor(gz0), math.ceil(gz1)))
    ii, jj = ii.ravel(), jj.ravel()
    X, Z = ii + .5, jj + .5
    near = sh.contains_xy(poly.buffer(life.REACH), X, Z) & ~sh.contains_xy(poly.buffer(.3), X, Z)
    _, kind = ground.height(X, Z)
    walk = near & np.isin(kind, life.WALKABLE)
    dist, _ = cKDTree(up[:, [0, 2]]).query(np.c_[X, Z])
    dead = walk & (dist > life.DEAD)
    comps = life.components(np.c_[ii[dead], jj[dead]])
    key = (math.floor(VERGE[0]), math.floor(VERGE[1]))
    verge = next((c for c in comps if key in set(c)), [])
    return int(dead.sum()), len(verge)


def layer_uprights(ground, batches):
    c = np.concatenate([b['positions'][b['indices']].astype(float).mean(1) for b in batches])
    y, _ = ground.height(c[:, 0], c[:, 2])
    lift = c[:, 1] - y
    return c[(lift > life.UPRIGHT[0]) & (lift < life.UPRIGHT[1])]


def measure():
    ground, f = domovy.Ground(), layer.face()
    batches, info = layer.build(ground)
    before = dead_cells(ground)
    after = dead_cells(ground, layer_uprights(ground, batches))
    pts = np.concatenate([b['positions'].astype(float) for b in batches])
    u, d = f.local(pts[:, 0], pts[:, 2])
    y, _ = ground.height(pts[:, 0], pts[:, 2])
    edging = next(b for b in batches if 'edging' in b['name'])
    pe = edging['positions'].astype(float)
    ye, _ = ground.height(pe[:, 0], pe[:, 2])
    tri = edging['positions'][edging['indices']].astype(float)
    # ground under each edging triangle, sampled at 7 barycentric points
    bary = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1/3]*3, [.5, .5, 0], [0, .5, .5], [.5, 0, .5]])
    s = np.einsum('kb,tbc->tkc', bary, tri).reshape(-1, 3)
    ys, _ = ground.height(s[:, 0], s[:, 2])
    wall_side = pts[(d > .02) & (np.abs(u) < f.length + 1)]
    upright = (pts[:, 1] - y > .015)
    # walker routes
    segs = life.promenade_segments()
    lines = sh.linestrings([[a, b] for a, b in segs])
    solid = sh.MultiPoint(pts[upright][:, [0, 2]]).convex_hull if upright.any() else None
    near = [float(sh.distance(l, sh.LineString([f.xz(layer.U_START, 0), f.xz(f.length, 0)]).buffer(layer.HUG)))
            for l in lines]
    out = dict(info)
    out.update(
        dead_cells_total=[before[0], after[0]],
        verge_patch_m2=[before[1], after[1]],
        deepest_upright_from_wall_m=round(float(d[upright].max()), 3),
        upright_u_range=[round(float(u[upright].min()), 3), round(float(u[upright].max()), 3)],
        highest_upright_above_ground_m=round(float((pts[upright, 1] - y[upright]).max()), 3),
        edging_lift_m=[round(float((s[:, 1] - ys).min()), 4), round(float((s[:, 1] - ys).max()), 4)],
        nearest_walker_route_to_wall_zone_m=round(min(near), 3),
        walker_routes_within_clearance=int(sum(n < WALKER for n in near)),
        protected_places_m={k: round(float(np.hypot(*(pts[:, [0, 2]] - v).T).min()), 2) for k, v in KEEP.items()},
        generator_door_gap_m=round(float(u.min() - 2.923), 3),
    )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    text = json.dumps(measure(), indent=1, ensure_ascii=False) + '\n'
    if args.check:
        if not REPORT.is_file() or REPORT.read_text(encoding='utf-8') != text:
            raise SystemExit('Rebuild report.json')
        print('report.json current')
        return
    REPORT.write_text(text, encoding='utf-8')
    print(text, end='')


if __name__ == '__main__':
    main()
