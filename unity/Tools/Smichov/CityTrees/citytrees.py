"""Place trees from the IPR Praha greenery points (kod_vp 71) for the Foliage bake.

Data: OPK_CUR_OPK_SMZ_VP_B, "Datový podklad © IPR Praha", CC BY. See SOURCE.md.
The points carry a type code and a position only. No species, height or crown size is in the data,
so every size and species written here is marked `design`.

    python3 -I unity/Tools/Smichov/CityTrees/citytrees.py            # rewrite placements.csv and report.json
    python3 -I unity/Tools/Smichov/CityTrees/citytrees.py --check    # fail if either is stale
"""
import argparse
import csv
import json
import sys
from collections import Counter
from math import hypot, floor
from pathlib import Path

import shapely as sh

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from geometry import DATA, samples  # noqa: E402
sys.path.insert(0, str(HERE.parent / "data"))
from projection import xz  # noqa: E402
from surfaces import make_layers, layer, polygon, OUTER  # noqa: E402

SOURCE = HERE / 'ipr_greenery_points.csv'
TREE_CODE = '71'
DUPLICATE = 2.0        # m: an IPR point this close to an OSM tree is the same tree (design threshold)
BASELINE = HERE / 'baseline-trunks.json'  # written by `foliage.py --baseline`, before any IPR tree
MERGE = 3.0            # m: an IPR tree and a baked tree this close are one tree; see README
SPACING = 1.95         # m: min trunk spacing, same as foliage.siting()
TRUNK_MARGIN = .38     # m: kept off the carriageway, as foliage.siting()
WALL_MARGIN = 1.1      # m: kept off walls (covers door fronts), as foliage.siting()
CAR_MARGIN = 1.0       # m beyond a parked car's box
FIXTURE_MARGIN = 1.0   # m: as foliage.siting()
SHIFTS = [(0., 0.)] + [(.2 * n * __import__('math').cos(6.2831853 * j / 16),
                        .2 * n * __import__('math').sin(6.2831853 * j / 16))
                       for n in range(1, 6) for j in range(16)]


def box(x, z, hx, hz, yaw, margin):
    # The yaw sign of the collision rows is not asserted here, so cover both senses.
    from shapely import affinity
    b = sh.box(-hx - margin, -hz - margin, hx + margin, hz + margin)
    return sh.union(*[affinity.translate(affinity.rotate(b, s * yaw, origin=(0, 0)), x, z) for s in (1, -1)])


def build():
    layers = make_layers(include_extensions=False)
    path = sh.LineString(samples()[:, [1, 3]])
    furniture = layer('furniture')
    osm = [(p['x'], p['z']) for p in furniture if p['kind'] == 'tree']
    fixtures = sh.MultiPoint([(p['x'], p['z']) for p in furniture if p['kind'] != 'tree'])
    walls = sh.union_all([polygon(p) for p in layer('buildings') + layer('parts')])
    cars = sh.union_all([box(*c, CAR_MARGIN) for c in json.loads((DATA / 'fleet-collisions.json').read_text())])
    fix_boxes = sh.union_all([box(*c, .55) for n in ('fixture-collisions', 'garden-collisions')
                              for c in json.loads((DATA / (n + '.json')).read_text())])
    # Same holds as foliage.surround_planting(): the south court gardens and the Na Konvářce gate.
    from Konvarce.layer import rectangles
    gate = json.loads((HERE.parent / 'HillGates/cluster.json').read_text(encoding='utf-8'))
    gate_zone = sh.union(sh.union_all(rectangles(gate['solid'])),
                         sh.LineString(gate['garden_path_xz'])).convex_hull.buffer(7.)
    hold = sh.union(sh.box(-45., -2135., 65., -1976.).buffer(10.), gate_zone)
    blocked = {
        'road': layers['road'].buffer(TRUNK_MARGIN, quad_segs=3),
        'gravel': layers['gravel'].buffer(.32),
        'wall': walls.buffer(WALL_MARGIN, quad_segs=3),
        'fixture': sh.union(fixtures.buffer(FIXTURE_MARGIN, quad_segs=4), fix_boxes),
        'parked car': cars,
        'route line': path.buffer(3.9),
        'garden or gate hold': hold,
    }
    valid = sh.union(layers['sidewalk'], layers['grass'])
    for g in [*blocked.values(), valid, walls]:
        sh.prepare(g)
    osm_tree = sh.MultiPoint(osm)
    sh.prepare(osm_tree)
    # bake trunks before this change (procedural + OSM), frozen in baseline-trunks.json
    baked_rows = json.loads(BASELINE.read_text())
    osm_pts = sh.MultiPoint(osm)
    # Rows are [x, z, zone] written by `foliage.py --baseline`. Zone 'mapped' is an OSM tree (possibly
    # nudged for clearance); every other baked trunk is procedural. No baked tree comes from a survey.
    baked_osm = [(r[0], r[1]) for r in baked_rows if r[2] == 'mapped']
    baked_proc = [(r[0], r[1]) for r in baked_rows if r[2] != 'mapped']
    baked = sh.MultiPoint(baked_osm + baked_proc)
    baked_osm_g = sh.MultiPoint(baked_osm)
    baked_proc_idx = sh.STRtree([sh.Point(p) for p in baked_proc])

    rows, kept = [], {}
    codes = Counter()
    with open(SOURCE, encoding='utf-8') as f:
        for n, r in enumerate(csv.DictReader(f)):
            codes[r['kod_vp']] += 1
            sid = f"ipr-{n:04d}"
            if r['kod_vp'] != TREE_CODE:
                rows.append((sid, r, None, None, 'skipped', 'code ' + r['kod_vp'] + ' not decoded'))
                continue
            x, z = xz(float(r['lon']), float(r['lat']))
            if not (OUTER[0] <= x <= OUTER[2] and OUTER[1] <= z <= OUTER[3]):
                rows.append((sid, r, x, z, 'skipped', 'outside game outline'))
                continue
            if sh.dwithin(sh.Point(x, z), osm_tree, DUPLICATE):
                rows.append((sid, r, x, z, 'skipped', 'duplicate of OSM tree'))
                continue
            why = None
            for dx, dz in SHIFTS:
                px, pz = x + dx, z + dz
                p = sh.Point(px, pz)
                if not sh.contains_xy(valid, px, pz):
                    why = 'not on pavement or grass'
                    continue
                hit = next((k for k, g in blocked.items() if sh.intersects_xy(g, px, pz)), None)
                if hit:
                    why = 'blocked by ' + hit
                    continue
                i, j = floor(px / 8), floor(pz / 8)
                if any(hypot(px - a, pz - b) < SPACING for u in range(i - 1, i + 2) for v in range(j - 1, j + 2)
                       for a, b in kept.get((u, v), ())):
                    why = 'too close to another IPR tree'
                    continue
                if any(hypot(px - a, pz - b) < SPACING for a, b in osm if abs(px - a) < 3 and abs(pz - b) < 3):
                    why = 'too close to an OSM tree'
                    continue
                kept.setdefault((i, j), []).append((px, pz))
                rows.append((sid, r, round(px, 2), round(pz, 2), 'placed', f'moved {hypot(dx, dz):.2f} m' if dx or dz else 'exact'))
                why = None
                break
            else:
                rows.append((sid, r, round(x, 2), round(z, 2), 'dropped', why))
    out = []
    replaced = set()
    for sid, r, x, z, status, note in rows:
        drop_ids = ''
        if status == 'placed':
            pos = sh.Point(x, z)
            if baked_osm_g.distance(pos) < MERGE:
                # Both positions are recorded; the OSM tree stays and the IPR point is left out.
                status, note = 'skipped', 'within 3 m of OSM tree'
            else:
                hits = sorted(int(i) for i in baked_proc_idx.query(pos, predicate='dwithin', distance=MERGE))
                replaced.update(hits)
                drop_ids = ';'.join(f'{baked_proc[i][0]:.3f},{baked_proc[i][1]:.3f}' for i in hits)
        if status == 'placed':
            dist = round(path.distance(pos), 1)
            near_baked = baked.distance(pos)
        else:
            dist, near_baked = '', None
        out.append({'id': sid, 'lon': r['lon'], 'lat': r['lat'], 'x': x if x is not None else '',
                    'z': z if z is not None else '', 'status': status, 'note': note,
                    'route_distance_m': dist,
                    'baked_tree_within_3m': '' if near_baked is None else int(near_baked < 3),
                    'drop_procedural_trunks': drop_ids,
                    'species': 'design: linden/acacia mix, as foliage.py' if status == 'placed' else '',
                    'size': 'design: height 5-12 m, as foliage.py' if status == 'placed' else ''})
    report = {
        'source_rows': sum(codes.values()), 'by_kod_vp': dict(codes),
        'status': dict(Counter(o['status'] for o in out)),
        'notes': dict(Counter(o['note'].split(' ')[0] + ' ' + ' '.join(o['note'].split(' ')[1:3]) if o['status'] != 'placed'
                              else ('exact' if o['note'] == 'exact' else 'moved') for o in out)),
        'placed_within_3m_of_baked_tree': sum(o['baked_tree_within_3m'] == 1 for o in out),
        'placed_within_150m_of_route': sum(o['route_distance_m'] != '' and o['route_distance_m'] <= 150 for o in out),
        'osm_trees': len(osm),
        'merge_radius_m': MERGE,
        'baked_trees': len(baked_rows), 'baked_osm': len(baked_osm), 'baked_procedural': len(baked_proc),
        'procedural_trunks_to_drop': len(replaced),
        'ipr_points_dropped_for_osm_tree': sum(o['note'] == 'within 3 m of OSM tree' for o in out),
    }
    return out, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    out, report = build()
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(out[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(out)
    files = {HERE / 'placements.csv': buf.getvalue(),
             HERE / 'report.json': json.dumps(report, indent=1, sort_keys=True) + '\n'}
    if a.check:
        stale = [p.name for p, t in files.items() if not p.exists() or p.read_text(encoding='utf-8') != t]
        if stale:
            sys.exit('stale: ' + ', '.join(stale))
        print('placements.csv and report.json are current')
        return
    for p, t in files.items():
        p.write_text(t, encoding='utf-8', newline='')
    print(json.dumps(report, indent=1, sort_keys=True))


if __name__ == '__main__':
    main()
