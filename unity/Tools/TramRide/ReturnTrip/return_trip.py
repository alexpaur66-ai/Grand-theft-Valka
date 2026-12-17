"""Return tram from the Nádražní game terminus towards Anděl: measured study (tasks 287–289).

Reads only committed data. Proves what the current service can and cannot do
for a ride back, builds the northbound/westbound track that the mapped rails
already carry, and measures every right-hand door landing at the nearest
usable pair of stops on it. Writes return.json (report) and ReturnTrack.csv
(a Track.csv-format fixture that the C# replay feeds to the unmodified
StreetTram). Nothing in the game is changed.
"""
import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
RES = UNITY / 'Assets' / 'PragueDrive' / 'Resources'
DATA = UNITY / 'Tools' / 'Smichov' / 'data'

_spec = importlib.util.spec_from_file_location('tram_ride', HERE.parent / 'tram_ride.py')
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)

SNAP = .6                  # Endpoint join tolerance for OSM tile-split sections (m).
MAX_JOIN_TURN = 35         # A coach cannot reverse or take a kink at a join (degrees).
FIRST_SECTION = 67         # Northbound section beside the game terminus (tram.json index).
LAST_SECTION = 62          # Westbound section on the north track of Plzeňská.
STOP_SCAN = 40             # Search ± this far (m) along the track for a usable stop.
KERB_SIDEWALK = 2          # DistrictGround kind for pavement (DriveSurfaceKind.Sidewalk).
RUNTIME_LANDING_X = 2.4    # StreetTram.LandingX, the landing the game actually uses.


def heading(p, q):
    return math.atan2(q[0] - p[0], q[1] - p[1])


def turn(a, b):
    return abs((b - a + math.pi) % (2 * math.pi) - math.pi)


def length(xz):
    return sum(math.dist(xz[k], xz[k + 1]) for k in range(len(xz) - 1))


def return_path(features):
    """Shortest forward-only chain of mapped tram sections from FIRST_SECTION
    to the end of LAST_SECTION. Sections may be used in either digitised
    direction, but every join must turn by at most MAX_JOIN_TURN."""
    nodes = []

    def node(p):
        for i, q in enumerate(nodes):
            if math.dist(p, q) < SNAP:
                return i
        nodes.append(p)
        return len(nodes) - 1

    adj = {}
    for fi, f in enumerate(features):
        xz = [tuple(p) for p in f['xz']]
        a, b = node(xz[0]), node(xz[-1])
        adj.setdefault(a, []).append((fi, b, xz))
        adj.setdefault(b, []).append((fi, a, xz[::-1]))
    start = node(tuple(features[FIRST_SECTION]['xz'][0]))
    goal = node(tuple(features[LAST_SECTION]['xz'][-1]))
    import heapq
    queue, seen, count = [(0.0, 0, start, None, ())], set(), 1
    while queue:
        cost, _, n, h, path = heapq.heappop(queue)
        if n == goal and path:
            return [fi for fi, _ in path], [xz for _, xz in path]
        state = (n, None if h is None else round(h, 2))
        if state in seen:
            continue
        seen.add(state)
        for fi, m, xz in adj.get(n, []):
            if h is None and fi != FIRST_SECTION:
                continue
            if h is not None and math.degrees(turn(h, heading(xz[0], xz[1]))) > MAX_JOIN_TURN:
                continue
            heapq.heappush(queue, (cost + length(xz), count, m, heading(xz[-2], xz[-1]), path + ((fi, xz),)))
            count += 1
    return None, None


def resample(chain, step=1.0):
    pts = [chain[0][0]]
    for xz in chain:
        for p in xz[1:]:
            if math.dist(p, pts[-1]) > 1e-6:
                pts.append(p)
    pts = np.array(pts, float)
    seg = np.hypot(*np.diff(pts, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    s = np.arange(0, cum[-1], step)
    return np.column_stack([np.interp(s, cum, pts[:, 0]), np.interp(s, cum, pts[:, 1])])


def radius(xz, i, span=4):
    a, b, c = xz[max(0, i - span)], xz[i], xz[min(len(xz) - 1, i + span)]
    ab, bc, ca = np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c)
    cross = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    return math.inf if cross < 1e-9 else ab * bc * ca / (2 * cross)


def borrow(xz, main):
    """Wire height and speed limit from the nearest sample of the existing
    track. Both are artistic values there (see unity/Tools/Tram/README.md)."""
    d = np.hypot(main[:, 0][None, :] - xz[:, 0][:, None], main[:, 1][None, :] - xz[:, 1][:, None])
    j = d.argmin(1)
    return main[j, 2], main[j, 3], d.min(1)


def write_track(path, xz, wire, limit, flag):
    lines = ['x,z,wire,limit,andel']
    for i, (p, w, v) in enumerate(zip(xz, wire, limit)):
        lines.append(f'{p[0]:.4f},{p[1]:.4f},{w:.4f},{v:.3f},{1 if i == flag else 0}')
    return '\n'.join(lines) + '\n'


def runtime_landing(tram, walker, s, door):
    """The landing StreetTram.Door returns (local x 2.4): surface, footing, gaps."""
    x, z, yaw, S, C = tram.plan(s)
    lx, lz = x + RUNTIME_LANDING_X * C + door * S, z - RUNTIME_LANDING_X * S + door * C
    h, kind = tram.ground.sample(lx, lz)
    foot = walker.footing(lx, lz, h)
    return dict(x=round(float(lx), 3), z=round(float(lz), 3), kind=int(kind), footing=foot is not None,
                static_gap=round(walker.gap(lx, lz), 3), coach_gap=round(walker.gap(lx, lz, boxes=tram.boxes(s)), 3),
                ok=bool(kind == KERB_SIDEWALK and foot is not None and walker.gap(lx, lz) > .05
                        and walker.gap(lx, lz, boxes=tram.boxes(s)) > 0))


def stop_rows(tram, walker, s, lanes, crowd, profile):
    rows = []
    for d in tr.DOORS:
        row = tr.boarding(tram, walker, s, d, lanes, crowd, profile)
        if row.get('landing') is not None:
            row['runtime'] = runtime_landing(tram, walker, s, d)
        rows.append(row)
    return rows


def usable(rows):
    return all(r['usable'] and r['runtime']['ok'] for r in rows if 'runtime' in r) and all('runtime' in r for r in rows)


def scan(tram, walker, centre, lanes, crowd, profile, lo, hi, target):
    """All stations within [lo, hi] and the usable one nearest to `target` (x, z)."""
    tried, best = [], None
    for s in range(lo, hi + 1):
        rows = stop_rows(tram, walker, s, lanes, crowd, profile)
        x, z = tram.plan(s)[:2]
        ok = usable(rows)
        dist = math.dist((x, z), target)
        tried.append(dict(station=s, usable=ok, centre_to_target=round(dist, 2),
                          failing=[f"door {r['door']}: {r.get('reason') or 'runtime landing ' + str(r.get('runtime'))}"
                                   for r in rows if not (r['usable'] and r.get('runtime', {}).get('ok'))]))
        if ok and (best is None or dist < best[1]):
            best = (s, dist, rows)
    return tried, best


def clearance(tram, ground, lanes):
    """Coach boxes against every static obstacle and every traffic lane, each metre."""
    obstacles = ground.obstacles
    worst, crossings = (math.inf, None), []
    for s in range(int(tr.BOGIE) + 1, len(tram.rows) - int(tr.BOGIE) - 2):
        for box in tram.boxes(s):
            near = obstacles[(np.abs(obstacles[:, 0] - box[0]) < 12) & (np.abs(obstacles[:, 1] - box[1]) < 12)]
            if len(near):
                g = float(tr.box_gap(box, near).min())
                if g < worst[0]:
                    worst = (g, s)
        x, z = tram.plan(s)[:2]
        for name, line in lanes.items():
            if tr.polyline_distance(np.array([x, z]), line) < tr.BODY_HALF_WIDTH + tr.TRAFFIC_HALF[0]:
                if not crossings or crossings[-1][0] != name or s - crossings[-1][2] > 1:
                    crossings.append([name, s, s])
                else:
                    crossings[-1][2] = s
    return dict(min_static_gap=round(worst[0], 3), at_station=worst[1],
                lanes_crossed=[dict(lane=n, stations=[a, b]) for n, a, b in crossings])


def conflicts(tram, main_tram, main_end):
    """Smallest gap between the two coach envelopes (StreetTram.Pose.Occupied
    rectangle, half width 1.27 m, half length 7.23 m) over every station each
    service can occupy: Start (10) up to its own terminus."""
    m = [(k,) + tuple(main_tram.plan(k)[:3]) for k in range(tr.START, main_end + 1)]
    best = (math.inf, None, None)
    for s in range(tr.START, len(tram.rows) - tr.START):
        x, z, yaw = tram.plan(s)[:3]
        near = [(k, X, Z, Y) for k, X, Z, Y in m if abs(X - x) < 16 and abs(Z - z) < 16]
        if not near:
            continue
        gaps = tr.box_gap((x, z, tr.BODY_HALF_WIDTH, 7.23, yaw),
                          [(X, Z, tr.BODY_HALF_WIDTH, 7.23, Y) for _, X, Z, Y in near])
        i = int(np.argmin(gaps))
        if gaps[i] < best[0]:
            best = (float(gaps[i]), s, near[i][0])
    return dict(min_envelope_gap_m=round(best[0], 3), return_station=best[1], main_station=best[2])


def current_service(main, andel, end):
    """What the existing single service does, read from Track.csv and the
    StreetTram code (verified by the C# replay)."""
    h_andel = math.degrees(heading(main[andel - 3, :2], main[andel + 3, :2]))
    h_end = math.degrees(heading(main[end - 3, :2], main[end + 3, :2]))
    return dict(samples=len(main), start=10, andel=andel, terminus=end,
                heading_at_andel_deg=round(h_andel % 360, 1), heading_at_terminus_deg=round(h_end % 360, 1),
                start_xz=[round(float(v), 2) for v in main[10, :2]],
                terminus_xz=[round(float(v), 2) for v in main[end, :2]],
                behaviour='one direction only: Start -> Anděl -> terminus. With a rider aboard the coach holds '
                          'at the terminus indefinitely; without one it restarts at Start, '
                          f'{andel - 10} m before Anděl on south Radlická.')


def analyse():
    features = json.loads((DATA / 'tram.json').read_text(encoding='utf8'))['features']
    stops = {s['stop_id']: s for s in json.loads((DATA / 'transit.json').read_text(encoding='utf8'))['stops']}
    main, andel, end = tr.read_track(RES / 'Transit' / 'Track.csv')
    ids, chain = return_path(features)
    if ids is None:
        raise ValueError('No forward-only chain of mapped tram sections')
    xz = resample(chain)
    wire, limit, borrowed = borrow(xz, main)
    radii = [radius(xz, i) for i in range(len(xz))]
    rmin = int(np.argmin(radii))

    ground = tr.Ground(RES / 'Smichov' / 'Ground.bytes')
    walker = tr.Walker(ground, tr.read_regions(RES / 'Smichov' / 'WalkSteps.csv'))
    lanes = tr.read_lanes(RES / 'Traffic' / 'Lanes.csv')
    crowd = tr.read_crowd(RES / 'Crowd' / 'Promenades.csv')

    # Build a provisional fixture so tram_ride.Tram can read it, then choose
    # the boarding station (the flag) and cut the track 10 m past the
    # alighting station, as StreetTram's constructor requires.
    tmp = HERE / '.scratch-track.csv'
    tmp.write_text(write_track(tmp, xz, wire, limit, 20), encoding='utf8')
    try:
        tram = tr.Tram(RES / 'Transit' / 'Tram.bytes', tmp, ground)
        profile = tr.tread_profile(tram)
        terminus = tuple(main[end, :2])
        board_tried, board = scan(tram, walker, None, lanes, crowd, profile, 20, 20 + 2 * STOP_SCAN, terminus)
        z2 = stops['U1040Z2']
        near_z2 = int(np.argmin(np.hypot(xz[:, 0] - z2['x'], xz[:, 1] - z2['z'])))
        alight_tried, alight = scan(tram, walker, None, lanes, crowd, profile,
                                    max(near_z2 - STOP_SCAN, 40), min(near_z2 + STOP_SCAN, len(xz) - 12),
                                    (z2['x'], z2['z']))
    finally:
        tmp.unlink(missing_ok=True)
    if board is None or alight is None:
        raise ValueError('No usable stop pair on the return track')
    cut = alight[0] + tr.START + 1
    fixture = write_track(None, xz[:cut], wire[:cut], limit[:cut], board[0])
    (HERE / '.scratch-track.csv').write_text(fixture, encoding='utf8')
    try:
        tram = tr.Tram(RES / 'Transit' / 'Tram.bytes', HERE / '.scratch-track.csv', ground)
        clear = clearance(tram, ground, lanes)
        main_tram = tr.Tram(RES / 'Transit' / 'Tram.bytes', RES / 'Transit' / 'Track.csv', ground)
        overlap = conflicts(tram, main_tram, end)
        b_rows = stop_rows(tram, walker, board[0], lanes, crowd, profile)
        a_rows = stop_rows(tram, walker, alight[0], lanes, crowd, profile)
        b_plan, a_plan = tram.plan(board[0]), tram.plan(alight[0])
    finally:
        (HERE / '.scratch-track.csv').unlink(missing_ok=True)

    def side(rows):
        return [dict(door=r['door'], landing=r['landing'], kerb_offset=r['kerb_offset'], first_rise=r['first_rise'],
                     static_gap=r['static_gap'], escapes=r['escapes'], traffic_gap=r['traffic_gap'],
                     crowd_gap=r['crowd_gap'], runtime_landing=r['runtime']) for r in rows]

    t_dx, t_dz = b_plan[0] - main[end, 0], b_plan[1] - main[end, 1]
    report = dict(
        sources=['Transit/Track.csv', 'Transit/Tram.bytes', 'Smichov/Ground.bytes', 'Smichov/WalkSteps.csv',
                 'Traffic/Lanes.csv', 'Crowd/Promenades.csv', 'Tools/Smichov/data/tram.json',
                 'Tools/Smichov/data/transit.json'],
        current_service=current_service(main, andel, end),
        return_track=dict(sections=ids, length_m=round(float(len(xz) - 1), 1), fixture_samples=cut,
                          min_radius_m=round(float(radii[rmin]), 1), min_radius_station=rmin,
                          borrowed_from_main_max_m=round(float(borrowed[:cut].max()), 2),
                          clearance=clear,
                          versus_current_service=overlap),
        boarding=dict(station=board[0], label='opposite the Nádražní game terminus (not a mapped stop)',
                      centre=[round(b_plan[0], 3), round(b_plan[1], 3)], yaw=round(b_plan[2], 3),
                      from_current_terminus_m=round(math.hypot(t_dx, t_dz), 2), doors=side(b_rows),
                      scanned=len(board_tried), usable_stations=[t['station'] for t in board_tried if t['usable']]),
        alighting=dict(station=alight[0], stop_id='U1040Z2', stop='Anděl',
                       stop_marker=[z2['x'], z2['z']], centre=[round(a_plan[0], 3), round(a_plan[1], 3)],
                       yaw=round(a_plan[2], 3), centre_to_marker_m=round(alight[1], 2), doors=side(a_rows),
                       scanned=len(alight_tried), usable_stations=[t['station'] for t in alight_tried if t['usable']]),
    )
    return report, fixture


def render(report):
    return json.dumps(report, ensure_ascii=False, indent=1) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--check', action='store_true', help='fail if return.json or ReturnTrack.csv are stale')
    args = ap.parse_args(argv)
    report, fixture = analyse()
    files = {'return.json': render(report), 'ReturnTrack.csv': fixture}
    if args.check:
        stale = [n for n, t in files.items()
                 if not (HERE / n).exists() or (HERE / n).read_text(encoding='utf8') != t]
        if stale:
            print('Stale outputs: ' + ', '.join(stale) + '. Run python3 -I unity/Tools/TramRide/ReturnTrip/return_trip.py')
            return 1
        print('PASS  return trip outputs are current')
        return 0
    for n, t in files.items():
        (HERE / n).write_text(t, encoding='utf8', newline='\n')
    b, a = report['boarding'], report['alighting']
    print(f"Return track {report['return_track']['length_m']} m over sections {report['return_track']['sections']}")
    print(f"Board at station {b['station']}, {b['from_current_terminus_m']} m from the terminus; "
          f"alight at {a['station']}, {a['centre_to_marker_m']} m from U1040Z2")
    return 0


if __name__ == '__main__':
    sys.exit(main())
