"""Checks for the upper-shell trial of Plzeňská 23/2 (tasks 65–67, issue #7).

    python3 unity/Tools/Smichov/Plzenska/check_upper_shell.py          # report, prints OK
    python3 unity/Tools/Smichov/Plzenska/check_upper_shell.py --json   # the same, machine readable

Bakes 23/2 with and without `upper_shell.SHELL` and reports, read-only:

1. Scope: seeded streams, bays, entrances, storey levels, shop rooms and the
   ground floor stay the same. Check shell vertices against neighbouring
   outlines below their nominal tops. Set-back storeys can rise above these.
2. Cap closure: every slab, rail and post the shell adds is a closed box, or
   open only on its back face where it sits flat on the render. The set-back
   top floor has a wall on every edge and a roof at the wall tops.
3. Roof fit: one flat roof at the street-wall top, the top floor inside the
   footprint and set back from both street faces, no tiled roof left, the
   street walls inside the 20 m envelope and the top below the measured roof.
4. Sight lines: per viewpoint of `stefanikova.py`, plus two pavement eyes,
   the elevation of the wall coping, the terrace rail and the top floor, and
   how much of the top floor shows over the rail.
5. Shade: a shade line under each long balcony, the sky cut over the street
   at each viewpoint and the afternoon shadow reach over Štefánikova, before
   and after.
6. Corner probes must land on an outward face. Test the exposed strips
   above 23/2 locally against both fitted blocks.
7. Stacked balconies (tasks 83–85): the three short balconies stand in the
   east bay of the Plzeňská front. Doors, rail clearances, the interrupted
   fifth-row balcony, the restored return bay and camera lines from both
   streets to every slab.

Game metres, +X east, +Y up, +Z north. Building heights are plan geometry
of the generator, not a Unity capture. Map data © OpenStreetMap
contributors, ODbL 1.0.
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from shapely import Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import buildings as art  # noqa: E402
import stefanikova  # noqa: E402
from Plzenska import upper_shell  # noqa: E402

ID = art.EATERY_CASES
WEST = upper_shell.WEST            # Plzeňská 232/4, the party wall to the west
# IPR Praha "Budovy 3D" roof top minus median lidar ground on the outline,
# from the project's open-data analysis (data base © IPR Praha, CC BY 4.0).
MEASURED_TOP = 26.16
SUN = (15, 30, 45)                 # sun elevations for the shadow reach, degrees


def site(key=ID):
    city = art.City()
    for i, (record, shape) in enumerate(city.parcels):
        if record['id'] == key:
            return record, shape, city.parts[i], city
    raise KeyError(key)


def bake(args, shell=True, calls=None):
    """Bake one address, optionally recording ledges and shade lines of its shell."""
    table = upper_shell.SHELL.copy()
    if not shell:
        del table[args[0]['id']]
    with patch.object(upper_shell, 'SHELL', table):
        house = art.Building(*args, defaultdict(art.Batch))
    if calls is None:
        house.bake()
        return house
    original_build = upper_shell.build

    def build(building, module):
        ledge, shade = art.Wall.ledge, art.shade_line

        def tracked(face, *a, **kw):
            lime = face.lime
            start = len(lime.indices)
            ledge(face, *a, **kw)
            calls['ledge'].append((face, a, kw, lime.indices[start:], lime))

        def shaded(face, *a, **kw):
            calls['shade'].append((face, a))
            return shade(face, *a, **kw)
        with patch.object(art.Wall, 'ledge', tracked), patch.object(art, 'shade_line', shaded):
            original_build(building, module)
    with patch.object(upper_shell, 'build', build):
        house.bake()
    return house


def triangles(house):
    out = defaultdict(set)
    for material, batch in house.batches.items():
        pts = np.round(np.asarray(batch.points, dtype=np.float64), 4)
        for tri in batch.indices:
            out[material].add(tuple(tuple(pts[i]) for i in tri))
    return out


def mesh(house):
    """All exported triangles of the building as an (n, 3, 3) array."""
    tris = []
    for material, batch in house.batches.items():
        if batch.indices:
            m = batch.export((0, 0), material)
            tris.append(m['positions'][m['indices'].reshape(-1, 3)].astype(float))
    return np.concatenate(tris)


def descriptors(house):
    """House.descriptors() without replacing the baked primary and return walls."""
    kept = house.primary, house.turn
    out = house.descriptors()
    house.primary, house.turn = kept
    return out


def covered(tris, eye, point):
    """True if the point lies on a triangle that faces the eye."""
    a, b, c = tris.transpose(1, 0, 2)
    normals = np.cross(b-a, c-a)
    front = normals @ (eye-point) > 0
    inside = front & (abs(((point-a)*normals).sum(axis=1)) < 1e-5*np.linalg.norm(normals, axis=1))
    for p, q in ((a, b), (b, c), (c, a)):
        inside &= (np.cross(q-p, point-p)*normals).sum(axis=1) >= -1e-10
    return bool(inside.any())


# ------------------------------------------------------------------ 1. scope

def scope(fitted, plain, args):
    record, shape, _, city = args
    new, old = triangles(fitted), triangles(plain)
    report = dict(added={m: len(new[m]-old[m]) for m in new if new[m]-old[m]},
                  removed={m: len(old[m]-new[m]) for m in old if old[m]-new[m]})
    report['streams_equal'] = all(getattr(fitted, s).getstate() == getattr(plain, s).getstate()
                                  for s in ('rng', 'layout', 'details', 'decor'))
    report['bays_equal'] = all(
        list(fitted.bays(*a, fitted.base, fitted.eaves)) == list(plain.bays(*b, plain.base, plain.eaves))
        for a, b in zip(descriptors(fitted), descriptors(plain)))
    report['entrances'] = [fitted.entrances, plain.entrances]
    report['levels_equal'] = all(math.isclose(fitted.level(f), plain.level(f)) for f in range(plain.stories+1))
    for material in ('Showcase', 'ShopGlass', 'Prints'):
        report[f'{material}_equal'] = new.get(material, set()) == old.get(material, set())
    # The shop floor: nothing below the dado may go, and only the cut-down
    # corner pilasters (now ending at the dado) may be new there.
    dado = plain.level(1)-.05
    low_new = {m: {t for t in new[m]-old[m] if max(p[1] for p in t) <= dado+1e-4} for m in new}
    low_old = {m: {t for t in old[m]-new[m] if max(p[1] for p in t) <= dado+1e-4} for m in old}
    report['ground_removed'] = sum(len(v) for v in low_old.values())
    faces = [f for f, _, _ in descriptors(fitted)]
    stray = 0
    for m, tris in low_new.items():
        for tri in tris:
            ok = False
            for f in faces:
                us = [(x-f.x)*f.tx+(z-f.z)*f.tz for x, _, z in tri]
                ds = [(x-f.x)*f.tz-(z-f.z)*f.tx for x, _, z in tri]
                if (max(abs(d-.0415)-.0415 for d in ds) <= 1e-3 and
                        (all(.05-1e-3 <= u <= .43+1e-3 for u in us) or
                         all(f.length-.43-1e-3 <= u <= f.length-.05+1e-3 for u in us))):
                    ok = True
                    break
            stray += not ok
    report['ground_added'] = sum(len(v) for v in low_new.values())
    report['ground_added_outside_pilasters'] = stray
    # Test new vertices against inset footprints below nominal building
    # tops. Internal trim between the two set-back storeys is above this cut.
    with patch.object(upper_shell, 'build', lambda *a: None):
        bare = triangles(bake(args))
    tops = {}
    hits = set()
    for m in new:
        for tri in new[m]-bare.get(m, set()):
            for x, y, z in tri:
                for i in city.tree.query(Point(x, z), predicate='intersects'):
                    key, other = city.parcels[i][0]['id'], city.parcels[i][1]
                    if key == record['id'] or not other.buffer(-.02).contains(Point(x, z)):
                        continue
                    if key not in tops:
                        tops[key] = art.Building(*site(key), defaultdict(art.Batch)).top
                    if y < tops[key]:
                        hits.add(key)
    report['shell_triangles'] = sum(len(new[m]-bare.get(m, set())) for m in new)
    report['neighbours_touched'] = sorted(hits)
    # The seeded generator already draws its cornice, coping and downpipe
    # on the party walls, a few centimetres into the plan of 232/4 and the
    # Štefánikova neighbour. Reported, not changed: they now run to the new top.
    def relief(tris):
        return sum(1 for m in tris for tri in tris[m] for x, _, z in tri
                   if any(city.parcels[i][0]['id'] != record['id'] and
                          city.parcels[i][1].buffer(-.02).contains(Point(x, z))
                          for i in city.tree.query(Point(x, z), predicate='intersects')))
    report['party_wall_relief_vertices'] = [relief(old), relief(new)]
    return report


# ---------------------------------------------------------- 2. cap closure

def closure(house, calls):
    """Open edges of each added box must lie flat on its own wall."""
    report = dict(boxes=0, closed=0, wall_backed=0, open=[])
    for face, a, kw, indices, lime in calls['ledge']:
        report['boxes'] += 1
        count = defaultdict(int)
        pts = lime.points
        for tri in indices:
            for i, j in ((0, 1), (1, 2), (2, 0)):
                p, q = (tuple(np.round(pts[tri[i]], 5)), tuple(np.round(pts[tri[j]], 5)))
                count[frozenset((p, q))] += 1
        # The two triangles of a quad share their diagonal. Count per edge:
        # a box edge is used by two quads, an open edge by one.
        loose = [e for e, n in count.items() if n == 1]
        if not loose:
            report['closed'] += 1
            continue
        good = True
        for edge in loose:
            for x, y, z in edge:
                u = (x-face.x)*face.tx+(z-face.z)*face.tz
                d = (x-face.x)*face.tz-(z-face.z)*face.tx
                if abs(d) > 1e-3 or u < -1e-3 or u > face.length+1e-3 or not house.base < y < house.attic_top+.06:
                    good = False
        if good:
            report['wall_backed'] += 1
        else:
            report['open'].append(dict(u=[round(a[0], 2), round(a[1], 2)], y=[round(a[2], 2), round(a[3], 2)]))
    # Set-back top floor: one wall per outline edge, roof at the wall heads.
    attic = house.attic_outline
    edges = list(art.edges(attic))
    lime = triangles(house)[art.LIME]
    head = house.attic_top
    walls = 0
    tris = mesh(house)
    for start, end in edges:
        wall = art.Wall(start, end, defaultdict(art.Batch))
        probe = np.array(wall.at(wall.length/2, (house.eaves+head)/2))
        outside = np.array(wall.at(wall.length/2, (house.eaves+head)/2, 5))
        walls += covered(tris, outside, probe)
    roof = sum(area(t) for t in lime if all(abs(p[1]-head) < 1e-3 for p in t))
    main = sum(area(t) for t in lime if all(abs(p[1]-house.eaves) < 1e-3 for p in t))
    report.update(attic_edges=len(edges), attic_walls_seen=walls,
                  attic_roof_m2=round(roof, 2), attic_outline_m2=round(attic.area, 2),
                  main_roof_m2=round(main, 2), footprint_m2=round(house.shape.area, 2))
    return report


def area(tri):
    a, b, c = (np.array(p) for p in tri)
    n = np.cross(b-a, c-a)
    return abs(n[1])/2 if abs(n[1]) > 1e-9 else 0


# ------------------------------------------------------------- 3. roof fit

def roof_fit(house, plain, spec):
    shape, attic = house.shape, house.attic_outline
    report = dict(
        street_wall_top=round(house.eaves-house.base, 3),
        coping_top=round(house.eaves+.047-house.base, 3),
        terrace_rail_top=round(house.eaves+spec['rail']-house.base, 3),
        attic_top=round(house.attic_top+.04-house.base, 3),
        envelope=spec['envelope'], measured_top=MEASURED_TOP,
        old_eaves=round(plain.eaves-plain.base, 3), old_ridge=round(plain.eaves+plain.rise-plain.base, 3),
        attic_inside=bool(shape.buffer(1e-6).contains(attic)),
        setback_front=round(min(-dist(house.primary, p) for p in attic.exterior.coords), 3),
        setback_return=round(min(-dist(house.turn, p) for p in attic.exterior.coords), 3),
        tiles=len(house.batches[art.TILE].indices) if art.TILE in house.batches else 0,
        old_tiles=len(plain.batches[art.TILE].indices) if art.TILE in plain.batches else 0)
    top = max(p[1] for m in triangles(house).values() for t in m for p in t)
    report['highest_point'] = round(top-house.base, 3)
    return report


def dist(face, p):
    """Signed distance outwards from a wall line."""
    return (p[0]-face.x)*face.tz-(p[1]-face.z)*face.tx


# ------------------------------------------------- 4. sight lines and 5. shade

def eyes():
    rows = stefanikova.sightlines()
    out = [(r['name'], np.array(r['eye'], dtype=float), r) for r in rows]
    # Two extra pavement eyes close under the walls.
    for name, (x, z) in (('Plzeňská pavement under the front, 3 m out', (-13.5, 13.9)),
                         ('Štefánikova pavement under the return, 4 m out', (-1.3, 26.4))):
        y = float(art.elevation(np.array([x]), np.array([z]))[0])+stefanikova.PEDESTRIAN_EYE
        out.append((name, np.array([x, y, z]), None))
    return out


def elevation_angle(eye, x, y, z):
    return math.degrees(math.atan2(y-eye[1], math.hypot(x-eye[0], z-eye[2])))


def sightlines(house, plain, spec):
    rows = []
    tris = mesh(house)
    old = mesh(plain)
    for name, eye, row in eyes():
        out = dict(name=name, eye=[round(v, 2) for v in eye])
        for label, face in (('front', house.primary), ('return', house.turn)):
            seen = row[('front' if label == 'front' else 'turn')]['fraction'] if row else None
            ex, ez = eye[0], eye[2]
            if dist(face, (ex, ez)) <= 0:
                out[label] = None
                continue
            # Nearest point of the wall to the eye, in plan.
            u = min(max((ex-face.x)*face.tx+(ez-face.z)*face.tz, .5), face.length-.5)
            wx, wz = face.xz(u)
            sx, sz = face.xz(u, -spec['setback'])
            coping = elevation_angle(eye, wx, house.eaves+.047, wz)
            rail = elevation_angle(eye, *face.at(u, house.eaves+spec['rail'], -.03))
            attic = elevation_angle(eye, sx, house.attic_top+.04, sz)
            # Height of the top floor that shows above the line over the rail.
            t = math.tan(math.radians(rail))
            hidden = eye[1]+t*math.hypot(sx-ex, sz-ez)
            out[label] = dict(plan_fraction=seen, u=round(u, 2), coping_deg=round(coping, 1),
                              rail_deg=round(rail, 1), attic_deg=round(attic, 1),
                              attic_shown_m=round(max(0, min(spec['attic']+.04, house.attic_top+.04-hidden)), 2))
        # Sky cut: the highest point of the building within 3° of the
        # direction to the front's midpoint (shade over the pavement).
        out['sky_cut_deg'] = [round(sky(old, eye, house.primary), 1), round(sky(tris, eye, house.primary), 1)]
        rows.append(out)
    return rows


def sky(tris, eye, face):
    mx, mz = face.xz(face.length/2)
    heading = math.atan2(mx-eye[0], mz-eye[2])
    pts = tris.reshape(-1, 3)
    az = np.arctan2(pts[:, 0]-eye[0], pts[:, 2]-eye[2])
    near = np.abs((az-heading+np.pi) % (2*np.pi)-np.pi) < math.radians(3)
    if not near.any():
        return 0.0
    p = pts[near]
    return float(np.degrees(np.arctan2(p[:, 1]-eye[1], np.hypot(p[:, 0]-eye[0], p[:, 2]-eye[2]))).max())


def shadow(house, plain):
    """Reach of the building's shadow past the Štefánikova return, sun from behind it."""
    out = {}
    face = house.turn
    for label, h in (('before', plain), ('after', house)):
        pts = mesh(h).reshape(-1, 3)
        back = np.array([-dist(face, (x, z)) for x, _, z in pts])     # metres behind the wall
        rise = pts[:, 1]-h.base
        out[label] = {e: round(float((rise/math.tan(math.radians(e))-back).max()), 2) for e in SUN}
    return out


def shade_lines(house, calls, spec):
    """Each long balcony needs a contact shade line directly below its slab."""
    y = house.level(house.stories)+.04-.12
    runs = upper_shell.balcony_runs(house, spec)
    found = 0
    for face, left, right in runs:
        found += any(f is face and abs(a[2]-y) < 1e-6 and a[0] <= left-.14+1e-6 and a[1] >= right+.14-1e-6
                     for f, a in calls['shade'])
    return dict(balconies=len(runs), shaded=found)


# --------------------------------------------------- 6. corners at street height

def corners(house, spec):
    tris = mesh(house)
    west = bake(site(WEST))
    named = {n: e for n, e, _ in eyes()}
    front, turn = house.primary, house.turn
    top, head, y5 = house.eaves, house.attic_top, house.level(house.stories)
    rail = spec['rail']
    runs = {id(f): (a, b) for f, a, b in upper_shell.balcony_runs(house, spec)}
    fl, fr = runs[id(front)]
    tl, tr = runs[id(turn)]
    east = [
        ('coping at the corner', named['Plzeňská zebra, north kerb'], front.at(front.length-.02, top, .25)),
        ('front terrace rail at the corner', named['Štefánikova crossing, west end'],
         front.at(front.length-.04, top+rail-.03, -.03)),
        ('return terrace rail at the corner', named['Štefánikova crossing, west end'],
         turn.at(.04, top+rail-.03, -.03)),
        ('front balcony slab, east end cap', named['Štefánikova crossing, west end'],
         front.at(fr+.14, y5-.03, .4)),
        ('return balcony slab, south end cap', named['Plzeňská zebra, north kerb'],
         turn.at(tl-.14, y5-.03, .4)),
        ('return balcony handrail, south end', named['Plzeňská zebra, north kerb'],
         turn.at(tl-.12, y5+.04+rail-.115, .69)),
        ('fifth-row render above the stacked balconies', named['Štefánikova crossing, west end'],
         front.at(stack_bay(house)[0], y5+.4)),
    ]
    # The three stacked slabs and their handrails, east ends from
    # Štefánikova and west ends from Plzeňská.
    for floor, left, right, y in stack_slabs(house):
        east += [
            (f'stack slab {floor}, east end cap', named['Štefánikova crossing, west end'],
             front.at(right+.14, y-.03, .4)),
            (f'stack handrail {floor}, east end', named['Štefánikova crossing, west end'],
             front.at(right+.12, y+.945, .69)),
            (f'stack slab {floor}, west end cap', named['tram stop U1040Z1 (Anděl)'],
             front.at(left-.14, y-.03, .4)),
            (f'stack slab {floor}, front edge', named['Plzeňská zebra, south kerb'],
             front.at((left+right)/2, y-.03, .75)),
        ]
    # Look back at the front from the lane west of the shared edge.
    lane = next(e for n, e in named.items() if n.startswith('lane') and dist(_west_face(house), (e[0], e[2])) > 0)
    w = _west_face(house)
    westward = [
        ('front balcony slab, west end cap', lane, front.at(fl-.14, y5-.03, .4)),
        ('front coping, west end', named['tram stop U1040Z1 (Anděl)'], front.at(.02, top, .25)),
    ]
    rows = []
    for name, eye, point in east+westward:
        rows.append(dict(name=name, eye=[round(v, 2) for v in eye], point=[round(v, 2) for v in point],
                         closed=covered(tris, np.asarray(eye, dtype=float), np.asarray(point, dtype=float))))
    # The 232/4 pad is higher. Test the exposed strips from the lower
    # terrace and roof, beyond the lip of the coping. Neither point can
    # be assumed visible from the street below the rail.
    west_tris = mesh(west)
    both = np.concatenate([tris, west_tris])
    for name, along, y, depth in (
        ('232/4 above the 23/2 terrace', spec['setback']/2, top+.15, .008),
        ('232/4 above the 23/2 attic', w.length/2, head+.25, 0.),
    ):
        eye = np.array(w.at(w.length-along, y, -.6))
        point = np.array(w.at(w.length-along, y, -depth))
        rows.append(dict(name=name, eye=eye.round(2).tolist(), point=point.round(2).tolist(),
                         closed=covered(west_tris, eye, point) and not blocked(both, eye, point)))
    return dict(west_eaves=round(west.eaves-house.base, 3), lane_eye=[round(v, 2) for v in lane], probes=rows)


def _west_face(house):
    """The footprint edge that ends at the front's west corner (party wall with 232/4)."""
    start = (house.primary.x, house.primary.z)
    for a, b in art.edges(house.shape):
        if math.dist(b, start) < 1e-6:
            return art.Wall(a, b, defaultdict(art.Batch))
    raise KeyError('west wall')


# ------------------------------------------- 7. stacked balconies (83–85)

def stack_bay(house):
    """(middle, pitch, index) of the front bay that carries the stack."""
    spec = art.RETURN[ID]
    rows = [(m, p, i, n) for f, i, n, m, p, *_ in house.shell_rows if f is house.primary]
    m, p, i, n = next(r for r in rows if r[2] == spec['stack'] % r[3])
    return m, p, i


def stack_slabs(house):
    """(floor, left, right, y) of the three stacked balconies as balcony() draws them."""
    spec = art.RETURN[ID]
    middle, pitch, _ = stack_bay(house)
    right = min(middle+pitch/2, house.primary.length-spec['corner'])
    return [(f, 2*middle-right+.14, right-.14, house.level(f)+.04) for f in spec['balconies']]


def openings(args):
    """Every aperture and balcony() call of a bake, by face."""
    calls = dict(aperture=[], balcony=[])
    originals = {name: getattr(art, name) for name in calls}

    def recorder(name):
        def wrapper(*a, **kw):
            calls[name].append(a)
            return originals[name](*a, **kw)
        return wrapper
    with patch.object(art, 'aperture', recorder('aperture')), patch.object(art, 'balcony', recorder('balcony')):
        house = bake(args)
    return house, calls


def blocked(tris, eye, point):
    """True if a triangle of the building lies between the eye and the point."""
    d = eye-point
    length = float(np.linalg.norm(d))
    d = d/length
    origin = point+d*.012
    a, b, c = tris.transpose(1, 0, 2)
    e1, e2 = b-a, c-a
    pv = np.cross(d, e2)
    det = (e1*pv).sum(axis=1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1/np.where(ok, det, 1), 0)
    tv = origin-a
    u = (tv*pv).sum(axis=1)*inv
    qv = np.cross(tv, e1)
    v = (qv*d).sum(axis=1)*inv
    t = (qv*e2).sum(axis=1)*inv
    hit = ok & (u >= 0) & (v >= 0) & (u+v <= 1) & (t > 0) & (t < length-.012)
    return bool(hit.any())


def stack(args, spec):
    """Access, rail clearance, the long-balcony break and camera lines of the stack."""
    house, calls = openings(args)
    front, turn = house.primary, house.turn
    middle, pitch, index = stack_bay(house)
    slabs = stack_slabs(house)
    y5 = house.level(house.stories)
    report = dict(bay=index, bays=sum(1 for f, *_ in house.shell_rows if f is front),
                  middle=round(middle, 3), pitch=round(pitch, 3),
                  middle_from_corner=round(front.length-middle, 3))

    def door(face, u, floor):
        y = house.level(floor)
        found = [a for a in calls['aperture'] if a[0] is face and abs(a[1]-u) < .01 and y < a[3] < y+1]
        if len(found) != 1:
            return None
        a = found[0]
        return dict(left=round(a[1]-a[2]/2, 3), right=round(a[1]+a[2]/2, 3), sill=round(a[3]-y, 3),
                    height=round(a[4]-a[3], 3), door=bool(a[3]-y < .2))
    stack_balconies = [a for a in calls['balcony'] if a[0] is front]
    report['front_balconies'] = len(stack_balconies)
    report['return_balconies'] = len([a for a in calls['balcony'] if a[0] is turn])
    neighbours = [m for f, i, _, m, *_ in house.shell_rows if f is front and i in (index-1, index+1)]
    rows = []
    for k, (floor, left, right, y) in enumerate(slabs):
        drawn = [a for a in stack_balconies if abs(a[3]-y) < 1e-6]
        d = door(front, middle, floor)
        above = slabs[k+1][3] if k+1 < len(slabs) else None
        below = door(front, middle, floor-1)
        # Window edges of the neighbouring bay on the same floor.
        side = [door(front, m, floor) for m in neighbours]
        rows.append(dict(
            floor=floor, drawn=len(drawn) == 1 and math.isclose(drawn[0][1], left) and math.isclose(drawn[0][2], right),
            slab=[round(left-.14, 3), round(right+.14, 3)], door=d,
            # Handrail span (balcony(): left-.12 … right+.12) against the jambs.
            jamb_clearance=[round(d['left']-(left-.12), 3), round(right+.12-d['right'], 3)] if d else None,
            corner_clearance=round(front.length-(right+.14), 3),
            neighbour_clearance=round(min((left-.14)-s['right'] for s in side if s), 3) if any(side) else None,
            threshold_step=round(d['sill']-(.04+.055), 3) if d else None,
            headroom=round((above-.12) - (y+.055), 3) if above else round(y5-.12-(y+.055), 3),
            rail_to_slab_above=round((above-.12)-(y+.98), 3) if above else None,
            lintel_below=round((y-.12)-(house.level(floor-1)+below['sill']+below['height']), 3) if below else None))
    report['slabs'] = rows
    # The old bay on the return: ordinary windows again on rows 2–4.
    t_middle = next(m for f, i, _, m, *_ in house.shell_rows if f is turn and i == 0)
    report['old_bay'] = [dict(floor=f, **(door(turn, t_middle, f) or {})) for f in art.RETURN[ID]['balconies']]
    # The fifth-row long balcony: broken over the stack, continuous over the old bay.
    runs = {('front' if f is front else 'turn'): (a, b) for f, a, b in upper_shell.balcony_runs(house, spec)}
    report['long'] = dict(
        front=[round(v, 3) for v in runs['front']], turn=[round(v, 3) for v in runs['turn']],
        gap_to_stack_bay=round((middle-pitch/2)-(runs['front'][1]+.14), 3),
        fifth_over_stack=door(front, middle, house.stories),
        fifth_over_old_bay=door(turn, t_middle, house.stories),
        old_bay_covered=bool(runs['turn'][0] <= t_middle-.745 and runs['turn'][1] >= t_middle+.745))
    # Camera lines to the slab front edge and both end caps of every stack
    # slab: the point must face the eye, lie in the wall stretch seen in plan
    # past other footprints (stefanikova.py) and not hide behind this building.
    tris = mesh(house)
    cams = []
    for name, eye, row in eyes():
        street = ('Štefánikova' if 'Štefánikova' in name else 'Plzeňská')
        seen = dict(front=0, east=0, west=0)
        for floor, left, right, y in slabs:
            for part, u, depth, normal in (('front', (left+right)/2, .75, None),
                                           ('east', right+.14, .4, 1), ('west', left-.14, .4, -1)):
                point = np.array(front.at(u, y-.03, depth))
                if normal is None:
                    faces = dist(front, (eye[0], eye[2])) > depth
                else:
                    faces = normal*((eye[0]-point[0])*front.tx+(eye[2]-point[2])*front.tz) > 0
                in_plan = row is None or any(a-.25 <= min(max(u, 0), front.length) <= b+.25
                                             for a, b in row['front']['runs'])
                if faces and in_plan and not blocked(tris, eye, point):
                    seen[part] += 1
        cams.append(dict(name=name, street=street, **seen))
    report['cameras'] = cams
    report['stats'] = dict(house.city.stats)
    return report


def stack_failures(st):
    out = []
    if st['front_balconies'] != 3 or st['return_balconies'] != 0:
        out.append('stack not on the front')
    if st['bay'] != st['bays']-1:
        out.append('stack not in the east bay')
    for r in st['slabs']:
        d = r['door']
        if not (r['drawn'] and d and d['door'] and d['height'] >= 2.0):
            out.append(f"no door onto slab {r['floor']}")
            continue
        if min(r['jamb_clearance']) < .25 or r['corner_clearance'] < .3:
            out.append(f"rail clearance at slab {r['floor']}")
        if r['neighbour_clearance'] is not None and r['neighbour_clearance'] < .3:
            out.append(f"slab {r['floor']} reaches the next window")
        if not 0 <= r['threshold_step'] <= .1 or r['headroom'] < 2.1:
            out.append(f"door opening at slab {r['floor']}")
        if r['lintel_below'] is not None and r['lintel_below'] < .25:
            out.append(f"slab {r['floor']} on the lintel below")
    if any(b.get('door', True) for b in st['old_bay']):
        out.append('old return bay not restored')
    lg = st['long']
    if lg['gap_to_stack_bay'] < 0 or not lg['fifth_over_stack'] or lg['fifth_over_stack']['door']:
        out.append('long balcony not broken over the stack')
    if not lg['old_bay_covered'] or not (lg['fifth_over_old_bay'] or {}).get('door'):
        out.append('long balcony not continued over the old bay')
    for street in ('Plzeňská', 'Štefánikova'):
        if not any(c['street'] == street and c['front'] == 3 for c in st['cameras']):
            out.append(f'stack not seen from {street}')
    return out


# ------------------------------------------------------------------- main

def audit():
    args = site()
    calls = defaultdict(list)
    house = bake(args, calls=calls)
    plain = bake(args, shell=False)
    spec = house.shell
    return dict(scope=scope(house, plain, args), closure=closure(house, calls),
                roof=roof_fit(house, plain, spec), sightlines=sightlines(house, plain, spec),
                shade=dict(lines=shade_lines(house, calls, spec), shadow=shadow(house, plain)),
                corners=corners(house, spec), stack=stack(args, spec),
                stats=dict(windows=sum(1 for _ in house.shell_rows), attic_m2=round(house.attic_outline.area, 1)))


def failures(r):
    s, c, f = r['scope'], r['closure'], r['roof']
    out = []
    if not (s['streams_equal'] and s['bays_equal'] and s['levels_equal'] and s['entrances'][0] == s['entrances'][1]):
        out.append('seeded layout changed')
    if not (s['Showcase_equal'] and s['ShopGlass_equal'] and s['Prints_equal']):
        out.append('shop rooms changed')
    if s['ground_removed'] or s['ground_added_outside_pilasters']:
        out.append('shop floor changed')
    if s['neighbours_touched']:
        out.append('neighbour touched')
    if c['open'] or c['closed']+c['wall_backed'] != c['boxes']:
        out.append('open cap')
    if c['attic_walls_seen'] != c['attic_edges'] or not math.isclose(c['attic_roof_m2'], c['attic_outline_m2'], abs_tol=.05):
        out.append('top floor not closed')
    if not math.isclose(c['main_roof_m2'], c['footprint_m2'], abs_tol=.05):
        out.append('main roof does not cover the footprint')
    if f['tiles'] or not f['attic_inside'] or f['street_wall_top'] > f['envelope']:
        out.append('roof fit')
    if min(f['setback_front'], f['setback_return']) < upper_shell.SHELL[ID]['setback']-1e-3:
        out.append('set-back too small')
    if f['highest_point'] > f['measured_top']:
        out.append('above the measured roof')
    sh = r['shade']['lines']
    if sh['shaded'] != sh['balconies']:
        out.append('balcony without shade line')
    if not all(p['closed'] for p in r['corners']['probes']):
        out.append('open corner: ' + ', '.join(p['name'] for p in r['corners']['probes'] if not p['closed']))
    return out + stack_failures(r['stack'])


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--json', action='store_true')
    args = cli.parse_args()
    report = audit()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        for key in ('scope', 'closure', 'roof'):
            print(f'{key}: {report[key]}')
        print('| Viewpoint | Front: coping, rail, top floor (°), top floor shown | '
              'Return: coping, rail, top floor (°), top floor shown | Sky cut before → after |')
        print('| --- | --- | --- | --- |')
        for row in report['sightlines']:
            def cell(v):
                return '–' if not v else (f"{v['coping_deg']}, {v['rail_deg']}, {v['attic_deg']}, "
                                          f"{v['attic_shown_m']:.2f} m")
            a, b = row['sky_cut_deg']
            print(f"| {row['name']} | {cell(row['front'])} | {cell(row['return'])} | {a}° → {b}° |")
        print(f"shade: {report['shade']}")
        print(f"corners: west eaves {report['corners']['west_eaves']} m, lane eye {report['corners']['lane_eye']}")
        for p in report['corners']['probes']:
            print(f"  {'closed' if p['closed'] else 'OPEN  '} {p['name']}")
        st = report['stack']
        print(f"stack: front bay {st['bay']} of {st['bays']}, middle {st['middle']} m "
              f"({st['middle_from_corner']} m from the corner), pitch {st['pitch']} m; "
              f"{st['front_balconies']} on the front, {st['return_balconies']} on the return")
        for r in st['slabs']:
            print(f"  floor {r['floor']}: slab {r['slab']}, door {r['door']}, jambs {r['jamb_clearance']}, "
                  f"corner {r['corner_clearance']}, next window {r['neighbour_clearance']}, "
                  f"step {r['threshold_step']}, headroom {r['headroom']}, rail to slab above "
                  f"{r['rail_to_slab_above']}, over lintel {r['lintel_below']}")
        print(f"  old return bay: {st['old_bay']}")
        print(f"  long balcony: {st['long']}")
        print('| Viewpoint | Street | Stack slab fronts seen | East caps | West caps |')
        print('| --- | --- | --- | --- | --- |')
        for c in st['cameras']:
            print(f"| {c['name']} | {c['street']} | {c['front']}/3 | {c['east']}/3 | {c['west']}/3 |")
    bad = failures(report)
    if bad:
        raise SystemExit('Upper shell audit failed: ' + '; '.join(bad))
    if not args.json:
        print('OK')


if __name__ == '__main__':
    main()
