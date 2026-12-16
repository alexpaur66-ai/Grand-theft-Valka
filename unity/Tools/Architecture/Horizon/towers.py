"""Rebuild the distant Prague tower massing from the pinned offline sources."""
import argparse
from collections import defaultdict
import gzip
from hashlib import sha256
import json
from math import atan2, degrees
from pathlib import Path
import sys

import mapbox_vector_tile
import numpy as np
from pmtiles.reader import MmapSource, Reader
import shapely as sh
from shapely.affinity import translate
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
DATUM = 195.6539727
# Each band lists output bottom and top above the shared estimated base,
# followed by one or more mapped footprint IDs for that band.
TOWERS = (
    ('city-tower', 'City Tower', 35184555046514, (
        (0, 104, 35184555046514), (104, 109, 35184830398617))),
    ('city-empiria', 'City Empiria', 35184400587798, (
        (0, 104, 35184400587798), (104, 106, 35184879304227), (104, 106, 35184879304233))),
    ('pankrac-v', 'Pankrác V-shaped tower', 35184827876417, (
        (0, 30, 35184827876426), (30, 75, 35184827876430), (75, 105, 35184827876437),
        (0, 30, 35184827908161), (30, 75, 35184827908164), (75, 105, 35184827908171))),
    ('panorama', 'Panorama Hotel', 35184688808524, ((0, 79, 35184824154177),)),
    ('grand-hotel-prague-towers', 'Grand Hotel Prague Towers', 35184380191151, (
        (0, 75, 35184829127595, 35184829127596), (0, 83, 35184829127593),
        (0, 80, 35184829127594))),
)


def checked(path, expected):
    with path.open('rb') as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f'SHA-256 mismatch for {path.name}')


def footprints(path, keys, source):
    checked(path, source.TILE_HASH)
    props, pieces = {}, defaultdict(list)
    with path.open('rb') as stream:
        tiles = Reader(MmapSource(stream))
        date = tiles.metadata()['planetiler:osm:osmosisreplicationtime']
        for x in (17697, 17698):
            for z in (11104, 11105, 11106):
                tile = mapbox_vector_tile.decode(gzip.decompress(tiles.get(source.ZOOM, x, z)),
                                                 default_options={'y_coord_down': True})
                layer = tile['buildings']
                if layer['extent'] != source.EXTENT:
                    raise ValueError('Unexpected vector tile extent')
                for feature in layer['features']:
                    ident = feature['id']
                    if ident not in keys:
                        continue
                    f = feature['properties']
                    row = (f['kind'], f.get('min_height', 0), f.get('height', 0))
                    if row != props.setdefault(ident, row) or row[0] not in ('building', 'building_part'):
                        raise ValueError(f'Ambiguous building feature {ident}')
                    native = translate(shape(feature['geometry']), x * source.EXTENT, z * source.EXTENT)
                    pieces[ident].extend(source.polygons(sh.make_valid(native)))
    if pieces.keys() != keys:
        raise ValueError(f'Missing tower IDs: {keys - pieces.keys()}')
    plans = {}
    for ident, entries in pieces.items():
        merged = sh.union_all(entries, grid_size=1)
        plan = sh.union_all([source.metric(p) for p in source.polygons(merged)])
        if plan.geom_type != 'Polygon' or plan.area < 20:
            raise ValueError(f'Incomplete tower footprint {ident}')
        plans[ident] = plan
    return date, plans, props


def terrain(path, expected, xz):
    checked(path, expected)
    tile = np.fromfile(path, dtype='>i2').reshape((1201, 1201))
    rows, cols = range(1100, 1180), range(480, 570)
    # Native posts around the sites avoid resampling one radar return as
    # multiple independent samples. xz is the route's WGS 84 tangent frame.
    loc = sh.points([xz(14 + j / 1200, 51 - i / 1200) for i in rows for j in cols])
    return loc, tile[rows.start:rows.stop, cols.start:cols.stop].ravel()


def foundation(site, posts, levels):
    distance = sh.distance(posts, site)
    surrounding = levels[(distance >= 55) & (distance < 175) & (levels != -32768)]
    if len(surrounding) < 8:
        raise ValueError('Insufficient terrain posts around tower')
    low, middle, high = np.percentile(surrounding, (20, 50, 80)) - DATUM
    return round(float(middle), 1), dict(posts=len(surrounding), p20_y=round(float(low), 1),
                                         p80_y=round(float(high), 1))


def piece(plan, ground, bottom, top, identifiers):
    plan = plan.simplify(.22, preserve_topology=True)
    if not plan.is_valid or plan.geom_type != 'Polygon' or plan.interiors:
        raise ValueError(f'Unsupported tower plan {identifiers}')
    plan = sh.orient_polygons(plan)
    vertex = np.asarray(plan.exterior.coords)[:-1].round(1)
    # Canonical cyclic start independent of the order of tile fragments.
    start = np.lexsort((vertex[:, 1], vertex[:, 0]))[0]
    vertex = np.roll(vertex, -start, axis=0)
    if not sh.Polygon(vertex).is_valid:
        raise ValueError(f'Invalid rounded tower plan {identifiers}')
    edges = np.diff(np.asarray(plan.minimum_rotated_rectangle.exterior.coords), axis=0)
    lengths = np.linalg.norm(edges, axis=1)
    x, z = edges[np.argmax(lengths)]
    return dict(source_ids=list(map(str, identifiers)), outline=vertex.tolist(),
                bottom_y=round(ground + bottom, 1), top_y=round(ground + top, 1),
                width_m=round(float(lengths.min()), 1), depth_m=round(float(lengths.max()), 1),
                yaw_deg=round(degrees(atan2(x, z)) % 180, 1) % 180)


def extract(archive, tile, data):
    sys.path.insert(0, str(data.resolve()))
    from elevation import SHA256
    import extract_surroundings as source
    from projection import xz

    site_ids = {site for _, _, site, _ in TOWERS}
    part_ids = {ident for _, _, _, bands in TOWERS for _, _, *sources in bands for ident in sources}
    date, plans, props = footprints(archive, site_ids | part_ids, source)
    posts, levels = terrain(tile, SHA256, xz)
    result = []
    for key, name, ident, bands in TOWERS:
        site = plans[ident]
        if not sh.box(1000, -4000, 3500, -900).covers(site):
            raise ValueError(f'Tower outside the east-bank study: {ident}')
        base, quality = foundation(site, posts, levels)
        parts = []
        for low, high, *sources in bands:
            selected = sh.union_all([plans[i] for i in sources])
            if selected.geom_type == 'MultiPolygon':
                selected = selected.convex_hull
            midpoint = .5 * (low + high)
            if (not high > low >= 0 or not site.buffer(1).covers(selected) or
                    not all(props[i][1] <= midpoint <= props[i][2] for i in sources)):
                raise ValueError(f'Invalid tower band for {key}')
            parts.append(piece(selected, base, low, high, sources))
        cx, cz = site.centroid.coords[0]
        source_ids = sorted({ident} | {i for _, _, *sources in bands for i in sources})
        source_rows = [dict(id=str(i), kind=props[i][0], min_height=props[i][1], height=props[i][2])
                       for i in source_ids]
        result.append(dict(id=key, name=name, centre_xz=[round(cx, 1), round(cz, 1)],
                           base_y=base, top_y=max(p['top_y'] for p in parts),
                           terrain=quality, sources=source_rows, parts=parts))
    if len(result) > 6 or sum(len(t['parts']) for t in result) > 15:
        raise ValueError('East-bank massing exceeds its geometry budget')
    return dict(format=1, map_source='© OpenStreetMap contributors via Protomaps, ODbL 1.0',
                map_timestamp=date, hgt_source='NASA/NGA SRTM3, February 2000, public domain',
                datum_m=DATUM, towers=result)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('tile', type=Path)
    cli.add_argument('--data', type=Path, default=HERE.parents[1] / 'Smichov' / 'data')
    cli.add_argument('--output', type=Path, default=HERE / 'towers.json')
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    result = extract(args.archive, args.tile, args.data)
    text = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
    if args.check:
        if args.output.read_text(encoding='utf-8') != text:
            raise SystemExit('towers.json differs from the offline extraction')
    else:
        args.output.write_text(text, encoding='utf-8')
    for site in result['towers']:
        print(f"{site['name']}: XZ {site['centre_xz']}, Y {site['base_y']:.1f}–{site['top_y']:.1f}, "
              f"{len(site['parts'])} bands, {site['terrain']['posts']} local SRTM posts")


if __name__ == '__main__':
    main()
