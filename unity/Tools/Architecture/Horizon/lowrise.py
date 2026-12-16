"""Reproduce the low-rise building sample for the Vltava foreground."""
import argparse
from collections import defaultdict
import gzip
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

from towers import checked
from vltava import X, HALF_X

HERE = Path(__file__).resolve().parent
SOUTH, NORTH = -3650, 850


def buildings(path, source):
    checked(path, source.TILE_HASH)
    parts, heights = defaultdict(list), {}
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
                    props = f['properties']
                    if props['kind'] != 'building':
                        continue
                    ident, h = f['id'], props.get('height')
                    if h is not None and h > 50:
                        continue
                    h = h if h and h > 0 else None
                    if heights.setdefault(ident, h) != h:
                        raise ValueError(f'Inconsistent height for feature {ident}')
                    native = translate(shape(f['geometry']), col * source.EXTENT, row * source.EXTENT)
                    parts[ident].extend(source.polygons(sh.make_valid(native)))
    return date, parts, heights


def extract(path, data):
    sys.path.insert(0, str(data.resolve()))
    import extract_surroundings as source

    date, parts, heights = buildings(path, source)
    sections = [[] for _ in X]
    for ident, pieces in sorted(parts.items()):
        for p in source.polygons(sh.union_all(pieces, grid_size=1)):
            for site in source.polygons(sh.make_valid(source.metric(p))):
                if site.area < 50:
                    continue
                x, z = site.centroid.coords[0]
                index = min(range(len(X)), key=lambda i: abs(X[i]-x))
                if not (SOUTH <= z <= NORTH and abs(X[index]-x) <= HALF_X):
                    continue
                rect = site.minimum_rotated_rectangle
                edges = np.diff(np.asarray(rect.exterior.coords), axis=0)
                lengths = np.linalg.norm(edges, axis=1)
                width, depth = float(lengths.min()), float(lengths.max())
                if width < 2:
                    continue
                yaw = degrees(atan2(*edges[lengths.argmax()])) % 180
                dx, dz = rect.centroid.coords[0]
                h = heights[ident]
                if h is not None and int(h) == h:
                    h = int(h)
                x, z = round(x, 1), round(z, 1)
                shape = sh.orient_polygons(site)
                outline = np.rint((np.asarray(shape.exterior.coords)[:-1] - [x, z]) * 10).astype(int)
                start = np.lexsort((outline[:, 1], outline[:, 0]))[0]
                outline = np.roll(outline, -start, axis=0)
                sections[index].append([x, z, str(ident), round(width, 1), round(depth, 1),
                                        round(yaw, 1) % 180, h, round(dx, 1), round(dz, 1),
                                        outline.ravel().tolist()])
    for section in sections:
        section.sort()
    return dict(format=1, map_source='© OpenStreetMap contributors via Protomaps, ODbL 1.0',
                map_timestamp=date, x_m=X, half_width_m=HALF_X, z_m=[SOUTH, NORTH],
                columns=['x','z','id','width','depth','yaw','height','box_x','box_z','outline_dm'],
                sections=sections)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('--data', type=Path, default=HERE.parents[1] / 'Smichov' / 'data')
    cli.add_argument('--output', type=Path, default=HERE / 'lowrise.json')
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    result = extract(args.archive, args.data)
    raw = (json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    if args.check:
        if args.output.read_bytes() != raw:
            raise SystemExit('lowrise.json differs from the offline extraction')
    else:
        args.output.write_bytes(raw)
    for x, rows in zip(X, result['sections']):
        print(f'X {x}: {len(rows)} outlines, {sum(r[6] is None for r in rows)} unknown heights')


if __name__ == '__main__':
    main()
