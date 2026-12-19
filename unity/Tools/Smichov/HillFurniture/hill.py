"""Plan the street furniture of Pod Závěrkou, upper Na Konvářce and the hill lanes around them.

Mapped nodes (OpenStreetMap) are kept in evidence.json and mirrored into
data/furniture.json. Lamps seen in the 2025 aerials are in observed.json. Every
other position is derived here from the game street lines and written to
placements.json. fixtures.py reads placements.json and furniture.json and
bakes the models into Fixtures.bytes. Nothing here is surveyed on site.

    python3 hill.py            plan and write placements.json
    python3 hill.py --furniture  also add the mapped nodes to data/furniture.json
    python3 hill.py --check    fail if either file is out of date
"""
from functools import lru_cache
from pathlib import Path
import argparse
import json
import math

from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'data'
NODE_BIAS = 2 ** 44     # furniture.json ids are the OSM node id plus this bias

LAMP_MAX_GAP = 40.0
LAMP_START, LAMP_END = 14.0, 8.0   # first and last design lamp from the street ends
LAMP_OFFSET = 3.9       # from the game street line: 3.25 m of carriageway plus a pavement margin


def read(name):
    return json.loads((HERE / name).read_text(encoding='utf-8'))


def furniture_id(osm_id):
    return str(NODE_BIAS + int(osm_id))


def osm_rows():
    """The mapped nodes in furniture.json form."""
    return [{'id': furniture_id(n['osm_id']), 'kind': n['kind'], 'x': n['x'], 'z': n['z']}
            for n in read('evidence.json')['nodes']]


@lru_cache(maxsize=1)
def osm_ids():
    return frozenset(furniture_id(n['osm_id']) for n in read('evidence.json')['nodes'])


def road(name, ident=None, parts=None):
    """A street line from roads.json. `parts` picks and orders the features of that name."""
    feats = [f for f in json.loads((DATA / 'roads.json').read_text(encoding='utf-8'))['features']
             if f['name'] == name and (ident is None or f['id'] == ident)]
    if parts is not None:
        feats = [feats[i] for i in parts]
    pts = []
    for f in feats:
        for p in f['xz']:
            if not pts or math.dist(pts[-1], p) > .5:
                pts.append(tuple(p))
    return LineString(pts)


def frame(line, s):
    """Point, travel bearing and unit left normal (east, north) at station s."""
    a = line.interpolate(max(s - 1.5, 0))
    b = line.interpolate(min(s + 1.5, line.length))
    p = line.interpolate(s)
    dx, dz = b.x - a.x, b.y - a.y
    k = math.hypot(dx, dz)
    return (p.x, p.y), math.degrees(math.atan2(dx, dz)) % 360, (-dz / k, dx / k)


def offset(line, s, lateral):
    """Point at station s, lateral metres to the left of travel (negative: right)."""
    (x, z), along, (nx, nz) = frame(line, s)
    return x + nx * lateral, z + nz * lateral, along


def lamps(line, observed):
    """Observed poles plus design lamps so no gap exceeds about 40 m.

    The game street line is up to a few metres off the real carriageway, so the
    side of the street is judged against the game line. A design lamp copies the
    side of the nearest observed pole.
    """
    seen = []
    for o in observed:
        p = Point(o['x'], o['z'])
        s = line.project(p)
        (qx, qz), along, (nx, nz) = frame(line, s)
        lateral = (p.x - qx) * nx + (p.y - qz) * nz
        seen.append((s, 1 if lateral > 0 else -1, o))
    seen.sort(key=lambda r: r[0])
    marks = [s for s, _, _ in seen]
    ends = [s for s in (LAMP_START, line.length - LAMP_END) if all(abs(s - m) > 12 for m in marks)]
    anchors = sorted(ends + marks)
    design = list(ends)
    for a, b in zip(anchors, anchors[1:]):
        n = max(0, math.ceil((b - a) / LAMP_MAX_GAP) - 1)
        design += [a + (b - a) * i / (n + 1) for i in range(1, n + 1)]
    rows = [{'x': round(o['x'], 1), 'z': round(o['z'], 1), 'basis': 'aerial', 'station_m': round(s, 1),
             'radius_m': 3.4, 'id': o['id']} for s, _, o in seen]
    for s in sorted(design):
        side = min(seen, key=lambda r: abs(r[0] - s))[1]
        x, z, along = offset(line, s, side * LAMP_OFFSET)
        rows.append({'x': round(x, 1), 'z': round(z, 1), 'basis': 'design', 'station_m': round(s, 1),
                     'radius_m': 4.6})
    rows.sort(key=lambda r: r['station_m'])
    n = 0
    for r in rows:
        if r['basis'] == 'design':
            n += 1
            r['id'] = f'PZ-D{n:02}'
    return rows


def sign_row(ident, sign, line, s, lateral, note):
    """A sign pole beside `line` that faces oncoming traffic (travel is along the line)."""
    x, z, along = offset(line, s, -lateral)
    return {'id': ident, 'sign': sign, 'x': round(x, 1), 'z': round(z, 1),
            'face_deg': round((along + 180) % 360, 1), 'outward_deg': round((along + 90) % 360, 1),
            'station_m': round(s, 1), 'basis': 'design', 'note': note}


def plan():
    zav = road('Pod Závěrkou')
    obs = read('observed.json')['lamps']
    lamp_rows = lamps(zav, obs)
    # One-way upper street in travel order: Křížová mouth, left hairpin, descent to Pod Děvínem.
    konv = road('Na Konvářce', ident=35184376761540, parts=[1, 0])
    apex = konv.project(Point(-83.6, -1861.5))
    signs = []
    # Give way where Pod Závěrkou meets Pod Děvínem: traffic leaves the street towards the start.
    back = LineString(list(zav.coords)[::-1])
    signs.append(sign_row('SG-1', 'giveway', back, back.length - 6.0, 3.9,
                          'Photo c06 shows a give-way triangle (seen from behind) at the street start. '
                          'Pole position and side placed by design.'))
    # Parking sign beside the parked cars on the downhill side, middle of the street, facing uphill traffic.
    signs.append(sign_row('SG-2', 'parking', zav, 188.0, 3.9,
                          'Photo c02 shows a blue P near mid street. Pole position placed by design.'))
    # Warning triangles before the hairpin, for traffic coming from Křížová (the only direction, one way).
    signs.append(sign_row('SG-3', 'bend_slippery', konv, apex - 36.0, 3.9,
                          'Photo c17 shows bend and slippery-road triangles on one pole. '
                          'Pole position placed by design 36 m before the left hairpin.'))
    # Give way where the one-way street meets Pod Děvínem.
    signs.append(sign_row('SG-4', 'giveway', konv, konv.length - 6.5, 3.9,
                          'Photo c17 reports a give-way sign at the top; its position is not known. '
                          'Placed by design where the one-way street ends at Pod Děvínem.'))
    # Truck ban "mimo dopravní obsluhy" at the Křížová mouth.
    signs.append(sign_row('SG-5', 'truck_ban', konv, 9.0, 3.9,
                          'Photos c03 and c04 show the truck ban with a plate at the Křížová junction. '
                          'Pole position placed by design 9 m inside the street.'))
    bins = [
        {'id': 'BN-1', 'type': 'brown', 'x': None, 'z': None},
    ]
    x, z, along = offset(zav, 205.0, LAMP_OFFSET)
    bins[0].update(x=round(x, 1), z=round(z, 1), basis='design',
                   note='Photo c02 shows one brown organic-waste bin on the Pod Závěrkou pavement. Position placed by design.')
    # Green stop bin beside the mapped Křížová stops, as in c03 (stop board with a green bin).
    bins.append({'id': 'BN-2', 'type': 'green', 'x': 87.0, 'z': -1841.1, 'basis': 'design',
                 'note': 'Photo c03 shows a green bin at the Křížová stop. Placed by design beside OSM node 7316216209.'})
    return {'lamps': lamp_rows, 'signs': signs, 'bins': bins}


def furniture_text(rows):
    return '[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows) + '\n]\n'


def merged_furniture():
    path = DATA / 'furniture.json'
    rows = json.loads(path.read_text(encoding='utf-8'))
    mine = osm_ids()
    rows = [r for r in rows if r['id'] not in mine] + osm_rows()
    rows.sort(key=lambda r: int(r['id']))
    return path, furniture_text(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--furniture', action='store_true', help='add the mapped nodes to data/furniture.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    text = json.dumps(plan(), ensure_ascii=False, indent=1) + '\n'
    out = HERE / 'placements.json'
    fpath, ftext = merged_furniture()
    if args.check:
        bad = [p.name for p, t in ((out, text), (fpath, ftext))
               if not p.is_file() or p.read_text(encoding='utf-8') != t]
        if bad:
            raise SystemExit('Out of date: ' + ', '.join(bad))
        print('placements.json and furniture.json are current')
        return
    out.write_text(text, encoding='utf-8')
    if args.furniture:
        fpath.write_text(ftext, encoding='utf-8')
    print(len(plan()['lamps']), 'lamps')


if __name__ == '__main__':
    main()
