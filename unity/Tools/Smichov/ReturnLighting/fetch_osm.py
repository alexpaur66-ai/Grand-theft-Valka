"""Clip lighting evidence along the Anděl return from two OpenStreetMap API extracts.

Raw extracts (not committed), retrieved 2026-12-17 08:33 UTC, the same two
boxes as #324's fetch_osm.py:
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0650,14.4130,50.0700
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0700,14.4130,50.0750

Keeps, within BUFFER m of the pinned route centreline: every
highway=street_lamp node and every entrance node (position and an allowlist
of tags), and the `lit` tag of every highway way. User names, changeset ids,
timestamps, addresses and all other tags are dropped.

  python3 -I fetch_osm.py south.osm north.osm   # writes osm-evidence.json

Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'data')]
from projection import xz  # noqa: E402
from shapely.geometry import LineString, Point  # noqa: E402
import pinned  # noqa: E402

RETRIEVED = '2026-12-17T08:33Z'
BUFFER = 40.0
LAMP_TAGS = ('highway', 'lamp_mount', 'light:method', 'light:count', 'support', 'ref')
DOOR_TAGS = ('entrance', 'door', 'wheelchair', 'level')


def main(paths):
    contract = json.loads(pinned.path('route', 'contract.json').read_text(encoding='utf-8'))
    line = LineString(contract['centreline_xz'])
    nodes, lamps, doors, lit = {}, [], [], []
    for p in paths:
        root = ET.parse(p).getroot()
        for n in root.iter('node'):
            x, z = xz(float(n.get('lon')), float(n.get('lat')))
            nodes[n.get('id')] = (x, z)
            tags = {t.get('k'): t.get('v') for t in n.iter('tag')}
            d = line.distance(Point(x, z))
            if d > BUFFER:
                continue
            row = {'id': int(n.get('id')), 'x': round(x, 3), 'z': round(z, 3),
                   'offset_m': round(d, 2), 's_m': round(line.project(Point(x, z)), 2)}
            if tags.get('highway') == 'street_lamp':
                lamps.append({**row, 'tags': {k: tags[k] for k in LAMP_TAGS if k in tags}})
            elif 'entrance' in tags:
                doors.append({**row, 'tags': {k: tags[k] for k in DOOR_TAGS if k in tags}})
        for w in root.iter('way'):
            tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
            if 'highway' not in tags:
                continue
            pts = [nodes[r.get('ref')] for r in w.iter('nd') if r.get('ref') in nodes]
            if len(pts) < 2 or LineString(pts).distance(line) > 3:
                continue
            lit.append({'id': int(w.get('id')), 'highway': tags['highway'],
                        'name': tags.get('name'), 'lit': tags.get('lit')})
    uniq = lambda rows: sorted({r['id']: r for r in rows}.values(), key=lambda r: r['id'])
    out = {'retrieved': RETRIEVED, 'route_pin': pinned.full_sha('route'),
           'licence': 'Map data (c) OpenStreetMap contributors, ODbL 1.0',
           'buffer_m': BUFFER, 'street_lamps': uniq(lamps), 'entrances': uniq(doors),
           'ways_touching_route': uniq(lit)}
    (HERE / 'osm-evidence.json').write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n',
                                            encoding='utf-8')
    print(len(out['street_lamps']), 'lamps', len(out['entrances']), 'entrances',
          len(out['ways_touching_route']), 'ways')


if __name__ == '__main__':
    main(sys.argv[1:])
