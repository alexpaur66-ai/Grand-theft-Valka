"""Clip the OSM API extract to the corner (tasks 458–460).

Input: an OSM API 0.6 /map download for bbox 14.4078,50.0700,14.4098,50.0714
(untrusted; run with python3 -I). Keeps buildings, highways and address points
within 45 m of junction node 25675241 (Svornosti × Jindřicha Plachty), with an
allowlist of tags only: no user, changeset or version fields.

Map data © OpenStreetMap contributors, ODbL 1.0.
"""
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
JUNCTION = 25675241
KEEP = {'building', 'building:levels', 'building:flats', 'roof:shape', 'roof:levels', 'start_date',
        'highway', 'name', 'oneway', 'surface', 'width', 'sidewalk', 'access', 'lanes',
        'addr:street', 'addr:housenumber', 'addr:conscriptionnumber', 'shop', 'amenity', 'office',
        'craft', 'healthcare', 'leisure', 'tourism'}
RADIUS = 45.0


def clip(path):
    root = ET.parse(path).getroot()
    nodes = {int(n.get('id')): (float(n.get('lon')), float(n.get('lat')), n) for n in root.iter('node')}
    lon0, lat0, _ = nodes[JUNCTION]

    def metres(lon, lat):
        return math.hypot((lon - lon0) * 71590, (lat - lat0) * 111230)

    ways, used = [], set()
    for w in root.iter('way'):
        tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
        if 'building' not in tags and 'highway' not in tags:
            continue
        refs = [int(r.get('ref')) for r in w.iter('nd')]
        if any(r not in nodes for r in refs):
            continue
        if min(metres(*nodes[r][:2]) for r in refs) > RADIUS:
            continue
        ways.append(dict(id=int(w.get('id')), tags={k: v for k, v in sorted(tags.items()) if k in KEEP},
                         nodes=refs))
        used.update(refs)
    points = []
    for key, (lon, lat, n) in nodes.items():
        tags = {t.get('k'): t.get('v') for t in n.iter('tag')}
        kept = {k: v for k, v in sorted(tags.items()) if k in KEEP}
        if kept and metres(lon, lat) <= RADIUS:
            points.append(dict(id=key, lon=lon, lat=lat, tags=kept))
    return dict(source='https://api.openstreetmap.org/api/0.6/map?bbox=14.4078,50.0700,14.4098,50.0714',
                retrieved='2026-12-17T08:10Z', licence='© OpenStreetMap contributors, ODbL 1.0',
                junction=JUNCTION,
                nodes={str(k): [nodes[k][0], nodes[k][1]] for k in sorted(used | {JUNCTION})},
                ways=sorted(ways, key=lambda w: w['id']), points=sorted(points, key=lambda p: p['id']))


if __name__ == '__main__':
    data = clip(sys.argv[1])
    (HERE / 'osm-snapshot.json').write_text(json.dumps(data, ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
    print(len(data['ways']), 'ways', len(data['points']), 'points')
