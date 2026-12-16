#!/usr/bin/env python3
"""Task 59: what the map and the installed game show in the two south windows.

Reads the reduced OpenStreetMap extract osm-extract.json (© OpenStreetMap
contributors, ODbL 1.0) and the installed packs, then writes evidence.csv:
one row per whole station and side in the windows with the tallest
planting and the tallest built geometry above the ground in the strip
3.5-16 m from the centre line, before and after SouthGardens.bytes.

    python3 -I unity/Tools/Smichov/SouthGardens/evidence.py            # rewrite evidence.csv, print summary
    python3 -I unity/Tools/Smichov/SouthGardens/evidence.py --check    # fail if evidence.csv is stale
    python3 -I unity/Tools/Smichov/SouthGardens/evidence.py --fetch OSM.xml  # rebuild the extract from
                                                                       # an OSM API 0.6 map download
The --fetch input is the response of
https://api.openstreetmap.org/api/0.6/map?bbox=14.4029,50.0525,14.4052,50.0547
saved to a file. Address, name and contact tags are dropped.
"""
import argparse
import csv
import io
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import shapely as sh  # noqa: E402

import build  # noqa: E402
import context as C  # noqa: E402
from geometry import RES  # noqa: E402
from Konvarce.layer import read_pack  # noqa: E402
from surfaces import layer, polygon  # noqa: E402

EXTRACT = HERE / 'osm-extract.json'
CSV = HERE / 'evidence.csv'
KEEP = ('building', 'building:levels', 'building:flats', 'building:ruian:type', 'highway', 'surface',
        'natural', 'landuse', 'barrier', 'leisure', 'access', 'footway', 'sidewalk', 'lit', 'name',
        'entrance', 'start_date')


def fetch(path):
    """Reduce an OSM API map response to the features near the two windows."""
    sys.path.insert(0, str(C.SMICHOV/'data'))
    from projection import xz
    root = ET.parse(path).getroot()
    nodes = {n.get('id'): xz(float(n.get('lon')), float(n.get('lat'))) for n in root.findall('node')}
    near = C.AREA.buffer(25)
    out = []
    for w in root.findall('way'):
        tags = {t.get('k'): t.get('v') for t in w.findall('tag')}
        kept = {k: v for k, v in tags.items() if k in KEEP and not (k == 'name' and 'highway' not in tags)}
        if not kept:
            continue
        pts = [nodes[n.get('ref')] for n in w.findall('nd') if n.get('ref') in nodes]
        if len(pts) < 2 or not sh.LineString(pts).intersects(near):
            continue
        out.append(dict(id=int(w.get('id')), version=int(w.get('version')), timestamp=w.get('timestamp'),
                        tags=kept, xz=[[round(x, 2), round(z, 2)] for x, z in pts]))
    tagged_nodes = []
    for n in root.findall('node'):
        tags = {t.get('k'): t.get('v') for t in n.findall('tag')}
        if any(k in tags for k in ('barrier', 'entrance', 'highway', 'amenity')):
            x, z = nodes[n.get('id')]
            if near.contains(sh.Point(x, z)):
                tagged_nodes.append(dict(id=int(n.get('id')), tags={k: v for k, v in tags.items() if k in KEEP},
                                         xz=[round(x, 2), round(z, 2)]))
    data = dict(source='OpenStreetMap API 0.6 map call, bbox 14.4029,50.0525,14.4052,50.0547, '
                       'downloaded 2026-12-16',
                license='© OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright',
                projection='data/projection.py: metres east (x) and north (z) of the Anděl origin',
                dropped='address, name of non-street features and all other tags',
                ways=sorted(out, key=lambda f: f['id']), nodes=tagged_nodes)
    EXTRACT.write_text(json.dumps(data, ensure_ascii=False, indent=1)+'\n', encoding='utf-8')


def footprints():
    """Pair game building footprints with OSM ways by overlap (geometry only)."""
    osm = json.loads(EXTRACT.read_text(encoding='utf-8'))
    pairs = []
    ways = [(w, sh.Polygon(w['xz'])) for w in osm['ways'] if 'building' in w['tags'] and len(w['xz']) > 3]
    for f in layer('buildings'):
        shape = polygon(f)
        if shape.distance(C.AREA) > 5:
            continue
        best = max(ways, key=lambda w: w[1].intersection(shape).area/w[1].union(shape).area)
        iou = best[1].intersection(shape).area/best[1].union(shape).area
        pairs.append((f['id'], best[0]['id'], best[0]['tags']['building'], round(iou, 2)))
    return osm, pairs


def rows(site, meshes):
    before, after = build.coverage(site), build.coverage(site, meshes)
    for side in C.WINDOWS:
        for (s, planted, built0), (_, planted1, built1) in zip(before[side]['rows'], after[side]['rows']):
            yield [side, int(s), planted, built0, planted1, built1]


def table(site, meshes):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator='\n')
    writer.writerow(['side', 'station', 'planted_before_m', 'built_before_m', 'planted_after_m', 'built_after_m'])
    writer.writerows(rows(site, meshes))
    return text.getvalue()


def main():
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('--check', action='store_true')
    cli.add_argument('--fetch', type=Path, help='OSM API map response to reduce into osm-extract.json')
    args = cli.parse_args()
    if args.fetch:
        fetch(args.fetch)
    site = build.Site()
    meshes = read_pack(build.PACK)
    text = table(site, meshes)
    if args.check:
        if CSV.read_text(encoding='utf-8') != text:
            raise SystemExit('Rebuild ' + str(CSV))
        print('evidence.csv is current')
        return
    CSV.write_text(text, encoding='utf-8')
    osm, pairs = footprints()
    kinds = {}
    for w in osm['ways']:
        for key in ('building', 'barrier', 'natural', 'landuse', 'highway', 'leisure'):
            if key in w['tags']:
                kinds.setdefault(f'{key}={w["tags"][key]}', []).append(w['id'])
    print(json.dumps({'osm_ways_by_tag': {k: len(v) for k, v in sorted(kinds.items())},
                      'osm_tagged_nodes': len(osm['nodes']),
                      'game_to_osm_footprints': pairs}, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
