"""Reproduce the four near Vltava skyline profiles from the pinned offline sources."""
import argparse
import gzip
import json
from pathlib import Path
import sys

import mapbox_vector_tile
import numpy as np
from pmtiles.reader import MmapSource, Reader
import shapely as sh
from shapely.affinity import translate
from shapely.geometry import shape

from towers import DATUM, checked

HERE = Path(__file__).resolve().parent
X = (1150, 1390, 1620, 1850)
Z = range(1180, -3901, -40)
HALF_X, HALF_Z = 70, 20
MIN_COVER = 56  # one percent of 140 x 40 m


def terrain(path, elevation, projection):
    checked(path, elevation.SHA256)
    grid = np.fromfile(path, dtype='>i2').reshape(1201, 1201)
    heights = []
    for x in X:
        for z in Z:
            # Invert the local tangent frame, checking the forward projection.
            lon, lat = projection.ORIGIN_LON, projection.ORIGIN_LAT
            for _ in range(5):
                east, north = projection.xz(lon, lat)
                lon += (x - east) / 71600
                lat += (z - north) / 111240
            if max(abs(a-b) for a, b in zip(projection.xz(lon, lat), (x, z))) > 1e-5:
                raise ValueError('Tangent frame inversion failed')
            u, v = (lon - 14) * 1200, (51 - lat) * 1200
            i, j = int(u), int(v)
            if not (0 <= u < 1200 and 0 <= v < 1200):
                raise ValueError('Outside N50E014')
            posts = grid[j:j+2, i:i+2].astype(float)
            if elevation.VOID in posts:
                raise ValueError(f'Void near {x}, {z}')
            a, b = u - i, v - j
            y = np.array([1-b, b]) @ posts @ [1-a, a] - DATUM
            heights.append(float(y))
    return np.array(heights)


def coverage(path, source):
    checked(path, source.TILE_HASH)
    boxes = [sh.box(x-HALF_X, z-HALF_Z, x+HALF_X, z+HALF_Z) for x in X for z in Z]
    plans = []
    with path.open('rb') as stream:
        tiles = Reader(MmapSource(stream))
        date = tiles.metadata()['planetiler:osm:osmosisreplicationtime']
        for col in (17696, 17697):
            for row in range(11101, 11108):
                raw = tiles.get(source.ZOOM, col, row)
                if raw is None:
                    raise ValueError(f'Missing tile {col}, {row}')
                layer = mapbox_vector_tile.decode(gzip.decompress(raw),
                                                  default_options={'y_coord_down': True})['buildings']
                if layer['extent'] != source.EXTENT:
                    raise ValueError('Unexpected vector tile extent')
                for f in layer['features']:
                    if f['properties']['kind'] != 'building':
                        continue
                    native = translate(shape(f['geometry']), col * source.EXTENT, row * source.EXTENT)
                    for p in source.polygons(sh.make_valid(native)):
                        plans.append(sh.make_valid(source.metric(p)))
    tree = sh.STRtree(plans)
    area = []
    for box in boxes:
        hits = tree.query(box, predicate='intersects')
        # Union prevents double counting buffered copies and overlapping footprints.
        pieces = sh.intersection(tree.geometries[hits], box)
        area.append(sh.union_all(pieces).area)
    return date, np.array(area)


def extract(archive, tile, data):
    sys.path.insert(0, str(data.resolve()))
    import elevation
    import extract_surroundings
    import projection

    y = terrain(tile, elevation, projection)
    date, area = coverage(archive, extract_surroundings)
    codes = np.rint(y).astype(int) + 16
    if np.any((codes < 0) | (codes >= 128)):
        raise ValueError('Height does not fit in seven bits')
    values = (codes | ((area >= MIN_COVER).astype(int) << 7)).reshape(len(X), len(Z))
    return dict(format=1, x_m=X, z_start_m=Z.start, z_step_m=Z.step, datum_m=DATUM,
                map_source='© OpenStreetMap contributors via Protomaps, ODbL 1.0',
                map_timestamp=date, hgt_source='NASA/NGA SRTM3, February 2000, public domain',
                urban_min_m2=MIN_COVER, values=values.tolist())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('tile', type=Path)
    cli.add_argument('--data', type=Path, default=HERE.parents[1] / 'Smichov' / 'data')
    cli.add_argument('--output', type=Path, default=HERE / 'vltava.json')
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    result = extract(args.archive, args.tile, args.data)
    raw = (json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    if args.check:
        if args.output.read_bytes() != raw:
            raise SystemExit('vltava.json differs from the offline extraction')
    else:
        args.output.write_bytes(raw)
    for x, row in zip(X, result['values']):
        heights = [(v & 127) - 16 for v in row]
        print(f'X {x}: {min(heights)}…{max(heights)} m, {sum(v >= 128 for v in row)} urban')


if __name__ == '__main__':
    main()
