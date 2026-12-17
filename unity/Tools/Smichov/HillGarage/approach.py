"""Rank the 33 OSM-tagged hillside garages for a reachable GT pull-in.

For every outline edge of every garage in Survey/garages.csv this walks
outward along the edge normal from the edge middle until it stands on
asphalt or setts (the surfaces the GT drives on), and reports:

  gap_m      distance from the garage face to the first road sample
  rise_m     garage-face ground minus road ground (positive = garage higher)
  grade_pct  rise over gap
  face_m     length of that outline edge (door width available)
  depth_m    outline depth behind that edge
  blocked    baked obstacles (walls, cars, fences) a GT-wide corridor crosses
             between road and face, excluding the garage's own box

Outputs approach.csv (every garage, best edge) next to this file.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

import numpy as np
import shapely

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE.parent))
from HillGarage.ground import Ground, UNITY, box_corners  # noqa: E402

TOOLS = UNITY/'Tools'
GARAGES = TOOLS/'Survey/garages.csv'
TARGETS = TOOLS/'Survey/targets.csv'
SITES = TOOLS/'Smichov/data/buildings.json'
ROAD = ('asphalt', 'cobble')
GT_HALF_WIDTH = .915      # DriveModel.HalfWidth
STEP = .25
REACH = 20.0


def outlines():
    sites = {s['id']: s for s in json.loads(SITES.read_text(encoding='utf-8'))}
    with TARGETS.open(encoding='utf-8', newline='') as source:
        targets = {r['id']: r for r in csv.DictReader(source)}
    with GARAGES.open(encoding='utf-8', newline='') as source:
        for row in csv.DictReader(source):
            yield row, targets.get(row['id'], {}), sites.get(row['id'])


def own_boxes(ground, poly):
    """Obstacle rows whose centre lies inside the garage outline (its baked collision)."""
    o = ground.near_obstacles(*poly.centroid.coords[0], 15)
    return [r for r in o if poly.buffer(.5).contains(shapely.Point(r[0], r[1]))]


def walk(ground, start, normal):
    path = []
    for i in range(1, int(REACH/STEP)+1):
        p = start+normal*STEP*i
        h, kind = ground.sample(*p)
        path.append((STEP*i, h, kind))
        if kind in ROAD:
            return path
    return None


def corridor_blocked(ground, start, normal, gap, own):
    """Count baked obstacles that a GT-wide strip from face to road touches."""
    if gap <= .3:
        return 0, []
    mid = start+normal*gap*.5
    yaw = float(np.degrees(np.arctan2(normal[0], normal[1])))
    strip = shapely.Polygon(box_corners(mid[0], mid[1], GT_HALF_WIDTH, gap*.5-.1, yaw))
    hits = []
    for r in ground.near_obstacles(mid[0], mid[1], gap+5):
        if any(np.array_equal(r, k) for k in own):
            continue
        if strip.intersects(shapely.Polygon(box_corners(*r))):
            hits.append([round(float(v), 3) for v in r])
    return len(hits), hits


def edges(ground, poly):
    ring = np.asarray(poly.exterior.coords)[:-1]
    if shapely.Polygon(ring).exterior.is_ccw:
        ring = ring[::-1]           # clockwise in (x, z): outward normal is (-dz, dx)
    own = own_boxes(ground, poly)
    for i in range(len(ring)):
        a, b = ring[i], ring[(i+1) % len(ring)]
        d = b-a
        length = float(np.hypot(*d))
        if length < 1.5:
            continue
        n = np.array([-d[1], d[0]])/length
        mid = (a+b)/2
        if poly.contains(shapely.Point(*(mid+n*.2))):
            n = -n
        start = mid+n*.05
        path = walk(ground, start, n)
        depth = max(float(np.dot(p-mid, -n)) for p in ring)
        if path is None:
            yield dict(edge=i, face_m=length, depth_m=depth, gap_m=None, own=len(own))
            continue
        gap, road_h, kind = path[-1]
        h0, k0 = ground.sample(*start)
        blocked, hits = corridor_blocked(ground, start, n, gap, own)
        heights = [h for _, h, _ in path]
        yield dict(edge=i, face_m=length, depth_m=depth, gap_m=gap, road_kind=kind,
                   face_ground_m=h0, face_kind=k0, road_ground_m=road_h,
                   rise_m=h0-road_h, grade_pct=100*(h0-road_h)/gap if gap else 0.,
                   max_step_m=float(np.max(np.abs(np.diff([h0]+heights)))),
                   blocked=blocked, hits=hits, own=len(own),
                   mid=[float(mid[0]), float(mid[1])], normal=[float(n[0]), float(n[1])],
                   a=[float(a[0]), float(a[1])], b=[float(b[0]), float(b[1])])


def score(e):
    """Lower is better. Prefer a short clear approach, shallow grade and a door-width face."""
    if e.get('gap_m') is None:
        return float('inf')
    return (e['gap_m'] + 4*e['blocked'] + abs(e['grade_pct'])/2
            + 3*max(0, 2.6-e['face_m']) + 3*max(0, 4.6-e['depth_m']))


def survey(ground=None):
    ground = ground or Ground()
    rows = []
    for row, target, site in outlines():
        base = dict(id=row['id'], way_id=row['way_id'], height_m=site and site.get('height'), zone=target.get('zone', ''),
                    s_m=target.get('s_m', ''), side=target.get('side', ''))
        if site is None:
            rows.append(dict(base, note='no outline in data/buildings.json'))
            continue
        poly = shapely.Polygon(np.reshape(site['outline'], (-1, 2)))
        found = sorted(edges(ground, poly), key=score)
        best = found[0] if found else {}
        rows.append(dict(base, area_m2=poly.area, **best))
    return rows


FIELDS = ('id', 'way_id', 'zone', 's_m', 'side', 'area_m2', 'edge', 'face_m', 'depth_m',
          'gap_m', 'road_kind', 'face_kind', 'face_ground_m', 'road_ground_m', 'rise_m',
          'grade_pct', 'max_step_m', 'blocked', 'own', 'note')


def ranking(rows):
    def fmt(v):
        return f'{v:.2f}' if isinstance(v, float) else ('' if v is None else v)
    rows = sorted(rows, key=lambda r: score(r) if 'gap_m' in r else float('inf'))
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(FIELDS)
    for r in rows:
        w.writerow([fmt(r.get(k)) for k in FIELDS])
    return rows, f.getvalue()


def write(rows, path=HERE/'approach.csv'):
    ordered, text = ranking(rows)
    path.write_text(text, encoding='utf-8', newline='')
    return ordered


if __name__ == '__main__':
    rows = write(survey())
    for r in rows[:10]:
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()
               if k in FIELDS})
