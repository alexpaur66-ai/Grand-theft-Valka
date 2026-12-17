"""Lowered kerbs at mapped crossings on the playable Anděl stretch (tasks 200–202).

Reads the checked-in OSM extract (osm-kerbs.json, ODbL), ranks every crossing
by how well its kerb ends are evidenced, fits each chosen end against the
game's own road edge and pavement, and describes one consistent transition:
the granite kerb drops to the mapped lip over a taper, and the pavement behind
it slopes down at no more than 1:12.

    python3 unity/Tools/Smichov/KerbRamps/kerb_ramps.py              # evidence.csv + ramps.json
    python3 unity/Tools/Smichov/KerbRamps/kerb_ramps.py --bake DIR   # scratch mesh, never into Resources
    python3 unity/Tools/Smichov/KerbRamps/kerb_ramps.py --check      # outputs are current

Nothing here writes to Resources or changes the shared bake.
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from geometry import elevation  # noqa: E402
from surfaces import CURB, make_layers  # noqa: E402
from markings import ZEBRA_LENGTH  # noqa: E402

# Production kerb strip, from street.kerbs(): fascia top and cap top above the
# road surface, and the cap width.
FASCIA, CAP, CAP_WIDTH = .12, .148, .19
# Mapped lip heights. The OSM wiki's Key:kerb table gives flush "~0 cm" and
# lowered "≲3 cm"; these are the tag's convention, not measurements here.
LIP = {'flush': 0.0, 'lowered': .03}
GRADE = 1 / 12            # steepest ramp: a common accessibility limit (assumption, see README)
TAPER = 1.0               # kerb taper on each side of the opening, m (estimate)
LANDING = .90             # level pavement kept behind the ramp, m (estimate)
WIDTH = ZEBRA_LENGTH      # opening = the game's own zebra bar length, 3.60 m
GT_TYRE_RADIUS = .309     # DriveModel.TyreRadius
RIGID_STOP = .058         # DriveRide rigid stop above which heave jumps in one tick


def load():
    return json.loads((HERE / 'osm-kerbs.json').read_text(encoding='utf-8'))


def route_line():
    with (HERE.parent / 'data/route.csv').open(encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    return LineString([(float(r['x']), float(r['z'])) for r in rows]), rows


def kerb_kind(node):
    t = node['tags']
    if t.get('barrier') == 'kerb' or 'kerb' in t:
        return t.get('kerb', 'unspecified')
    return None


def crossings(data, layers):
    """Every mapped crossing footway that meets the game's road edge, with its evidence."""
    nodes = {n['id']: n for n in data['nodes']}
    road = layers['road']
    edge = road.boundary
    route, rows = route_line()
    out = []
    for way in data['ways']:
        if way['tags'].get('footway') != 'crossing' or len(way['xz']) < 2:
            continue
        line = LineString(way['xz'])
        hits = sh.get_parts(line.intersection(edge))
        hits = [h for h in hits if h.geom_type == 'Point']
        kerbs = [nodes[i] for i in way['kerb_nodes'] if kerb_kind(nodes[i])]
        ends = []
        for h in hits:
            near = min(kerbs, key=lambda k: Point(k['x'], k['z']).distance(h), default=None)
            d = Point(near['x'], near['z']).distance(h) if near else None
            ends.append(dict(x=round(h.x, 3), z=round(h.y, 3), node=near['id'] if near and d < 4 else None,
                             kind=kerb_kind(near) if near and d < 4 else None,
                             tactile=near['tags'].get('tactile_paving') if near and d < 4 else None,
                             offset=round(d, 2) if d is not None else None))
        tagged = [e for e in ends if e['kind'] in LIP]
        signals = [nodes[i]['tags'].get('crossing') for i in way['kerb_nodes'] if nodes[i]['tags'].get('highway') == 'crossing']
        mid = line.interpolate(.5, normalized=True)
        s = route.project(mid)
        rank = 'A' if ends and len(tagged) == len(ends) and len(ends) >= 2 else 'B' if tagged else 'C'
        out.append(dict(way=way['id'], version=way['version'], timestamp=way['timestamp'], rank=rank,
                        route_s=round(s, 1), route_offset=round(route.distance(mid), 1),
                        control=','.join(sorted(set(filter(None, signals)))), ends=ends))
    out.sort(key=lambda c: ('ABC'.index(c['rank']), c['route_s']))
    return out


def driveways(data):
    """Service roads on the Na Konvářce climb. No kerb tag: listed, never built."""
    return [dict(way=w['id'], version=w['version'], first=w['xz'][0], last=w['xz'][-1])
            for w in data['ways'] if w['area'] == 'konvarce' and w['tags'].get('highway') == 'service']


def frame(layers, x, z):
    """Unit tangent along the road edge and normal pointing onto the pavement."""
    edge = layers['road'].boundary
    p = Point(x, z)
    s = edge.project(p)
    a = np.array(edge.interpolate(s - .5).coords[0])
    b = np.array(edge.interpolate(s + .5).coords[0])
    t = (b - a) / np.linalg.norm(b - a)
    n = np.array([-t[1], t[0]])
    if layers['road'].contains(Point(*(np.array([x, z]) + .3 * n))):
        n = -n
    return t, n


def pavement_depth(layers, x, z, n, limit=6.0):
    """Clear raised pavement behind the kerb along n, before road, grass or a building."""
    walk = layers['sidewalk']
    ray = LineString([(x, z), (x + limit * n[0], z + limit * n[1])])
    inside = ray.intersection(walk)
    if inside.is_empty:
        return 0.0
    parts = sorted(sh.get_parts(inside), key=lambda g: Point(x, z).distance(g))
    first = parts[0]
    if Point(x, z).distance(first) > .05:
        return 0.0
    return float(max(Point(x, z).distance(Point(c)) for c in first.coords))


def ramp(layers, end, obstacles):
    x, z, lip = end['x'], end['z'], LIP[end['kind']]
    t, n = frame(layers, x, z)
    available = pavement_depth(layers, x, z, n)
    # The ramp starts at the back edge of the cap, where it shares the cap's
    # height, and climbs to the pavement over the rest of the depth.
    need = CAP_WIDTH + (CURB - lip) / GRADE
    depth = min(need, max(0.0, available - LANDING))
    grade = (CURB - lip) / (depth - CAP_WIDTH) if depth > CAP_WIDTH else float('inf')
    p = np.array([x, z])
    half = WIDTH / 2
    foot = sh.Polygon([p - (half + TAPER) * t, p + (half + TAPER) * t,
                       p + (half + TAPER) * t + depth * n, p - (half + TAPER) * t + depth * n])
    # A post in the wings stays where it is; one in the opening blocks the ramp.
    opening = sh.Polygon([p - half * t, p + half * t, p + half * t + depth * n, p - half * t + depth * n])
    blocked = [o for o in obstacles if opening.intersects(o[1])]
    beside = [o for o in obstacles if foot.intersects(o[1]) and not opening.intersects(o[1])]
    # Drainage: the opening should not be a low point along the kerb line.
    along = np.linspace(-half - TAPER - 3, half + TAPER + 3, 31)
    ground = np.array([elevation(*(p + a * t)) for a in along])
    centre = ground[len(along) // 2]
    ponding = bool(centre < ground[0] - .01 and centre < ground[-1] - .01)
    return dict(x=x, z=z, tangent=[round(v, 4) for v in t], normal=[round(v, 4) for v in n], kind=end['kind'],
                node=end['node'], lip_m=lip, width_m=WIDTH, taper_m=TAPER, depth_m=round(depth, 3),
                available_m=round(available, 2), grade=round(grade, 4), cross_fall=round(float(abs(ground[-1] - ground[0]) / (along[-1] - along[0])), 4),
                ponding=ponding, tactile=end['tactile'], obstacles=[o[0] for o in blocked], beside=[o[0] for o in beside],
                footprint=[[round(a, 3), round(b, 3)] for a, b in foot.exterior.coords[:-1]])


def kerb_heights(along, lip):
    """Fascia and cap tops above the road at a distance along the kerb from the opening centre."""
    a = abs(along)
    half = WIDTH / 2
    f = np.clip((a - half) / TAPER, 0, 1)
    cap = lip + (CAP - lip) * f
    # Keep the production 2.8 cm cap bevel: the fascia stops below the cap.
    fascia = np.maximum(-.06, cap - (CAP - FASCIA))
    return fascia, cap


def pavement_height(r, x, z):
    """Raised pavement height above local road level inside a ramp footprint, else CURB."""
    d = np.array([x - r['x'], z - r['z']])
    t, n = np.array(r['tangent']), np.array(r['normal'])
    a, b = d @ t, d @ n
    half = WIDTH / 2
    if b < 0 or b > r['depth_m'] or abs(a) > half + TAPER:
        return CURB
    if b <= CAP_WIDTH:
        # Under the cap: report the cap top so the surfaces meet.
        return float(min(CURB, kerb_heights(a, r['lip_m'])[1]))
    # Start at the back of the cap with the cap's own height (capped at the
    # pavement level, as in production, where the 14.8 cm cap stands 8 mm
    # proud of the 14 cm pavement), then rise linearly to CURB at depth_m.
    base = min(CURB, float(kerb_heights(a, r['lip_m'])[1]))
    f = (b - CAP_WIDTH) / (r['depth_m'] - CAP_WIDTH)
    return float(min(CURB, base + (CURB - base) * f))


def collisions():
    out = []
    for f in sorted((HERE.parent / 'data').glob('*-collisions.json')):
        for i, (x, z, hw, hl, yaw) in enumerate(json.loads(f.read_text())):
            a = np.radians(yaw)
            u, v = np.array([np.cos(a), -np.sin(a)]), np.array([np.sin(a), np.cos(a)])
            c = np.array([x, z])
            box = sh.Polygon([c + hw * u + hl * v, c - hw * u + hl * v, c - hw * u - hl * v, c + hw * u - hl * v])
            out.append((f'{f.stem}[{i}]', box))
    return out


def choose(found, layers, limit=4):
    """Tagged kerb ends on a game kerb near the drive, with room for the ramp and a clear opening.

    A crossing whose other end falls inside the game's widened carriageway
    (tram track merged into the road) keeps only its matched end.
    """
    obs = collisions()
    sites = []
    for c in found:
        if c['rank'] == 'C' or c['route_offset'] > 30:
            continue
        ramps = []
        for e in c['ends']:
            if e['kind'] not in LIP or e['offset'] is None or e['offset'] > 2.5:
                continue
            r = ramp(layers, e, obs)
            r['usable'] = r['grade'] <= GRADE + 1e-6 and not r['obstacles']
            ramps.append(r)
        ok = any(r['usable'] for r in ramps)
        reasons = sorted({('steeper than 1:12, pavement too narrow' if r['grade'] > GRADE + 1e-6 else 'post in the opening')
                          for r in ramps if not r['usable']})
        sites.append(dict(way=c['way'], rank=c['rank'], route_s=c['route_s'], route_offset=c['route_offset'],
                          control=c['control'], chosen=ok, ramps=ramps, reason='; '.join(reasons)))
    order = sorted([s for s in sites if s['chosen']], key=lambda s: (s['route_offset'], s['route_s']))
    keep = order[:limit]
    for s in sites:
        if s['chosen'] and s not in keep:
            s['chosen'], s['reason'] = False, 'further from the drive than the first four'
    return sites


def evidence_csv(found):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['rank', 'osm_way', 'way_version', 'way_timestamp', 'route_s_m', 'route_offset_m', 'control',
                'end', 'x', 'z', 'kerb_node', 'kerb', 'tactile_paving', 'node_to_game_edge_m'])
    for c in found:
        for i, e in enumerate(c['ends'] or [{}]):
            w.writerow([c['rank'], c['way'], c['version'], c['timestamp'], c['route_s'], c['route_offset'], c['control'],
                        i, e.get('x', ''), e.get('z', ''), e.get('node') or '', e.get('kind') or '',
                        e.get('tactile') or '', '' if e.get('offset') is None else e['offset']])
    return buf.getvalue()


def build():
    data = load()
    layers = make_layers()
    found = crossings(data, layers)
    sites = choose(found, layers)
    doc = dict(source='osm-kerbs.json (OpenStreetMap, ODbL 1.0)', units='metres, +X east, +Y up, +Z north',
               assumptions=dict(lip=LIP, grade=GRADE, taper_m=TAPER, landing_m=LANDING, width_m=WIDTH),
               sites=sites, konvarce_service_roads_not_built=driveways(data))
    return evidence_csv(found), json.dumps(doc, ensure_ascii=False, indent=1) + '\n'


def bake(directory):
    """Scratch mesh: lowered kerb strips and ramp patches as plain JSON triangles."""
    doc = json.loads((HERE / 'ramps.json').read_text(encoding='utf-8'))
    meshes = []
    for site in doc['sites']:
        if not site['chosen']:
            continue
        for r in site['ramps']:
            if not r['usable']:
                continue
            t, n, p = np.array(r['tangent']), np.array(r['normal']), np.array([r['x'], r['z']])
            span = WIDTH / 2 + TAPER
            along = np.linspace(-span, span, int(span * 2 / .1) + 1)
            fascia, cap = kerb_heights(along, r['lip_m'])
            strip = []
            for a, f, c in zip(along, fascia, cap):
                # Like street.kerbs(), each vertex sits on the terrain below it.
                q = p + a * t
                strip.append([[*v, elevation(*v) + y] for v, y in ((q, f), (q + .028 * n, c), (q + CAP_WIDTH * n, c))])
            grid = []
            for b in np.linspace(CAP_WIDTH, r['depth_m'], 8):
                row = []
                for a in along:
                    q = p + a * t + b * n
                    row.append([*q, elevation(*q) + pavement_height(r, *q)])
                grid.append(row)
            meshes.append(dict(site=site['way'], node=r['node'], kerb=strip, pavement=grid))
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'kerb-ramps-scratch.json').write_text(json.dumps(meshes), encoding='utf-8')
    return meshes


def seams(meshes):
    """Largest vertical gap between each ramp's cap back edge and its first pavement row.

    Both vertex rows sit at the same x, z, so any gap is a visible step. Where
    the cap stands above the pavement level (outside the opening) the gap is
    the production 8 mm cap upstand, reported separately.
    """
    out = []
    for m in meshes:
        k, g = np.array(m['kerb']), np.array(m['pavement'])
        back, first = k[:, 2], g[0]
        xz = np.abs(back[:, :2] - first[:, :2]).max()
        d = back[:, 2] - first[:, 2]
        cap = back[:, 2] - np.array([elevation(x, z) for x, z in back[:, :2]])
        low = cap <= CURB + 1e-9
        out.append(dict(node=m['node'], xz_mismatch_m=float(xz),
                        opening_gap_m=float(np.abs(d[low]).max()) if low.any() else 0.0,
                        upstand_m=float(np.abs(d[~low]).max()) if (~low).any() else 0.0))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--check', action='store_true')
    p.add_argument('--bake', metavar='DIR')
    a = p.parse_args()
    if a.bake:
        m = bake(a.bake)
        print(len(m), 'scratch ramps in', a.bake)
        for r in seams(m):
            print(f"node {r['node']}: cap/pavement gap {r['opening_gap_m'] * 1000:.2f} mm where they share a height, "
                  f"production upstand {r['upstand_m'] * 1000:.2f} mm beside the opening")
        return 0
    ev, rj = build()
    targets = {HERE / 'evidence.csv': ev, HERE / 'ramps.json': rj}
    if a.check:
        stale = [f.name for f, text in targets.items() if f.read_text(encoding='utf-8') != text]
        print('stale: ' + ', '.join(stale) if stale else 'evidence.csv and ramps.json are current')
        return 1 if stale else 0
    for f, text in targets.items():
        f.write_text(text, encoding='utf-8')
    doc = json.loads(rj)
    for s in doc['sites']:
        print(s['way'], s['rank'], s['route_s'], s['route_offset'], 'chosen' if s['chosen'] else 'skipped', s['reason'],
              [(r['node'], r['kind'], r['depth_m'], r['grade'], r['obstacles'], r['beside'], r['ponding']) for r in s['ramps']])
    return 0


if __name__ == '__main__':
    sys.exit(main())
