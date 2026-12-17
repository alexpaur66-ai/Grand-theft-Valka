"""Pick the plainest long-visible public-facing house on the Na Konvářce climb (task 419).

Offline, reads only committed repository files. For every footprint within
REACH m of the Na Konvářce drive line (stations 2,068-2,427 in Route.csv) it
counts the stations, uphill and downhill, from which a driver's plan sight line
reaches one of its wall points without crossing another footprint and inside
the horizontal half field of view. Footprints touched by the recent detail
packets (HillHomes, HouseEntries, HillGates, HillGarage and the hand-made
entries in Smichov/buildings.py) are excluded. Writes selection.json.

    python3 -I unity/Tools/Architecture/KonvarceHouse/select_house.py           # rewrite
    python3 -I unity/Tools/Architecture/KonvarceHouse/select_house.py --check   # fail if stale
"""
import csv
import json
import math
import re
import sys
from pathlib import Path

from shapely import STRtree
from shapely.geometry import LineString, Polygon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOLS = ROOT / 'unity/Tools'
ROUTE = ROOT / 'unity/Assets/PragueDrive/Resources/Smichov/Route.csv'
BUILDINGS = TOOLS / 'Smichov/data/buildings.json'
OFFSET = 35184372088832          # 2**45: survey target id = OFFSET + OSM way id
STREET = 'Na Konvářce'
REACH = 30.0                     # nearest wall to the drive line, metres: public-facing
SIGHT = 60.0                     # longest sight line counted, metres
HALF_FOV = 50.0                  # degrees; 68 deg vertical at 16:9 gives about 101 deg horizontal
STEP = 1.0                       # station spacing, metres
WALL_STEP = 2.0                  # wall sample spacing, metres
# Footprints that already got bespoke detail: fitted HillHomes doors, the two
# HouseEntries entrances, the HillGates and HillGarage sites, and every
# building id named in Smichov/buildings.py (landmarks, garden frontages,
# garage roofs, bank sills).
TOUCHED = (
    'Smichov/HillHomes/layer.json: houses, doors[].way',
    'Architecture/HouseEntries/entries.json: entrances[].way',
    'Smichov/HillGates/sources.json and cluster.json: all ids',
    'Smichov/HillGarage/site.json: all ids',
    'Smichov/buildings.py: all 2**45-based ids',
)


def route():
    with ROUTE.open(encoding='utf-8-sig', newline='') as f:
        rows = [(float(r['s']), float(r['x']), float(r['z'])) for r in csv.DictReader(f)
                if r['street'] == STREET]
    return rows


def resample(rows):
    out, k = [], 0
    s = math.ceil(rows[0][0])
    while s <= rows[-1][0]:
        while rows[k+1][0] < s:
            k += 1
        (s0, x0, z0), (s1, x1, z1) = rows[k], rows[k+1]
        t = (s-s0)/(s1-s0)
        hx, hz = x1-x0, z1-z0
        n = math.hypot(hx, hz)
        out.append((s, x0+t*hx, z0+t*hz, hx/n, hz/n))
        s += STEP
    return out


def _ids(text, bare=True):
    out = set()
    for token in re.findall(r'(?<![\d.])(\d{7,14})(?![\d.])', text):
        value = int(token)
        if value > OFFSET:
            out.add(value-OFFSET)
        elif bare:
            out.add(value)
    return out


def touched_ways():
    read = lambda rel: (TOOLS / rel).read_text(encoding='utf-8')
    homes = json.loads(read('Smichov/HillHomes/layer.json'))
    ways = {int(h)-OFFSET for h in homes['houses']} | {d['way'] for d in homes['doors']}
    ways |= {e['way'] for e in json.loads(read('Architecture/HouseEntries/entries.json'))['entrances']}
    for rel in ('Smichov/HillGates/sources.json', 'Smichov/HillGates/cluster.json', 'Smichov/HillGarage/site.json'):
        ways |= _ids(read(rel))
    ways |= _ids(read('Smichov/buildings.py'), bare=False)
    return ways


MIN_AREA = 60.0     # m2; smaller footprints are garages and sheds, not houses


def wall_points(poly):
    ring = list(poly.exterior.coords)
    pts = []
    for (ax, az), (bx, bz) in zip(ring[:-1], ring[1:]):
        length = math.hypot(bx-ax, bz-az)
        n = max(1, int(length // WALL_STEP))
        for i in range(n):
            t = (i+.5)/n
            pts.append((ax+t*(bx-ax), az+t*(bz-az)))
    return pts


def survey():
    stations = resample(route())
    line = LineString([(x, z) for _, x, z, _, _ in stations])
    records = json.loads(BUILDINGS.read_text(encoding='utf-8'))
    polys = [Polygon(list(zip(r['outline'][0::2], r['outline'][1::2]))) for r in records]
    tree = STRtree(polys)
    skip = touched_ways()
    cos_fov = math.cos(math.radians(HALF_FOV))
    rows = []
    for index, (record, poly) in enumerate(zip(records, polys)):
        near = poly.distance(line)
        if near > REACH:
            continue
        way = int(record['id'])-OFFSET
        pts = wall_points(poly)
        seen = {'uphill': [], 'downhill': []}
        for s, x, z, hx, hz in stations:
            for label, sign in (('uphill', 1), ('downhill', -1)):
                for px, pz in pts:
                    dx, dz = px-x, pz-z
                    d = math.hypot(dx, dz)
                    if d > SIGHT or d < 1e-6 or (dx*hx+dz*hz)*sign/d < cos_fov:
                        continue
                    ray = LineString([(x, z), (px-dx/d*.05, pz-dz/d*.05)])
                    blocked = any(int(j) != index and polys[int(j)].intersects(ray)
                                  for j in tree.query(ray))
                    if not blocked and not poly.crosses(ray):
                        seen[label].append(s)
                        break
        up, down = len(seen['uphill']), len(seen['downhill'])
        rows.append({
            'id': record['id'], 'way': way, 'height_m': record['height'],
            'area_m2': round(poly.area, 1), 'nearest_m': round(near, 2),
            'uphill_m': up, 'downhill_m': down, 'total_m': up+down,
            'first_station': min(seen['uphill']+seen['downhill'], default=None),
            'last_station': max(seen['uphill']+seen['downhill'], default=None),
            'touched': way in skip,
        })
    rows.sort(key=lambda r: (-r['total_m'], r['way']))
    free = [r for r in rows if not r['touched'] and r['area_m2'] >= MIN_AREA and r['height_m'] > 3]
    return {
        'note': 'Plan-only sight survey of footprints within %.0f m of the Na Konvářce drive line. '
                'Terrain, planting and canopies are ignored. Generated by select_house.py.' % REACH,
        'parameters': {'reach_m': REACH, 'sight_m': SIGHT, 'half_fov_deg': HALF_FOV,
                       'station_step_m': STEP, 'wall_step_m': WALL_STEP, 'min_area_m2': MIN_AREA,
                       'stations': [stations[0][0], stations[-1][0]], 'touched_sources': list(TOUCHED)},
        'chosen': free[0]['id'] if free else None,
        'candidates': rows,
    }


def main(argv):
    out = HERE / 'selection.json'
    text = json.dumps(survey(), indent=1, ensure_ascii=False) + '\n'
    if '--check' in argv:
        if out.read_text(encoding='utf-8') != text:
            sys.exit('selection.json is stale')
        print('selection.json is current')
        return
    out.write_text(text, encoding='utf-8')
    data = json.loads(text)
    print('chosen', data['chosen'])
    for r in data['candidates'][:12]:
        print(r)


if __name__ == '__main__':
    main(sys.argv[1:])
