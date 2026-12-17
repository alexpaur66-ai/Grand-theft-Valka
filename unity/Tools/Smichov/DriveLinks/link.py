"""Franty Kocourka to Pod Kesnerkou: the one-way link the 150 m corridor cut.

Recreates the original gap from the district polygons. Reads osm-snapshot.json,
Ground.bytes and Route.csv, and a lidar profile (profile.csv, made from the
ČÚZK DMR 5G sheets with --lidar). Writes link.json and dead-ends.csv, and
with --before a control PG01 without the connector for the Replay check.
Nothing shared is modified.

  python3 link.py --check
  python3 link.py --lidar PRAH72.zip PRAH73.zip     # refresh profile.csv
  python3 link.py --before /tmp/Before.bytes      # unpaved control

Map data © OpenStreetMap contributors, ODbL 1.0. Terrain © ČÚZK (DMR 5G).
"""
import argparse
import csv
import gzip
import io
import json
import math
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
REPO = HERE.parents[3]
RES = REPO / 'unity/Assets/PragueDrive/Resources/Smichov'
sys.path[:0] = [str(SMICHOV / 'data'), str(SMICHOV)]
from projection import xz  # noqa: E402

HALF_WIDTH = 2.45        # 4.9 m carriageway; surfaces.width() would give 2.90, which reaches
                         # 0.33 m into two distant house walls (distance-collisions.json)
CLEAR = .10              # minimum gap from the carriageway edge to any static obstacle
PROFILE = 'lidar'        # DMR 5G shape; the radar-based 'draped' option peaks near 29 %
FILLET = 6.0             # metres, centreline radius at mapped corners sharper than 20 degrees
STEP = 1.0               # metres between cross-sections
SMOOTH = 30.0            # metres, moving average on the height profile
APRON = 6.0              # metres, paved disc where the west arm of Pod Kesnerkou joins
# Game stub ends (Tools/Smichov/data/roads.json, ids 35184376761546 and 35184376761537).
START = (-9.56, -1357.52)   # Franty Kocourka, last paved point before the gap
END = (-16.97, -1257.39)    # Pod Kesnerkou, first paved point after the gap
JUNCTION = 26781914         # Franty Kocourka meets Pod Kesnerkou
FRANTY, KESNERKOU = 4672714, 4672705


# ---- inputs ----------------------------------------------------------------

def snapshot():
    return json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))


def way(snap, way_id):
    return next(w for w in snap['ways'] if w['id'] == way_id)


def node_xz(snap, node_id):
    n = snap['nodes'][str(node_id)]
    return xz(n['lon'], n['lat'])


def load_ground(path=RES / 'Ground.bytes'):
    data = gzip.decompress(Path(path).read_bytes())
    magic, groups, count = struct.unpack_from('<Iii', data, 0)
    assert magic == 0x31304750, 'Expected PG01'
    offset, layers = 12, []
    for _ in range(groups):
        kind = data[offset]
        n, = struct.unpack_from('<i', data, offset + 1)
        offset += 5
        tri = np.frombuffer(data, '<f4', 9 * n, offset).reshape(n, 3, 3)
        offset += 36 * n
        layers.append((kind, tri))
    obstacles = np.frombuffer(data, '<f4', 5 * count, offset).reshape(count, 5)
    assert offset + 20 * count == len(data), 'Unexpected ground data'
    return layers, obstacles


def obstacle_polygon(o):
    x, z, a, b, yaw = map(float, o)
    r = math.radians(yaw)
    right, fwd = (math.cos(r), -math.sin(r)), (math.sin(r), math.cos(r))
    return Polygon([(x + sx * a * right[0] + sz * b * fwd[0], z + sx * a * right[1] + sz * b * fwd[1])
                    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


class Ground:
    """Python twin of DistrictGround.Sample (first containing triangle wins)."""
    def __init__(self, layers):
        self.kind = np.concatenate([np.full(len(t), k) for k, t in layers])
        self.tri = np.concatenate([t for _, t in layers]).astype(float)

    def sample(self, x, z):
        t = self.tri
        p0 = t[:, 0]
        ax, az = t[:, 1, 0] - p0[:, 0], t[:, 1, 2] - p0[:, 2]
        bx, bz = t[:, 2, 0] - p0[:, 0], t[:, 2, 2] - p0[:, 2]
        area = ax * bz - az * bx
        dx, dz = x - p0[:, 0], z - p0[:, 2]
        with np.errstate(divide='ignore', invalid='ignore'):
            u = (dx * bz - dz * bx) / area
            v = (dz * ax - dx * az) / area
        inside = np.flatnonzero((np.minimum(1 - u - v, np.minimum(u, v)) >= -2e-5) & (np.abs(area) > 1e-8))
        if not len(inside):
            return None, None
        i = inside[0]
        y = p0[i, 1] + (t[i, 1, 1] - p0[i, 1]) * u[i] + (t[i, 2, 1] - p0[i, 1]) * v[i]
        return float(y), int(self.kind[i])


# ---- geometry ----------------------------------------------------------------

def centreline(snap):
    """Legal direction: north-west on Franty Kocourka, then east on Pod Kesnerkou.

    The game stub already ends 2.5 m past crossing node 30930843, so the link
    starts at the stub end and continues from the next mapped node."""
    franty, kes = way(snap, FRANTY)['nodes'], way(snap, KESNERKOU)['nodes']
    a = [node_xz(snap, n) for n in franty[franty.index(30930843) + 1:franty.index(JUNCTION) + 1]]
    j = kes.index(JUNCTION)
    b = [node_xz(snap, n) for n in kes[j + 1:kes.index(12601967283) + 1]]
    return LineString(fillet([START] + a + b + [END]))


def fillet(points, radius=FILLET, sharp=20.0):
    """Round mapped corners with circular arcs; OSM nodes are polyline corners."""
    p = [np.array(q, float) for q in points]
    out = [p[0]]
    for i in range(1, len(p) - 1):
        u, v = p[i] - p[i - 1], p[i + 1] - p[i]
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        turn = math.atan2(u[0] * v[1] - u[1] * v[0], float(u @ v))
        if abs(math.degrees(turn)) < sharp:
            out.append(p[i]); continue
        r = min(radius, .5 * min(lu, lv) / math.tan(abs(turn) / 2))
        t = r * math.tan(abs(turn) / 2)
        a, b = p[i] - t * u, p[i] + t * v
        n = np.array([-u[1], u[0]]) * math.copysign(1, turn)
        centre = a + r * n
        a0 = math.atan2(*(a - centre)[::-1]); a1 = math.atan2(*(b - centre)[::-1])
        sweep = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(9):
            ang = a0 + sweep * k / 8
            out.append(centre + r * np.array([math.cos(ang), math.sin(ang)]))
    out.append(p[-1])
    return [tuple(q) for q in out]


def stations(line):
    n = int(line.length // STEP)
    s = np.append(np.arange(n + 1) * STEP, line.length) if line.length % STEP > 1e-6 else np.arange(n + 1) * STEP
    pts = np.array([line.interpolate(v).coords[0] for v in s])
    d = np.gradient(pts, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return s, pts, d


def min_radius(pts):
    r = []
    for a, b, c in zip(pts[:-2], pts[1:-1], pts[2:]):
        ab, bc, ca = np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c)
        cross = abs((b - a)[0] * (c - a)[1] - (b - a)[1] * (c - a)[0])
        r.append(math.inf if cross < 1e-9 else ab * bc * ca / (2 * cross))
    return min(r)


# ---- lidar -----------------------------------------------------------------

def lidar_profile(zips, pts):
    import laspy
    from scipy.interpolate import LinearNDInterpolator
    sys.path.insert(0, str(REPO / 'unity/Tools/HillHeights'))
    from hill_heights import to_czech
    cz = to_czech(pts)
    lo, hi = cz.min(axis=0) - 40, cz.max(axis=0) + 40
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


def write_profile(s, h, count, zips):
    with (HERE / 'profile.csv').open('w', encoding='utf-8', newline='') as f:
        f.write(f'# DMR 5G ground (ČÚZK), Bpv metres, TIN of {count} points from '
                f'{" + ".join(Path(z).name for z in zips)}; EPSG:5514 via HillHeights to_czech\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['s', 'lidar_m'])
        for a, b in zip(s, h):
            w.writerow([f'{a:.2f}', f'{b:.3f}'])


def read_profile():
    with (HERE / 'profile.csv').open(encoding='utf-8') as f:
        rows = list(csv.DictReader(line for line in f if not line.startswith('#')))
    return np.array([float(r['s']) for r in rows]), np.array([float(r['lidar_m']) for r in rows])


# ---- design ------------------------------------------------------------------

def design(s, source, y0, y1):
    """Smoothed source shape, tilted linearly so it meets the shipped pavement at both ends."""
    k = int(SMOOTH / STEP) | 1
    y = np.convolve(np.pad(source, k // 2, mode='edge'), np.ones(k) / k, mode='valid')
    off = (y0 - y[0]) + ((y1 - y[-1]) - (y0 - y[0])) * s / s[-1]
    return y + off, off + (y - source)


def drape(s, shipped, y0, y1):
    """Follow the shipped (radar-based) ground under the centreline, smoothed, pinned at the joins."""
    raw = np.array(shipped, float)
    return design(s, raw, y0, y1)


def ribbon_triangles(pts, d, y, half=HALF_WIDTH):
    n = np.column_stack([d[:, 1], -d[:, 0]])          # right of travel
    left, right = pts - half * n, pts + half * n
    tris = []
    for i in range(len(pts) - 1):
        a = (left[i][0], y[i], left[i][1]); b = (right[i][0], y[i], right[i][1])
        c = (left[i + 1][0], y[i + 1], left[i + 1][1]); e = (right[i + 1][0], y[i + 1], right[i + 1][1])
        tris += [(a, c, b), (b, c, e)]
    return np.array(tris, dtype='<f4')


def apron_triangles(centre, height, radius=APRON, sides=24):
    c = (centre[0], height, centre[1])
    ring = [(centre[0] + radius * math.cos(2 * math.pi * k / sides), height,
             centre[1] + radius * math.sin(2 * math.pi * k / sides)) for k in range(sides + 1)]
    return np.array([(c, ring[k + 1], ring[k]) for k in range(sides)], dtype='<f4')


def original_ground(layers):
    """Reconstruct just the two study tiles with their original radar grade.

    The study pins the lidar profile to these stub heights. Sampling the
    already fitted link here would move the joins again on every rebuild.
    Keep all newer surfaces elsewhere, including ramps, garage and setts.
    """
    from geometry import district_elevation, samples
    from surfaces import CURB, district
    from street import PAVING, tiles, triangles
    from DriveLinks.corridor import active

    path = LineString(samples()[:, [1, 3]])
    shapes = district()
    control = []
    for tile in filter(active, tiles()):
        x, z, east, north = tile
        # Every material group for one street tile stays within that tile.
        inside = [i for i, (_, v) in enumerate(layers)
                  if v[:, :, 0].min() >= x and v[:, :, 0].max() <= east and
                  v[:, :, 2].min() >= z and v[:, :, 2].max() <= north]
        if not inside or inside != list(range(min(inside), max(inside)+1)):
            raise ValueError(f'Check pre-link groups in {tile}')
        near = path.distance(Polygon.from_bounds(*tile)) < 170
        old = []
        for name, (kind, *_) in PAVING.items():
            tri = triangles(shapes[name], tile, near, refine=False)
            if tri is not None:
                px, pz = tri.astype(float).reshape(-1, 2).T
                py = district_elevation(px, pz) + (CURB if kind >= 2 else 0)
                old.append((kind, np.column_stack((px, py, pz)).astype('<f4').reshape(-1, 3, 3)))
        control.append((inside, old))
    result = list(layers)
    for ids, groups in reversed(control):
        result[ids[0]:ids[-1]+1] = groups
    return result


def write_control(path, layers, obstacles):
    if Path(path).resolve().is_relative_to(RES.resolve()):
        raise ValueError('Keep comparison grounds outside the installed packs')
    out = io.BytesIO()
    out.write(struct.pack('<Iii', 0x31304750, len(layers), len(obstacles)))
    for kind, tri in layers:
        out.write(struct.pack('<Bi', kind, len(tri)))
        out.write(np.ascontiguousarray(tri, '<f4').tobytes())
    out.write(np.ascontiguousarray(obstacles, '<f4').tobytes())
    Path(path).write_bytes(gzip.compress(out.getvalue(), mtime=0))


def write_scratch(path, link_tris, layers, obstacles, drop):
    """Reproduce the initial proof ribbon only. It overlaps the old turf."""
    if drop:
        raise ValueError('The study ribbon would cross existing contacts')
    write_control(path, [(0, link_tris)] + layers, obstacles)


# ---- survey ------------------------------------------------------------------

def dead_ends():
    """Every drivable end in roads.json that joins no other drivable line."""
    roads = json.loads((SMICHOV / 'data/roads.json').read_text(encoding='utf-8'))['features']
    with (SMICHOV / 'data/route.csv').open(encoding='utf-8') as f:
        route = LineString([(float(r['x']), float(r['z'])) for r in csv.DictReader(f)])
    drv = [f for f in roads if not f['tunnel'] and f['detail'] not in ('subway', 'disused', 'corridor')
           and (f['kind'] in ('major_road', 'minor_road') or f['detail'] in ('busway', 'living_street'))]
    lines = [LineString(f['xz']) for f in drv]
    rows = []
    for i, f in enumerate(drv):
        for end in (f['xz'][0], f['xz'][-1]):
            p = Point(end)
            if any(j != i and lines[j].distance(p) < .6 for j in range(len(lines))):
                continue
            gap = route.distance(p)
            rows.append({'station_m': round(route.project(p)), 'route_gap_m': round(gap, 1),
                         'cause': 'corridor_cut' if gap > 149 else 'inside_corridor',
                         'name': f['name'], 'highway': f['detail'], 'oneway': f['onewayTag'],
                         'access': f['access'], 'x': end[0], 'z': end[1]})
    rows.sort(key=lambda r: (r['station_m'], r['x'], r['z']))
    return rows


def build(args):
    snap = snapshot()
    line = centreline(snap)
    s, pts, d = stations(line)
    if args.lidar:
        lidar, count = lidar_profile(args.lidar, pts)
        write_profile(s, lidar, count, args.lidar)
    ps, lidar = read_profile()
    assert len(ps) == len(s) and np.allclose(ps, s, atol=.01), 'profile.csv does not match the centreline'
    layers, obstacles = load_ground()
    layers = original_ground(layers)
    ground = Ground(layers)
    y0, k0 = ground.sample(*START)
    y1, k1 = ground.sample(*END)
    assert k0 == 0 and k1 == 0, 'Link ends must sit on shipped asphalt'
    # What the shipped ground does under the same centreline.
    shipped = [ground.sample(x, z) for x, z in pts]
    paved = [k in (0, 1) for _, k in shipped]
    first_gap = next(i for i, p in enumerate(paved) if not p)
    last_gap = len(paved) - 1 - next(i for i, p in enumerate(reversed(paved)) if not p)
    under = np.array([h for h, _ in shipped])
    profiles = {}
    for name, source in (('draped', under), ('lidar', lidar)):
        y, off = design(s, source, y0, y1)
        grade = np.diff(y) / np.diff(s)
        profiles[name] = (y, {
            'rise_m': round(float(y[-1] - y[0]), 2),
            'source_rise_m': round(float(source[-1] - source[0]), 2),
            'offset_at_ends_m': [round(float(off[0]), 3), round(float(off[-1]), 3)],
            'max_grade': round(float(np.abs(grade).max()), 4),
            'max_grade_at_s': round(float(s[int(np.abs(grade).argmax())]), 1),
            'mean_grade': round(float((y[-1] - y[0]) / s[-1]), 4),
            'above_shipped_ground_m': {'min': round(float((y - under).min()), 2),
                                       'max': round(float((y - under).max()), 2)},
        })
    y = profiles[PROFILE][0]
    junction = node_xz(snap, JUNCTION)
    band = LineString(pts).buffer(HALF_WIDTH + CLEAR, cap_style='flat').union(Point(junction).buffer(APRON + CLEAR))
    hits = [i for i, o in enumerate(obstacles) if obstacle_polygon(o).intersects(band)]
    edge = LineString(pts).buffer(HALF_WIDTH, cap_style='flat').union(Point(junction).buffer(APRON))
    near = min(edge.exterior.distance(obstacle_polygon(o)) for o in obstacles
               if obstacle_polygon(o).distance(edge) < 3)
    buildings = json.loads((SMICHOV / 'data/buildings.json').read_text(encoding='utf-8'))
    houses = [b['id'] for b in buildings
              if Polygon(np.reshape(b['outline'], (-1, 2))).intersects(band)]
    js = line.project(Point(junction))
    tris = np.concatenate([ribbon_triangles(pts, d, y), apron_triangles(junction, float(np.interp(js, s, y)))])
    franty, kes = way(snap, FRANTY), way(snap, KESNERKOU)
    report = {
        'attribution': '© OpenStreetMap contributors (ODbL 1.0); DMR 5G © ČÚZK',
        'osm_accessed': snap['accessed'],
        'ways': [{k: w[k] for k in ('id', 'version', 'timestamp', 'tags')} for w in (franty, kes)],
        'tags_absent_on_link': [t for t in ('layer', 'bridge', 'tunnel', 'access', 'barrier')
                                if not any(t in w['tags'] for w in (franty, kes))],
        'barrier_nodes': [k for k, n in snap['nodes'].items() if 'barrier' in n['tags']],
        'direction': 'one-way: north-west on Franty Kocourka, then east on Pod Kesnerkou (OSM node order)',
        'start': START, 'end': END,
        'length_m': round(line.length, 2),
        'unpaved_in_shipped_ground_m': round(float(s[last_gap] - s[first_gap]), 1),
        'unpaved_from_s': round(float(s[first_gap]), 1), 'unpaved_to_s': round(float(s[last_gap]), 1),
        'min_centreline_radius_m': round(min_radius(pts), 2),
        'half_width_m': HALF_WIDTH,
        'end_heights_game_m': [round(y0, 3), round(y1, 3)],
        'lidar_end_heights_m': [round(float(lidar[0]), 3), round(float(lidar[-1]), 3)],
        'profile_used': PROFILE,
        'profiles': {k: v[1] for k, v in profiles.items()},
        'obstacles_within_clearance': hits,
        'closest_obstacle_to_edge_m': round(float(near), 3),
        'building_outlines_crossed': houses,
        'junction_apron': {'node': JUNCTION, 'x': round(junction[0], 2), 'z': round(junction[1], 2),
                           'radius_m': APRON, 'reason': 'three mapped arms meet; the west arm is not paved here'},
        'link_triangles': len(tris),
    }
    path = io.StringIO()
    path.write('s,x,z,y\n')
    for i in range(0, len(s), 2):
        path.write(f'{s[i]:.2f},{pts[i][0]:.3f},{pts[i][1]:.3f},{y[i]:.3f}\n')
    if (len(s) - 1) % 2:
        path.write(f'{s[-1]:.2f},{pts[-1][0]:.3f},{pts[-1][1]:.3f},{y[-1]:.3f}\n')
    report['path_csv'] = 'link-path.csv'
    return report, (tris, layers, obstacles, set(hits)), dead_ends(), path.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lidar', nargs='+', help='DMR 5G sheet zips (PRAH72.zip PRAH73.zip)')
    ap.add_argument('--scratch', help='historical overlapping study ribbon only')
    ap.add_argument('--before', help='write the unpaved control with all current obstacles')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    report, scratch, ends, path = build(args)
    text = json.dumps(report, ensure_ascii=False, indent=1) + '\n'
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(ends[0]), lineterminator='\n')
    w.writeheader(); w.writerows(ends)
    if args.before:
        write_control(args.before, scratch[1], scratch[2])
        print(f'Control {args.before} retains {len(scratch[2])} obstacles')
    if args.check:
        ok = (HERE / 'link.json').read_text(encoding='utf-8') == text and \
             (HERE / 'dead-ends.csv').read_text(encoding='utf-8') == buf.getvalue() and \
             (HERE / 'link-path.csv').read_text(encoding='utf-8') == path
        print('link.json, dead-ends.csv and link-path.csv current' if ok else 'STALE: rerun link.py')
        return 0 if ok else 1
    (HERE / 'link.json').write_text(text, encoding='utf-8')
    (HERE / 'dead-ends.csv').write_text(buf.getvalue(), encoding='utf-8')
    (HERE / 'link-path.csv').write_text(path, encoding='utf-8')
    if args.scratch:
        write_scratch(args.scratch, *scratch)
        print(f'scratch ground {args.scratch}: +{len(scratch[0])} asphalt triangles, '
              f'{len(scratch[3])} obstacles dropped')
    print(json.dumps({k: report[k] for k in ('length_m', 'unpaved_in_shipped_ground_m', 'min_centreline_radius_m',
                                             'profiles', 'obstacles_within_clearance', 'closest_obstacle_to_edge_m',
                                             'building_outlines_crossed')}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
