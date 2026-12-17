"""Extract kerb and crossing evidence from the OpenStreetMap API (ODbL 1.0).

Two map calls cover the playable Anděl stretch and the Na Konvářce climb. Only
nodes tagged as kerbs or crossings, the footways that join them and service
roads that meet the drive are kept, with version and timestamp so a reviewer
can find the exact edit. Run again to refresh; pass saved .osm files to work
offline.

    python3 unity/Tools/Smichov/KerbRamps/fetch_osm.py
    python3 unity/Tools/Smichov/KerbRamps/fetch_osm.py --files andel.osm konvarce.osm
"""
import argparse
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'data'))
from projection import xz  # noqa: E402

API = 'https://api.openstreetmap.org/api/0.6/map?bbox='
# Game metres (-230..30 E, -70..40 N) and (-100..130 E, -1990..-1760 N),
# converted to WGS 84 with data/projection.py's origin.
AREAS = {
    'andel': '14.400622,50.071376,14.404261,50.072366',
    'konvarce': '14.402441,50.054099,14.405661,50.056169',
}
NODE_KEYS = ('barrier', 'kerb', 'kerb:height', 'highway', 'crossing', 'crossing:markings',
             'tactile_paving', 'sloped_curb', 'crossing_ref')
WAY_KEYS = ('highway', 'footway', 'service', 'name', 'width', 'kerb', 'sidewalk')


def tags(element):
    return {t.get('k'): t.get('v') for t in element.iter('tag')}


def interesting(t):
    return (t.get('barrier') == 'kerb' or 'kerb' in t or 'sloped_curb' in t
            or t.get('highway') == 'crossing' or 'crossing' in t)


def extract(name, root):
    nodes = {n.get('id'): n for n in root.iter('node')}
    keep = {}
    for i, n in nodes.items():
        t = tags(n)
        if interesting(t):
            x, z = xz(float(n.get('lon')), float(n.get('lat')))
            keep[i] = dict(id=int(i), area=name, x=round(x, 2), z=round(z, 2), version=int(n.get('version')),
                           timestamp=n.get('timestamp'), tags={k: v for k, v in t.items() if k in NODE_KEYS})
    ways = []
    for w in root.iter('way'):
        t = tags(w)
        refs = [nd.get('ref') for nd in w.iter('nd')]
        hit = [int(r) for r in refs if r in keep]
        footpath = t.get('highway') in ('footway', 'path', 'pedestrian') and hit
        driveway = t.get('highway') == 'service'
        if footpath or driveway:
            pts = [xz(float(nodes[r].get('lon')), float(nodes[r].get('lat'))) for r in refs if r in nodes]
            ways.append(dict(id=int(w.get('id')), area=name, version=int(w.get('version')), timestamp=w.get('timestamp'),
                             tags={k: v for k, v in t.items() if k in WAY_KEYS}, kerb_nodes=hit,
                             xz=[[round(a, 2), round(b, 2)] for a, b in pts]))
    return list(keep.values()), ways


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--files', nargs=2, metavar=('ANDEL', 'KONVARCE'))
    a = p.parse_args()
    out = dict(source='OpenStreetMap API 0.6 map calls', licence='ODbL 1.0, © OpenStreetMap contributors',
               areas=AREAS, nodes=[], ways=[])
    for k, (name, bbox) in enumerate(AREAS.items()):
        if a.files:
            data = Path(a.files[k]).read_bytes()
        else:
            req = urllib.request.Request(API + bbox, headers={'User-Agent': 'prague-drive-kerb-ramps'})
            data = urllib.request.urlopen(req, timeout=60).read()
        root = ET.fromstring(data)
        n, w = extract(name, root)
        out['nodes'] += n
        out['ways'] += w
    out['nodes'].sort(key=lambda d: d['id'])
    out['ways'].sort(key=lambda d: d['id'])
    (HERE / 'osm-kerbs.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(len(out['nodes']), 'nodes', len(out['ways']), 'ways')


if __name__ == '__main__':
    main()
