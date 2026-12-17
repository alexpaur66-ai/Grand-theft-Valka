"""Refresh evidence.json: mapped features beside the Franty Kocourka link (network; optional).

Reads one OpenStreetMap API map call around the #248 link and keeps only
public street features and outlines within reach of the link centreline.
Contributor names, changeset ids and every addr:* tag are dropped.
Data © OpenStreetMap contributors, ODbL 1.0.

  python3 fetch_osm.py            # writes evidence.json
"""
import csv
import datetime
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'data'))
from projection import xz  # noqa: E402

API = 'https://api.openstreetmap.org/api/0.6'
BBOX = (14.3980, 50.0570, 14.4052, 50.0616)
NODE_REACH = 40.0   # metres from the link centreline
WAY_REACH = 25.0
# Public features only. No addr:*, names of people, operators or contact tags.
NODE_KEYS = ('highway', 'amenity', 'barrier', 'natural', 'man_made', 'traffic_sign', 'street_lamp',
             'lamp_type', 'light:method', 'crossing', 'kerb', 'tactile_paving', 'bench', 'bin',
             'shelter', 'lit', 'public_transport', 'bus', 'local_ref', 'ref:PID', 'name', 'access',
             'foot', 'motor_vehicle', 'entrance', 'leaf_type', 'species', 'genus', 'historic',
             'backrest', 'material')
WAY_KEYS = ('highway', 'footway', 'name', 'lit', 'surface', 'barrier', 'landuse', 'natural',
            'leaf_type', 'building', 'amenity', 'parking', 'access', 'foot', 'handrail', 'incline',
            'step_count', 'oneway', 'motor_vehicle', 'maxspeed', 'maxspeed:type', 'width', 'height',
            'sidewalk', 'sidewalk:left', 'sidewalk:right', 'sidewalk:both', 'man_made')
INTEREST = ('highway', 'amenity', 'barrier', 'natural', 'man_made', 'traffic_sign', 'street_lamp',
            'entrance', 'historic', 'landuse', 'building', 'lit')


def link():
    with open(HERE / 'fixture/link-path.csv', newline='') as f:
        return LineString([(float(r['x']), float(r['z'])) for r in csv.DictReader(f)])


def fetch():
    url = f'{API}/map?bbox=' + ','.join(f'{v:.4f}' for v in BBOX)
    request = urllib.request.Request(url, headers={'User-Agent': 'gtv-linkfurniture-survey'})
    with urllib.request.urlopen(request, timeout=90) as response:
        return ET.fromstring(response.read())


def evidence(root, line):
    lonlat = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
    nodes, ways = [], []
    for e in root:
        tags = {t.get('k'): t.get('v') for t in e.iter('tag')}
        if not any(k in tags for k in INTEREST):
            continue
        if e.tag == 'node':
            x, z = xz(*lonlat[e.get('id')])
            p = Point(x, z)
            if line.distance(p) > NODE_REACH:
                continue
            nodes.append({'id': int(e.get('id')), 'version': int(e.get('version')),
                          'timestamp': e.get('timestamp'), 'lon': lonlat[e.get('id')][0],
                          'lat': lonlat[e.get('id')][1], 'x': round(x, 3), 'z': round(z, 3),
                          's': round(line.project(p), 2), 'offset': round(line.distance(p), 2),
                          'tags': {k: v for k, v in tags.items() if k in NODE_KEYS}})
        elif e.tag == 'way':
            refs = [nd.get('ref') for nd in e.iter('nd')]
            pts = [xz(*lonlat[r]) for r in refs if r in lonlat]
            if len(pts) < 2:
                continue
            closed = refs[0] == refs[-1] and len(pts) > 3
            geom = Polygon(pts) if closed else LineString(pts)
            if line.distance(geom) > WAY_REACH:
                continue
            ways.append({'id': int(e.get('id')), 'version': int(e.get('version')),
                         'timestamp': e.get('timestamp'), 'closed': closed,
                         'distance': round(line.distance(geom), 2),
                         'xz': [[round(x, 3), round(z, 3)] for x, z in pts],
                         'tags': {k: v for k, v in tags.items() if k in WAY_KEYS}})
    nodes.sort(key=lambda n: n['id'])
    ways.sort(key=lambda w: w['id'])
    return nodes, ways


def main(out=HERE / 'evidence.json'):
    nodes, ways = evidence(fetch(), link())
    doc = {'source': API + '/map', 'bbox': BBOX, 'accessed': datetime.date.today().isoformat(),
           'attribution': '© OpenStreetMap contributors',
           'license': 'https://opendatacommons.org/licenses/odbl/1-0/',
           'reach_m': {'node': NODE_REACH, 'way': WAY_REACH},
           'nodes': [n for n in nodes if n['tags']], 'ways': ways}
    Path(out).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'wrote {out}: {len(doc["nodes"])} nodes, {len(ways)} ways')


if __name__ == '__main__':
    main(*sys.argv[1:])
