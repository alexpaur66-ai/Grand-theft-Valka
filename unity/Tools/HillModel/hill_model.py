"""Private diagnostic for the fixed 104-target Smíchov survey. No network or asset output.

Read README.md for provenance, licensing and limitations. Source credits include
datový podklad © IPR Praha via Streets of Prague and Prague Semmering, ČÚZK, 2026,
and © OpenStreetMap contributors via Protomaps, ODbL 1.0. Never treat a shell
span or an elevation difference here as an explicit Survey/facades.json value.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path

import numpy as np
from pyproj import Transformer, network
from shapely import STRtree, union_all
from shapely.affinity import translate
from shapely.geometry import Point, Polygon


# https://github.com/filipnavara/semmering-demo/tree/f1e128db5f67c71db1dc5c1314ea739bdf249f38/public
# Compressed byte count, exact decompressed byte count, SHA-256 of the .bin
EXTERNAL = {
    'world.bin': (1612643, 4674252, 'e4dccb94d9bab6c0132d6c849b66a57f5d77f8b316701d4c86252f3690f064cf'),
    'city.bin': (10129341, 33142578, 'f4993f74a9dedf4d136cad73d2455c6a28120e87438933e753e3534e63be46f9'),
    'land.bin': (6905188, 15548610, '87493588c30ebd965fa4d7cf9470393ad1408c83120bb48571db0085bb09345a'),
}
# Paths under unity/Tools. Normalize Git's automatic CRLF checkout conversion.
PROJECT = {
    'Survey/targets.csv': '544a95787fe7577f841ffe89278bb8b8b668b5f543d9a1c827d9c249df658197',
    'Survey/Evidence/building-evidence.csv': 'dd461d06e9c0c602af2275579c90494922daba71041ee42ea335a9a97a352be6',
    'Smichov/data/buildings.json': '96de8f90a9c00688ba1b34c508eae42f50bf0ca64afc6ff1b7284db05b7fa801',
    'Smichov/data/route-elevated.csv': '027f7e5df17345f97b2d5bdd89cd4efba106fa483b47d3f86e0a350d42af1d6a',
    'TerrainEvidence/route-profile-dmr5g-4m.csv': '2d7ead46c5ce938ab561680bf24b2ac323886a05660f4c006510642042a6b8c8',
}
# Model grid uses local transverse Mercator. It differs from the game's tangent plane.
network.set_network_enabled(False)
MODEL = Transformer.from_crs(4326, '+proj=tmerc +lat_0=50.05965 +lon_0=14.4656 +ellps=WGS84', always_xy=True)
LOCAL = Transformer.from_pipeline(
    '+proj=pipeline +step +proj=cart +ellps=WGS84 '
    '+step +proj=topocentric +ellps=WGS84 +lat_0=50.072006 +lon_0=14.403841 +h_0=0'
)
CZECH = Transformer.from_crs(4326, 5514, always_xy=True)
ELEVATIONS = ('base_min_m', 'roof_peak_m', 'shell_span_m', 'road_dmr_m',
              'peak_minus_road_m', 'terrain_near_wall_m', 'peak_minus_wall_terrain_m')
COLUMNS = ('target_id', 'way_id', 'zone', 'station_m', 'gap_m', 'osm_kind', 'tile_hint_m',
           'status', 'flags', 'iou', 'runner_iou', 'other_fraction', 'bad_edges',
           'peak_support', 'base_support', 'chunk_index', 'triangle_index', 'min_offset_iou', *ELEVATIONS)


def check(value, reason):
    if not value:
        raise ValueError(reason)


def project_data(root):
    data = {}
    for name, digest in PROJECT.items():
        raw = (root / 'unity/Tools' / name).read_bytes().replace(b'\r\n', b'\n')
        check(hashlib.sha256(raw).hexdigest() == digest, f'Unexpected project input {name}')
        text = raw.decode('utf-8')
        if name.endswith('.csv'):
            data[Path(name).name] = list(csv.DictReader(line for line in text.splitlines() if not line.startswith('#')))
        else:
            data[Path(name).name] = json.loads(text)
    return data


def load_gzip(path):
    size, expected, digest = EXTERNAL[path.name]
    check(path.stat().st_size == size, f'Unexpected size for {path.name}')
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest, f'SHA-256 mismatch for {path.name}')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        value = stream.read(expected + 1)
    check(len(value) == expected, f'Unexpected uncompressed length for {path.name}')
    return value


def load_index(folder):
    data = json.loads(load_gzip(folder / 'world.bin'))
    chunks = data['chunks']
    check(sum(21 * n for x, y, n in chunks) == EXTERNAL['city.bin'][1], 'Bad chunk table')
    check(data['h'] * data['w'] * 2 == EXTERNAL['land.bin'][1], 'Bad terrain layout')
    return chunks, np.array(data['base']), (data['h'], data['w'])


def transform_ring(flat, projection):
    """Invert the project tangent plane at zero local up, then project WGS84 lon,lat."""
    p = np.asarray(flat).reshape(-1, 2)
    lon, lat, _ = LOCAL.transform(*p.T, np.zeros(len(p)), direction='INVERSE')
    return np.column_stack(projection.transform(lon, lat))


def wall_point(row):
    return np.array(MODEL.transform(float(row['longitude']), float(row['latitude'])))


def mapped_outlines(data, targets):
    result = {}
    for feature in data:
        key = feature['id']
        p = Polygon(transform_ring(feature['outline'], MODEL),
                    [transform_ring(r, MODEL) for r in feature['holes']])
        check(key not in result and p.is_valid and p.area > 0, f'Invalid or duplicate outline {key}')
        result[key] = p
        if key in targets:
            check(p.boundary.distance(Point(wall_point(targets[key]))) < 0.10, f'Misaligned target wall {key}')
            x, y = transform_ring(feature['outline'], CZECH).T
            check(((x >= -745000) & (x < -742500) & (y >= -1048000) & (y < -1046000)).all(),
                  f'Target outside expected Prah_7-3 sheet {key}')
    check(targets.keys() <= result.keys(), 'Missing outline')
    return result


def triangle_groups(vertices):
    """Edge incidence in the exact integer triples. Do not weld close points."""
    owners = defaultdict(list)
    by_face = []
    for i, corners in enumerate(vertices):
        edges = tuple(combinations(sorted(tuple(p) for p in corners), 2))
        by_face.append(edges)
        for e in edges:
            owners[e].append(i)
    visited = set()
    for first in range(len(vertices)):
        if first in visited:
            continue
        pending = [first]
        visited.add(first)
        component, bad_edges = [], set()
        while pending:
            face = pending.pop()
            component.append(face)
            for e in by_face[face]:
                if len(owners[e]) != 2 or e[0] == e[1]:
                    bad_edges.add(e)
                for other in owners[e]:
                    if other not in visited:
                        pending.append(other)
                        visited.add(other)
        yield component, len(bad_edges)


@dataclass
class Shell:
    plan: Polygon
    bad_edges: int
    chunk: int
    first: int
    low: float
    high: float
    peak_support: float
    base_support: float
    clipped: bool


def decode_shell(packed, x, y, chunk, first, bad_edges):
    # Wire order is east, elevation, north. XYZ below is east, north, elevation.
    xyz = packed[:, :, [0, 2, 1]].astype(float) * 0.01 + [x, y, 180.0]
    lo, hi = xyz[:, :, 2].min(), xyz[:, :, 2].max()
    faces, top, bottom = [], [], []
    for t in xyz:
        p = Polygon(t[:, :2])
        if p.area <= 1e-8:
            continue
        faces.append(p)
        if t[:, 2].max() >= hi - 0.10:
            top.append(p)
        if t[:, 2].min() <= lo + 0.10:
            bottom.append(p)
    if not faces:
        return None
    plan = union_all(faces)
    if plan.area < 1.0:
        return None
    clipped = bool((packed == -32768).any() or (packed == 32767).any())
    return Shell(plan, bad_edges, chunk, first, lo, hi, union_all(top).area / plan.area,
                 union_all(bottom).area / plan.area, clipped)


def building_shells(raw, chunks, bounds):
    minx, miny, maxx, maxy = bounds
    offset = 0
    for k, (x, y, count) in enumerate(chunks):
        start = offset
        offset += 21 * count  # 18 bytes geometry per face, then skip the separate RGB block
        check(offset <= len(raw), 'Truncated city data')
        if x + 327.67 < minx or x - 327.68 > maxx or y + 327.67 < miny or y - 327.68 > maxy:
            continue
        vertices = np.frombuffer(raw, dtype='<i2', count=count * 9, offset=start).reshape(-1, 3, 3)
        for ids, bad in triangle_groups(vertices):
            group = vertices[ids]
            if len(ids) < 2:
                continue
            if (x + group[:, :, 0].max() / 100 < minx or x + group[:, :, 0].min() / 100 > maxx or
                    y + group[:, :, 2].max() / 100 < miny or y + group[:, :, 2].min() / 100 > maxy):
                continue
            shell = decode_shell(group, x, y, k, ids[0], bad)
            if shell is not None:
                yield shell
    check(offset == len(raw), 'Unexpected trailing city data')


def rank(outline, shells, indices):
    scored = []
    for idx in indices:
        p = shells[idx].plan
        a = outline.intersection(p).area
        if a > 0:
            scored.append((a / (outline.area + p.area - a), int(idx)))
    return sorted(scored, key=lambda item: (-item[0], item[1]))


def shifted_rank(outline, chosen, shells, tree):
    """Check identity, not acceptance cutoffs, after small rigid translations."""
    values = []
    stable = True
    for dx, dy in product([-0.5, 0.0, 0.5], repeat=2):
        if dx == 0 and dy == 0:
            continue
        moved = translate(outline, dx, dy)
        ranking = rank(moved, shells, tree.query(moved, predicate='intersects'))
        values.append(next((v for v, i in ranking if shells[i] is chosen), 0.0))
        if (not ranking or shells[ranking[0][1]] is not chosen or
                (len(ranking) > 1 and ranking[0][0] == ranking[1][0])):
            stable = False
    return stable, min(values)


def assess(outline, shells, indices, others):
    """Other outlines include non-target neighbors. A high overlap is only a model lead."""
    scored = rank(outline, shells, indices)
    if not scored:
        return None, {}, ['no_overlap']
    best, index = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    shell = shells[index]
    other = union_all([shell.plan.intersection(p) for p in others]).area / shell.plan.area
    flags = []
    for condition, name in [
        (best < 0.85, 'weak_match'), (second > 0.10, 'competing_shell'),
        (other > 0.05, 'shared_outline'), (shell.bad_edges > 0, 'edge_incidence'),
        (shell.plan.geom_type != 'Polygon', 'disconnected_plan'), (shell.clipped, 'clipped'),
        (shell.peak_support < 0.10, 'small_peak'), (shell.base_support < 0.10, 'small_base'),
        (not 2 <= shell.high - shell.low <= 120, 'span_out_of_range'),
    ]:
        if condition:
            flags.append(name)
    metrics = dict(iou=f'{best:.4f}', runner_iou=f'{second:.4f}', other_fraction=f'{other:.4f}',
                   peak_support=f'{shell.peak_support:.4f}', base_support=f'{shell.base_support:.4f}',
                   bad_edges=shell.bad_edges, chunk_index=shell.chunk, triangle_index=shell.first)
    return shell, metrics, flags


def sample_grid(grid, origin, points):
    """Bilinear grid lookup. South to north rows at 62 intervals per 250 m."""
    gx, gy = ((np.atleast_2d(points) - origin) * (62 / 250)).T
    ix, iy = np.floor(gx).astype(int), np.floor(gy).astype(int)
    check(((ix >= 0) & (iy >= 0) & (ix + 1 < grid.shape[1]) & (iy + 1 < grid.shape[0])).all(),
          'Terrain sample out of range')
    u, v = gx - ix, gy - iy
    return ((1 - v) * ((1 - u) * grid[iy, ix] + u * grid[iy, ix + 1]) +
            v * ((1 - u) * grid[iy + 1, ix] + u * grid[iy + 1, ix + 1])) / 100


def profile(data):
    # The absolute start and off-grid endpoint are documented in TerrainEvidence/README.md.
    dmr = data['route-profile-dmr5g-4m.csv']
    return (np.array([float(r['station_m']) for r in dmr] + [3198.884]),
            np.array([194.45 + float(r['dmr_rel_height_m']) for r in dmr] + [286.75]))


def profile_check(grid, origin, route, distance, heights):
    # Compare on common 4 m stations starting at 2152 m. Omit the off-grid endpoint.
    samples = (distance >= 2150) & (distance <= 3196)
    route_s = [float(r['s_m']) for r in route]
    xy = np.array([wall_point(r) for r in route])
    points = np.column_stack([np.interp(distance[samples], route_s, v) for v in xy.T])
    error = sample_grid(grid, origin, points) - heights[samples]
    print(f'Road grid check, n={len(error)}, RMSE={np.sqrt(np.mean(error**2)):.3f} m, '
          f'p95 absolute={np.quantile(abs(error), .95):.3f} m')


def survey_rows(data, shells, footprints, grid=None, origin=None):
    targets = data['targets.csv']
    evidence = {r['target_id']: r for r in data['building-evidence.csv']}
    tree = STRtree([s.plan for s in shells])
    keys = list(footprints)
    nearby = STRtree(list(footprints.values()))
    dist, h = profile(data)
    rows, provisional = [], {}
    for target in targets:
        key = target['id']
        e = evidence[key]
        check(str(int(e['way_id']) + 2**45) == key, 'Way key mismatch')
        row = dict(target_id=key, way_id=e['way_id'], zone=target['zone'], station_m=target['s_m'],
                   gap_m=target['gap_m'], osm_kind=e['building'],
                   status='hold')
        rows.append(row)
        if e['status'] != 'alive':
            row['flags'] = 'deleted_way'
            continue
        poly = footprints[key]
        options = tree.query(poly, predicate='intersects')
        neighbors = set()
        for i in options:
            neighbors.update(nearby.query(shells[i].plan, predicate='intersects'))
        others = [footprints[keys[j]] for j in sorted(neighbors) if keys[j] != key]
        chosen, metrics, flags = assess(poly, shells, options, others)
        row.update(metrics)
        row['flags'] = '|'.join(flags)
        if chosen is not None:
            provisional[key] = chosen
    usage = Counter((s.chunk, s.first) for s in provisional.values())
    for target, row in zip(targets, rows):
        shell = provisional.get(row['target_id'])
        if shell and usage[shell.chunk, shell.first] > 1:
            row['flags'] = (row['flags'] + '|repeated_choice').lstrip('|')
        if row['flags']:
            continue
        stable, minimum = shifted_rank(footprints[row['target_id']], shell, shells, tree)
        row['min_offset_iou'] = f'{minimum:.4f}'
        if not stable:
            row['flags'] = 'unstable_rank'
            continue
        row['tile_hint_m'] = target['tile_height_m']
        road = np.interp(float(target['s_m']), dist, h)
        row.update(status='model_lead', base_min_m=f'{shell.low:.2f}', roof_peak_m=f'{shell.high:.2f}',
                   shell_span_m=f'{shell.high - shell.low:.2f}', road_dmr_m=f'{road:.2f}',
                   peak_minus_road_m=f'{shell.high - road:.2f}')
        if grid is not None:
            terrain = sample_grid(grid, origin, wall_point(target))[0]
            row.update(terrain_near_wall_m=f'{terrain:.2f}', peak_minus_wall_terrain_m=f'{shell.high - terrain:.2f}')
    return rows


def private_paths(repo, inputs, out, terrain):
    # The survey may come from another clone. Guard the tool's own checkout too.
    roots = (repo.resolve(), Path(__file__).resolve().parents[3])
    for root in roots:
        check(not out.resolve().is_relative_to(root), 'Keep the diagnostic outside the checkout')
        for name in EXTERNAL:
            if name != 'land.bin' or terrain:
                check(not (inputs / name).resolve().is_relative_to(root), 'Keep the model outside the checkout')
    check(not out.exists(), 'Use a fresh output path')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True, help='Local Grand-theft-Valka root')
    parser.add_argument('--inputs', type=Path, required=True, help='Directory containing the pinned .bin files')
    parser.add_argument('--terrain', action='store_true', help='Also compare land.bin with terrain and route')
    parser.add_argument('--out', type=Path, required=True, help='New private CSV outside the checkout')
    args = parser.parse_args()
    private_paths(args.repo, args.inputs, args.out, args.terrain)
    data = project_data(args.repo)
    targets = {r['id']: r for r in data['targets.csv']}
    check(len(targets) == len(data['targets.csv']) == 104, 'Expected exactly 104 distinct targets')
    outlines = mapped_outlines(data['buildings.json'], targets)
    bounds = union_all([outlines[key] for key in targets]).buffer(1).bounds
    chunks, base, shape = load_index(args.inputs)
    shells = list(building_shells(load_gzip(args.inputs / 'city.bin'), chunks, bounds))
    grid = None
    if args.terrain:
        grid = np.frombuffer(load_gzip(args.inputs / 'land.bin'), dtype='<u2').reshape(shape)
        profile_check(grid, base, data['route-elevated.csv'], *profile(data))
    rows = survey_rows(data, shells, outlines, grid, base)
    with args.out.open('x', encoding='utf-8', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=COLUMNS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), 'targets', dict(Counter(r['status'] for r in rows)))
    print('Model leads by zone', dict(Counter(r['zone'] for r in rows if r['status'] == 'model_lead')))


if __name__ == '__main__':
    main()
