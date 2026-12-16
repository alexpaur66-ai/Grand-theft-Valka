#!/usr/bin/env python3
"""Offline audit of the Anděl to Pod Děvínem route against stored OSM records.

Compares route endpoints, turns and street names with the road, tram, rail and
crossing records already in unity/Tools/Smichov/data/. Python standard library
only; it reads local files and downloads nothing. It never writes geometry.

Data are (c) OpenStreetMap contributors, ODbL 1.0
(https://www.openstreetmap.org/copyright). Keep that credit with any derived
table. Findings are limited to what tag fields in the extract state; a missing
tag is reported as missing, never as permission or prohibition.

Usage: python3 -I route_audit.py [--data DIR] [--unity-route CSV] [--out FILE]
"""
import argparse
import bisect
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, '..', 'Smichov', 'data'))
UNITY_ROUTE = os.path.normpath(os.path.join(
    HERE, '..', '..', 'Assets', 'PragueDrive', 'Resources', 'Smichov', 'Route.csv'))

MATCH_TOL_M = 2.0       # matched road must be this close to a segment midpoint
AMBIG_TOL_M = 1.0       # same-name candidates this close are compared for conflicts
NEAR_TOL_M = 12.0       # other restricted features reported when this close
TURN_DEG = 45.0
BEND_DEG = 20.0
STOP_OFFSET_M = 15.0
TRAM_ALONG_M = 15.0
SAMPLE_M = 1.0          # proximity is sampled at every whole metre of route station
ATTRIBUTION = ('(c) OpenStreetMap contributors, Open Database License 1.0: '
               'https://www.openstreetmap.org/copyright')
TAGS = ('kind', 'detail', 'onewayTag', 'access', 'bridge', 'tunnel')


def norm(name):
    return (name or '').replace('\xa0', ' ').strip()


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def read_csv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def load(data=DATA, unity_route=UNITY_ROUTE):
    d = {
        'route': read_csv(os.path.join(data, 'route.csv')),
        'segments': read_csv(os.path.join(data, 'segments.csv')),
        'crossings': read_csv(os.path.join(data, 'crossings.csv')),
        'roads': read_json(os.path.join(data, 'roads.json'))['features'],
        'tram': read_json(os.path.join(data, 'tram.json'))['features'],
        'junctions': read_json(os.path.join(data, 'junctions.json'))['junctions'],
        'transit': read_json(os.path.join(data, 'transit.json')),
        'ways': read_json(os.path.join(data, 'route.geojson'))['features'],
        'unity': read_csv(unity_route) if unity_route and os.path.exists(unity_route) else None,
    }
    return d


# ---------------------------------------------------------------- geometry

def project(p, a, b):
    """Return (distance, t, tangent_x, tangent_z) from p to segment a-b."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dz * dz
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L2))
    qx, qz = a[0] + t * dx, a[1] + t * dz
    return math.hypot(p[0] - qx, p[1] - qz), t, dx, dz


def nearest_on_line(p, pts):
    best = None
    for i in range(len(pts) - 1):
        dist, t, dx, dz = project(p, pts[i], pts[i + 1])
        if best is None or dist < best[0]:
            best = (dist, i + t, dx, dz)
    return best


def seg_intersect(a, b, c, d):
    """Parameters (t on a-b, u on c-d) if the 2D segments cross, else None."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    qp = (c[0] - a[0], c[1] - a[1])
    t = (qp[0] * s[1] - qp[1] * s[0]) / den
    u = (qp[0] * r[1] - qp[1] * r[0]) / den
    if 0 <= t <= 1 and 0 <= u <= 1:
        return t, u
    return None


def route_points(route):
    return [(float(r['x']), float(r['z'])) for r in route], [float(r['s_m']) for r in route]


def crossings_with_route(feature_pts, rpts, rs):
    """Stations (s_m) where a feature polyline crosses the route line in plan."""
    found = []
    for i in range(len(rpts) - 1):
        for j in range(len(feature_pts) - 1):
            hit = seg_intersect(rpts[i], rpts[i + 1], feature_pts[j], feature_pts[j + 1])
            if hit:
                st = rs[i] + hit[0] * (rs[i + 1] - rs[i])
                if not found or abs(found[-1] - st) > 0.01:  # a hit on a shared vertex counts once
                    found.append(st)
    return found


def route_stations(rs, step=SAMPLE_M):
    """Stations 0, step, 2*step ... up to the route end, plus the end itself."""
    end = rs[-1]
    out = [k * step for k in range(int(math.floor(end / step)) + 1)]
    if end - out[-1] > 1e-9:
        out.append(end)
    return out


def point_at(rpts, rs, s):
    """Plan position at station s, interpolated along the route polyline."""
    i = max(1, min(len(rs) - 1, bisect.bisect_left(rs, s)))
    a, b = rpts[i - 1], rpts[i]
    L = rs[i] - rs[i - 1]
    t = 0.0 if L <= 0 else max(0.0, min(1.0, (s - rs[i - 1]) / L))
    return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])


def station_distance(d, feats, s):
    """Minimum plan distance from the route point at station s to any of feats."""
    rpts, rs = route_points(d['route'])
    p = point_at(rpts, rs, s)
    return min(nearest_on_line(p, f['xz'])[0] for f in feats)


def proximity_runs(d, feats, tol=TRAM_ALONG_M, step=SAMPLE_M):
    """Runs (start_s, end_s, min_dist) of consecutive sampled stations within tol of feats.

    Every station along each edge is tested, not only the route vertices. A run
    ends at the last sampled station inside tol, so its ends are exact to within
    one sample step; a gap shorter than one step can be missed. Runs separated by
    any sampled station beyond tol stay separate.
    """
    if not feats:
        return []
    rpts, rs = route_points(d['route'])
    out, cur = [], None
    for s in route_stations(rs, step):
        p = point_at(rpts, rs, s)
        dist = min(nearest_on_line(p, f['xz'])[0] for f in feats)
        if dist <= tol:
            if cur:
                cur[1] = s
                cur[2] = min(cur[2], dist)
            else:
                cur = [s, s, dist]
        elif cur:
            out.append(tuple(cur))
            cur = None
    if cur:
        out.append(tuple(cur))
    return out


def signed_turn(bin_, bout):
    """Degrees, positive = right (clockwise compass bearing)."""
    return (bout - bin_ + 540.0) % 360.0 - 180.0


# ---------------------------------------------------------------- analysis

def match_segments(d):
    """Match each route segment midpoint to same-named stored road geometry."""
    rpts, rs = route_points(d['route'])
    by_name = {}
    for f in d['roads']:
        by_name.setdefault(norm(f['name']), []).append(f)
    out = []
    for i in range(len(rpts) - 1):
        a, b = rpts[i], rpts[i + 1]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        street = norm(d['route'][i]['street'])
        hx, hz = b[0] - a[0], b[1] - a[1]
        cands = []
        for f in by_name.get(street, []):
            dist, pos, tx, tz = nearest_on_line(mid, f['xz'])
            cands.append((dist, f, tx * hx + tz * hz))
        cands.sort(key=lambda c: c[0])
        best = cands[0] if cands and cands[0][0] <= MATCH_TOL_M else None
        close = [c for c in cands if best and c[0] <= best[0] + AMBIG_TOL_M and c[0] <= MATCH_TOL_M]
        conflict = sorted({tuple(str(c[1][k]) for k in TAGS) for c in close})
        out.append({
            'index': i, 's': rs[i], 'end': rs[i + 1], 'street': street,
            'way': d['route'][i]['osm_way_id'],
            'feature': best[1] if best else None,
            'dist': best[0] if best else None,
            'along': (best[2] > 0) if best else None,
            'ambiguous': len(conflict) > 1,
            'conflict': conflict,
        })
    return out


def tag_key(m):
    f = m['feature']
    if not f:
        return (m['street'], None)
    # A one-way run is split where the matched geometry flips direction, so a
    # hint is never averaged across an interval that may be reversed.
    flip = (m['along'], m['rev']) if f['onewayTag'] == 'yes' else None
    return (m['street'],) + tuple(f[k] for k in TAGS) + (flip,)


def runs(matches):
    res = []
    for m in matches:
        k = tag_key(m)
        if res and res[-1]['key'] == k and not (m['ambiguous'] or res[-1]['ambiguous']):
            r = res[-1]
            r['end'] = m['end']
            r['n'] += 1
            r['last'] = m['index']
            r['ways'].add(m['way'])
            r['along'].append(m['along'])
            r['ids'].add(m['feature']['id'] if m['feature'] else None)
            r['dmax'] = max(r['dmax'], m['dist'] or 0)
        else:
            res.append({'key': k, 'first': m['index'], 'last': m['index'], 's': m['s'], 'end': m['end'], 'n': 1, 'street': m['street'],
                        'feature': m['feature'], 'ways': {m['way']}, 'along': [m['along']],
                        'ids': {m['feature']['id'] if m['feature'] else None},
                        'dmax': m['dist'] or 0, 'ambiguous': m['ambiguous'],
                        'conflict': m['conflict']})
    return res


def reversed_ways(d):
    """Station intervals where the route traverses an OSM way against its stored order."""
    return [(w['properties']['start_m'], w['properties']['end_m'])
            for w in d['ways'] if w['properties']['reversed']]


def overlap(a0, a1, b0, b1):
    return max(0.0, min(a1, b1) - max(a0, b0))


def way_hint(run, rev):
    """Fraction of a run lying on ways traversed against stored order."""
    length = run['end'] - run['s']
    if length <= 0:
        return 0.0
    return sum(overlap(run['s'], run['end'], a, b) for a, b in rev) / length


def way_order_hint(frac):
    return 'against' if frac >= 0.9 else 'along' if frac <= 0.1 else 'mixed'


def geometry_hint(run):
    vals = [v for v in run['along'] if v is not None]
    if not vals:
        return 'n/a'
    share = sum(vals) / len(vals)
    if share >= 0.9:
        return 'along'
    if share <= 0.1:
        return 'against'
    return 'mixed'


def hint_verdict(run, rev):
    g, w = geometry_hint(run), way_order_hint(way_hint(run, rev))
    if g == w == 'against':
        return ('both heuristics suggest travel against the one-way direction; they share one OSM source, '
                'so this is not independent confirmation')
    if g == w == 'along':
        return ('both heuristics suggest travel with the one-way direction; they share one OSM source, '
                'so this is not independent confirmation')
    return 'heuristics disagree or are mixed, direction unresolved'


def street_runs(route):
    res = []
    for i in range(len(route) - 1):
        st = norm(route[i]['street'])
        s0, s1 = float(route[i]['s_m']), float(route[i + 1]['s_m'])
        if res and res[-1]['street'] == st:
            res[-1]['end'] = s1
        else:
            res.append({'street': st, 's': s0, 'end': s1})
    return res


def turns(d):
    out = []
    for j in d['junctions']:
        bi, bo = j['bearing_in_deg'], j['bearing_out_deg']
        row = {'s': j['s_m'], 'node': j['osm_node_id'], 'in': j['in_street'], 'out': j['out_street'],
               'arms': sorted({norm(a['name']) for a in j['arms']}), 'delta': None, 'kind': 'endpoint'}
        if bi is not None and bo is not None:
            dl = signed_turn(bi, bo)
            row['delta'] = dl
            side = 'right' if dl > 0 else 'left'
            changed = j['in_street'] != j['out_street']
            if abs(dl) >= TURN_DEG:
                row['kind'] = 'turn ' + side
            elif abs(dl) >= BEND_DEG:
                row['kind'] = 'bend ' + side
            else:
                row['kind'] = 'street change' if changed else 'straight'
            if changed and row['kind'].startswith('bend'):
                row['kind'] += ' with street change'
        out.append(row)
    return out


def cluster(stations, gap=15.0):
    out = []
    for s in sorted(stations):
        if out and s - out[-1][1] <= gap:
            out[-1][1] = s
        else:
            out.append([s, s])
    return out


def heading_changes(d, window=30.0, min_deg=50.0, step=5.0):
    """Bends of at least min_deg over +/-window metres, from route.csv geometry alone.

    Returns (start_s, end_s, peak_deg) where positive is right. Consecutive samples
    of one sign are one bend; peak_deg is the largest windowed change in it.
    """
    rpts, rs = route_points(d['route'])
    end = rs[-1]

    def at(s):
        i = 1
        while i < len(rs) - 1 and rs[i] < s:
            i += 1
        a, b = rpts[i - 1], rpts[i]
        return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360.0

    out, cur = [], None
    k = 0
    while k * step <= end:
        s = k * step
        k += 1
        if s < window or s > end - window:
            continue
        dl = signed_turn(at(s - window), at(s + window))
        if abs(dl) >= min_deg:
            if cur and (dl > 0) == (cur[2] > 0) and s - cur[1] <= step * 2.5:
                cur[1] = s
                if abs(dl) > abs(cur[2]):
                    cur[2] = dl
            else:
                if cur:
                    out.append(tuple(cur))
                cur = [s, s, dl]
        elif cur and s - cur[1] > step * 2.5:
            out.append(tuple(cur))
            cur = None
    if cur:
        out.append(tuple(cur))
    return out


def rail_and_tram(d):
    rpts, rs = route_points(d['route'])
    seen = {}
    for f in d['tram'] + [f for f in d['roads'] if f['kind'] == 'rail']:
        seen[(f['id'], tuple(map(tuple, f['xz'][:2])), f['detail'])] = f
    cross = []
    for f in seen.values():
        for s in crossings_with_route(f['xz'], rpts, rs):
            cross.append((s, f))
    cross.sort(key=lambda c: c[0])
    along = {detail: proximity_runs(d, [f for f in seen.values() if f['detail'] == detail])
             for detail in ('tram', 'disused')}
    return cross, along


def grade_separated(d):
    """Features tagged tunnel or bridge that cross the route line in plan."""
    rpts, rs = route_points(d['route'])
    res = []
    for f in d['roads']:
        if f['tunnel'] or f['bridge']:
            for s in crossings_with_route(f['xz'], rpts, rs):
                res.append((s, f))
    res.sort(key=lambda c: c[0])
    return res


def nearby_restrictions(d, matches):
    """Non-sidewalk features near the route with access, oneway=no or pedestrian tags."""
    rpts, rs = route_points(d['route'])
    used = {m['feature']['id'] for m in matches if m['feature']}
    res = []
    for f in d['roads']:
        if f['id'] in used or f['kind'] == 'rail' or f['detail'] in ('sidewalk', 'crossing'):
            continue
        if not (f['access'] or f['onewayTag'] == 'no' or f['detail'] == 'pedestrian'):
            continue
        best = None
        for i, p in enumerate(rpts):
            dist = nearest_on_line(p, f['xz'])[0]
            if dist <= NEAR_TOL_M and (best is None or dist < best[0]):
                best = (dist, rs[i])
        if best:
            res.append((best[1], best[0], f))
    res.sort(key=lambda r: r[0])
    return res


def check_unity(d):
    """Compare the Unity Resources route with route.csv (station, plan position, street)."""
    u = d['unity']
    if u is None:
        return None
    r = d['route']
    issues = []
    if len(u) != len(r):
        issues.append('row count %d vs %d' % (len(u), len(r)))
    for a, b in zip(u, r):
        if abs(float(a['s']) - float(b['s_m'])) > 0.01 or \
           abs(float(a['x']) - float(b['x'])) > 0.01 or \
           abs(float(a['z']) - float(b['z'])) > 0.01 or norm(a['street']) != norm(b['street']):
            issues.append('row s=%s differs' % b['s_m'])
    return issues


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def check_segments_csv(d, matches):
    """Compare recomputed tags with the stored segments.csv rows.

    Row count, index and station span are checked before tags, so a short,
    empty, reordered or overlong table is a discrepancy rather than a silent
    partial match. Returns (station, problem, mine, theirs) tuples; problem is
    'missing row', 'extra row', 'order' or 'tags'.
    """
    rows = d['segments']
    diffs = []
    for i, m in enumerate(matches):
        if i >= len(rows):
            diffs.append((m['s'], 'missing row', i, None))
            continue
        row = rows[i]
        s0, s1 = _num(row.get('s_m')), _num(row.get('end_m'))
        if (row.get('index') != str(i) or s0 is None or s1 is None
                or abs(s0 - m['s']) > 0.01 or abs(s1 - m['end']) > 0.01):
            diffs.append((m['s'], 'order', (i, m['s'], m['end']),
                          (row.get('index'), row.get('s_m'), row.get('end_m'))))
            continue
        f = m['feature']
        mine = (f['kind'], f['detail'], 'yes' if f['onewayTag'] == 'yes' else f['onewayTag'],
                f['access'], str(f['bridge']), str(f['tunnel'])) if f else None
        theirs = tuple(row.get(k) for k in ('kind', 'detail', 'oneway', 'access', 'bridge', 'tunnel'))
        if mine != theirs:
            diffs.append((m['s'], 'tags', mine, theirs))
    for j in range(len(matches), len(rows)):
        diffs.append((_num(rows[j].get('s_m')), 'extra row', None, rows[j].get('index')))
    return diffs


def absence_claims(d, matches):
    """Which tags are absent from every matched segment, derived from the inputs.

    Returns (absent, present) lists of labels; present carries segment counts.
    """
    feats = [m['feature'] for m in matches if m['feature']]
    checks = (('`access` tags', lambda f: bool(f['access'])),
              ('`bridge=true`', lambda f: bool(f['bridge'])),
              ('`tunnel=true`', lambda f: bool(f['tunnel'])))
    absent, present = [], []
    for label, test in checks:
        n = sum(1 for f in feats if test(f))
        (present if n else absent).append(label if not n else '%s (%d segments)' % (label, n))
    return absent, present


def has_turn_restriction_field(d):
    """True if any junction, arm or road record carries a restriction field."""
    def keyed(rec):
        return any('restriction' in str(k).lower() for k in rec)
    for j in d['junctions']:
        if keyed(j) or any(keyed(a) for a in j.get('arms', [])):
            return True
    return any(keyed(f) for f in d['roads'])


def add(findings, run, item):
    ids = sorted(str(i) for i in run['ids'] if i is not None)
    ev = 'segments.csv rows %d-%d; roads.json id %s' % (run['first'], run['last'], ', '.join(ids) or 'none')
    findings.append(item + (ev,))


def audit(d):
    matches = match_segments(d)
    rev = reversed_ways(d)
    for m in matches:
        mid = (m['s'] + m['end']) / 2
        m['rev'] = any(a <= mid < b for a, b in rev)
    rr = runs(matches)
    findings = []
    for r in rr:
        f = r['feature']
        a, b = r['s'], r['end']
        if r['ambiguous']:
            add(findings, r, ('ambiguous', a, b, r['street'],
                             'Several same-name roads within %.1f m carry different tags: %s' %
                             (AMBIG_TOL_M, '; '.join('/'.join(c) for c in r['conflict']))))
            continue
        if f is None:
            add(findings, r, ('ambiguous', a, b, r['street'],
                             'No same-name road geometry within %.1f m, so no tags can be read' % MATCH_TOL_M))
            continue
        if f['detail'] == 'pedestrian' or f['kind'] == 'path':
            add(findings, r, ('pedestrian', a, b, r['street'],
                             'Matched feature is tagged kind=%s, detail=%s. The extract carries no vehicle-access '
                             'tag for it, so the tag shows a pedestrian way, not a stated vehicle ban.' %
                             (f['kind'], f['detail'])))
        if f['onewayTag'] == 'yes':
            add(findings, r, ('oneway', a, b, r['street'],
                             'Tag oneway=yes on %s %s. The extract does not store the permitted direction. '
                             'Inferred hints (not tags): matched geometry runs %s the game direction; '
                             'OSM way order runs %s it (%.0f%% of the run on ways traversed in reverse); %s.' %
                             (f['kind'], f['detail'], geometry_hint(r), way_order_hint(way_hint(r, rev)),
                              100 * way_hint(r, rev), hint_verdict(r, rev))))
        elif f['onewayTag'] == 'no':
            add(findings, r, ('twoway', a, b, r['street'], 'Tag oneway=no (explicit two-way).'))
        else:
            add(findings, r, ('missing', a, b, r['street'],
                             'No oneway tag in the extract. This does not establish two-way travel.'))
        if f['access']:
            add(findings, r, ('access', a, b, r['street'], 'Tag access=%s on the matched road.' % f['access']))
        if f['tunnel']:
            add(findings, r, ('tunnel', a, b, r['street'], 'Matched road is tagged tunnel=true.'))
        if f['bridge']:
            add(findings, r, ('bridge', a, b, r['street'], 'Matched road is tagged bridge=true.'))
    return matches, rr, findings


# ---------------------------------------------------------------- report

def m(v):
    return '%.0f' % v


def span(a, b):
    if m(a) == m(b):
        return 'at %s m' % m(a)
    return '%s-%s m' % (m(a), m(b))


LABEL = {
    'pedestrian': 'Pedestrian tag', 'oneway': 'One-way tag (direction not stored)',
    'twoway': 'Explicit two-way', 'missing': 'Missing tag', 'access': 'Access tag',
    'tunnel': 'Tunnel tag', 'bridge': 'Bridge tag', 'ambiguous': 'Ambiguous',
}


def report(d, out=None):
    matches, rr, findings = audit(d)
    L = []
    w = L.append
    r = d['route']
    w('# Mapped approach audit: Anděl to Pod Děvínem')
    w('')
    w('Generated by `unity/Tools/RouteAudit/route_audit.py` from records already in the repository. '
      'No map data were downloaded and no geometry was changed.')
    w('')
    w('**Attribution:** ' + ATTRIBUTION + '. The road, tram, rail, crossing and junction records are '
      'OpenStreetMap-derived and licensed under the ODbL 1.0; this table is a derived database and carries '
      'the same credit and licence. Transit stops come from the CC0 GTFS extract named in '
      '`unity/Tools/Smichov/data/SOURCES.md`.')
    w('')
    w('## How to read the findings')
    w('')
    w('- **Known tag**: a field in `roads.json` states it (for example `oneway=yes`, `kind=path`, `tunnel=true`).')
    w('- **Missing tag**: the field is empty. That is absence of data, not proof the movement is allowed or banned.')
    w('- **Inferred hint**: derived from geometry or way order. The extract stores `oneway=yes` but not the '
      'permitted direction, and merged tile geometry may be reordered. Treat hints as leads to check on the map, '
      'not as restrictions.')
    w('- The two one-way heuristics are (a) whether the matched road geometry runs with or against the game '
      'direction and (b) whether `route.geojson` marks the OSM way as traversed in reverse. Both come from the '
      'same OSM extract, so agreement between them is not independent evidence of the permitted direction.')
    w('- Tags are read from the nearest road with the same street name within %.0f m of each segment midpoint '
      '(the same rule as `segments.csv`). Stations are metres along `route.csv` (`s_m`).' % MATCH_TOL_M)
    w('')
    w('## Data consistency')
    w('')
    u = check_unity(d)
    if u is None:
        w('- Unity `Route.csv` not found; not compared.')
    elif u:
        w('- Unity `Route.csv` differs from `route.csv` in %d place(s): %s' % (len(u), '; '.join(u[:5])))
    else:
        w('- Unity `Resources/Smichov/Route.csv` matches `route.csv` in station, plan position and street on all %d rows.' % len(r))
    sd = check_segments_csv(d, matches)
    bad = [x for x in sd if x[1] != 'extra row']
    extra = [x for x in sd if x[1] == 'extra row']
    w('- `segments.csv` has %d data rows for %d route segments. Count, index and station span are checked '
      'row by row before tags are compared.' % (len(d['segments']), len(matches)))
    w('- Recomputed tags agree with stored `segments.csv` on %d of %d segments%s%s.' %
      (len(matches) - len(bad), len(matches),
       '' if not bad else ' (discrepancies: %s)' % ', '.join(
           '%s at s = %s' % (x[1], m(x[0])) for x in bad[:8]) + (' and %d more' % (len(bad) - 8) if len(bad) > 8 else ''),
       '' if not extra else '; %d extra row(s) beyond the last segment' % len(extra)))
    unmatched = [x for x in matches if x['feature'] is None]
    w('- %d of %d segments have no same-name road within %.0f m; the largest matched distance is %.2f m.' %
      (len(unmatched), len(matches), MATCH_TOL_M, max(x['dist'] for x in matches if x['dist'] is not None)))
    w('- %d segments have conflicting same-name candidates within %.1f m.' %
      (sum(1 for x in matches if x['ambiguous']), AMBIG_TOL_M))
    w('')
    first, last = r[0], r[-1]
    w('## Endpoints')
    w('')
    w('| End | Station | OSM node | Street | Evidence |')
    w('| --- | --- | --- | --- | --- |')
    w('| Start | 0 m | %s | %s | `route.csv` row 0; `junctions.json` has no incoming street. |' %
      (first['osm_node_id'], norm(first['street'])))
    end_j = d['junctions'][-1] if d['junctions'] else {'arms': []}
    w('| End | %s m | %s | %s | `route.csv` row %s; `junctions.json` arms at the end: %s. |' %
      (last['s_m'], last['osm_node_id'], norm(last['street']), last['index'],
       ', '.join(sorted({norm(a['name']) for a in end_j['arms']})) or 'none'))
    w('')
    w('The line ends at the mapped node, not at a signed destination; the in-game drive stops where two side '
      'streets branch.')
    w('')
    w('## Street names along the line')
    w('')
    w('| Interval | Street | Evidence |')
    w('| --- | --- | --- |')
    for sr in street_runs(r):
        w('| %s | %s | `route.csv` street column; %d stored road features share the name. |' %
          (span(sr['s'], sr['end']), sr['street'], len([1 for x in d['roads'] if norm(x['name']) == sr['street']])))
    w('')
    w('## Turns and bends')
    w('')
    w('Junction turns come from `junctions.json` bearings (right is positive, clockwise). Bends with no node '
      'are found from `route.csv` headings over a 60 m window.')
    w('')
    w('| Station | Kind | Change | From to | Other named arms at the node |')
    w('| --- | --- | --- | --- | --- |')
    for t in turns(d):
        if t['kind'] in ('straight',) and not t['arms']:
            continue
        w('| %s m | %s | %s | %s to %s | %s |' % (m(t['s']), t['kind'],
          '' if t['delta'] is None else '%+.0f deg' % t['delta'], t['in'] or 'start', t['out'] or 'end',
          ', '.join(t['arms']) or 'none'))
    w('')
    w('Bends of at least 50 degrees in `route.csv` geometry:')
    w('')
    for a, b, dl in heading_changes(d):
        w('- %s: %+.0f deg (%s)' % (span(a, b), dl, 'right' if dl > 0 else 'left'))
    w('')
    w('## Restrictions and gaps supported by tag fields')
    w('')
    w('| Interval | Class | Finding | Evidence |')
    w('| --- | --- | --- | --- |')
    for cls, a, b, st, text, ev in findings:
        w('| %s | %s | %s: %s | %s |' % (span(a, b), LABEL[cls], st, text, ev))
    w('')
    absent, present = absence_claims(d, matches)
    restr = has_turn_restriction_field(d)
    if absent:
        w('Absent from every matched segment: %s. Their absence here is missing data, not a confirmed open road.' %
          ', '.join(absent))
    if present:
        w('Present on matched segments: %s; see the table above.' % ', '.join(present))
    if not restr:
        w('No junction or road record in the extract has a turn-restriction field, so no banned turn can be '
          'asserted or ruled out.')
    else:
        w('The extract has a turn-restriction field; this audit does not interpret it.')
    w('')
    near = nearby_restrictions(d, matches)
    w('### Nearby tagged features that are not the matched road')
    w('')
    w('Within %.0f m of the line; useful for side-street and cross-street cues only.' % NEAR_TOL_M)
    w('')
    w('| Nearest station | Distance | Street | Kind | Tags |')
    w('| --- | --- | --- | --- | --- |')
    for s, dist, f in near:
        tags = ', '.join(x for x in ('access=' + f['access'] if f['access'] else '',
                                     'oneway=' + f['onewayTag'] if f['onewayTag'] else '') if x)
        w('| %s m | %.1f m | %s | %s %s | %s |' % (m(s), dist, norm(f['name']) or '(unnamed)', f['kind'], f['detail'], tags or 'none'))
    w('')
    w('## Rail, tram and grade separation')
    w('')
    cross, along = rail_and_tram(d)
    w('Plan-view crossings of the line by stored rail geometry (not a level-crossing claim for subway):')
    w('')
    for a, b in cluster([s for s, f in cross if not f['tunnel']]):
        w('- Tram or rail track crosses the line at %s (`tram.json`/`roads.json`, tunnel=false).' % span(a, b))
    for a, b in cluster([s for s, f in cross if f['tunnel']], gap=40.0):
        w('- Metro B (`rail`/`subway`, tunnel=true) passes beneath at %s: underpass, no driver contact.' % span(a, b))
    w('')
    w('Tram track running within %.0f m of the line. The minimum plan distance to any stored track is '
      'evaluated at every %.0f m route station along each edge (not only at route vertices), so interval ends '
      'are resolved to %.0f m and a gap shorter than that can be missed. Separate intervals mean at least one '
      'sampled station lies beyond %.0f m.' % (TRAM_ALONG_M, SAMPLE_M, SAMPLE_M, TRAM_ALONG_M))
    w('')
    for a, b, dmin in along['tram']:
        w('- %s: tram track alongside (closest %.1f m).' % (span(a, b), dmin))
    for a, b, dmin in along['disused']:
        w('- %s: disused rail within range (closest %.1f m; tag only, not a live track).' % (span(a, b), dmin))
    w('')
    w('Roads tagged `tunnel=true` or `bridge=true` that cross the line in plan:')
    w('')
    for a, b in cluster([s for s, f in grade_separated(d) if f['kind'] != 'rail']):
        fs = [f for s, f in grade_separated(d) if a - 1 <= s <= b + 1 and f['kind'] != 'rail']
        w('- %s: %s (tunnel=%s), passes beneath the line. The matched route itself has no tunnel or bridge tag.' %
          (span(a, b), norm(fs[0]['name']) or 'unnamed road', str(fs[0]['tunnel']).lower()))
    w('')
    w('## What a driver will recognize')
    w('')
    w('- Start at the east end of Plzeňská beside the Anděl stops, heading west.')
    for t in turns(d):
        if t['kind'].startswith('turn'):
            w('- %s m: %s from %s onto %s%s.' % (m(t['s']), t['kind'], t['in'], t['out'] if t['out'] != t['in'] else t['in'],
              ' (side streets: ' + ', '.join(t['arms']) + ')' if t['arms'] else ''))
    for a, b, dl in heading_changes(d):
        if abs(dl) >= 90:
            w('- %s: sharp %s bend of about %.0f degrees.' % (span(a, b), 'right' if dl > 0 else 'left', abs(dl)))
    for sr in street_runs(r):
        w('- %s: %s.' % (span(sr['s'], sr['end']), sr['street']))
    zeb = [float(x['s_m']) for x in d['crossings']]
    w('- %d marked pedestrian crossings at s = %s m.' % (len(zeb), ', '.join(m(x) for x in zeb)))
    stops = [x for x in d['transit']['stops'] if abs(x['offset']) <= STOP_OFFSET_M]
    if stops:
        w('- Transit stops within %.0f m of the line: %s.' % (STOP_OFFSET_M,
          '; '.join('%s at %s m' % (x['stop'], m(x['s_m'])) for x in sorted(stops, key=lambda x: x['s_m']))))
    w('')
    w('## Where the in-game drive differs from real permitted movement')
    w('')
    w('Only items with a tag or a clearly marked inference are listed. The game line is a continuous drive; '
      'it is not a legal route.')
    w('')
    for cls, a, b, st, text, ev in findings:
        if cls == 'pedestrian':
            w('- %s (%s): tagged as a pedestrian way; a real driver may not be able to enter here. Tag known, vehicle rule not stored.' % (span(a, b), st))
        elif cls == 'oneway' and 'both hints suggest travel against' in text:
            w('- %s (%s): `oneway=yes`; both heuristics suggest the game travels against it. They share one OSM '
              'source, so this is a lead, not independent confirmation. Verify before treating as a violation.' % (span(a, b), st))
        elif cls == 'oneway' and 'unresolved' in text:
            w('- %s (%s): `oneway=yes`; hints disagree, direction unresolved.' % (span(a, b), st))
        elif cls == 'ambiguous':
            w('- %s (%s): ambiguous, %s' % (span(a, b), st, text))
    if absent:
        w('- The matched line carries none of %s%s; that is missing data, not clearance.' %
          (', '.join(absent), '' if restr else ', and no record carries a turn restriction'))
    for p in present:
        w('- The matched line carries %s; see the restrictions table.' % p)
    w('- The ordinary drive is possible only where the tags above leave it open; the hill streets carry one-way '
      'tags, so the full line cannot be assumed legal in either direction (see `ROADS.md`).')
    w('')
    return '\n'.join(L).rstrip('\n') + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--data', default=DATA)
    ap.add_argument('--unity-route', default=UNITY_ROUTE)
    ap.add_argument('--out', help='write Markdown here instead of stdout')
    a = ap.parse_args(argv)
    text = report(load(a.data, a.unity_route))
    if a.out:
        with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
