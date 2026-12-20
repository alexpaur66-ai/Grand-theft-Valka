"""Clip OpenStreetMap building outlines near the 652 m Anděl return (tasks 455–457).

Raw extracts (not committed), retrieved 2026-12-17 08:12 UTC, the same two boxes
as AndelReturn/fetch_osm.py:
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0650,14.4130,50.0700
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0700,14.4130,50.0750

Keeps closed `building=*` ways within REACH of the pinned centreline, in game
metres (+X east, +Z north, Smichov/data/projection.py). Only the tags in KEEP
survive: no names, addresses, contributors, changesets or timestamps.

  python3 -I fetch_osm.py south.osm north.osm   # writes osm-buildings.json

Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'data'))
from projection import xz  # noqa: E402

RETRIEVED = '2026-12-17T08:12Z'
REACH = 60.0
KEEP = ('building', 'building:levels', 'roof:shape', 'roof:levels', 'height', 'building:use')


def centreline():
    from shapely.geometry import shape
    data = json.loads((HERE / 'path.geojson').read_text(encoding='utf-8'))
    return next(shape(f['geometry']) for f in data['features'] if f['properties']['kind'] == 'centreline')


def clip(roots):
    from shapely.geometry import Polygon
    line = centreline()
    nodes, out = {}, {}
    for root in roots:
        for n in root.iter('node'):
            nodes[n.get('id')] = (float(n.get('lon')), float(n.get('lat')))
    for root in roots:
        for w in root.iter('way'):
            tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
            refs = [nd.get('ref') for nd in w.iter('nd')]
            if 'building' not in tags or len(refs) < 4 or refs[0] != refs[-1]:
                continue
            if any(r not in nodes for r in refs):
                continue
            pts = [tuple(round(v, 3) for v in xz(*nodes[r])) for r in refs]
            shape = Polygon(pts)
            if not shape.is_valid or shape.distance(line) > REACH:
                continue
            out[int(w.get('id'))] = dict(way=int(w.get('id')), tags={k: tags[k] for k in KEEP if k in tags},
                                         outline=[c for p in pts[:-1] for c in p])
    return [out[k] for k in sorted(out)]


def main(paths):
    roots = [ET.parse(p).getroot() for p in paths]
    rows = clip(roots)
    doc = dict(source='OpenStreetMap API 0.6 map extracts', retrieved=RETRIEVED,
               licence='© OpenStreetMap contributors, ODbL 1.0', reach_m=REACH, ways=rows)
    (HERE / 'osm-buildings.json').write_text(json.dumps(doc, ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
    print(f'{len(rows)} building ways within {REACH:.0f} m')


if __name__ == '__main__':
    main(sys.argv[1:])
