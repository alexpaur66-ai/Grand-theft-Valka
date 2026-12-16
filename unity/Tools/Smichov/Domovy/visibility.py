"""Which walls and entrances of Ženské domovy a GT driver on the route can see.

    python3 unity/Tools/Smichov/Domovy/visibility.py           # write visibility.csv
    python3 unity/Tools/Smichov/Domovy/visibility.py --check   # fail if stale

Plan-view sight lines only, as in Survey/Views: other mapped footprints and
the complex's own wings block a line, heights are ignored, trees and traffic
are not modelled. The eye sits 0.361 m left of the drive line (GtCabin.cs).
The seat shows ±50° of the heading at 16:9; mouse look reaches about ±90°.
"""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from geometry import DATA, RES  # noqa: E402
import domovy  # noqa: E402

OUT = HERE / 'visibility.csv'
STATIONS = np.arange(470., 781., 3.)
SEAT, LOOK = 50., 89.9
NAMES = {0: 'east wing, south end', 1: 'east wing, Stroupežnického (south)',
         3: 'east wing, Stroupežnického (middle)', 5: 'east wing, Stroupežnického (north)',
         6: 'east wing, north end on Ostrovského', 7: 'east wing, north court side',
         8: 'central bar, north court', 10: 'central bar, north court (main entrance)',
         12: 'central bar, north court (west)', 15: 'west wing, north court side',
         16: 'west wing, north end on Ostrovského', 17: 'west wing, Radlická',
         18: 'west wing, south end on Za Ženskými domovy', 19: 'west wing, south court side',
         20: 'central bar, south court (west)', 22: 'central bar, south court',
         24: 'central bar, south court (east)', 25: 'east wing, south court side'}


def route():
    with (RES / 'Route.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = np.array([[float(r[k]) for k in ('s', 'x', 'z')] for r in csv.DictReader(f)])
    x = np.interp(STATIONS, rows[:, 0], rows[:, 1])
    z = np.interp(STATIONS, rows[:, 0], rows[:, 2])
    ahead = np.stack([np.interp(STATIONS+2, rows[:, 0], rows[:, i]) -
                      np.interp(STATIONS-2, rows[:, 0], rows[:, i]) for i in (1, 2)], -1)
    ahead /= np.linalg.norm(ahead, axis=1)[:, None]
    left = np.stack([-ahead[:, 1], ahead[:, 0]], -1)
    return np.stack([x, z], -1) + .361*left, ahead


def blockers(body):
    others = [sh.Polygon(np.reshape(r['outline'], (-1, 2)))
              for r in json.loads((DATA / 'buildings.json').read_text(encoding='utf-8'))
              if r['id'] != domovy.COMPLEX]
    return sh.STRtree([p.buffer(-.02) for p in others] + [body.buffer(-.02)])


def survey():
    faces = domovy.faces_of(domovy.outline('buildings.json', domovy.COMPLEX))
    body = sh.Polygon([f.a for f in faces])
    tree = blockers(body)
    eyes, ahead = route()
    entrance = domovy.feature('main entrance')[0]['xz']
    rows = []
    targets = [(f.index, NAMES.get(f.index, 'short return'), f,
                [f.xz(u, .05) for u in np.arange(.5, f.length, 1.)]) for f in faces if f.length > 3]
    main = min(faces, key=lambda f: sh.LineString([f.a, f.b]).distance(sh.Point(entrance)))
    targets.append(('entrance', 'mapped main entrance (OSM node 3808331000)', main,
                    [np.array(entrance) + .05*main.n]))
    for key, name, face, samples in targets:
        samples = np.array(samples)
        seen, seat, best, near = [], [], 0., math.inf
        for s, eye, fwd in zip(STATIONS, eyes, ahead):
            ray = samples - eye
            facing = ray @ face.n < 0
            lines = sh.linestrings(np.stack([np.repeat(eye[None], len(samples), 0), samples], 1))
            hit = np.zeros(len(samples), bool)
            for i, j in zip(*tree.query(lines, predicate='intersects')):
                hit[i] = True
            bearing = np.degrees(np.arctan2(ray[:, 0]*fwd[1]-ray[:, 1]*fwd[0], ray @ fwd))
            look = facing & ~hit & (np.abs(bearing) <= LOOK)
            if look.any():
                seen.append(s)
                near = min(near, float(np.linalg.norm(ray[look], axis=1).min()))
                best = max(best, look.mean())
                if (look & (np.abs(bearing) <= SEAT)).any():
                    seat.append(s)
        rows.append(dict(
            target=key, name=name, length_m=round(face.length, 1) if key != 'entrance' else '',
            first_station_m=int(seen[0]) if seen else '', last_station_m=int(seen[-1]) if seen else '',
            seat_view_stations=len(seat), look_stations=len(seen),
            best_visible_share=round(best, 2), nearest_m=round(near, 1) if seen else ''))
    return rows


def text(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = text(survey())
    if args.check:
        if OUT.read_text(encoding='utf-8') != data:
            raise SystemExit('Rebuild ' + str(OUT))
    else:
        OUT.write_text(data, encoding='utf-8')
    print(data)


if __name__ == '__main__':
    main()
