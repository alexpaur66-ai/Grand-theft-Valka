"""Refresh sources.json from the OpenStreetMap editing API (not run by the bake).

© OpenStreetMap contributors, ODbL 1.0. The snapshot keeps only the tags and
geometry that the Domovy layer reads or reports. Contributor names, business
contacts and house numbers are left out on purpose.

    python3 -I unity/Tools/Smichov/Domovy/snapshot.py --download /tmp/domovy-osm/map.xml
    python3 -I unity/Tools/Smichov/Domovy/snapshot.py /tmp/domovy-osm/map.xml

The first command saves the raw XML to a scratch path outside the repository.
The second writes sources.json from it. Review the diff before committing.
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

BBOX = (14.4018, 50.0679, 14.4040, 50.0692)
API = 'https://api.openstreetmap.org/api/0.6/map?bbox={},{},{},{}'
WAYS = {
    '30625501': ('complex', ('building', 'building:levels', 'roof:shape', 'name', 'wikidata')),
    '462553999': ('upper storey', ('building:part', 'building:levels')),
    '30625500': ('retaining wall', ('barrier', 'height')),
    '988089795': ('retaining wall', ('barrier', 'height')),
    '377460100': ('courtyard path', ('highway', 'surface')),
    '377460101': ('courtyard path', ('highway', 'surface')),
    '30636541': ('terminal roof', ('building', 'building:levels', 'layer')),
    '30636543': ('terminal roof', ('building', 'building:levels', 'layer')),
}
NODES = {
    '3808331000': ('main entrance', ('entrance',)),
    '13994521899': ('rising bollard', ('barrier', 'bollard')),
    '13994533923': ('rising bollard', ('barrier', 'bollard')),
    '338726882': ('lift gate', ('barrier', 'bicycle', 'foot')),
}


def point(lon, lat):
    x, z = xz(lon, lat)
    return [round(x, 2), round(z, 2)]


def build(root):
    nodes = {n.get('id'): n for n in root.iter('node')}
    tags = lambda e: {t.get('k'): t.get('v') for t in e.iter('tag')}
    out = {
        'source': '© OpenStreetMap contributors, api.openstreetmap.org/api/0.6/map',
        'license': 'https://opendatacommons.org/licenses/odbl/1-0/',
        'attribution': 'https://www.openstreetmap.org/copyright',
        'bbox': list(BBOX),
        'convention': '[east, north] metres from the route origin, data/projection.py',
        'ways': [], 'nodes': [],
    }
    for way in root.iter('way'):
        if way.get('id') not in WAYS:
            continue
        role, keep = WAYS[way.get('id')]
        refs = [nodes[r.get('ref')] for r in way.iter('nd')]
        found = tags(way)
        out['ways'].append(dict(
            id=int(way.get('id')), version=int(way.get('version')), role=role,
            tags={k: found[k] for k in keep if k in found},
            xz=[point(float(n.get('lon')), float(n.get('lat'))) for n in refs]))
    for node in root.iter('node'):
        if node.get('id') not in NODES:
            continue
        role, keep = NODES[node.get('id')]
        found = tags(node)
        out['nodes'].append(dict(
            id=int(node.get('id')), version=int(node.get('version')), role=role,
            tags={k: found[k] for k in keep if k in found},
            xz=point(float(node.get('lon')), float(node.get('lat')))))
    # Four address points on four streets share one conscription number.
    # Record only the count of streets, not the numbers themselves.
    streets = {tags(n).get('addr:street') for n in nodes.values()
               if tags(n).get('addr:conscriptionnumber') == '253'}
    out['shared_conscription_streets'] = sorted(s for s in streets if s)
    out['ways'].sort(key=lambda w: w['id'])
    out['nodes'].sort(key=lambda n: n['id'])
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    if args.download:
        with urllib.request.urlopen(API.format(*BBOX), timeout=60) as response:
            Path(args.xml).write_bytes(response.read())
        return
    root = ET.parse(args.xml).getroot()
    text = json.dumps(build(root), ensure_ascii=False, indent=1) + '\n'
    (HERE / 'sources.json').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
