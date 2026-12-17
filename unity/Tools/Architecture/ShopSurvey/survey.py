#!/usr/bin/env python3
"""Shop survey of the visible Anděl shopping street (tasks 263–265).

Reads the game's own inputs read-only and writes survey.json:

* the Plzeňská frontages inside the study window (x -47…+33, the first
  80 m east of the Nový Smíchov corner on Plzeňská), from
  Smichov/data/buildings.json and Architecture/andel.json;
* their distance to the drive line (route.csv), as a setback check;
* the Zlatý Anděl ground-floor bays (andel-bays.json) and how many awning
  panels andel.mjs draws for each (one per mullion module);
* every category point in osm-points.json projected on its nearest
  frontage, so tenant evidence and game bays can be compared.

No network. Run: python3 -I survey.py [--check]
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent
SMICHOV = ARCH.parent / 'Smichov'
WINDOW = (-47.0, 33.0)      # x range, metres east; 80 m
NORTH = ('35184401000471', '35184401000472')  # 232/4, 23/2
MALL = '35184754932174'
MODULE = 1.35               # andel.mjs mullion pitch
ORIGIN = (14.403841, 50.072006)


def ecef(lon, lat):
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    lo, la = math.radians(lon), math.radians(lat)
    n = a / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return (n * math.cos(la) * math.cos(lo), n * math.cos(la) * math.sin(lo),
            n * (1 - e2) * math.sin(la))


def xz(lon, lat):
    """Tangent-plane metres, as in Smichov/data/SOURCES.md."""
    o, p = ecef(*ORIGIN), ecef(lon, lat)
    d = [p[i] - o[i] for i in range(3)]
    lo, la = math.radians(ORIGIN[0]), math.radians(ORIGIN[1])
    east = (-math.sin(lo), math.cos(lo), 0)
    north = (-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la))
    return (sum(d[i] * east[i] for i in range(3)), sum(d[i] * north[i] for i in range(3)))


def route():
    with open(SMICHOV / 'data' / 'route.csv', newline='', encoding='utf-8') as f:
        return [(float(r['s_m']), float(r['x']), float(r['z'])) for r in csv.DictReader(f)]


def seg_dist(p, a, b):
    ax, az = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + az * az
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * az) / L2))
    q = (a[0] + t * ax, a[1] + t * az)
    return math.hypot(p[0] - q[0], p[1] - q[1]), t


def nearest(p, line):
    best = None
    for (_, x0, z0), (_, x1, z1) in zip(line, line[1:]):
        d, t = seg_dist(p, (x0, z0), (x1, z1))
        if best is None or d < best[0]:
            best = (d, (x0 + t * (x1 - x0), z0 + t * (z1 - z0)))
    return best[1]


def to_route(p, line):
    best = None
    for (s0, x0, z0), (s1, x1, z1) in zip(line, line[1:]):
        d, t = seg_dist(p, (x0, z0), (x1, z1))
        if best is None or d < best[0]:
            best = (d, s0 + t * (s1 - s0))
    return best


def edges_of(ring):
    return [(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))]


def frontages():
    """Edges inside the window that face the street (normal has a z part
    towards Plzeňská). Returns dicts with building, edge, ends, length."""
    out = []
    houses = {b['id']: b for b in json.loads((SMICHOV / 'data' / 'buildings.json').read_text(encoding='utf-8'))}
    for hid in NORTH + (MALL,):
        o = houses[hid]['outline']
        ring = [(o[i], o[i + 1]) for i in range(0, len(o), 2)]
        for i, (a, b) in enumerate(edges_of(ring)):
            out.append({'building': hid, 'edge': i, 'a': a, 'b': b, 'c': centroid(ring)})
    andel = json.loads((ARCH / 'andel.json').read_text(encoding='utf-8'))['levels'][0]['rings'][0]
    for i, (a, b) in enumerate(edges_of([tuple(p) for p in andel])):
        out.append({'building': 'andel', 'edge': i, 'a': a, 'b': b,
                    'c': centroid([tuple(p) for p in andel])})
    line = route()
    keep = []
    for e in out:
        (ax, az), (bx, bz) = e['a'], e['b']
        L = math.hypot(bx - ax, bz - az)
        mid = ((ax + bx) / 2, (az + bz) / 2)
        if L < .5 or not (WINDOW[0] <= mid[0] <= WINDOW[1]):
            continue
        d, s = to_route(mid, line)
        if d > 30 or facing(e, line) < .3:
            continue
        e.update(facing=round(facing(e, line), 2), length=round(L, 2), mid=[round(mid[0], 2), round(mid[1], 2)],
                 route_s=round(s, 1), route_distance=round(d, 2))
        keep.append(e)
    return keep


def centroid(ring):
    return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))


def outward(e):
    (ax, az), (bx, bz) = e['a'], e['b']
    L = math.hypot(bx - ax, bz - az)
    n = ((bz - az) / L, -(bx - ax) / L)
    mid = ((ax + bx) / 2, (az + bz) / 2)
    if (mid[0] - e['c'][0]) * n[0] + (mid[1] - e['c'][1]) * n[1] < 0:
        n = (-n[0], -n[1])
    return n


def facing(e, line):
    """Cosine between the outward normal and the direction to the nearest
    route point. Street walls score near 1, back and party walls below 0."""
    n = outward(e)
    mid = ((e['a'][0] + e['b'][0]) / 2, (e['a'][1] + e['b'][1]) / 2)
    q = nearest(mid, line)
    d = (q[0] - mid[0], q[1] - mid[1])
    L = math.hypot(*d) or 1
    return (n[0] * d[0] + n[1] * d[1]) / L


def awning_panels(bays):
    """Awning panels andel.mjs draws: one per mullion module of each
    awning bay (doorless spans; a door splits the span in two)."""
    rows = []
    for edge, spec in bays['edges'].items():
        for bay in spec['bays']:
            if not bay.get('awning'):
                continue
            width = bay['to'] - bay['from']
            if bay.get('door') in (None, 'none'):
                spans = [width]
            else:
                dw = min(2.1, max(1.8, width * .32))
                spans = [.25, width - .25 - dw]  # door 'a': .25 m pier, door, rest
            n = sum(max(1, round(w / MODULE)) for w in spans if w > .75)
            rows.append({'edge': int(edge), 'from': bay['from'], 'to': bay['to'],
                         'width': round(width, 2), 'panels': n,
                         'panel_width': round(width / max(n, 1), 2)})
    return rows


def tenants(edges):
    pts = json.loads((HERE / 'osm-points.json').read_text(encoding='utf-8'))['points']
    out = []
    for p in pts:
        q = xz(p['lon'], p['lat'])
        best = None
        for e in edges:
            d, t = seg_dist(q, e['a'], e['b'])
            if best is None or d < best[0]:
                best = (d, e, t)
        row = {'node': p['node'], 'version': p['version'], 'timestamp': p['timestamp'][:10],
               'category': p['tags'].get('shop') or p['tags'].get('amenity'),
               'x': round(q[0], 2), 'z': round(q[1], 2)}
        if best and best[0] < 8 and WINDOW[0] <= q[0] <= WINDOW[1]:
            row.update(building=best[1]['building'], edge=best[1]['edge'],
                       u=round(best[2] * best[1]['length'], 2), off=round(best[0], 2))
        else:
            row['outside'] = True
        out.append(row)
    return out


def survey():
    edges = frontages()
    bays = json.loads((ARCH / 'andel-bays.json').read_text(encoding='utf-8'))
    return {
        'about': 'Plzeňská east of Nový Smíchov, x -47…+33 m. Generated by survey.py.',
        'window_x': list(WINDOW),
        'frontages': [{k: v for k, v in e.items() if k not in ('a', 'b', 'c')} |
                      {'a': [round(c, 3) for c in e['a']], 'b': [round(c, 3) for c in e['b']]}
                      for e in edges],
        'awnings_today': awning_panels(bays),
        'tenants': tenants(edges),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='compare with survey.json')
    args = ap.parse_args(argv)
    text = json.dumps(survey(), ensure_ascii=False, indent=1) + '\n'
    path = HERE / 'survey.json'
    if args.check:
        if path.read_text(encoding='utf-8') != text:
            print('survey.json is stale', file=sys.stderr)
            return 1
        print('survey.json up to date')
        return 0
    path.write_text(text, encoding='utf-8')
    print('wrote', path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
