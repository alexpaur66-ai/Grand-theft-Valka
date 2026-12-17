"""Original installable shell for the Na Konvářce block, OSM way 50215443 (tasks 419-421).

    python3 house.py            # rewrite house.json (summary, anchors, checks) and print it
    python3 house.py --check    # rebuild in memory and compare with house.json
    python3 house.py --pack P   # also write a PD01 pack (geometry.write_pack) to P

Measured: the roof, rebuilt face by face from roof.json (IPR Budovy 3D clipped
to the OSM outline, heights above the lidar ground median). Estimated: the base
level (the game's ground under the outline, as the generator does), the storey
grid, window sizes, the entrance, the garden wall. Nothing here was checked
against a photograph. Needs numpy and shapely 2, like Smichov/geometry.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / 'Smichov'))

KEY = '35184422304275'
ROOF = HERE / 'roof.json'
OUT = HERE / 'house.json'
PLAYER_HALF = 0.28           # world-aligned square half-size of the walker (WalkContacts.cs)
FOOTWAY_HALF = 1.026         # Smichov/hill_footway.py HALF_WIDTH
CARRIAGEWAY_CLEAR = 4.0      # design: wall stays this far from the drive line (centre)
# Estimated storey grid: three full storeys under the measured 9.94 m eave.
GROUND_FLOOR = 0.45          # floor above the base level (raised ground floor; estimate)
STOREY = 3.05
WINDOW_W, WINDOW_H, SILL = 1.20, 1.55, 0.90
BAY = 3.40                   # target bay pitch on long walls
DOOR_W, DOOR_H = 1.30, 2.35
GARDEN_OFFSET = 2.40         # garden wall line in front of the street facade (estimate)
GARDEN_H, GARDEN_T = 1.05, 0.30
GATE_W = 1.40
COLOURS = {
    'render': (214, 205, 184), 'plinth': (128, 122, 112), 'roof': (92, 62, 52),
    'glass': (40, 48, 56), 'frame': (236, 232, 222), 'door': (88, 64, 46),
    'coping': (150, 146, 138), 'canopy': (70, 72, 74),
}


def outline():
    for record in json.loads((TOOLS / 'Smichov/data/buildings.json').read_text(encoding='utf-8')):
        if record['id'] == KEY:
            return np.reshape(record['outline'], (-1, 2))
    raise SystemExit('outline missing')


def ground_fn():
    import geometry
    return geometry.elevation


class Mesh:
    def __init__(self):
        self.parts = {k: ([], []) for k in COLOURS}

    def tri(self, part, a, b, c):
        p, i = self.parts[part]
        n = len(p)
        p.extend([a, b, c])
        i.append((n, n+1, n+2))

    def quad(self, part, a, b, c, d):
        self.tri(part, a, b, c)
        self.tri(part, a, c, d)

    def wall(self, part, a, b, low, high, outward):
        points = ((a[0], low[0], a[1]), (a[0], high[0], a[1]),
                  (b[0], high[1], b[1]), (b[0], low[1], b[1]))
        if (b[1]-a[1])*outward[0] - (b[0]-a[0])*outward[1] < 0:
            points = points[::-1]
        points = tuple(dict.fromkeys(points))
        if len(points) == 4:
            self.quad(part, *points)
        elif len(points) == 3:
            self.tri(part, *points)

    def count(self):
        return {k: len(v[1]) for k, v in self.parts.items() if v[1]}

    def arrays(self):
        out = {}
        for k, (p, i) in self.parts.items():
            if i:
                out[k] = (np.array(p, float), np.array(i, int))
        return out


def roof_triangles(roof, base):
    """Measured faces -> triangles in game metres (x, y, z), y up."""
    tris = []
    for face in roof['faces']:
        xz = np.array(face['xz'])
        y = np.array(face['y'])
        poly = Polygon(xz)
        if not poly.is_valid:
            poly = poly.buffer(0)
        # plane through the ring vertices (least squares) so interior points get exact heights
        A = np.column_stack((xz, np.ones(len(xz))))
        plane = np.linalg.lstsq(A, y, rcond=None)[0]
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(poly)):
            pts = np.array(t.exterior.coords)[:3]
            hy = pts @ plane[:2] + plane[2]
            tri = [(float(px), float(h + base), float(pz)) for (px, pz), h in zip(pts, hy)]
            tris.append(tri)
    return tris


def roof_height(tris, x, z):
    """Height of the measured roof above point (x, z); None outside."""
    best = None
    for a, b, c in tris:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = a, b, c
        d = (z2-z3)*(x1-x3)+(x3-x2)*(z1-z3)
        if abs(d) < 1e-12:
            continue
        l1 = ((z2-z3)*(x-x3)+(x3-x2)*(z-z3))/d
        l2 = ((z3-z1)*(x-x3)+(x1-x3)*(z-z3))/d
        l3 = 1-l1-l2
        if min(l1, l2, l3) >= -1e-6:
            y = l1*y1+l2*y2+l3*y3
            best = y if best is None else max(best, y)
    return best


def build(ground=None):
    ground = ground or ground_fn()
    roof = json.loads(ROOF.read_text(encoding='utf-8'))
    ring = outline()
    poly = Polygon(ring)
    ccw = poly.exterior.is_ccw
    samples = [poly.exterior.interpolate(d) for d in np.arange(0, poly.exterior.length, 2.5)]
    gy = np.array([float(ground(p.x, p.y)) for p in samples])
    base = float(np.median(gy))                 # generator pad rule
    low = float(gy.min())
    mesh = Mesh()
    rtris = roof_triangles(roof, base)
    for t in rtris:
        # wind so the roof faces up
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
        ny = (bz-az)*(cx-ax)-(bx-ax)*(cz-az)
        mesh.tri('roof', *(t if ny > 0 else (t[0], t[2], t[1])))
    floor0 = base + GROUND_FLOOR
    eave = base + roof['eave_m']
    # route for the street face
    import csv
    with (TOOLS.parent / 'Assets/PragueDrive/Resources/Smichov/Route.csv').open(encoding='utf-8-sig') as f:
        route = [(float(r['s']), float(r['x']), float(r['y']), float(r['z'])) for r in csv.DictReader(f)
                 if r['street'] == 'Na Konvářce']
    drive = LineString([(x, z) for _, x, _, z in route])
    pts = list(zip(ring[:, 0], ring[:, 1]))
    edges = []
    for i in range(len(pts)):
        a, b = np.array(pts[i]), np.array(pts[(i+1) % len(pts)])
        t = b - a
        L = float(np.hypot(*t))
        t = t / L
        n = np.array([t[1], -t[0]]) if ccw else np.array([-t[1], t[0]])   # outward
        mid = (a+b)/2
        edges.append({'a': a, 'b': b, 't': t, 'n': n, 'len': L, 'mid': mid,
                      'road': float(drive.distance(Point(*(mid + n*0.01)))),
                      'faces_road': float(np.dot(n, np.array(drive.interpolate(drive.project(Point(*mid))).coords[0]) - mid)) > 0})
    street = max((e for e in edges if e['faces_road']), key=lambda e: e['len'])
    openings = []
    for e in edges:
        a, b, t, n, L = e['a'], e['b'], e['t'], e['n'], e['len']
        steps = max(1, int(math.ceil(L / 0.5)))
        # walls up to the roof underside along the edge (eave or gable), down to plinth
        for k in range(steps):
            u0, u1 = L*k/steps, L*(k+1)/steps
            p0, p1 = a + t*u0, a + t*u1
            inside0, inside1 = p0 - n*0.05, p1 - n*0.05
            h0 = roof_height(rtris, *inside0) or eave
            h1 = roof_height(rtris, *inside1) or eave
            g0, g1 = float(ground(*p0)) - 0.3, float(ground(*p1)) - 0.3
            mesh.wall('plinth', p0, p1, (min(g0, floor0), min(g1, floor0)), (floor0, floor0), n)
            mesh.wall('render', p0, p1, (floor0, floor0), (h0, h1), n)
        if L < 4.0:
            continue
        nb = max(1, int(round(L / BAY)))
        pitch = L / nb
        for floor in range(3):
            sill = floor0 + floor*STOREY + SILL
            for j in range(nb):
                c = (j+.5)*pitch
                door = e is street and floor == 0 and j == nb//2
                w, h = (DOOR_W, DOOR_H) if door else (WINDOW_W, WINDOW_H)
                y0 = floor0 if door else sill
                if y0 + h > eave - 0.35:
                    continue
                p0, p1 = a + t*(c-w/2) + n*0.02, a + t*(c+w/2) + n*0.02
                q0, q1 = p0 + n*0.01, p1 + n*0.01      # pane drawn just proud of the render (no wall cut)
                part = 'door' if door else 'glass'
                mesh.wall(part, q0, q1, (y0, y0), (y0+h, y0+h), n)
                # frame band
                f = 0.09
                for (u, v, y1, y2) in ((c-w/2-f, c-w/2, y0, y0+h+f), (c+w/2, c+w/2+f, y0, y0+h+f), (c-w/2, c+w/2, y0+h, y0+h+f)):
                    s0, s1 = a + t*u + n*0.05, a + t*v + n*0.05
                    mesh.wall('frame', s0, s1, (y1, y1), (y2, y2), n)
                if not door:
                    s0, s1 = a + t*(c-w/2-.06), a + t*(c+w/2+.06)
                    o0, o1 = s0 + n*0.08, s1 + n*0.08
                    mesh.quad('coping', (s0[0], y0, s0[1]), (s1[0], y0, s1[1]), (o1[0], y0, o1[1]), (o0[0], y0, o0[1]))
                else:
                    s0, s1 = a + t*(c-1.0), a + t*(c+1.0)
                    o0, o1 = s0 + n*1.1, s1 + n*1.1
                    yc = y0 + h + 0.35
                    mesh.quad('canopy', (s0[0], yc, s0[1]), (s1[0], yc, s1[1]), (o1[0], yc-0.08, o1[1]), (o0[0], yc-0.08, o0[1]))
                    openings.append({'kind': 'entrance', 'u_m': round(c, 3), 'xz': [round(float(v), 3) for v in a + t*c],
                                     'sill_y': round(y0, 3), 'outward': [round(float(v), 4) for v in n]})
    # garden wall in front of the street facade, gate opposite the entrance
    a, b, t, n, L = street['a'], street['b'], street['t'], street['n'], street['len']
    gate = openings[0]['u_m']
    runs = [(0.0, gate - GATE_W/2), (gate + GATE_W/2, L)]
    walls = []
    for u0, u1 in runs:
        p0 = a + t*u0 + n*GARDEN_OFFSET
        p1 = a + t*u1 + n*GARDEN_OFFSET
        line = LineString([p0, p1])
        walls.append(line)
        for k in range(max(1, int(math.ceil((u1-u0)/0.5)))):
            s0 = p0 + (p1-p0)*k/max(1, int(math.ceil((u1-u0)/0.5)))
            s1 = p0 + (p1-p0)*(k+1)/max(1, int(math.ceil((u1-u0)/0.5)))
            g0, g1 = float(ground(*s0)), float(ground(*s1))
            for side in (+1, -1):
                o0, o1 = s0 + n*side*GARDEN_T/2, s1 + n*side*GARDEN_T/2
                mesh.wall('plinth', o0, o1, (g0-.2, g1-.2), (g0+GARDEN_H, g1+GARDEN_H), n*side)
            i0, i1, e0, e1 = s0 - n*(GARDEN_T/2+.03), s1 - n*(GARDEN_T/2+.03), s0 + n*(GARDEN_T/2+.03), s1 + n*(GARDEN_T/2+.03)
            mesh.quad('coping', (i0[0], g0+GARDEN_H+.06, i0[1]), (i1[0], g1+GARDEN_H+.06, i1[1]), (e1[0], g1+GARDEN_H+.06, e1[1]), (e0[0], g0+GARDEN_H+.06, e0[1]))
    return {'mesh': mesh, 'base': base, 'low': low, 'eave': eave, 'roof': roof, 'edges': edges, 'street': street,
            'openings': openings, 'garden': walls, 'route': route, 'drive': drive, 'poly': poly, 'roof_tris': rtris}


def box(row):
    x, z, hw, hl, yaw = row[:5]
    b = Polygon([(-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)])
    return affinity.translate(affinity.rotate(b, -yaw, origin=(0, 0)), x, z)


def checks(h):
    smichov = TOOLS / 'Smichov'
    solids = []
    for fn in ('data/garden-collisions.json', 'data/foliage-collisions.json', 'data/fixture-collisions.json',
               'data/fleet-collisions.json'):
        solids += [box(r) for r in json.loads((smichov / fn).read_text(encoding='utf-8'))]
    prop = json.loads((smichov / 'Konvarce/proposed-collisions.json').read_text(encoding='utf-8'))
    solids += [box(r) for k in ('stone', 'garden') for r in prop[k]]
    roads = json.loads((smichov / 'data/roads.json').read_text(encoding='utf-8'))['features']
    paths = [LineString(np.reshape(f['xz'], (-1, 2))) for f in roads if f['kind'] == 'path']
    others = [Polygon(np.reshape(r['outline'], (-1, 2))) for r in
              json.loads((smichov / 'data/buildings.json').read_text(encoding='utf-8')) if r['id'] != KEY]
    walls = [w.buffer(GARDEN_T/2, cap_style='flat') for w in h['garden']]
    near = [s for s in solids if any(s.distance(w) < 10 for w in walls)]
    solid_clear = min((s.distance(w) for s in near for w in walls), default=None)
    path_clear = min(min(p.distance(w) for p in paths) for w in walls) - FOOTWAY_HALF
    drive_clear = min(h['drive'].distance(w) for w in walls)
    other_clear = min(min(o.distance(w) for o in others) for w in walls)
    # player square between facade and wall, and through the gate, at 0, 45, 90 degrees
    street = h['street']
    a, t, n = street['a'], street['t'], street['n']
    gate_u = h['openings'][0]['u_m']
    sq = {deg: affinity.rotate(Polygon([(-PLAYER_HALF, -PLAYER_HALF), (PLAYER_HALF, -PLAYER_HALF),
                                        (PLAYER_HALF, PLAYER_HALF), (-PLAYER_HALF, PLAYER_HALF)]),
                               deg, origin=(0, 0)) for deg in (0, 45, 90)}
    # note: the walker square is world-aligned; heading changes do not rotate it, but the
    # facade is not axis-aligned, so we test the square as it is at three facade-relative cases
    world = sq[0]
    probes = {'front_garden_mid': a + t*(street['len']*0.25) + n*(GARDEN_OFFSET/2),
              'gate': a + t*gate_u + n*GARDEN_OFFSET,
              'entrance_landing': a + t*gate_u + n*0.6}
    pocket = {}
    hard = walls + [h['poly']] + near
    for name, p in probes.items():
        s = affinity.translate(world, *p)
        pocket[name] = round(min(s.distance(o) for o in hard), 3)
    # sweep along the gate axis from the landing to beyond the wall
    path_min = min(min(affinity.translate(world, *(a + t*gate_u + n*d)).distance(o) for o in hard)
                   for d in np.arange(0.6, GARDEN_OFFSET + 1.0, 0.05))
    # sight: stations from which the street facade mid is seen in plan (from selection.json)
    sel = json.loads((HERE / 'selection.json').read_text(encoding='utf-8'))
    row = next(r for r in sel['candidates'] if r['id'] == KEY)
    mid = street['mid']
    return {
        'garden_wall_to_nearest_solid_m': round(solid_clear, 3) if solid_clear is not None else None,
        'garden_wall_to_footway_edge_m': round(path_clear, 3),
        'garden_wall_to_drive_line_m': round(drive_clear, 3),
        'garden_wall_to_other_footprints_m': round(other_clear, 3),
        'player_square_clearance_m': pocket,
        'player_gate_walk_min_clearance_m': round(path_min, 3),
        'street_facade_to_drive_line_m': round(street['road'], 2),
        'street_facade_length_m': round(street['len'], 2),
        'street_facade_mid_xz': [round(float(v), 3) for v in mid],
        'plan_visible_route_m': {'uphill': row['uphill_m'], 'downhill': row['downhill_m'],
                                 'stations': [row['first_station'], row['last_station']]},
    }


def summary(h):
    mesh = h['mesh']
    counts = mesh.count()
    blob = hashlib.sha256()
    for k, (p, i) in sorted(mesh.arrays().items()):
        blob.update(k.encode())
        blob.update(np.round(p, 4).astype('<f8').tobytes())
        blob.update(i.astype('<i4').tobytes())
    return {
        'note': 'Generated by house.py. Roof measured (roof.json); base, storeys, openings and garden wall are estimates.',
        'target_id': KEY, 'osm_way': int(KEY) - 2**45,
        'base_y': round(h['base'], 3), 'lowest_ground_y': round(h['low'], 3), 'eave_y': round(h['eave'], 3),
        'top_y': round(h['base'] + h['roof']['top_m'], 3),
        'generator_today': {'height_m': 17.0, 'note': 'buildings.json height; HillHeights/PICKS.md: generator builds 17.0 m then a 3.45 m mansard rise to 17.5 m'},
        'triangles': counts, 'triangles_total': sum(counts.values()),
        'mesh_sha256': blob.hexdigest(),
        'entrance': h['openings'][0],
        'proposed_collisions': garden_rows(h),
        'checks': checks(h),
    }


def garden_rows(h):
    """Garden wall runs as (x, z, half width, half length, yaw deg) like garden-collisions.json. Not wired."""
    rows = []
    for w in h['garden']:
        (x0, z0), (x1, z1) = w.coords
        yaw = math.degrees(math.atan2(x1-x0, z1-z0))
        rows.append([round((x0+x1)/2, 3), round((z0+z1)/2, 3), GARDEN_T/2, round(w.length/2, 3), round(yaw, 3)])
    # self-check: the row reproduces the run within 1 mm
    for row, w in zip(rows, h['garden']):
        assert box(row).hausdorff_distance(w.buffer(GARDEN_T/2, cap_style='flat')) < 0.002, row
    return rows


def pack_meshes(h):
    meshes = []
    for k, (p, i) in sorted(h['mesh'].arrays().items()):
        tri = p[i]
        nrm = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        normals = np.repeat(nrm, 3, axis=0)
        flat = tri.reshape(-1, 3)
        col = np.tile(np.array(COLOURS[k] + (255,), np.uint8), (len(flat), 1))
        meshes.append({'name': f'KonvarceHouse · {k}', 'positions': flat, 'normals': normals,
                       'indices': np.arange(len(flat)), 'colors': col, 'doubleSided': k in ('canopy', 'coping'),
                       'mode': 'solid', 'smoothness': .12 if k != 'glass' else .8})
    return meshes


def main(argv):
    h = build()
    text = json.dumps(summary(h), indent=1, ensure_ascii=False) + '\n'
    if '--pack' in argv:
        import geometry
        geometry.write_pack(argv[argv.index('--pack')+1], pack_meshes(h))
    if '--check' in argv:
        if json.loads(OUT.read_text(encoding='utf-8')) != json.loads(text):
            raise SystemExit('house.json is stale')
        print('house.json current')
        return
    OUT.write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main(sys.argv[1:])
