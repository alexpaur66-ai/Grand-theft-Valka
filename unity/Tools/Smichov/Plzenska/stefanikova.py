"""Scoped audit of Plzeňská 23/2: its Plzeňská front and Štefánikova return.

    python3 unity/Tools/Smichov/Plzenska/stefanikova.py           # sight lines and façade audit
    python3 unity/Tools/Smichov/Plzenska/stefanikova.py --json    # the same, machine readable

Tasks 62–64 (issue #7). Two parts, both read-only:

1. Sight lines. From the drive line (GT driver's eye), the tram stop, the
   Plzeňská zebra at Štefánikova and the Štefánikova crossing and pavement,
   which stretch of each façade is in view in plan. Other mapped footprints
   and the building's own wings block a line. Building heights, trees, poles
   and the tram shelter do not: mapped trees within 2.5 m of a sight line are
   counted as a warning only. Uses the Survey/Views helpers.
2. Façade audit. Bakes 23/2 with and without the Štefánikova return
   (`buildings.RETURN`) and reports what changed, where, and that the seeded
   layout, entrances, shop rooms and every other wall stay identical.

Coordinates are game metres, +X east, +Y up, +Z north. U runs along a wall in
the footprint's counterclockwise order: from the west end of the Plzeňská
front, and from the Plzeňská corner northwards along the return.
Map data © OpenStreetMap contributors, ODbL 1.0.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
TOOLS = SMICHOV.parent
sys.path.insert(0, str(SMICHOV))
import buildings as art  # noqa: E402

DATA = SMICHOV / 'data'
ID = art.EATERY_CASES
# Mapped corners of way 28911640 in game metres (buildings.json).
CORNER = (-3.869, 18.032)          # Plzeňská × Štefánikova, the glass turn
FRONT = ((-23.838, 15.734), CORNER)
RETURN = (CORNER, (-6.941, 34.308))
PEDESTRIAN_EYE = 1.6               # above the pavement, an assumption
CROSSINGS = '35184500821330'       # OSM crossing ways, one feature in roads.json
TRAM_STOP = 'U1040Z1'              # Anděl, Plzeňská westbound (transit.json)


def _survey_views():
    spec = importlib.util.spec_from_file_location('survey_views', TOOLS / 'Survey' / 'Views' / 'views.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def viewpoints():
    """(name, kind, (x, z), eye height above ground or None for the GT eye)."""
    roads = json.loads((DATA / 'roads.json').read_text(encoding='utf-8'))['features']
    crossings = [f['xz'] for f in roads if str(f['id']) == CROSSINGS and len(f['xz']) == 2]
    # The two crossings that touch this corner: over Plzeňská (west kerb of
    # Štefánikova) and over the Štefánikova tram tracks.
    plzenska = next(c for c in crossings if abs(c[0][0]+1.95) < .1)
    stefanikova = next(c for c in crossings if abs(c[0][0]-5.35) < .1)
    stop = next(s for s in json.loads((DATA / 'transit.json').read_text(encoding='utf-8'))['stops']
                if s['stop_id'] == TRAM_STOP)
    points = []
    for s in (0, 5, 10, 15, 20, 30):
        points.append((f'lane, GT eye at {s} m', 'lane', s, None))
    for t, label in ((0, 'north kerb'), (.5, 'middle'), (1, 'south kerb')):
        (ax, az), (bx, bz) = plzenska
        points.append((f'Plzeňská zebra, {label}', 'crossing', (ax+(bx-ax)*t, az+(bz-az)*t), PEDESTRIAN_EYE))
    for t, label in ((0, 'west end'), (.5, 'middle'), (1, 'east end')):
        (ax, az), (bx, bz) = stefanikova
        points.append((f'Štefánikova crossing, {label}', 'crossing', (ax+(bx-ax)*t, az+(bz-az)*t), PEDESTRIAN_EYE))
    points.append(('tram stop U1040Z1 (Anděl)', 'tram stop', (stop['x'], stop['z']), PEDESTRIAN_EYE))
    points.append(('Štefánikova pavement, 18.6 m north', 'pavement', (1.32, 18.61), PEDESTRIAN_EYE))
    points.append(('Štefánikova pavement by the north corner', 'pavement', (2.8, 31.5), PEDESTRIAN_EYE))
    return points


def wall_samples(a, b, step=.25):
    length = math.dist(a, b)
    n = max(1, round(length/step))
    return [((k+.5)*length/n, (a[0]+(b[0]-a[0])*(k+.5)/n, a[1]+(b[1]-a[1])*(k+.5)/n)) for k in range(n)], length


def runs(values, step):
    """Merge sorted sample positions into (start, end) runs."""
    out = []
    for u in values:
        if out and u-out[-1][1] <= step*1.01:
            out[-1][1] = u
        else:
            out.append([u, u])
    return [(round(max(0, a-step/2), 2), round(b+step/2, 2)) for a, b in out]


def sight(scene, eye, wall, step=.25):
    """Visible U runs, visible fraction and angular span of one wall seen from a plan eye."""
    (a, b) = wall
    samples, length = wall_samples(a, b, step)
    dx, dz = b[0]-a[0], b[1]-a[1]
    mx, mz = (a[0]+b[0])/2, (a[1]+b[1])/2
    if dz*(eye[0]-mx)-dx*(eye[1]-mz) <= 0:
        return dict(runs=[], fraction=0, span=0, distance=round(math.dist(eye, (mx, mz)), 1), trees=0)
    box = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    blockers = scene.occluders(eye, ID, box)
    own = scene.outlines[ID]
    blockers.append((ID, list(zip(own, own[1:]+own[:1]))))
    seen = []
    for u, p in samples:
        ex, ez = eye[0]-p[0], eye[1]-p[1]
        n = math.hypot(ex, ez) or 1
        q = (p[0]+.01*ex/n, p[1]+.01*ez/n)
        if not any(scene.crosses(eye, q, s, t) for _, edges in blockers for s, t in edges):
            seen.append((u, p))
    if not seen:
        return dict(runs=[], fraction=0, span=0, distance=round(math.dist(eye, (mx, mz)), 1), trees=0)
    _, span = scene.angular_extent(eye, [p for _, p in seen])
    return dict(runs=runs([u for u, _ in seen], step), fraction=round(len(seen)/len(samples), 2),
                span=round(span, 1), distance=round(math.dist(eye, (mx, mz)), 1),
                trees=scene.trees_near(eye, [p for _, p in seen]))


def sightlines():
    sv = _survey_views()
    buildings = json.loads((DATA / 'buildings.json').read_text(encoding='utf-8'))
    trees = [(f['x'], f['z']) for f in json.loads((DATA / 'furniture.json').read_text(encoding='utf-8'))
             if f['kind'] == 'tree']
    scene = sv.Scene(buildings, trees)
    scene.crosses, scene.angular_extent = sv.crosses, sv.angular_extent
    route = sv.Route(sv.read_csv(sv.ROUTE), sv.RoadSurface(sv.GROUND).height)
    rows = []
    for name, kind, where, height in viewpoints():
        if kind == 'lane':
            eye3, _ = route.eye(where)
            eye = (eye3[0], eye3[2])
            y = eye3[1]
        else:
            eye = where
            y = float(art.elevation(np.array([eye[0]]), np.array([eye[1]]))[0]) + height
        rows.append(dict(name=name, kind=kind, eye=[round(eye[0], 2), round(y, 2), round(eye[1], 2)],
                         front=sight(scene, eye, FRONT), turn=sight(scene, eye, RETURN)))
    return rows


# ---------------------------------------------------------------- façade audit

def site():
    city = art.City()
    for i, (record, shape) in enumerate(city.parcels):
        if record['id'] == ID:
            return record, shape, city.parts[i], city
    raise KeyError(ID)


def bake(args, turn=True, *, dining=True):
    house = art.Building(*args, defaultdict(art.Batch))
    if not turn:
        house.stefanikova = None
    house.bake(dining=dining)
    return house


def faces(house):
    return {('front' if f is house.primary else 'return' if f is house.turn else 'other'): f
            for f, _, _ in house.descriptors()}


def triangles(house, colour=True):
    """Every exported triangle as (material, rounded corners [+ colours])."""
    out = defaultdict(set)
    for material, batch in house.batches.items():
        pts = np.round(np.asarray(batch.points, dtype=np.float64), 4)
        cols = np.asarray(batch.colors)
        for tri in batch.indices:
            out[material].add(tuple(tuple(pts[i])+(tuple(cols[i]) if colour else ()) for i in tri))
    return out


def side(points):
    """Label world points: on the Plzeňská front, on the return, or in the
    outside angle of the corner between them (the part of a ledge or balcony
    that reaches past the corner)."""
    labels = []
    for x, _, z in points:
        where = 'other'
        for name, (a, b) in (('return', RETURN), ('front', FRONT)):
            tx, tz = b[0]-a[0], b[1]-a[1]
            length = math.hypot(tx, tz)
            u = ((x-a[0])*tx+(z-a[1])*tz)/length
            d = ((x-a[0])*tz-(z-a[1])*tx)/length
            # A mitre ending exactly at the front's outside edge belongs
            # to the corner. Keep counting any point on the front proper.
            if name == 'front' and u >= length-.0001:
                continue
            if -.01 <= u <= length+.01 and -.05 <= d <= 1.2:
                where = name
                break
        else:
            if math.dist((x, z), CORNER) < 1.2:
                where = 'corner'
        labels.append(where)
    return labels


def audit():
    args = site()
    # This historical comparison isolates the façade. test_side_dining
    # checks the later return interiors against it, including pavement fit.
    fitted, plain = bake(args, dining=False), bake(args, turn=False)
    record, shape, _, _ = args
    # Geometry: triangles added or removed, whatever their colour. The
    # render colour alone repaints every plaster face of the footprint.
    new, old = triangles(fitted, False), triangles(plain, False)
    added = {m: new[m]-old[m] for m in new}
    removed = {m: old[m]-new[m] for m in old}
    report = dict(added={m: len(v) for m, v in added.items() if v},
                  removed={m: len(v) for m, v in removed.items() if v})
    tinted, untinted = triangles(fitted), triangles(plain)
    report['recoloured'] = sum(1 for m in tinted for t in tinted[m]-untinted[m]
                               if tuple(c[:3] for c in t) in old[m])
    where = defaultdict(int)
    points = []
    for m, tris in list(added.items())+list(removed.items()):
        for tri in tris:
            points.extend(tri)
            for label in set(side(tri)):
                where[label] += 1
    report['where'] = dict(where)
    if points:
        p = np.asarray(points)
        report['bounds'] = [p.min(0).round(2).tolist(), p.max(0).round(2).tolist()]
    report['streams_equal'] = all(getattr(fitted, s).getstate() == getattr(plain, s).getstate()
                                  for s in ('rng', 'layout', 'details', 'decor'))
    report['entrances'] = (fitted.entrances, plain.entrances)
    report['bays_equal'] = all(
        list(fitted.bays(*a, fitted.base, fitted.eaves)) == list(plain.bays(*b, plain.base, plain.eaves))
        for a, b in zip(fitted.descriptors(), plain.descriptors()))
    for material in ('Showcase', 'ShopGlass', 'Prints'):
        report[f'{material}_equal'] = new.get(material, set()) == old.get(material, set())
    report['triangles'] = (sum(len(v) for v in new.values()), sum(len(v) for v in old.values()))
    # Nothing new may sit inside the footprint beyond the façade lining, or
    # cross into a neighbour.
    from shapely import Point
    inner = shape.buffer(-.06)
    report['inside_footprint'] = sum(inner.contains(Point(x, z))
                                     for tris in added.values() for tri in tris for x, _, z in tri)
    city = args[3]
    hits = set()
    fresh = [c for tris in added.values() for tri in tris for c in tri]
    for x, _, z in fresh:
        for i in city.tree.query(Point(x, z), predicate='intersects'):
            key = city.parcels[i][0]['id']
            if key != record['id']:
                hits.add(key)
    report['neighbours_touched'] = sorted(hits)
    report['eaves'] = round(fitted.eaves, 3)
    report['base'] = round(fitted.base, 3)
    report['level1'] = round(fitted.level(1), 3)
    return report


def digest(house):
    h = hashlib.sha256()
    for material, batch in sorted(house.batches.items()):
        h.update(material.encode())
        h.update(np.asarray(batch.points, dtype=np.float32).tobytes())
        h.update(np.asarray(batch.indices, dtype=np.uint32).tobytes())
    return h.hexdigest()


def table(rows):
    def fmt(s):
        if not s['runs']:
            return '–'
        if s['span'] < 1:
            return 'edge-on'
        r = ', '.join(f'{a:.1f}–{b:.1f}' for a, b in s['runs'])
        tree = f", {s['trees']} tree" if s['trees'] else ''
        return f"{r} m ({s['fraction']*100:.0f} %, {s['span']:.0f}°{tree})"
    lines = ['| Viewpoint | Eye (x, y, z) | Plzeňská front, U 0–20.10 | Štefánikova return, U 0–16.56 |',
             '| --- | --- | --- | --- |']
    for r in rows:
        x, y, z = r['eye']
        lines.append(f"| {r['name']} | {x:.1f}, {y:.2f}, {z:.1f} | {fmt(r['front'])} | {fmt(r['turn'])} |")
    return '\n'.join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--json', action='store_true')
    args = cli.parse_args()
    rows = sightlines()
    report = audit()
    if args.json:
        print(json.dumps(dict(sightlines=rows, audit=report), ensure_ascii=False, indent=1))
        return
    print(table(rows))
    print()
    for key, value in report.items():
        print(f'{key}: {value}')
    ok = (report['streams_equal'] and report['bays_equal'] and report['entrances'][0] == report['entrances'][1]
          and report['Showcase_equal'] and report['ShopGlass_equal'] and report['Prints_equal']
          and not report['inside_footprint'] and not report['neighbours_touched']
          and set(report['where']) <= {'front', 'return', 'corner'})
    if not ok:
        raise SystemExit('Štefánikova return audit failed')
    print('OK')


if __name__ == '__main__':
    main()
