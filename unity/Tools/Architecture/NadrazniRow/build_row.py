"""Bay table and merge fragment for the southern Nádražní frontage (ring edge 12).

    python3 -I unity/Tools/Architecture/NadrazniRow/build_row.py --write-table
    python3 -I unity/Tools/Architecture/NadrazniRow/build_row.py --fragment [--first-shop 12]
    python3 -I unity/Tools/Architecture/NadrazniRow/build_row.py --fetch

--write-table  rewrites bay-table.md from nadrazni-row.json and osm-snapshot.json.
--fragment     prints the 'edges.12' entry for ../andel-bays.json with shop numbers
               filled in, and the glass.mjs rows to append to `shops`.
--fetch        refreshes osm-snapshot.json from api.openstreetmap.org (ODbL).
"""
import argparse
import json
import math
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent
sys.path.insert(0, str(ARCH.parent / 'Smichov' / 'data'))
import projection  # noqa: E402  (WGS 84 tangent frame used everywhere in the repo)

EDGE = 12
RING = json.loads((ARCH / 'andel.json').read_text(encoding='utf-8'))['levels'][0]['rings'][0]
ROW = json.loads((HERE / 'nadrazni-row.json').read_text(encoding='utf-8'))
SNAP = json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))
KINDS = {'shop': .35, 'service': .25, 'door': .35, 'pier': 0, 'lobby': 0, 'metro': 0}


def frame(i=EDGE):
    a, b = RING[i], RING[(i + 1) % len(RING)]
    w = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / w, (b[1] - a[1]) / w)
    return a, w, t, (t[1], -t[0])


def locate(node):
    """U along the edge and V out from it (V < 0 is inside the footprint)."""
    a, _, t, n = frame()
    x, z = projection.xz(node['lon'], node['lat'])
    dx, dz = x - a[0], z - a[1]
    return dx * t[0] + dz * t[1], dx * n[0] + dz * n[1]


def nodes():
    return {f"osm-{n['id']}": n for n in SNAP['nodes']}


def fascia(bay):
    return next((f for f in ROW['fascias'] if f['id'] == bay.get('fascia')), None)


def shop_index(bay, first):
    if 'fascia' in bay:
        return first + [f['id'] for f in ROW['fascias']].index(bay['fascia'])
    return bay.get('shop')


def table(first=12):
    ids = nodes()
    out = ['<!-- Written by build_row.py --write-table. Do not edit by hand. -->',
           '# Nádražní south frontage, ring edge 12: bay table', '',
           'Rows follow the layout of the bay sheet in `../References/andel-bays.md`, so they can be pasted there',
           'when the bake lock is free. Every number is an estimate unless it says mapped. U runs along the edge',
           'in the ring direction (from the E7 end towards the bank on edge 13).', '',
           '| Edge | Street | U from–to (m) | Kind | Lettering | Recess (m) | Evidence | Status |',
           '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for bay in ROW['bays']:
        f = fascia(bay)
        if bay['kind'] == 'shop':
            sign = f['name'] if f else 'Lípa banka'
        else:
            sign = '—'
        depth = bay.get('depth', KINDS[bay['kind']])
        ev = []
        for ref in bay['evidence']:
            if ref == 'fp':
                ev.append('footprint')
            else:
                n = ids[ref]
                u, v = locate(n)
                label = n['tags'].get('amenity') or n['tags'].get('railway') or ('office' if 'office' in n['tags'] else '?')
                side = f"{-v:.1f} m behind the edge" if v < 0 else f"{v:.1f} m in front of the edge, on the pavement"
                ev.append(f"OSM {label} node {ref[4:]} at U {u:.1f}, {side}")
        out.append(f"| {EDGE} | {ROW['street']} | {bay['from']}–{bay['to']} | {bay['kind']} | {sign} | {depth} | {'; '.join(ev)} | {bay['status']} |")
    out += ['', '## Fictional fascias', '',
            'Every name below is made up for the game. None is a real tenant, brand or logo. The category line',
            'follows the OSM category and cuisine only. Shop numbers assume the next free index is '
            f'{first}; change `--first-shop` if #404 or W4 have added shops.', '',
            '| Shop | Fictional name | Category line | Category from |', '| --- | --- | --- | --- |']
    for k, f in enumerate(ROW['fascias']):
        ref = f['categoryFrom']
        out.append(f"| {first + k} | {f['name']} | {f['category']} | OSM node {ref[4:]} ({f['basis']}) |")
    out.append(f"| 9 | Lípa banka (existing) | BANKA · BANKOMAT | OSM bank node 287757494 (atm=yes) |")
    out += ['', '## Tenants and where they fall', '',
            '| OSM node | Category | U (m) | V (m, negative = inside) | Falls in bay |', '| --- | --- | --- | --- | --- |']
    for ref, n in ids.items():
        u, v = locate(n)
        bay = next((b for b in ROW['bays'] if b['from'] <= u < b['to']), None)
        where = f"{bay['kind']} {bay['from']}–{bay['to']}" if bay else 'outside this edge'
        cat = n['tags'].get('amenity') or n['tags'].get('railway') or 'office'
        if n['tags'].get('cuisine'):
            cat += ' / ' + n['tags']['cuisine']
        out.append(f"| {ref[4:]} | {cat} | {u:.1f} | {v:.1f} | {where} |")
    return '\n'.join(out) + '\n'


def fragment(first):
    bays = []
    for bay in ROW['bays']:
        b = {k: v for k, v in bay.items() if k not in ('fascia', 'anchor', 'note', 'outdoorSeating')}
        if 'fascia' in bay:
            b['shop'] = shop_index(bay, first)
        bays.append(b)
    return {'edges': {str(EDGE): {'street': ROW['street'], 'bays': bays}}}


def mjs_rows():
    return [f"  ['{f['name']}','{f['panel']}','{f['accent']}','{f['display']}','{f['wall']}','{f['category']}','{f['lettering']}','{f['mark']}']"
            for f in ROW['fascias']]


def fetch():
    ids = ','.join(str(n['id']) for n in SNAP['nodes'])
    req = urllib.request.Request(f'https://api.openstreetmap.org/api/0.6/nodes.json?nodes={ids}',
                                 headers={'User-Agent': 'grand-theft-valka-nadrazni-row/1'})
    data = json.load(urllib.request.urlopen(req, timeout=60))
    keep = {k for n in SNAP['nodes'] for k in n['tags']}
    for el in data['elements']:
        n = next(x for x in SNAP['nodes'] if x['id'] == el['id'])
        n.update(version=el['version'], timestamp=el['timestamp'][:10], lon=el['lon'], lat=el['lat'])
        n['tags'] = {k: v for k, v in el.get('tags', {}).items() if k in keep}
    SNAP['fetched'] = 'today'
    print('Refreshed; set "fetched" by hand and review the diff before committing.')
    (HERE / 'osm-snapshot.json').write_text(json.dumps(SNAP, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--write-table', action='store_true')
    ap.add_argument('--fragment', action='store_true')
    ap.add_argument('--fetch', action='store_true')
    ap.add_argument('--first-shop', type=int, default=12)
    args = ap.parse_args()
    if args.write_table:
        (HERE / 'bay-table.md').write_text(table(args.first_shop), encoding='utf-8')
    elif args.fragment:
        print(json.dumps(fragment(args.first_shop), ensure_ascii=False, indent=1))
        print('\n// glass.mjs: append to `shops`, after the existing rows')
        print(',\n'.join(mjs_rows()))
    elif args.fetch:
        fetch()
    else:
        ap.print_help()
