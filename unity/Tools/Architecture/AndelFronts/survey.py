"""Rank the street walls along the Anděl to Ženské domovy walk (tasks 401–403).

Offline. Reads the project's mapped outlines and roads plus osm-snapshot.json
beside this script and writes survey.json. The walk is the street centre line
Plzeňská → Stroupežnického → Ostrovského from roads.json; it is not a run of
the LongWalk planner. Run with --check to compare against survey.json.
"""
import argparse
import json
import math
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / 'Smichov/data'
WAY_BASE = 2 ** 45          # survey/tile id = 2^45 + OSM way id
ENTRANCE = (-76.58, -373.87)  # Ženské domovy main entrance, Smichov/DomovyStudy/README.md
# Street centre-line vertices from roads.json features 35185286840465 (Plzeňská path),
# 35184376719770 (Stroupežnického) and 35184466927010/35184931540320 (Ostrovského).
WALK = [(-0.03, 0.03), (-1.76, 1.37), (-7.33, 4.05), (-11.93, 4.82), (-54.75, -0.54),
        (-81.83, -3.99), (-85.86, -12.41), (-83.94, -20.84), (-72.82, -84.79),
        (-54.75, -187.64), (-41.12, -265.37), (-33.25, -314.39), (-32.1, -320.33),
        (-28.64, -332.78), (-46.5, -335.46), (-54.76, -337.37), (-76.58, -341.77),
        ENTRANCE]
REACH = 30.0     # a wall counts if its midpoint is this close to the walk
FACING = 0.3     # cosine between the outward wall normal and the direction to the walk
SHORT = 3.0      # shorter edges are ignored
GROUND = 4.0     # a point within this distance of a wall belongs to its ground floor
# Buildings with their own study or generator. Everything else is drawn by the
# generic procedural facade in Smichov/buildings.py.
OWNED = {
    30636703: 'Architecture/Andel (andel.json)',
    30636704: 'Architecture/Andel (andel.json)',
    30635555: 'Architecture/CornerStudy (palace.py)',
    8111177: 'Architecture/CornerStudy',
    30625501: 'Smichov/Domovy',
    28911639: 'Smichov/Plzenska (eatery front, buildings.py EATERIES)',
    28911640: 'Smichov/Plzenska (eatery front, buildings.py EATERIES)',
    28911641: 'Flats/PrintShop (Fotografie, buildings.py FOTOGRAFIE)',
    382843342: 'Architecture/NovySmichov (entrance.py)',
}
PUBLIC = ('shop', 'amenity', 'healthcare', 'tourism', 'office', 'leisure')
IGNORED = {'waste_basket', 'bench', 'bicycle_parking', 'vending_machine', 'recycling', 'clock',
           'parking', 'parking_entrance'}


def category(tags):
    for key in PUBLIC:
        if key in tags and tags[key] not in IGNORED:
            return f'{key}={tags[key]}'
    return None


def walls(outline, walk):
    ring = list(zip(outline[::2], outline[1::2]))
    shape = Polygon(ring)
    if not shape.exterior.is_ccw:
        ring = ring[::-1]
    for index, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        dx, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dz)
        if length < SHORT:
            continue
        normal = (dz / length, -dx / length)      # outward for a counter-clockwise ring
        mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        near = walk.interpolate(walk.project(mid))
        gap = mid.distance(near)
        if gap > REACH or gap == 0:
            continue
        cosine = ((near.x - mid.x) * normal[0] + (near.y - mid.y) * normal[1]) / gap
        if cosine >= FACING:
            yield dict(edge=index, a=[round(a[0], 3), round(a[1], 3)], b=[round(b[0], 3), round(b[1], 3)],
                       length=round(length, 2), distance=round(gap, 2), facing=round(cosine, 3),
                       walk_s=round(walk.project(mid), 1))


def survey(root=DATA, snapshot=HERE / 'osm-snapshot.json'):
    walk = LineString(WALK)
    osm = json.loads(Path(snapshot).read_text(encoding='utf-8'))
    tags = {w['way']: w['tags'] for w in osm['ways']}
    points = [(p, category(p['tags'])) for p in osm['points']]
    rows = []
    for record in json.loads((Path(root) / 'buildings.json').read_text(encoding='utf-8')):
        way = int(record['id']) - WAY_BASE
        faces = list(walls(record['outline'], walk))
        if not faces:
            continue
        lines = [LineString([f['a'], f['b']]) for f in faces]
        ground = sorted({c for p, c in points if c and min(l.distance(Point(p['x'], p['z'])) for l in lines) <= GROUND})
        addresses = sorted({f"{p['tags']['addr:street']} {p['tags']['addr:housenumber']}" for p, _ in points
                            if 'addr:street' in p['tags'] and 'addr:housenumber' in p['tags']
                            and Polygon(list(zip(record['outline'][::2], record['outline'][1::2])))
                            .buffer(1.0).contains(Point(p['x'], p['z']))})
        length = round(sum(f['length'] for f in faces), 2)
        rows.append(dict(id=record['id'], way=way, game_height=record['height'], owner=OWNED.get(way, 'generic'),
                         osm=tags.get(way, {}), addresses=addresses, facing_length=length,
                         walk_s=min(f['walk_s'] for f in faces), ground_floor=ground, walls=faces,
                         score=round(length * len(ground), 1) if way not in OWNED else 0.0))
    rows.sort(key=lambda r: r['walk_s'])
    generic = [r for r in rows if r['owner'] == 'generic']
    best = max(generic, key=lambda r: (r['score'], r['facing_length']))
    return dict(
        about='Street walls that face the Anděl to Ženské domovy walk. score = facing wall length × '
              'number of public ground-floor categories (OSM points within 4 m of those walls). '
              'Owned buildings score 0.',
        walk=dict(vertices=[list(v) for v in WALK], length=round(walk.length, 1),
                  source='Smichov/data/roads.json centre lines; not a LongWalk planner run'),
        totals=dict(buildings=len(rows), generic=len(generic),
                    generic_facing_m=round(sum(r['facing_length'] for r in generic), 1),
                    owned_facing_m=round(sum(r['facing_length'] for r in rows if r['owner'] != 'generic'), 1)),
        chosen=best['id'], rows=rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    result = survey()
    text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'survey.json'
    if args.check:
        same = target.read_text(encoding='utf-8') == text
        print('survey.json matches' if same else 'survey.json differs')
        return 0 if same else 1
    target.write_text(text, encoding='utf-8')
    print(f"{result['totals']}; chosen {result['chosen']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
