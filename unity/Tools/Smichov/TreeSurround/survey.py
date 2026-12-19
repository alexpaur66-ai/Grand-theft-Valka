"""Collect the evidence behind the Pod Závěrkou and Na Konvářce planting pass.

Writes ../data/trees-surround.json from three outside inputs that are not in the repository:
  houses.csv  street survey address points (east, north in game metres)
  aerials/    <PZ|NK>-nn_<conscription>-<no>_roof.jpg, IPR Praha leaf-off orthophoto, flown March 2025,
              60 x 60 m, 5 cm per pixel, north up, centred on the address point (CC BY, "Datový podklad
              (c) IPR Praha"). No image is copied into the repository.
  wide.osm    OpenStreetMap extract (ODbL), for the four street centrelines and the scrub/wood polygons

Evergreen crowns: in a March leaf-off image deciduous crowns are bare brown-grey twigs, while pine, spruce
and cedar stay dark blue-green and smooth. A pixel counts when it is dark (value 38..100 after a 9 px box
blur), green above red by at least 5 and blue within 7 of green. Blobs survive a 25 px (1.25 m) opening and
need an area of at least 9 m2. Detections from overlapping aerials within 3 m are merged. Shadowed
evergreen lawn and a few shadows can still pass, so the crowns are "observed dark crowns", not a species
survey. The generator decides the form (spruce, pine or cedar) from the crown radius by design.
Usage: python3 survey.py houses.csv aerials/ wide.osm
"""
import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import shapely as sh
from PIL import Image
from scipy import ndimage as ndi

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'data'))
from projection import xz  # noqa: E402

STREETS = {'27112787': 'Pod Závěrkou', '4672709': 'Na Konvářce', '1475113265': 'Na Konvářce',
           '36146454': 'Na Konvářce'}
GREEN = ('scrub', 'wood', 'forest')
REACH = 150.


def crowns(houses, aerials):
    rows = {r['conscription'] + '-' + r['streetnumber']: r for r in csv.DictReader(open(houses, encoding='utf-8'))}
    found = []
    for path in sorted(Path(aerials).glob('*_roof.jpg')):
        key = '-'.join(path.stem.split('_')[1].split('-')[:2])
        if key not in rows:
            continue
        east, north = float(rows[key]['east']), float(rows[key]['north'])
        im = ndi.uniform_filter(np.asarray(Image.open(path).convert('RGB')).astype(float), size=(9, 9, 1))
        r, g, b = im[..., 0], im[..., 1], im[..., 2]
        v = im.max(2)
        m = (g > r + 5) & (abs(b - g) <= 7) & (v < 100) & (v > 38)
        m = ndi.binary_closing(ndi.binary_opening(m, np.ones((25, 25))), np.ones((9, 9)))
        label, n = ndi.label(m)
        for i in range(1, n + 1):
            ys, xs = np.nonzero(label == i)
            area = len(xs) * .0025
            if area >= 9:
                found.append((area, east + (xs.mean() - 600) * .05, north - (ys.mean() - 600) * .05, path.stem))
    merged = []
    for area, e, n, src in sorted(found, reverse=True):
        for c in merged:
            if (c['east'] - e) ** 2 + (c['north'] - n) ** 2 < 9:
                c['images'] += 1
                break
        else:
            merged.append({'east': round(e, 1), 'north': round(n, 1),
                           'radius': round(float(np.sqrt(area / np.pi)), 2), 'images': 1})
    return merged


def osm(path):
    root = ET.parse(path).getroot()
    nodes = {n.get('id'): xz(float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
    ways = {}
    for w in root.iter('way'):
        tags = {t.get('k'): t.get('v') for t in w.findall('tag')}
        ways[w.get('id')] = tags, [nodes[n.get('ref')] for n in w.findall('nd') if n.get('ref') in nodes]
    streets = {i: [[round(x, 2), round(z, 2)] for x, z in ways[i][1]] for i in STREETS}
    near = sh.union_all([sh.LineString(c) for c in streets.values()]).buffer(REACH)
    areas = []
    for i, (tags, c) in sorted(ways.items()):
        kind = tags.get('natural') if tags.get('natural') in GREEN else tags.get('landuse')
        if kind in GREEN and len(c) > 3 and c[0] == c[-1] and sh.Polygon(c).intersects(near):
            areas.append({'id': i, 'kind': kind, 'outline': [[round(x, 2), round(z, 2)] for x, z in c[:-1]]})
    return streets, areas


if __name__ == '__main__':
    houses, aerials, extract = sys.argv[1:4]
    streets, areas = osm(extract)
    cl = crowns(houses, aerials)
    anchors = []
    for r in csv.DictReader(open(houses, encoding='utf-8')):
        if r['street'] == 'Na Konvářce' and r['streetnumber'] == '20':
            anchors.append({'name': 'weeping_birch', 'east': float(r['east']), 'north': float(r['north']),
                            'basis': 'Address point of Na Konvářce 20 (survey houses.csv). The sheet and photo c17 '
                                     'record a weeping birch beside the villa; its spot is placed by design.'})
    with open(HERE.parent / 'data/trees-surround.json', 'w', encoding='utf-8') as fp:
        json.dump({'source': 'OSM (c) OpenStreetMap contributors, ODbL 1.0, ways listed; crowns from IPR Praha '
                             'leaf-off orthophoto 2025 (CC BY, Datovy podklad (c) IPR Praha)',
                   'convention': '[east,north] game metres, north stored as is',
                   'streets': streets, 'areas': areas, 'anchors': anchors, 'crowns': cl}, fp, separators=(',', ':'))
    print(len(streets), 'streets', len(areas), 'areas', len(cl), 'crowns')
