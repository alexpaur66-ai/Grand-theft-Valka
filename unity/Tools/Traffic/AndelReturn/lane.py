"""One civilian lane over the Anděl public return (tasks 476–478).

Builds the driven line for a single passing car: shipped Na Bělidle east from
its west end, the #324 return (pinned contract), then Nádražní north to the end
of OSM way 57403672. Every leg is OSM `oneway=yes` in the driving direction.
Lane offsets, speeds and corner shaping are game design values.

Map data © OpenStreetMap contributors, ODbL 1.0 (via the #324 snapshot).
"""
import json
import sys
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
PIN = HERE / 'pinned'          # filled by pinned.py from git; not committed
# Once #324 and #334 are on main their files are read in place instead.
SOURCES = {'contract.json': TOOLS / 'Smichov/AndelReturn/contract.json',
           'layout.json': TOOLS / 'Smichov/ReturnMarkings/layout.json'}


def source(name, pin):
    local = SOURCES[name]
    return local if pin is None and local.exists() else (pin or PIN) / name
NAME, MODEL, START, CRUISE = 'Na Bělidle return', 0, 0, 8.3

# OSM way 608944896 (Na Bělidle) starts at node 338749426; the #324 contract
# starts at the old cut on the same way. OSM way 57403672 (Nádražní) ends at
# node 5372603942. Positions from the #324 snapshot projected by its route.py.
WEST_END = (52.783, -52.311)
NORTH_END = [(68.018, -120.829), (67.732, -120.162)]

# Corner (station along the fitted lane, +1 right / -1 left) is derived, but the
# shaping offsets are design values fitted so the padded body stays on paving.
RADIUS = 7.0                  # 5.65 m tightest radius >= 5.57 m at 24° lock
BENDS = ((668, -.6, 4),)      # keep the inside of the Nádražní right turn on paving


def contract(pin=None):
    return json.loads(source('contract.json', pin).read_text(encoding='utf-8'))


def zebras(pin=None):
    layout = json.loads(source('layout.json', pin).read_text(encoding='utf-8'))
    return [(i['x'], i['z'], i['osm_node']) for i in layout['items'] if i['kind'] == 'zebra']


def fit(points, radius=RADIUS, bends=BENDS):
    """Same rounding as Traffic/bake.py fit(): Gaussian smoothing, 1 m samples."""
    line = sh.LineString(points)
    x = sh.get_coordinates(sh.line_interpolate_point(line, np.arange(0, line.length, .25)))
    pad = int(radius*12)
    g = np.exp(-.5*(np.arange(-pad, pad+1)/4/radius)**2)
    g /= g.sum()
    y = np.column_stack([np.convolve(np.pad(v, pad, mode='edge'), g, 'valid') for v in x.T])
    if bends:
        t = np.gradient(y, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(y, axis=0), axis=1))]
        offset = sum(d*np.exp(-.5*((s-c)/w)**2) for c, d, w in bends)
        y += t[:, ::-1]*[1, -1]*offset[:, None]
    lane = sh.LineString(y)
    return sh.get_coordinates(sh.line_interpolate_point(lane, np.arange(int(lane.length)+1)))


def raw_path(pin=None):
    c = contract(pin)['centreline_xz']
    return np.array([WEST_END, *c, *NORTH_END], dtype=float)


def heading(points):
    t = np.gradient(points, axis=0)
    return np.unwrap(np.arctan2(t[:, 0], t[:, 1]))


def offset(points, pin=None):
    """Lane station of contract station 0 (the old Na Bělidle cut)."""
    cut = contract(pin)['centreline_xz'][0]
    return int(np.argmin(np.linalg.norm(points - cut, axis=1)))


def corners(points, pin=None, threshold=np.radians(45)):
    """(station, turn) at each #324 junction the lane turns at by more than 45°:
    +1 right, -1 left (the sign convention of Traffic/bake.py)."""
    h, base, out = heading(points), offset(points, pin), []
    for j in contract(pin)['junctions']:
        i = int(np.argmin(np.linalg.norm(points - j['xz'], axis=1)))
        a, b = max(0, i-20), min(len(h)-1, i+20)
        d = h[b] - h[a]
        if abs(d) > threshold and not (out and i - out[-1][0] < 15):
            out.append((i, 1 if d > 0 else -1))
    return out


def schedule(points, cruise, turns, zebra_xz):
    """bake.py schedule() with the #334 zebras as the crossing layer."""
    s = np.arange(len(points))
    h = heading(points)
    curvature = np.abs(np.convolve(np.gradient(h), np.ones(5)/5, 'same'))
    speed = np.minimum(cruise, np.sqrt(1.85/np.maximum(.001, curvature)))
    zebra = sh.MultiPoint(zebra_xz) if len(zebra_xz) else sh.MultiPoint()
    crosses = sh.dwithin(sh.points(points), zebra, 3.25)
    speed[crosses] = np.minimum(speed[crosses], 5.4)
    for i in range(len(speed)-2, -1, -1):
        speed[i] = min(speed[i], np.sqrt(speed[i+1]**2 + 2*2.1))
    signal = np.zeros_like(s)
    for corner, turn in turns:
        signal[(s >= corner-26) & (s < corner+7)] = turn
    return speed, signal, crosses.astype(int)


def build(pin=None):
    points = fit(raw_path(pin))
    turns = corners(points, pin)
    limit, signal, crosses = schedule(points, CRUISE, turns, [z[:2] for z in zebras(pin)])
    return points, turns, limit, signal, crosses


def rows(pin=None, road=None):
    """Lanes.csv rows for this lane. With `road` (asphalt ∪ stone), refuse a
    padded body (1.04 × 2.26 m, as Traffic/bake.py) that leaves the paving."""
    points, _, limit, signal, crosses = build(pin)
    if road is not None:
        s = np.arange(0, len(points)-1, .25)
        i = s.astype(int)
        p = points[i] + (s-i)[:, None]*(points[i+1]-points[i])
        t = np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        r = t[:, ::-1]*[1, -1]
        b = sh.polygons(np.stack([p + a*1.04*r + c*2.26*t for a, c in
                                  [(-1, -1), (-1, 1), (1, 1), (1, -1)]], axis=1))
        if not np.all(sh.contains(road, b)):
            raise ValueError(f'{NAME} leaves the carriageway')
    out = [f'@{NAME},{MODEL},{START}']
    out += [f'{x:.4f},{z:.4f},{v:.3f},{t},{c}' for (x, z), v, t, c
            in zip(points, limit, signal, crosses)]
    return out


if __name__ == '__main__':
    p, t, *_ = build()
    print(len(p) - 1, 'm', t)
