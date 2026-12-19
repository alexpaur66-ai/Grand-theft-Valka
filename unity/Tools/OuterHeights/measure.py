"""Measure roof heights for the outer ring (distance-sites.json) from IPR Praha Budovy 3D.

Writes outer-heights.csv, one row per outline in Architecture/distance-sites.json.
Offline. The six model sheets are hash checked against Architecture/FarBand/sha256.txt.
Read README.md for the method, the rule that turns a measurement into a proposal,
and the limits. Nothing here edits a bake input.

    python3 -I unity/Tools/OuterHeights/measure.py <folder with BD3_Prah_*_shp.zip>
    python3 -I unity/Tools/OuterHeights/measure.py <folder> --check   # compare with the csv
"""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path[:0] = [str(TOOLS / 'HillHeights')]
import hill_heights as model  # noqa: E402

SITES = TOOLS / 'Architecture/distance-sites.json'
HASHES = TOOLS / 'Architecture/FarBand/sha256.txt'
OUTPUT = HERE / 'outer-heights.csv'
SHEETS = ('7-1', '7-2', '7-3', '8-1', '8-2', '8-3')
COVER = 0.6          # share of an outline that must lie under counted roof pieces (as FarBand)
SMALL, TALL = 100.0, 20.0   # footprint (m2) and roof top (m) of the held tall-and-small case
LOWEST, HIGHEST = 2.0, 120.0   # accepted roof top above the model base, metres
# Plots whose roofs another change measures one by one (Architecture/distance.py MEASURED).
SURVEYED = {'35184422304179', '35184422304185'}
COLUMNS = ('id', 'area_m2', 'tile_height_m', 'status', 'bd3_median_top_m', 'bd3_max_top_m', 'bd3_eave_m',
           'cover', 'model_buildings', 'model_month', 'spread_m', 'delta_m', 'proposed_height_m',
           'rule')


def read_sites():
    records = json.loads(SITES.read_text(encoding='utf-8'))
    sites = []
    for record in records:
        pairs = lambda flat: list(zip(flat[::2], flat[1::2]))  # noqa: E731
        sites.append((record, sh.Polygon(pairs(record['outline']), [pairs(h) for h in record['holes']])))
    return sites


def read_model(folder, bounds):
    expected = model.manifest(HASHES)
    features, used = [], {}
    for sheet in SHEETS:
        stem = 'BD3_Prah' + sheet.replace('-', '')
        shp, dbf = model.checked_members(folder / f'BD3_Prah_{sheet}_shp.zip', [stem + '.shp', stem + '.dbf'],
                                         expected)
        before = len(features)
        features.extend((a, r, sheet) for a, r in model.read_polygonz(shp, dbf, bounds))
        used[sheet] = len(features) - before
    buildings = model.model_buildings([(a, r) for a, r, _ in features])
    return buildings, used


def czech_polygon(site):
    return sh.Polygon(model.to_czech(np.asarray(site.exterior.coords)[:-1]),
                      [model.to_czech(np.asarray(r.coords)[:-1]) for r in site.interiors])


def weighted_median(values, weights):
    order = np.argsort(values)
    values, weights = np.asarray(values)[order], np.asarray(weights)[order]
    return float(values[np.searchsorted(np.cumsum(weights), weights.sum() / 2)])


def measure(outline, buildings, tree):
    """Typical top, highest top and eave above the model base slab, or a reason it fails."""
    chosen = model.assigned(outline, buildings, tree)
    if not chosen:
        return 'no model building', None
    pieces = model.roof_pieces(outline, [face for i in chosen for face in buildings[i].roofs])
    if not pieces:
        return 'no roof under outline', None
    covered = sh.union_all([p for p, *_ in pieces]).area / outline.area
    slabs = np.concatenate([points[:, 2] for i in chosen for _, points in buildings[i].slabs])
    if covered < COVER:
        return 'low roof cover', None
    base = float(np.median(slabs))
    area = np.array([p.area for p, *_ in pieces])
    highs = np.array([high for *_, high in pieces]) - base
    lows = np.array([low for _, _, low, _ in pieces]) - base
    top = float(highs.max())
    if not LOWEST <= top <= HIGHEST:
        return 'implausible top', None
    months = sorted({m for i in chosen for m in buildings[i].months})
    return 'lead', dict(median=weighted_median(highs, area), top=top, eave=weighted_median(lows, area),
                        cover=covered, count=len(chosen), month='|'.join(months))


def propose(tile, found, area):
    """The height the next Distance bake should use, and the rule that decided it.

    tile is the height in distance-sites.json (0 when the map tile has none).
    A measurement replaces it when it is higher by more than 1 m, or when the tile
    has no height at all. A measurement more than 1 m lower is held: the model is
    mostly from 2009 and the tile may be newer. A roof over 20 m on a footprint under
    100 m2 is held too (a mast or chimney, not a house?). Differences within 1 m change nothing.
    """
    if found is None:
        return None, 'no measurement'
    measured = round(found['median'], 1)
    if area < SMALL and measured > TALL:
        return None, 'held: tall roof on a small footprint'
    if tile <= 0:
        return measured, 'fills a missing tile height'
    if measured - tile > 1.0:
        return measured, 'raise'
    if tile - measured > 1.0:
        return None, 'held: measured lower than the tile'
    return None, 'within 1 m, unchanged'


def run(folder):
    sites = read_sites()
    czech = [czech_polygon(site) for _, site in sites]
    box = sh.union_all(czech).bounds
    buildings, used = read_model(folder, (box[0] - 60, box[1] - 60, box[2] + 60, box[3] + 60))
    tree = sh.STRtree([b.plan for b in buildings])
    east, north, pairs = model.alignment(czech, buildings, tree)
    rows = []
    for (record, site), outline in zip(sites, czech):
        tile = float(record['height'])
        status, found = measure(outline, buildings, tree)
        row = dict(id=record['id'], area_m2=round(site.area, 1), tile_height_m=tile, status=status)
        if record['id'] in SURVEYED:
            row.update(status='surveyed elsewhere', proposed_height_m='', rule='measured by HillHeights/street_tops.py')
        else:
            height, rule = propose(tile, found, site.area)
            row.update(rule=rule, proposed_height_m='' if height is None else f'{height:.1f}')
        if found:
            row.update(bd3_median_top_m=f"{found['median']:.1f}", bd3_max_top_m=f"{found['top']:.1f}",
                       bd3_eave_m=f"{found['eave']:.1f}", cover=f"{found['cover']:.2f}",
                       model_buildings=found['count'], model_month=found['month'],
                       spread_m=f"{found['top'] - found['median']:.1f}",
                       delta_m=f"{found['median'] - tile:.1f}" if tile > 0 else '')
        rows.append({k: row.get(k, '') for k in COLUMNS})
    summary = dict(sites=len(rows), status=dict(Counter(r['status'] for r in rows)),
                   rules=dict(Counter(r['rule'] for r in rows)), alignment_m=[round(east, 2), round(north, 2), pairs],
                   model_features_per_sheet=used)
    return rows, summary


def encode(rows):
    out = io.StringIO(newline='')
    header = ('# Heights adapted from IPR Praha - Budovy 3D, data base (c) IPR Praha, CC BY 4.0 (IPR Prague data source), '
              'sheets Prah ' + ', '.join(SHEETS) + ', files dated 2023-04-06. '
              'Outlines (c) OpenStreetMap contributors via Protomaps, ODbL 1.0. '
              'Metres above the model base slab; roofs are footprint leads, not verified houses.\n')
    out.write(header)
    writer = csv.DictWriter(out, COLUMNS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda r: r['id']))
    return out.getvalue().encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('sheets', type=Path, help='folder with the six BD3_Prah_*_shp.zip files')
    cli.add_argument('--check', action='store_true', help='compare with outer-heights.csv instead of writing it')
    args = cli.parse_args()
    rows, summary = run(args.sheets)
    raw = encode(rows)
    if args.check:
        if OUTPUT.read_bytes() != raw:
            raise SystemExit('outer-heights.csv differs from the offline measurement')
    else:
        OUTPUT.write_bytes(raw)
    print(json.dumps(summary), f'{len(rows)} rows')


if __name__ == '__main__':
    main()
