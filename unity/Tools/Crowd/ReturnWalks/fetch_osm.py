"""Clip OpenStreetMap API extracts to the buildings, shops and entrances beside the Anděl return.

Raw extracts (not committed), retrieved 2026-12-17 08:11 UTC, the same two boxes as
Smichov/AndelReturn (#324):
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0650,14.4130,50.0700
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0700,14.4130,50.0750

Keeps building outlines (closed ways tagged building=*), and nodes tagged shop,
amenity, entrance, highway=bus_stop / railway=tram_stop / public_transport,
amenity=parking*, with an allowlist of tag keys. Names, addresses, contact
details, user names, changeset ids and timestamps are dropped.

  python3 -I fetch_osm.py south.osm north.osm   # writes osm-buildings.json

Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
BBOXES = ((14.4040, 50.0650, 14.4130, 50.0700), (14.4040, 50.0700, 14.4130, 50.0750))
RETRIEVED = '2026-12-17T08:11Z'
BUILDING_KEEP = ('building', 'building:levels', 'building:part', 'layer', 'location')
NODE_KEEP = ('shop', 'amenity', 'entrance', 'door', 'highway', 'railway', 'public_transport',
             'covered', 'shelter', 'level', 'parking')
NODE_KINDS = ('shop', 'amenity', 'entrance', 'public_transport')


def interesting(tags):
    return (any(k in tags for k in NODE_KINDS) or tags.get('highway') == 'bus_stop'
            or tags.get('railway') == 'tram_stop')


def clip(roots):
    nodes, tagged, buildings = {}, {}, {}
    for root in roots:
        for n in root.iter('node'):
            nid = int(n.get('id'))
            nodes[nid] = (float(n.get('lon')), float(n.get('lat')))
            tags = {t.get('k'): t.get('v') for t in n.iter('tag')}
            if interesting(tags):
                tagged[nid] = {'id': nid, 'version': int(n.get('version')),
                               'tags': {k: tags[k] for k in NODE_KEEP if k in tags}}
        for w in root.iter('way'):
            tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
            refs = [int(n.get('ref')) for n in w.iter('nd')]
            if 'building' in tags and len(refs) >= 4 and refs[0] == refs[-1]:
                buildings[int(w.get('id'))] = {
                    'id': int(w.get('id')), 'version': int(w.get('version')),
                    'tags': {k: tags[k] for k in BUILDING_KEEP if k in tags}, 'nodes': refs}
    used = {r for b in buildings.values() for r in b['nodes']} | set(tagged)
    buildings = {k: b for k, b in buildings.items() if all(r in nodes for r in b['nodes'])}
    used = {r for b in buildings.values() for r in b['nodes']} | set(tagged)
    return {
        'sources': ['https://api.openstreetmap.org/api/0.6/map?bbox=' + ','.join(f'{v:.4f}' for v in b)
                    for b in BBOXES],
        'retrieved': RETRIEVED,
        'licence': 'Map data (c) OpenStreetMap contributors, ODbL 1.0',
        'buildings': [buildings[k] for k in sorted(buildings)],
        'points': [tagged[k] for k in sorted(tagged)],
        'nodes': {str(r): [nodes[r][0], nodes[r][1]] for r in sorted(used)},
    }


if __name__ == '__main__':
    snap = clip([ET.parse(p).getroot() for p in sys.argv[1:]])
    (HERE / 'osm-buildings.json').write_text(
        json.dumps(snap, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(len(snap['buildings']), 'buildings', len(snap['points']), 'points', len(snap['nodes']), 'nodes')
