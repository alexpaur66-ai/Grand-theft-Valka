"""Clip the evidence this layer may show from two OpenStreetMap API extracts.

Raw extracts (not committed), retrieved 2026-12-17 08:12 UTC, the same two
boxes as #324's fetch_osm.py:
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0650,14.4130,50.0700
  https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0700,14.4130,50.0750

Keeps, within BUFFER m of the pinned route-1 centreline: the tags of the
route legs and of every named road that meets them, tagged nodes (crossings,
stops, give-way, signals, transit stops, rail crossings, traffic signs) and
rail ways, and building outlines (geometry only) within 2 x BUFFER m. Only an allowlist of tags is kept; user names, changeset ids,
timestamps and every other tag are dropped.

  python3 -I sample_osm.py south.osm north.osm   # writes osm-evidence.json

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

RETRIEVED = '2026-12-17T08:12Z'
BUFFER = 20.0
WAY_KEEP = ('highway', 'name', 'oneway', 'access', 'motor_vehicle', 'motorcar', 'bus', 'psv',
            'maxspeed', 'maxspeed:type', 'lanes', 'surface', 'sidewalk', 'sidewalk:both',
            'sidewalk:left', 'sidewalk:right', 'parking:both', 'parking:left', 'parking:right',
            'parking:both:restriction', 'parking:left:restriction', 'parking:right:restriction',
            'parking:both:fee', 'parking:condition:both', 'cycleway:right', 'cycleway:left',
            'railway', 'footway', 'crossing', 'crossing:markings', 'lit', 'service')
NODE_KEEP = ('highway', 'railway', 'public_transport', 'crossing', 'crossing:markings',
             'crossing_ref', 'traffic_sign', 'traffic_signals', 'direction', 'name', 'bus', 'tram',
             'stop', 'give_way')
NODE_KINDS = {('highway', 'crossing'), ('highway', 'stop'), ('highway', 'give_way'),
              ('highway', 'traffic_signals'), ('highway', 'bus_stop'),
              ('railway', 'tram_level_crossing'), ('railway', 'level_crossing'),
              ('railway', 'tram_crossing'), ('railway', 'tram_stop'), ('public_transport', 'stop_position'),
              ('public_transport', 'platform')}


def main(paths):
    best, shapes = pinned.route()
    line = LineString(shapes['centreline']['coordinates'])
    legs = {leg['way'] for leg in best['legs']}
    nodes, ntags, ways = {}, {}, {}
    for p in paths:
        root = ET.parse(p).getroot()
        for n in root.iter('node'):
            nodes[n.get('id')] = xz(float(n.get('lon')), float(n.get('lat')))
            t = {k.get('k'): k.get('v') for k in n.iter('tag')}
            if t:
                ntags[n.get('id')] = t
        for w in root.iter('way'):
            t = {k.get('k'): k.get('v') for k in w.iter('tag')}
            ways[int(w.get('id'))] = (t, [nd.get('ref') for nd in w.iter('nd')])
    leg_nodes = {r for wid in legs for r in ways[wid][1]}
    out_ways, out_nodes, out_buildings = [], [], []
    for wid, (t, refs) in sorted(ways.items()):
        if not refs or any(r not in nodes for r in refs):
            continue
        geom = LineString([nodes[r] for r in refs]) if len(refs) > 1 else Point(nodes[refs[0]])
        named_road = 'highway' in t and 'name' in t and leg_nodes.intersection(refs)
        rail = t.get('railway') in ('tram', 'rail', 'light_rail') and geom.distance(line) <= BUFFER
        crossing_way = t.get('footway') == 'crossing' and geom.distance(line) <= BUFFER
        if 'building' in t and len(refs) > 3 and refs[0] == refs[-1] and geom.distance(line) <= 2 * BUFFER:
            out_buildings.append({'id': wid, 'xz': [[round(a, 2), round(b, 2)] for a, b in (nodes[r] for r in refs)]})
            continue
        if wid in legs or named_road or rail or crossing_way:
            out_ways.append({'id': wid, 'leg': wid in legs,
                             'tags': {k: t[k] for k in WAY_KEEP if k in t},
                             'xz': [[round(a, 2), round(b, 2)] for a, b in (nodes[r] for r in refs)],
                             'nodes': [int(r) for r in refs]})
    for nid, t in sorted(ntags.items(), key=lambda kv: int(kv[0])):
        if not any((k, t.get(k)) in NODE_KINDS for k in ('highway', 'railway', 'public_transport')) \
                and 'traffic_sign' not in t:
            continue
        x, z = nodes[nid]
        d = Point(x, z).distance(line)
        if d > BUFFER:
            continue
        out_nodes.append({'id': int(nid), 'xz': [round(x, 2), round(z, 2)], 'route_dist_m': round(d, 2),
                          'route_s_m': round(line.project(Point(x, z)), 2), 'on_leg': nid in leg_nodes,
                          'tags': {k: t[k] for k in NODE_KEEP if k in t}})
    doc = {'sources': ['https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0650,14.4130,50.0700',
                       'https://api.openstreetmap.org/api/0.6/map?bbox=14.4040,50.0700,14.4130,50.0750'],
           'retrieved': RETRIEVED, 'licence': 'Map data (c) OpenStreetMap contributors, ODbL 1.0',
           'route_pin': pinned.PINNED['commit'], 'buffer_m': BUFFER,
           'ways': out_ways, 'nodes': out_nodes,
           'buildings_note': 'outline only, for occlusion tests', 'buildings': out_buildings}
    (HERE / 'osm-evidence.json').write_text(json.dumps(doc, ensure_ascii=False, indent=0) + '\n',
                                            encoding='utf-8')
    print(len(out_ways), 'ways,', len(out_nodes), 'nodes,', len(out_buildings), 'building outlines')


if __name__ == '__main__':
    main(sys.argv[1:])
