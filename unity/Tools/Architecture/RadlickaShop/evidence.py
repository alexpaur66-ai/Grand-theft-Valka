"""Place the mapped shop points of the corner block on its fitted bays (task 332).

    python3 unity/Tools/Architecture/RadlickaShop/evidence.py           # print
    python3 unity/Tools/Architecture/RadlickaShop/evidence.py --json    # rewrite evidence.json
    python3 unity/Tools/Architecture/RadlickaShop/evidence.py --check   # fail if stale

Reads osm-snapshot.json (offline, category tags only), projects each point
with the game's tangent frame (Smichov/data/projection.py), finds the nearest
street wall of the corner block and the fitted bay it sits behind. The bays
come from the production corner generator. A point behind a bay is not proof
that the shop's window is that bay: OSM shop points are often placed by hand
somewhere inside the unit.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent
sys.path.insert(0, str(ARCH / 'RadlickaCorner'))
sys.path.insert(0, str(ARCH))

import check_corner as C  # noqa: E402
from RadlickaCorner import corner  # noqa: E402
from data.projection import xz  # noqa: E402  (Smichov/data, on the path via check_corner)

SNAPSHOT = HERE / 'osm-snapshot.json'
OUT = HERE / 'evidence.json'


def bays():
    found = []
    original = corner.storefront

    def spy(face, left, right, ground, bottom, head, display, entry, display_roofs):
        r = original(face, left, right, ground, bottom, head, display, entry, display_roofs)
        found.append({'a': face.xz(left), 'b': face.xz(right), 'entry': bool(r),
                      'width_m': round(right - left, 3)})
        return r

    with patch.object(corner, 'storefront', spy):
        C.drawn()
    return found


def street_of(p):
    best = None
    for name, a, b in corner.street_edges():
        w = math.dist(a, b)
        tx, tz = (b[0]-a[0])/w, (b[1]-a[1])/w
        rel = (p[0]-a[0], p[1]-a[1])
        u = rel[0]*tx + rel[1]*tz
        d = rel[0]*tz - rel[1]*tx          # outward positive, as in Wall
        uc = min(max(u, 0), w)
        dist = math.dist(p, (a[0]+uc*tx, a[1]+uc*tz))
        if best is None or dist < best[0]:
            best = (dist, name, -d)
    return best


def bay_of(p, found):
    best = None
    for k, bay in enumerate(found):
        a, b = bay['a'], bay['b']
        w = math.dist(a, b)
        tx, tz = (b[0]-a[0])/w, (b[1]-a[1])/w
        u = (p[0]-a[0])*tx + (p[1]-a[1])*tz
        if 0 <= u <= w:
            d = abs((p[0]-a[0])*tz - (p[1]-a[1])*tx)
            if best is None or d < best[1]:
                best = (k, d)
    return best


def report():
    snap = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
    found = bays()
    rows = []
    for node in snap['nodes']:
        p = xz(node['lon'], node['lat'])
        dist, street, behind = street_of(p)
        hit = bay_of(p, found)
        bay = found[hit[0]] if hit else None
        rows.append({
            'node': node['node'], 'version': node['version'], 'edited': node['timestamp'][:10],
            'category': {k: v for k, v in node['tags'].items()},
            'game_xz': [round(p[0], 2), round(p[1], 2)],
            'nearest_street_wall': street, 'behind_wall_m': round(behind, 2),
            'bay': None if not bay or dist > 4 else {
                'ends_xz': [[round(v, 3) for v in bay['a']], [round(v, 3) for v in bay['b']]],
                'entry_modelled': bay['entry'], 'width_m': bay['width_m']},
        })
    hifi = [h for h in snap['history'] if h['node'] == 2822797865 and h['tags'].get('shop') == 'hifi']
    return {'snapshot_read': snap['read'], 'licence': snap['licence'],
            'bays_on_the_corner': len(found), 'points': rows,
            'hifi_first_tagged': min(h['timestamp'] for h in hifi)[:10] if hifi else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    text = json.dumps(report(), indent=1, ensure_ascii=False) + '\n'
    if args.json:
        OUT.write_text(text, encoding='utf-8')
    elif args.check:
        if OUT.read_text(encoding='utf-8') != text:
            raise SystemExit('evidence.json is stale: rerun with --json')
        print('OK')
    else:
        print(text)


if __name__ == '__main__':
    main()
