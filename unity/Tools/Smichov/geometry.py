"""Shared terrain interpolation and Unity mesh export. All coordinates in metres."""
import csv
import gzip
import json
from functools import lru_cache
from pathlib import Path
import struct

import numpy as np
import shapely as sh
from road_grade import adjustment
from DriveLinks.terrain import reshape as grade_connector
from konvarce_grade import shape_spur

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
RES = HERE.parents[1] / 'Assets/PragueDrive/Resources/Smichov'
X0, Z0, STEP = -560, -2280, 2
# Reach of the level building pads beyond each footprint, in metres. The
# radar hill used 19 m; bare lidar ground keeps its own banks beyond 6 m.
PAD = 6
# Footprints with more lidar relief than this at their outline are cut into
# a bank. bench_sites() levels them to the street side (see ELEVATION.md).
BENCH_RELIEF = 12


def table(name='route-elevated.csv'):
    with (DATA / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def samples():
    with (RES / 'Route.csv').open(encoding='utf-8-sig', newline='') as f:
        return np.array([[float(r[key]) for key in ('s','x','y','z')] for r in csv.DictReader(f)])


def _blend(a, b, t):
    return a + (b - a) * t


def _bilinear(grid, x, z):
    i = np.clip(np.asarray(x), 0, grid.shape[1] - 1.00001)
    j = np.clip(np.asarray(z), 0, grid.shape[0] - 1.00001)
    u, v = i.astype(np.int32), j.astype(np.int32)
    return _blend(_blend(grid[v,u], grid[v,u+1], i-u),
                  _blend(grid[v+1,u], grid[v+1,u+1], i-u), j-v)


def _blur(array, radius):
    w = np.exp(-.5 * (np.arange(-3 * radius, 3 * radius + 1)/radius)**2)
    w /= w.sum()
    def one(a):
        return np.convolve(np.pad(a, len(w)//2, mode='edge'), w, mode='valid')
    return np.apply_along_axis(one, 0, np.apply_along_axis(one, 1, array))


def _arc(path):
    """Plan length along the Route.csv polyline at each sample."""
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(path[:, [1,3]], axis=0).T))])


@lru_cache(maxsize=1)
def lidar_grid():
    """ČÚZK DMR 5G ground on the district grid, metres above the route start."""
    with gzip.open(DATA / 'ground-dmr5g.csv.gz', 'rt', encoding='utf-8') as f:
        grid = np.loadtxt(f, delimiter=',', comments='#') / 100
    if grid.shape != (len(range(Z0, 316, STEP)), len(range(X0, 526, STEP))):
        raise ValueError('ground-dmr5g.csv.gz does not match the district grid')
    return grid


@lru_cache(maxsize=1)
def _height_grid():
    xs, zs = np.arange(X0, 526, STEP), np.arange(Z0, 316, STEP)
    path = samples()
    chain = np.linspace(0, path[-1,0], 1601)
    x, y, z = [np.interp(chain, path[:,0], path[:,i]) for i in [1,2,3]]
    # Bare-earth DMR 5G ground (data/ELEVATION.md) replaces the old radar
    # hill. The two sheets cover all of OUTER; the grid file fills the
    # few nodes west of them with the nearest point. Keep the fitted road
    # profile: a smooth offset field moves the lidar onto Route.csv along
    # the line, and the carriageway is level across within 5 m of the
    # centre, easing into the lidar cross slope by 12 m.
    lidar = lidar_grid()
    line = sh.LineString(path[:, [1,3]])
    # Continue the final grade 20 m past the turn-around so the level strip
    # does not flatten at the end of the line.
    direction = (path[-1]-path[-3])/(path[-1,0]-path[-3,0])
    tail = path[-1] + direction*20
    reach = sh.LineString(np.vstack([path[:, [1,3]], tail[[1,3]]]))
    gx, gz = np.meshgrid(xs, zs)
    nodes = sh.points(gx, gz)
    dist = sh.distance(nodes, line)
    profile = np.interp(sh.line_locate_point(reach, nodes),
                        np.append(_arc(path), _arc(path)[-1]+np.hypot(*(direction[[1,3]]*20))),
                        np.append(path[:,2], tail[2]))
    stations = np.stack([x, y, z], axis=-1)
    offset = y - _bilinear(lidar, (x-X0)/STEP, (z-Z0)/STEP)
    total, weight = np.zeros_like(lidar), np.zeros_like(lidar)
    for (cx, _, cz), dy in zip(stations, offset):
        ix = slice(*xs.searchsorted([cx-60, cx+60]))
        iz = slice(*zs.searchsorted([cz-60, cz+60]))
        u = (xs[ix]-cx)[None,:]
        v = (zs[iz]-cz)[:,None]
        w = np.exp((u*u+v*v) * (-.5/(20*20)))
        total[iz,ix] += w * dy
        weight[iz,ix] += w
    fade = np.clip(weight * (1.04/20), 0, 1)
    covered = lidar + total/np.maximum(weight, 1e-8) * fade*fade*(3-2*fade)
    level = np.clip((dist-5)/7, 0, 1)
    level = level*level*(3-2*level)
    # A second carriageway running beside the route (Radlická's split
    # lanes) is built level across like the route, whatever the bank
    # beside it does. Hold it on the route profile and let the verge take
    # the difference from 2 m to 5 m beyond the paving edge. Side streets meeting at an angle keep
    # their own grading.
    level = level*(1 - _parallel_carriageways(gx, gz, line))
    base = _blend(profile, covered, level)
    open_ground = level
    # Level the pedestrian plaza and metro concourse with the starting road.
    # This is an urban grading estimate, not the height of the office rooftops.
    reach = np.hypot(np.maximum(0, abs(xs[None,:]-10)-48),
                     np.maximum(0, abs(zs[:,None]+95)-98))
    taper = np.clip(reach/100, 0, 1)
    plaza = np.maximum(-zs[:,None] * .003, 0)
    # Carry the road's westward rise through the tram stop. Preserve
    # Zlatý Anděl's original 0.3% apron under the static landmark.
    west = np.interp(-xs, -path[:10,1], path[:10,2])[None,:]
    setback = 12 + np.clip(-xs[None,:]*.12, 0, 4)
    along = np.maximum((-xs[None,:]-40)/40, 0)
    across = np.maximum(zs[:,None]/setback+1, 0)
    blend = np.minimum(np.hypot(along, across), 1)
    west = west*blend*blend*(3-2*blend)
    weight = np.clip((zs[:,None]+95)/72, 0, 1)
    base = _blend(plaza+west*weight*weight*(3-2*weight),base,taper*taper*(3-2*taper))
    # Level building pads on the hillside: the art has one base height per
    # building, so ease the bare ground towards it around each footprint.
    # Retaining walls are not modelled. Limit that effect far from the lane
    # without editing the mapped footprint or the loaded height profile.
    weighted, influence = np.zeros_like(base), np.zeros_like(base)
    benched = {key for key, *_ in bench_sites()}
    for site in json.loads((DATA / 'buildings.json').read_text(encoding='utf-8')):
        if site['id'] in benched: continue
        pts = np.reshape(site['outline'], (-1, 2))
        ground = _bilinear(base, (pts[:,0]-X0)/STEP, (pts[:,1]-Z0)/STEP)
        if np.ptp(ground) < 1.8: continue
        footprint = sh.Polygon(pts)
        x0,z0,x1,z1 = footprint.bounds
        ix = slice(*xs.searchsorted([x0-PAD,x1+PAD]))
        iz = slice(*zs.searchsorted([z0-PAD,z1+PAD]))
        points = sh.points(*np.meshgrid(xs[ix],zs[iz]))
        dist = sh.distance(points,footprint)
        factor = np.clip(1-dist/PAD, 0, 1)
        w = (factor*factor*(3-2*factor))**2
        w *= np.clip((sh.distance(points, line)-7.5)/9, 0,1)
        # Very long blocks can span a grade and are stepped in the art.
        level = .65*np.median(ground)+.35*np.mean(ground)
        weighted[iz,ix] += w * level
        influence[iz,ix] += w
    base = _blend(base,weighted/np.maximum(influence,1e-8),.88*np.minimum(influence,1))
    base = _blur(base, 1)
    # Side streets are built near-flat across their carriageway: the
    # centre follows the ground smoothed along the street, the crossfall is
    # capped, and the verge takes up the difference to the bank. The
    # route's own level band and blend stay as they are.
    base = _blend(base, _side_street_surface(gx, gz, base), open_ground)
    # Bench cuts: level the outline and 1 m around it to the bare ground on
    # the street side, easing back to the bank by 3 m. The retaining face on
    # the uphill edge is an estimated appearance, not a measurement.
    cut, level = _bench_grid()
    return _blend(base, level, cut)


# Side-street carriageway caps. CROSSFALL_CAP is the crossfall grading.py
# already aims for on side roads (its roll goal, 1.9 %). SMOOTH_M smooths the
# centre line along the street so a car's wheels stay within the 18 mm twist
# Checks/Traffic allows.
CROSSFALL_CAP, SMOOTH_M, STREET_HOLD_M, STREET_EASE_M = .019, 8., 2., 3.


def _side_street_surface(gx, gz, ground):
    """Carriageways of mapped major and minor roads (not bridges or tunnels,
    whose bare-earth lidar runs underneath) on a smoothed centre line with a
    capped crossfall, held STREET_HOLD_M past the edge and easing back to
    `ground` over STREET_EASE_M. Where streets meet, their surfaces are
    averaged by weight so the junction has no seam."""
    from scipy.ndimage import gaussian_filter1d
    from scipy.spatial import cKDTree
    width = _surfaces().width
    xs, zs = gx[0], gz[:, 0]
    total, weight, cover = np.zeros(ground.shape), np.zeros(ground.shape), np.zeros(ground.shape)

    def sample(q):
        return _bilinear(ground, (q[:, 0]-X0)/STEP, (q[:, 1]-Z0)/STEP)
    for f in json.loads((DATA / 'roads.json').read_text(encoding='utf-8'))['features']:
        if f['kind'] not in ('major_road', 'minor_road') or f['tunnel'] or f['bridge']:
            continue
        line = sh.LineString(f['xz'])
        if line.length < 2:
            continue
        s = np.linspace(0, line.length, max(2, int(np.ceil(line.length)) + 1))
        p = sh.get_coordinates(sh.line_interpolate_point(line, s))
        t = np.gradient(p, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-9)
        n = np.column_stack((t[:, 1], -t[:, 0]))
        half = width(f)
        sigma = SMOOTH_M / (s[1] - s[0])
        centre = gaussian_filter1d(sample(p), sigma, mode='nearest')
        across = (sample(p + n*half) - sample(p - n*half)) / (2*half)
        across = np.clip(gaussian_filter1d(across, sigma, mode='nearest'), -CROSSFALL_CAP, CROSSFALL_CAP)
        reach = half + STREET_HOLD_M + STREET_EASE_M + 1.5
        x0, z0 = p.min(axis=0) - reach
        x1, z1 = p.max(axis=0) + reach
        ix = slice(*xs.searchsorted([x0, x1]))
        iz = slice(*zs.searchsorted([z0, z1]))
        nodes = np.column_stack((gx[iz, ix].ravel(), gz[iz, ix].ravel()))
        if not len(nodes):
            continue
        dist, j = cKDTree(p).query(nodes, distance_upper_bound=reach)
        near = np.isfinite(dist)
        if not near.any():
            continue
        jj = j[near]
        off = np.einsum('ij,ij->i', nodes[near] - p[jj], n[jj])
        edge = np.maximum(np.abs(off), dist[near]) - half
        w = np.clip(1 - (edge - STREET_HOLD_M)/STREET_EASE_M, 0, 1)
        w = w*w*(3-2*w)
        flat = np.flatnonzero(near)
        tw, ww, cw = (np.zeros(len(nodes)) for _ in range(3))
        tw[flat] = w*(centre[jj] + across[jj]*off)
        ww[flat] = w
        cw[flat] = w
        shape = gx[iz, ix].shape
        total[iz, ix] += tw.reshape(shape)
        weight[iz, ix] += ww.reshape(shape)
        cover[iz, ix] = np.maximum(cover[iz, ix], cw.reshape(shape))
    target = total/np.maximum(weight, 1e-9)
    return np.where(cover > 0, ground + (target - ground)*cover, ground)


def _parallel_carriageways(gx, gz, line, near=16., angle=25., hold=2., ease=3.):
    """1 on mapped major-road carriageways (not bridges or tunnels) within
    `near` m of the route that run within
    `angle` degrees of it, held for one grid step (`hold`) past their edge so
    the 2 m grid and its blur keep a bank drop off the paving, then easing
    to 0 over `ease` m."""
    width = _surfaces().width
    cos = np.cos(np.radians(angle))
    parts = []
    for f in json.loads((DATA / 'roads.json').read_text(encoding='utf-8'))['features']:
        if f['kind'] != 'major_road' or f['tunnel'] or f['bridge']:
            continue
        pts = np.asarray(f['xz'], float)
        for a, b in zip(pts[:-1], pts[1:]):
            seg = sh.LineString([a, b])
            if seg.length < .5 or seg.distance(line) > near:
                continue
            mid = (a + b) / 2
            s = line.project(sh.Point(mid))
            t = np.subtract(line.interpolate(s + 1).coords[0], line.interpolate(s - 1).coords[0])
            if abs(np.dot((b - a) / seg.length, t / np.linalg.norm(t))) < cos:
                continue
            parts.append(seg.buffer(width(f), cap_style='flat'))
    if not parts:
        return np.zeros(gx.shape)
    area = sh.intersection(sh.union_all(parts), line.buffer(near))
    w = np.clip(1 - (sh.distance(sh.points(gx, gz), area) - hold)/ease, 0, 1)
    return w*w*(3-2*w)


@lru_cache(maxsize=1)
def _bench_grid():
    """Weight (1 within 1 m of a bench footprint, 0 beyond 3 m) and level."""
    xs, zs = np.arange(X0, 526, STEP), np.arange(Z0, 316, STEP)
    gx, gz = np.meshgrid(xs, zs)
    weight, level = np.zeros(gx.shape), np.zeros(gx.shape)
    for _, footprint, height in bench_sites() + level_aprons():
        x0,z0,x1,z1 = footprint.bounds
        ix = slice(*xs.searchsorted([x0-4,x1+4]))
        iz = slice(*zs.searchsorted([z0-4,z1+4]))
        dist = sh.distance(sh.points(gx[iz,ix], gz[iz,ix]), footprint)
        cut = np.clip((3-dist)/2, 0, 1)
        cut = cut*cut*(3-2*cut)
        take = cut > weight[iz,ix]
        weight[iz,ix] = np.where(take, cut, weight[iz,ix])
        level[iz,ix] = np.where(take, height, level[iz,ix])
    for zone in kept_zones():
        ox, oz = zone['origin']
        rows, cols = zone['shape']
        ix = slice(*xs.searchsorted([ox, ox + (cols-1)*STEP + .5]))
        iz = slice(*zs.searchsorted([oz, oz + (rows-1)*STEP + .5]))
        keep, height = kept_weight(zone, gx[iz,ix], gz[iz,ix]), np.asarray(zone['height_cm'])/100
        take = keep > weight[iz,ix]
        weight[iz,ix] = np.where(take, keep, weight[iz,ix])
        level[iz,ix] = np.where(take, height, level[iz,ix])
    return weight, level


@lru_cache(maxsize=1)
def kept_zones():
    """Stopgap zones that keep the earlier game ground (data/kept-ground.json)."""
    zones = tuple(json.loads((DATA / 'kept-ground.json').read_text(encoding='utf-8'))['zones'])
    for zone in zones:
        x0, z0, x1, z1 = zone['bounds']
        if any((v - o - zone['blend_m']) % STEP for v, o in ((x0, X0), (z0, Z0), (x1, X0), (z1, Z0))):
            raise ValueError(f'Kept zone {zone["name"]} must sit on the {STEP} m grid')
    return zones


def kept_weight(zone, x, z):
    """1 inside the zone, easing to 0 over blend_m outside it. Within
    street_clear_m of a carriageway centre line (street and pavement) it is 0,
    easing back over street_blend_m, so streets stay on the lidar grade."""
    x0, z0, x1, z1 = zone['bounds']
    out = np.hypot(np.maximum(0, np.maximum(x0-x, x-x1)), np.maximum(0, np.maximum(z0-z, z-z1)))
    w = np.clip(1 - out/zone['blend_m'], 0, 1)
    roads = [sh.LineString(r['xz']) for r in json.loads((DATA / 'roads.json').read_text(encoding='utf-8'))['features']
             if r['kind'] in ('major_road', 'minor_road') and not (r['tunnel'] or r['bridge'])]
    street = sh.distance(sh.points(x, z), sh.union_all(roads))
    s = np.clip((street - zone['street_clear_m'])/zone['street_blend_m'], 0, 1)
    w, s = w*w*(3-2*w), s*s*(3-2*s)
    return w*s


def _surfaces():
    """surfaces.py beside this file, also when a caller has taken this
    folder off sys.path again after importing geometry."""
    import importlib
    import sys
    if 'surfaces' not in sys.modules and str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
        try:
            return importlib.import_module('surfaces')
        finally:
            sys.path.remove(str(HERE))
    return importlib.import_module('surfaces')


@lru_cache(maxsize=1)
def level_aprons():
    """(name, polygon, level) for estimated paved aprons that carry fixtures
    needing a level base. Level is the median DMR 5G ground inside."""
    radlicka_apron = _surfaces().radlicka_apron
    lidar = lidar_grid()
    result = []
    for name, shape in (('Radlická service apron', radlicka_apron()),):
        x0, z0, x1, z1 = shape.bounds
        gx, gz = np.meshgrid(np.arange(x0, x1, .5), np.arange(z0, z1, .5))
        inside = sh.contains_xy(shape, gx, gz)
        level = float(np.median(_bilinear(lidar, (gx[inside]-X0)/STEP, (gz[inside]-Z0)/STEP)))
        result.append((name, shape, level))
    # Built floors on a falling plot: the drivable Pod Děvínem garage
    # (HillGarage, house 35184422304286) and its apron stand level with the
    # route road at the door, as on the earlier ground, so the apron stays
    # flat. The fill under the downhill edge is an estimated appearance.
    route = samples()
    path = sh.LineString(route[:, [1, 3]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(route[:, [1, 3]], axis=0).T))]
    for name, key in (('Pod Děvínem hill garage floor', '35184422304286'),):
        record = next(r for r in json.loads((DATA / 'buildings.json').read_text(encoding='utf-8')) if r['id'] == key)
        shape = sh.Polygon(np.reshape(record['outline'], (-1, 2)))
        pts = sh.get_coordinates(sh.segmentize(shape.exterior, 1.))
        door = pts[int(np.argmin(sh.distance(sh.points(pts), path)))]
        at = path.project(sh.Point(door))
        road = np.asarray(path.interpolate(at).coords[0])
        level = float(np.interp(at, s, route[:, 2]))
        result.append((name, shape.union(sh.LineString([door, road]).buffer(1.6)), level))
    return tuple(result)


@lru_cache(maxsize=1)
def bench_sites():
    """(id, footprint, level) for buildings cut into a bank.

    A footprint qualifies when the DMR 5G ground along its outline (every
    2.5 m) spans more than BENCH_RELIEF metres, or more than 6 m within 4 m
    of another cut. The level is the lidar ground at the outline point
    nearest a mapped carriageway.
    """
    lidar = lidar_grid()
    roads = [sh.LineString(r['xz']) for r in json.loads((DATA / 'roads.json').read_text(encoding='utf-8'))['features']
             if r['kind'] in ('major_road', 'minor_road') and not (r['tunnel'] or r['bridge'])]
    street = sh.union_all(roads)
    rows = []
    for site in json.loads((DATA / 'buildings.json').read_text(encoding='utf-8')):
        footprint = sh.Polygon(np.reshape(site['outline'], (-1, 2)))
        pts = sh.get_coordinates(sh.segmentize(footprint.exterior, 2.5))
        ground = _bilinear(lidar, (pts[:,0]-X0)/STEP, (pts[:,1]-Z0)/STEP)
        near = np.argmin(sh.distance(sh.points(pts), street))
        rows.append((site['id'], footprint, float(ground[near]), np.ptp(ground)))
    # Neighbours on the same bank (over 6 m relief, within 4 m of a cut)
    # join it, so one cut cannot leave the next footprint on a cliff edge.
    chosen = {i for i, row in enumerate(rows) if row[3] > BENCH_RELIEF}
    grown = True
    while grown:
        grown = False
        for i, row in enumerate(rows):
            if i not in chosen and row[3] > 6 and any(row[1].distance(rows[j][1]) < 4 for j in chosen):
                chosen.add(i)
                grown = True
    sites = tuple(rows[i][:3] for i in sorted(chosen))
    # Each cut leaves an estimated retaining face over 6 m. Keep them named
    # and reviewed in data/bench-cuts.csv (heights in metres above the start).
    with (DATA / 'bench-cuts.csv').open(encoding='utf-8', newline='') as f:
        listed = {r['id']: float(r['level_m']) for r in csv.DictReader(f)}
    if set(listed) != {key for key, *_ in sites} or any(abs(listed[k] - h) > .005 for k, _, h in sites):
        raise ValueError('Bench cuts differ from data/bench-cuts.csv. Review and update the list.')
    return sites


def ungraded(x, z):
    """DMR 5G ground, fitted route and building pads before side-road shaping."""
    return _bilinear(_height_grid(), (np.asarray(x) - X0)/STEP, (np.asarray(z) - Z0)/STEP)


def district_elevation(x, z):
    """Original grade underneath the Franty Kocourka extension."""
    # Side-street grading stays off the bench cuts.
    keep = 1 - _bilinear(_bench_grid()[0], (np.asarray(x) - X0)/STEP, (np.asarray(z) - Z0)/STEP)
    val = ungraded(x, z) + adjustment(x, z)*keep
    return shape_spur(x, z, val)


def elevation(x, z):
    """Metres above the starting terrain. Add 0.14 m for a raised footway."""
    val = grade_connector(x, z, district_elevation(x, z))
    return val if val.ndim else float(val)


def write_pack(filename, meshes):
    """Little-endian PD01. See Tools/shared/pack.mjs for the JS exporter."""
    header, chunks, count = [], [], 0
    for m in meshes:
        name = m['name']
        points = np.asarray(m['positions'],dtype='<f4').reshape(-1,3)
        normal = np.asarray(m['normals'],dtype='<f4').reshape(-1,3)
        index = np.asarray(m['indices']).reshape(-1)
        uv, color = m.get('uvs'), m.get('colors')
        if len(points)<3 or len(index)<3 or len(index)%3 or len(normal)!=len(points):
            raise ValueError(f'Bad mesh dimensions in {name}')
        if not (np.isfinite(points).all() and np.isfinite(normal).all() and
                np.issubdtype(index.dtype, np.integer) and index.min() >= 0 and index.max()<len(points)):
            raise ValueError(f'Non-finite or out-of-range data in {name}')
        count += len(index)//3
        mode = m.get('mode', 'solid')
        if mode not in ('solid','cutout','glass','unlit'):
            raise ValueError(f'Unknown mode {mode}')
        header.append(dict(name=name,part=m.get('part','static'),texture=m.get('texture',''),
            mode=mode,doubleSided=bool(m.get('doubleSided',False)),
            smoothness=float(m.get('smoothness',.24)), metallic=float(m.get('metallic',0)),
            nv=len(points),ni=len(index),hasUV=uv is not None,hasColor=color is not None))
        chunks += [points.tobytes(), normal.tobytes()]
        if uv is not None:
            v = np.asarray(uv, dtype='<f4').reshape(len(points), 2)
            if not np.isfinite(v).all():
                raise ValueError(f'Invalid UVs in {name}')
            chunks.append(v.tobytes())
        if color is not None:
            c = np.asarray(color).reshape(len(points), 4)
            if not (np.isfinite(c).all() and c.min()>=0 and c.max()<=255):
                raise ValueError(f'Invalid colors in {name}')
            chunks.append(c.astype('u1').tobytes())
        chunks.append(index.astype('<u4').tobytes())
    if not header:
        raise ValueError('Refusing to write an empty pack')
    desc = json.dumps({'batches':header},ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    file = Path(filename)
    file.parent.mkdir(parents=True,exist_ok=True)
    with file.open('wb') as out, gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0,compresslevel=7) as stream:
        stream.write(struct.pack('<4sI',b'PD01',len(desc)))
        stream.write(desc)
        for chunk in chunks:
            stream.write(chunk)
    print(f'{file.name}: {len(header)} batches, {count:,} triangles, {file.stat().st_size:,} bytes')


if __name__ == '__main__':
    a = samples()
    print('Route height error (m):',np.percentile(np.abs(elevation(a[:,1],a[:,3])-a[:,2]),[50,90,100]))
    print('At Anděl',elevation(0,0),'at metro',elevation(5.35,-85.75),'at K Závěrce',elevation(*a[-1,[1,3]]))
