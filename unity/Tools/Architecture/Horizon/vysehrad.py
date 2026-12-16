"""Reproduce the Vyšehrad skyline study from the pinned offline Prague inputs."""
import argparse
from collections import defaultdict
import gzip
from hashlib import sha256
import json
from math import atan, atan2, degrees, hypot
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
EYE = (34.2, 54.16, -2108.19)
SECTOR = (35, 129)
PANKRAC_BEARING = 99
BASILICA = 35184396465475
PARK = 52776558556147
MASSES = (
    (BASILICA, 'Parent footprint'),
    (35184826837701, 'Nave'),
    (35184883154176, 'North aisle'),
    (35184883154177, 'South aisle'),
    (35184826837700, 'North spire'),
    (35184826837702, 'South spire'),
)
CLIFFS = (
    (35184405203449, 'Riverside cliff'),
    (35184793349492, 'South cliff'),
    (35185744500319, 'North bluff fragment'),
    (35185744500320, 'North bluff fragment'),
)
ROCK = 35184759768265
POIS = (
    (BASILICA, 'Basilica of Saints Peter and Paul'),
    (35184380977133, 'Vyšehrad ramparts label'),
    (17593372022171, 'Libušina lázeň'),
    (17592576323231, 'Royal acropolis ruins, north'),
    (17592576323230, 'Royal acropolis ruins, south'),
)


def checked(path, expected):
    digest = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f'SHA-256 mismatch for {path.name}')


def extract_map(path, source):
    checked(path, source.TILE_HASH)
    keys = {'buildings': {ident for ident, _ in MASSES},
            'landuse': {PARK, ROCK},
            'earth': {ident for ident, _ in CLIFFS},
            'pois': {ident for ident, _ in POIS}}
    props, pieces, neighboring = {}, defaultdict(list), []
    with path.open('rb') as stream:
        tiles = Reader(MmapSource(stream))
        date = tiles.metadata()['planetiler:osm:osmosisreplicationtime']
        for x, y in ((17696, 11103), (17696, 11104)):
            tile = mapbox_vector_tile.decode(gzip.decompress(tiles.get(source.ZOOM, x, y)),
                                             default_options={'y_coord_down': True})
            size = source.EXTENT
            bounds = sh.box(x * size, y * size, (x + 1) * size, (y + 1) * size)
            for layer, identifiers in keys.items():
                if tile[layer]['extent'] != size:
                    raise ValueError('Unexpected vector tile extent')
                for feature in tile[layer]['features']:
                    ident = feature['id']
                    field = (layer, ident)
                    props_here = feature['properties']
                    roof = layer == 'buildings' and props_here.get('kind') == 'building'
                    if ident not in identifiers and not roof:
                        continue
                    raw = translate(shape(feature['geometry']), x * size, y * size)
                    clipped = sh.intersection(sh.make_valid(raw), bounds)
                    if ident in identifiers and not clipped.is_empty:
                        row = (props_here['kind'], props_here.get('min_height', 0),
                               props_here.get('height', 0))
                        if row != props.setdefault(field, row):
                            raise ValueError(f'Ambiguous map data for {field}')
                        pieces[field].append(clipped)
                    if roof:
                        neighboring.extend(source.metric(p) for p in source.polygons(clipped))
    expected = {(layer, ident) for layer, ids in keys.items() for ident in ids}
    if set(pieces) != expected:
        raise ValueError(f'Missing map IDs: {sorted(expected - set(pieces))}')
    project = lambda pts: np.array([source.project(*pt) for pt in pts])
    merged = {key: sh.transform(sh.union_all(parts), project) for key, parts in pieces.items()}
    return date, merged, props, sh.union_all(neighboring)


def polar(x, z):
    dx, dz = x - EYE[0], z - EYE[2]
    return degrees(atan2(dx, dz)) % 360, hypot(dx, dz)


def angle_range(plan):
    bearings = [polar(x, z)[0] for x, z in sh.get_coordinates(plan)]
    return [round(min(bearings), 3), round(max(bearings), 3)]


def geo_shape(plan):
    return json.loads(sh.to_geojson(sh.set_precision(plan, .01)))


def foundation(tile, project, church, park, roofs):
    # Avoid the church and neighboring roofs. The fortress park is used
    # only as a plan mask. Its SRTM posts can still contain canopy returns.
    picks = []
    for row in range(1121, 1126):
        for col in range(498, 509):
            point = sh.Point(project(14 + col / 1200, 51 - row / 1200))
            if (27 < point.distance(church) < 165 and park.covers(point)
                    and point.distance(roofs) > 15 and tile[row, col] != -32768):
                picks.append([row, col, int(tile[row, col])])
    if len(picks) < 6:
        raise ValueError('Insufficient local SRTM ground samples')
    levels = np.array(picks)[:, 2]
    p20, median, p80 = np.percentile(levels, (20, 50, 80))
    return float(median - DATUM), dict(posts_row_col_m=picks, p20_m=round(float(p20), 1),
                                      median_m=round(float(median), 1), p80_m=round(float(p80), 1))


def terrain_sampler(tile, xz, origin_lon, origin_lat):
    def sample(x, z):
        lon, lat = origin_lon + x / 71590, origin_lat + z / 111230
        for _ in range(2):
            ex, ez = xz(lon, lat)
            lon, lat = lon + (x - ex) / 71590, lat + (z - ez) / 111230
        row, col = (51 - lat) * 1200, (lon - 14) * 1200
        r, c = int(row), int(col)
        a = tile[r:r+2, c:c+2]
        if a.shape != (2, 2) or (a == -32768).any():
            return None
        return float(np.array([1 - row + r, row - r]) @ a
                     @ np.array([1 - col + c, col - c]) - DATUM)
    return sample


def horizon(sample, x, z):
    _, distance = polar(x, z)
    dx, dz = (x - EYE[0]) / distance, (z - EYE[2]) / distance
    spans = ((180, distance - 70), (distance + 70, 8250))
    result = []
    for start, stop in spans:
        rows = [(d, sample(EYE[0] + dx * d, EYE[2] + dz * d)) for d in np.arange(start, stop, 10)]
        usable = [(degrees(atan((y - EYE[1]) / d)), d, y) for d, y in rows if y is not None]
        angle, distance_m, height = max(usable)
        result.append(dict(span_m=[round(start, 1), round(stop, 1)], max_deg=round(angle, 3),
                           at_m=round(float(distance_m), 1), y=round(height, 2),
                           void_skips=len(rows) - len(usable)))
    return result


def view(plan, top=None):
    x, z = plan.centroid.coords[0]
    bearing, distance = polar(x, z)
    result = dict(centre_xz=[round(x, 2), round(z, 2)], bearing_deg=round(bearing, 3),
                  span_deg=angle_range(plan), distance_m=round(distance, 1))
    if top is not None:
        result['elevation_deg'] = round(degrees(atan((top - EYE[1]) / distance)), 3)
    return result


def extract(archive, tile_path, data):
    sys.path.insert(0, str(data.resolve()))
    import extract_surroundings as source
    from elevation import SHA256
    from projection import ORIGIN_LAT, ORIGIN_LON, xz

    date, plans, attributes, roofs = extract_map(archive, source)
    checked(tile_path, SHA256)
    tile = np.fromfile(tile_path, dtype='>i2').reshape((1201, 1201))
    church = plans['buildings', BASILICA]
    if not church.covers(plans['pois', BASILICA]):
        raise ValueError('Basilica place-of-worship point is outside its footprint')
    base, quality = foundation(tile, xz, church, plans['landuse', PARK], roofs)
    sample = terrain_sampler(tile, xz, ORIGIN_LON, ORIGIN_LAT)
    masses = []
    for ident, label in MASSES:
        feature = ('buildings', ident)
        plan = plans[feature]
        _, minimum, height = attributes[feature]
        if not height > minimum or not church.buffer(.25).covers(plan):
            raise ValueError(f'Unsupported basilica mass {ident}')
        rect = plan.minimum_rotated_rectangle
        sides = np.linalg.norm(np.diff(np.asarray(rect.exterior.coords), axis=0), axis=1)
        masses.append(dict(id=str(ident), label=label, min_height_m=minimum, height_m=height,
                           bottom_y=round(base + minimum, 2), top_y=round(base + height, 2),
                           plan_width_m=round(float(sides.min()), 2),
                           plan_length_m=round(float(sides.max()), 2),
                           **view(plan, base + height), geometry=geo_shape(plan)))
    cliffs = []
    for ident, label in CLIFFS:
        plan = sh.line_merge(plans['earth', ident])
        cliffs.append(dict(id=str(ident), label=label, length_m=round(plan.length, 1),
                           **view(plan), geometry=geo_shape(plan.simplify(1.0))))
    rock = plans['landuse', ROCK]
    places = [dict(id=str(ident), label=label, **view(plans['pois', ident])) for ident, label in POIS]
    primary = view(church)
    return dict(format=1, map_source='© OpenStreetMap contributors via Protomaps, ODbL 1.0',
                map_timestamp=date, hgt_source='NASA/NGA SRTM3, February 2000, public domain',
                datum_m=DATUM, eye_xyz=EYE, current_sector_deg=SECTOR,
                pankrac_reference_deg=PANKRAC_BEARING,
                pankrac_separation_deg=round(PANKRAC_BEARING - primary['bearing_deg'], 3),
                basilica=dict(**primary, base_y=round(base, 2), ground=quality, masses=masses,
                              terrain_ray=horizon(sample, *church.centroid.coords[0])),
                hill=dict(cliffs=cliffs, bare_rock=dict(id=str(ROCK), area_m2=round(rock.area, 1),
                          **view(rock), geometry=geo_shape(rock.simplify(1.0))), places=places))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('tile', type=Path)
    cli.add_argument('--data', type=Path, default=HERE.parents[1] / 'Smichov' / 'data')
    cli.add_argument('--output', type=Path, default=HERE / 'vysehrad.json')
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    result = extract(args.archive, args.tile, args.data)
    text = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
    if args.check:
        if args.output.read_text(encoding='utf-8') != text:
            raise SystemExit('Vyšehrad study differs from the offline extraction')
    else:
        args.output.write_text(text, encoding='utf-8')
    church = result['basilica']
    print(f"Vyšehrad basilica: {church['bearing_deg']}° at {church['distance_m']} m, base Y {church['base_y']:.2f} m")


if __name__ == '__main__':
    main()
