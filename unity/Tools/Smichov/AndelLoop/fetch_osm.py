"""Clip an OpenStreetMap API extract to the ways this connection uses.

The raw extract came from
  https://api.openstreetmap.org/api/0.6/map?bbox=14.40440,50.07110,14.40800,50.07360
and is not committed. This keeps only the named highway ways, the building
outlines next to them and the turn restrictions on the two junction nodes.
User names, changeset ids and all other tags are dropped.

  python3 -I fetch_osm.py map.osm          # writes osm-snapshot.json

Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
BBOX = (14.40440, 50.07110, 14.40800, 50.07360)
# Ways read for the choice; the link itself uses the first four.
WAYS = (608944896, 4415017, 992638336, 992638337, 914751634,
        92678414, 106483723, 914751636, 914751635, 4415016, 4641269, 4890144)
JUNCTIONS = ('25675223', '4696980789', '4696829356', '237745342')
KEEP = ('highway', 'name', 'oneway', 'access', 'motor_vehicle', 'bus', 'psv',
        'railway', 'surface', 'maxspeed', 'lanes', 'sidewalk', 'maxheight', 'service')
BUILDING_NEAR = 25.0   # metres from any link node, in the plain lon/lat box below
LINK = (608944896, 4415017, 992638336, 992638337, 914751634)


def clip(root, retrieved):
    nodes = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
    ways, used = [], set()
    by_id = {int(w.get('id')): w for w in root.iter('way')}
    for wid in WAYS:
        w = by_id[wid]
        tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
        refs = [int(n.get('ref')) for n in w.iter('nd')]
        used.update(refs)
        ways.append({'id': wid, 'version': int(w.get('version')),
                     'tags': {k: tags[k] for k in KEEP if k in tags}, 'nodes': refs})
    link_pts = [nodes[str(r)] for w in ways if w['id'] in LINK for r in w['nodes']]
    lo = (min(p[0] for p in link_pts) - .0004, min(p[1] for p in link_pts) - .00025)
    hi = (max(p[0] for p in link_pts) + .0004, max(p[1] for p in link_pts) + .00025)
    buildings = []
    for w in root.iter('way'):
        tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
        if 'building' not in tags:
            continue
        refs = [int(n.get('ref')) for n in w.iter('nd')]
        pts = [nodes.get(str(r)) for r in refs]
        if None in pts or refs[0] != refs[-1]:
            continue
        if any(lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] for x, y in pts):
            used.update(refs)
            buildings.append({'id': int(w.get('id')), 'version': int(w.get('version')),
                              'tags': {'building': tags['building']}, 'nodes': refs})
    restrictions = []
    for rel in root.iter('relation'):
        tags = {t.get('k'): t.get('v') for t in rel.iter('tag')}
        if tags.get('type') != 'restriction':
            continue
        members = [(m.get('type'), m.get('ref'), m.get('role')) for m in rel.iter('member')]
        if any(t == 'node' and ref in JUNCTIONS for t, ref, _ in members):
            restrictions.append({'id': int(rel.get('id')), 'tags': tags, 'members': members})
    return {
        'source': 'https://api.openstreetmap.org/api/0.6/map?bbox=' + ','.join(f'{v:.5f}' for v in BBOX),
        'retrieved': retrieved,
        'licence': 'Map data (c) OpenStreetMap contributors, ODbL 1.0',
        'ways': ways,
        'buildings': sorted(buildings, key=lambda b: b['id']),
        'restrictions_at_junctions': restrictions,
        'nodes': {str(r): {'lon': nodes[str(r)][0], 'lat': nodes[str(r)][1]} for r in sorted(used)},
    }


if __name__ == '__main__':
    root = ET.parse(sys.argv[1]).getroot()
    snap = clip(root, sys.argv[2] if len(sys.argv) > 2 else '2026-12-17T07:27Z')
    (HERE / 'osm-snapshot.json').write_text(json.dumps(snap, ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
    print(len(snap['ways']), 'ways', len(snap['buildings']), 'buildings',
          len(snap['restrictions_at_junctions']), 'restrictions', len(snap['nodes']), 'nodes')
