"""Refresh sources.json from the OpenStreetMap editing API (not run by the bake).

© OpenStreetMap contributors, ODbL 1.0. Keeps only the objects and tags read
or reported here. Contributor names, business names, brands and contacts are
left out on purpose.

    python3 -I unity/Tools/Smichov/RadlickaEdge/snapshot.py --download /tmp/radlicka-edge-osm/map.xml
    python3 -I unity/Tools/Smichov/RadlickaEdge/snapshot.py /tmp/radlicka-edge-osm/map.xml
"""
import argparse
import json
from pathlib import Path
import sys
import urllib.request
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'data'))
from projection import xz  # noqa: E402

BBOX = (14.4012, 50.0676, 14.4032, 50.0693)
API = 'https://api.openstreetmap.org/api/0.6/map?bbox={},{},{},{}'
KEEP = ('amenity', 'highway', 'footway', 'surface', 'landuse', 'power', 'backrest', 'armrest', 'barrier',
        'entrance', 'natural', 'building', 'building:levels', 'parcel_locker:type', 'vending', 'lit')
WAYS = {'318903077': 'lawn O1', '141693321': 'Radlicka sidewalk', '30625501': 'complex'}
NODES = {'13994521897': 'bench', '13994533902': 'bench', '13994533907': 'bench',
         '13994533905': 'waste basket', '13173129272': 'street lamp', '13173129273': 'catenary mast',
         '12071914369': 'parcel locker', '12071914370': 'parcel locker', '12071914371': 'parcel locker',
         '13994533913': 'vending cabinet'}
AREA = (-140, -430, -100, -355)   # x0, z0, x1, z1: entrances, steps or trees mapped here are listed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    if args.download:
        Path(args.xml).parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(API.format(*BBOX), timeout=60) as r:
            Path(args.xml).write_bytes(r.read())
        return
    root = ET.parse(args.xml).getroot()
    where, nodes, ways, absent = {}, [], [], []
    for n in root.iter('node'):
        x, z = xz(float(n.get('lon')), float(n.get('lat')))
        where[n.get('id')] = (round(x, 3), round(z, 3))
        tags = {t.get('k'): t.get('v') for t in n.iter('tag')}
        if n.get('id') in NODES:
            nodes.append(dict(id=int(n.get('id')), role=NODES[n.get('id')], version=int(n.get('version')),
                              timestamp=n.get('timestamp')[:10], xz=list(where[n.get('id')]),
                              tags={k: tags[k] for k in KEEP if k in tags}))
        elif AREA[0] < x < AREA[2] and AREA[1] < z < AREA[3] and (
                'entrance' in tags or tags.get('natural') == 'tree' or tags.get('highway') == 'steps'):
            absent.append(int(n.get('id')))
    for w in root.iter('way'):
        tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
        if w.get('id') in WAYS:
            ways.append(dict(id=int(w.get('id')), role=WAYS[w.get('id')], version=int(w.get('version')),
                             timestamp=w.get('timestamp')[:10], tags={k: tags[k] for k in KEEP if k in tags},
                             xz=[list(where[nd.get('ref')]) for nd in w.iter('nd')]))
    nodes.sort(key=lambda f: f['id'])
    ways.sort(key=lambda f: f['id'])
    data = dict(source='https://api.openstreetmap.org/api/0.6/map?bbox=' + ','.join(map(str, BBOX)),
                licence='© OpenStreetMap contributors, ODbL 1.0', retrieved='2026-12-17',
                entrances_steps_trees_in_area=sorted(absent), nodes=nodes, ways=ways)
    (HERE / 'sources.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
