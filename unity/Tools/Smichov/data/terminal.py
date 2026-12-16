"""Reproduce the two edges of the route from the same archived Prague extract.

Map data © OpenStreetMap contributors via Protomaps, ODbL 1.0.
See ROADS.md and ../Terminal/README.md. No network access.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

import shapely as sh
from shapely.ops import substring

import extract_surroundings as surroundings
import roads

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from konvarce_grade import SPUR
# A tile feature can have several unconnected pieces. Use the first vertex
# after clipping to distinguish the terminal lanes from nearby service roads.
WINDOW = sh.union(sh.box(-270, -595, 180, -215), sh.box(-100, -2220, 110, -1940))
SECTIONS = {
    'street': {
        35184466927010: [(-54.76, -337.07)],
        35184837027020: [(-4.06, -426.61), (126.14, -397.88)],
        35184837027030: [(42.6, -416.27)],
    },
    'yard': {
        35184376719770: [(31.46, -429.1), (58.73, -392.91), (76.4, -373.76),
                         (77.93, -349.82), (82.93, -337.76), (115., -331.05)],
        35184380158227: [(105.2, -308.65)],
        35184402714330: [(82.71, -431.6), (115., -331.05)],
        35184963081140: [(-4.06, -426.61)],
    },
    'path': {
        35184402419830: [(-24.42, -319.18), (7.9, -391.36), (19.75, -371.84),
                         (20.33, -384.1), (25.13, -405.93), (36.46, -399.03),
                         (46.25, -391.76), (57., -397.12), (79.76, -325.91),
                         (116.15, -319.95)],
        35184403661880: [(-1.37, -371.27)],
    },
    'crossing': {35184500822400: [(43.18, -394.06), (57., -397.12), (114.61, -406.31)]},
    'track': {35184837010270: [(146.87, -385.05)]},
}
BUS_ROOFS = (35185151926195, 35185151926196, 35185151926197)
METRO_ROOFS = (35184402725373, 35184402725375, 35184402725376)
PLATFORMS = (35184524549723, 35184524549743)


def section(record):
    start = tuple(record['xz'][0])
    # This piece of service road and the embedded rails share an alignment.
    if record['id'] == 35185287119696 and start == (28.2, -411.1):
        return 'track' if record['detail'] == 'tram' else 'yard'
    for name, ids in SECTIONS.items():
        if start in ids.get(record['id'], ()):
            return name
    return None


def continuation(record, corridor):
    """Reuse the clipped endpoint exactly, allowing for centimetre rounding."""
    line = sh.LineString(record['xz'])
    extents = [(0., line.length, record['xz'][0], record['xz'][-1])]
    for old in corridor:
        if any(record[k] != old[k] for k in ('id', 'detail', 'kind', 'access', 'name')):
            continue
        inside = sh.LineString(old['xz'])
        if not line.buffer(.018).covers(inside):
            continue
        a, b = old['xz'][0], old['xz'][-1]
        u, v = line.project(sh.Point(a)), line.project(sh.Point(b))
        if u > v:
            u, v, a, b = v, u, b, a
        if abs(v-u-inside.length) > .04:
            raise ValueError(f'Unexpected overlap with {old["id"]}')
        remaining = []
        for lo, hi, first, last in extents:
            if hi <= u or lo >= v:
                remaining.append((lo, hi, first, last))
                continue
            if u-lo > .04:
                remaining.append((lo, u, first, a))
            if hi-v > .04:
                remaining.append((v, hi, b, last))
        extents = remaining
    for lo, hi, first, last in extents:
        middle = [[round(x, 2), round(z, 2)] for x, z in list(substring(line, lo, hi).coords)[1:-1]]
        yield dict(record, xz=[first, *middle, last])


def closure(records):
    """Join the two main streets via Nádražní at their mapped junctions."""
    ids = (35184404637180, 35184555503174, 35184576922250)
    by_id = {r['id']: r for r in records if r['id'] in ids}
    nadrazni, south, slip = (by_id[key] for key in ids)
    line = sh.LineString(nadrazni['xz'])
    junctions = [slip['xz'][-1], south['xz'][-1]]
    if any(sh.Point(p).distance(line) > .3 for p in junctions):
        raise ValueError('Nádražní junction moved off its line')
    # Stop at the station entrance. Preserve the junctions to within 30 cm.
    return [dict(nadrazni, xz=[nadrazni['xz'][0], *junctions]), south, slip]


def extract(archive):
    corridor = json.loads((HERE/'roads.json').read_text(encoding='utf-8'))
    result = {k: corridor[k] for k in ('source', 'license', 'attribution', 'origin')}
    records = roads.features(archive, HERE/'route.csv', clip=WINDOW)
    south, = [f for f in records if f['id'] == 35184408235286 and f['name'] == 'Na Konvářce']
    if tuple(map(tuple, south['xz'][-len(SPUR):])) != SPUR:
        raise ValueError('Na Konvářce grade no longer follows the mapped street')
    # Keep the whole final segment across the south edge, just as the grade
    # fitter does. The original, clipped road remains in roads.json.
    result['south'] = list(continuation(south, corridor['features']))
    if len(result['south']) != 1 or len(result['south'][0]['xz']) != len(SPUR):
        raise ValueError('Unexpected Na Konvářce extension')
    selected = defaultdict(list)
    for record in records:
        name = section(record)
        if name:
            selected[name].extend(continuation(record, corridor['features']))
    selected['street'].extend(closure(records))
    expected = dict(street=7, yard=15, path=15, crossing=3, track=2)
    if {k: len(v) for k, v in selected.items()} != expected:
        raise ValueError('Terminal groups changed. Check the original road clipping.')
    result.update(selected)

    pieces, properties, markers = surroundings.gather(archive)
    for group, ids in [('platforms', PLATFORMS), ('bus', BUS_ROOFS), ('metro', METRO_ROOFS),
                       ('annex', (35184402725372,))]:
        result[group] = []
        for ident in ids:
            key = ident, 'platform' if group == 'platforms' else 'building'
            props = properties[key]
            if key[1] == 'building' and props.get('layer') != 1:
                raise ValueError(f'Check overhead layer on {ident}')
            merged = sh.union_all(pieces[key], grid_size=1).simplify(.75)
            p = surroundings.orient(sh.set_precision(surroundings.metric(merged), .001), sign=1.)
            result[group].append(dict(id=str(ident), kind=key[1], layer=props.get('layer', 0),
                                      height=props.get('height', 0), outline=surroundings.flat(p.exterior),
                                      holes=[surroundings.flat(r) for r in p.interiors]))
    result['stops'] = [dict(id=str(ident), kind=kind, x=x, z=z)
                       for (ident, kind), (x, z) in sorted(markers.items())
                       if kind in ('subway_entrance', 'bus_stop', 'tram_stop')
                       and 0 < x < 130 and -440 < z < -310]
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('archive', type=Path)
    cli.add_argument('--check', action='store_true')
    args = cli.parse_args()
    output = HERE/'terminal.json'
    data = extract(args.archive)
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n'
    if args.check:
        if output.read_text(encoding='utf-8') != text:
            raise SystemExit('Terminal extract is stale')
    else:
        output.write_text(text, encoding='utf-8')
    print({k: len(v) for k, v in data.items() if isinstance(v, list)})
