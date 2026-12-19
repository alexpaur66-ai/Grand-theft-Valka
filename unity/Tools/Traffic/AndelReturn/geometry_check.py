"""Offline lane checks against a scratch repo with #324 installed.

  python3 unity/Tools/Traffic/AndelReturn/geometry_check.py --repo SCRATCH [--write]

Measures: padded body (1.04 × 2.26 m half sizes, as Traffic/bake.py) on paving,
turn radius vs the 24° lock, direction against each OSM one-way leg, distance to
the 11 shipped lanes, the tram line and the GT line. Writes geometry.json.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lane  # noqa: E402

LOCK = np.radians(24)
WHEELBASE = {0: 2.48, 5: 2.42}   # bake axle 1.24 m half; city saloon 1.21 m half


def boxes(points, hw=1.04, hl=2.26):
    s = np.arange(0, len(points)-1, .25)
    i = s.astype(int)
    p = points[i] + (s-i)[:, None]*(points[i+1]-points[i])
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    r = t[:, ::-1]*[1, -1]
    return s, sh.polygons(np.stack([p + a*hw*r + b*hl*t for a, b in
                                    [(-1, -1), (-1, 1), (1, 1), (1, -1)]], axis=1))


def wrong_way(points, pin):
    """Smallest cos between lane heading and the OSM way direction on each leg."""
    c = lane.contract(pin)
    worst = 1.0
    legs = [((lane.WEST_END), tuple(c['centreline_xz'][0]))]
    legs += [(tuple(l['from_xz']), tuple(l['to_xz'])) for l in c['legs']]
    legs += [((72.68, -131.81), lane.NORTH_END[-1])]
    t = np.gradient(points, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    for a, b in legs:
        seg = sh.LineString([a, b])
        d = np.subtract(b, a) / np.linalg.norm(np.subtract(b, a))
        near = sh.distance(sh.points(points), seg) < 1.5
        ends = np.linalg.norm(points - a, axis=1) > 12
        ends &= np.linalg.norm(points - b, axis=1) > 12
        sel = near & ends
        if sel.any():
            worst = min(worst, float((t[sel] @ d).min()))
    return worst


def measure(repo, pin=lane.PIN, points=None):
    sys.path[:0] = [str(repo/'unity/Tools/Smichov'), str(repo/'unity/Tools/Traffic')]
    from surfaces import make_layers
    from geometry import samples, RES
    L = make_layers()
    road = sh.union(L['asphalt'], L['stone'])
    sh.prepare(road)
    if points is None:
        points = lane.build(pin)[0]
    s, b = boxes(points)
    on = sh.contains(road, b)
    off = np.array([sh.area(sh.difference(x, road)) for x in b])
    worst = sh.distance(sh.points(sh.get_coordinates(b)), road)
    h = lane.heading(points)
    k = np.abs(np.convolve(np.gradient(h), np.ones(5)/5, 'same'))
    radius = 1/np.maximum(k, 1e-6)
    track = sh.LineString(np.loadtxt(RES.parent/'Transit/Track.csv', delimiter=',', skiprows=1)[:, :2])
    route = sh.LineString(samples()[:, [1, 3]])
    shipped, name = [], None
    for row in (RES.parent/'Traffic/Lanes.csv').read_text().splitlines()[1:]:
        if row.startswith('@'):
            shipped.append([row, []])
        else:
            shipped[-1][1].append([float(v) for v in row.split(',')[:2]])
    mine = sh.LineString(points)
    peers = {x[0].split(',')[0]: round(float(mine.distance(sh.LineString(x[1]))), 2)
             for x in shipped if x[0].split(',')[0] != '@' + lane.NAME}
    rail = sh.distance(b, track)
    bad = s[off > .01]
    runs = []
    for v in bad:
        if runs and v - runs[-1][1] <= .5:
            runs[-1][1] = float(v)
        else:
            runs.append([float(v), float(v)])
    return {
        'off_paving_runs': runs,
        'length_m': len(points)-1,
        'corners': lane.corners(points, pin),
        'body_on_paving_fraction': float(on.mean()),
        'body_off_paving_max_m2': round(float(off.max()), 3),
        'body_off_paving_worst_station': float(s[int(off.argmax())]),
        'min_turn_radius_m': round(float(radius.min()), 2),
        'lock_radius_m': {str(m): round(w/np.tan(LOCK), 2) for m, w in WHEELBASE.items()},
        'min_direction_cos': round(wrong_way(points, pin), 4),
        'nearest_shipped_lane_m': min(peers.values()),
        'shipped_lane_distances_m': peers,
        'nearest_tram_line_m': round(float(rail.min()), 2),
        'tram_line_within_1_78m_stations': [float(x) for x in s[rail < 1.78][[0, -1]]] if (rail < 1.78).any() else [],
        'nearest_gt_line_m': round(float(sh.distance(b, route).min()), 2),
    }


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', type=Path, required=True)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    r = measure(a.repo.resolve())
    print(json.dumps(r, indent=1, ensure_ascii=False))
    if a.write:
        (HERE/'geometry.json').write_text(json.dumps(r, indent=1, ensure_ascii=False)+'\n', encoding='utf-8')
