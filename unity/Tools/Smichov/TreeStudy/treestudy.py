"""Measure repeated broadleaf crowns on Na Konvářce and compare a lobed prototype.

    python3 -I treestudy.py           # rewrite crowns.csv and results.json
    python3 -I treestudy.py --check   # fail if either is stale

Runs offline on the installed foliage inputs and LeafCanopy.png. It writes no
game resources. See README.md for the method and its limits.
"""
import argparse
import csv
import hashlib
import io
import json
import sys
from contextlib import redirect_stdout
from math import atan, tan, radians, hypot
from pathlib import Path

import numpy as np
from PIL import Image
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import crown  # noqa: E402
import foliage  # noqa: E402
from geometry import RES, samples  # noqa: E402

# Na Konvářce climb on the reference route, as surveyed in ../Konvarce/README.md.
WINDOW = (2068., 2430.)
# On-foot lens (Runtime/PragueGame.cs sets 67° vertical) on a 1080-row screen.
FOV_DEG, ROWS = 67., 1080
DISTANCES = (25., 60.)
CUTOFF = .47          # LeafCanopy alpha cutoff (foliage-design.md, texture meta)
NORM = 24             # outline grid for comparing crown shapes
REPEAT_IOU = .75      # study threshold for "reads as the same crown"
SEEDS = 24


def pixel_size(distance):
    return 2*tan(radians(FOV_DEG/2))/ROWS*distance


class Atlas:
    """Alpha mips with coverage preserved, as the texture import requests."""
    def __init__(self):
        a = np.asarray(Image.open(RES/'LeafCanopy.png'))[..., 3].astype(np.float32)/255
        self.levels = [a]
        target = (a >= CUTOFF).mean()
        while self.levels[-1].shape[0] > 16:
            b = self.levels[-1]
            b = b.reshape(b.shape[0]//2, 2, b.shape[1]//2, 2).mean(axis=(1, 3))
            # Unity scales each mip so the share of texels above the cutoff
            # matches the top level (mipMapsPreserveCoverage).
            lo, hi = .1, 10.
            for _ in range(30):
                mid = (lo+hi)/2
                if (np.minimum(b*mid, 1) >= CUTOFF).mean() < target:
                    lo = mid
                else:
                    hi = mid
            self.levels.append(np.minimum(b*hi, 1))

    def opaque(self, u, v, lod):
        lod = int(np.clip(round(lod), 0, len(self.levels)-1))
        a = self.levels[lod]
        n = a.shape[0]
        i = np.clip(((1-v)*n).astype(int), 0, n-1)
        j = np.clip((u*n).astype(int), 0, n-1)
        return a[i, j] >= CUTOFF


def silhouette(leaves, root, view, px, atlas):
    """Alpha-tested leaf coverage seen side-on along `view` (unit XZ)."""
    p = np.asarray(leaves.positions, dtype=np.float64)
    uv = np.asarray(leaves.uvs, dtype=np.float64)
    if not len(p):
        return np.zeros((1, 1), bool)
    right = np.array([-view[1], 0, view[0]])
    s = (p - root) @ right
    t = p[:, 1] - root[1]
    x0, y0 = s.min(), t.min()
    W = int((s.max()-x0)/px)+2
    H = int((t.max()-y0)/px)+2
    img = np.zeros((H, W), bool)
    X, Y = (s-x0)/px, (t-y0)/px
    tri = np.reshape(leaves.indices, (-1, 3))
    texels = atlas.levels[0].shape[0]
    for a, b, c in tri:
        xs, ys = X[[a, b, c]], Y[[a, b, c]]
        i0, i1 = int(np.floor(xs.min())), int(np.ceil(xs.max()))+1
        j0, j1 = int(np.floor(ys.min())), int(np.ceil(ys.max()))+1
        gx, gy = np.meshgrid(np.arange(i0, i1)+.5, np.arange(j0, j1)+.5)
        d = (ys[1]-ys[2])*(xs[0]-xs[2]) + (xs[2]-xs[1])*(ys[0]-ys[2])
        if abs(d) < 1e-12:
            continue
        l0 = ((ys[1]-ys[2])*(gx-xs[2]) + (xs[2]-xs[1])*(gy-ys[2]))/d
        l1 = ((ys[2]-ys[0])*(gx-xs[2]) + (xs[0]-xs[2])*(gy-ys[2]))/d
        l2 = 1-l0-l1
        inside = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        if not inside.any():
            continue
        U = l0*uv[a, 0]+l1*uv[b, 0]+l2*uv[c, 0]
        V = l0*uv[a, 1]+l1*uv[b, 1]+l2*uv[c, 1]
        # Screen footprint of one texel decides the mip level.
        world = np.cross(p[b]-p[a], p[c]-p[a])
        e, g = uv[b]-uv[a], uv[c]-uv[a]
        tex = abs(e[0]*g[1]-e[1]*g[0])/2*texels**2
        screen = abs(d)/2
        lod = .5*np.log2(max(tex, 1e-9)/max(screen, 1e-9)) if np.linalg.norm(world) > 0 else 0
        hit = inside & atlas.opaque(U, V, lod)
        jj, ii = np.nonzero(hit)
        jj, ii = jj+j0, ii+i0
        ok = (jj >= 0) & (jj < H) & (ii >= 0) & (ii < W)
        img[jj[ok], ii[ok]] = True
    return img[::-1]


def outline(img):
    """Crop to the covered box and resample to NORM x NORM."""
    ys, xs = np.nonzero(img)
    if not len(ys):
        return np.zeros((NORM, NORM), bool)
    crop = img[ys.min():ys.max()+1, xs.min():xs.max()+1].astype(np.float32)
    h, w = crop.shape
    out = np.zeros((NORM, NORM), np.float32)
    rows = (np.arange(h)*NORM//h)
    cols = (np.arange(w)*NORM//w)
    np.add.at(out, (rows[:, None], cols[None, :]), crop)
    count = np.zeros((NORM, NORM), np.float32)
    np.add.at(count, (rows[:, None], cols[None, :]), 1)
    return out/np.maximum(count, 1) >= .5


def iou(a, b):
    u = (a | b).sum()
    return float((a & b).sum()/u) if u else 1.


def measures(img, px):
    covered = int(img.sum())
    if covered < 3:
        return dict(area_m2=0., gap=1.)
    ys, xs = np.nonzero(img)
    hull = sh.MultiPoint(np.c_[xs, ys]).convex_hull.buffer(.5).area
    return dict(area_m2=round(covered*px*px, 3), gap=round(1-covered/max(hull, covered), 3))


def tri_counts(wood, leaves):
    return dict(bark_tris=len(wood.indices)//3, leaf_tris=len(leaves.indices)//3,
                bark_verts=len(wood.positions), leaf_verts=len(leaves.positions),
                card_m2=round(crown.card_area(leaves), 4))


def study_plants():
    with redirect_stdout(io.StringIO()):
        # The study predates the Pod Závěrkou / Na Konvářce surround planting. Its tables describe
        # the land-cover trees only, so the extra evergreen and edge trees are left out.
        plants = foliage.siting(surround=False)
    path = sh.LineString(samples()[:, [1, 3]])
    trees = [p for p in plants if p.species in ('linden', 'acacia')
             and WINDOW[0] <= p.station <= WINDOW[1]]
    return plants, trees, path


def view_of(plant, path):
    q = path.interpolate(plant.station)
    v = np.array([plant.x-q.x, plant.z-q.y])
    n = hypot(*v)
    return v/n if n > 1e-6 else np.array([1., 0.])


def survey(trees, path, atlas, build_tree=crown.build):
    rows, shapes = [], {}
    for k, p in enumerate(trees):
        view = view_of(p, path)
        root = np.array([p.x, p.y, p.z])
        for proto in (False, True):
            wood, leaves = build_tree(p, proto)
            for dist in DISTANCES:
                px = pixel_size(dist)
                img = silhouette(leaves, root, view, px, atlas)
                shapes[k, proto, dist] = outline(img)
                rows.append(dict(index=k, station=round(p.station, 1), x=round(p.x, 2),
                                 z=round(p.z, 2), offset_m=round(p.distance, 2),
                                 species=p.species, tier=p.tier, height_m=round(p.height, 2),
                                 crown='prototype' if proto else 'current', view_m=dist,
                                 **tri_counts(wood, leaves), **measures(img, px)))
    n = len(trees)
    for row in rows:
        k, proto, dist = row['index'], row['crown'] == 'prototype', row['view_m']
        best, other = 0., -1
        for j in range(n):
            if j != k:
                s = iou(shapes[k, proto, dist], shapes[j, proto, dist])
                if s > best:
                    best, other = s, j
        row['twin_iou'] = round(best, 3)
        row['twin_index'] = other
    return rows


def game_tree(p, enabled):
    wood, leaves = foliage.Mesh(0, 'LeafBark'), foliage.Mesh(0, 'LeafCanopy')
    foliage.Tree(p, wood, leaves, hill_crown=enabled)
    return wood, leaves


def seed_sweep(trees, atlas):
    """Same plant, many seeds: how different do the crowns look?"""
    out = {}
    for tier in (0, 1):
        pool = [p for p in trees if p.tier == tier]
        if not pool:
            continue
        base = min(pool, key=lambda p: p.distance)
        for proto in (False, True):
            for dist in DISTANCES:
                shapes = []
                for s in range(SEEDS):
                    q = foliage.Plant(**{**base.__dict__, 'seed': 1000003*s+17})
                    wood, leaves = crown.build(q, proto)
                    img = silhouette(leaves, np.array([q.x, q.y, q.z]), np.array([1., 0.]),
                                     pixel_size(dist), atlas)
                    shapes.append(outline(img))
                pairs = [iou(a, b) for i, a in enumerate(shapes) for b in shapes[i+1:]]
                out[f'tier{tier}_{"prototype" if proto else "current"}_{int(dist)}m'] = dict(
                    mean_iou=round(float(np.mean(pairs)), 3),
                    max_iou=round(float(np.max(pairs)), 3),
                    share_repeated=round(float(np.mean(np.array(pairs) >= REPEAT_IOU)), 3))
    return out


def district_budget(plants):
    """Whole-district tier 0/1 broadleaf totals, production vs prototype."""
    tot = {'current': [0, 0, 0, 0, 0.], 'prototype': [0, 0, 0, 0, 0.]}
    worst = 0.
    for p in plants:
        if p.species not in ('linden', 'acacia') or p.tier == 2:
            continue
        for name, proto in (('current', False), ('prototype', True)):
            wood, leaves = crown.build(p, proto)
            wood.checked()   # winding, unit normals and area, as the bake requires
            leaves.checked()
            c = tri_counts(wood, leaves)
            t = tot[name]
            t[0] += c['bark_tris']; t[1] += c['leaf_tris']
            t[2] += c['bark_verts']; t[3] += c['leaf_verts']; t[4] += c['card_m2']
            if name == 'current':
                ref = c['card_m2']
            else:
                worst = max(worst, abs(c['card_m2']-ref)/ref)
    keys = ('bark_tris', 'leaf_tris', 'bark_verts', 'leaf_verts', 'card_m2')
    return {name: {k: round(v, 1) if k == 'card_m2' else v for k, v in zip(keys, t)}
            for name, t in tot.items()} | {'worst_card_area_change': round(worst, 5)}


def summarise(rows, trees):
    out = {}
    for name in ('current', 'prototype'):
        for dist in DISTANCES:
            sel = [r for r in rows if r['crown'] == name and r['view_m'] == dist]
            rep = [r for r in sel if r['twin_iou'] >= REPEAT_IOU]
            closest = min(rep, key=lambda r: r['offset_m']) if rep else None
            tiers = {}
            for t in (0, 1, 2):
                tr = [r for r in rep if r['tier'] == t]
                near = min(tr, key=lambda r: r['offset_m']) if tr else None
                tiers[str(t)] = dict(trees=sum(r['tier'] == t for r in sel), repeated=len(tr),
                                     closest_offset_m=near and near['offset_m'],
                                     closest_index=near and near['index'])
            out[f'{name}_{int(dist)}m'] = dict(
                trees=len(sel), repeated=len(rep),
                mean_twin_iou=round(float(np.mean([r['twin_iou'] for r in sel])), 3),
                mean_gap=round(float(np.mean([r['gap'] for r in sel])), 3),
                mean_area_m2=round(float(np.mean([r['area_m2'] for r in sel])), 2),
                by_tier=tiers,
                closest_repeated=None if not closest else {
                    k: closest[k] for k in ('index', 'station', 'x', 'z', 'offset_m', 'species',
                                            'tier', 'height_m', 'twin_iou', 'twin_index')})
    return out


def run():
    atlas = Atlas()
    plants, trees, path = study_plants()
    rows = survey(trees, path, atlas)
    result = dict(
        window_stations=WINDOW, lens=dict(vertical_fov_deg=FOV_DEG, rows=ROWS,
                                          pixel_m={str(int(d)): round(pixel_size(d), 4)
                                                   for d in DISTANCES}),
        repeat_iou=REPEAT_IOU, outline_grid=NORM,
        trees_in_window=dict(total=len(trees), by_tier={str(t): sum(p.tier == t for p in trees)
                                                         for t in (0, 1, 2)}),
        survey=summarise(rows, trees), seeds=seed_sweep(trees, atlas),
        district=district_budget(plants),
        trunk_boxes_sha256=hashlib.sha256(json.dumps(foliage.trunk_boxes(plants)).encode())
        .hexdigest())
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue(), json.dumps(result, indent=1, ensure_ascii=False) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--game', action='store_true', help='Measure the production crown arrangement')
    a = ap.parse_args()
    if a.game:
        _, trees, path = study_plants()
        report = summarise(survey(trees, path, Atlas(), game_tree), trees)
        print(json.dumps({k.replace('prototype', 'game'): v for k, v in report.items()},
                         indent=1, ensure_ascii=False))
        sys.exit(0)
    table, summary = run()
    files = {HERE/'crowns.csv': table, HERE/'results.json': summary}
    if a.check:
        stale = [f.name for f, text in files.items()
                 if not f.exists() or f.read_text(encoding='utf-8') != text]
        if stale:
            sys.exit(f'Stale: {", ".join(stale)}')
        print('crowns.csv and results.json are current')
    else:
        for f, text in files.items():
            f.write_text(text, encoding='utf-8')
        print(summary)
