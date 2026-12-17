"""Na Bělidle to Lidická through Staropramenná, in district metres.

Joins two open ends of the playable street network:
  Na Bělidle, cut at (145.02, -38.02), and Lidická, cut at (147.52, 26.16)
  and (146.95, 29.42), through the mapped Staropramenná (two-way).

Alignment: OSM snapshot (ODbL). Heights: ČÚZK DMR 5G profile (profile.csv,
refresh with --lidar PRAH72.zip). Widths, fillets, kerbs and the profile
smoothing are game estimates, using the same width rule as surfaces.py.

  python3 -B loop.py            # writes loop.json, junctions.csv, AndelLoop.bytes in --out
  python3 -B loop.py --check    # rebuilds in memory and compares with loop.json
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import struct
import sys
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
REPO = HERE.parents[3]
RES = REPO / 'unity/Assets/PragueDrive/Resources/Smichov'
sys.path[:0] = [str(SMICHOV / 'data')]
from projection import xz  # noqa: E402

STEP = .005           # plan grid, as surfaces.py
SHOULDER = 1.38       # raised footway incl. kerb, as surfaces.py / DriveLinks
CLOSE = 4.0           # metres, closing radius that fills junction inside corners (design)
WALL_GAP = .258       # footway stops this far from a mapped wall, as DriveLinks corridor.py
CLEAR = .10           # minimum gap from carriageway to a building outline
SMOOTH = 15.0         # metres, moving average on lidar heights (design)
TRACK = 1.43          # tram ribbon half-width, as surfaces.py
# Game stub ends from data/roads.json / DriveLinks/dead-ends.csv (corridor_cut rows).
BELIDLE_END = (145.02, -38.02)
LIDICKA_EB_END = (147.52, 26.16)
LIDICKA_WB_END = (146.95, 29.42)
# OSM ids.
BELIDLE, STAROPRAMENNA, LIDICKA_EB, LIDICKA_WB, PRESLOVA = 608944896, 4415017, 992638336, 992638337, 914751634
SOUTH, NORTH, NORTH_WB = 25675223, 4696980789, 4696829356


def width(tags):
    """Half-width from the OSM class, copied from surfaces.width()."""
    d, one = tags.get('highway'), tags.get('oneway') == 'yes'
    if d in ('primary', 'secondary', 'trunk', 'trunk_link'):
        return 3.52 if one else 4.12
    if d in ('tertiary', 'unclassified'):
        return 3.20 if one else 3.64
    if d == 'residential':
        return 2.90 if one else 3.15
    if d == 'living_street':
        return 2.76
    return 2.12


@lru_cache(maxsize=1)
def snapshot():
    return json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))


def way(wid):
    return next(w for w in snapshot()['ways'] if w['id'] == wid)


def node(nid):
    n = snapshot()['nodes'][str(nid)]
    return xz(n['lon'], n['lat'])


def path(wid, start, end):
    """Mapped points of a way from node start to node end, in either order."""
    refs = way(wid)['nodes']
    i, j = refs.index(start), refs.index(end)
    seq = refs[i:j + 1] if i <= j else refs[j:i + 1][::-1]
    return [node(r) for r in seq]


def project(line, p):
    """Point on line nearest p."""
    return sh.get_coordinates(line.interpolate(line.project(Point(p))))[0]


@lru_cache(maxsize=1)
def legs():
    """Centrelines, each in the legal OSM direction (Staropramenná is two-way)."""
    bel = LineString(path(BELIDLE, 338749426, SOUTH))
    a = [tuple(project(bel, BELIDLE_END))] + path(BELIDLE, 7806104772, SOUTH)
    eb = LineString(path(LIDICKA_EB, 8499165823, NORTH))
    c = [tuple(project(eb, LIDICKA_EB_END))] + path(LIDICKA_EB, 13815075842, NORTH)
    wb = LineString(path(LIDICKA_WB, NORTH_WB, 4599701595))
    d = path(LIDICKA_WB, NORTH_WB, 13815075841) + [tuple(project(wb, LIDICKA_WB_END))]
    return {
        'na_belidle': (LineString(a), way(BELIDLE)['tags']),
        'staropramenna': (LineString(path(STAROPRAMENNA, SOUTH, NORTH)), way(STAROPRAMENNA)['tags']),
        'lidicka_eastbound': (LineString(c), way(LIDICKA_EB)['tags']),
        'lidicka_westbound': (LineString(d), way(LIDICKA_WB)['tags']),
        'preslova_stub': (LineString(path(PRESLOVA, NORTH, NORTH_WB)), way(PRESLOVA)['tags']),
    }


def buildings():
    out = []
    for b in snapshot()['buildings']:
        poly = Polygon([node(r) for r in b['nodes']])
        if poly.is_valid and poly.area > 1:
            out.append((b['id'], poly))
    return out


@lru_cache(maxsize=1)
def paving():
    parts = []
    for line, tags in legs().values():
        parts.append(line.buffer(width(tags), quad_segs=5))
        if tags.get('railway') == 'tram':
            parts.append(line.buffer(TRACK, quad_segs=5))
    road = sh.union_all(parts, grid_size=STEP)
    # Fill the inside corners where the legs meet (design radius).
    road = road.buffer(CLOSE, quad_segs=6).buffer(-CLOSE, quad_segs=6)
    road = sh.set_precision(road.simplify(.012), STEP)
    walls = sh.union_all([p for _, p in buildings()])
    apron = road.buffer(SHOULDER, quad_segs=4).difference(walls.buffer(WALL_GAP))
    sidewalk = sh.set_precision(apron.difference(road).simplify(.008), STEP)
    stone = sh.intersection(road, legs()['na_belidle'][0].buffer(width(way(BELIDLE)['tags'])), grid_size=STEP)
    return road, sidewalk, stone


# ---- heights -----------------------------------------------------------------

def lidar_samples(zips, pts):
    import laspy
    from scipy.interpolate import LinearNDInterpolator
    sys.path.insert(0, str(REPO / 'unity/Tools/HillHeights'))
    from hill_heights import to_czech
    cz = to_czech(pts)
    lo, hi = cz.min(axis=0) - 30, cz.max(axis=0) + 30
    xyz = []
    for name in zips:
        with zipfile.ZipFile(name) as z:
            member = next(m for m in z.namelist() if m.lower().endswith('.laz'))
            las = laspy.read(io.BytesIO(z.read(member)))
        p = np.column_stack([las.x, las.y, las.z])
        keep = (p[:, 0] > lo[0]) & (p[:, 0] < hi[0]) & (p[:, 1] > lo[1]) & (p[:, 1] < hi[1])
        xyz.append(p[keep])
    xyz = np.unique(np.concatenate(xyz), axis=0)
    return LinearNDInterpolator(xyz[:, :2], xyz[:, 2])(cz), len(xyz)


def stations(line, step=1.0):
    n = max(2, int(math.ceil(line.length / step)) + 1)
    s = np.linspace(0, line.length, n)
    return s, sh.get_coordinates(sh.line_interpolate_point(line, s))


def write_profile(zips):
    rows, counts = [], []
    for name, (line, _) in legs().items():
        s, p = stations(line)
        h, n = lidar_samples(zips, p)
        counts.append(n)
        rows += [(name, a, b) for a, b in zip(s, h)]
    with (HERE / 'profile.csv').open('w', encoding='utf-8', newline='') as f:
        f.write(f'# DMR 5G ground (ČÚZK), Bpv metres, per-leg TIN of {min(counts)}-{max(counts)} points '
                f'(30 m margin) from '
                f'{" + ".join(Path(z).name for z in zips)}; EPSG:5514 via HillHeights to_czech\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['leg', 's', 'lidar_m'])
        for name, a, b in rows:
            w.writerow([name, f'{a:.2f}', f'{b:.3f}'])


def read_profile():
    out = {}
    with (HERE / 'profile.csv').open(encoding='utf-8') as f:
        for r in csv.DictReader(line for line in f if not line.startswith('#')):
            out.setdefault(r['leg'], []).append((float(r['s']), float(r['lidar_m'])))
    return {k: np.array(v) for k, v in out.items()}


def load_ground(path=RES / 'Ground.bytes'):
    data = gzip.decompress(Path(path).read_bytes())
    magic, groups, count = struct.unpack_from('<Iii', data, 0)
    assert magic == 0x31304750, 'Expected PG01'
    offset, layers = 12, []
    for _ in range(groups):
        kind = data[offset]
        n, = struct.unpack_from('<i', data, offset + 1)
        offset += 5
        layers.append((kind, np.frombuffer(data, '<f4', 9 * n, offset).reshape(n, 3, 3)))
        offset += 36 * n
    obstacles = np.frombuffer(data, '<f4', 5 * count, offset).reshape(count, 5)
    return layers, obstacles


def ground_sample(layers, x, z, back=None):
    """First paved (asphalt or cobble) triangle containing (x, z); like DistrictGround.Sample.

    back: a point further into the existing street, used when (x, z) is on the cap edge."""
    best = None
    for kind, t in layers:
        if kind not in (0, 1):
            continue
        t = t.astype(float)
        p0 = t[:, 0]
        ax, az = t[:, 1, 0] - p0[:, 0], t[:, 1, 2] - p0[:, 2]
        bx, bz = t[:, 2, 0] - p0[:, 0], t[:, 2, 2] - p0[:, 2]
        area = ax * bz - az * bx
        dx, dz = x - p0[:, 0], z - p0[:, 2]
        with np.errstate(divide='ignore', invalid='ignore'):
            u = (dx * bz - dz * bx) / area
            v = (dz * ax - dx * az) / area
        inside = np.flatnonzero((np.minimum(1 - u - v, np.minimum(u, v)) >= -2e-5) & (np.abs(area) > 1e-8))
        if len(inside):
            i = inside[0]
            best = p0[i, 1] + (t[i, 1, 1] - p0[i, 1]) * u[i] + (t[i, 2, 1] - p0[i, 1]) * v[i]
            break
    if best is None and back is not None:
        return ground_sample(layers, *back)
    return None if best is None else float(best)


@lru_cache(maxsize=1)
def game_ends():
    layers, _ = load_ground()
    out = {}
    for key, p, line in (('na_belidle', BELIDLE_END, 'na_belidle'),
                         ('lidicka_eastbound', LIDICKA_EB_END, 'lidicka_eastbound'),
                         ('lidicka_westbound', LIDICKA_WB_END, 'lidicka_westbound')):
        # Sample 1.5 m back inside the shipped street, where the paving is certain.
        l = legs()[line][0]
        c = sh.get_coordinates(l)
        d = (c[1] - c[0]) if key != 'lidicka_westbound' else (c[-2] - c[-1])
        d = d / np.linalg.norm(d)
        q = np.array(p) - 1.5 * d
        out[key] = ground_sample(layers, *q)
    return out


def smooth(y, k):
    k = max(1, int(k)) | 1
    return np.convolve(np.pad(y, k // 2, mode='edge'), np.ones(k) / k, mode='valid')


@lru_cache(maxsize=1)
def heights():
    """Per-leg (s, design height). Lidar shape, smoothed, then tilted so the
    legs meet the shipped pavement at the three old ends and share one height
    at each junction node. Returns heights in game metres (shipped datum)."""
    prof = read_profile()
    ends = game_ends()
    raw = {k: smooth(v[:, 1], SMOOTH) for k, v in prof.items()}
    # Datum: the game height at the Na Bělidle end minus lidar there.
    off = ends['na_belidle'] - raw['na_belidle'][0]
    junction = {'south': raw['na_belidle'][-1] + off,
                'north': raw['staropramenna'][-1] + off}
    north_wb = raw['preslova_stub'][-1] + off
    pins = {
        'na_belidle': (ends['na_belidle'], junction['south']),
        'staropramenna': (junction['south'], junction['north']),
        'lidicka_eastbound': (ends['lidicka_eastbound'], junction['north']),
        'preslova_stub': (junction['north'], north_wb),
        'lidicka_westbound': (north_wb, ends['lidicka_westbound']),
    }
    out = {}
    for k, (y0, y1) in pins.items():
        s, y = prof[k][:, 0], raw[k] + off
        t = s / s[-1]
        out[k] = (s, y + (y0 - y[0]) * (1 - t) + (y1 - y[-1]) * t)
    return out, off, ends


def height_at(x, z):
    """Design height at a plan point: nearest leg, by station."""
    h, _, _ = heights()
    best = None
    for name, (line, _) in legs().items():
        d = line.distance(Point(x, z))
        if best is None or d < best[0] - 1e-6:
            s, y = h[name]
            best = (d, float(np.interp(line.project(Point(x, z)), s, y)))
    return best[1]


def grades():
    h, _, _ = heights()
    out = {}
    for k, (s, y) in h.items():
        g = np.diff(y) / np.diff(s)
        out[k] = {'length_m': round(float(s[-1]), 2), 'rise_m': round(float(y[-1] - y[0]), 3),
                  'max_grade_pct': round(float(np.max(np.abs(g)) * 100), 2)}
    return out


# ---- mesh ---------------------------------------------------------------------

def triangles(poly):
    poly = poly.segmentize(1.5)
    tris = sh.get_parts(sh.constrained_delaunay_triangles(poly))
    out = []
    for t in tris:
        c = sh.get_coordinates(t)[:3]
        a = (c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) - (c[1, 1] - c[0, 1]) * (c[2, 0] - c[0, 0])
        if abs(a) < 1e-6:
            continue
        if a > 0:          # clockwise seen from +Y, like the game's ribbons (y up, normal +Y)
            c = c[[0, 2, 1]]
        out.append([(x, height_at(x, z), z) for x, z in c])
    return np.array(out, dtype='<f4')


def obstacle_boxes():
    """Oriented rectangles (x, z, half width, half length, yaw deg clockwise)
    for building outlines within 6 m of the new paving."""
    road, sidewalk, _ = paving()
    near = road.union(sidewalk).buffer(6)
    boxes = []
    for bid, poly in buildings():
        if not poly.intersects(near):
            continue
        r = poly.minimum_rotated_rectangle
        c = sh.get_coordinates(r)[:4]
        e1, e2 = c[1] - c[0], c[2] - c[1]
        l1, l2 = np.linalg.norm(e1), np.linalg.norm(e2)
        fwd = e1 / l1 if l1 >= l2 else e2 / l2
        cx, cz = c.mean(axis=0)
        yaw = math.degrees(math.atan2(fwd[0], fwd[1])) % 180
        boxes.append((bid, float(cx), float(cz), float(min(l1, l2) / 2), float(max(l1, l2) / 2), yaw))
    return boxes


def box_polygon(o):
    x, z, a, b, yaw = map(float, o)
    r = math.radians(yaw)
    right, fwd = (math.cos(r), -math.sin(r)), (math.sin(r), math.cos(r))
    return Polygon([(x + sx * a * right[0] + sz * b * fwd[0], z + sx * a * right[1] + sz * b * fwd[1])
                    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def pack(groups, boxes):
    body = io.BytesIO()
    body.write(struct.pack('<Iii', 0x31304750, len(groups), len(boxes)))
    for kind, tris in groups:
        body.write(struct.pack('<Bi', kind, len(tris)))
        body.write(np.ascontiguousarray(tris, '<f4').tobytes())
    for b in boxes:
        body.write(struct.pack('<5f', *b[1:]))
    return gzip.compress(body.getvalue(), mtime=0)


def build():
    road, sidewalk, stone = paving()
    asphalt = road.difference(stone)
    groups = [(0, triangles(asphalt)), (1, triangles(stone)), (2, triangles(sidewalk))]
    for g in groups:   # raise the footway by the kerb height, as the shipped street (14 cm)
        if g[0] == 2:
            g[1][:, :, 1] += .14
    boxes = obstacle_boxes()
    walls = sh.union_all([p for _, p in buildings()])
    h, off, ends = heights()
    summary = {
        'source': {'osm': snapshot()['source'], 'retrieved': snapshot()['retrieved'],
                   'ways': {k: v for k, v in (('na_belidle', BELIDLE), ('staropramenna', STAROPRAMENNA),
                                              ('lidicka_eastbound', LIDICKA_EB), ('lidicka_westbound', LIDICKA_WB),
                                              ('preslova_stub', PRESLOVA))},
                   'way_versions': {str(w['id']): w['version'] for w in snapshot()['ways']}},
        'legs': {k: {'length_m': round(l.length, 2), 'half_width_m': width(t),
                     'oneway': t.get('oneway', ''), 'access': t.get('access', t.get('motor_vehicle', '')),
                     'surface': t.get('surface', ''), 'highway': t.get('highway', '')}
                 for k, (l, t) in legs().items()},
        'grades': grades(),
        'lidar_to_game_offset_m': round(float(off), 3),
        'game_end_heights_m': {k: round(v, 3) for k, v in ends.items()},
        'areas_m2': {'road': round(road.area, 1), 'cobble': round(stone.area, 1), 'sidewalk': round(sidewalk.area, 1)},
        'triangles': {str(k): len(t) for k, t in groups},
        'obstacles': len(boxes),
        'min_road_to_building_m': round(float(road.distance(walls)), 3),
        'road_overlaps_building_m2': round(float(road.intersection(walls).area), 3),
    }
    prof = read_profile()
    _, shipped = load_ground()
    window = road.buffer(30)
    near = [box_polygon(o) for o in shipped if window.contains(Point(float(o[0]), float(o[1])))]
    summary['shipped_obstacles_within_30m'] = len(near)
    summary['min_road_to_shipped_obstacle_m'] = round(float(min(road.distance(b) for b in near)), 3) if near else None
    summary['tilt_to_pins_max_m'] = round(max(float(np.max(np.abs(y - (smooth(prof[k][:, 1], SMOOTH) + off))))
                                              for k, (_, y) in h.items()), 3)
    summary['design_minus_district_grade_m'] = district_difference()
    data = pack(groups, boxes)
    summary['pack_bytes'] = len(data)
    summary['pack_sha256'] = hashlib.sha256(data).hexdigest()
    return summary, data, groups, boxes


def junction_rows():
    h, _, _ = heights()
    rows = []
    for name, nid in (('Na Bělidle / Staropramenná', SOUTH), ('Staropramenná / Lidická', NORTH),
                      ('Lidická busway / Preslova', NORTH_WB)):
        x, z = node(nid)
        rows.append((name, nid, round(x, 2), round(z, 2), round(height_at(x, z), 3)))
    return rows


def district_difference():
    """Design height minus the shipped district grade (geometry.elevation) on each centreline."""
    sys.path.insert(0, str(SMICHOV))
    from geometry import elevation
    h, _, _ = heights()
    out = {}
    for k, (line, _) in legs().items():
        s, p = stations(line, 2.0)
        d = np.array([float(np.interp(a, *h[k])) - elevation(x, z) for a, (x, z) in zip(s, p)])
        out[k] = {'max_abs_m': round(float(np.max(np.abs(d))), 3), 'mean_m': round(float(np.mean(d)), 3)}
    return out


def extend(base):
    """Add the connection to the district layers (same keys as surfaces.make_layers)."""
    road, sidewalk, stone = paving()
    new_road = sh.union(base['road'], road, grid_size=STEP)
    hard = sh.union_all([base['road'], base['sidewalk'], sidewalk], grid_size=STEP)
    return dict(road=new_road,
                asphalt=sh.union(base['asphalt'], road.difference(stone), grid_size=STEP),
                stone=sh.union(base['stone'], stone, grid_size=STEP),
                sidewalk=sh.difference(hard, new_road, grid_size=STEP),
                grass=sh.difference(base['grass'], sh.union(road, sidewalk), grid_size=STEP),
                gravel=sh.difference(base['gravel'], sh.union(road, sidewalk), grid_size=STEP))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lidar', nargs='+', help='DMR 5G zip(s), e.g. PRAH72.zip; refreshes profile.csv')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--out', default='/tmp', help='folder for AndelLoop.bytes (not committed)')
    args = ap.parse_args()
    if args.lidar:
        write_profile(args.lidar)
    summary, data, _, _ = build()
    text = json.dumps(summary, ensure_ascii=False, indent=1) + '\n'
    if args.check:
        old = (HERE / 'loop.json').read_text(encoding='utf-8')
        if old != text:
            sys.exit('loop.json is stale; rerun loop.py')
        print('loop.json current')
        return
    (HERE / 'loop.json').write_text(text, encoding='utf-8')
    with (HERE / 'junctions.csv').open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['junction', 'osm_node', 'x', 'z', 'design_y'])
        w.writerows(junction_rows())
    Path(args.out, 'AndelLoop.bytes').write_bytes(data)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
