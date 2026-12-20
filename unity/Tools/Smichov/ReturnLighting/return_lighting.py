"""Street lamps and doorway light along the 652 m Anděl return (tasks 482–484).

Fits the district's standard 7.30 m street lamp (`fixtures.Scene.lamp`) to
the pinned #324 footway and two small door lenses to the #337 corner doors.
Both lens colours already register with `LampField`, so no shader, slot or
renderer change is needed: the game keeps its eight lamp slots.

  python3 -B return_lighting.py           # writes placements.json and results.json
  python3 -B return_lighting.py --check   # fails if either file is stale

Needs numpy, shapely and scipy (the district's `geometry.elevation`).
Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import LineString, Point, Polygon, shape

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path[:0] = [str(HERE), str(SMICHOV)]
import pinned  # noqa: E402

SPACING = 32.0          # district street-lamp spacing (fixtures.lighting)
KERB_SET = 0.35         # post centre behind the road edge, m (design)
POST = 0.182            # placement half-size, as fixtures.lighting
CONTACT = 0.147         # collision half-size, as fixtures.lighting
JUNCTION_CLEAR = 12.0   # keep junction sight discs and turning sweeps clear
ZEBRA_CLEAR = 4.0       # from a #334 zebra centre
DOOR_CLEAR = 3.0        # from a #337 door landing
EXISTING_CLEAR = 16.0   # fixtures.lighting skips infill within 16 m of a lamp
PLAYER = 0.28           # WalkContacts half-size; 0.396 m at 45°
PLAYER_DIAG = PLAYER * math.sqrt(2)
SHIFTS = (0, 2, -2, 4, -4, 6, -6, 8, -8)
LENS = (0.0, 7.30 + 0.271, 1.72 + 0.05)   # lamp(): lens quad centre in the post frame
DOOR_LENS_H = 2.86      # above the door landing: door head 2.8 m (#337) + lintel
RANGE2 = 380.0          # PragueSurface: falloff reaches zero at d² = 380
FIELD_R = 52.0          # LampField radius
SLOTS = 8


def load():
    c = json.loads(pinned.path('route', 'contract.json').read_text(encoding='utf-8'))
    g = json.loads(pinned.path('route', 'prototype.geojson').read_text(encoding='utf-8'))
    kinds = {f['properties']['kind']: shape(f['geometry']) for f in g['features']}
    marks = json.loads(pinned.path('markings', 'layout.json').read_text(encoding='utf-8'))
    corner = json.loads(pinned.path('corner', 'corner.json').read_text(encoding='utf-8'))
    checks = json.loads(pinned.path('corner', 'checks.json').read_text(encoding='utf-8'))
    houses = json.loads(pinned.path('houses', 'osm-buildings.json').read_text(encoding='utf-8'))
    osm = json.loads((HERE / 'osm-evidence.json').read_text(encoding='utf-8'))
    return c, kinds, marks, corner, checks, houses, osm


def existing_lamps(around):
    """Lens centres the game collects today (LampField.Collect), near the route."""
    sys.path.insert(0, str(SMICHOV.parent / 'Flats' / 'CityLamp'))
    from lamp import read_pack
    res = SMICHOV.parents[1] / 'Assets/PragueDrive/Resources/Smichov'
    out = []
    for name, keep in (('Fixtures', lambda b: True),
                       ('Domovy', lambda b: b['name'] == 'Domovy · side entry lamp'),
                       ('Konvarce', lambda b: b['name'] == 'Konvářce awning lamps'),
                       ('Terminal', lambda b: b['name'].startswith(('Terminal edge Furniture ',
                                                                     'South hill Furniture ')))):
        for b in read_pack(res / f'{name}.bytes'):
            if b['mode'] != 'unlit' or 'colors' not in b or not keep(b):
                continue
            out += lens_centres(b['positions'], b['colors'])
    pts = np.array(out)
    return pts[sh.distance(sh.points(pts[:, [0, 2]]), around) < 80]


def lens_centres(p, c):
    """Python copy of LampField.Collect."""
    out, i = [], 0
    while i < len(p):
        if not (c[i, 0] == 255 and ((c[i, 1] == 237 and c[i, 2] == 199) or (c[i, 1] == 243 and c[i, 2] == 212))):
            i += 1
            continue
        start, total = i, np.zeros(3)
        while True:
            total += p[i]
            i += 1
            if not (i < len(p) and (c[i] == c[start]).all() and ((p[i] - p[start]) ** 2).sum() < 1):
                break
        out.append(total / (i - start))
    return out


def plan(c, kinds, marks, corner, checks, houses, osm, existing):
    road, foot = kinds['road'], kinds['footway']
    line = LineString(c['centreline_xz'])
    walls = [Polygon(np.array(w['outline']).reshape(-1, 2)) for w in houses['ways']]
    walls.append(Polygon([w['a'] for w in corner['walls']]))
    walls = sh.union_all([w.buffer(0) for w in walls])
    walk = sh.union_all([foot, Polygon(checks['forecourt']).buffer(0)])
    zebras = [(m['x'], m['z']) for m in marks['items'] if m['kind'] == 'zebra']
    doors = [tuple(d['landing']) for d in checks['doors']]
    junctions = [tuple(j['xz']) for j in c['junctions']]
    joins = [tuple(j['xz']) for j in c['joins']]
    old = [tuple(p[[0, 2]]) for p in existing]
    placed, rejected = [], []
    side = 1
    for k, s0 in enumerate(np.arange(SPACING / 2, line.length, SPACING)):
        best = None
        for sd in (side, -side):
            for shift in SHIFTS:
                s = s0 + shift
                if not 0 < s < line.length:
                    continue
                why = None
                a, b = line.interpolate(s - .5), line.interpolate(s + .5)
                tx, tz = (b.x - a.x), (b.y - a.y)
                n = math.hypot(tx, tz)
                tx, tz = tx / n, tz / n
                nx, nz = tz * sd, -tx * sd           # sd=+1: right of travel
                p = line.interpolate(s)
                # Walk out from the centreline to the road edge on this side.
                edge = next((d for d in np.arange(2.0, 8.0, .05)
                             if not road.contains(Point(p.x + nx * d, p.y + nz * d))), None)
                if edge is None:
                    why = 'no road edge'
                else:
                    d = edge + KERB_SET
                    x, z = p.x + nx * d, p.y + nz * d
                    yaw = math.degrees(math.atan2(-nx, -nz)) % 360   # arm over the road
                    box = sh.box(x - POST, z - POST, x + POST, z + POST)
                    behind = Point(x + nx * (POST + PLAYER_DIAG + .02), z + nz * (POST + PLAYER_DIAG + .02))
                    near = lambda pts, r: any(math.hypot(x - u, z - v) < r for u, v in pts)
                    if not walk.contains(box):
                        why = 'post not on footway'
                    elif road.distance(box) < .05:
                        why = 'touches road'
                    elif near(junctions, JUNCTION_CLEAR):
                        why = 'junction sight disc'
                    elif near(zebras, ZEBRA_CLEAR):
                        why = 'zebra'
                    elif near(doors, DOOR_CLEAR):
                        why = 'corner door'
                    elif near(old, EXISTING_CLEAR) or near([(q['x'], q['z']) for q in placed], SPACING * .6):
                        why = 'existing lamp nearby'
                    elif not walk.buffer(.01).contains(behind.buffer(PLAYER_DIAG, quad_segs=8)) \
                            or walls.intersects(behind.buffer(PLAYER_DIAG, quad_segs=8)):
                        why = 'no 0.28 m player passage behind post'
                    else:
                        best = dict(kind='street_lamp', s=round(s, 2), side='right' if sd > 0 else 'left',
                                    x=round(x, 3), z=round(z, 3), yaw=round(yaw, 3),
                                    road_edge_gap_m=round(road.distance(box), 3),
                                    evidence='estimate: legs tagged lit=yes, no mapped post')
                if why:
                    rejected.append(dict(s=round(s, 2), side=sd, reason=why))
                else:
                    break
            if best:
                break
        if best:
            placed.append(best)
            side = -1 if best['side'] == 'right' else 1
        else:
            side = -side
    # Doors: one lens over each #337 door, set on its wall.
    lenses = []
    for d in checks['doors']:
        wall = corner['walls'][d['wall']]
        a, b = np.array(wall['a']), np.array(wall['b'])
        t = (b - a) / np.linalg.norm(b - a)
        at = a + t * d['u']
        out = np.array(d['landing']) - at
        out /= np.linalg.norm(out)
        x, z = at + out * .14
        lenses.append(dict(kind='door_lens', door=d['kind'], x=round(float(x), 3), z=round(float(z), 3),
                           yaw=round(math.degrees(math.atan2(out[0], out[1])) % 360, 3),
                           landing=d['landing'], width=round(min(.8, d['door_width_m'] - .2), 2),
                           evidence='design: #337 door position, lamp itself not mapped'))
    return placed, lenses, rejected, junctions, joins


def lamp_lights(placed, lenses, height):
    pts = []
    for p in placed:
        a = math.radians(p['yaw'])
        x = p['x'] + math.sin(a) * LENS[2]
        z = p['z'] + math.cos(a) * LENS[2]
        pts.append((x, height(p['x'], p['z']) + LENS[1], z))
    for d in lenses:
        pts.append((d['x'], height(*d['landing']) + DOOR_LENS_H, d['z']))
    return np.array(pts)


def lit(points, lamps, camera=None):
    """PragueSurface lamp diffuse on an upward ground normal; slot selection from LampField."""
    out = np.zeros(len(points))
    for i, q in enumerate(points):
        if len(lamps) == 0:
            continue
        cam = q + (0, 1.6, 0) if camera is None else camera
        d2c = ((lamps - cam) ** 2).sum(1)
        order = np.argsort(d2c)
        keep = order[:SLOTS + 1]
        dist = np.full(SLOTS + 1, FIELD_R ** 2)
        dist[:len(keep)] = np.minimum(d2c[keep], FIELD_R ** 2)
        w = np.clip((dist[SLOTS] - dist[:SLOTS]) / 650, 0, 1)
        w = w * w * (3 - 2 * w)
        for j, idx in enumerate(keep[:SLOTS]):
            if d2c[idx] >= FIELD_R ** 2:
                continue
            off = lamps[idx] - q
            d2 = max((off ** 2).sum(), .04)
            dy = off[1] / math.sqrt(d2)
            cone = np.clip(.28 + dy, 0, 1)
            fall = w[j] * cone * max(0, 1 - d2 / RANGE2)
            out[i] += fall * max(dy, 0) * 20 / (11 + d2)
    return out


def measure(c, kinds, placed, lenses, existing, height):
    road, foot = kinds['road'], kinds['footway']
    new = lamp_lights(placed, lenses, height)
    both = np.vstack([existing, new])
    line = LineString(c['centreline_xz'])
    # Centreline every 2 m: how many lamps compete for the 8 slots.
    cl = np.array([[line.interpolate(s).x, line.interpolate(s).y] for s in np.arange(0, line.length, 2)])
    cy = height(cl[:, 0], cl[:, 1])
    c3 = np.column_stack([cl[:, 0], cy, cl[:, 1]])
    within = lambda L: [int((((L - (q + (0, 1.6, 0))) ** 2).sum(1) < FIELD_R ** 2).sum()) for q in c3]
    before_n, after_n = within(existing), within(both)
    road_before, road_after = lit(c3, existing), lit(c3, both)
    # Shipped ground beside the joins: grid outside the new paving, within 25 m of the lamps.
    xs, zs = np.meshgrid(np.arange(40, 380, 2.0), np.arange(-230, 20, 2.0))
    g = np.column_stack([xs.ravel(), zs.ravel()])
    new_area = sh.union_all([road, foot]).buffer(1)
    gp = sh.points(g)
    near = sh.distance(gp, sh.MultiPoint(new[:, [0, 2]])) < 25
    shipped = near & ~sh.contains(new_area, gp)
    g = g[shipped]
    g3 = np.column_stack([g[:, 0], height(g[:, 0], g[:, 1]), g[:, 1]])
    gb, ga = lit(g3, existing), lit(g3, both)
    delta = ga - gb
    return dict(
        new_lights=len(new), slots=SLOTS,
        centreline_samples=len(c3),
        lamps_within_52m_before=dict(max=max(before_n), median=float(np.median(before_n))),
        lamps_within_52m_after=dict(max=max(after_n), median=float(np.median(after_n)),
                                    samples_over_8=int(sum(n > SLOTS for n in after_n))),
        route_diffuse_before=dict(median=round(float(np.median(road_before)), 4),
                                  dark_share_under_0_02=round(float((road_before < .02).mean()), 3)),
        route_diffuse_after=dict(median=round(float(np.median(road_after)), 4),
                                 dark_share_under_0_02=round(float((road_after < .02).mean()), 3)),
        shipped_ground_samples=int(len(g)),
        shipped_ground_brighter_over_0_01=int((delta > .01).sum()),
        shipped_ground_darker_over_0_01=int((delta < -.01).sum()),
        shipped_ground_max_darker=round(float(-delta.min()), 4) if len(delta) else 0.0,
        shipped_ground_max_brighter=round(float(delta.max()), 4) if len(delta) else 0.0,
    ), (cl, road_before, road_after, existing, new)


def installed_batches():
    """Fixtures.bytes batches; the unlit lenses register with LampField."""
    import fixtures
    from geometry import elevation
    from surfaces import CURB
    data = json.loads((HERE / 'placements.json').read_text(encoding='utf-8'))
    scene = fixtures.Scene(None)
    for p in data['placed']:
        scene.origin(p['x'], float(elevation(p['x'], p['z'])) + CURB, p['z'], p['yaw'], 0)
        scene.lamp()
    for d in data['doors']:
        y = float(elevation(*d['landing'])) + CURB + DOOR_LENS_H
        scene.origin(d['x'], y, d['z'], d['yaw'], 0)
        h = d['width'] / 2
        # Thin dark housing and one downward lens, like domovy_light().
        scene.box(0, .03, -.02, d['width'] + .08, .06, .16, fixtures.INK)
        scene.face([(-h, -.005, -.08), (h, -.005, -.08), (h, -.005, .04), (-h, -.005, .04)][::-1],
                   'fff3d4', 'unlit')
    for batch in scene.batches.values():
        batch['name'] = 'ReturnLighting ' + batch['name']
    return scene.batches


def contacts():
    """Collision rows [x, z, halfWidth, halfLength, yaw] for street.obstacles()."""
    data = json.loads((HERE / 'placements.json').read_text(encoding='utf-8'))
    return [[p['x'], p['z'], CONTACT, CONTACT, p['yaw']] for p in data['placed']]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    from geometry import elevation
    c, kinds, marks, corner, checks, houses, osm = load()
    line = LineString(c['centreline_xz'])
    existing = existing_lamps(line.buffer(60))
    placed, lenses, rejected, _, _ = plan(c, kinds, marks, corner, checks, houses, osm, existing)
    placements = dict(
        about='Lamp posts on the #324 footway and two door lenses at the #337 corner. '
              'Positions are design estimates: the route legs carry lit=yes in OSM, but no '
              'highway=street_lamp node is mapped on them (osm-evidence.json).',
        frame='game metres, +X east, +Z north; yaw 0 = lamp arm points north',
        pins=pinned.shas(), placed=placed, doors=lenses)
    height = lambda x, z: elevation(x, z)
    stats, _ = measure(c, kinds, placed, lenses, existing, height)
    import fixtures  # noqa: F401  (needs the district path for the scene palette)
    batches = installed_batches_from(placements)
    tris = {v['name']: len(v['indices']) // 3 for v in batches.values()}
    results = dict(
        pins=pinned.shas(), pin_sha256=pinned.hashes(),
        osm=dict(street_lamps_within_40m=len(osm['street_lamps']),
                 mapped_lamps=[{k: l[k] for k in ('id', 'offset_m', 's_m')} for l in osm['street_lamps']],
                 route_ways_lit_yes=sorted({w['name'] for w in osm['ways_touching_route']
                                            if w['lit'] == 'yes' and w['name'] and w['highway'] != 'busway'}),
                 route_ways_lit_untagged=sorted({w['name'] for w in osm['ways_touching_route']
                                                 if w['lit'] is None and w['name']})),
        existing_lenses_within_80m=int(len(existing)),
        placed=len(placed), door_lenses=len(lenses),
        rejections=dict(sorted({r['reason']: sum(1 for q in rejected if q['reason'] == r['reason'])
                                for r in rejected}.items())),
        min_road_edge_gap_m=min(p['road_edge_gap_m'] for p in placed),
        saloon_body_on_centreline_min_gap_m=round(min(
            line.distance(sh.box(p['x'] - CONTACT, p['z'] - CONTACT, p['x'] + CONTACT, p['z'] + CONTACT))
            for p in placed) - .90, 3),
        triangles=tris, triangles_total=sum(tris.values()), batches=len(tris),
        contact_boxes=len(placed), uvs=0, **stats)
    out = {'placements.json': json.dumps(placements, indent=1, ensure_ascii=False) + '\n',
           'results.json': json.dumps(results, indent=1, ensure_ascii=False) + '\n'}
    stale = [n for n, t in out.items() if not (HERE / n).exists() or (HERE / n).read_text(encoding='utf-8') != t]
    if args.check:
        if stale:
            sys.exit('stale: ' + ', '.join(stale))
        print('placements.json and results.json are current')
        return
    for n, t in out.items():
        (HERE / n).write_text(t, encoding='utf-8')
    print(json.dumps(results, indent=1, ensure_ascii=False)[:3000])


def installed_batches_from(placements):
    path = HERE / 'placements.json'
    old = path.read_text(encoding='utf-8') if path.exists() else None
    path.write_text(json.dumps(placements, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    try:
        return installed_batches()
    finally:
        if old is None:
            path.unlink()
        else:
            path.write_text(old, encoding='utf-8')


if __name__ == '__main__':
    main()
