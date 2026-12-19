"""Bench conversation outside Ženské domovy (tasks 506–508).

Adds a standing pair in front of the shipped seated resident on the southern
Radlická bench by the Ženské domovy west wing (OSM node 13994533907), so the
three read as one seated-and-standing conversation, and checks the pair
against the rules `Tools/Crowd/routes.py` applies to the shipped crowd.
Writes rows.csv (two rows to append after the shipped Promenades.csv).

    python3 -I unity/Tools/Crowd/DomovyLife/Pavement/pavement.py           # rewrite rows.csv, report.json
    python3 -I unity/Tools/Crowd/DomovyLife/Pavement/pavement.py --check   # fail if stale
"""
import csv
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh
from shapely import LineString, Point

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[2]
sys.path.insert(0, str(TOOLS / 'Crowd'))
import routes  # noqa: E402  (also puts Tools/Smichov on the path)

PROMENADES = routes.RES.parents[0] / 'Crowd' / 'Promenades.csv'
BENCHES = routes.RES / 'Benches.csv'          # player seats, kept clear
LOCKER = (-124.655, -362.266)                 # #313 parcel locker 0, OSM 17604257958785
NODE_OCCUPIED = 13994533907                   # Radlická bench with the shipped seated row (routes.py seated())
BASE_ROWS = 221                               # 213 original, 3 Ženské domovy and 5 hill rows
PHASES = (None, .23, .78)
OPEN = 20                                     # degrees each speaker opens towards the bench (design)
# Standing pair, metres in the bench frame (forward = facing, right).
PAIR = ((2.60, -.60, 8), (2.60, .60, 3))       # (forward, right, style); design values on the clear path


def frame(yaw):
    a = math.radians(yaw)
    forward = np.array([math.sin(a), math.cos(a)])
    return forward, forward[::-1] * [1, -1]


def spans(rows):
    out = []
    for r in rows:
        a, b = (float(r[6]), float(r[7])), (float(r[8]), float(r[9]))
        if int(r[1]) == 4:
            f, _ = frame(float(r[10]))
            b = tuple(np.array(a) + .73*f)
        out.append(LineString([a, b]) if a != b else Point(a))
    return out


def build():
    road, base, clear = routes.surroundings()
    boxes = routes.colliders()
    shipped = list(csv.reader(io.StringIO(PROMENADES.read_text())))
    header, rows = shipped[0], shipped[1:]
    assert ','.join(header) == routes.HEADER
    # The pair is installed after the first 221 rows. Place and check it against
    # the table without it, as before installation, and require the installed
    # tail to be exactly rows.csv.
    if len(rows) > BASE_ROWS:
        tail = (HERE / 'rows.csv').read_text().splitlines()[1:]
        assert [','.join(r) for r in rows[BASE_ROWS:]] == tail, 'installed bench pair differs from rows.csv'
        rows = rows[:BASE_ROWS]
    assert len(rows) == BASE_ROWS
    # The listener is the shipped seated resident on the southern Radlická bench.
    listener = [i for i, r in enumerate(rows) if r[1] == '4' and r[6] == '-126.523']
    assert len(listener) == 1
    li = listener[0]
    root = np.array([float(rows[li][6]), float(rows[li][7])])
    forward, right = frame(float(rows[li][10]))
    a = root + PAIR[0][0]*forward + PAIR[0][1]*right
    b = root + PAIR[1][0]*forward + PAIR[1][1]*right
    along = math.degrees(math.atan2(b[0]-a[0], b[1]-a[1]))
    new = []
    for (_, _, style), p, role, heading, phase in (
            (PAIR[0], a, 2, along + 7 + OPEN, PHASES[1]), (PAIR[1], b, 3, along + 173 - OPEN, PHASES[2])):
        size = routes_size(style)
        new.append([style, role, size[0], size[1], 0, 0, *np.round(p, 3), *np.round(p, 3),
                    round(heading, 4), phase])
    report = {'listener_row': li, 'listener_bench_osm_node': NODE_OCCUPIED, 'listener_root': root.tolist(),
              'pair_frame_m': [list(PAIR[0][:2]), list(PAIR[1][:2])]}
    old = spans(rows)
    pair_points = [Point(r[6], r[7]) for r in new]
    seat_line = old[li]
    for p in pair_points:
        assert clear.covers(p), f'pair outside clear pavement {p}'
        assert p.distance(seat_line) > .98
    gaps = [min(o.distance(p) for k, o in enumerate(old)) for p in pair_points]
    assert min(gaps) > .98, gaps
    report['nearest_other_resident_m'] = round(min(min(o.distance(p) for k, o in enumerate(old) if k != li)
                                                   for p in pair_points), 3)
    report['pair_separation_m'] = round(pair_points[0].distance(pair_points[1]), 3)
    report['pair_to_listener_m'] = [round(p.distance(Point(root)), 3) for p in pair_points]
    report['pair_to_leg_space_m'] = [round(p.distance(seat_line), 3) for p in pair_points]
    report['within_reach'] = max(report['pair_to_listener_m']) < 3.4
    assert report['within_reach']
    # Other seated rows must be out of reach, so only this listener changes pose.
    others = [round(min(Point(float(r[6]), float(r[7])).distance(p) for p in pair_points), 2)
              for k, r in enumerate(rows) if r[1] == '4' and k != li]
    report['other_seated_to_pair_m'] = others
    assert min(others) > 3.4 + 1
    players = [(float(r[1]), float(r[3])) for r in csv.reader(io.StringIO(BENCHES.read_text())) if r[0] != 'id']
    report['nearest_player_seat_m'] = round(min(math.dist(q, (p.x, p.y)) for q in players for p in pair_points), 2)
    report['locker_m'] = round(min(math.dist(LOCKER, (p.x, p.y)) for p in pair_points), 2)
    assert report['nearest_player_seat_m'] > 10 and report['locker_m'] > 8
    blocks = boxes[sh.intersects(boxes, Point(root).buffer(8))]
    report['pair_to_obstacle_m'] = round(min(sh.distance(blocks, p).min() for p in pair_points), 3)
    assert report['pair_to_obstacle_m'] > .43
    report['road_m'] = round(min(road.distance(p) for p in pair_points), 2)
    return header, new, report


def routes_size(style):
    """Same size/build formula as routes.place(), fixed instead of seeded."""
    sizes = [1.04, .966, 1.057, .989, 1.012, .95, 1.046, 1.002, 1.037, .974, 1.017, .966]
    return round(sizes[style], 4), round(.932 if style % 2 else 1.03, 4)


def text(header, rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(header)
    for r in rows:
        w.writerow([f'{v:g}' if isinstance(v, float) else v for v in
                    [float(x) if isinstance(x, (np.floating,)) else x for x in r]])
    return out.getvalue()


if __name__ == '__main__':
    header, rows, report = build()
    csv_text = text(header, rows)
    rep = json.dumps(report, indent=1) + '\n'
    if '--check' in sys.argv:
        assert (HERE / 'rows.csv').read_text() == csv_text, 'rows.csv is stale'
        assert (HERE / 'report.json').read_text() == rep, 'report.json is stale'
        print('current')
    else:
        (HERE / 'rows.csv').write_text(csv_text)
        (HERE / 'report.json').write_text(rep)
        print(csv_text + rep)
