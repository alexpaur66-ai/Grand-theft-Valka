"""Roof tops above lidar ground for the edge houses of edge-houses.json. Offline, no network.

The same rules as ../../HillHeights/hill_heights.py, on model sheet Prah 7-3 and lidar sheet PRAH73
(../../HillHeights/sha256.txt). The table this script writes is adapted from IPR Praha, Budovy 3D
(data base © IPR Praha, CC BY 4.0) and ČÚZK, 2026, ZABAGED® DMR 5G (CC BY 4.0). A row is a lead from two
overlapping maps. It does not verify a house, a façade or a floor count.

    python3 -I unity/Tools/Smichov/EdgeHouses/edge_tops.py --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --check
    python3 -I unity/Tools/Smichov/EdgeHouses/edge_tops.py --model ... --ground ... --out /path/new.csv
"""
import argparse
import csv
import json
import sys
import zipfile
from pathlib import Path

from shapely import STRtree, union_all
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
HILL = HERE.parents[1] / 'HillHeights'
sys.path.insert(0, str(HILL))
import hill_heights as hh  # noqa: E402

TABLE = HERE / 'edge-tops.csv'
HEADER = hh.HEADER[:4] + (
    '# Targets are the records of edge-houses.json (OSM outlines of 2026-12-19). No deleted-way check ran for them.',
)


def targets():
    outlines = {}
    for record in json.loads((HERE / 'edge-houses.json').read_text(encoding='utf-8')):
        flat = record['outline']
        outlines[record['id']] = Polygon(hh.to_czech(list(zip(flat[::2], flat[1::2]))))
    for key, shape in outlines.items():
        low_x, low_y, high_x, high_y = shape.bounds
        hh.check(low_x > hh.SHEET[0] + hh.EDGE and low_y > hh.SHEET[1] + hh.EDGE and high_x < hh.SHEET[2] - hh.EDGE
                 and high_y < hh.SHEET[3] - hh.EDGE, f'Edge house {key} is too close to the sheet edge')
    return sorted(outlines), outlines


def table_text(rows):
    saved = hh.HEADER
    try:
        hh.HEADER = HEADER
        return hh.table_text(rows)
    finally:
        hh.HEADER = saved


def read_table(text):
    lines = text.splitlines()
    hh.check(tuple(lines[:len(HEADER)]) == HEADER, f'Check the source credits and method in {TABLE.name}')
    reader = csv.DictReader(lines[len(HEADER):])
    hh.check(tuple(reader.fieldnames or ()) == hh.COLUMNS, f'Unexpected columns in {TABLE.name}')
    return list(reader)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--model', type=Path, required=True, help=f'Local copy of {hh.MODEL_ZIP}')
    parser.add_argument('--ground', type=Path, required=True, help=f'Local copy of {hh.GROUND_ZIP}')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--out', type=Path, help='New CSV to write. An existing file is never replaced')
    group.add_argument('--check', action='store_true', help=f'Compare with {TABLE.name} beside this script')
    args = parser.parse_args(argv)
    try:
        if args.check:
            baseline = read_table(TABLE.read_text(encoding='utf-8'))
        expected = hh.manifest(HILL / 'sha256.txt')
        ids, outlines = targets()
        low_x, low_y, high_x, high_y = union_all([outlines[key] for key in ids]).bounds
        bounds = (low_x - hh.REACH, low_y - hh.REACH, high_x + hh.REACH, high_y + hh.REACH)
        shp, dbf = hh.checked_members(args.model, (hh.MODEL_STEM + '.shp', hh.MODEL_STEM + '.dbf'), expected)
        buildings = hh.model_buildings(hh.read_polygonz(shp, dbf, bounds))
        ground, points = hh.lidar_ground(*hh.checked_members(args.ground, (hh.GROUND_LAZ,), expected), bounds)
        tree = STRtree([b.plan for b in buildings])
        east, north, pairs = hh.alignment([outlines[key] for key in ids], buildings, tree)
        rows = hh.survey_rows(ids, {key: True for key in ids}, outlines, buildings, ground, tree)
        if args.check:
            problems = hh.differences(baseline, rows)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.error(str(error))
    print(f'{len(buildings)} model buildings and {points} lidar points around the targets')
    print(f'Model footprints sit {east:+.2f} m east and {north:+.2f} m north of the outlines, median of {pairs} pairs')
    print('\n'.join(hh.summary(rows)))
    if args.check:
        print('\n'.join(problems) if problems else f'{TABLE.name} matches')
        return 1 if problems else 0
    with args.out.open('x', encoding='utf-8', newline='') as output:
        output.write(table_text(rows))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
