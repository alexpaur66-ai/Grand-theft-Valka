"""Original Stroupežnického front for OSM way 30635558 (tasks 401–403).

Builds the street face that the Anděl to Ženské domovy walk passes: the five
mapped wall edges 19, 15, 11, 9 and 7 of buildings.json id 35184402724390
(Stroupežnického 3181/21 and 3181/23). Writes front.json (counts and the OBJ hash)
and, with --obj, the OBJ; --check compares with front.json. Offline, NumPy and Shapely only.

Measured: wall positions and lengths (OSM outline), roof top 21.4 m above the
median lidar ground (heights.json, IPR Praha model), six levels and the flat roof
(OSM tags), ground-floor tenant categories (OSM points, category only).
Approximate: door positions (OSM points projected on the nearest wall).
Original interpretation, not verified against any photograph: storey split,
bay rhythm, materials, colours, canopy, signs and lighting.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = '35184402724390'
EDGES = (19, 15, 11, 9, 7)        # north to south along the street
TOP = 21.4                         # heights.json top_m (measured lead)
LEVELS = 6                         # OSM building:levels
GROUND_FLOOR = 4.6                 # design value
PARAPET = 0.9                      # design value
STOREY = (TOP - GROUND_FLOOR - PARAPET) / (LEVELS - 1)
PITCH = 3.0                        # target pier spacing, design value
REVEAL = 0.18                      # window and shop glass set back into the wall
FASCIA = (3.55, 4.35)
OUT_LOW = 0.12                     # nothing below 2.5 m stands further than this outside the wall
CANOPY = dict(depth=1.4, low=3.25, high=3.45)
# Door anchors: OSM points projected on the nearest facing wall (approximate),
# plus one hotel entrance placed by design in the recessed corner (unverified).
DOORS = (
    dict(node=8869309548, use='shop=books', width=1.8, kind='shop'),
    dict(node=995953368, use='tourism=museum', width=1.8, kind='shop'),
    dict(node=2822797860, use='leisure=fitness_centre', width=1.6, kind='shop'),
    dict(node=None, use='tourism=hotel (design position, unverified)', width=2.4, kind='hotel', edge=9, u=0.5),
)
MATERIALS = {
    # name: (day rgb, night rgb, emissive at night)
    'Render': ((0.80, 0.78, 0.74), (0.07, 0.07, 0.09), False),
    'Stone': ((0.42, 0.41, 0.40), (0.04, 0.04, 0.05), False),
    'Frame': ((0.22, 0.24, 0.26), (0.03, 0.03, 0.04), False),
    'Glass': ((0.30, 0.38, 0.44), (0.05, 0.06, 0.08), False),
    'ShopGlass': ((0.26, 0.33, 0.37), (1.00, 0.86, 0.62), True),
    'LitGlass': ((0.30, 0.38, 0.44), (0.95, 0.78, 0.50), True),
    'Fascia': ((0.16, 0.17, 0.18), (0.03, 0.03, 0.03), False),
    'Lamp': ((0.85, 0.85, 0.80), (1.00, 0.92, 0.75), True),
    'Canopy': ((0.55, 0.57, 0.58), (0.06, 0.06, 0.07), False),
}


def load(root=HERE.parents[1]):
    records = json.loads((root / 'Smichov/data/buildings.json').read_text(encoding='utf-8'))
    record = next(r for r in records if r['id'] == KEY)
    survey = json.loads((HERE / 'survey.json').read_text(encoding='utf-8'))
    row = next(r for r in survey['rows'] if r['id'] == KEY)
    walls = {w['edge']: w for w in row['walls']}
    osm = json.loads((HERE / 'osm-snapshot.json').read_text(encoding='utf-8'))
    points = {p['node']: p for p in osm['points']}
    return record, [walls[e] for e in EDGES], points


class Mesh:
    def __init__(self):
        self.v, self.f = [], {m: [] for m in MATERIALS}

    def quad(self, mat, a, b, c, d):
        n = len(self.v)
        self.v += [a, b, c, d]
        self.f[mat] += [(n, n + 1, n + 2), (n, n + 2, n + 3)]

    def quad_tri(self, mat, a, b, c):
        n = len(self.v)
        self.v += [a, b, c]
        self.f[mat].append((n, n + 1, n + 2))

    def box(self, mat, frame, u0, u1, y0, y1, d0, d1):
        """Axis box in wall frame: u along the wall, y up, d outward (negative = into the wall)."""
        p = lambda u, y, d: frame(u, y, d)
        c = [p(u0, y0, d0), p(u1, y0, d0), p(u1, y1, d0), p(u0, y1, d0),
             p(u0, y0, d1), p(u1, y0, d1), p(u1, y1, d1), p(u0, y1, d1)]
        # The back face (d0, inside the wall) is never visible and is left out.
        # Counter-clockwise seen from outside in this right-handed X east, Y up, Z north frame.
        for i in ((4, 7, 6, 5), (5, 6, 2, 1), (0, 3, 7, 4), (7, 3, 2, 6), (0, 4, 5, 1)):
            self.quad(mat, *(c[k] for k in i))

    def triangles(self):
        return sum(len(f) for f in self.f.values())


def wall_frame(wall):
    (ax, az), (bx, bz) = wall['a'], wall['b']
    length = math.hypot(bx - ax, bz - az)
    tx, tz = (bx - ax) / length, (bz - az) / length
    nx, nz = tz, -tx            # outward for the counter-clockwise outline used by survey.py
    return length, (lambda u, y, d: (ax + tx * u + nx * d, y, az + tz * u + nz * d)), (tx, tz), (nx, nz)


def project(point, walls):
    best = None
    for index, wall in enumerate(walls):
        length, _, (tx, tz), (nx, nz) = wall_frame(wall)
        dx, dz = point['x'] - wall['a'][0], point['z'] - wall['a'][1]
        u = min(max(dx * tx + dz * tz, 0.0), length)
        gap = math.hypot(dx - tx * u, dz - tz * u)
        if best is None or gap < best[2]:
            best = (index, u, gap)
    return best


def doors(walls, points):
    placed = []
    for door in DOORS:
        if door['node'] is None:
            index = EDGES.index(door['edge'])
            u, gap, basis = door['u'] * walls[index]['length'], None, 'design'
        else:
            index, u, gap = project(points[door['node']], walls)
            basis = 'osm point projected'
        length = walls[index]['length']
        half = door['width'] / 2
        u = min(max(u, half + 0.4), length - half - 0.4)
        placed.append(dict(edge=EDGES[index], u=round(u, 2), width=door['width'], kind=door['kind'],
                           use=door['use'], basis=basis, node=door['node'],
                           projection_gap=None if gap is None else round(gap, 2)))
    return placed


def bays(length, cuts):
    count = max(1, round(length / PITCH))
    edges = [length * i / count for i in range(count + 1)]
    return list(zip(edges, edges[1:]))


def build():
    record, walls, points = load()
    mesh = Mesh()
    placed = doors(walls, points)
    lit = 0
    for wall_index, wall in enumerate(walls):
        length, frame, _, _ = wall_frame(wall)
        mine = [d for d in placed if d['edge'] == EDGES[wall_index]]
        # Plinth, fascia, slab bands and parapet cap run the full wall.
        mesh.box('Stone', frame, 0, length, 0, 0.45, -0.02, 0.06)
        mesh.box('Fascia', frame, 0, length, *FASCIA, -0.02, 0.10)
        for level in range(1, LEVELS):
            y = GROUND_FLOOR + (level - 1) * STOREY
            mesh.box('Stone', frame, 0, length, y - 0.12, y + 0.06, -0.02, 0.05)
        mesh.box('Stone', frame, 0, length, TOP - 0.12, TOP + 0.04, -0.03, 0.08)
        for b0, b1 in bays(length, mine):
            mid = (b0 + b1) / 2
            door = next((d for d in mine if b0 - 0.2 <= d['u'] <= b1 + 0.2), None)
            # Ground floor: pier, recessed glazing, transom, door or stall riser.
            mesh.box('Render', frame, b0, b0 + 0.35, 0.45, FASCIA[0], -0.02, 0.04)
            g0, g1 = b0 + 0.35, b1 - (0.35 if b1 >= length - 1e-6 else 0)
            mesh.box('Frame', frame, g0, g1, 0.45, 0.62, -REVEAL, -REVEAL + 0.06)
            mesh.box('ShopGlass', frame, g0, g1, 0.62, 3.0, -REVEAL - 0.02, -REVEAL)
            mesh.box('Frame', frame, g0, g1, 3.0, 3.08, -REVEAL, -REVEAL + 0.05)
            mesh.box('ShopGlass', frame, g0, g1, 3.08, FASCIA[0], -REVEAL - 0.02, -REVEAL)
            for x in (g0, g1 - 0.06):
                mesh.box('Frame', frame, x, x + 0.06, 0.45, FASCIA[0], -REVEAL, -REVEAL + 0.05)
            if door:
                u0, u1 = door['u'] - door['width'] / 2, door['u'] + door['width'] / 2
                mesh.box('Frame', frame, u0 - 0.06, u0, 0.0, 2.6, -REVEAL, -REVEAL + 0.06)
                mesh.box('Frame', frame, u1, u1 + 0.06, 0.0, 2.6, -REVEAL, -REVEAL + 0.06)
                mesh.box('Frame', frame, u0, u1, 2.5, 2.6, -REVEAL, -REVEAL + 0.06)
                mesh.box('ShopGlass', frame, u0, u1, 0.02, 2.5, -REVEAL - 0.04, -REVEAL - 0.02)
                mesh.box('Frame', frame, door['u'] - 0.02, door['u'] + 0.02, 0.0, 2.5, -REVEAL - 0.02, -REVEAL + 0.02)
            # Sign plate on the fascia over each door (blank: no tenant names or brands).
            if door:
                mesh.box('Lamp', frame, door['u'] - 0.9, door['u'] + 0.9, FASCIA[0] + 0.18, FASCIA[1] - 0.18, 0.10, 0.13)
            # Fascia downlight per bay.
            mesh.box('Lamp', frame, mid - 0.12, mid + 0.12, FASCIA[0] - 0.05, FASCIA[0], 0.0, 0.10)
            # Upper floors: one window per bay with reveal, sill and a mullion.
            w0, w1 = b0 + 0.55, b1 - 0.55
            if w1 - w0 < 0.8:
                continue
            for level in range(1, LEVELS):
                y = GROUND_FLOOR + (level - 1) * STOREY
                s0, s1 = y + 0.85, y + STOREY - 0.45
                bright = (hash_cell(wall_index, round(mid, 1), level) % 5) == 0
                lit += bright
                mesh.box('LitGlass' if bright else 'Glass', frame, w0, w1, s0, s1, -REVEAL - 0.02, -REVEAL)
                mesh.box('Frame', frame, w0, w1, s0 - 0.05, s0, -REVEAL, -REVEAL + 0.04)
                mesh.box('Frame', frame, (w0 + w1) / 2 - 0.03, (w0 + w1) / 2 + 0.03, s0, s1, -REVEAL, -REVEAL + 0.04)
                mesh.box('Stone', frame, w0 - 0.05, w1 + 0.05, s0 - 0.1, s0 - 0.04, -0.02, 0.07)
                # Plaster reveals: head and both jambs.
                mesh.box('Render', frame, w0, w1, s1, s1 + 0.02, -REVEAL, 0.0)
                mesh.box('Render', frame, w0 - 0.02, w0, s0, s1, -REVEAL, 0.0)
                mesh.box('Render', frame, w1, w1 + 0.02, s0, s1, -REVEAL, 0.0)
        # Hotel canopy over its design-position entrance.
        for door in mine:
            if door['kind'] == 'hotel':
                half = door['width'] / 2 + 0.6
                mesh.box('Canopy', frame, door['u'] - half, door['u'] + half, CANOPY['low'], CANOPY['high'],
                         0.0, CANOPY['depth'])
                mesh.box('Lamp', frame, door['u'] - 0.3, door['u'] + 0.3, CANOPY['low'] - 0.03, CANOPY['low'],
                         CANOPY['depth'] - 0.5, CANOPY['depth'] - 0.2)
    shell(mesh, record)
    return record, walls, placed, mesh, lit


def shell(mesh, record):
    """Plain render on the other walls and a flat roof at TOP, so the pack can replace
    the generic house. Edge numbers follow survey.py's counter-clockwise ring."""
    import shapely
    from shapely.geometry import Polygon
    ring = list(zip(record['outline'][::2], record['outline'][1::2]))
    if not Polygon(ring).exterior.is_ccw:
        ring = ring[::-1]
    for index, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        if index in EDGES:
            continue
        mesh.quad('Render', (a[0], 0.0, a[1]), (a[0], TOP, a[1]), (b[0], TOP, b[1]), (b[0], 0.0, b[1]))
    for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(Polygon(ring))):
        (ax, az), (bx, bz), (cx, cz) = list(tri.exterior.coords)[:3]
        if (bx - ax) * (cz - az) - (bz - az) * (cx - ax) > 0:   # counter-clockwise in X/Z
            (bx, bz), (cx, cz) = (cx, cz), (bx, bz)
        mesh.quad_tri('Stone', (ax, TOP, az), (bx, TOP, bz), (cx, TOP, cz))


def hash_cell(*values):
    text = repr(values).encode()
    h = 2166136261
    for byte in text:
        h = ((h ^ byte) * 16777619) & 0xFFFFFFFF
    return h


def export(mesh):
    lines = ['# AndelFronts: original Stroupežnického front, game metres, X east, Y up, Z north.',
             '# Base at the median lidar ground of the outline (y = 0). Generated by front.py.']
    lines += [f'v {x:.3f} {y:.3f} {z:.3f}' for x, y, z in mesh.v]
    for mat, faces in mesh.f.items():
        if faces:
            lines.append(f'g {mat}')
            lines += [f'f {a + 1} {b + 1} {c + 1}' for a, b, c in faces]
    return '\n'.join(lines) + '\n'


def summary(record, walls, placed, mesh, lit):
    ys = [v[1] for v in mesh.v]
    return dict(
        building=KEY, way=int(KEY) - 2 ** 45,
        measured=dict(top_m=TOP, levels=LEVELS, roof='flat',
                      walls=[dict(edge=w['edge'], length=w['length'], a=w['a'], b=w['b']) for w in walls],
                      frontage_m=round(sum(w['length'] for w in walls), 2)),
        approximate=dict(doors=[d for d in placed if d['basis'] != 'design']),
        design=dict(ground_floor_m=GROUND_FLOOR, storey_m=round(STOREY, 3), parapet_m=PARAPET, pitch_m=PITCH,
                    reveal_m=REVEAL, fascia_m=list(FASCIA), canopy=CANOPY,
                    doors=[d for d in placed if d['basis'] == 'design']),
        counts=dict(vertices=len(mesh.v), triangles=mesh.triangles(),
                    per_material={m: len(f) for m, f in mesh.f.items()}, lit_upper_windows=lit,
                    obj_bytes=len(export(mesh).encode()),
                    obj_sha256=hashlib.sha256(export(mesh).encode()).hexdigest()),
        height_range=[round(min(ys), 3), round(max(ys), 3)])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--obj', type=Path, help='Also write the OBJ here (not kept in Git)')
    args = parser.parse_args(argv)
    record, walls, placed, mesh, lit = build()
    obj, info = export(mesh), json.dumps(summary(record, walls, placed, mesh, lit), ensure_ascii=False, indent=1) + '\n'
    if args.check:
        same = (HERE / 'front.json').read_text(encoding='utf-8') == info
        print('front.json matches (including the OBJ hash)' if same else 'front.json differs')
        return 0 if same else 1
    if args.obj:
        args.obj.write_text(obj)
    (HERE / 'front.json').write_text(info, encoding='utf-8')
    print(json.loads(info)['counts'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
