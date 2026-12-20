"""Write contract.json: the pinned Na Bělidle → Nádražní return for the 452–472 groups.

  python3 -B contract.py            # writes contract.json
  python3 -B contract.py --check    # rebuilds in memory and compares

Everything is derived from the committed routes.json, osm-snapshot.json and
profile.csv; nothing is fetched. Widths and footway shoulders are the shipped
surfaces.py rule (game estimates, not survey values).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import Point

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import study  # noqa: E402

BASE_SHA = 'bc47eca'
CURB = .14            # surfaces.CURB, raised footway kerb rise in metres
JUNCTION_R = 15.0     # junction extent: new carriageway within this radius of the OSM node
PINNED = ['routes.json', 'osm-snapshot.json', 'profile.csv', 'prototype.geojson', 'study.json',
          'marks.csv', 'route.py', 'study.py', 'install.py']


def sha(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def build():
    r = study.routes()['legal'][0]
    prof = study.read_profile()[1]
    s_all, h_all = prof[:, 0], prof[:, 1]
    k = max(1, int(round(15.0 / (s_all[1] - s_all[0]))))
    hs = np.convolve(np.pad(h_all, k, mode='edge'), np.ones(2 * k + 1) / (2 * k + 1), mode='same')[k:-k]
    g = np.diff(hs) / np.diff(s_all)
    line = study.route_line(r)
    road, side, stone = study.paving(r)
    legs, s0 = [], 0.0
    for leg, geom in study.new_legs(r):
        tags = study.way(leg['way'])['tags']
        s1 = s0 + geom.length
        m = (s_all >= s0 - 1e-6) & (s_all <= s1 + 1e-6)
        gm = (s_all[:-1] >= s0 - 1e-6) & (s_all[1:] <= s1 + 1e-6)
        a, b = sh.get_coordinates(geom)[[0, -1]]
        legs.append({
            'osm_way': leg['way'], 'name': leg['name'], 'highway': tags.get('highway'),
            'oneway': tags.get('oneway', 'no'), 'surface': tags.get('surface', ''),
            'access': leg.get('access', ''),
            'station_m': [round(s0, 2), round(s1, 2)],
            'from_xz': [round(float(a[0]), 2), round(float(a[1]), 2)],
            'to_xz': [round(float(b[0]), 2), round(float(b[1]), 2)],
            'carriageway_half_width_m': study.width(tags),
            'footway_shoulder_m': study.SHOULDER, 'kerb_rise_m': CURB,
            'lidar_m': [round(float(h_all[m].min()), 2), round(float(h_all[m].max()), 2)],
            'max_grade_pct_15m': round(float(np.abs(g[gm]).max()) * 100, 2) if gm.any() else None,
        })
        s0 = s1
    junctions = []
    for j in study.junctions(r):
        p = Point(j['xz'])
        ext = road.intersection(p.buffer(JUNCTION_R))
        junctions.append({'osm_node': j['osm_node'], 'xz': j['xz'], 'names': j['names'],
                          'station_m': round(line.project(p), 2),
                          'extent_xz': [round(v, 2) for v in ext.bounds]})
    env = sh.box(*study.OUTER)
    return {
        'name': 'AndelReturn route contract v1',
        'base_sha': BASE_SHA,
        'frame': 'game metres from Anděl: +X east, +Z north, +Y up (lidar_m is Bpv height above sea level)',
        'route': 'legal return rank 1, Na Bělidle cut eastbound to the shipped Nádražní stub',
        'length_m': round(line.length, 2),
        'centreline_xz': [[round(x, 2), round(z, 2)] for x, z in sh.get_coordinates(line)],
        'legs': legs,
        'junctions': junctions,
        'joins': study.build()['routes'][0]['joins'],
        'stone_m2': round(stone.area, 1), 'road_m2': round(road.area, 1), 'footway_m2': round(side.area, 1),
        'bake_envelope': {'outer': list(study.OUTER),
                          'road_m2_outside': round(road.difference(env).area, 1),
                          'footway_m2_outside': round(side.difference(env).area, 1),
                          'note': 'street.py tiles stop at surfaces.OUTER; study.extend() clips to it'},
        'street_tiles': sorted([list(t[:2]) for t in __import__('partition').tiles() if study.active(t)]),
        'kerb_groups': sorted(study.kerb_groups()),
        'marks': 'marks.csv (suggested from OSM tags, not surveyed)',
        'sources': {
            'osm': study.routes()['licence'] + f", snapshot retrieved {study.routes()['retrieved']}",
            'lidar': 'ČÚZK DMR 5G sheet PRAH72 (profile.csv); Atom feed rights statement: "žádné podmínky neplatí"',
        },
        'sha256': {n: sha(n) for n in PINNED},
    }


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    t = text()
    out = HERE / 'contract.json'
    if a.check:
        ok = out.exists() and out.read_text(encoding='utf-8') == t
        print('contract.json current' if ok else 'contract.json STALE')
        return 0 if ok else 1
    out.write_text(t, encoding='utf-8')
    print('wrote', out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
