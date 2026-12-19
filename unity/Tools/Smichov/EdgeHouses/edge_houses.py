"""Footprints of the houses and garages just past the edge of the refined hill streets, ready for the Houses bake.

Nothing here runs a bake and nothing outside this folder changes unless you pass `apply`.

    python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py fetch            # network: osm-ways.json from api.openstreetmap.org
    python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py build            # offline: osm-ways.json -> edge-houses.json
    python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py check            # offline: every rule in README.md
    python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py check --clearance  # also the ground, paving and collision clearance
    python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py apply            # after the Houses queue is free: edits three data files

Outlines are © OpenStreetMap contributors, ODbL 1.0. See SOURCE.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.request
from pathlib import Path

import shapely as sh

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
TOOLS = SMICHOV.parent
DATA = SMICHOV / 'data'
sys.path.insert(0, str(DATA))
from projection import xz  # noqa: E402  (WGS 84 -> game east, north)

BASE = 2 ** 45                              # game id = BASE + OSM way, as in buildings.json
OUTER = (-432, -2160, 336, 192)             # Smichov/surfaces.py: the ground rectangle
TARGETS = HERE / 'targets.csv'
SNAPSHOT = HERE / 'osm-ways.json'
RECORDS = HERE / 'edge-houses.json'
PROMOTED = HERE / 'promoted.json'          # outer blocks that Houses now draws: read by Architecture/distance_map.py and distance.py
TOPS = HERE / 'edge-tops.csv'
BUILDINGS = DATA / 'buildings.json'
SITES = TOOLS / 'Architecture/distance-sites.json'
MODEL_HEIGHTS = DATA / 'model-heights.csv'
ACTIONS = ('promote', 'new', 'stay', 'hold')
MIN_AREA = 12.0                              # m2; the smallest garage in the list is 17 m2
USER_AGENT = 'grand-theft-valka-edge-houses/1 (open-data research script)'


def fail(message):
    raise SystemExit(message)


def read_targets():
    lines = [line for line in TARGETS.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
    rows = list(csv.DictReader(lines))
    ways = [row['way'] for row in rows]
    if len(ways) != len(set(ways)):
        fail('Duplicate way in targets.csv')
    for row in rows:
        if row['action'] not in ACTIONS or row['top'] not in ('measured', 'skip'):
            fail(f'Unknown action or top for way {row["way"]}')
    return rows


def game_id(way):
    return str(BASE + int(way))


# ---- fetch -----------------------------------------------------------------

def api(path):
    request = urllib.request.Request('https://api.openstreetmap.org/api/0.6/' + path,
                                     headers={'User-Agent': USER_AGENT, 'Accept': 'application/json'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def fetch():
    """Current version of every target way and its nodes. Needs the network."""
    ways = [row['way'] for row in read_targets()]
    reply = api('ways.json?ways=' + ','.join(ways))
    found = {str(w['id']): w for w in reply['elements']}
    missing = [w for w in ways if w not in found]
    if missing:
        fail('Not in the OSM API (deleted?): ' + ', '.join(missing))
    ids = sorted({n for w in found.values() for n in w['nodes']})
    nodes = {}
    for start in range(0, len(ids), 200):
        for element in api('nodes.json?nodes=' + ','.join(map(str, ids[start:start + 200])))['elements']:
            nodes[element['id']] = (element['lat'], element['lon'])
    snapshot = {'source': 'https://api.openstreetmap.org/api/0.6/ways.json and nodes.json',
                'licence': 'ODbL 1.0, © OpenStreetMap contributors',
                'ways': {}}
    for way in ways:
        w = found[way]
        snapshot['ways'][way] = {'version': w['version'], 'timestamp': w['timestamp'], 'tags': w.get('tags', {}),
                                 'ring': [list(nodes[n]) for n in w['nodes']]}
    return snapshot


# ---- build -----------------------------------------------------------------

def tile_height(tags):
    """The rule of the building tiles: three metres per mapped level plus two, 0 where no level is mapped."""
    levels = tags.get('building:levels')
    return float(3 * int(levels) + 2) if levels and levels.isdigit() else 0


def outline(ring):
    """Closed lat/lon ring -> open game ring (east, north) in metres, counter-clockwise, 3 decimals."""
    if ring[0] != ring[-1]:
        fail('OSM way is not closed')
    points = [tuple(round(v, 3) for v in xz(lon, lat)) for lat, lon in ring[:-1]]
    polygon = sh.Polygon(points)
    if not polygon.is_valid or polygon.area < MIN_AREA:
        fail('Invalid or tiny outline')
    if not polygon.exterior.is_ccw:
        points.reverse()
    return [round(v, 3) for point in points for v in point]


def build_records(snapshot=None):
    snapshot = snapshot or json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    records = []
    for row in read_targets():
        if row['action'] not in ('promote', 'new'):
            continue
        way = snapshot['ways'][row['way']]
        records.append({'id': game_id(row['way']), 'kind': 'building', 'height': tile_height(way['tags']),
                        'minHeight': 0, 'outline': outline(way['ring']), 'holes': []})
    records.sort(key=lambda r: r['id'])
    return records


def promoted_ids():
    return sorted(game_id(r['way']) for r in read_targets() if r['action'] == 'promote')


def dump_ids(ids):
    return json.dumps(ids, indent=0) + '\n'


def dump_records(records):
    return '[\n' + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in records) + '\n]\n'


# ---- check -----------------------------------------------------------------

def shape(record):
    flat = record['outline']
    return sh.Polygon(list(zip(flat[::2], flat[1::2])))


def problems(clearance=False):
    found = []
    rows = {row['way']: row for row in read_targets()}
    snapshot = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    if set(snapshot['ways']) != set(rows):
        found.append('osm-ways.json and targets.csv list different ways')
        return found
    records = json.loads(RECORDS.read_text(encoding='utf-8'))
    if RECORDS.read_text(encoding='utf-8') != dump_records(build_records(snapshot)):
        found.append('edge-houses.json differs from osm-ways.json: run build')
    wanted = {game_id(w) for w, r in rows.items() if r['action'] in ('promote', 'new')}
    if PROMOTED.read_text(encoding='utf-8') != dump_ids(promoted_ids()):
        found.append('promoted.json differs from targets.csv: run build')
    if {r['id'] for r in records} != wanted or len(records) != len(wanted):
        found.append('edge-houses.json holds the wrong ids')
    existing = {r['id'].split('-')[0] for r in json.loads(BUILDINGS.read_text(encoding='utf-8'))}
    sites = {r['id'].split('-')[0]: r for r in json.loads(SITES.read_text(encoding='utf-8'))}
    shapes = {r['id']: shape(r) for r in records}
    applied = wanted <= existing           # after `apply` the records live in buildings.json itself
    if not applied and wanted & existing:
        found.append('buildings.json holds only some of the edge houses')
    for r in records:
        way = str(int(r['id']) - BASE)
        p = shapes[r['id']]
        if not (p.is_valid and p.exterior.is_ccw and p.area >= MIN_AREA):
            found.append(f'{way}: invalid outline')
        x0, z0, x1, z1 = OUTER
        if not sh.box(x0, z0, x1, z1).contains(p):
            found.append(f'{way}: not inside the ground rectangle')
        action = rows[way]['action']
        if applied:
            # Promoted blocks stay in distance-sites.json on purpose: their wall rows hold the later rows of
            # Ground.bytes in place. distance.py skips drawing them (promoted.json).
            if action == 'promote' and r['id'] not in sites:
                found.append(f'{way}: promoted block was removed from distance-sites.json (renumbers Ground rows)')
            continue
        if action == 'promote' and r['id'] not in sites:
            found.append(f'{way}: promote but not an outer block today (already promoted? then remove it from targets.csv)')
        if action == 'promote' and sites.get(r['id'], {}).get('height', r['height']) != r['height']:
            found.append(f'{way}: tile height differs from the outer block')
        if action == 'new' and r['id'] in sites:
            found.append(f'{way}: marked new but already an outer block')
        if action == 'promote' and r['id'] in sites:
            old = shape(sites[r['id']])
            if p.hausdorff_distance(old) > 1.0:
                found.append(f'{way}: outline moved more than 1 m from the outer block')
    ordered = sorted(records, key=lambda r: r['id'])
    for a in range(len(ordered)):
        for b in range(a + 1, len(ordered)):
            if shapes[ordered[a]['id']].distance(shapes[ordered[b]['id']]) < 0.05 and \
                    shapes[ordered[a]['id']].intersection(shapes[ordered[b]['id']]).area > 0.05:
                found.append(f'{ordered[a]["id"]} and {ordered[b]["id"]} overlap')
    for way, row in rows.items():
        if row['action'] == 'stay':
            polygon = sh.Polygon([xz(lon, lat) for lat, lon in snapshot['ways'][way]['ring']])
            if sh.box(*OUTER).contains(polygon):
                found.append(f'{way}: marked stay but lies wholly inside the ground rectangle')
    if TOPS.is_file():
        tops = [line for line in TOPS.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
        for row in csv.DictReader(tops):
            if row['target_id'] not in wanted:
                found.append(f'edge-tops.csv has a row for {row["target_id"]}, not a house record')
    if clearance and not applied:
        found.extend(clearance_problems(records, rows))
    return found


def clearance_problems(records, rows):
    """The same test the outer blocks passed (Architecture/distance_map.py Clearance), minus the route distance."""
    sys.path.insert(0, str(TOOLS / 'Architecture'))
    import distance_map as dm  # reads Ground.bytes
    clear = dm.Clearance()
    found = []
    for r in records:
        p = shape(r)
        way = str(int(r['id']) - BASE)
        paving = len(clear.paving.query(p, predicate='intersects'))
        blocks = len(clear.blocks.query(p, predicate='intersects'))
        solids = len(clear.solids.query(p, predicate='intersects'))
        if paving or blocks or solids:
            found.append(f'{way}: overlaps paving {paving}, houses {blocks}, fixture or foliage boxes {solids}')
    return found


# ---- apply -----------------------------------------------------------------

HEIGHT_CONFIDENCE = ('high', 'medium')


def model_rows():
    """edge-tops.csv leads with a trustworthy roof -> model-heights.csv rows (id, height_m, eave_m, source)."""
    if not TOPS.is_file():
        return []
    lines = [line for line in TOPS.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
    skip = {game_id(r['way']) for r in read_targets() if r['top'] == 'skip'}
    rows = []
    for row in csv.DictReader(lines):
        if row['target_id'] in skip or row['status'] != 'lead' or row['confidence'] not in HEIGHT_CONFIDENCE or float(row['top_m']) < 2.0:
            continue
        eave = row['eave_m'] if row['eave_m'] and float(row['eave_m']) < float(row['top_m']) - 0.5 else ''
        rows.append((row['target_id'], row['top_m'], eave, 'EdgeHouses/edge-tops.csv'))
    return rows


def apply():
    """Move the promoted outer blocks and the new footprints into the Houses inputs. Idempotent only on a clean tree."""
    if {r['id'] for r in json.loads(RECORDS.read_text(encoding='utf-8'))} <= \
            {r['id'] for r in json.loads(BUILDINGS.read_text(encoding='utf-8'))}:
        fail('Already applied: the edge houses are in buildings.json')
    problem = problems()
    if problem:
        fail('Refusing to apply:\n' + '\n'.join(problem))
    records = json.loads(RECORDS.read_text(encoding='utf-8'))
    wanted = {r['id'] for r in records}
    buildings = json.loads(BUILDINGS.read_text(encoding='utf-8'))
    if wanted & {r['id'] for r in buildings}:
        fail('buildings.json already holds some of these ids')
    buildings = sorted(buildings + records, key=lambda r: r['id'])
    BUILDINGS.write_text(dump_records(buildings), encoding='utf-8')
    rows = model_rows()
    if rows:
        text = MODEL_HEIGHTS.read_text(encoding='utf-8')
        known = {line.split(',')[0] for line in text.splitlines() if line and not line.startswith('#')}
        add = [r for r in rows if r[0] not in known]
        if add:
            MODEL_HEIGHTS.write_text(text.rstrip('\n') + '\n' + ''.join(','.join(r) + '\n' for r in add), encoding='utf-8')
    print(f'{len(records)} records appended to buildings.json, {len(rows)} measured tops offered to model-heights.csv; '
          f'{len(promoted_ids())} outer blocks stay in distance-sites.json but are no longer drawn')
    print('Data stage done. Now the bakes, one queue at a time, in the order of README.md "What was baked".')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('mode', choices=('fetch', 'build', 'check', 'apply'))
    parser.add_argument('--clearance', action='store_true', help='check: also read Ground.bytes and test paving and boxes')
    args = parser.parse_args(argv)
    if args.mode == 'fetch':
        if SNAPSHOT.exists():
            fail('osm-ways.json exists; delete it first to refetch')
        SNAPSHOT.write_text(json.dumps(fetch(), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    elif args.mode == 'build':
        RECORDS.write_text(dump_records(build_records()), encoding='utf-8')
        PROMOTED.write_text(dump_ids(promoted_ids()), encoding='utf-8')
    elif args.mode == 'check':
        found = problems(args.clearance)
        print('\n'.join(found) if found else 'edge-houses.json matches osm-ways.json and the rules')
        return 1 if found else 0
    else:
        apply()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
