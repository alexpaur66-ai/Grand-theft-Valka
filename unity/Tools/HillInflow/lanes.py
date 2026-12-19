"""Rare local cars on the Na Konvářce climb and on Pod Závěrkou.

Writes Assets/PragueDrive/Resources/Traffic/HillClimb.csv in the format of
Lanes.csv (see unity/Tools/Traffic). The lane builders and the speed schedule
are the ones in Tools/Traffic/bake.py. The street centrelines are © OpenStreetMap
contributors, ODbL 1.0. The lane offsets, speeds, the extent of the Pod
Závěrkou lanes and the models are game design choices.
"""
from pathlib import Path
import gzip
import struct
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / 'Traffic'))
import bake  # noqa: E402  (Tools/Traffic/bake.py; also puts Tools/Smichov on the path)
from surfaces import make_layers  # noqa: E402

OUTPUT = HERE.parents[1] / 'Assets/PragueDrive/Resources/Traffic/HillClimb.csv'
ROADS = bake.ROADS
# Feature numbers in the 'roads' layer, checked by name and end points below.
KRIZOVA, MOUTH, CLIMB = 182, 109, 108
DEVINEM, ZAVERKOU = 334, 338
JUNCTION = (-75.33, -1956.33)   # OSM: Pod Závěrkou leaves Pod Děvínem
MOUTH_POINT = (107.54, -1789.68)
# How far up Pod Závěrkou the two lanes reach. The ground has too much
# crossfall further on; Checks/HillInflow measures this.
ZAVERKOU_REACH = 110.0
CLIMB_END = 135.0           # metres along the second climb way; the car stops 18 m before the junction
APPROACH = 70.0


def obstacles():
    """The solid boxes baked into Ground.bytes (x, z, half width, half length, yaw degrees)."""
    with gzip.open(bake.RES/'Ground.bytes', 'rb') as f:
        magic, groups, count = struct.unpack('<4sII', f.read(12))
        if magic != b'PG01':
            raise ValueError('Expected PG01 ground')
        for _ in range(groups):
            _, n = struct.unpack('<BI', f.read(5))
            f.read(n*36)
        return np.frombuffer(f.read(count*20), '<f4').reshape(count, 5).astype(float)


def solids():
    """Every baked box as a polygon, with an index for range queries."""
    boxes = []
    for x, z, a, b, yaw in obstacles():
        r = np.radians(yaw)
        c, s = np.cos(r), np.sin(r)
        # Width along local X, length along local Z; yaw clockwise from +Z.
        corners = [(x + u*a*c + v*b*s, z - u*a*s + v*b*c) for u, v in ((-1,-1), (1,-1), (1,1), (-1,1))]
        boxes.append(sh.Polygon(corners))
    return np.array(boxes, dtype=object), sh.STRtree(boxes)


def free_run(feature, start, end, prefer, asphalt, boxes, tree, reverse=False, step=1.0,
             half=1.04+.12, length=2.26+.12, reach=2.1, rate=.22):
    """Lateral offsets (right of travel) that keep a padded car body on the asphalt
    and clear of every baked box, as close as possible to `prefer`. Dynamic
    programming over one-metre stations, the offset changing by at most `rate`
    per metre. Returns (station, offset) pairs for bake.chain."""
    line = sh.LineString(ROADS[feature]['xz'])
    if reverse:
        line = sh.reverse(line)
    stations = np.arange(start, end+.01, step)
    p = sh.get_coordinates(sh.line_interpolate_point(line, stations))
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    right = t[:, ::-1]*[1, -1]
    offsets = np.round(np.arange(-reach, reach+.001, .1), 2)
    ok = np.zeros((len(stations), len(offsets)), bool)
    for i in range(len(stations)):
        centres = p[i] + offsets[:, None]*right[i]
        shapes = sh.polygons(np.stack([centres + a*half*right[i] + b*length*t[i]
                                       for a, b in [(-1,-1), (-1,1), (1,1), (1,-1)]], axis=1))
        inside = sh.contains(asphalt, shapes)
        for k in np.flatnonzero(inside):
            ok[i, k] = not len(tree.query(shapes[k], predicate='intersects'))
    pref = prefer(stations) if callable(prefer) else np.full(len(stations), prefer)
    big = 1e6
    cost = np.full((len(stations), len(offsets)), big)
    came = np.zeros(cost.shape, int)
    span = int(round(rate*step/.1))
    for i in range(len(stations)):
        here = np.where(ok[i], (offsets-pref[i])**2, big)
        if i == 0:
            cost[0] = here
            continue
        for k in range(len(offsets)):
            lo, hi = max(0, k-span), min(len(offsets), k+span+1)
            j = lo + int(np.argmin(cost[i-1, lo:hi] + .6*(offsets[lo:hi]-offsets[k])**2))
            came[i, k] = j
            cost[i, k] = here[k] + cost[i-1, j] + .6*(offsets[j]-offsets[k])**2
    k = int(np.argmin(cost[-1]))
    if cost[-1, k] >= big:
        bad = int(np.flatnonzero(~ok.any(axis=1))[0]) if (~ok.any(axis=1)).any() else -1
        raise ValueError(f'No clear line along feature {feature}: nothing fits at station {stations[bad] if bad >= 0 else "?"}')
    chosen = np.zeros(len(stations))
    for i in range(len(stations)-1, -1, -1):
        chosen[i] = offsets[k]
        k = came[i, k]
    return list(zip(stations.tolist(), chosen.tolist()))


LENGTH = {n: sh.LineString(ROADS[n]['xz']).length for n in (KRIZOVA, MOUTH, CLIMB, DEVINEM, ZAVERKOU)}


def along(feature, point):
    return sh.LineString(ROADS[feature]['xz']).project(sh.Point(point))


def expect():
    for number, name, first in ((KRIZOVA, 'Křížová', (105.84, -2031.16)),
                                (MOUTH, 'Na Konvářce', (107.54, -1789.68)),
                                (CLIMB, 'Na Konvářce', (-54.77, -1849.43)),
                                (DEVINEM, 'Pod Děvínem', (-54.77, -1761.74)),
                                (ZAVERKOU, 'Pod Závěrkou', (-75.33, -1956.33))):
        f = ROADS[number]
        if f['name'] != name or np.hypot(*(np.array(f['xz'][0]) - first)) > .05:
            raise ValueError(f'Road feature {number} is not {name}')


def lanes():
    expect()
    asphalt = make_layers()['asphalt']
    sh.prepare(asphalt)
    boxes, tree = solids()

    def run(feature, start, end, prefer, reverse=False):
        return bake.chain(-feature if reverse else feature, start=start, end=end,
                          right=free_run(feature, start, end, prefer, asphalt, boxes, tree, reverse))

    # Křížová runs south to north in this feature. The car comes up from the
    # south, past the Pod Děvínem stops, and turns left into the one-way
    # climb. Na Konvářce is about 6 m of asphalt with the GT line down the
    # middle, so the car keeps right (preferably 1.55 m from the centre) and
    # eases round parked cars and wall ends. The traffic controller stops it
    # behind a GT that sits in its way.
    mouth = along(KRIZOVA, MOUTH_POINT)
    yield 'Na Konvářce climb', 0, 0, 6.2, [(APPROACH + 8, -1)], bake.fit(
        run(KRIZOVA, mouth-APPROACH, mouth, 2.25),
        run(MOUTH, 0, LENGTH[MOUTH], 1.55),
        run(CLIMB, 0, CLIMB_END, 1.55),
        radius=5.5)

    # Pod Děvínem is one-way towards the junction. A car turns left up Pod
    # Závěrkou, drives to a house on the street and stops, and a later car
    # leaves the same way and turns right onto Pod Děvínem.
    s = along(DEVINEM, JUNCTION)
    yield 'Pod Závěrkou in', 2, 0, 5.0, [(40, -1)], bake.fit(
        run(DEVINEM, s-40, s, 1.5),
        run(ZAVERKOU, 0, ZAVERKOU_REACH-16, 1.4),
        radius=5)
    top = LENGTH[ZAVERKOU]
    yield 'Pod Závěrkou out', 3, 0, 5.0, [(ZAVERKOU_REACH+4, 1)], bake.fit(
        run(ZAVERKOU, top-ZAVERKOU_REACH, top, 1.4, reverse=True),
        run(DEVINEM, s, LENGTH[DEVINEM], 1.5),
        radius=3)


def contain(name, points, asphalt, boxes, tree):
    """Same body test as Tools/Traffic/bake.py without its GT-line rule."""
    s = np.arange(0, len(points)-1, .25)
    i = s.astype(int)
    p = points[i] + (s-i)[:, None]*(points[i+1]-points[i])
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    right = t[:, ::-1]*[1, -1]
    boxes = sh.polygons(np.stack([p + a*1.04*right + b*2.26*t
                                 for a, b in [(-1,-1), (-1,1), (1,1), (1,-1)]], axis=1))
    inside = sh.contains(asphalt, boxes)
    if not np.all(inside):
        raise ValueError(f'{name} leaves the carriageway at metre {int(s[~inside][0])}')
    # The real body (0.90 x 2.15 half size) against every baked box.
    body = sh.polygons(np.stack([p + a*.9*right + b*2.15*t for a, b in [(-1,-1), (-1,1), (1,1), (1,-1)]], axis=1))
    hit = tree.query(body, predicate='intersects')
    if hit.shape[1]:
        raise ValueError(f'{name} runs into a baked box at metre {int(s[hit[0][0]])}')


def separation(name, points, rows):
    """Distance to every lane of the main traffic. The two systems do not see each other."""
    lane = sh.LineString(points)
    nearest = min((lane.distance(sh.LineString(other)), other_name) for other_name, other in rows)
    return nearest


def existing():
    rows, name, pts = [], None, []
    for line in (bake.OUTPUT/'Lanes.csv').read_text(encoding='utf-8').splitlines()[1:]:
        if line.startswith('@'):
            if name:
                rows.append((name, np.array(pts)))
            name, pts = line, []
        else:
            x, z = line.split(',')[:2]
            pts.append((float(x), float(z)))
    rows.append((name, np.array(pts)))
    return rows


def build():
    asphalt = make_layers()['asphalt']
    sh.prepare(asphalt)
    zebra = sh.MultiLineString([r['xz'] for r in ROADS if r['detail'] == 'crossing'] +
                               [r['xz'] for r in bake.TERMINAL['crossing']])
    main = existing()
    solid, tree = solids()
    rows = ['x,z,limit,signal,crossing']
    report = []
    for name, model, start, speed, turns, points in lanes():
        contain(name, points, asphalt, solid, tree)
        gap, other = separation(name, points, main)
        if gap < 6:
            raise ValueError(f'{name} comes within {gap:.1f} m of {other}')
        limit, signal, crosses = bake.schedule(points, speed, turns, zebra)
        rows.append(f'@{name},{model},{start}')
        rows.extend(f'{x:.4f},{z:.4f},{v:.3f},{turn},{cross}' for (x, z), v, turn, cross
                    in zip(points, limit, signal, crosses))
        report.append(f'{name}: {len(points)-1} m, nearest main lane {gap:.1f} m ({other[1:]})')
    return ('\n'.join(rows)+'\n').encode('utf8'), report


def main():
    data, report = build()
    print('\n'.join(report))
    if '--check' in sys.argv[1:]:
        if OUTPUT.read_bytes() != data:
            sys.exit('HillClimb.csv differs from the generator output')
        print('HillClimb.csv matches the generator output')
        return
    OUTPUT.write_bytes(data)


if __name__ == '__main__':
    main()
