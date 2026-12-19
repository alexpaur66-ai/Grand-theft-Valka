"""Measured roof and ground for the corner house (tasks 458–460).

Reuses HillHeights/hill_heights.py (read only) on IPR Praha Budovy 3D sheet Prah 7-2
and ČÚZK DMR 5G sheet PRAH72, both hash-checked against sha256.txt. Writes
heights.json, or compares under --check. Needs numpy, shapely, pyproj, scipy, laspy+lazrs.

Datový podklad © IPR Praha (Budovy 3D, CC BY 4.0). Ground © ČÚZK, 2026, ZABAGED® DMR 5G
(CC BY 4.0). Outline © OpenStreetMap contributors (ODbL 1.0).
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'HillHeights'))
sys.path.insert(0, str(HERE))
import hill_heights as hh  # noqa: E402
import corner_site  # noqa: E402
from shapely import STRtree  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

MODEL_STEM, GROUND_LAZ = 'BD3_Prah72', 'PRAH72.laz'


def result(model, ground_zip):
    data = corner_site.snapshot()
    expected = hh.manifest(HERE / 'sha256.txt')
    ids = [corner_site.WAY, *corner_site.OPPOSITE]
    flat = {w: [v for p in corner_site.way_points(data, w)[:-1] for v in p] for w in ids}
    outlines = {str(2 ** 45 + w): Polygon(hh.to_czech(flat[w])) for w in ids}
    low_x, low_y, high_x, high_y = Polygon().union(outlines[str(2 ** 45 + ids[0])]).bounds
    for p in outlines.values():
        a, b, c, d = p.bounds
        low_x, low_y, high_x, high_y = min(low_x, a), min(low_y, b), max(high_x, c), max(high_y, d)
    bounds = (low_x - hh.REACH, low_y - hh.REACH, high_x + hh.REACH, high_y + hh.REACH)
    shp, dbf = hh.checked_members(model, (MODEL_STEM + '.shp', MODEL_STEM + '.dbf'), expected)
    buildings = hh.model_buildings(hh.read_polygonz(shp, dbf, bounds))
    ground, points = hh.lidar_ground(*hh.checked_members(ground_zip, (GROUND_LAZ,), expected), bounds)
    tree = STRtree([b.plan for b in buildings])
    east, north, pairs = hh.alignment(outlines.values(), buildings, tree)
    keys = list(outlines)
    rows = hh.survey_rows(keys, {k: True for k in keys}, outlines, buildings, ground, tree)
    return dict(about='Roof top above the median lidar ground on each OSM outline (top_m) and the lowest '
                      'and highest lidar ground under it. Columns as HillHeights/README.md. Row 1 is the corner; '
                      'rows 2–4 are the other three corner houses, for context only.',
                credit=['Datový podklad © IPR Praha. Budovy 3D, sheet Prah 7-2, CC BY 4.0.',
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
    text = json.dumps(result(args.model, args.ground), ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'heights.json'
    if args.check:
        same = target.read_text(encoding='utf-8') == text
        print('heights.json matches' if same else 'heights.json differs')
        return 0 if same else 1
    target.write_text(text, encoding='utf-8')
    print(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
