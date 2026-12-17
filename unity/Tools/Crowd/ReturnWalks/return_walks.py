"""Residents on the new pavements of the Anděl return (tasks 467–469).

Reads the pinned #324 route contract (Smichov/AndelReturn at PIN) with
`git show`, the clipped OSM buildings and shop points in `osm-buildings.json`
and the production crowd table. Writes `ReturnWalks.csv`: rows in the
`Promenades.csv` format, to be appended after the existing 221 residents so
every earlier index stays the same.

  python3 -I return_walks.py            # regenerate ReturnWalks.csv and placement.json
  python3 -I return_walks.py --check    # regenerate in memory and compare
  python3 -I return_walks.py --verify trajectory.csv   # check a C# trajectory

Map data (c) OpenStreetMap contributors, ODbL 1.0. Terrain (c) ČÚZK DMR 5G
via #324 profile.csv. Positions, routines and pairings are design choices.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import random
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import shapely as sh
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import nearest_points

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'unity/Tools/Smichov/data'))
from projection import xz  # noqa: E402

PIN = '9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d'   # #324 head, agent/449-andel-return
PIN_DIR = 'unity/Tools/Smichov/AndelReturn/'
PRODUCTION = ROOT / 'unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv'
HEADER = 'style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase'
BASE_ROWS = 221

BODY = .23            # StreetLife.BodyHalfSize
CANOPY = .50          # Umbrellas.Radius
CLEAR = CANOPY + .05  # umbrella edge to kerb face and to walls (HillLife used .55 to a box)
DOOR = 1.0            # walker span to a mapped entrance (DomovyLife used 1.0 m)
CORNER = 5.0          # no resident within this of a new junction node: turning sightline
SPACING = 6.0         # between new residents' spans, chat partners excepted
BASE_SPACING = .98    # to any production resident span, as routes.py
PASSAGE = .9          # continuous passage left beside the waiting people
MAX_GRADE = .14       # walker spans, as HillLife
SIZES = [1.04, .966, 1.057, .989, 1.012, .95, 1.046, 1.002, 1.037, .974, 1.017, .966]


def _f32bits(text):
    import struct
    return struct.unpack('<I', struct.pack('<f', float(text)))[0]


def umbrella_eligible(row):
    """Port of Umbrellas.Eligible (Unit(person, 0x9e37) < Share 0.55) on a CSV row,
    using the float32 values StreetLife parses from the written text."""
    if int(row[1]) not in (0, 1):
        return False
    fmt = lambda v: f'{v:.4f}'.rstrip('0').rstrip('.')
    h = 2166136261 ^ 0x9e37
    for v in (int(row[0]), int(row[1]), _f32bits(fmt(row[11])), _f32bits(fmt(row[6])), _f32bits(fmt(row[7]))):
        h = ((h ^ v) * 16777619) & 0xffffffff
        h ^= h >> 15
    h = (h * 2654435761) & 0xffffffff
    return (h >> 8) / 16777216 < .55


def git_show(path):
    return subprocess.run(['git', '-C', str(ROOT), 'show', f'{PIN}:{PIN_DIR}{path}'],
                          check=True, capture_output=True).stdout


@lru_cache(maxsize=None)
def pinned():
    files = {name: git_show(name) for name in ('prototype.geojson', 'profile.csv', 'study.json')}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    geo = json.loads(files['prototype.geojson'])
    kinds = {f['properties']['kind']: shape(f['geometry']) for f in geo['features']}
    prof = [row for row in csv.DictReader(io.StringIO(
        ''.join(l for l in files['profile.csv'].decode().splitlines(True) if not l.startswith('#'))))
        if row['route'] == '1']
    study = json.loads(files['study.json'])['routes'][0]
    return kinds, prof, study, hashes


@lru_cache(maxsize=None)
def osm():
    snap = json.loads((HERE / 'osm-buildings.json').read_text(encoding='utf-8'))
    p = {k: xz(*v) for k, v in snap['nodes'].items()}
    houses = []
    for b in snap['buildings']:
        poly = Polygon([p[str(r)] for r in b['nodes']])
        if not poly.is_valid:
            poly = poly.buffer(0)
        houses.append((b['id'], poly))
    points = [(q['id'], q['tags'], Point(p[str(q['id'])])) for q in snap['points']]
    return houses, points


def production_rows():
    with PRODUCTION.open(encoding='ascii') as f:
        assert f.readline().strip() == HEADER
        rows = [[float(v) for v in r] for r in csv.reader(f)]
    assert len(rows) == BASE_ROWS, len(rows)
    return rows


def span(row):
    a, b = (row[6], row[7]), (row[8], row[9])
    return LineString([a, b]) if a != b else Point(a)


@lru_cache(maxsize=None)
def world():
    kinds, prof, study, _ = pinned()
    road, foot, line = kinds['road'], kinds['footway'], kinds['centreline']
    houses, points = osm()
    near = [(i, h) for i, h in houses if h.distance(line) < 40]
    walls = sh.union_all([h for _, h in near])
    # Centre band a resident may stand in with an open umbrella clear of both
    # the carriageway and the walls, and the body inside the footway.
    band = (foot.buffer(-BODY).difference(road.buffer(CLEAR)).difference(walls.buffer(CLEAR)))
    doors = [pt for _, tags, pt in points if 'entrance' in tags or 'door' in tags]
    shops = [(i, tags, pt) for i, tags, pt in points if 'shop' in tags or tags.get('amenity') in
             ('cafe', 'pharmacy', 'restaurant', 'pub', 'bar', 'fast_food', 'post_office', 'bakery')]
    stops = [(i, tags, pt) for i, tags, pt in points if tags.get('highway') == 'bus_stop' or
             tags.get('railway') == 'tram_stop' or 'public_transport' in tags]
    parking = [(i, tags, pt) for i, tags, pt in points if str(tags.get('amenity', '')).startswith('parking')]
    junctions = [Point(j['xz']) if 'xz' in j else Point(j['x'], j['z']) for j in study['new_junctions']]
    return dict(road=road, foot=foot, line=line, walls=walls, near=near, band=band, doors=doors,
                shops=shops, stops=stops, parking=parking, junctions=junctions, prof=prof)


def ground(x, z):
    """Lidar ground at the nearest #324 profile station (2 m spacing)."""
    w = world()
    best = min(w['prof'], key=lambda r: (float(r['x'])-x)**2 + (float(r['z'])-z)**2)
    return float(best['lidar_m']), math.hypot(float(best['x'])-x, float(best['z'])-z), float(best['s'])


def station(pt):
    return world()['line'].project(pt if isinstance(pt, Point) else Point(pt))


def sidewalk_lines():
    """Mid-band lines on both sides: the road outline pushed out to the band centre."""
    w = world()
    ring = w['road'].buffer(CLEAR + .30).boundary
    return [g for g in sh.get_parts(ring.intersection(w['band'])) if isinstance(g, LineString) and g.length > 2]


def straight_spans(lines, length):
    """Straight chords of `length` metres that stay in the band, along each mid line."""
    w = world()
    out = []
    for ln in lines:
        s = 0.0
        while s + length <= ln.length:
            a, b = ln.interpolate(s), ln.interpolate(s + length)
            chord = LineString([a, b])
            if w['band'].covers(chord):
                out.append(chord)
                s += length
            else:
                s += 2.0
    return out


def walker_ok(chord):
    w = world()
    if any(chord.distance(d) < DOOR for d in w['doors']):
        return False
    if any(chord.distance(j) < CORNER for j in w['junctions']):
        return False
    (x0, z0), (x1, z1) = chord.coords
    h0, h1 = ground(x0, z0)[0], ground(x1, z1)[0]
    return abs(h1-h0) / chord.length <= MAX_GRADE


def choose():
    """Deterministic placement. Returns rows and a record of why each was chosen."""
    w = world()
    rng = random.Random(4671)
    base = [span(r) for r in production_rows()]
    rows, notes, taken = [], [], []

    def free(geom, gap=SPACING):
        return (all(t.distance(geom) >= gap for t in taken) and
                all(b.distance(geom) > BASE_SPACING for b in base))

    def add(style, role, a, b, heading, start, speed, note):
        size = SIZES[style] + rng.uniform(-.019, .019)
        build = (.932 if style % 2 else 1.03) + rng.uniform(-.034, .034)
        rows.append([style, role, round(size, 4), round(build, 4), speed, start, *a, *b, heading,
                     round(rng.random(), 4)])
        notes.append(note)

    # Through walks: straight chords of 18 m, then pick every eligible chord
    # that keeps SPACING from the ones already chosen, in route order.
    chords = sorted((c for c in straight_spans(sidewalk_lines(), 18.0) if walker_ok(c)),
                    key=lambda c: station(c.centroid))
    walk_styles = [2, 6, 11, 4, 8, 1, 5, 10, 0, 3]
    last = -1e9
    for chord in chords:
        s = station(chord.centroid)
        if s - last < 45 or not free(chord):
            continue
        k = len([n for n in notes if n['role'] == 'walk'])
        if k == len(walk_styles):
            break
        a, b = [tuple(round(v, 4) for v in p) for p in chord.coords]
        if k % 2:
            a, b = b, a
        speed = round(1.08 + .4*rng.random(), 2)
        add(walk_styles[k], 0, a, b, 0, round(rng.random(), 3), speed,
            {'role': 'walk', 'station': round(s, 1), 'length': round(chord.length, 2)})
        taken.append(chord)
        last = s

    # Shop pause: the mapped shop or service nearest the band, facing it.
    best = None
    for sid, tags, pt in w['shops']:
        if pt.distance(w['line']) > 30:
            continue
        spot = nearest_points(w['band'], pt)[0]
        d = spot.distance(pt)
        if d > 6 or not free(spot) or any(spot.distance(j) < CORNER for j in w['junctions']):
            continue
        if best is None or d < best[0]:
            best = (d, sid, tags, spot, pt)
    if best:
        d, sid, tags, spot, pt = best
        heading = round(math.degrees(math.atan2(pt.x-spot.x, pt.y-spot.y)), 3)
        a = (round(spot.x, 4), round(spot.y, 4))
        # The waiting shopper is the umbrella case: take the first style the
        # production hash makes a carrier, so the canopy test below applies.
        state = rng.getstate()
        for style in (9, 2, 6, 11, 4, 8, 1, 5, 10, 0, 3, 7):
            rng.setstate(state)
            add(style, 1, a, a, heading, 0, 0, {})
            if umbrella_eligible(rows[-1]):
                break
            rows.pop(); notes.pop()
        rows.pop(); notes.pop()
        rng.setstate(state)
        add(style, 1, a, a, heading, 0, 0, {'role': 'shop_pause', 'osm_node': sid,
            'kind': tags.get('shop') or tags.get('amenity'), 'to_shop_m': round(d, 2),
            'station': round(station(spot), 1)})
        taken.append(Point(a))

    # Sheltered chat: a pair 1.2 m apart in the widest band near a wall, with
    # a continuous PASSAGE left on the same pavement.
    # Chat: a pair 1.2 m apart wherever the footway is wide enough to leave a
    # PASSAGE beside them, nearest to a building wall. No canopy, arcade or
    # shelter is mapped along the path, so "sheltered" here means the
    # building side, away from the kerb. 0.5 m grid over the band.
    x0, z0, x1, z1 = (math.floor(v * 2) / 2 for v in w['band'].bounds)
    found = []
    for i in range(int((x1 - x0) * 2) + 2):
        for j in range(int((z1 - z0) * 2) + 2):
            c = Point(x0 + i / 2, z0 + j / 2)
            if not w['band'].covers(c) or any(c.distance(q) < CORNER for q in w['junctions']):
                continue
            k = nearest_points(w['road'], c)[0]
            nx, nz = c.x - k.x, c.y - k.y
            n = math.hypot(nx, nz) or 1
            nx, nz = nx / n, nz / n
            for tx, tz in ((-nz, nx), (nx, nz)):          # along the kerb, then across it
                a = Point(c.x - .6 * tx, c.y - .6 * tz)
                b = Point(c.x + .6 * tx, c.y + .6 * tz)
                if (w['band'].covers(a) and w['band'].covers(b) and free(sh.MultiPoint([a, b]))
                        and passage_ok(a, b)):
                    found.append((round(c.distance(w['walls']), 3), round(station(c), 2), a, b))
    if found:
        wall, s, a, b = min(found, key=lambda t: (t[0], t[1]))
        A = (round(a.x, 4), round(a.y, 4))
        B = (round(b.x, 4), round(b.y, 4))
        heading = math.degrees(math.atan2(B[0] - A[0], B[1] - A[1]))
        add(7, 2, A, A, round(heading + 7, 3), 0, 0, {'role': 'chat', 'station': round(s, 1),
            'to_wall_m': wall, 'candidates': len(found)})
        add(3, 3, B, B, round(heading + 173, 3), 0, 0, {'role': 'chat_partner'})
        taken.append(sh.MultiPoint([a, b]))
    return rows, notes


def passage_ok(a, b):
    """A PASSAGE-wide corridor stays open past the pair on the same pavement.

    The eroded free footway (footway minus walls and the two bodies, shrunk
    by half the passage width), clipped to 3.6 m round the pair, must connect
    a point 3 m before the pair to a point 3 m after it along the kerb."""
    w = world()
    walkable = w['foot'].difference(w['walls'].buffer(.258))
    people = a.buffer(BODY + .02).union(b.buffer(BODY + .02))
    mid = Point((a.x+b.x)/2, (a.y+b.y)/2)
    # Local: a detour round the block must not count as a passage.
    free = walkable.difference(people).buffer(-PASSAGE/2).intersection(mid.buffer(3.6))
    if free.is_empty:
        return False
    kerb = w['road'].exterior if w['road'].geom_type == 'Polygon' else w['road'].boundary
    s = kerb.project(mid)
    ends = []
    for ds in (-3.0, 3.0):
        k = kerb.interpolate(s + ds)
        reach = walkable.buffer(-PASSAGE/2)
        if reach.is_empty:
            return False
        ends.append(nearest_points(reach, k)[0])
    if any(e.distance(mid) < 1.5 for e in ends):
        return False
    return any(g.distance(ends[0]) < 1e-6 and g.distance(ends[1]) < 1e-6 for g in sh.get_parts(free))


def to_csv(rows):
    out = io.StringIO()
    out.write(HEADER + '\n')
    for row in rows:
        out.write(','.join(f'{v:.4f}'.rstrip('0').rstrip('.') for v in row) + '\n')
    return out.getvalue()


def placement(rows, notes):
    w = world()
    _, _, _, hashes = pinned()
    rec = []
    for i, (row, note) in enumerate(zip(rows, notes)):
        g = span(row)
        ends = [(row[6], row[7]), (row[8], row[9])]
        hs = [ground(*e) for e in ends]
        rec.append({**note, 'index': BASE_ROWS + i, 'style': int(row[0]), 'umbrella': umbrella_eligible(row),
                    'kerb_m': round(g.distance(w['road']), 3), 'wall_m': round(g.distance(w['walls']), 3),
                    'door_m': round(min(g.distance(d) for d in w['doors']), 2) if w['doors'] else None,
                    'corner_m': round(min(g.distance(j) for j in w['junctions']), 2),
                    'base_resident_m': round(min(span(b).distance(g) for b in production_rows()), 2),
                    'ground_m': [round(h[0], 3) for h in hs], 'profile_offset_m': [round(h[1], 2) for h in hs]})
    others = [span(r) for r in rows]
    gaps = [others[i].distance(others[j]) for i in range(len(others)) for j in range(i+1, len(others))
            if not (rows[i][1] == 2 and rows[j][1] == 3 and j == i+1)]
    stops = [{'osm_node': i, 'tags': t, 'route_m': round(p.distance(w['line']), 1),
              'station': round(station(p), 1)} for i, t, p in w['stops'] if p.distance(w['line']) < 20]
    parks = [{'osm_node': i, 'tags': t, 'route_m': round(p.distance(w['line']), 1)}
             for i, t, p in w['parking'] if p.distance(w['line']) < 20]
    return {
        'pinned_route': {'pr': 324, 'commit': PIN, 'sha256': hashes},
        'osm_sha256': hashlib.sha256((HERE / 'osm-buildings.json').read_bytes()).hexdigest(),
        'production_sha256': hashlib.sha256(PRODUCTION.read_bytes()).hexdigest(),
        'rules': {'body': BODY, 'umbrella_clear': CLEAR, 'door': DOOR, 'corner': CORNER,
                  'spacing': SPACING, 'base_spacing': BASE_SPACING, 'passage': PASSAGE, 'max_grade': MAX_GRADE},
        'band_m2': round(w['band'].area, 1), 'footway_m2': round(w['foot'].area, 1),
        'buildings_within_40m': len(w['near']), 'doors_mapped': len(w['doors']),
        'shops_within_30m': sum(1 for _, _, p in w['shops'] if p.distance(w['line']) < 30),
        'stops_within_20m': stops, 'parking_within_20m': parks,
        'min_gap_between_new_m': round(min(gaps), 3) if gaps else None,
        'residents': rec,
    }


def verify_trajectory(path):
    """Every sampled new-resident position stays on footway, off the carriageway and clear of walls."""
    w = world()
    foot = w['foot'].buffer(1e-3)
    sh.prepare(foot)
    out = {}
    by_t = {}
    for r in csv.DictReader(open(path, encoding='ascii')):
        run = out.setdefault(r['run'], {'samples': 0, 'outside_footway': 0, 'kerb_min_m': 9e9,
                                        'wall_min_m': 9e9, 'gap_min_m': 9e9, 'yielding': 0})
        p = Point(float(r['x']), float(r['z']))
        run['samples'] += 1
        run['kerb_min_m'] = min(run['kerb_min_m'], p.distance(w['road']))
        run['wall_min_m'] = min(run['wall_min_m'], p.distance(w['walls']))
        run['outside_footway'] += not foot.covers(p)
        run['yielding'] += r['yielding'] == '1'
        by_t.setdefault((r['run'], r['t']), []).append((int(r['index']), p))
    chat = {i for i, row in enumerate(choose()[0], BASE_ROWS) if row[1] in (2, 3)}
    for (run, _), pts in by_t.items():
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                if pts[i][0] in chat and pts[j][0] in chat:
                    continue
                g = pts[i][1].distance(pts[j][1])
                out[run]['gap_min_m'] = min(out[run]['gap_min_m'], g)
    return {k: {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()} for k, v in out.items()}


def drive_path():
    """Route 1 centreline every 2 m with heading (degrees clockwise from +Z), for the C# check."""
    line = world()['line']
    out = io.StringIO()
    out.write('s,x,z,heading\n')
    n = int(line.length // 2)
    for i in range(n + 1):
        s = min(i * 2.0, line.length)
        p, q = line.interpolate(s), line.interpolate(min(s + .5, line.length))
        if q.distance(p) < 1e-6:
            q, p = p, line.interpolate(s - .5)
        out.write(f'{s:.2f},{p.x:.4f},{p.y:.4f},{math.degrees(math.atan2(q.x-p.x, q.y-p.y)):.3f}\n')
    return out.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--verify')
    args = ap.parse_args()
    if args.verify:
        print(json.dumps(verify_trajectory(args.verify), indent=1))
        return
    rows, notes = choose()
    text = to_csv(rows)
    rep = json.dumps(placement(rows, notes), indent=1, ensure_ascii=False) + '\n'
    if args.check:
        ok = ((HERE / 'ReturnWalks.csv').read_text(encoding='ascii') == text and
              (HERE / 'drive-path.csv').read_text(encoding='ascii') == drive_path() and
              (HERE / 'placement.json').read_text(encoding='utf-8') == rep)
        print('current' if ok else 'STALE')
        sys.exit(0 if ok else 1)
    (HERE / 'ReturnWalks.csv').write_text(text, encoding='ascii', newline='\n')
    (HERE / 'placement.json').write_text(rep, encoding='utf-8', newline='\n')
    (HERE / 'drive-path.csv').write_text(drive_path(), encoding='ascii', newline='\n')
    print(f'{len(rows)} residents at indices {BASE_ROWS}–{BASE_ROWS+len(rows)-1}')


if __name__ == '__main__':
    main()
