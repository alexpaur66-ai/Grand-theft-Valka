"""Refresh the OpenStreetMap snapshot used by link.py (network; optional).

Writes osm-snapshot.json with the ways that make up the Franty Kocourka and
Pod Kesnerkou link plus their junction partners. Only ids, versions, edit
dates, tags and node coordinates are kept. Contributor names are dropped.
Data © OpenStreetMap contributors, ODbL 1.0.
"""
import datetime
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = 'https://api.openstreetmap.org/api/0.6'
WAYS = (4672714, 4672705, 24041224, 30624702, 531935380, 4672701, 27112529)
KEEP = ('highway', 'name', 'oneway', 'access', 'motor_vehicle', 'vehicle', 'motorcar', 'layer',
        'bridge', 'tunnel', 'service', 'surface', 'maxspeed', 'width', 'incline', 'crossing',
        'kerb', 'barrier')


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'gtv-drivelinks-survey'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return ET.fromstring(response.read())


def main(out=HERE / 'osm-snapshot.json'):
    ways, nodes = [], {}
    for way_id in WAYS:
        root = get(f'{API}/way/{way_id}/full')
        for n in root.iter('node'):
            tags = {t.get('k'): t.get('v') for t in n.iter('tag') if t.get('k') in KEEP}
            nodes[n.get('id')] = {'lon': float(n.get('lon')), 'lat': float(n.get('lat')), 'tags': tags}
        w = next(w for w in root.iter('way') if w.get('id') == str(way_id))
        ways.append({
            'id': way_id, 'version': int(w.get('version')), 'timestamp': w.get('timestamp'),
            'tags': {t.get('k'): t.get('v') for t in w.iter('tag') if t.get('k') in KEEP},
            'nodes': [int(nd.get('ref')) for nd in w.iter('nd')],
        })
    snapshot = {
        'source': API, 'accessed': datetime.date.today().isoformat(),
        'attribution': '© OpenStreetMap contributors', 'license': 'https://opendatacommons.org/licenses/odbl/1-0/',
        'ways': ways, 'nodes': {k: nodes[k] for k in sorted(nodes, key=int)},
    }
    Path(out).write_text(json.dumps(snapshot, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'wrote {out}: {len(ways)} ways, {len(nodes)} nodes')


if __name__ == '__main__':
    main(*sys.argv[1:])
