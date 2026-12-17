"""Measure how much of each Anděl frontage the GT driver sees (task 131).

Read-only: uses the house generator's baseline footprints, base levels,
eaves and styles before the surveyed façade replacements. This keeps the
original ranking reproducible. It integrates the solid angle of each
street wall from the GT eye in both driving directions.

    python3 unity/Tools/Architecture/CornerStudy/visibility.py           # table
    python3 unity/Tools/Architecture/CornerStudy/visibility.py --json    # writes visibility.json

Method (repeatable, no randomness):
- Eye on the route centreline (Resources/Smichov/Route.csv) every 2 m from
  s 0 to s END, 1.085 m above the road (the GT seat eye). Outbound looks
  along increasing s, inbound along decreasing s.
- Horizontal field of view ±50° about the travel heading (the 68° vertical
  view at 16:9 is about 100° wide).
- Every outside wall of every footprint within 70 m is cut into 1 m strips
  from its base to its eaves (`Building.base`, `Building.eaves`). A strip
  counts when it faces the eye and the 2D sight line misses every other
  footprint (heights ignored, so a low building hides a tall one behind it:
  conservative for the far building).
- Strip solid angle = width · cos(incidence) / distance · (angle to top −
  angle to base). Summed over the eye positions times the 2 m step, the
  unit is steradian-metres of drive (sr·m).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parents[1] / 'Smichov'
sys.path.insert(0, str(SMICHOV))

import numpy as np  # noqa: E402
from shapely import LineString, STRtree  # noqa: E402

import buildings as B  # noqa: E402  (read-only use of the generator)

END = 260.0          # route metres: Anděl crossing to just past the Radlická turn
STEP = 2.0
EYE = 1.085
HALF_FOV = math.radians(50)
RADIUS = 70.0
STRIP = 1.0

# OSM way ids for the names used in the report. Game id = 2**45 + way id.
NAMES = {
    8111177: 'Smíchov synagogue (Plzeňská)',
    30635555: 'Palác Anděl (Plzeňská)',
    30635554: 'Plzeňská / Radlická corner block',
    382843342: 'Nový Smíchov',
    28911639: 'Plzeňská 232/4',
    28911640: 'Plzeňská 23/2',
    30632448: 'Plzeňská 14 hotel (north side, west)',
    15067921: 'palác Křižík (Radlická)',
}


def way(game_id):
    """OSM id: ways are 2**45 + id, multipolygon relations 3 * 2**44 + id."""
    value = int(game_id)
    return value - 3*2**44 if value >= 3*2**44 else value - 2**45


def kind(game_id):
    return 'relation' if int(game_id) >= 3*2**44 else 'way'


def route():
    s = B.samples()
    # Keep the first sample past the end so interpolation never clamps.
    return s[:int(np.searchsorted(s[:, 0], END + STEP)) + 1]


def eyes():
    r = route()
    out = []
    for s in np.arange(0, END + 1e-6, STEP):
        x = np.interp(s, r[:, 0], r[:, 1])
        y = np.interp(s, r[:, 0], r[:, 2])
        z = np.interp(s, r[:, 0], r[:, 3])
        lo, hi = max(0.0, s - 1), s + 1
        a = np.array([np.interp(hi, r[:, 0], r[:, 1]), np.interp(hi, r[:, 0], r[:, 3])])
        b = np.array([np.interp(lo, r[:, 0], r[:, 1]), np.interp(lo, r[:, 0], r[:, 3])])
        t = a - b
        t /= np.linalg.norm(t)
        out.append((float(s), float(x), float(y) + EYE, float(z), t))
    return out


def houses():
    """Every generated house within RADIUS of the measured stretch, plus the Anděl landmark outline."""
    city = B.City()
    line = LineString(route()[:, (1, 3)])
    found = []
    for index, (record, shape) in enumerate(city.parcels):
        if shape.distance(line) > RADIUS:
            continue
        if record['id'] in B.ANDEL:
            # Owned by Architecture/Andel; an occluder only.
            found.append((record, shape, None))
            continue
        house = B.Building(record, shape, city.parts[index], city, defaultdict(B.Batch),
                           palace_front=False, surveyed_fronts=False, radlicka_front=False)
        found.append((record, shape, house))
    return found


def measure():
    found = houses()
    shapes = [shape for _, shape, _ in found]
    tree = STRtree(shapes)
    eye_list = eyes()
    totals = {}
    for k, (record, shape, house) in enumerate(found):
        if house is None:
            continue
        per = {'outbound': 0.0, 'inbound': 0.0}
        peak = {'outbound': (0.0, None), 'inbound': (0.0, None)}
        faces = []
        for a, b in B.edges(shape):
            length = math.dist(a, b)
            if length < .5:
                continue
            tx, tz = (b[0]-a[0])/length, (b[1]-a[1])/length
            n = int(math.ceil(length/STRIP))
            us = (np.arange(n)+.5)*length/n
            pts = [(a[0]+u*tx, a[1]+u*tz) for u in us]
            faces.append((tx, tz, length/n, pts))
        for s, ex, ey, ez, t in eye_list:
            seen = {'outbound': 0.0, 'inbound': 0.0}
            for tx, tz, w, pts in faces:
                nx, nz = tz, -tx  # outward, as in buildings.Wall
                for px, pz in pts:
                    dx, dz = ex-px, ez-pz
                    d = math.hypot(dx, dz)
                    if d < .5:
                        continue
                    facing = (dx*nx+dz*nz)/d
                    if facing <= 0:
                        continue
                    ray = LineString([(ex, ez), (px+nx*.05, pz+nz*.05)])
                    hit = False
                    for j in tree.query(ray, predicate='intersects'):
                        if j != k:
                            hit = True
                            break
                    if hit:
                        continue
                    va = math.atan2(house.eaves-ey, d)-math.atan2(house.base-ey, d)
                    omega = w*facing/d*va
                    look = np.array([-dx, -dz])/d
                    for key, sign in (('outbound', 1), ('inbound', -1)):
                        if math.acos(max(-1, min(1, float(look @ (sign*t))))) <= HALF_FOV:
                            seen[key] += omega
            for key in seen:
                per[key] += seen[key]*STEP
                if seen[key] > peak[key][0]:
                    peak[key] = (seen[key], s)
        if per['outbound']+per['inbound'] <= 0:
            continue
        totals[record['id']] = {
            'osm': f"{kind(record['id'])}/{way(record['id'])}",
            'name': NAMES.get(way(record['id']), ''),
            'style': house.style,
            'height_m': round(house.height, 2),
            'storeys': house.stories,
            'base_m': round(house.base, 2),
            'eaves_m': round(house.eaves, 2),
            'rise_m': round(house.rise, 2),
            'walls': house.walls,
            'arcade': house.arcade,
            'outbound_sr_m': round(per['outbound'], 2),
            'inbound_sr_m': round(per['inbound'], 2),
            'outbound_peak_sr': round(peak['outbound'][0], 4),
            'outbound_peak_s': peak['outbound'][1],
            'inbound_peak_sr': round(peak['inbound'][0], 4),
            'inbound_peak_s': peak['inbound'][1],
        }
    ranked = sorted(totals.items(), key=lambda kv: -(kv[1]['outbound_sr_m']+kv[1]['inbound_sr_m']))
    return {
        'about': 'Integrated solid angle of generated house walls seen from the GT eye, route s 0 to %.0f m. '
                 'See visibility.py for the method. Unit: steradian-metres of drive.' % END,
        'route_end_m': END, 'step_m': STEP, 'eye_m': EYE, 'half_fov_deg': 50, 'strip_m': STRIP,
        'buildings': [dict(id=k, **v) for k, v in ranked],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--json', action='store_true', help='write visibility.json next to this script')
    parser.add_argument('--check', action='store_true', help='fail if visibility.json differs')
    args = parser.parse_args()
    result = measure()
    text = json.dumps(result, ensure_ascii=False, indent=1) + '\n'
    target = HERE / 'visibility.json'
    if args.check:
        if target.read_text(encoding='utf-8') != text:
            raise SystemExit('visibility.json is stale: rerun with --json')
        print('visibility.json matches')
        return
    if args.json:
        target.write_text(text, encoding='utf-8')
    for row in result['buildings'][:14]:
        print('%-15s %-18s %-36s %-8s h %5.1f out %7.2f in %7.2f' % (
            row['id'], row['osm'], row['name'], row['style'], row['height_m'],
            row['outbound_sr_m'], row['inbound_sr_m']))


if __name__ == '__main__':
    main()
