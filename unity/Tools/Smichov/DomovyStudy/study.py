"""Compare the Radlická elevation of Ženské domovy with open street references.

    python3 unity/Tools/Smichov/DomovyStudy/study.py           # write views.csv, evidence.csv
    python3 unity/Tools/Smichov/DomovyStudy/study.py --check   # fail if either is stale

Read-only and offline. Inputs are references.json (links and observations,
no images), the committed Houses.bytes and Ground.bytes, data/buildings.json
and the Domovy generator, which supplies the present shell values.

views.csv tests each reference camera against each wall in plan view, as in
Domovy/visibility.py: other mapped footprints and the complex's own wings block
a sight line, heights are ignored, trees, signs and traffic are not modelled.
`framed` uses the heading recorded on the file page and an assumed ±30° half
angle, because no lens data was used. A finding may only cite a photograph
that frames part of its wall in plan. This does not resolve occlusion of
individual features by foliage, signs or vehicles.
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
sys.path.insert(0, str(HERE.parent / 'Domovy'))
sys.path.insert(0, str(HERE.parent / 'data'))
import domovy  # noqa: E402
import portal  # noqa: E402
import upper  # noqa: E402
from projection import xz  # noqa: E402
from visibility import NAMES, blockers  # noqa: E402

REFERENCES = HERE / 'references.json'
VIEWS = HERE / 'views.csv'
EVIDENCE = HERE / 'evidence.csv'
WALLS = (17, 16, 15, 10)          # Radlická, north end, west wing court side, main entrance
HALF_ANGLE = 30.
STEP = .5
STATUSES = ('measured', 'approximate', 'unverified')
LICENCES = ('CC BY-SA 4.0', 'CC BY-SA 3.0', 'CC BY 3.0', 'ODbL 1.0', 'CC0',
            'CC BY (version not stated in the IPR feed)')


def load():
    return json.loads(REFERENCES.read_text(encoding='utf-8'))


def footprints():
    return [sh.Polygon(np.reshape(r['outline'], (-1, 2)))
            for r in json.loads((domovy.DATA / 'buildings.json').read_text(encoding='utf-8'))]


def cameras(data):
    """Recorded camera positions. One that falls inside a mapped footprint
    (a location error on the file page) moves toward the complex until it is
    2 m clear of every footprint. moved_m records the shift."""
    shapes = footprints()
    tree = sh.STRtree(shapes)
    target = np.asarray(sh.Polygon(domovy.outline('buildings.json', domovy.COMPLEX)).centroid.coords[0])
    for ref in data['references']:
        if ref['kind'] != 'photo':
            continue
        start = eye = np.array(xz(ref['lon'], ref['lat']))
        if len(tree.query(sh.Point(eye), predicate='intersects')):
            ahead = (target-eye)/np.linalg.norm(target-eye)
            while len(tree.query(sh.Point(eye).buffer(2.), predicate='intersects')):
                eye = eye + .25*ahead
        yield ref, eye, round(float(np.linalg.norm(eye-start)), 1)


def bearing(v):
    return math.degrees(math.atan2(v[0], v[1])) % 360


def offset(a, b):
    return (a-b+180) % 360 - 180


def sight(layer):
    """Share of each wall each camera sees in plan, and within the recorded heading."""
    body = sh.Polygon([f.a for f in layer.body])
    tree = blockers(body)
    rows = []
    for ref, eye, moved in cameras(load()):
        for index in WALLS:
            face = layer.body[index]
            u = np.arange(STEP/2, face.length, STEP)
            points = np.array([face.xz(v, .05) for v in u])
            outward = (eye-face.a) @ face.n > 0
            seen, framed, angles = 0, 0, []
            for p in points:
                if not outward:
                    break
                line = sh.LineString([eye, p])
                if len(tree.query(line, predicate='intersects')):
                    continue
                seen += 1
                angle = offset(bearing(p-eye), ref['heading'])
                angles.append(angle)
                framed += abs(angle) <= HALF_ANGLE
            middle = face.xz(face.length/2)
            rows.append(dict(ref=ref['id'], wall=index, name=NAMES[index],
                             camera_x=round(float(eye[0]), 1), camera_z=round(float(eye[1]), 1), moved_m=moved,
                             heading=ref['heading'],
                             distance_m=round(float(np.linalg.norm(middle-eye)), 1),
                             seen=round(seen/len(points), 2), framed=round(framed/len(points), 2),
                             left_deg=round(min(angles), 1) if angles else '',
                             right_deg=round(max(angles), 1) if angles else ''))
    return rows


def shell(layer):
    """Present shell and Domovy values used in the findings."""
    rad = layer.body[17]
    assert rad is max(layer.body, key=lambda f: f.length)
    sash = [b for b in layer.bays if b.face == rad.index and b.kind == 'sash']
    heads = sorted({b.y1 for b in sash})
    upper_row = [b for b in sash if b.y1 == heads[-1]]
    ground_row = [b for b in sash if b.y1 == heads[0]]
    door, = [b for b in layer.bays if b.face == rad.index and b.kind == 'door']
    ground = np.median([layer.foot(rad, v)[0] for v in np.linspace(1, rad.length-1, 12)])
    top = layer.walls[rad.index][1]
    west = min(layer.upper, key=lambda f: sh.LineString([f.a, f.b]).distance(
        sh.Point(rad.xz(rad.length/2))))
    if west.index != layer.report['upper']['attic_face']:
        raise ValueError('The ribbon is on a different face from the west wing')
    ribbon = upper.attic_limits(layer)['ribbon']
    count = layer.report['ribbon panes']
    stacks = layer.report['upper']['stacks']
    entrance = layer.report['portal']
    if (domovy.PANELLED.get(rad.index), domovy.PANELLED.get(16)) != ('alternate', 'paired'):
        raise ValueError('Update findings F3 and F9 for the revised panel layout')
    records = {r['id']: r for r in json.loads((domovy.DATA / 'buildings.json').read_text(encoding='utf-8'))}
    parts = {r['id']: r for r in json.loads((domovy.DATA / 'parts.json').read_text(encoding='utf-8'))}
    lawn = sh.Polygon(next(r for r in load()['references'] if r['id'] == 'O1')['outline'])
    xs, zs = np.meshgrid(np.arange(-132, -107, .5), np.arange(-425, -360, .5))
    pts = sh.points(xs.ravel(), zs.ravel())
    inside = sh.contains(lawn, pts)
    _, kind = layer.ground.height(xs.ravel()[inside], zs.ravel()[inside])
    return dict(
        complex_height=records[domovy.COMPLEX]['height'], upper_height=parts[domovy.UPPER]['height'],
        radlicka_rows=len(heads), radlicka_pitch=round(float(np.diff(heads).mean()), 2),
        radlicka_wall=round(float(top-ground), 1), radlicka_length=round(rad.length, 1),
        radlicka_bays=len(upper_row), radlicka_ground_bays=len(ground_row),
        radlicka_bay=round(float(np.diff(sorted(b.u0 for b in upper_row)).mean()), 2),
        window_width=domovy.WINDOW_WIDTH, end_window=domovy.END_WINDOW_WIDTH,
        upper_pitch=round((ribbon['u'][1]-ribbon['u'][0])/count, 3), attic_west=count,
        north=stacks['north']['axes'], south=stacks['south']['axes'],
        stack_rows=len(upper.STACK_ROWS), gallery_depth=upper.DEPTH, overhang=upper.ROOF_REACH,
        panels=layer.report['blue panels'], panel=domovy.PANEL,
        plaster=domovy.PLASTER, sill=domovy.SILL, surround=domovy.SURROUND,
        door_from=round(door.u0, 1), door_to=round(door.u1, 1), portal_width=2*entrance['half'],
        cap_mm=round(1000*entrance['cap_height']), stair_bays=entrance['stair_bays'],
        lawn_area=round(lawn.area), lawn_grass=f'{np.mean(kind == 3):.0%}',
        lawn_pavement=f'{np.mean(kind == 2):.0%}')


def evidence(views, values):
    seen = {(v['ref'], v['wall']): v for v in views}
    rows = []
    data = load()
    kinds = {r['id']: r['kind'] for r in data['references']}
    for f in data['findings']:
        proof = [r for r in f['refs'] if kinds[r] != 'photo'
                 or (f['wall'] is not None and seen[r, f['wall']]['framed'] > 0)]
        rows.append(dict(id=f['id'], aspect=f['aspect'],
                         wall='' if f['wall'] is None else NAMES[f['wall']],
                         status=f['status'], ours=f['ours'].format(**values),
                         observed=f['observed'].format(**values),
                         refs=' '.join(f['refs']), proving_refs=' '.join(proof),
                         visible_from_route='yes' if f['visible_from_route'] else 'no'))
    return rows


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def build():
    _, layer = domovy.generate()
    views = sight(layer)
    return table(views), table(evidence(views, shell(layer)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs = dict(zip((VIEWS, EVIDENCE), build()))
    for path, text in outputs.items():
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != text:
                raise SystemExit(f'Stale {path.name}: run study.py')
        else:
            path.write_text(text, encoding='utf-8')
    print('views.csv and evidence.csv', 'current' if args.check else 'written')


if __name__ == '__main__':
    main()
