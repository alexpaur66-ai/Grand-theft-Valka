"""Measured roof tops for the buildings in the return ledger (tasks 455–457).

Reuses HillHeights/hill_heights.py (read only) on sheet Prah 7-2 of IPR Praha
Budovy 3D and ČÚZK DMR 5G sheet PRAH72, as AndelFronts/heights.py does. Both
archives are hash-checked against sha256.txt; nothing is extracted to disk.
Outlines are the shipped Distance/Houses outlines, or the OSM outline for
buildings no pack draws. Writes heights.json, or compares under --check.
Needs numpy, shapely, pyproj, scipy, laspy and lazrs.

Datový podklad © IPR Praha (Budovy 3D, CC BY 4.0). Ground © ČÚZK, ZABAGED® DMR 5G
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


def outlines():
    ledger = json.loads((HERE / 'ledger.json').read_text(encoding='utf-8'))['rows']
    want = {r['id'] for r in ledger if r['pack'] != 'Houses'}
    found = {}
    for path in (HERE.parents[1] / 'Architecture/distance-sites.json', HERE.parents[1] / 'Smichov/data/buildings.json'):
        for r in json.loads(path.read_text(encoding='utf-8')):
            if r['id'] in want:
                found[r['id']] = r['outline']
    for w in json.loads((HERE / 'osm-buildings.json').read_text(encoding='utf-8'))['ways']:
        key = str(2 ** 45 + w['way'])
        if key in want and key not in found:
            found[key] = w['outline']
    return {k: found[k] for k in sorted(found)}


def measure(model, ground_zip):
    expected = hh.manifest(HERE / 'sha256.txt')
    raw = outlines()
    shapes = {k: Polygon(hh.to_czech(v)) for k, v in raw.items()}
    low_x, low_y, high_x, high_y = union_all(list(shapes.values())).bounds
    bounds = (low_x - hh.REACH, low_y - hh.REACH, high_x + hh.REACH, high_y + hh.REACH)
    shp, dbf = hh.checked_members(model, (MODEL_STEM + '.shp', MODEL_STEM + '.dbf'), expected)
    buildings = hh.model_buildings(hh.read_polygonz(shp, dbf, bounds))
    ground, points = hh.lidar_ground(*hh.checked_members(ground_zip, (GROUND_LAZ,), expected), bounds)
    tree = STRtree([b.plan for b in buildings])
    east, north, pairs = hh.alignment(shapes.values(), buildings, tree)
    rows = hh.survey_rows(list(raw), {k: True for k in raw}, shapes, buildings, ground, tree)
    return dict(about='Roof top above the median lidar ground on each outline (top_m), with eave_m. A lead from two '
                      'overlapping maps; it does not verify facades, floors or windows. Columns as HillHeights/README.md.',
                credit=['Datový podklad © IPR Praha. Budovy 3D, sheet Prah 7-2, CC BY 4.0.',
                        'ČÚZK, ZABAGED® DMR 5G sheet PRAH72, CC BY 4.0.',
                        'Outlines © OpenStreetMap contributors, ODbL 1.0.'],
                model_buildings=len(buildings), lidar_points=points,
                alignment=dict(east=round(east, 2), north=round(north, 2), pairs=pairs), rows=rows)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--model', type=Path, required=True, help='BD3_Prah_7-2_shp.zip')
    cli.add_argument('--ground', type=Path, required=True, help='PRAH72.zip')
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args(argv)
    text = json.dumps(measure(args.model, args.ground), ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'heights.json'
    if args.check:
        same = target.read_text(encoding='utf-8') == text
        print('heights.json matches' if same else 'heights.json differs')
        return 0 if same else 1
    target.write_text(text, encoding='utf-8')
    print('wrote heights.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
