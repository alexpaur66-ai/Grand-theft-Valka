"""Measured roof and fitted exterior for the Na Konvářce block."""

from collections import defaultdict
import json
import math
from pathlib import Path

import numpy as np
import shapely as sh

KEY = '35184422304275'
ROOF = Path(__file__).with_name('roof.json')
RENDER = 'd2bf9e'
STONE = 'dad0b9'
PLINTH = '878178'
METAL = '4e554f'
STREET = (-72.829, -1919.553)
REVEAL = -.137


def roof_mesh(outline):
    """Partition the whole footprint around the surveyed roof planes."""
    source = json.loads(ROOF.read_text(encoding='utf-8'))
    planes = []
    for face in source['faces']:
        xz = np.asarray(face['xz'])
        plane = np.linalg.lstsq(np.column_stack((xz, np.ones(len(xz)))), face['y'], rcond=None)[0]
        shape = sh.Polygon(xz)
        if not shape.is_valid:
            shape = shape.buffer(0)
        planes.append((shape, plane))
    rings = [outline.boundary, *(p.boundary for p, _ in planes)]
    cells = sh.get_parts(sh.polygonize(sh.get_parts(sh.union_all(rings, grid_size=1e-6))))
    limits = (min(min(f['y']) for f in source['faces']), max(max(f['y']) for f in source['faces']))
    triangles = []
    for cell in cells:
        if cell.area <= 1e-8 or not outline.covers(cell.representative_point()):
            continue
        for tri in sh.get_parts(sh.constrained_delaunay_triangles(cell)):
            center = tri.representative_point()
            # The unmeasured perimeter strips take the nearest measured slope.
            _, plane = min(planes, key=lambda row: row[0].distance(center))
            ring = sh.orient_polygons(tri, exterior_cw=True).exterior.coords
            xz = tuple(tuple(p) for p in ring[:3])
            y = np.clip(np.asarray(xz) @ plane[:2] + plane[2], *limits)
            triangles.append((xz, y, plane[:2]))
    area = sum(sh.Polygon(xz).area for xz, _, _ in triangles)
    if not math.isclose(area, outline.area, abs_tol=.001):
        raise ValueError('The measured roof partition does not cover the footprint')

    # Join nearly coincident mesh vertices from the independently fitted
    # planes while preserving the real steps between roof levels.
    vertices = defaultdict(list)
    for xz, y, _ in triangles:
        for i, point in enumerate(xz):
            vertices[point].append((y, i))
    for shared in vertices.values():
        shared.sort(key=lambda v: v[0][v[1]])
        group = []
        for row in shared:
            if group and row[0][row[1]]-group[0][0][group[0][1]] > .023:
                weld(group)
                group = []
            group.append(row)
        weld(group)
    return triangles


def weld(group):
    height = np.mean([y[i] for y, i in group])
    for y, i in group:
        y[i] = height


def cheek(face, low, high, color):
    """Triangulate a band in one wall plane, including a tapered end."""
    a, b = face.at(0, low[0]), face.at(face.length, low[1])
    c, d = face.at(face.length, high[1]), face.at(0, high[0])
    uv = ((0, low[0]/3), (0, high[0]/3), (face.length/3, high[1]/3), (face.length/3, low[1]/3))
    for ids in ((0, 1, 2), (0, 2, 3)):
        points = (a, d, c, b)
        face.lime.face([points[i] for i in ids], color, [uv[i] for i in ids])


def fitted_roof(building, art, cornice):
    base = building.base
    edges = defaultdict(list)
    roof = roof_mesh(building.shape)
    for xz, y, slope in roof:
        gradient = np.linalg.norm(slope)
        pitched = gradient > .2
        xy = np.asarray(xz)
        across = slope/gradient if pitched else np.array((0, 1))
        along = (-across[1], across[0])
        points = [(x, base+h, z) for (x, z), h in zip(xz, y)]
        uv = np.column_stack((xy @ along, (xy @ across)*math.hypot(1, gradient)))/3.6
        material = art.TILE if pitched else art.LIME
        finish = 'c98667' if pitched else '747a75'
        building.batches[material].face(points, finish, uv)
        for i, a in enumerate(xz):
            j = (i+1) % 3
            b = xz[j]
            edges[tuple(sorted((a, b)))].append((a, b, y[i], y[j]))

    for edge, uses in edges.items():
        a, b, h0, h1 = uses[0]
        if len(uses) == 1:
            if building.shape.boundary.distance(sh.LineString(edge).interpolate(.5, normalized=True)) > 2e-5:
                raise ValueError('Unmatched edge inside the fitted Konvářce roof')
            face = art.Wall(b, a, building.batches)
            cheek(face, (cornice, cornice), (base+h1, base+h0), RENDER)
        elif len(uses) == 2:
            _, _, l1, l0 = uses[1]
            if h0 == l0 and h1 == l1:
                continue
            d0, d1 = h0-l0, h1-l1
            if d0*d1 < -1e-8:
                t = d0/(d0-d1)
                m = tuple(u+(v-u)*t for u, v in zip(a, b))
                at = h0+(h1-h0)*t
                sides = ((a, m, h0, at, l0, at), (m, b, at, h1, at, l1))
            else:
                sides = ((a, b, h0, h1, l0, l1),)
            for p, q, hi0, hi1, lo0, lo1 in sides:
                if hi0+hi1 >= lo0+lo1:
                    p, q = q, p
                    low, high = (lo1, lo0), (hi1, hi0)
                else:
                    low, high = (hi0, hi1), (lo0, lo1)
                cheek(art.Wall(p, q, building.batches), tuple(base+h for h in low),
                      tuple(base+h for h in high), '858783')
        else:
            raise ValueError('Overlapping planes in the fitted Konvářce roof')


def window(face, opening, tile, *, rail=False):
    a, b, sill, head = opening
    tint = 204+(tile*13+int(a*19)+int(sill*31)) % 25
    face.panel(a, b, sill, head, REVEAL, (tint, tint, tint-5), ('window', tile))
    face.ledge(a-.046, b+.046, sill-.069, sill+.022, .076, STONE, inset=REVEAL, close=False)
    face.ledge(a-.07, b+.07, head-.029, head+.108, .041, STONE, inset=REVEAL, close=False)
    face.ledge(a-.071, a, sill, head, .038, STONE, inset=REVEAL)
    face.ledge(b, b+.071, sill, head, .038, STONE, inset=REVEAL)
    if rail:
        for x in np.linspace(a-.022, b+.022, 8):
            face.ledge(x-.012, x+.012, sill, sill+.424, .142, METAL, inset=.112)
        face.ledge(a-.042, b+.042, sill+.411, sill+.451, .151, METAL, inset=.104)


def doorway(face, opening):
    a, b, sill, head = opening
    face.panel(a, b, sill, head, REVEAL, 'bcb6a3', ('door', 4))
    face.ledge(a-.104, a+.005, sill, head+.145, .046, STONE, inset=REVEAL)
    face.ledge(b-.005, b+.104, sill, head+.145, .046, STONE, inset=REVEAL)
    face.ledge(a-.104, b+.104, head, head+.145, .06, STONE, inset=REVEAL)
    face.ledge(a-.143, b+.143, head+.141, head+.193, .081, METAL, inset=-.039)
    face.ledge(a, b, sill-.075, sill, .027, '99918a', inset=REVEAL)
    # Two mounting plates on the exterior, shallow enough to sit on the wall face.
    face.ledge(b+.166, b+.263, sill+1.097, sill+1.251, .032, METAL)
    face.ledge(b+.168, b+.256, sill+1.866, sill+2.074, .053, '786e59')
    face.panel(b+.181, b+.244, sill+1.902, sill+2.043, .054, 'c5b896')


def wall_bands(face, bottom, plinth, cornice, art):
    # Each horizontal slice sees only side-by-side openings. In particular
    # three stacked windows can share the same vertical line on a wall.
    breaks = {y for _, _, sill, head in face.openings for y in (sill, head)}
    for lo, hi, low_color, high_color in ((bottom, plinth, '766e64', PLINTH),
                                         (plinth, cornice, 'b9a68b', RENDER)):
        levels = [lo, *sorted(y for y in breaks if lo < y < hi), hi]
        colors = np.array([art.rgb(low_color), art.rgb(high_color)])
        for a, b in zip(levels, levels[1:]):
            fractions = (np.array((a, b))-lo)/(hi-lo)
            dark, light = np.rint(colors[0]+fractions[:, None]*(colors[1]-colors[0])).astype(int)
            face.band(a, b, 0, tuple(light), bottom=tuple(dark))


def frontage_courses(face, door, base):
    # A thin stone cap on the rough plinth and two quiet belt courses
    # above it tie the long run of individual window surrounds together.
    y = base + .32
    for a, b in ((.03, door[0]-.12), (door[1]+.12, face.length-.03)):
        face.ledge(a, b, y-.082, y+.002, .043, 'ac9a84', close=False)
    for y in (base+3.79, base+6.73):
        face.ledge(.03, face.length-.03, y-.054, y+.006, .035, 'bbab91', close=False)


def build(building, art):
    from AndelFronts.streetfront import threshold_heights

    base = building.base
    cornice = base + 9.72
    plinth = base + .32
    descriptors = building.descriptors()
    street = next(face for face, _, _ in descriptors if math.dist((face.x, face.z), STREET) < .014)
    # Keep the existing, connected mosaic approach aimed at the same door.
    # The approach bake advances the layout seed on every wall in outline order.
    [old] = [bay for face, grade, direction in descriptors
             for bay in building.bays(face, grade, direction, base, building.eaves)
             if face is street and bay.entry == 'door']
    door_grade, = threshold_heights([street.xz(old.center, .38)])
    door_sill = door_grade+.045
    door = (old.center-.655, old.center+.655, door_sill, door_sill+2.20)

    bays, samples = [], []
    for edge, (face, _, _) in enumerate(descriptors):
        count = max(1, round(face.length/3.32)) if face.length > 3.2 else 0
        centers = [(i+.5)*face.length/count for i in range(count)]
        bays.append((edge, face, centers))
        samples.extend(face.xz(u, .21) for u in centers)
    ground = iter(threshold_heights(samples))
    for edge, face, centers in bays:
        panes = []
        for i, u in enumerate(centers):
            grade = next(ground)
            for level in range(3):
                sill = base+1.21+level*2.94
                if sill < grade+.27:
                    continue
                opening = (u-.599, u+.599, sill, sill+1.55)
                tile = (edge*5 + i*3 + level*7) % 12
                panes.append((opening, tile, face is street and i in (2, 6) and level > 0))
            if face is street and i in (1, 3, 5, 7):
                sill = grade+.46
                panes.append(((u-.31, u+.31, sill, sill+.52), 16+i, False))
        face.openings = sorted([p[0] for p in panes] + ([door] if face is street else []))
        wall_bands(face, building.bottom, plinth, cornice, art)
        face.ledge(.023, face.length-.023, cornice-.108, cornice, .062, STONE, inset=-.033)
        for opening, tile, rail in panes:
            window(face, opening, tile, rail=rail)
        if face is street:
            doorway(face, door)
            frontage_courses(face, door, base)
        if face.length > 7:
            face.ledge(.128, .186, plinth+.10, cornice-.09, .058, '686f65')
    fitted_roof(building, art, cornice)
