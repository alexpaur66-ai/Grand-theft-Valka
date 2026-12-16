"""Extract and reproject mapped building, land-use and furniture geometry.

Inputs are a specific local Protomaps release and the project's Anděl route.
For source, dependencies and attribution see SURROUNDINGS.md.
"""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import gzip
import json
from math import atan, cos, degrees, pi, radians, sin, sinh, sqrt
from pathlib import Path

import mapbox_vector_tile
from pmtiles.reader import MmapSource, Reader
import shapely
from shapely import LineString, Point, Polygon, box
from shapely.affinity import translate
from shapely.geometry import shape
from shapely.geometry.polygon import orient

TILE_HASH = 'e15e6b2ba1bda5ab7122a6b8b712c7732fc954c957f17d7d6bc8fe8bd031deae'
ORIGIN = (14.403841, 50.072006)
ZOOM, EXTENT = 15, 4096
MAX_DISTANCE = 140.0
STREET_ITEMS = {
    'bench', 'bicycle_parking', 'bollard', 'bus_stop', 'crossing', 'fountain',
    'give_way', 'memorial', 'parking_entrance', 'post_box', 'railway_crossing',
    'shelter', 'stop', 'street_lamp', 'subway_entrance', 'traffic_signals',
    'tram_crossing', 'tram_level_crossing', 'tram_stop', 'tree', 'waste_basket'
}


def xyz(lon, lat):
    """WGS84 Earth-centred coordinates at zero ellipsoidal height."""
    a, f = 6378137.0, 1 / 298.257223563
    lam, phi = radians(lon), radians(lat)
    n = a / sqrt(1 - f * (2 - f) * sin(phi)**2)
    return n*cos(phi)*cos(lam), n*cos(phi)*sin(lam), n*(1-f)**2*sin(phi)


CENTRE = xyz(*ORIGIN)
LAMBDA, PHI = map(radians, ORIGIN)


def project(x, y):
    """Absolute vector tile position to the route's local east/north frame."""
    scale = EXTENT * (1 << ZOOM)
    lon = x / scale * 360 - 180
    lat = degrees(atan(sinh(pi * (1 - 2 * y / scale))))
    i, j, k = (v - v0 for v, v0 in zip(xyz(lon, lat), CENTRE))
    east = -sin(LAMBDA)*i + cos(LAMBDA)*j
    north = -sin(PHI)*(cos(LAMBDA)*i + sin(LAMBDA)*j) + cos(PHI)*k
    return round(east, 3), round(north, 3)


def polygons(shape):
    if shape.geom_type == 'Polygon':
        yield shape
    elif hasattr(shape, 'geoms'):
        for part in shape.geoms:
            yield from polygons(part)


def metric(p):
    def ring(r):
        return [project(x, y) for x, y in r.coords[:-1]]
    return Polygon(ring(p.exterior), [ring(r) for r in p.interiors])


def flat(ring):
    return [v for x, z in ring.coords[:-1] for v in (round(x, 3), round(z, 3))]


def gather(path):
    if sha256(path.read_bytes()).hexdigest() != TILE_HASH:
        raise ValueError('The map extract does not match the recorded SHA-256')
    pieces = defaultdict(list)
    props, markers = {}, {}
    with path.open('rb') as src:
        pm = Reader(MmapSource(src))
        for tx in range(17694, 17696):
            for ty in range(11102, 11106):
                tile = mapbox_vector_tile.decode(gzip.decompress(pm.get(ZOOM, tx, ty)),
                                                default_options={'y_coord_down': True})
                for group in ('buildings', 'landuse', 'pois'):
                    if tile[group]['extent'] != EXTENT:
                        raise ValueError('Unexpected vector tile scale')
                    for feature in tile[group]['features']:
                        p, ident = feature['properties'], feature['id']
                        kind = p['kind']
                        if group == 'buildings' and kind not in ('building', 'building_part'):
                            continue
                        if group == 'pois' and kind not in STREET_ITEMS:
                            continue
                        obj = translate(shape(feature['geometry']), tx * EXTENT, ty * EXTENT)
                        if group == 'pois':
                            if obj.geom_type == 'Point':
                                markers[ident, kind] = project(obj.x, obj.y)
                            continue
                        key = (ident, kind)
                        props[key] = p
                        if not obj.is_valid:
                            obj = shapely.make_valid(obj)
                        pieces[key].extend(polygons(obj))
    return pieces, props, markers


def extract(path, route):
    with route.open(encoding='utf-8-sig', newline='') as f:
        line = LineString([(float(row['x']), float(row['z'])) for row in csv.DictReader(f)])
    if line.coords[0] != (0, 0) or not 3198 < line.length < 3200:
        raise ValueError('Use the Anděl to Pod Děvínem centreline')
    pieces, props, markers = gather(path)
    output = {name: [] for name in ('buildings', 'parts', 'landuse', 'furniture')}
    for key in sorted(pieces):
        ident, kind = key
        p = props[key]
        category = {'building': 'buildings', 'building_part': 'parts'}.get(kind, 'landuse')
        # Join the buffered copies of features crossing vector tile boundaries.
        # The grid is a single vector-tile unit (about 19 cm on the ground).
        merged = shapely.union_all(pieces[key], grid_size=1).simplify(.75)
        count = 0
        for outline in sorted(polygons(merged), key=lambda p: -p.area):
            geom = metric(outline)
            if geom.distance(line) > MAX_DISTANCE:
                continue
            if category == 'landuse':
                # Large districts crossing the crop would otherwise end at
                # arbitrary tile margins. Keep the 240 m context rectangle.
                geom = geom.intersection(box(-470, -2210, 400, 245))
            fixed = shapely.set_precision(geom, .001)
            for poly in sorted(polygons(fixed), key=lambda p: -p.area):
                if poly.area < 1:
                    continue
                count += 1
                poly = orient(poly, sign=1.0)
                output[category].append({
                    'id': str(ident) if count == 1 else f'{ident}-{count}',
                    'kind': kind,
                    'height': p.get('height', 0),
                    'minHeight': p.get('min_height', 0),
                    'outline': flat(poly.exterior),
                    'holes': [flat(r) for r in poly.interiors],
                })
    for (ident, kind), (x, z) in sorted(markers.items()):
        if Point(x, z).distance(line) <= MAX_DISTANCE:
            output['furniture'].append({'id': str(ident), 'kind': kind, 'x': x, 'z': z})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map', type=Path)
    parser.add_argument('route', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    for layer, records in extract(args.map, args.route).items():
        out = args.destination / f'{layer}.json'
        if len(set(r['id'] for r in records)) != len(records):
            raise ValueError(f'Duplicate feature ID in {layer}')
        # One feature per line for readable diffs.
        text = '[\n' + ',\n'.join(json.dumps(r, separators=(',', ':'), allow_nan=False)
                                    for r in records) + '\n]\n'
        out.write_bytes(text.encode('utf-8'))
        print(layer, len(records), 'features', sha256(out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
