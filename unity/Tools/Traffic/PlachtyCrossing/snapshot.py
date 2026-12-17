"""Reduce an OSM API map extract around the Plachty zebra to the few
features this packet uses: the crossing node, the footways that meet it and
building outlines within 40 m. Run once; the result is committed.

    python3 -I snapshot.py /path/to/map.xml > osm-snapshot.json

Data (c) OpenStreetMap contributors, ODbL 1.0. No names, addresses or
contact tags are kept."""
import json
import sys
import xml.etree.ElementTree as ET

NODE = 1511563738
KEEP = {'highway', 'crossing', 'crossing:markings', 'crossing:island', 'tactile_paving',
        'footway', 'oneway', 'building', 'kerb', 'crossing:signals'}


def main(path):
    root = ET.parse(path).getroot()
    nodes = {n.get('id'): n for n in root.iter('node')}
    out = {'licence': 'Derived from OpenStreetMap data (c) OpenStreetMap contributors, ODbL 1.0',
           'bbox': [float(root.find('bounds').get(k)) for k in ('minlon', 'minlat', 'maxlon', 'maxlat')],
           'nodes': {}, 'ways': []}
    for w in root.iter('way'):
        tags = {t.get('k'): t.get('v') for t in w.iter('tag')}
        refs = [nd.get('ref') for nd in w.iter('nd')]
        kind = 'building' if 'building' in tags else \
            'footway' if tags.get('highway') in ('footway', 'pedestrian', 'steps') else \
            'road' if tags.get('highway') else None
        if kind is None:
            continue
        out['ways'].append({'id': int(w.get('id')), 'kind': kind, 'version': int(w.get('version')),
                            'tags': {k: v for k, v in sorted(tags.items()) if k in KEEP},
                            'nodes': [int(r) for r in refs]})
        for r in refs:
            n = nodes.get(r)
            if n is not None:
                t = {x.get('k'): x.get('v') for x in n.iter('tag')}
                out['nodes'][r] = {'lon': float(n.get('lon')), 'lat': float(n.get('lat')),
                                   'tags': {k: v for k, v in sorted(t.items()) if k in KEEP}}
    out['ways'].sort(key=lambda w: w['id'])
    out['nodes'] = dict(sorted(out['nodes'].items(), key=lambda kv: int(kv[0])))
    assert str(NODE) in out['nodes'], 'crossing node missing from extract'
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write('\n')


if __name__ == '__main__':
    main(sys.argv[1])
