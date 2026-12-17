"""CanopyDetail (tasks 437-439): branched crowns for the Stroupežnického street lindens.

The audit asks which broadleaf trees stand next to a mapped footway on the walk from
Anděl towards Ženské domovy and on the Na Konvářce climb, but are baked with the
simplest distance tier because the tier is set by distance from the *drive* route.
The selected group gets a walk crown: limbs, forked secondaries, curved sprays and
an eye-level trunk, inside the remaining district triangle budget.

Tree points are OpenStreetMap contributors' work (ODbL) via the district extract.
"""
import argparse
import dataclasses
import hashlib
import json
import random
import sys
from math import pi, tau
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))

import numpy as np  # noqa: E402
import foliage as F  # noqa: E402
from foliage import UP, add, scale, direction, spray, timber, shade  # noqa: E402

SELECTION = HERE / 'selection.json'
RESULTS = HERE / 'results.json'
WALK_STREET = 'Stroupežnického'
WALK_REACH = 9.0          # tree to street centre line, m (design value)
MATCH = .05               # position tolerance when the bake looks a plant up, m
BUDGET = 450000           # foliage.bake() limit


class WalkTree(F.Tree):
    """A street linden at walking distance: tier 1 trunk, five limbs, curved sprays."""

    def broadleaf(self):
        r, h, w = self.r, self.height, self.width
        self.tier = 1
        tile = 0 if self.p.species == 'linden' else 2
        fork = max(2.47, h * r.uniform(.23, .31))     # street pruning as in foliage
        fork = max(fork, 2.9)                         # walking headroom under curved sprays (design)
        stem = self.trunk(.76 * h, fork)
        cr = random.Random(self.p.seed ^ 0x2c6a91e3)  # own sequence; trunk unchanged
        # Two leaning curved leaders replace the four crossed crown cards.
        for j in range(2):
            base = stem((.50 + .10 * j) * h)
            tip = add(stem(h * cr.uniform(.92, 1.0)), direction(self.start + pi * j + cr.uniform(-.5, .5)),
                      cr.uniform(.18, .45) * w)
            spray(self.leaves, tile + cr.randrange(2), base, add(tip, base, -1), 1.55 * w,
                  self.start + j * 1.7, shade(self.tint, cr.uniform(.9, 1.04)), True)
        for j in range(5):
            level = (j + cr.uniform(0, .43)) / 5
            theta = self.start + 2.399963 * j + cr.uniform(-.48, .48)
            radial, side = direction(theta), direction(theta + pi / 2)
            origin = stem(fork + level * (.64 * h - fork))
            spread = w * (.66 + .10 * (1 - level)) * cr.uniform(.85, 1.15)
            rise = h * cr.uniform(.12, .21) + level * .04 * h
            arm = self.p.radius * (.55 - .28 * level) * cr.uniform(.87, 1.07)
            elbow = add(add(origin, radial, spread * cr.uniform(.30, .45)), UP, rise * .42)
            tip = add(add(add(origin, radial, spread), UP, rise), side, w * cr.uniform(-.15, .15))
            timber(self.wood, [origin, elbow, tip], [arm, arm * .62, .014], 4, self.bark, cr.random())
            flip = cr.choice((-1, 1))
            twig = add(add(elbow, side, flip * cr.uniform(.25, .42) * w), UP, cr.uniform(.08, .16) * h)
            timber(self.wood, [elbow, twig], [arm * .5, .010], 3, self.bark, cr.random())
            tint = shade(self.tint, cr.uniform(.90, 1.04) + .04 * level)
            # Leaf coverage varies limb by limb: some limbs carry a second spray, which
            # leaves open sky between others (seen from below and in the winter study).
            spray(self.leaves, tile + cr.randrange(2), elbow, add(add(twig, UP, .05 * h), elbow, -1),
                  1.05 * w * cr.uniform(.8, 1.05), theta + flip, tint, True)
            spray(self.leaves, tile + cr.randrange(2), elbow,
                  add(add(add(tip, UP, .08 * h), radial, .18 * w), elbow, -1),
                  1.25 * w * cr.uniform(.8, 1.1), theta, tint, True)


def walk_tree(plant, _cache={}):
    """True when the bake should grow this plant with WalkTree."""
    if 'xz' not in _cache:
        _cache['xz'] = np.array([(t['x'], t['z']) for t in json.loads(SELECTION.read_text())['trees']])
    if plant.zone != 'mapped' or plant.species not in ('linden', 'acacia') or plant.tier == 2:
        return False
    d = np.hypot(*(_cache['xz'] - (plant.x, plant.z)).T)
    return bool(d.min() < MATCH)


# --------------------------------------------------------------------- measuring
def build(plant, cls):
    wood, leaves = F.Mesh(0, 'LeafBark'), F.Mesh(0, 'LeafCanopy')
    cls(plant, wood, leaves)
    return wood, leaves


def triangles(mesh):
    p = np.asarray(mesh.positions, float)
    return p[np.reshape(mesh.indices, (-1, 3))]


def card_area(mesh):
    t = triangles(mesh)
    return float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2) if len(t) else 0.


def raster(tris, plant, angle, res=.05):
    """Side silhouette on a 0.05 m grid, looking along the horizontal bearing angle."""
    from PIL import Image, ImageDraw
    u = np.array([np.cos(angle), 0, -np.sin(angle)])
    size = int(30 / res)
    img = Image.new('1', (size, size), 0)
    draw = ImageDraw.Draw(img)
    for t in tris:
        x = ((t - (plant.x, plant.y, plant.z)) @ u) / res + size / 2
        y = size - 1 - (t[:, 1] - plant.y) / res
        draw.polygon(list(zip(x, y)), fill=1)
    return np.asarray(img, bool)


def crown_stats(plant, wood, leaves):
    lt, bt = triangles(leaves), triangles(wood)
    fork_y = plant.y + 2.4
    out = dict(bark_triangles=len(bt), leaf_triangles=len(lt), leaf_card_m2=round(card_area(leaves), 2))
    cover, gaps, bare = [], [], []
    for k in range(4):
        a = k * pi / 4
        leaf = raster(lt, plant, a)
        wood_px = raster(bt[(bt[:, :, 1] > fork_y).any(1)], plant, a)
        cover.append(leaf.sum() * .0025)
        rows, cols = np.nonzero(leaf)
        box = (rows.max() - rows.min() + 1) * (cols.max() - cols.min() + 1)
        gaps.append(1 - leaf.sum() / box)
        bare.append(wood_px.sum() * .0025)
    out.update(side_leaf_m2=round(float(np.mean(cover)), 2),
               side_leaf_m2_range=round(float(max(cover) - min(cover)), 2),
               crown_box_gap=round(float(np.mean(gaps)), 3),
               winter_branch_m2=round(float(np.mean(bare)), 3))
    low = lt[:, :, 1].min() - plant.y
    out['lowest_leaf_m'] = round(float(low), 3)
    bmin = np.minimum(lt.reshape(-1, 3).min(0), bt.reshape(-1, 3).min(0))
    bmax = np.maximum(lt.reshape(-1, 3).max(0), bt.reshape(-1, 3).max(0))
    out['reach_m'] = round(float(max(np.hypot(*(lt.reshape(-1, 3)[:, [0, 2]] - (plant.x, plant.z)).T))), 2)
    out['height_m'] = round(float(bmax[1] - plant.y), 2)
    return out


def breeze_rows_ok(leaves):
    """Every card's lower row sits in the lower half of its atlas cell (foliage Breeze rule)."""
    uv = np.asarray(leaves.uvs)
    tri = np.reshape(leaves.indices, (-1, 3))
    v = uv[:, 1]
    cell = np.floor(v * 4 - 1e-9)
    return bool(np.all(np.isin(cell[tri], cell[tri][:, :1])))


def outline_iou(a, b):
    return float((a & b).sum() / max((a | b).sum(), 1))


def norm_outline(mask):
    from PIL import Image
    rows, cols = np.nonzero(mask)
    crop = mask[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
    return np.asarray(Image.fromarray(crop.astype(np.uint8) * 255).resize((24, 24)), np.uint8) > 127


# --------------------------------------------------------------------- audit (needs scipy via foliage.siting)
def audit():
    import shapely as sh
    from shapely.geometry import LineString, Point
    from surfaces import layer
    plants = F.siting()
    roads = layer('roads')['features']
    walks = sh.union_all([LineString(f['xz']) for f in roads
                          if not f['tunnel'] and f['detail'] in ('footway', 'sidewalk', 'steps', 'pedestrian')])
    street = sh.union_all([LineString(f['xz']) for f in roads if f.get('name') == WALK_STREET])
    konvarce = sh.union_all([LineString(f['xz']) for f in roads if f.get('name') == 'Na Konvářce'])
    trees = [p for p in plants if p.species in ('linden', 'acacia', 'spruce')]
    rows = []
    for p in trees:
        pt = Point(p.x, p.z)
        rows.append(dict(p=p, walk=walks.distance(pt), street=street.distance(pt), konvarce=konvarce.distance(pt)))
    near = [r for r in rows if r['walk'] < 3.5]
    summary = dict(
        trees=len(trees),
        within_3_5m_of_mapped_footway=len(near),
        by_tier={t: sum(r['p'].tier == t for r in near) for t in (0, 1, 2)},
        mapped_by_tier={t: sum(r['p'].tier == t and r['p'].zone == 'mapped' for r in near) for t in (0, 1, 2)},
        na_konvarce_within_9m={t: sum(r['p'].tier == t for r in rows if r['konvarce'] < WALK_REACH) for t in (0, 1, 2)},
        stroupeznickeho_within_9m={t: sum(r['p'].tier == t for r in rows if r['street'] < WALK_REACH) for t in (0, 1, 2)},
    )
    group = [r for r in rows if r['street'] < WALK_REACH and r['p'].zone == 'mapped'
             and r['p'].species in ('linden', 'acacia') and r['p'].tier < 2]
    group.sort(key=lambda r: r['p'].z, reverse=True)
    sel = dict(street=WALK_STREET, reach_m=WALK_REACH, source='foliage.siting() mapped trees (OSM natural=tree, ODbL)',
               trees=[dict(x=round(r['p'].x, 3), z=round(r['p'].z, 3), species=r['p'].species, tier=r['p'].tier,
                           height=round(r['p'].height, 3), width=round(r['p'].width, 3), radius=round(r['p'].radius, 4),
                           y=round(r['p'].y, 3), seed=r['p'].seed, distance=round(r['p'].distance, 2),
                           station=round(r['p'].station, 1), street_m=round(r['street'], 2),
                           footway_m=round(r['walk'], 2)) for r in group],
               audit=summary)
    total = district_triangles(plants, swap=False)
    sel['district_triangles_before'] = total
    return sel, plants


def district_triangles(plants, swap):
    from BankPath.bank_path import planting_clearance
    clip = F.spray_clip(*planting_clearance())
    count = 0
    pits = F.Mesh(0, 'TreePits')
    for p in plants:
        if p.grate:
            F.grate(pits, p)
        if p.species not in ('linden', 'acacia', 'spruce', 'shrub', 'grass'):
            continue
        w, l = F.Mesh(0, 'LeafBark'), F.Mesh(0, 'LeafCanopy', clip_sprays=clip)
        (WalkTree if swap and walk_tree(p) else F.Tree)(p, w, l, hill_crown=True)
        count += (len(w.indices) + len(l.indices)) // 3
    return count + len(pits.indices) // 3


def plant_of(t):
    return F.Plant(t['x'], t['z'], t['distance'], t['station'], t['species'], 'mapped', t['height'], t['width'],
                   t['radius'], t['tier'], t['seed'], y=t['y'])


def measure(sel):
    trees = [plant_of(t) for t in sel['trees']]
    rows, outl = [], {'before': [], 'after': []}
    for p in trees:
        b, a = build(p, F.Tree), build(p, WalkTree)
        sb, sa = crown_stats(p, *b), crown_stats(p, *a)
        assert breeze_rows_ok(a[1])
        for key, mesh in (('before', b[1]), ('after', a[1])):
            outl[key].append(norm_outline(raster(triangles(mesh), p, 0.)))
        rows.append(dict(x=p.x, z=p.z, before=sb, after=sa))
    def rep(masks):
        best = [max(outline_iou(m, o) for j, o in enumerate(masks) if j != i) for i, m in enumerate(masks)]
        return dict(mean_best_iou=round(float(np.mean(best)), 3), repeats_ge_075=int(sum(b >= .75 for b in best)))
    def mean(key, side):
        return round(float(np.mean([r[side][key] for r in rows])), 3)
    keys = ('bark_triangles', 'leaf_triangles', 'leaf_card_m2', 'side_leaf_m2', 'side_leaf_m2_range',
            'crown_box_gap', 'winter_branch_m2', 'lowest_leaf_m', 'reach_m', 'height_m')
    added = sum(r['after']['bark_triangles'] + r['after']['leaf_triangles'] - r['before']['bark_triangles']
                - r['before']['leaf_triangles'] for r in rows)
    return dict(trees=len(rows), mean_before={k: mean(k, 'before') for k in keys},
                mean_after={k: mean(k, 'after') for k in keys},
                outline_repetition=dict(before=rep(outl['before']), after=rep(outl['after'])),
                added_triangles=added, per_tree=rows)


def digest(sel):
    h = hashlib.sha256()
    for t in sel['trees']:
        p = plant_of(t)
        for m in build(p, WalkTree):
            h.update(np.asarray(m.positions, '<f4').tobytes())
            h.update(np.asarray(m.indices, '<u4').tobytes())
    return h.hexdigest()


def road_clearance(sel, half=4.0):
    """Lowest leaf or limb above the plant base within `half` m of the street centre line."""
    import shapely as sh
    from shapely.geometry import LineString
    from surfaces import layer
    street = sh.union_all([LineString(f['xz']) for f in layer('roads')['features'] if f.get('name') == WALK_STREET])
    out = {}
    for name, cls in (('before', F.Tree), ('after', WalkTree)):
        low = []
        for t in sel['trees']:
            p = plant_of(t)
            v = np.concatenate([np.asarray(m.positions, float) for m in build(p, cls)])
            d = sh.distance(street, sh.points(v[:, [0, 2]]))
            above = v[d < half, 1] - p.y
            if len(above):
                low.append(float(above.min()))
        out[name] = dict(trees_over_road=len(low), lowest_m=round(min(low), 3) if low else None)
    return out


def results(sel):
    out = measure(sel)
    out['within_4m_of_street_centre'] = road_clearance(sel)
    out['district_triangles_before'] = sel['district_triangles_before']
    out['district_triangles_after'] = sel['district_triangles_before'] + out['added_triangles']
    out['budget'] = BUDGET
    out['fits_budget'] = out['district_triangles_after'] <= BUDGET
    out['walk_crown_sha256'] = digest(sel)
    return out


def dump(obj):
    return json.dumps(obj, indent=1, ensure_ascii=False) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--audit', action='store_true', help='re-run the district audit (needs scipy) and selection.json')
    ap.add_argument('--check', action='store_true', help='fail if results.json is stale')
    o = ap.parse_args()
    if o.audit:
        sel, plants = audit()
        SELECTION.write_text(dump(sel), encoding='utf-8')
        after = district_triangles(plants, swap=True)
        print('district triangles before', sel['district_triangles_before'], 'after', after)
    sel = json.loads(SELECTION.read_text(encoding='utf-8'))
    text = dump(results(sel))
    if o.check:
        if RESULTS.read_text(encoding='utf-8') != text:
            sys.exit('results.json is stale')
        print('results.json current')
    else:
        RESULTS.write_text(text, encoding='utf-8')
        print(text[:1500])
