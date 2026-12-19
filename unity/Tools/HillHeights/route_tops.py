"""Roof tops above lidar ground for the route-facing houses on Plzeňská and Radlická. Offline, no network.

The same rules as hill_heights.py, on model sheet Prah 7-2 and lidar sheet PRAH72, which hold the whole
route before Křížová. The targets are listed in route-targets.csv. The table this script writes is adapted
from IPR Praha, Budovy 3D (data base © IPR Praha, CC BY 4.0) and ČÚZK, 2026, ZABAGED® DMR 5G (CC BY 4.0).
A row is a lead from two overlapping maps. It does not verify a house, a façade or a floor count.

    python3 -I unity/Tools/HillHeights/route_tops.py --model /path/BD3_Prah_7-2_shp.zip --ground /path/PRAH72.zip --check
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
sys.path.insert(0, str(HERE))
import hill_heights as hh  # noqa: E402  (same folder)

MODEL_ZIP, MODEL_STEM = 'BD3_Prah_7-2_shp.zip', 'BD3_Prah72'
GROUND_ZIP, GROUND_LAZ = 'PRAH72.zip', 'PRAH72.laz'
# Data box of sheet Prah 7-2 in EPSG:5514, read from the shapefile header. Used as a guard only.
SHEET = (-745022.134, -1046018.065, -742479.105, -1043921.384)
TABLE = HERE / 'route-tops.csv'
HEADER = (
    '# Building heights adapted from IPR Praha • Budovy 3D • data base © IPR Praha • CC BY 4.0. '
    'IPR Prague data source. Datový podklad © IPR Praha. Sheet Prah 7-2, file dated 2023-04-06. '
    'https://opendata.geoportalpraha.cz/maps/7e6316e95cfe4f36ae06bbfb687bf34b',
    '# Ground adapted from ČÚZK, 2026 • ZABAGED® DMR 5G • CC BY 4.0. Sheet PRAH72, S-JTSK / Bpv, '
    'release 19 January 2026. https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml',
    hh.HEADER[2],
    hh.HEADER[3],
    '# Targets from route-targets.csv. They are not in Survey/Evidence, so no deleted-way check ran.',
)


def targets(repo):
    lines = (HERE / 'route-targets.csv').read_text(encoding='utf-8').splitlines()
    ids = [row['id'] for row in csv.DictReader(line for line in lines if not line.startswith('#'))]
    hh.check(len(ids) == len(set(ids)), 'Duplicate route target')
    outlines = {}
    for record in json.loads((Path(repo) / 'unity/Tools/Smichov/data/buildings.json').read_text(encoding='utf-8')):
        outlines[record['id']] = Polygon(hh.to_czech(record['outline']), [hh.to_czech(r) for r in record['holes']])
    for key in ids:
        hh.check(key in outlines, f'Route target {key} lacks an outline')
        low_x, low_y, high_x, high_y = outlines[key].bounds
        hh.check(low_x > SHEET[0] + hh.EDGE and low_y > SHEET[1] + hh.EDGE and high_x < SHEET[2] - hh.EDGE
                 and high_y < SHEET[3] - hh.EDGE, f'Route target {key} is too close to the sheet edge')
    return ids, outlines


def table_text(rows):
    hh_header = hh.HEADER
    try:
        hh.HEADER = HEADER
        return hh.table_text(rows)
    finally:
        hh.HEADER = hh_header


def read_table(text):
    lines = text.splitlines()
    hh.check(tuple(lines[:len(HEADER)]) == HEADER, f'Check the source credits and method in {TABLE.name}')
    reader = csv.DictReader(lines[len(HEADER):])
    hh.check(tuple(reader.fieldnames or ()) == hh.COLUMNS, f'Unexpected columns in {TABLE.name}')
    return list(reader)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--repo', type=Path, default=HERE.parents[2], help='Grand-theft-Valka checkout')
    parser.add_argument('--model', type=Path, required=True, help=f'Local copy of {MODEL_ZIP}')
    parser.add_argument('--ground', type=Path, required=True, help=f'Local copy of {GROUND_ZIP}')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--out', type=Path, help='New CSV to write. An existing file is never replaced')
    group.add_argument('--check', action='store_true', help=f'Compare with {TABLE.name} beside this script')
    args = parser.parse_args(argv)
    try:
        if args.check:
            baseline = read_table(TABLE.read_text(encoding='utf-8'))
        expected = hh.manifest(HERE / 'route-sha256.txt')
        ids, outlines = targets(args.repo)
        low_x, low_y, high_x, high_y = union_all([outlines[key] for key in ids]).bounds
        bounds = (low_x - hh.REACH, low_y - hh.REACH, high_x + hh.REACH, high_y + hh.REACH)
        shp, dbf = hh.checked_members(args.model, (MODEL_STEM + '.shp', MODEL_STEM + '.dbf'), expected)
        buildings = hh.model_buildings(hh.read_polygonz(shp, dbf, bounds))
        ground, points = hh.lidar_ground(*hh.checked_members(args.ground, (GROUND_LAZ,), expected), bounds)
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
