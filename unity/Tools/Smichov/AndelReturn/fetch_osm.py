"""Clip OpenStreetMap API extracts to the street graph this study routes on.

Raw extracts (not committed), retrieved 2026-12-17 07:47 UTC:
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0650,14.4130,50.0700
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0700,14.4130,50.0750

Keeps every highway way that a car, bus or tram could use, the restriction
relations, and only an allowlist of tags. User names, changeset ids,
timestamps and every other tag are dropped.

  python3 -I fetch_osm.py south.osm north.osm   # writes osm-snapshot.json

Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
BBOXES = ((14.4040, 50.0650, 14.4130, 50.0700), (14.4040, 50.0700, 14.4130, 50.0750))
RETRIEVED = '2026-12-17T07:47Z'
ROAD = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential',
        'living_street', 'service', 'busway', 'motorway_link', 'trunk_link', 'primary_link',
        'secondary_link', 'tertiary_link', 'road'}
KEEP = ('highway', 'name', 'oneway', 'oneway:bus', 'oneway:psv', 'junction', 'access', 'vehicle',
        'motor_vehicle', 'motorcar', 'bus', 'psv', 'service', 'surface', 'maxspeed', 'lanes',
        'maxheight', 'tunnel', 'bridge', 'layer', 'area')
REL_KEEP = ('type', 'restriction', 'restriction:motorcar', 'except')


def clip(roots):
    nodes, ways, rels = {}, {}, {}
    for root in roots:
        for n in root.iter('node'):
            nodes[n.get('id')] = (float(n.get('lon')), float(n.get('lat')))
        for w in root.iter('way'):
            tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
            if tags.get('highway') in ROAD and tags.get('area') != 'yes':
                ways[int(w.get('id'))] = {
                    'id': int(w.get('id')), 'version': int(w.get('version')),
                    'tags': {k: tags[k] for k in KEEP if k in tags},
                    'nodes': [int(n.get('ref')) for n in w.iter('nd')]}
        for r in root.iter('relation'):
            tags = {t.get('k'): t.get('v') for t in r.iter('tag')}
            if tags.get('type') == 'restriction':
                rels[int(r.get('id'))] = {
                    'id': int(r.get('id')), 'version': int(r.get('version')),
                    'tags': {k: tags[k] for k in REL_KEEP if k in tags},
                    'members': [[m.get('type'), int(m.get('ref')), m.get('role')] for m in r.iter('member')]}
    used = {r for w in ways.values() for r in w['nodes']}
    missing = sorted(r for r in used if str(r) not in nodes)
    if missing:
        raise ValueError(f'{len(missing)} way nodes missing from the extracts')
    road_ids = set(ways)
    rels = {k: v for k, v in rels.items()
            if any(t == 'way' and ref in road_ids for t, ref, _ in v['members'])}
    return {
        'sources': ['https://api.openstreetmap.org/api/0.6/map?bbox=' + ','.join(f'{v:.4f}' for v in b)
                    for b in BBOXES],
        'retrieved': RETRIEVED,
        'licence': 'Map data (c) OpenStreetMap contributors, ODbL 1.0',
        'ways': [ways[k] for k in sorted(ways)],
        'restrictions': [rels[k] for k in sorted(rels)],
        'nodes': {str(r): [nodes[str(r)][0], nodes[str(r)][1]] for r in sorted(used)},
    }


if __name__ == '__main__':
    snap = clip([ET.parse(p).getroot() for p in sys.argv[1:]])
    (HERE / 'osm-snapshot.json').write_text(json.dumps(snap, ensure_ascii=False, separators=(',', ':')) + '\n',
                                            encoding='utf-8')
    print(len(snap['ways']), 'ways', len(snap['restrictions']), 'restrictions', len(snap['nodes']), 'nodes')
