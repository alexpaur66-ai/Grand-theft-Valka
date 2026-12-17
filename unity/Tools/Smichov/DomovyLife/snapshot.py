"""Refresh sources.json from the OpenStreetMap editing API (not run by the bake).

© OpenStreetMap contributors, ODbL 1.0. Keeps only the tags this pass reads
or reports. Contributor names, business names, contacts and personal names
are left out on purpose.

    python3 -I unity/Tools/Smichov/DomovyLife/snapshot.py --download /tmp/domovy-life-osm/map.xml
    python3 -I unity/Tools/Smichov/DomovyLife/snapshot.py /tmp/domovy-life-osm/map.xml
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
NODES = {
    '938281565': ('recycling', ('amenity', 'location', 'recycling_type', 'recycling:paper', 'recycling:cardboard',
                                'recycling:plastic', 'recycling:plastic_bottles', 'recycling:plastic_packaging',
                                'recycling:PET', 'recycling:glass', 'recycling:glass_bottles', 'recycling:cans',
                                'recycling:beverage_cartons', 'opening_hours', 'wheelchair')),
    '25675275': ('bus stop W', ('highway', 'public_transport', 'bench', 'bin', 'shelter', 'kerb', 'local_ref')),
    '1119424623': ('E2 entrance', ('railway', 'name')),
}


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
    nodes = []
    for n in root.iter('node'):
        if n.get('id') not in NODES:
            continue
        role, keep = NODES[n.get('id')]
        tags = {t.get('k'): t.get('v') for t in n.iter('tag')}
        x, z = xz(float(n.get('lon')), float(n.get('lat')))
        nodes.append(dict(id=int(n.get('id')), role=role, version=int(n.get('version')),
                          timestamp=n.get('timestamp')[:10], xz=[round(x, 3), round(z, 3)],
                          tags={k: tags[k] for k in keep if k in tags}))
    nodes.sort(key=lambda f: f['id'])
    data = dict(source='https://api.openstreetmap.org/api/0.6/map?bbox=' + ','.join(map(str, BBOX)),
                licence='© OpenStreetMap contributors, ODbL 1.0', nodes=nodes)
    (HERE / 'sources.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
