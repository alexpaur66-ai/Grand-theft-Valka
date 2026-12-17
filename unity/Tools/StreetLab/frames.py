"""Find which mapped buildings an open street-level picture actually faces.

Task 112 (issue #7). Reads a list of geotagged pictures with a compass
heading, either a Panoramax search response (GeoJSON) or a references.json
file like the Ženské domovy study, and casts plan-view rays across each
picture's horizontal field of view against the game's building footprints.
For each picture it reports the buildings and walls the rays reach first,
their angular width, distance and incidence, and a matching game camera
(X, Z, yaw, horizontal FOV). For the 104 hillside survey targets it writes a
shortlist of the best facing frames.

Standard library only. Offline: the tool never downloads anything. Fetching
a Panoramax response is a separate, manual step documented in README.md, and
that response is not stored in the repository.

Coordinates are metres, +X east, +Z north, on the WGS 84 tangent plane at
14.403841 E, 50.072006 N (unity/Tools/Smichov/data/SOURCES.md). Yaw is a
compass bearing clockwise from north, as in the route table.

Geometry only: building heights, terrain, trees, fences and parked vehicles
are ignored, so a frame that reaches a wall in plan can still be blocked in
the photograph. A picture position is what its uploader's device recorded.

Map data © OpenStreetMap contributors, ODbL 1.0.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
UNITY = TOOLS.parent
BUILDINGS = TOOLS / 'Smichov' / 'data' / 'buildings.json'
TARGETS = TOOLS / 'Survey' / 'targets.csv'
ROUTE = UNITY / 'Assets' / 'PragueDrive' / 'Resources' / 'Smichov' / 'Route.csv'
SHORTLIST = HERE / 'shortlist.csv'
SUMMARY = HERE / 'summary.json'

ORIGIN_LON, ORIGIN_LAT = 14.403841, 50.072006
WGS84_A = 6378137.0
WGS84_F = 1 / 298.257223563
WAY_OFFSET = 2 ** 45          # survey target id = 2^45 + OSM way id

RANGE_M = 80.0                # rays stop here
SEEN_M = 60.0                 # a building counts as seen up to this distance
MIN_WIDTH_DEG = 5.0           # and over at least this much of the frame
FACING_DEG = 60.0             # median angle between ray and wall normal
DEFAULT_FOV = 60.0            # used, and flagged, when a picture states none
RAY_STEP_DEG = 1.0
CLOSE_M = 8.0                 # frames nearer than this are ranked down
FRONTAGE_M = 25.0             # outline within this distance of the drive line
CELL = 10.0


def _ecef(lon, lat):
    lo, la = math.radians(lon), math.radians(lat)
    e2 = WGS84_F * (2 - WGS84_F)
    n = WGS84_A / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return (n * math.cos(la) * math.cos(lo), n * math.cos(la) * math.sin(lo),
            n * (1 - e2) * math.sin(la))


_O = _ecef(ORIGIN_LON, ORIGIN_LAT)
_LO, _LA = math.radians(ORIGIN_LON), math.radians(ORIGIN_LAT)
_EAST = (-math.sin(_LO), math.cos(_LO), 0.0)
_NORTH = (-math.sin(_LA) * math.cos(_LO), -math.sin(_LA) * math.sin(_LO), math.cos(_LA))


def to_local(lon, lat):
    """WGS 84 longitude/latitude to game X (east) and Z (north) in metres."""
    p = _ecef(lon, lat)
    d = (p[0] - _O[0], p[1] - _O[1], p[2] - _O[2])
    return (sum(a * b for a, b in zip(d, _EAST)), sum(a * b for a, b in zip(d, _NORTH)))


def _rings(b):
    flat = b['outline']
    rings = [[(flat[i], flat[i + 1]) for i in range(0, len(flat), 2)]]
    for h in b.get('holes') or []:
        rings.append([(h[i], h[i + 1]) for i in range(0, len(h), 2)])
    return rings


def load_buildings(path=BUILDINGS):
    """Return (ids, edges). Each edge is (ax, az, bx, bz, building index, wall index)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    ids, edges = [], []
    for bi, b in enumerate(data):
        ids.append(int(b['id']))
        wall = 0
        for ring in _rings(b):
            n = len(ring)
            if n > 1 and ring[0] == ring[-1]:
                n -= 1
            for i in range(n):
                a, c = ring[i], ring[(i + 1) % n]
                if a != c:
                    edges.append((a[0], a[1], c[0], c[1], bi, wall))
                wall += 1
    return ids, edges


class Grid:
    """Uniform bucket grid of edges for ray casting."""

    def __init__(self, edges, cell=CELL):
        self.cell, self.edges, self.cells = cell, edges, {}
        for k, e in enumerate(edges):
            x0, x1 = sorted((e[0], e[2]))
            z0, z1 = sorted((e[1], e[3]))
            for i in range(int(math.floor(x0 / cell)), int(math.floor(x1 / cell)) + 1):
                for j in range(int(math.floor(z0 / cell)), int(math.floor(z1 / cell)) + 1):
                    self.cells.setdefault((i, j), []).append(k)

    def near(self, x, z, r):
        c = self.cell
        out = set()
        for i in range(int(math.floor((x - r) / c)), int(math.floor((x + r) / c)) + 1):
            for j in range(int(math.floor((z - r) / c)), int(math.floor((z + r) / c)) + 1):
                out.update(self.cells.get((i, j), ()))
        return sorted(out)


def _cast(x, z, dx, dz, cand, edges, reach):
    best = None
    for k in cand:
        ax, az, bx, bz, bi, wi = edges[k]
        ex, ez = bx - ax, bz - az
        den = dx * ez - dz * ex
        if abs(den) < 1e-12:
            continue
        wx, wz = ax - x, az - z
        t = (wx * ez - wz * ex) / den
        u = (wx * dz - wz * dx) / den
        if 1e-6 < t <= reach and -1e-9 <= u <= 1 + 1e-9 and (best is None or t < best[0]):
            length = math.hypot(ex, ez)
            cos_in = abs(dx * ez - dz * ex) / length   # |ray . wall normal|
            best = (t, bi, wi, math.degrees(math.acos(min(1.0, cos_in))))
    return best


def inside_any(x, z, edges):
    """Even-odd test: building indices whose footprint contains the point.

    A camera inside a footprint is indoors, under a passage, or misplaced by
    its GPS. Every edge of every building is tested, so large footprints are
    handled exactly.
    """
    per = {}
    for ax, az, bx, bz, bi, _ in edges:
        if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
            per[bi] = not per.get(bi, False)
    return sorted(b for b, v in per.items() if v)


def analyse(pic, ids, edges, grid, reach=RANGE_M):
    """Rays across one picture's FOV. Returns per-building hits, nearest first."""
    x, z = pic['x'], pic['z']
    fov = pic['fov'] if pic['fov'] is not None else DEFAULT_FOV
    if not 0 < fov <= 360 or not all(math.isfinite(v) for v in (x, z, pic['heading'])):
        raise ValueError(f"Invalid position, heading or horizontal field of view for {pic['id']}")
    cand = grid.near(x, z, reach)
    n = max(1, round(fov / RAY_STEP_DEG))
    hits = {}
    for r in range(n + 1):
        off = -fov / 2 + fov * r / n
        a = math.radians(pic['heading'] + off)
        h = _cast(x, z, math.sin(a), math.cos(a), cand, edges, reach)
        if h:
            t, bi, wi, inc = h
            e = hits.setdefault(bi, {'rays': 0, 't': [], 'walls': set(), 'inc': [], 'off': []})
            e['rays'] += 1
            e['t'].append(t)
            e['walls'].add(wi)
            e['inc'].append(inc)
            e['off'].append(off)
    out = []
    for bi, e in hits.items():
        inc = sorted(e['inc'])
        out.append({
            'building': ids[bi],
            'width_deg': round(e['rays'] * fov / n, 1),
            'nearest_m': round(min(e['t']), 1),
            'median_m': round(sorted(e['t'])[len(e['t']) // 2], 1),
            'walls': sorted(e['walls']),
            'incidence_deg': round(inc[len(inc) // 2], 1),
            'left_deg': round(min(e['off']), 1),
            'right_deg': round(max(e['off']), 1),
        })
    out.sort(key=lambda h: (-h['width_deg'], h['nearest_m'], h['building']))
    inside = [ids[b] for b in inside_any(x, z, edges)]
    return out, inside


def score(h):
    """Rank frames of one building: wide and square-on, but not pressed against the wall."""
    close = max(0.0, CLOSE_M - h['nearest_m'])
    return round(min(h['width_deg'], 45.0) - 0.5 * h['incidence_deg'] - 3.0 * close, 3)


def seen(h):
    return h['nearest_m'] <= SEEN_M and h['width_deg'] >= MIN_WIDTH_DEG


def facing(h):
    return seen(h) and h['incidence_deg'] <= FACING_DEG


# ---------------------------------------------------------------- inputs

def pictures_from_geojson(doc):
    pics = []
    for f in doc.get('features', []):
        p = f.get('properties') or {}
        g = f.get('geometry') or {}
        if g.get('type') != 'Point' or p.get('view:azimuth') is None:
            continue
        lon, lat = g['coordinates'][:2]
        fov = (p.get('pers:interior_orientation') or {}).get('field_of_view')
        x, z = to_local(lon, lat)
        pics.append({
            'id': str(f['id']), 'collection': str(f.get('collection') or ''),
            'x': x, 'z': z, 'heading': float(p['view:azimuth']) % 360,
            'fov': float(fov) if fov is not None else None,
            'date': str(p.get('datetime') or '')[:10],
            'licence': str(p.get('license') or ''),
            'link': 'https://api.panoramax.xyz/api/collections/%s/items/%s' % (f.get('collection'), f['id']),
        })
    pics.sort(key=lambda q: q['id'])
    return pics


def pictures_from_references(doc):
    pics = []
    for r in doc.get('references', []):
        if r.get('kind') != 'photo' or r.get('heading') is None or r.get('lat') is None:
            continue
        x, z = to_local(r['lon'], r['lat'])
        pics.append({'id': r['id'], 'collection': '', 'x': x, 'z': z,
                     'heading': float(r['heading']) % 360, 'fov': None,
                     'date': r.get('date', ''), 'licence': r.get('licence', ''),
                     'link': r.get('page', '')})
    return pics


def load_pictures(path):
    raw = Path(path).read_bytes()
    doc = json.loads(raw.decode('utf-8'))
    pics = pictures_from_geojson(doc) if 'features' in doc else pictures_from_references(doc)
    return pics, hashlib.sha256(raw).hexdigest()


def load_route(path=ROUTE):
    with open(path, newline='', encoding='utf-8') as f:
        return [(float(r['x']), float(r['z']), float(r['s'])) for r in csv.DictReader(f)]


def _seg_dist(px, pz, ax, az, bx, bz):
    ex, ez = bx - ax, bz - az
    l2 = ex * ex + ez * ez
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * ex + (pz - az) * ez) / l2))
    return math.hypot(px - ax - t * ex, pz - az - t * ez)


def frontage(ids, edges, route, limit=FRONTAGE_M):
    """Buildings with an outline vertex within `limit` metres of the drive line.

    Returns {building id: route station in metres of the closest approach}.
    """
    best = {}
    segs = list(zip(route, route[1:]))
    for ax, az, bx, bz, bi, _ in edges:
        for (p, q) in segs:
            d = _seg_dist(ax, az, p[0], p[1], q[0], q[1])
            if d <= limit and (ids[bi] not in best or d < best[ids[bi]][0]):
                best[ids[bi]] = (d, p[2])
    return {b: v[1] for b, v in best.items()}


def load_targets(path=TARGETS):
    with open(path, newline='', encoding='utf-8') as f:
        return [r for r in csv.DictReader(f)]


# ---------------------------------------------------------------- outputs

FIELDS = ['set', 'zone', 's_m', 'side', 'target_id', 'way_id', 'frames_seen', 'frames_facing',
          'best_frame', 'date', 'licence', 'camera_x', 'camera_z', 'yaw_deg', 'hfov_deg',
          'fov_source', 'distance_m', 'width_deg', 'incidence_deg', 'walls', 'link']


def build(pics, ids, edges, targets, route):
    grid = Grid(edges)
    by_building = {}
    inside = 0
    # Count missing metadata across the full catalogue, including cameras
    # excluded from matching because their recorded positions are inside.
    no_fov = sum(p['fov'] is None for p in pics)
    for p in pics:
        hits, ins = analyse(p, ids, edges, grid)
        if ins:
            inside += 1     # recorded inside a footprint: rays would start indoors
            continue
        for h in hits:
            if seen(h):
                by_building.setdefault(h['building'], []).append((p, h))
    front = frontage(ids, edges, route)
    target_ids = {int(t['id']) for t in targets}
    wanted = [(t['zone'], t['s_m'], t['side'], int(t['id'])) for t in targets]
    wanted += [('', '%.1f' % front[b], '', b) for b in sorted(front, key=lambda b: (front[b], b))
               if b not in target_ids]
    rows = []
    for zone, s_m, side, tid in wanted:
        cands = by_building.get(tid, [])
        face = [c for c in cands if facing(c[1])]
        pool = face or cands
        row = {'set': ('target+frontage' if tid in front else 'target') if tid in target_ids else 'frontage',
               'zone': zone, 's_m': s_m, 'side': side, 'target_id': tid,
               'way_id': tid - WAY_OFFSET, 'frames_seen': len(cands), 'frames_facing': len(face)}
        if pool:
            p, h = max(pool, key=lambda c: (score(c[1]), c[0]['date'], -c[1]['nearest_m'], c[0]['id']))
            row.update({'best_frame': p['id'], 'date': p['date'], 'licence': p['licence'],
                        'camera_x': '%.2f' % p['x'], 'camera_z': '%.2f' % p['z'],
                        'yaw_deg': '%.1f' % p['heading'],
                        'hfov_deg': '%.0f' % (p['fov'] or DEFAULT_FOV),
                        'fov_source': 'recorded' if p['fov'] else 'assumed',
                        'distance_m': h['nearest_m'], 'width_deg': h['width_deg'],
                        'incidence_deg': h['incidence_deg'],
                        'walls': ' '.join(map(str, h['walls'])), 'link': p['link']})
        rows.append(row)

    def share(pool, pred):
        return sum(1 for b in pool if any(pred(h) for _, h in by_building.get(b, [])))

    summary = {
        'pictures': len(pics),
        'pictures_inside_a_footprint': inside,
        'pictures_without_recorded_fov': no_fov,
        'collections': len({p['collection'] for p in pics if p['collection']}),
        'dates': sorted({p['date'][:7] for p in pics if p['date']}),
        'licences': sorted({p['licence'] for p in pics}),
        'buildings': len(ids),
        'buildings_seen': share(ids, seen),
        'buildings_facing': share(ids, facing),
        'route_frontage': len(front),
        'route_frontage_seen': share(front, seen),
        'route_frontage_facing': share(front, facing),
        'targets': len(target_ids),
        'targets_seen': share(target_ids, seen),
        'targets_facing': share(target_ids, facing),
        'targets_facing_by_zone': {},
        'parameters': {'range_m': RANGE_M, 'seen_m': SEEN_M, 'min_width_deg': MIN_WIDTH_DEG,
                       'facing_deg': FACING_DEG, 'default_fov_deg': DEFAULT_FOV,
                       'ray_step_deg': RAY_STEP_DEG, 'frontage_m': FRONTAGE_M,
                       'close_m': CLOSE_M},
    }
    for r in rows:
        if r['set'] == 'frontage':
            continue
        z = summary['targets_facing_by_zone'].setdefault(r['zone'], [0, 0])
        z[1] += 1
        z[0] += 1 if r['frames_facing'] else 0
    return rows, summary


def write_csv(rows, header_lines):
    out = io.StringIO()
    for line in header_lines:
        out.write('# %s\n' % line)
    w = csv.DictWriter(out, fieldnames=FIELDS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        row = {k: r.get(k, '') for k in FIELDS}
        # Only the following text reaches a spreadsheet from external metadata.
        # Reject formula prefixes without altering numeric signed coordinates.
        for key in ('best_frame', 'date', 'licence', 'link'):
            if str(row[key]).lstrip().startswith(('=', '+', '-', '@')):
                raise ValueError('Unsafe CSV text in ' + key)
        w.writerow(row)
    return out.getvalue()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('pictures', help='Panoramax search GeoJSON or a references.json file')
    ap.add_argument('--retrieved', default='', help='date the pictures file was fetched (YYYY-MM-DD)')
    ap.add_argument('--frames', action='store_true',
                    help='print every picture and the buildings it reaches, then stop')
    ap.add_argument('--write', action='store_true', help='write shortlist.csv and summary.json')
    ap.add_argument('--check', action='store_true', help='fail if shortlist.csv or summary.json differ')
    a = ap.parse_args(argv)
    pics, digest = load_pictures(a.pictures)
    ids, edges = load_buildings()
    if a.frames:
        grid = Grid(edges)
        for p in pics:
            hits, ins = analyse(p, ids, edges, grid)
            print('%s x=%.1f z=%.1f yaw=%.0f fov=%s%s' % (
                p['id'], p['x'], p['z'], p['heading'], p['fov'] or '%g assumed' % DEFAULT_FOV,
                ' INSIDE %s' % ins if ins else ''))
            for h in hits[:4]:
                print('   %d  %5.1f deg  %5.1f m  walls %s  incidence %.0f  %s' % (
                    h['building'], h['width_deg'], h['nearest_m'], h['walls'], h['incidence_deg'],
                    'facing' if facing(h) else 'seen' if seen(h) else 'far/narrow'))
        return 0
    rows, summary = build(pics, ids, edges, load_targets(), load_route())
    summary['input_sha256'] = digest
    summary['retrieved'] = a.retrieved
    header = ['StreetLab frames.py (task 112). Links only: no picture is stored here.',
              'Input sha256 %s, %d pictures, retrieved %s.' % (digest, len(pics), a.retrieved or 'unknown'),
              'Geometry only, plan view; heights, trees and terrain ignored. See README.md.',
              'Map data (c) OpenStreetMap contributors, ODbL 1.0. Pictures keep their own licence (column).']
    text = write_csv(rows, header)
    js = json.dumps(summary, indent=1, sort_keys=True) + '\n'
    if a.check:
        ok = SHORTLIST.read_text(encoding='utf-8') == text and SUMMARY.read_text(encoding='utf-8') == js
        print('shortlist.csv and summary.json', 'current' if ok else 'STALE')
        return 0 if ok else 1
    if a.write:
        SHORTLIST.write_text(text, encoding='utf-8')
        SUMMARY.write_text(js, encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'parameters'}, indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
