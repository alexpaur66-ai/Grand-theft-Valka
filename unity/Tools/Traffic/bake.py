"""Create eleven independent lanes from the district's street extract.
© OpenStreetMap contributors, ODbL 1.0. See README.md for assumptions.
"""
from pathlib import Path
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Smichov'))
from geometry import RES, samples
from konvarce_grade import SPUR
from surfaces import layer, make_layers

OUTPUT = HERE.parents[1] / 'Assets/PragueDrive/Resources/Traffic'
TERMINAL = layer('terminal')
ROADS = layer('roads')['features']


def chain(number, start=0, end=None, right=0, roads=ROADS):
    """Sample a named road feature, optionally in reverse on a two-way road."""
    feature = roads[abs(number)]
    if (feature['bridge'] or feature['tunnel'] or feature['detail'] == 'pedestrian'
            or feature['kind'] not in ('major_road', 'minor_road')
            or number < 0 and feature['oneway']):
        raise ValueError(f'Unsupported street {number}')
    line = sh.LineString(feature['xz'])
    if number < 0:
        line = sh.reverse(line)
    end = end if end is not None else line.length
    s = np.linspace(start, end, int((end-start)*2+1))
    p = sh.get_coordinates(sh.line_interpolate_point(line, s))
    tangent = np.gradient(p, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    if not np.isscalar(right):
        right = np.interp(s, *np.array(right).T)[:, None]
    return p + tangent[:, ::-1]*[1,-1]*right


def fit(*parts, radius=10.8, bends=()):
    """Round joins, open up tight turns, then sample the driven line every metre."""
    line = sh.LineString(np.vstack(parts))
    x = sh.get_coordinates(sh.line_interpolate_point(line, np.arange(0, line.length, .25)))
    pad = int(radius*12)
    g = np.exp(-.5*(np.arange(-pad, pad+1)/4/radius)**2)
    g /= g.sum()
    y = np.column_stack([np.convolve(np.pad(v, pad, mode='edge'), g, 'valid') for v in x.T])
    if bends:
        tangent = np.gradient(y, axis=0)
        tangent /= np.linalg.norm(tangent, axis=1)[:, None]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(y, axis=0), axis=1))]
        offset = sum(delta*np.exp(-.5*((s-centre)/width)**2) for centre, delta, width in bends)
        y += tangent[:, ::-1]*[1, -1]*offset[:, None]
    lane = sh.LineString(y)
    return sh.get_coordinates(sh.line_interpolate_point(lane, np.arange(int(lane.length)+1)))


def lanes():
    # The northbound carriageway narrows at the parked cars before the
    # Ostrovského turn. Leave the tram corridor before it pinches again.
    yield 'Radlická', 1, 88, 11.6, [(697, 1), (812, -1)], fit(
        chain(25, 10, right=1.65), chain(605, right=1.65),
        chain(442, end=289, right=[(0,1.72), (171,1.72), (202,.4), (219,-.52),
                                  (253,-.52), (272,1.2), (289,1.1)]),
        chain(912, right=[(0,.4), (20,1.58), (75,1.58), (92,1.15)]),
        chain(577, end=26.5, right=1.15), chain(-39, end=79, right=1.4),
        bends=[(694.5,-3.15,7.5), (806,1.25,6)])

    # Turn west on the motor road before the Anděl tram and pedestrian area.
    yield 'Radlická north junction', 0, 32, 9.3, [(111, 1)], fit(
        chain(675, start=147, end=265, right=.98),
        chain(3, start=7.5, end=152, right=.97), bends=[(108,-2.8,7)])

    # Ease towards the shoulder at the visibility gates. Stop short of the
    # steep cross slope at the southern end of the mapped dual carriageway.
    yield 'Dobříšská south', 3, 119, 13.2, [(474, 1)], fit(
        chain(0, start=11, end=508, right=[(0,2.37), (39,1.56), (471,1.56), (507,2.37)]))
    yield 'Dobříšská north', 2, 40, 12.7, [(447, 1)], fit(
        chain(1, start=48, end=518, right=[(49,2.37), (85,1.56), (476,1.56), (515,2.37)]))

    # Pass the parked pair at the top of Kroupova. Stay off adjacent
    # Pod Závěrkou, where the approximate terrain has excessive crossfall.
    # The van waits in view, so stop beyond the mapped turn into K Závěrce.
    yield 'Kroupova', 4, 44, 6.55, [], fit(
        chain(106, start=12, end=175, right=[(0,-1.15), (31,-1.15), (55,.65), (111,.7), (150,.55)]),
        radius=3.5)
    yield 'Kováků', 0, 60, 7.25, [(189, 1)], fit(
        chain(-295, start=12, right=1.15), chain(-178, start=86, end=139, right=1.18),
        radius=11.5, bends=[(186.5,-2.3,7.2)])

    # Use the one-way right-turn link, then keep right down Nádražní.
    # Stay right on both arms of the second turn so the GT can pass.
    terminal = TERMINAL['street']
    yield 'Ostrovského', 2, 39, 8.3, [(139, 1), (227, 1)], fit(
        chain(0, end=134, right=[(100,1.48), (134,.3)], roads=terminal),
        chain(6, right=-.55, roads=terminal),
        chain(4, start=37.2, right=[(37,.5), (60,1.55), (85,1.55), (109,.4)], roads=terminal),
        chain(-5, right=[(0,.4), (24,1.45)], roads=terminal),
        chain(2, end=77, right=1.25, roads=terminal),
        radius=8.5, bends=[(134,-.95,7), (220,.4,2.7), (225.7,-1.4,6.1), (231,.5,2.7)])

    # Past Pod Děvínem the street continues south to the map edge.
    # The clipped feature ends partway along the first segment of SPUR.
    south = dict(ROADS[537], xz=[*ROADS[537]['xz'], *SPUR[1:]])
    yield 'Na Konvářce', 3, 18, 7.25, [], fit(
        chain(0, start=12, end=210, right=1.54, roads=[south]), radius=5)

    # Passing traffic on two stretches of the main drive that had none.
    # README.md records the source checks and measured clearances.
    # Radlická northbound towards Anděl, beyond the Ostrovského turn of the
    # first lane. Between the kerb-side fleet cars at 326 m and 371-384 m and
    # the street-running tram there is no room for a car, so start after the
    # last of them. Stop before the parked pair on the final section.
    yield 'Radlická to Anděl', 4, 20, 9.7, [], fit(
        chain(442, start=392, end=564, right=2.3), radius=8)

    # Křížová in both directions on its two-way section. Fleet cars are
    # parked on both kerbs, so each car runs only between two of them and
    # stops behind the next one as if giving way. The GT line runs on the
    # centre of this 7 m street, so both cars keep hard right and pass the
    # line with less than the usual margin (NARROW_ROUTE_GAP).
    yield 'Křížová downhill', 1, 30, 9.7, [], fit(
        chain(182, start=318, right=2.25), chain(854, end=264, right=2.25), radius=5)
    yield 'Křížová uphill', 0, 40, 9.7, [], fit(
        chain(-854, start=206, right=2.25), chain(-182, end=14, right=2.25), radius=5)

# Minimum gap between a padded traffic box and the GT line. A GT exactly on
# the line keeps 1.85 - 0.915 m clear of the padded box by default. Two-way
# streets where the line follows the centre allow a smaller, exact gap:
# padded 0.95 m leaves 0.95 + 0.14 - 0.915 = 0.175 m to the real bodies.
ROUTE_GAP = 1.85
NARROW_ROUTE_GAP = .95
NARROW = {'Křížová downhill', 'Křížová uphill'}
# Opposite lanes on one street may run closer than 6 m when the padded
# bodies stay apart. Neither car has to react to the other.
ONCOMING = {frozenset(NARROW)}


def clearance(name, points, asphalt, track, route, peers):
    lane = sh.LineString(points)
    for other, peer in peers:
        oncoming = frozenset((name, other)) in ONCOMING
        if lane.distance(peer) < (2*1.04 + .4 if oncoming else 6):
            raise ValueError(f'Conflicting traffic paths near {name}')
    peers.append((name, lane))
    # Check a larger body than any actual traffic model, including the swing
    # of its overhangs. Ground.bytes and placed obstacles are checked in C#.
    s = np.arange(0, len(points)-1, .25)
    i = s.astype(int)
    p = points[i] + (s-i)[:, None]*(points[i+1]-points[i])
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    right = t[:, ::-1]*[1, -1]
    boxes = sh.polygons(np.stack([p + a*1.04*right + b*2.26*t
                                 for a, b in [(-1,-1), (-1,1), (1,1), (1,-1)]], axis=1))
    if not np.all(sh.contains(asphalt, boxes)):
        raise ValueError(f'{name} leaves the carriageway')
    gap = sh.distance(boxes, track).min()
    road = sh.distance(boxes, route).min()
    if gap < 1.78 or road < (NARROW_ROUTE_GAP if name in NARROW else ROUTE_GAP):
        raise ValueError(f'{name} encroaches on tram or player clearance')
    print(f'{name}: {len(points)-1} m, nearest GT line {road:.2f} m, nearest tram line {gap:.2f} m')


def schedule(path, cruise, turns, zebra):
    s = np.arange(len(path))
    heading = np.unwrap(np.arctan2(*np.gradient(path, axis=0).T))
    curvature = np.abs(np.convolve(np.gradient(heading), np.ones(5)/5, 'same'))
    speed = np.minimum(cruise, np.sqrt(1.85 / np.maximum(.001, curvature)))
    crosses = sh.dwithin(sh.points(path), zebra, 3.25)
    speed[crosses] = np.minimum(speed[crosses], 5.4)
    # Work back from each corner or crossing to start braking in advance.
    for i in range(len(speed)-2, -1, -1):
        speed[i] = min(speed[i], np.sqrt(speed[i+1]**2 + 2*2.1))
    signal = np.zeros_like(s)
    for corner, turn in turns:
        signal[(s >= corner-26) & (s < corner+7)] = turn
    return speed, signal, crosses.astype(int)


def main():
    asphalt = make_layers()['asphalt']
    sh.prepare(asphalt)
    track = sh.LineString(np.loadtxt(RES.parent/'Transit/Track.csv', delimiter=',', skiprows=1)[:, :2])
    route = sh.LineString(samples()[:, [1,3]])
    zebra = sh.MultiLineString([r['xz'] for r in ROADS if r['detail'] == 'crossing'] +
                               [r['xz'] for r in TERMINAL['crossing']])
    peers = []
    rows = ['x,z,limit,signal,crossing']
    for name, model, start, speed, turns, points in lanes():
        clearance(name, points, asphalt, track, route, peers)
        limit, signal, crosses = schedule(points, speed, turns, zebra)
        rows.append(f'@{name},{model},{start}')
        rows.extend(f'{x:.4f},{z:.4f},{v:.3f},{turn},{cross}' for (x,z),v,turn,cross
                    in zip(points, limit, signal, crosses))
    data = ('\n'.join(rows)+'\n').encode('utf8')
    if '--check' in sys.argv[1:]:
        if (OUTPUT/'Lanes.csv').read_bytes() != data:
            sys.exit('Lanes.csv differs from the baker output')
        print('Lanes.csv matches the baker output')
        return
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT/'Lanes.csv').write_bytes(data)


if __name__ == '__main__':
    main()
