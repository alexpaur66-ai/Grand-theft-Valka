"""Refresh sources.json from the OpenStreetMap editing API (not run by the bake).

© OpenStreetMap contributors, ODbL 1.0. The snapshot keeps only the tags and
geometry that the public-edge pass reads or reports. Contributor names,
business names, contacts and house numbers are left out on purpose.

    python3 -I unity/Tools/Smichov/DomovyEdge/snapshot.py --download /tmp/domovy-edge-osm/map.xml
    python3 -I unity/Tools/Smichov/DomovyEdge/snapshot.py /tmp/domovy-edge-osm/map.xml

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

BBOX = (14.4015, 50.0678, 14.4042, 50.0694)
API = 'https://api.openstreetmap.org/api/0.6/map?bbox={},{},{},{}'
WAYS = {
    '30625500': ('E1 stairhead wall', ('barrier', 'height', 'source')),
    '988089795': ('E2 stairhead wall', ('barrier', 'height', 'source')),
    '374521959': ('E1 steps', ('highway', 'step_count', 'handrail', 'tactile_paving', 'tunnel', 'level')),
    '374521962': ('E2 steps', ('highway', 'step_count', 'handrail', 'covered', 'tunnel', 'level')),
    '375041027': ('E1 approach', ('highway', 'footway', 'surface')),
    '141693320': ('Stroupežnického sidewalk', ('highway', 'footway', 'surface')),
    '141693321': ('Za Ženskými domovy sidewalk', ('highway', 'footway', 'surface')),
    '620358075': ('Ostrovského sidewalk', ('highway', 'footway', 'surface')),
    '377460100': ('courtyard path', ('highway', 'surface')),
    '377460101': ('courtyard path', ('highway', 'surface')),
    '318903039': ('north court green', ('landuse',)),
    '30625498': ('south drive', ('highway', 'service', 'access', 'surface')),
    '779837366': ('south court parking', ('amenity', 'parking', 'access', 'capacity', 'surface')),
    '97540686': ('Stroupežnického', ('highway', 'name')),
}
NODES = {
    '1119424644': ('E1 subway entrance', ('railway', 'name', 'wheelchair')),
    '1119424623': ('E2 subway entrance', ('railway', 'name', 'wheelchair')),
    '2499135997': ('bicycle parking', ('amenity', 'bicycle_parking', 'capacity', 'covered')),
    '338726882': ('lift gate', ('barrier', 'bicycle', 'foot')),
    '3808331000': ('main entrance', ('entrance',)),
    '13994521899': ('rising bollard', ('barrier', 'bollard')),
    '13994533923': ('rising bollard', ('barrier', 'bollard')),
    '3808331006': ('court artwork', ('tourism', 'artwork_type')),
    '3808331008': ('court artwork', ('tourism', 'artwork_type')),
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
        'retrieved': '2026-12-16',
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
            id=int(way.get('id')), version=int(way.get('version')), edited=way.get('timestamp')[:10],
            role=role, tags={k: found[k] for k in keep if k in found},
            xz=[point(float(n.get('lon')), float(n.get('lat'))) for n in refs]))
    for node in root.iter('node'):
        if node.get('id') not in NODES:
            continue
        role, keep = NODES[node.get('id')]
        found = tags(node)
        out['nodes'].append(dict(
            id=int(node.get('id')), version=int(node.get('version')), edited=node.get('timestamp')[:10],
            role=role, tags={k: found[k] for k in keep if k in found},
            xz=point(float(node.get('lon')), float(node.get('lat')))))
    out['ways'].sort(key=lambda w: w['id'])
    out['nodes'].sort(key=lambda n: n['id'])
    missing = set(WAYS) | set(NODES)
    missing -= {str(f['id']) for f in out['ways'] + out['nodes']}
    if missing:
        raise SystemExit('Missing from the extract: ' + ', '.join(sorted(missing)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xml')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    if args.download:
        Path(args.xml).parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(API.format(*BBOX), timeout=60) as response:
            Path(args.xml).write_bytes(response.read())
        return
    root = ET.parse(args.xml).getroot()
    text = json.dumps(build(root), ensure_ascii=False, indent=1) + '\n'
    (HERE / 'sources.json').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
