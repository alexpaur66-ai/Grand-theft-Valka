"""Download the city tree register snapshot that extract.py reads.

Points of IPR Praha "Sdílená data o zeleni - vegetační prvky - body" with
kod_vp 71 (tree) inside the box below, written as ipr-trees.csv sorted by
objectid. The layer is live: a new download will not match the SHA-256 in
sha256.txt. Update the pin and rerun extract.py and bake.py together.

python3 -I unity/Tools/OuterStreets/fetch_trees.py ipr-trees.csv
"""
import argparse
import csv
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request

LAYER = 'https://mp.iprpraha.cz/arcgis/rest/services/Hosted/OPK_CUR_OPK_SMZ_VP_B/FeatureServer/0/query'
BOX = {'xmin': 14.3850, 'ymin': 50.0440, 'xmax': 14.4215, 'ymax': 50.0822, 'spatialReference': {'wkid': 4326}}
PAGE = 2000


def page(offset):
    query = urllib.parse.urlencode({
        'where': 'kod_vp=71', 'geometry': json.dumps(BOX), 'geometryType': 'esriGeometryEnvelope',
        'inSR': 4326, 'spatialRel': 'esriSpatialRelIntersects',
        'outFields': 'objectid,id_strom,kod_vp,kod_sprav,aktualizace', 'outSR': 4326,
        'orderByFields': 'objectid', 'resultOffset': offset, 'resultRecordCount': PAGE, 'f': 'geojson'})
    with urllib.request.urlopen(LAYER + '?' + query, timeout=120) as response:
        return json.load(response)['features']


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    rows, offset = [], 0
    while True:
        features = page(offset)
        for f in features:
            p = f['properties']
            for x, y in f['geometry']['coordinates']:
                rows.append((p['objectid'], p['id_strom'] or '', p['kod_vp'], p['kod_sprav'], p['aktualizace'],
                             f'{x:.7f}', f'{y:.7f}'))
        if len(features) < PAGE:
            break
        offset += PAGE
        time.sleep(1)
    rows.sort()
    with args.output.open('w', encoding='utf-8', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['objectid', 'id_strom', 'kod_vp', 'kod_sprav', 'aktualizace_ms', 'lon', 'lat'])
        writer.writerows(rows)
    print(f'{len(rows)} trees')


if __name__ == '__main__':
    main()
