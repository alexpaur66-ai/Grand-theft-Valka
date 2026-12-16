"""Extract east-shore and channel cross-sections from the pinned Prague PMTiles."""
import argparse
from collections import defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import mapbox_vector_tile
from pmtiles.reader import MmapSource, Reader
import shapely as sh
from shapely.affinity import translate
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
RIVER_IDS = {192213, 192210, 941263, 941260, 263270572}
# This east-side marina is joined to a river polygon in the tile. The
# separate branch east of its breakwater crosses these sampled stations.
MARINA_ID = 35185247164107
MARINA_ROWS = range(-1150, -1351, -50)
PROFILE_X = 900
WEST, EAST = -1350, 2300
STATIONS = range(1100, -3901, -50)
WINDOW = sh.box(WEST, -4000, EAST, 1200)


def river_polygons(path, kit):
    with path.open('rb') as file:
        digest = sha256()
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
        if digest.hexdigest() != kit.TILE_HASH:
            raise ValueError(f'SHA-256 mismatch for {path.name}')
        file.seek(0)
        reader = Reader(MmapSource(file))
        date = reader.metadata()['planetiler:osm:osmosisreplicationtime']
        pieces = defaultdict(list)
        marina = None
        for x in range(17692, 17703):
            for z in range(11100, 11111):
                env = sh.Polygon([kit.project(i * kit.EXTENT, j * kit.EXTENT)
                                  for i, j in ((x, z), (x+1, z), (x+1, z+1), (x, z+1))])
                if not env.intersects(WINDOW):
                    continue
                raw = reader.get(kit.ZOOM, x, z)
                if raw is None:
                    raise ValueError(f'Missing tile {kit.ZOOM}/{x}/{z}')
                tile = mapbox_vector_tile.decode(gzip.decompress(raw),
                                                 default_options={'y_coord_down': True})
                for feature in tile.get('pois', {}).get('features', []):
                    if feature['id'] == MARINA_ID:
                        if feature['properties'].get('kind') != 'marina':
                            raise ValueError('Unexpected eastern harbour classification')
                        u, v = feature['geometry']['coordinates']
                        marina = sh.Point(kit.project(x * kit.EXTENT + u, z * kit.EXTENT + v))
                layer = tile.get('water')
                if layer is None:
                    continue
                if layer['extent'] != kit.EXTENT:
                    raise ValueError('Unexpected water-layer extent')
                for feature in layer['features']:
                    ident = feature['id']
                    if ident not in RIVER_IDS:
                        continue
                    props = feature['properties']
                    if props.get('kind') != 'water' or props.get('kind_detail') != 'river':
                        raise ValueError(f'Unexpected water classification {ident}')
                    geom = translate(shape(feature['geometry']), x * kit.EXTENT, z * kit.EXTENT)
                    pieces[ident].extend(kit.polygons(sh.make_valid(geom)))
    if pieces.keys() != RIVER_IDS:
        raise ValueError(f'Missing river features {RIVER_IDS - pieces.keys()}')
    polygons = []
    for key in sorted(RIVER_IDS):
        merged = sh.union_all(pieces[key], grid_size=1)
        polygons.extend(kit.metric(p) for p in kit.polygons(merged))
    result = sh.union_all(polygons)
    if not result.is_valid:
        raise ValueError('Invalid joined river polygons')
    if marina is None or not result.covers(marina):
        raise ValueError('Could not confirm the mapped east-bank marina')
    return date, result


def profile(river):
    rows = []
    for z in STATIONS:
        clipped = river.intersection(sh.LineString([(WEST, z), (EAST, z)]))
        spans = sorted((q.bounds[0], q.bounds[2]) for q in sh.get_parts(clipped)
                       if q.geom_type == 'LineString' and q.length > .05)
        channels = []
        for west, east in spans:
            w, e = round(west, 1), round(east, 1)
            if e <= w:
                continue
            if channels and w <= channels[-1][1]:
                channels[-1][1] = max(e, channels[-1][1])
            else:
                channels.append([w, e])
        if not channels or channels[0][0] <= WEST or channels[-1][1] >= EAST:
            raise ValueError(f'Missing or truncated river section at Z={z}')
        basin = None
        if z in MARINA_ROWS:
            if len(channels) != 3 or not 950 < channels[-1][0] < 1000 or channels[-1][1] <= 1020:
                raise ValueError(f'Could not isolate the marina arm at Z={z}')
            basin = channels.pop()
        dry = [[a[1], b[0]] for a, b in zip(channels, channels[1:])]
        row = dict(z=z, west_x=channels[0][0], east_x=channels[-1][1],
                   channel_x=channels, intervening_land_x=dry,
                   wet_at_x900=any(a <= PROFILE_X <= b for a, b in channels))
        if basin:
            row['excluded_marina_x'] = basin
        rows.append(row)
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('--data', type=Path, default=HERE.parents[1] / 'Smichov' / 'data')
    cli.add_argument('--output', type=Path, default=HERE / 'river-profile.json')
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    sys.path.insert(0, str(args.data.resolve()))
    import extract_surroundings as kit

    date, river = river_polygons(args.archive, kit)
    rows = profile(river)
    header = dict(source='© OpenStreetMap contributors via Protomaps',
                  attribution='https://www.openstreetmap.org/copyright',
                  licence='https://opendatacommons.org/licenses/odbl/1-0/',
                  replication_timestamp=date, archive_sha256=kit.TILE_HASH,
                  origin_lon_lat=list(kit.ORIGIN), units='metres, +X east, +Z north',
                  reference_x=PROFILE_X, river_feature_ids=sorted(RIVER_IDS),
                  excluded_marina_poi=MARINA_ID,
                  convention='East shore is the eastmost edge of the retained river intervals. '
                             'Separately intersected marina water appears as excluded_marina_x. '
                             'Intervening land ranges are dry breaks along a transect.')
    text = json.dumps(header, ensure_ascii=False, indent=2)[:-2] + ',\n  "rows": [\n'
    text += ',\n'.join('    ' + json.dumps(row, separators=(',', ':')) for row in rows) + '\n  ]\n}\n'
    if args.check:
        if args.output.read_text(encoding='utf-8') != text:
            raise SystemExit('Extracted shore profile differs')
    else:
        args.output.write_text(text, encoding='utf-8')
    east = [row['east_x'] for row in rows]
    print(f'{len(rows)} stations, east shore X {min(east):.1f}–{max(east):.1f}, '
          f'{sum(len(row["channel_x"]) > 1 for row in rows)} split across channels')


if __name__ == '__main__':
    main()
