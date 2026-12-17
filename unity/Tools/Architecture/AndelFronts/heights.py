"""Roof heights for the walls along the Anděl to Ženské domovy walk (tasks 401–403).

Reuses the reader and measurement of HillHeights/hill_heights.py (read only) on
sheet Prah 7-2 of IPR Praha Budovy 3D and ČÚZK DMR 5G sheet PRAH72. Both archives
are hash-checked against sha256.txt beside this script; nothing is extracted.
Writes heights.json, or compares with it under --check.

Datový podklad © IPR Praha (Budovy 3D, CC BY 4.0). Ground © ČÚZK, 2026, ZABAGED® DMR 5G
(CC BY 4.0). Outlines © OpenStreetMap contributors (ODbL 1.0).
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'HillHeights'))
import hill_heights as hh  # noqa: E402
from shapely import STRtree, union_all  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

MODEL_STEM, GROUND_LAZ = 'BD3_Prah72', 'PRAH72.laz'


def rows_for(ids, model, ground_zip):
    expected = hh.manifest(HERE / 'sha256.txt')
    survey = json.loads((HERE / 'survey.json').read_text(encoding='utf-8'))
    records = {r['id']: r for r in json.loads(
        (HERE.parents[1] / 'Smichov/data/buildings.json').read_text(encoding='utf-8'))}
    outlines = {k: Polygon(hh.to_czech(records[k]['outline'])) for k in ids}
    low_x, low_y, high_x, high_y = union_all(list(outlines.values())).bounds
    bounds = (low_x - hh.REACH, low_y - hh.REACH, high_x + hh.REACH, high_y + hh.REACH)
    shp, dbf = hh.checked_members(model, (MODEL_STEM + '.shp', MODEL_STEM + '.dbf'), expected)
    buildings = hh.model_buildings(hh.read_polygonz(shp, dbf, bounds))
    ground, points = hh.lidar_ground(*hh.checked_members(ground_zip, (GROUND_LAZ,), expected), bounds)
    tree = STRtree([b.plan for b in buildings])
    east, north, pairs = hh.alignment(outlines.values(), buildings, tree)
    rows = hh.survey_rows(ids, {k: True for k in ids}, outlines, buildings, ground, tree)
    game = {r['id']: r['game_height'] for r in survey['rows']}
    for row in rows:
        row['game_height_m'] = game[row['target_id']]
    return dict(about='Roof top above the median lidar ground on each outline (top_m). A lead from two '
                      'overlapping maps; it does not verify facades or floors. Columns as HillHeights/README.md.',
                credit=['Datový podklad © IPR Praha. Budovy 3D, sheet Prah 7-2, file dated 2023-04-06, CC BY 4.0.',
                        'ČÚZK, 2026, ZABAGED® DMR 5G sheet PRAH72, CC BY 4.0.',
                        'Outlines © OpenStreetMap contributors, ODbL 1.0.'],
                model_buildings=len(buildings), lidar_points=points,
                alignment=dict(east=round(east, 2), north=round(north, 2), pairs=pairs), rows=rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True, help='BD3_Prah_7-2_shp.zip')
    parser.add_argument('--ground', type=Path, required=True, help='PRAH72.zip')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    survey = json.loads((HERE / 'survey.json').read_text(encoding='utf-8'))
    ids = [r['id'] for r in survey['rows'] if r['owner'] == 'generic' and r['facing_length'] >= 10]
    result = rows_for(ids, args.model, args.ground)
    text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'heights.json'
    if args.check:
        same = target.read_text(encoding='utf-8') == text
        print('heights.json matches' if same else 'heights.json differs')
        return 0 if same else 1
    target.write_text(text, encoding='utf-8')
    for row in result['rows']:
        print(row['target_id'], row['status'], row.get('top_m'), row['game_height_m'], row['flags'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
