"""Refresh sources.json from the OpenStreetMap editing API (not run by the bake).

© OpenStreetMap contributors, ODbL 1.0. The snapshot keeps only the tags and
geometry this study reads. Contributor names, business and tenant names,
contacts, house numbers and level tags are left out on purpose.

    python3 -I unity/Tools/Smichov/DomovyThreshold/snapshot.py --download /tmp/domovy-threshold/map.json
    python3 -I unity/Tools/Smichov/DomovyThreshold/snapshot.py /tmp/domovy-threshold/map.json

The first command saves the raw JSON to a scratch path outside the repository.
The second writes sources.json from it. Review the diff before committing.
"""
import argparse
import datetime
import json
from pathlib import Path
import sys
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'data'))
from projection import xz  # noqa: E402

BBOX = (14.402162, 50.067779, 14.404261, 50.069038)
API = 'https://api.openstreetmap.org/api/0.6/map.json?bbox={},{},{},{}'
COMPLEX = 30625501
# Outline nodes at the ends of the Stroupežnického face that the study fits.
OUTLINE = {'338726937': 'east face, south corner', '338726939': 'east face, north corner'}
NODES = {
    '3808331000': ('main entrance', ('entrance',)),
    '296780035': ('Stroupežnického address point', ('addr:street', 'ref:ruian:addr', 'source:addr')),
    '296821454': ('Za Ženskými domovy address point', ('addr:street', 'ref:ruian:addr', 'source:addr')),
    '296720172': ('Ostrovského address point', ('addr:street', 'ref:ruian:addr', 'source:addr')),
    '296799176': ('Radlická address point', ('addr:street', 'ref:ruian:addr', 'source:addr')),
    '25675275': ('bus stop W', ('highway', 'public_transport', 'local_ref', 'kerb', 'lit')),
    '938281565': ('recycling point', ('amenity', 'recycling_type')),
    '1119424644': ('E1 subway entrance', ('railway', 'name', 'wheelchair')),
    '1119424623': ('E2 subway entrance', ('railway', 'name', 'wheelchair')),
}
WAY_TAGS = ('building', 'building:levels', 'roof:shape', 'name', 'ref:ruian:building', 'wikidata', 'source')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    path = Path(args.path)
    if args.download:
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(API.format(*BBOX), headers={'User-Agent': 'gtv-survey/1.0'})
        path.write_bytes(urllib.request.urlopen(request, timeout=60).read())
        return
    elements = json.loads(path.read_text(encoding='utf-8'))['elements']
    byid = {(e['type'], str(e['id'])): e for e in elements}
    nodes, extra = [], dict(OUTLINE)
    for ident, (role, keys) in {**NODES, **{k: (v, ()) for k, v in extra.items()}}.items():
        e = byid[('node', ident)]
        tags = {k: e['tags'][k] for k in keys if k in e.get('tags', {})}
        nodes.append(dict(id=int(ident), version=e['version'], edited=e['timestamp'][:10], role=role,
                          tags=tags, xz=[round(v, 3) for v in xz(e['lon'], e['lat'])]))
    way = byid[('way', str(COMPLEX))]
    out = dict(source='© OpenStreetMap contributors, api.openstreetmap.org/api/0.6/map',
               license='https://opendatacommons.org/licenses/odbl/1-0/',
               attribution='https://www.openstreetmap.org/copyright',
               retrieved=datetime.date.today().isoformat(), bbox=list(BBOX),
               convention='[east, north] metres from the route origin, data/projection.py',
               complex=dict(id=COMPLEX, version=way['version'], edited=way['timestamp'][:10],
                            tags={k: way['tags'][k] for k in WAY_TAGS if k in way['tags']},
                            entrances=sorted(int(n) for n in way['nodes']
                                             if 'entrance' in byid[('node', str(n))].get('tags', {}))),
               nodes=nodes)
    (HERE / 'sources.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
