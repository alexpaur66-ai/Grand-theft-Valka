"""Measure the legal Na Bělidle returns from routes.json and prototype the best one.

  python3 -B study.py --lidar /path/PRAH72.zip   # refresh profile.csv (needs laspy, lazrs, pyproj, scipy)
  python3 -B study.py                            # writes study.json, marks.csv, prototype.geojson
  python3 -B study.py --check                    # rebuilds in memory and compares

Alignment: OSM snapshot (ODbL). Heights: ČÚZK DMR 5G sheet PRAH72.
Widths, footway shoulders and fillets reuse the shipped surfaces.py rule
and are game estimates, not survey values.
"""
import argparse
import csv
import io
import json
import math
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
sys.path[:0] = [str(HERE)]
import route  # noqa: E402

STEP = .005          # plan grid, as surfaces.py
SHOULDER = 1.38      # raised footway incl. kerb, as surfaces.py
WALL_GAP = .258      # footway stops this far from a mapped wall, as DriveLinks
CLOSE = 4.0          # junction corner fill radius (design, as AndelLoop)
STONE = {'sett', 'paving_stones', 'cobblestone', 'unhewn_cobblestone'}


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


def way(wid):
    return next(w for w in route.snapshot()['ways'] if w['id'] == wid)


@lru_cache(maxsize=1)
def routes():
    return json.loads((HERE / 'routes.json').read_text(encoding='utf-8'))


def leg_line(leg, first, join=None):
    """Centreline of one leg in travel order, trimmed at the cut and the join point."""
    refs = way(leg['way'])['nodes']
    i, j = refs.index(leg['from_node']), refs.index(leg['to_node'])
    seq = refs[i:j + 1] if i <= j else refs[j:i + 1][::-1]
    pts = [route.pos(r) for r in seq]
    line = LineString(pts)
    if first:
        s0 = line.project(Point(route.START_CUT))
        line = sh.ops.substring(line, s0, line.length)
    if join is not None:
        s1 = line.project(Point(join))
        line = sh.ops.substring(line, 0, s1)
    return line


def new_legs(r):
    out = []
    for k, leg in enumerate(r['legs']):
        last = k == len(r['legs']) - 1
        line = leg_line(leg, k == 0, r['join_xz'] if last else None)
        out.append((leg, line))
    return out


@lru_cache(maxsize=1)
def shipped_buildings():
    rows = json.loads((SMICHOV / 'data/buildings.json').read_text(encoding='utf-8'))
    out = []
    for b in rows:
        p = Polygon(np.reshape(b['outline'], (-1, 2)), [np.reshape(h, (-1, 2)) for h in b['holes']])
        if not p.is_valid:
            p = p.buffer(0)
        out.append((b['id'], p))
    return out


@lru_cache(maxsize=1)
def shipped_roads():
    roads = json.loads((SMICHOV / 'data/roads.json').read_text(encoding='utf-8'))['features']
    return [f for f in roads if not f['tunnel'] and f['kind'] in ('major_road', 'minor_road')]


def paving(r):
    """(road, sidewalk, stone) polygons for the new stretch of one route."""
    pieces, stone = [], []
    for leg, line in new_legs(r):
        tags = way(leg['way'])['tags']
        poly = line.buffer(width(tags), cap_style='flat')
        pieces.append(poly)
        if tags.get('surface') in STONE:
            stone.append(poly)
    road = sh.union_all(pieces)
    road = road.buffer(CLOSE).buffer(-CLOSE).union(road)   # fill inside corners at junctions
    road = sh.set_precision(road, STEP)
    walls = sh.union_all([p for _, p in shipped_buildings()]).buffer(WALL_GAP)
    side = sh.set_precision(road.buffer(SHOULDER, quad_segs=4).difference(road).difference(walls), STEP)
    stone = sh.set_precision(sh.union_all(stone).intersection(road), STEP) if stone else Polygon()
    return road, side, stone


def junctions(r):
    """OSM nodes on the new stretch where another highway way meets, excluding the join itself."""
    deg = {}
    for w in route.snapshot()['ways']:
        for n in set(w['nodes']):
            deg.setdefault(n, set()).add(w['id'])
    nodes = []
    for k, leg in enumerate(r['legs']):
        refs = way(leg['way'])['nodes']
        i, j = refs.index(leg['from_node']), refs.index(leg['to_node'])
        seq = refs[i:j + 1] if i <= j else refs[j:i + 1][::-1]
        nodes += seq[1:] if k else seq[1:]
    out, seen = [], set()
    for n in nodes:
        if n in seen or len(deg.get(n, ())) < 2:
            continue
        seen.add(n)
        p = route.pos(n)
        names = sorted({way(w)['tags'].get('name', way(w)['tags']['highway']) for w in deg[n]})
        out.append({'osm_node': n, 'xz': list(p), 'ways': sorted(deg[n]), 'names': names,
                    'on_shipped_network': route.network().distance(Point(p)) <= route.PLAYABLE_TOL})
    return out


def samples(r):
    """For each leg, the nearest shipped street of the same OSM class: a look to copy."""
    out = []
    for leg, line in new_legs(r):
        hw = way(leg['way'])['tags'].get('highway')
        cand = [f for f in shipped_roads() if f['detail'] == hw]
        mid = line.interpolate(.5, normalized=True)
        best = min(cand, key=lambda f: LineString(f['xz']).distance(mid)) if cand else None
        out.append({'way': leg['way'], 'name': leg['name'], 'highway': hw,
                    'surface': way(leg['way'])['tags'].get('surface', ''),
                    'sample_feature': best and str(best['id']), 'sample_name': best and best['name'],
                    'sample_distance_m': best and round(LineString(best['xz']).distance(mid), 1)})
    return out


# ---- lidar -------------------------------------------------------------------

def lidar_heights(zips, pts):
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


def stations(line, step=2.0):
    n = max(2, int(math.ceil(line.length / step)) + 1)
    s = np.linspace(0, line.length, n)
    return s, sh.get_coordinates(sh.line_interpolate_point(line, s))


def route_line(r):
    pts = []
    for _, line in new_legs(r):
        c = sh.get_coordinates(line).tolist()
        pts += c if not pts else c[1:]
    return LineString(pts)


def write_profile(zips):
    rows = []
    for r in routes()['legal']:
        s, p = stations(route_line(r))
        h, n = lidar_heights(zips, p)
        rows += [(r['rank'], a, x, z, b) for a, (x, z), b in zip(s, p, h)]
    with (HERE / 'profile.csv').open('w', encoding='utf-8', newline='') as f:
        f.write('# DMR 5G ground (ČÚZK), Bpv metres, TIN of ground points within 30 m, from '
                f'{" + ".join(Path(z).name for z in zips)}; EPSG:5514 via HillHeights to_czech\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['route', 's', 'x', 'z', 'lidar_m'])
        for a, b, x, z, c in rows:
            w.writerow([a, f'{b:.2f}', f'{x:.2f}', f'{z:.2f}', f'{c:.3f}'])


def read_profile():
    out = {}
    with (HERE / 'profile.csv').open(encoding='utf-8') as f:
        for row in csv.DictReader(line for line in f if not line.startswith('#')):
            out.setdefault(int(row['route']), []).append((float(row['s']), float(row['lidar_m'])))
    return {k: np.array(v) for k, v in out.items()}


def grade_stats(prof, smooth=15.0):
    s, h = prof[:, 0], prof[:, 1]
    k = max(1, int(round(smooth / (s[1] - s[0]))))
    hs = np.convolve(np.pad(h, k, mode='edge'), np.ones(2 * k + 1) / (2 * k + 1), mode='same')[k:-k]
    g = np.diff(hs) / np.diff(s)
    return {'start_m': round(float(h[0]), 2), 'end_m': round(float(h[-1]), 2),
            'min_m': round(float(h.min()), 2), 'max_m': round(float(h.max()), 2),
            'max_grade_pct': round(float(np.abs(g).max()) * 100, 2), 'smoothing_m': smooth}


# ---- study -------------------------------------------------------------------

def joins(r, road):
    """Check the new paving meets the shipped street at both ends."""
    line = route_line(r)
    out = []
    for name, p, q in (('start', line.coords[0], line.coords[1]), ('end', line.coords[-1], line.coords[-2])):
        pt = Point(p)
        near = min(shipped_roads(), key=lambda f: LineString(f['xz']).distance(pt))
        sl = LineString(near['xz'])
        a = np.array(p) - np.array(q)
        s = sl.project(pt)
        t0, t1 = sl.interpolate(max(0, s - 1)), sl.interpolate(min(sl.length, s + 1))
        b = np.array(t1.coords[0]) - np.array(t0.coords[0])
        ang = math.degrees(math.acos(abs(float(a @ b)) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)))
        out.append({'end': name, 'xz': [round(p[0], 2), round(p[1], 2)], 'shipped_feature': str(near['id']),
                    'shipped_name': near['name'], 'gap_m': round(sl.distance(pt), 3),
                    'axis_angle_deg': round(ang, 1),
                    'shipped_overlap_m2': round(sl.buffer(2.0).intersection(road).area, 1)})
    return out


def corridor_share(road):
    """Fraction of the new road inside the 150 m route corridor the district is built for."""
    with (SMICHOV / 'data/route.csv').open(encoding='utf-8') as f:
        line = LineString([(float(r['x']), float(r['z'])) for r in csv.DictReader(f)])
    return round(road.intersection(line.buffer(150)).area / road.area, 3)


def houses(road, side):
    """Shipped buildings (data/buildings.json) the new paving touches or passes within 1 m."""
    hit = []
    for bid, p in shipped_buildings():
        a, b = p.intersection(road).area, p.intersection(side).area
        d = p.distance(road)
        if a > .01 or d < 1.0:
            hit.append({'id': bid, 'road_overlap_m2': round(a, 2), 'gap_to_road_m': round(d, 3)})
    return hit


def marks():
    """Where the new paving needs one-way and busway marking, from the OSM tags."""
    rows = []
    best = routes()['legal'][0]
    for leg in best['legs']:
        t = way(leg['way'])['tags']
        if t.get('oneway') in route.YES:
            p = route.START_CUT if leg is best['legs'][0] else route.pos(leg['from_node'])
            rows.append(('one_way_entry', leg['way'], leg['name'], p[0], p[1],
                         'one-way sign facing traffic at the entry; no-entry sign at the far end'))
    # The two Lidická ways at the north end of Staropramenná (node 4696980789).
    p = route.pos(4696980789)
    for wid in (992638337, 992638336):
        t = way(wid)['tags']
        kind = 'busway_no_cars' if t.get('highway') == 'busway' else 'destination_only'
        rows.append((kind, wid, t.get('name', ''), p[0], p[1],
                     f"highway={t.get('highway')} access={t.get('access', '')}; "
                     'mark where Staropramenná meets Lidická'))
    return rows


def build():
    res = {'source_routes': 'routes.json', 'licence': routes()['licence'],
           'lidar': 'ČÚZK DMR 5G, sheet PRAH72 (profile.csv)', 'routes': []}
    prof = read_profile()
    for r in routes()['legal']:
        road, side, stone = paving(r)
        res['routes'].append({
            'rank': r['rank'], 'length_new_m': round(route_line(r).length, 2),
            'graph_length_new_m': r['length_new_m'], 'join_xz': r['join_xz'],
            'legs': [{'way': l['way'], 'name': l['name'], 'length_m': round(line.length, 2)}
                     for l, line in new_legs(r)],
            'profile': grade_stats(prof[r['rank']]),
            'road_m2': round(road.area, 1), 'footway_m2': round(side.area, 1), 'stone_m2': round(stone.area, 1),
            'new_junctions': junctions(r), 'joins': joins(r, road), 'houses': houses(road, side),
            'shipped_buildings_within_15m': sum(p.distance(road) < 15 for _, p in shipped_buildings()),
            'share_within_150m_corridor': corridor_share(road),
            'street_samples': samples(r)})
    return res


def geojson():
    best = routes()['legal'][0]
    road, side, stone = paving(best)
    feats = []
    for kind, geom in (('road', road), ('footway', side), ('stone', stone), ('centreline', route_line(best))):
        feats.append({'type': 'Feature', 'properties': {'kind': kind},
                      'geometry': json.loads(sh.to_geojson(sh.set_precision(geom, .01)))})
    return {'type': 'FeatureCollection', 'name': 'AndelReturn prototype, game metres [east, north]',
            'licence': routes()['licence'], 'features': feats}


OUTER = (-432, -2160, 336, 192)   # surfaces.OUTER (a test checks); the street bake tiles stop here
TILE = 192                         # street.tiles() and kerb group pitch
SEAM = .05                         # also select tiles that only share a border with the new paving


@lru_cache(maxsize=1)
def new_paving():
    """(road, sidewalk, stone) of the best return, clipped to the baked district envelope."""
    road, side, stone = paving(routes()['legal'][0])
    env = sh.set_precision(sh.box(*OUTER), STEP)
    return tuple(sh.intersection(g, env, grid_size=STEP) for g in (road, side, stone))


@lru_cache(maxsize=1)
def footprint():
    road, side, _ = new_paving()
    shape = sh.union(road, side, grid_size=STEP).buffer(SEAM)
    sh.prepare(shape)
    return shape


def active(tile):
    """street.py: True where the street tile must be cut from the extended layers.

    Every tile whose box touches the new road or footway, including tiles that
    only share a seam with it, uses the extended partition; all others keep the
    original district() triangulation byte for byte.
    """
    return bool(sh.intersects(footprint(), sh.box(*tile[:4])))


def kerb_groups():
    """street.kerbs() group ids (floor(x/192)*100 + floor(z/192)) whose kerbs follow the extended road."""
    x0, z0, x1, z1 = footprint().bounds
    out = set()
    for gx in range(math.floor(x0 / TILE), math.floor(x1 / TILE) + 1):
        for gz in range(math.floor(z0 / TILE), math.floor(z1 / TILE) + 1):
            if sh.intersects(footprint(), sh.box(gx * TILE, gz * TILE, (gx + 1) * TILE, (gz + 1) * TILE)):
                out.add(gx * 100 + gz)
    return frozenset(out)


_BASE = {}


def base_layers(layers):
    """The layers extend() was given, for the layers it returned; otherwise `layers` itself.

    street.py cuts DriveLinks corridor tiles, the -108/-107 kerbs and the
    markings from these, so their triangles and batch content stay as shipped.
    """
    entry = _BASE.get(id(layers))
    return entry[1] if entry and entry[0] is layers else layers


def tile_layers(tile, layers, original, corridor_tile):
    """street.py: which layer set cuts this tile (return tiles, corridor tiles, the rest)."""
    if active(tile):
        return layers
    return base_layers(layers) if corridor_tile else original


def kerb_drawn(group, connector):
    """street.kerbs() group filter: original pass, DriveLinks connector pass, or the return's own pass."""
    if isinstance(connector, frozenset):
        return group in connector
    if connector:
        return group in (-108, -107)
    return group not in (-108, -107) and group not in kerb_groups()


def extend(base):
    """Add the best legal return to the district layers (same keys as surfaces.make_layers).

    One material per point: the new setts are cut out of the old asphalt as
    well as out of the new carriageway, so the rounded Na Bělidle end cap is
    stone only where the stone extension covers it.
    """
    road, sidewalk, stone = new_paving()
    new_road = sh.union(base['road'], road, grid_size=STEP)
    hard = sh.union_all([base['road'], base['sidewalk'], sidewalk], grid_size=STEP)
    paved = sh.union(road, sidewalk, grid_size=STEP)
    setts = sh.union(base['stone'], stone, grid_size=STEP)
    asphalt = sh.union(sh.difference(base['asphalt'], stone, grid_size=STEP),
                       sh.difference(road, stone, grid_size=STEP), grid_size=STEP)
    # Snapping the two differences can leave slivers of carriageway with no
    # material along the old end cap; give them to the asphalt.
    gap = sh.difference(new_road, sh.union(asphalt, setts, grid_size=STEP), grid_size=STEP)
    asphalt = sh.union(asphalt, gap, grid_size=STEP)
    out = dict(road=new_road,
                asphalt=asphalt,
                stone=setts,
                sidewalk=sh.difference(hard, new_road, grid_size=STEP),
                grass=sh.difference(base['grass'], paved, grid_size=STEP),
                gravel=sh.difference(base['gravel'], paved, grid_size=STEP))
    _BASE[id(out)] = (out, base)
    return out


def dump(o):
    return json.dumps(o, ensure_ascii=False, indent=1) + '\n'


def marks_text():
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['kind', 'osm_way', 'name', 'x', 'z', 'note'])
    for k, wid, n, x, z, note in marks():
        w.writerow([k, wid, n, f'{x:.2f}', f'{z:.2f}', note])
    return f.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lidar', nargs='+')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.lidar:
        write_profile(a.lidar)
    files = {'study.json': dump(build()), 'marks.csv': marks_text(), 'prototype.geojson': dump(geojson())}
    if a.check:
        bad = [k for k, v in files.items() if (HERE / k).read_text(encoding='utf-8') != v]
        print('stale: ' + ', '.join(bad) if bad else 'study outputs current')
        sys.exit(1 if bad else 0)
    for k, v in files.items():
        (HERE / k).write_text(v, encoding='utf-8')
    print(files['study.json'][:4000])


if __name__ == '__main__':
    main()
