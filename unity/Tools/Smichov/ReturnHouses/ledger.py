"""Ordered street ledger for the 652 m Anděl return (tasks 455–457).

For every building that faces the pinned return path (AndelReturn route 1,
`path.geojson`) the ledger records where it stands (leg, station, side), which
shipped source draws it today (Houses.bytes generator, the low-detail
Distance pack, or nothing), whether the Distance façade rule for return
streets already applies, and the measured roof top from heights.json.

A building is street-facing when one of its walls of at least MIN_EDGE m faces
the centreline (same 0.07 facing test as Smichov/buildings.py `visible()`),
lies within SIGHT m of it, and the line from the wall to its nearest
centreline point crosses no other footprint.

  python3 -B ledger.py            # writes ledger.json and ledger.csv
  python3 -B ledger.py --check    # compares with the committed files
"""
import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.geometry.polygon import orient

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path[:0] = [str(TOOLS / 'Architecture'), str(TOOLS / 'Smichov')]

PIN = dict(branch='agent/449-andel-return', commit='9ee85cd', file='unity/Tools/Smichov/AndelReturn/prototype.geojson',
           sha256='5f1cb1937ae5805ad49d88df70df2f6b09367f264fb024d97ae0cfc86d5320e7')
SIGHT = 40.0
MIN_EDGE = 2.0
FACING = .07
OSM_BASE = 2 ** 45
# Leg breaks in metres along the pinned centreline (AndelReturn README, route 1).
LEGS = (('Na Bělidle', 79.7), ('Staropramenná', 149.4), ('Vrázova', 263.1), ('Svornosti', 330.0),
        ('Jindřicha Plachty', 600.4), ('Nádražní', 1e9))


def pinned_path():
    raw = (HERE / 'path.geojson').read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN['sha256']:
        raise SystemExit('path.geojson does not match the pinned AndelReturn prototype')
    data = json.loads(raw)
    parts = {f['properties']['kind']: shape(f['geometry']) for f in data['features']}
    return parts


def polygon(outline, holes=()):
    return orient(Polygon(np.reshape(outline, (-1, 2)), [np.reshape(h, (-1, 2)) for h in holes]))


def sources():
    houses = json.loads((TOOLS / 'Smichov/data/buildings.json').read_text(encoding='utf-8'))
    distance = json.loads((TOOLS / 'Architecture/distance-sites.json').read_text(encoding='utf-8'))
    osm = json.loads((HERE / 'osm-buildings.json').read_text(encoding='utf-8'))['ways']
    rows = [('Houses', r['id'], polygon(r['outline'], r['holes']), r['height']) for r in houses]
    rows += [('Distance', r['id'], polygon(r['outline'], r['holes']), r['height']) for r in distance]
    return rows, osm


def leg(station):
    return next(name for name, end in LEGS if station <= end)


def facing_walls(site, line, blockers, self_index):
    walls = []
    ring = list(site.exterior.coords)
    for a, b in zip(ring, ring[1:]):
        a, b = np.array(a), np.array(b)
        length = float(np.hypot(*(b - a)))
        if length < MIN_EDGE:
            continue
        mid = (a + b) / 2
        normal = np.array([(b - a)[1], -(b - a)[0]]) / length   # outward for a CCW ring
        target = line.interpolate(line.project(Point(mid)))
        to = np.array(target.coords[0]) - mid
        distance = float(np.hypot(*to))
        if distance > SIGHT or distance < 1e-6 or normal @ to / distance <= FACING:
            continue
        ray = LineString([mid + normal * .3, target.coords[0]])
        if any(i != self_index for i in blockers.query(ray, predicate='intersects')):
            continue
        station = line.project(Point(mid))
        ahead = np.array(line.interpolate(min(line.length, station + .5)).coords[0]) - np.array(target.coords[0])
        if not ahead.any():
            ahead = np.array(target.coords[0]) - np.array(line.interpolate(station - .5).coords[0])
        rel = mid - np.array(target.coords[0])
        side = 'left' if ahead[0] * rel[1] - ahead[1] * rel[0] > 0 else 'right'
        walls.append(dict(length=length, distance=distance, station=station, side=side))
    return walls


def build():
    from DriveLinks.corridor import paving
    parts = pinned_path()
    line = parts['centreline']
    current = paving()[0].buffer(15.0)   # main's distance_return.frontage_area(), before install
    from frontage import LEAVE, return_frontage
    proposed = return_frontage()
    rows, osm = sources()
    shapes = [s for _, _, s, _ in rows]
    tree = STRtree(shapes)
    heights = {}
    if (HERE / 'heights.json').is_file():
        heights = {r['target_id']: r for r in json.loads((HERE / 'heights.json').read_text(encoding='utf-8'))['rows']}
    ledger = []
    for index, (pack, ident, site, height) in enumerate(rows):
        if site.distance(line) > SIGHT:
            continue
        walls = facing_walls(site, line, tree, index)
        if not walls:
            continue
        station = min(w['station'] for w in walls)
        way = int(ident) - OSM_BASE
        if ident in LEAVE:
            treatment, action = 'distance, coarse', 'leave to ' + LEAVE[ident]
        elif pack == 'Houses':
            treatment, action = 'detailed generator', 'keep'
        elif current.intersects(site):
            treatment, action = 'distance, return façade', 'keep'
        else:
            treatment = 'distance, coarse'
            action = 'promote' if proposed.intersects(site) else 'outside view band'
        h = heights.get(ident, {})
        ledger.append(dict(
            id=ident, osm_way=way, pack=pack, leg=leg(station), station_m=round(station, 1),
            side=max(walls, key=lambda w: w['length'])['side'],
            facing_m=round(sum(w['length'] for w in walls), 1),
            nearest_m=round(min(w['distance'] for w in walls), 1),
            game_height_m=height, measured_top_m=float(h['top_m']) if h.get('top_m') else None,
            measured_status=h.get('status'),
            in_osm=any(o['way'] == way for o in osm), treatment=treatment, action=action))
    # Mapped outlines that no shipped pack draws.
    for o in osm:
        site = polygon(o['outline'])
        ident = str(OSM_BASE + o['way'])
        if any(r['id'] == ident for r in ledger) or any(i == ident for _, i, _, _ in rows):
            continue
        cover = [shapes[i].intersection(site).area for i in tree.query(site, predicate='intersects')]
        if sum(cover) > .5 * site.area:
            continue
        walls = facing_walls(site, line, STRtree(shapes + [site]), len(shapes))
        if not walls:
            continue
        station = min(w['station'] for w in walls)
        ledger.append(dict(
            id=ident, osm_way=o['way'], pack='none', leg=leg(station), station_m=round(station, 1),
            side=max(walls, key=lambda w: w['length'])['side'],
            facing_m=round(sum(w['length'] for w in walls), 1),
            nearest_m=round(min(w['distance'] for w in walls), 1), game_height_m=None,
            measured_top_m=float(heights[ident]['top_m']) if heights.get(ident, {}).get('top_m') else None,
            measured_status=heights.get(ident, {}).get('status'), in_osm=True,
            treatment='missing', action='report (needs a new site and collision)'))
    ledger.sort(key=lambda r: (r['station_m'], r['side']))
    summary = {}
    for r in ledger:
        summary[r['action']] = summary.get(r['action'], 0) + 1
    return dict(about='Buildings facing the pinned 652 m return, in route order. Game metres, +X east, +Z north.',
                pin=PIN, sight_m=SIGHT, min_edge_m=MIN_EDGE, centreline_m=round(line.length, 1),
                summary=dict(sorted(summary.items())), rows=ledger)


def as_csv(doc):
    out = io.StringIO()
    keys = list(doc['rows'][0])
    writer = csv.DictWriter(out, keys, lineterminator='\n')
    writer.writeheader()
    writer.writerows(doc['rows'])
    return out.getvalue()


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args(argv)
    doc = build()
    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    table = as_csv(doc)
    if args.check:
        same = ((HERE / 'ledger.json').read_text(encoding='utf-8') == text and
                (HERE / 'ledger.csv').read_text(encoding='utf-8') == table)
        print('ledger matches' if same else 'ledger differs')
        return 0 if same else 1
    (HERE / 'ledger.json').write_text(text, encoding='utf-8')
    (HERE / 'ledger.csv').write_text(table, encoding='utf-8')
    print(len(doc['rows']), 'street-facing buildings', doc['summary'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
