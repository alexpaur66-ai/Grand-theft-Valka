"""Roof levels of the Plzeňská / Radlická corner block from IPR Budovy 3D (task 203).

    python3 -I measure.py --model BD3_Prah_7-2_shp.zip --ground PRAH72.zip           # print
    python3 -I measure.py --model ... --ground ... --write                            # roof-levels.json
    python3 -I measure.py --model ... --ground ... --check                            # fail if stale

An independent measurement of this one outline, separate from the Palác Anděl
rows in CornerStudy/evidence.csv. It reuses the hash-checked, offline readers
of HillHeights/hill_heights.py (imported read-only) on sheet 7-2, which holds
this corner (the HillHeights table reads sheet 7-3 only).

Roof pieces of the model building are clipped to the OSM outline. Heights are
given above the median DMR 5G lidar ground on the outline, sampled every 2.5 m,
which is how the Smíchov generator places a building's pad. Pieces are grouped
into levels: pieces within LEVEL_GAP metres of each other share one level, at
their area-weighted mean. Polygons are stored in game metres (+X east, +Z north).

Needs numpy, shapely 2, pyproj, scipy, laspy and lazrs, like HillHeights.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / 'HillHeights'))

KEY = '35184402724386'          # 2**45 + OSM way 30635554
LEVEL_GAP = 1.0                 # metres; pieces closer than this share a level
MIN_PIECE = 5.0                 # m²; smaller roof pieces are left out of the levels
OUT = HERE / 'roof-levels.json'
SHA = HERE / 'sha256.txt'
MEMBERS = {'model': ('BD3_Prah72.shp', 'BD3_Prah72.dbf'), 'ground': ('PRAH72.laz',)}


def load_outline(key=KEY):
    import numpy as np
    for record in json.loads((TOOLS / 'Smichov/data/buildings.json').read_text(encoding='utf-8')):
        if record['id'] == key:
            return np.reshape(record['outline'], (-1, 2)), record
    raise SystemExit(f'Outline {key} missing from buildings.json')


def group_levels(pieces):
    """[(area, height, polygon)] -> [{'level_m', 'area_m2', 'pieces'}] lowest first."""
    levels = []
    for area, height, poly in sorted(pieces, key=lambda p: p[1]):
        if area < MIN_PIECE:
            continue
        if levels and height - levels[-1]['_last'] <= LEVEL_GAP:
            group = levels[-1]
        else:
            group = {'_items': [], '_last': height}
            levels.append(group)
        group['_items'].append((area, height, poly))
        group['_last'] = height
    out = []
    for group in levels:
        items = group['_items']
        total = sum(a for a, _, _ in items)
        out.append({'level_m': round(sum(a*h for a, h, _ in items)/total, 2),
                    'area_m2': round(total, 1),
                    'piece_heights_m': [round(h, 2) for _, h, _ in items],
                    'polygons': [p for _, _, p in items]})
    return out


def measure(model, ground_zip):
    import zipfile
    from collections import Counter

    import numpy as np
    from shapely import Polygon, STRtree, get_coordinates, union_all

    import hill_heights as H

    expected = H.manifest(SHA)
    shp, dbf = H.checked_members(model, MEMBERS['model'], expected)
    (laz,) = H.checked_members(ground_zip, MEMBERS['ground'], expected)
    flat, record = load_outline()
    outline = Polygon(H.to_czech(flat))
    bounds = outline.buffer(60).bounds
    buildings = H.model_buildings(H.read_polygonz(shp, dbf, bounds))
    tree = STRtree([b.plan for b in buildings])
    ground, _ = H.lidar_ground(laz, bounds)
    chosen = H.assigned(outline, buildings, tree)
    H.check(len(chosen) == 1, f'Expected one model building over the corner, found {len(chosen)}')
    model_building = buildings[chosen[0]]
    pieces = H.roof_pieces(outline, model_building.roofs)
    samples, level = H.ground_samples(outline, ground)
    cover = union_all([p for p, *_ in pieces]).area / outline.area
    H.check(all(face.slope < H.LOW_SLOPE for _, face, *_ in pieces), 'A roof piece is pitched')

    def game(poly):
        xy = get_coordinates(poly.exterior)
        lon, lat = H.CZECH.transform(xy[:, 0], xy[:, 1], direction='INVERSE')
        e, n, _ = H.LOCAL.transform(lon, lat, np.zeros(len(xy)))
        return [[round(float(a), 3), round(float(b), 3)] for a, b in zip(e, n)][:-1]

    flat_pieces = []
    for piece, face, low, high in pieces:
        for part in getattr(piece, 'geoms', [piece]):
            flat_pieces.append((part.area, (low + high)/2 - level, game(part)))
    details = [high - level for piece, _, _, high in H.roof_pieces(outline, model_building.details)]
    plan = model_building.plan
    others = []
    for rec in json.loads((TOOLS / 'Smichov/data/buildings.json').read_text(encoding='utf-8')):
        if rec['id'] != KEY:
            shape = Polygon(H.to_czech(np.reshape(rec['outline'], (-1, 2))))
            if shape.intersects(plan):
                others.append(rec['id'])
    slab = min(float(p[:, 2].min()) for _, p in model_building.slabs)
    return {
        'target_id': KEY,
        'osm_way': 30635554,
        'model_month': sorted(model_building.months),
        'roof_cover': round(cover, 3),
        'model_building_also_covers': sorted(others),
        'model_share_on_this_outline': round(outline.intersection(plan).area / plan.area, 3),
        'ground_median_m_asl': round(level, 2),
        'ground_range_on_outline_m': [round(float(samples.min()) - level, 2), round(float(samples.max()) - level, 2)],
        'model_base_gap_m': round(slab - float(samples.min()), 2),
        'top_m': round(max(h for _, h, _ in flat_pieces), 2),
        'detail_top_m': round(max(details), 2) if details else None,
        'levels': group_levels(flat_pieces),
    }


def text(result):
    return json.dumps(result, indent=1, ensure_ascii=False) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--model', required=True)
    parser.add_argument('--ground', required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    result = measure(args.model, args.ground)
    body = text(result)
    if args.write:
        OUT.write_text(body, encoding='utf-8')
    elif args.check:
        old = json.loads(OUT.read_text(encoding='utf-8'))
        if old != json.loads(body):
            raise SystemExit('roof-levels.json is stale; rerun with --write')
        print('roof-levels.json current')
    for lv in result['levels']:
        print(f"level {lv['level_m']:6.2f} m  {lv['area_m2']:7.1f} m²  pieces {lv['piece_heights_m']}")
    print('top', result['top_m'], 'detail top', result['detail_top_m'], 'cover', result['roof_cover'])


if __name__ == '__main__':
    main()
