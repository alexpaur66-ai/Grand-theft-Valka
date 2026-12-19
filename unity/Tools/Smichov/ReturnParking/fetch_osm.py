"""Refresh osm-parking.json: parking evidence around the AndelReturn route.

Reads the two OpenStreetMap API map boxes used by AndelReturn (#324) and keeps
only what this packet uses: every amenity=parking area and every highway=service
way within 12 m of the route centreline, the seven route ways, and the nodes
they reference. Data (c) OpenStreetMap contributors, ODbL 1.0.

    python3 -I unity/Tools/Smichov/ReturnParking/fetch_osm.py [--from DIR]

--from DIR reads map_*.json files saved earlier instead of the network.
"""
import argparse
import glob
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'data')]
from pinned import pinned_json  # noqa: E402
from projection import xz  # noqa: E402
from shapely.geometry import LineString, Polygon  # noqa: E402

BOXES = ['14.4040,50.0650,14.4130,50.0700', '14.4040,50.0700,14.4130,50.0750']
API = 'https://api.openstreetmap.org/api/0.6/map.json?bbox='
NEAR = 12.0


def load(src):
    docs = []
    if src:
        for f in sorted(glob.glob(str(Path(src) / 'map_*.json'))):
            docs.append(json.loads(Path(f).read_text(encoding='utf-8')))
    else:
        for b in BOXES:
            req = urllib.request.Request(API + b, headers={'User-Agent': 'gtv-return-parking/1'})
            with urllib.request.urlopen(req, timeout=120) as r:
                docs.append(json.loads(r.read()))
    els = {}
    for d in docs:
        for e in d['elements']:
            els[(e['type'], e['id'])] = e
    return els


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='src')
    args = ap.parse_args()
    els = load(args.src)
    contract = pinned_json('contract.json')
    line = LineString(contract['centreline_xz'])
    route_ways = {leg['osm_way'] for leg in contract['legs']}

    def pts(e):
        return [xz(els[('node', n)]['lon'], els[('node', n)]['lat']) for n in e['nodes']]

    keep, nodes = [], set()
    for (t, i), e in sorted(els.items()):
        if t != 'way':
            continue
        tags = e.get('tags', {})
        if i in route_ways:
            pass
        elif tags.get('amenity') == 'parking':
            p = pts(e)
            if len(p) < 4 or Polygon(p).distance(line) > NEAR:
                continue
        elif tags.get('highway') == 'service':
            if LineString(pts(e)).distance(line) > NEAR:
                continue
        else:
            continue
        keep.append({'id': i, 'version': e['version'], 'timestamp': e['timestamp'],
                     'tags': tags, 'nodes': e['nodes']})
        nodes.update(e['nodes'])
    out = {
        'licence': 'Map data (c) OpenStreetMap contributors, ODbL 1.0',
        'sources': [API + b for b in BOXES],
        'retrieved': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
        'ways': keep,
        'nodes': {str(n): [els[('node', n)]['lon'], els[('node', n)]['lat']] for n in sorted(nodes)},
    }
    (HERE / 'osm-parking.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n',
                                           encoding='utf-8', newline='\n')
    print(len(keep), 'ways', len(nodes), 'nodes')


if __name__ == '__main__':
    main()
