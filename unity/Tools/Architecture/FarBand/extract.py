"""Mapped outlines and measured roofs for the far band of the Smíchov skyline.

Selects every mapped building outline that the drive's camera can reach
(780 m far plane) but that the game does not draw yet, outside the playable
rectangle only. Roof faces come from IPR Praha Budovy 3D, clipped to each
outline. Offline: the map archive and six model sheets are hash checked.
Read README.md for sources, terms, method and limits.
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

import mapbox_vector_tile
import numpy as np
from pmtiles.reader import MmapSource, Reader
import shapely as sh
from shapely.affinity import translate
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path[:0] = [str(TOOLS / 'HillHeights'), str(TOOLS / 'Smichov' / 'data')]
import extract_surroundings as tiles  # noqa: E402
import hill_heights as model  # noqa: E402

RESOURCES = TOOLS.parent / 'Assets/PragueDrive/Resources'
OUTPUT = HERE / 'far-band.json'
# PragueGame.cs sets the camera far plane to 780 m. Measure from the route line.
REACH = 780.0
# The playable rectangle, surfaces.OUTER. Anything that meets it would need
# collision walls in Ground.bytes, so this scenery pack stays outside it.
OUTER = (-432.0, -2160.0, 336.0, 192.0)
MIN_AREA, MIN_WIDTH = 19.0, 2.0      # the same smallest outline as distance_map.py
PRESENT = 0.5                        # share of an outline already covered by a game outline
COVER = 0.6                          # share that must lie under measured roof pieces
COLUMNS, ROWS = range(17693, 17697), range(11101, 11107)
SHEETS = ('7-1', '7-2', '7-3', '8-1', '8-2', '8-3')
LOWEST, HIGHEST = 2.0, 120.0         # accepted roof top above the model base, metres
NEIGHBOURS = 7


def route_line():
    with (RESOURCES / 'Smichov/Route.csv').open(encoding='utf-8-sig', newline='') as source:
        return sh.LineString([(float(r['x']), float(r['z'])) for r in csv.DictReader(source)])


def mapped_outlines(archive, expected):
    """Whole building outlines from the pinned Protomaps archive in game metres."""
    digest = hashlib.sha256()
    with archive.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    model.check(digest.hexdigest() == expected['prague.pmtiles'], 'SHA-256 mismatch for the map archive')
    parts, heights = defaultdict(list), {}
    with archive.open('rb') as stream:
        reader = Reader(MmapSource(stream))
        date = reader.metadata()['planetiler:osm:osmosisreplicationtime']
        for col in COLUMNS:
            for row in ROWS:
                raw = reader.get(tiles.ZOOM, col, row)
                model.check(raw is not None, f'Missing tile {col}, {row}')
                layer = mapbox_vector_tile.decode(gzip.decompress(raw),
                                                  default_options={'y_coord_down': True})['buildings']
                model.check(layer['extent'] == tiles.EXTENT, 'Unexpected vector tile extent')
                for feature in layer['features']:
                    props = feature['properties']
                    if props['kind'] != 'building':
                        continue
                    ident, h = feature['id'], props.get('height')
                    h = h if h and h > 0 else None
                    model.check(heights.setdefault(ident, h) == h, f'Inconsistent height for {ident}')
                    native = translate(shape(feature['geometry']), col * tiles.EXTENT, row * tiles.EXTENT)
                    parts[ident].extend(tiles.polygons(sh.make_valid(native)))
    outlines = []
    for ident, pieces in sorted(parts.items()):
        merged = sorted(tiles.polygons(sh.union_all(pieces, grid_size=1)), key=lambda p: -p.area)
        count = 0
        for piece in merged:
            for site in tiles.polygons(sh.make_valid(tiles.metric(piece))):
                site = sh.orient_polygons(sh.set_precision(site, .01))
                if site.geom_type != 'Polygon' or site.is_empty or site.area < MIN_AREA:
                    continue
                rect = site.minimum_rotated_rectangle.exterior.coords
                if min(np.linalg.norm(np.diff(np.asarray(rect), axis=0), axis=1)) < MIN_WIDTH:
                    continue
                count += 1
                outlines.append((str(ident) if count == 1 else f'{ident}-{count}', site, heights[ident]))
    return date, outlines


def game_outlines():
    """Everything the game already draws as a building, in game metres."""
    def ring(flat):
        return np.reshape(flat, (-1, 2))

    shapes, ids = [], set()
    for path in (TOOLS / 'Smichov/data/buildings.json', TOOLS / 'Architecture/distance-sites.json'):
        for record in json.loads(path.read_text(encoding='utf-8')):
            ids.add(record['id'].split('-')[0])
            site = sh.make_valid(sh.Polygon(ring(record['outline']), [ring(h) for h in record.get('holes', [])]))
            shapes.extend(p for p in tiles.polygons(site) if p.area > 0)
    lowrise = json.loads((TOOLS / 'Architecture/Horizon/lowrise.json').read_text(encoding='utf-8'))
    for section in lowrise['sections']:
        for x, z, ident, *_, offsets in section:
            shapes.append(sh.Polygon([(x + dx / 10, z + dz / 10) for dx, dz in zip(offsets[::2], offsets[1::2])]))
    return ids, shapes


def select(outlines, line):
    ids, shapes = game_outlines()
    tree = sh.STRtree(shapes)
    outer = sh.box(*OUTER)
    chosen, skipped = [], Counter()
    for name, site, height in outlines:
        distance = site.distance(line)
        if distance > REACH:
            continue
        covered = sum(site.intersection(shapes[i]).area for i in tree.query(site, predicate='intersects'))
        if name.split('-')[0] in ids or covered >= PRESENT * site.area:
            skipped['already in game'] += 1
        elif site.intersects(outer):
            skipped['meets the playable rectangle'] += 1
        else:
            chosen.append((name, site, height, distance))
    return chosen, skipped


def read_model(archives, expected, bounds):
    features = []
    for sheet in SHEETS:
        archive = archives / f'BD3_Prah_{sheet}_shp.zip'
        stem = 'BD3_Prah' + sheet.replace('-', '')
        shp, dbf = model.checked_members(archive, [stem + '.shp', stem + '.dbf'], expected)
        features.extend(model.read_polygonz(shp, dbf, bounds))
    return model.model_buildings(features)


def to_game(xy):
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    lon, lat = model.CZECH.transform(xy[:, 0], xy[:, 1], direction='INVERSE')
    east, north, _ = model.LOCAL.transform(lon, lat, np.zeros(len(xy)))
    return np.column_stack((east, north))


def czech_polygon(site):
    return sh.Polygon(model.to_czech(np.asarray(site.exterior.coords)[:-1]),
                      [model.to_czech(np.asarray(r.coords)[:-1]) for r in site.interiors])


def measure(site, buildings, tree):
    """Roof pieces over one outline, or None. Heights are above the model base slab."""
    outline = czech_polygon(site)
    chosen = model.assigned(outline, buildings, tree)
    if not chosen:
        return None
    pieces = model.roof_pieces(outline, [face for i in chosen for face in buildings[i].roofs])
    if not pieces:
        return None
    covered = sh.union_all([p for p, *_ in pieces]).area / outline.area
    slabs = np.concatenate([points[:, 2] for i in chosen for _, points in buildings[i].slabs])
    if covered < COVER or not len(slabs):
        return None
    base = float(np.median(slabs))
    top = max(high for *_, high in pieces) - base
    if not LOWEST <= top <= HIGHEST:
        return None
    lows = sorted((low, piece.area) for piece, _, low, _ in pieces)
    half, running = sum(a for _, a in lows) / 2, 0.0
    for eave, area in lows:
        running += area
        if running >= half:
            break
    rings = []
    for piece, face, *_ in pieces:
        for part in tiles.polygons(piece):
            if part.area < .05:
                continue
            for number, ring in enumerate((part.exterior, *part.interiors)):
                xy = np.asarray(ring.coords)[:-1]
                height = face.heights(xy) - base
                game = to_game(xy)
                rings.append(dict(hole=number > 0,
                                  xzh=[round(float(v), 2) for p, h in zip(game, height) for v in (*p, h)]))
    months = sorted({m for i in chosen for m in buildings[i].months})
    return dict(eave=round(eave - base, 2), top=round(top, 2), cover=round(covered, 2),
                month='|'.join(months), roof=rings)


def flat(ring):
    return [round(v, 2) for x, z in ring.coords[:-1] for v in (x, z)]


def extract(archive, archives):
    expected = model.manifest(HERE / 'sha256.txt')
    line = route_line()
    date, outlines = mapped_outlines(archive, expected)
    chosen, skipped = select(outlines, line)
    box = sh.union_all([czech_polygon(site) for _, site, _, _ in chosen]).bounds
    bounds = (box[0] - 60, box[1] - 60, box[2] + 60, box[3] + 60)
    buildings = read_model(archives, expected, bounds)
    tree = sh.STRtree([b.plan for b in buildings])
    east, north, pairs = model.alignment([czech_polygon(s) for _, s, _, _ in chosen], buildings, tree)
    records = []
    for name, site, height, distance in chosen:
        row = dict(id=name, distance=round(distance, 1), outline=flat(site.exterior),
                   holes=[flat(r) for r in site.interiors])
        found = measure(site, buildings, tree)
        if found:
            row.update(source='budovy3d', **found)
        elif height:
            row.update(source='map tile', eave=float(height), top=float(height))
        else:
            row.update(source='estimate')
        records.append(row)
    known = np.array([(*sh.Polygon(np.reshape(r['outline'], (-1, 2))).centroid.coords[0],
                       sh.Polygon(np.reshape(r['outline'], (-1, 2))).area, r['eave'])
                      for r in records if r['source'] == 'budovy3d'])
    for r in records:
        if r['source'] != 'estimate':
            continue
        site = sh.Polygon(np.reshape(r['outline'], (-1, 2)))
        x, z, area, h = known.T
        score = np.hypot(x - site.centroid.x, z - site.centroid.y) + 108 * np.abs(np.log(area / site.area))
        r['eave'] = r['top'] = round(float(np.median(h[np.argsort(score)[:NEIGHBOURS]])), 2)
    records.sort(key=lambda r: r['id'])
    summary = dict(skipped=dict(sorted(skipped.items())), sources=dict(Counter(r['source'] for r in records)),
                   alignment_m=[round(east, 2), round(north, 2), pairs])
    return dict(format=1, map_source='© OpenStreetMap contributors via Protomaps, ODbL 1.0', map_timestamp=date,
                model_source='Datový podklad © IPR Praha. Budovy 3D, sheets Prah ' + ', '.join(SHEETS)
                + ', files dated 2023-04-06, CC BY 4.0',
                reach_m=REACH, outer=OUTER, summary=summary, buildings=records)


def encode(result):
    head = {k: v for k, v in result.items() if k != 'buildings'}
    lines = [json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in result['buildings']]
    text = json.dumps(head, ensure_ascii=False, separators=(',', ':'))[:-1]
    return (text + ',"buildings":[\n' + ',\n'.join(lines) + '\n]}\n').encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path, help='prague.pmtiles, see Smichov/data/SURROUNDINGS.md')
    cli.add_argument('sheets', type=Path, help='folder with the six BD3_Prah_*_shp.zip files')
    cli.add_argument('--check', action='store_true', help='compare with far-band.json instead of writing it')
    args = cli.parse_args()
    result = extract(args.archive, args.sheets)
    raw = encode(result)
    if args.check:
        if OUTPUT.read_bytes() != raw:
            raise SystemExit('far-band.json differs from the offline extraction')
    else:
        OUTPUT.write_bytes(raw)
    print(json.dumps(result['summary']), f'{len(result["buildings"])} outlines, {len(raw):,} bytes')


if __name__ == '__main__':
    main()
