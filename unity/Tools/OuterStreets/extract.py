"""Mapped streets, squares and trees around Smíchov, outside the playable rectangle.

Selects what the drive's camera can reach (780 m far plane, measured from the
route line) on the outer terrain of Distance.bytes, outside surfaces.OUTER,
whose Ground tiles belong to the street and ground bake. Writes
outer-streets.json in game metres (X east, Z north). Offline: the map archive
and the tree snapshot are hash checked. Read README.md for sources and limits.

python3 -I unity/Tools/OuterStreets/extract.py prague.pmtiles ipr-trees.csv [--check]
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import sys

import mapbox_vector_tile
import numpy as np
from pmtiles.reader import MmapSource, Reader
import shapely as sh
from shapely.affinity import translate
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(TOOLS / 'Smichov' / 'data'), str(TOOLS / 'Architecture' / 'FarBand'), str(TOOLS / 'Architecture')]
import extract_surroundings as tiles  # noqa: E402
from build import read_pack  # noqa: E402  FarBand's PD01 reader

RESOURCES = TOOLS.parent / 'Assets/PragueDrive/Resources'
OUTPUT = HERE / 'outer-streets.json'
REACH = 780.0                         # PragueGame.cs camera far plane, from the route line
OUTER = (-432.0, -2160.0, 336.0, 192.0)
COLUMNS, ROWS = range(17693, 17697), range(11101, 11107)
TERRAIN = 'Smíchov outer terrain'
# World-placed packs whose own geometry may already stand outside OUTER.
# Templates placed at runtime (cars, cabins, flats, crowd, trams) are left out.
WORLD = ('Architecture/', 'Smichov/', 'Fleet/')
OWN = ('Architecture/FarBand.bytes', 'Architecture/Outer.bytes')

# Carriageway widths in metres by OSM highway value. Design estimates for a
# low-detail view, not measurements: OSM width and lanes are not in the tiles.
CARRIAGEWAY = {
    'motorway': 14.0, 'trunk': 14.0, 'primary': 12.0, 'secondary': 10.0, 'tertiary': 8.0,
    'motorway_link': 6.0, 'trunk_link': 6.0, 'primary_link': 6.0, 'secondary_link': 6.0,
    'tertiary_link': 6.0, 'residential': 6.5, 'unclassified': 6.0, 'living_street': 5.0,
    'service': 3.5, 'busway': 6.5, 'road': 6.0,
}
# Paths have no carriageway; their width is the paved strip. Design estimates.
PATHS = {
    'footway': 2.0, 'sidewalk': 2.0, 'crossing': 2.0, 'path': 1.6, 'cycleway': 2.0, 'steps': 2.0,
    'pedestrian': 4.0, 'track': 2.6, 'bridleway': 1.6, 'corridor': 2.0,
}
# Streets drawn with a pavement on both sides (design estimate, 2.5 m each).
PAVED_SIDES = {'motorway': 0.0, 'motorway_link': 0.0, 'trunk': 2.5, 'trunk_link': 0.0, 'service': 0.0,
               'track': 0.0, 'busway': 0.0}
PAVEMENT = 2.5
SQUARES = {'pedestrian'}               # landuse kinds drawn as paved squares
WOODS = {'forest', 'wood'}             # landuse kinds that get scattered trees
WOOD_SPACING = 7.5                     # design spacing of scattered wood trees, metres
TREE_MERGE = 2.5                       # an OSM tree this close to a city tree is the same tree
TREE_KEEP_OUT = 1.2                    # trunk clearance from buildings, roads and occupied ground
TREE_EDGE = 10.0                       # crowns stay outside the playable rectangle (bake.py: at most 1.3 × 6.5 m)
SMALLEST_SQUARE = 25.0


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def pins():
    lines = (HERE / 'sha256.txt').read_text(encoding='utf-8').splitlines()
    return {name: value for value, name in (line.split() for line in lines if line.strip())}


def route_line():
    with (RESOURCES / 'Smichov/Route.csv').open(encoding='utf-8-sig', newline='') as source:
        return sh.LineString([(float(r['x']), float(r['z'])) for r in csv.DictReader(source)])


def metric(geometry):
    """Absolute tile coordinates to game metres, any geometry type."""
    return sh.transform(geometry, lambda xy: np.array([tiles.project(x, y) for x, y in xy]).reshape(-1, 2))


def pack_triangles(path):
    out = []
    for batch in read_pack(path):
        if batch['name'].startswith(TERRAIN):
            continue
        out.append(batch['positions'][batch['indices']][:, :, [0, 2]].astype(float))
    return np.concatenate(out) if out else np.zeros((0, 3, 2))


def terrain_area():
    tris = [b['positions'][b['indices']][:, :, [0, 2]].astype(float)
            for b in read_pack(RESOURCES / 'Architecture/Distance.bytes') if b['name'].startswith(TERRAIN)]
    polys = sh.polygons(np.concatenate(tris))
    return sh.union_all(polys[sh.area(polys) > 1e-6], grid_size=.01)


def occupied():
    """Plan area of every world-placed pack's own geometry outside OUTER, except
    the pack this tool writes and FarBand, whose outlines come in as buildings."""
    found = []
    inner = sh.box(*OUTER)
    for path in sorted(RESOURCES.rglob('*.bytes')):
        key = path.relative_to(RESOURCES).as_posix()
        if not key.startswith(WORLD) or key in OWN:
            continue
        try:
            tris = pack_triangles(path)
        except (ValueError, OSError):
            continue      # not a PD01 mesh pack
        if not len(tris):
            continue
        outside = ((tris[:, :, 0] < OUTER[0]) | (tris[:, :, 0] > OUTER[2]) |
                   (tris[:, :, 1] < OUTER[1]) | (tris[:, :, 1] > OUTER[3])).any(axis=1)
        polys = sh.polygons(tris[outside])
        polys = polys[sh.area(polys) > 1e-4]
        if len(polys):
            found.append(sh.union_all(polys, grid_size=.01))
    # Narrow wall-only parts leave no plan area; a small buffer closes them.
    mask = sh.union_all(found).buffer(.4, quad_segs=2)
    return sh.set_precision(mask.difference(inner), .01)


def read_tiles(archive):
    roads, squares, woods, trees, buildings = defaultdict(list), defaultdict(list), defaultdict(list), {}, []
    water = []
    props = {}
    with archive.open('rb') as stream:
        reader = Reader(MmapSource(stream))
        date = reader.metadata()['planetiler:osm:osmosisreplicationtime']
        for col in COLUMNS:
            for row in ROWS:
                raw = reader.get(tiles.ZOOM, col, row)
                if raw is None:
                    raise ValueError(f'Missing tile {col}, {row}')
                tile = mapbox_vector_tile.decode(gzip.decompress(raw), default_options={'y_coord_down': True})
                own = sh.box(0, 0, tiles.EXTENT, tiles.EXTENT)
                for layer in ('roads', 'landuse', 'pois', 'buildings', 'water'):
                    if layer not in tile:
                        continue
                    if tile[layer]['extent'] != tiles.EXTENT:
                        raise ValueError('Unexpected vector tile extent')
                    for feature in tile[layer]['features']:
                        p, ident = feature['properties'], feature['id']
                        geometry = shape(feature['geometry'])
                        if layer == 'pois':
                            if p.get('kind') == 'tree' and geometry.geom_type == 'Point' and own.covers(geometry):
                                trees[ident] = translate(geometry, col * tiles.EXTENT, row * tiles.EXTENT)
                            continue
                        if layer == 'water':
                            if geometry.geom_type in ('Polygon', 'MultiPolygon'):
                                part = sh.intersection(sh.make_valid(geometry), own)
                                water.append(translate(part, col * tiles.EXTENT, row * tiles.EXTENT))
                            continue
                        if layer == 'buildings':
                            if p.get('kind') in ('building', 'building_part'):
                                buildings.append(translate(sh.make_valid(geometry), col * tiles.EXTENT, row * tiles.EXTENT))
                            continue
                        # Tiles carry a buffer; keep only each tile's own square so
                        # neighbouring copies of one feature do not overlap.
                        part = sh.intersection(sh.make_valid(geometry), own)
                        if part.is_empty:
                            continue
                        part = translate(part, col * tiles.EXTENT, row * tiles.EXTENT)
                        if layer == 'roads':
                            if p.get('kind') in ('major_road', 'minor_road', 'other', 'path'):
                                roads[ident].append(part)
                                props[ident] = p
                        elif p.get('kind') in SQUARES:
                            squares[ident].append(part)
                        elif p.get('kind') in WOODS:
                            woods[ident].append(part)
    return date, roads, props, squares, woods, trees, buildings, water


def lines_of(geometry):
    return [g for g in sh.get_parts(geometry) if g.geom_type == 'LineString' and g.length > 0]


def polygons_of(geometry):
    return [g for g in sh.get_parts(geometry) if g.geom_type == 'Polygon' and g.area > 0]


def city_trees(path):
    rows = []
    with path.open(encoding='utf-8', newline='') as source:
        for r in csv.DictReader(source):
            if r['kod_vp'] != '71':
                continue
            # Same east/north frame as the map tiles, straight from WGS84.
            i, j, k = (v - v0 for v, v0 in zip(tiles.xyz(float(r['lon']), float(r['lat'])), tiles.CENTRE))
            lam, phi = tiles.LAMBDA, tiles.PHI
            east = -math.sin(lam) * i + math.cos(lam) * j
            north = -math.sin(phi) * (math.cos(lam) * i + math.sin(lam) * j) + math.cos(phi) * k
            rows.append((int(r['objectid']), round(east, 2), round(north, 2)))
    return sorted(rows)


def flat(ring):
    return [round(v, 2) for x, z in ring.coords[:-1] for v in (x, z)]


def extract(archive, tree_csv):
    expected = pins()
    for path, name in ((archive, 'prague.pmtiles'), (tree_csv, 'ipr-trees.csv')):
        if digest(path) != expected[name]:
            raise ValueError(f'SHA-256 mismatch for {name}')
    route = route_line()
    land = terrain_area()
    reach = route.buffer(REACH, quad_segs=16)
    date, roads, props, squares, woods, osm_trees, raw_buildings, raw_water = read_tiles(archive)
    # The river and ponds: the outer terrain runs across them, but streets and
    # trees must not. Bridge decks are left out with them.
    water = sh.union_all([metric(w) for w in raw_water if not w.is_empty], grid_size=.01)
    zone = sh.set_precision(land.intersection(reach).difference(sh.box(*OUTER)).difference(water), .01)
    busy = occupied()
    buildings = sh.union_all([metric(b) for b in raw_buildings if not b.is_empty], grid_size=.01)
    blocked_area = sh.union_all([buildings, busy])
    near = zone.buffer(30, quad_segs=2)
    sh.prepare(zone)
    stats = Counter()

    out_roads = []
    for ident in sorted(roads):
        p = props[ident]
        detail = p.get('kind_detail') or ''
        if p.get('is_tunnel'):
            stats['skipped tunnels'] += 1
            continue
        if p.get('is_bridge'):
            stats['skipped bridges'] += 1   # no decks: they would lie on the terrain below
            continue
        if p['kind'] == 'path':
            width, sides = PATHS.get(detail), 0.0
        else:
            width = CARRIAGEWAY.get(detail)
            sides = PAVED_SIDES.get(detail, PAVEMENT)
        if width is None:
            stats['skipped ' + (detail or p['kind'])] += 1
            continue
        merged = sh.line_merge(sh.union_all([metric(g) for g in roads[ident]], grid_size=.01))
        # Keep the stretch near the zone; the baker clips the surface exactly.
        for line in lines_of(sh.line_merge(sh.intersection(merged, near))):
            out_roads.append({'id': ident, 'kind': p['kind'], 'detail': detail, 'name': p.get('name', ''),
                              'width': width, 'pavement': sides, 'xz': flat_line(line)})

    out_squares = []
    for ident in sorted(squares):
        merged = sh.union_all([metric(g) for g in squares[ident]], grid_size=.01)
        for poly in polygons_of(merged.intersection(zone)):
            if poly.area >= SMALLEST_SQUARE:
                poly = sh.orient_polygons(poly)
                out_squares.append({'id': ident, 'outline': flat(poly.exterior),
                                    'holes': [flat(h) for h in poly.interiors]})

    # Trees: city tree register first, then OSM trees that are not the same tree,
    # then a design scatter inside mapped woods.
    roadway = sh.union_all([sh.LineString(np.reshape(r['xz'], (-1, 2))).buffer(r['width'] / 2, quad_segs=2)
                            for r in out_roads if r['kind'] != 'path'], grid_size=.01)
    keep_out = sh.union_all([blocked_area, roadway]).buffer(TREE_KEEP_OUT, quad_segs=2)
    sh.prepare(keep_out)
    planted = []

    def plant(x, z, source, ref):
        point = sh.Point(x, z)
        if not zone.contains(point):
            stats[f'{source} trees outside the zone'] += 1
            return False
        if sh.box(*OUTER).buffer(TREE_EDGE, join_style='mitre').contains(point):
            stats[f'{source} trees whose crown would reach the playable rectangle'] += 1
            return False
        if keep_out.contains(point):
            stats[f'{source} trees on buildings, roads or occupied ground'] += 1
            return False
        planted.append({'x': round(x, 2), 'z': round(z, 2), 'source': source, 'ref': ref})
        return True

    for objectid, x, z in city_trees(tree_csv):
        plant(x, z, 'ipr', objectid)
    city = sh.STRtree([sh.Point(t['x'], t['z']) for t in planted])
    for ident in sorted(osm_trees):
        point = metric(osm_trees[ident])
        if len(city.query(point, predicate='dwithin', distance=TREE_MERGE)):
            stats['osm trees already in the city register'] += 1
            continue
        plant(round(point.x, 2), round(point.y, 2), 'osm', ident)
    taken = sh.STRtree([sh.Point(t['x'], t['z']) for t in planted])
    for ident in sorted(woods):
        merged = sh.union_all([metric(g) for g in woods[ident]], grid_size=.01)
        area = merged.intersection(zone)
        if area.is_empty:
            continue
        rng = random.Random(ident)
        x0, z0, x1, z1 = area.bounds
        sh.prepare(area)
        for gx in np.arange(math.floor(x0 / WOOD_SPACING) * WOOD_SPACING, x1, WOOD_SPACING):
            for gz in np.arange(math.floor(z0 / WOOD_SPACING) * WOOD_SPACING, z1, WOOD_SPACING):
                x = gx + rng.uniform(.02, .98) * WOOD_SPACING
                z = gz + rng.uniform(.02, .98) * WOOD_SPACING
                point = sh.Point(x, z)
                if not area.contains(point) or len(taken.query(point, predicate='dwithin', distance=3.0)):
                    continue
                plant(x, z, 'scatter', ident)
    planted.sort(key=lambda t: (t['source'] != 'ipr', t['source'] != 'osm', str(t['ref']), t['x'], t['z']))

    zone_parts = polygons_of(zone)
    result = {
        'osm_replication': date,
        'reach_m': REACH,
        'outer': OUTER,
        'zone': [{'outline': flat(sh.orient_polygons(p).exterior),
                  'holes': [flat(h) for h in sh.orient_polygons(p).interiors]} for p in zone_parts],
        'occupied': [{'outline': flat(sh.orient_polygons(p).exterior),
                      'holes': [flat(h) for h in sh.orient_polygons(p).interiors]}
                     for p in polygons_of(busy.intersection(zone.buffer(20)))],
        'roads': out_roads,
        'squares': out_squares,
        'trees': planted,
    }
    for key in ('roads', 'squares', 'trees'):
        stats[key] = len(result[key])
    stats.update(Counter('trees from ' + t['source'] for t in planted))
    return result, stats


def flat_line(line):
    return [round(v, 2) for x, z in line.coords for v in (x, z)]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path, help='prague.pmtiles, as pinned in sha256.txt')
    cli.add_argument('trees', type=Path, help='ipr-trees.csv snapshot, as pinned in sha256.txt')
    cli.add_argument('--check', action='store_true', help='compare with outer-streets.json instead of writing it')
    args = cli.parse_args()
    result, stats = extract(args.archive, args.trees)
    text = json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n'
    if args.check:
        if OUTPUT.read_text(encoding='utf-8') != text:
            raise SystemExit('Stale outer-streets.json')
    else:
        OUTPUT.write_text(text, encoding='utf-8')
    for key, value in sorted(stats.items()):
        print(f'{key}: {value}')


if __name__ == '__main__':
    main()
