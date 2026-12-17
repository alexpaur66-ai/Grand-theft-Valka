"""Legal car return from the Na Bělidle cut to the playable network.

Builds a directed street graph from osm-snapshot.json (ODbL), honouring
oneway, access, busway and turn-restriction tags, and searches it from the
eastbound Na Bělidle cut at (145.02, -38.02) for every place where a legal
car path re-enters a drivable line of data/roads.json (the shipped network).

  python3 -B route.py            # writes routes.json and graph.geojson
  python3 -B route.py --check    # recomputes and compares with routes.json

Rules are OSM tag semantics read in the plainest way; they are not a field
survey. Destination-only ways (access/motor_vehicle=destination) are not
used for through travel; a second search that allows them is reported
separately so the difference is visible.
"""
import argparse
import heapq
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

from shapely.geometry import LineString, Point
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path[:0] = [str(SMICHOV / 'data')]
from projection import xz  # noqa: E402

START_CUT = (145.02, -38.02)       # DriveLinks/dead-ends.csv, Na Bělidle corridor_cut
START_WAY = 608944896              # Na Bělidle, oneway=yes, west -> east
PLAYABLE_TOL = 1.5                 # m, OSM line to shipped roads.json line
SAMPLE = 1.0                       # m, spacing when testing an edge against the network
MIN_JOIN = 4.0                     # m of continuous playable edge that counts as rejoining
SKIP_START = 6.0                   # m after the cut that cannot count as a join
YES = {'yes', 'true', '1'}
CLOSED = {'no', 'private', 'agricultural', 'forestry', 'delivery', 'discouraged'}
NO_SERVICE = {'driveway', 'parking_aisle', 'drive-through', 'emergency_access'}


@lru_cache(maxsize=1)
def snapshot():
    return json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))


@lru_cache(maxsize=None)
def pos(nid):
    lon, lat = snapshot()['nodes'][str(nid)]
    e, n = xz(lon, lat)
    return (round(e, 3), round(n, 3))


def car_access(tags):
    """'yes', 'destination' or None for a private car."""
    hw = tags.get('highway')
    if hw == 'busway':
        if tags.get('motor_vehicle') in YES or tags.get('motorcar') in YES:
            return 'yes'
        return None
    if hw == 'service' and tags.get('service') in NO_SERVICE:
        return None
    value = 'yes'
    for key in ('access', 'vehicle', 'motor_vehicle', 'motorcar'):
        v = tags.get(key)
        if v is None:
            continue
        if v in CLOSED:
            value = None
        elif v == 'destination':
            value = 'destination'
        elif v in YES or v == 'permissive':
            value = 'yes'
    return value


def directions(tags):
    """(forward, backward) allowed for a private car."""
    ow = tags.get('oneway')
    if ow in YES or (ow is None and tags.get('junction') == 'roundabout'):
        return True, False
    if ow == '-1':
        return False, True
    return True, True


@lru_cache(maxsize=1)
def network():
    """Union of drivable shipped lines, same filter as DriveLinks dead_ends()."""
    roads = json.loads((SMICHOV / 'data/roads.json').read_text(encoding='utf-8'))['features']
    drv = [f for f in roads if not f['tunnel'] and f['detail'] not in ('subway', 'disused', 'corridor')
           and (f['kind'] in ('major_road', 'minor_road') or f['detail'] in ('busway', 'living_street'))]
    return unary_union([LineString(f['xz']) for f in drv])


@lru_cache(maxsize=1)
def graph():
    """Directed edges keyed by (u, v, way): length, access, tags, geometry."""
    edges = {}
    for w in snapshot()['ways']:
        acc = car_access(w['tags'])
        fwd, back = directions(w['tags'])
        refs = w['nodes']
        for a, b in zip(refs, refs[1:]):
            geo = (pos(a), pos(b))
            L = math.dist(*geo)
            for (u, v, ok) in ((a, b, fwd), (b, a, back)):
                edges[(u, v, w['id'])] = {
                    'length': L, 'access': acc if ok else None, 'name': w['tags'].get('name', ''),
                    'highway': w['tags'].get('highway'), 'reason': reason(w['tags'], acc, ok)}
    return edges


def reason(tags, acc, ok):
    if acc is None:
        if tags.get('highway') == 'busway':
            return 'busway'
        if tags.get('service') in NO_SERVICE:
            return 'service=' + tags['service']
        return 'access'
    if not ok:
        return 'oneway'
    return 'destination' if acc == 'destination' else ''


@lru_cache(maxsize=1)
def restrictions():
    """{(from_way, via_node): ('no', {to}) or ('only', {to})} for private cars."""
    out = {}
    for r in snapshot()['restrictions']:
        t = r['tags']
        kind = t.get('restriction:motorcar') or t.get('restriction', '')
        if 'motorcar' in t.get('except', '').split(';') or 'motor_vehicle' in t.get('except', '').split(';'):
            continue
        fr = [ref for typ, ref, role in r['members'] if typ == 'way' and role == 'from']
        to = [ref for typ, ref, role in r['members'] if typ == 'way' and role == 'to']
        via = [ref for typ, ref, role in r['members'] if typ == 'node' and role == 'via']
        if len(fr) != 1 or len(via) != 1 or not to:
            continue  # via-way restrictions: none in this extract are on the found routes
        mode = 'only' if kind.startswith('only_') else 'no'
        out[(fr[0], via[0])] = (mode, set(to), r['id'], t.get('except', ''))
    return out


def turn_ok(prev_way, via, next_way, prev_node, next_node):
    if prev_way == next_way and prev_node == next_node:
        return False  # no U-turn on the spot
    rule = restrictions().get((prev_way, via))
    if rule is None:
        return True
    mode, to, _, _ = rule
    return next_way in to if mode == 'only' else next_way not in to


def playable_run(u, v):
    """Distance along u->v where a continuous playable run of >= MIN_JOIN to v starts, else None."""
    a, b = pos(u), pos(v)
    L = math.dist(a, b)
    n = max(2, int(math.ceil(L / SAMPLE)) + 1)
    net = network()
    flags = []
    for i in range(n):
        t = i / (n - 1)
        p = Point(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        flags.append(net.distance(p) <= PLAYABLE_TOL)
    if not flags[-1]:
        return None
    i = n - 1
    while i > 0 and flags[i - 1]:
        i -= 1
    start = L * i / (n - 1)
    return start if L - start >= MIN_JOIN or i == 0 else None


def start_state():
    """First node east of the cut on Na Bělidle, and the distance from the cut."""
    w = next(w for w in snapshot()['ways'] if w['id'] == START_WAY)
    line = LineString([pos(r) for r in w['nodes']])
    s0 = line.project(Point(START_CUT))
    acc = 0.0
    for a, b in zip(w['nodes'], w['nodes'][1:]):
        acc += math.dist(pos(a), pos(b))
        if acc > s0 + 1e-6:
            return a, b, acc - s0, line.distance(Point(START_CUT))
    raise ValueError('cut is past the end of Na Bělidle')


def search(allow_destination=False, relax=()):
    """Edge-based Dijkstra. Returns {join_key: route} for each distinct place of re-entry."""
    edges = graph()
    out_by_node = {}
    for (u, v, w), e in edges.items():
        if e['access'] == 'yes' or (allow_destination and e['access'] == 'destination') or e['reason'] in relax:
            out_by_node.setdefault(u, []).append((v, w))
    a, b, d0, _ = start_state()
    heap = [(d0, a, b, START_WAY, ((a, b, START_WAY),))]
    seen = set()
    joins = {}
    while heap:
        d, u, v, w, path = heapq.heappop(heap)
        if (u, v, w) in seen:
            continue
        seen.add((u, v, w))
        L = edges[(u, v, w)]['length']
        run = playable_run(u, v)
        if run is not None and (d - L + run) > SKIP_START:
            key = (v, w)
            if key not in joins:
                joins[key] = {'length_new_m': round(d - L + run, 2), 'length_to_node_m': round(d, 2),
                              'join_xz': list(xz_on(u, v, run)), 'edges': list(path)}
            continue  # stop at the network; the shipped streets carry on from here
        for (n2, w2) in out_by_node.get(v, ()):
            if 'turn' not in relax and not turn_ok(w, v, w2, u, n2):
                continue
            if (v, n2, w2) in seen:
                continue
            heapq.heappush(heap, (d + edges[(v, n2, w2)]['length'], v, n2, w2, path + ((v, n2, w2),)))
    return joins


def xz_on(u, v, s):
    a, b = pos(u), pos(v)
    L = math.dist(a, b) or 1
    return (round(a[0] + (b[0] - a[0]) * s / L, 2), round(a[1] + (b[1] - a[1]) * s / L, 2))


def describe(route):
    edges = graph()
    legs = []
    for (u, v, w) in route['edges']:
        e = edges[(u, v, w)]
        if legs and legs[-1]['way'] == w:
            legs[-1]['length_m'] += e['length']
            legs[-1]['to_node'] = v
        else:
            legs.append({'way': w, 'name': e['name'], 'highway': e['highway'], 'access': e['access'],
                         'from_node': u, 'to_node': v, 'length_m': e['length']})
    _, _, d0, _ = start_state()
    first = route['edges'][0]
    legs[0]['length_m'] -= edges[first]['length'] - d0   # start at the cut, not the way's first node
    legs[0]['from_xz'] = list(START_CUT)
    for leg in legs:
        leg['length_m'] = round(leg['length_m'], 2)
    return legs


def cluster(joins):
    """Keep the shortest route per join place (joins within 15 m are one place)."""
    best = []
    for key, r in sorted(joins.items(), key=lambda kv: kv[1]['length_new_m']):
        if any(math.dist(r['join_xz'], b['join_xz']) < 15 for b in best):
            continue
        best.append(r)
    return best


def results():
    out = {'source': snapshot()['sources'], 'retrieved': snapshot()['retrieved'],
           'licence': snapshot()['licence'], 'start_cut': list(START_CUT), 'start_way': START_WAY,
           'rules': {'playable_tolerance_m': PLAYABLE_TOL, 'min_join_m': MIN_JOIN,
                     'destination_ways': 'excluded for through travel in "legal"; allowed in "with_destination"'}}
    for label, dest in (('legal', False), ('with_destination', True)):
        routes = cluster(search(dest))
        out[label] = [{'rank': i + 1, 'length_new_m': r['length_new_m'], 'join_xz': r['join_xz'],
                       'legs': describe(r)} for i, r in enumerate(routes)]
    # Rejected shortcuts: what each rule costs. Each relaxes one rule only.
    out['rejected'] = {}
    for label, relax in REJECT.items():
        r = cluster(search(True, relax))[0]
        broken = [{'way': l['way'], 'name': l['name'], 'rule': graph()[(l['from_node'], next_node(r, l), l['way'])]['reason']}
                  for l in describe(r) if l['access'] != 'yes']
        out['rejected'][label] = {'length_new_m': r['length_new_m'], 'join_xz': r['join_xz'],
                                  'legs': describe(r), 'illegal_legs': broken}
    return out


REJECT = {'ignore_oneway': ('oneway',), 'allow_busway_and_access_no': ('busway', 'access'),
          'ignore_turn_restrictions': ('turn',)}


def next_node(route, leg):
    for (u, v, w) in route['edges']:
        if u == leg['from_node'] and w == leg['way']:
            return v
    raise KeyError(leg)


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    res = results()
    if args.check:
        same = (HERE / 'routes.json').read_text(encoding='utf-8') == dump(res)
        print('routes.json', 'current' if same else 'DIFFERS')
        sys.exit(0 if same else 1)
    (HERE / 'routes.json').write_text(dump(res), encoding='utf-8')
    for label in ('legal', 'with_destination'):
        for r in res[label][:5]:
            print(label, r['rank'], r['length_new_m'], r['join_xz'],
                  ' > '.join(f"{l['name'] or l['highway']}({l['way']}) {l['length_m']}" for l in r['legs']))
    for label, r in res['rejected'].items():
        print('rejected', label, r['length_new_m'], r['join_xz'],
              ' > '.join(f"{l['name'] or l['highway']}({l['way']}) {l['length_m']}" for l in r['legs']),
              '| breaks:', r['illegal_legs'])
