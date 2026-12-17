"""Original garage shells for the chosen Na Konvářce pair, set into the real slope (task 510).

    python3 bend.py                     # rewrite bend.json (summary and checks)
    python3 bend.py --check             # fail if bend.json is stale
    python3 bend.py --pack OUT.bytes    # write the PD01 pack (not committed)

Inputs: selection.json (which outlines), measured.json (IPR roof heights above
the lidar ground), Smichov/data/buildings.json (OSM outlines) and the game
ground (Smichov/geometry.elevation). Measured: outline, flat roof height above
the outline's median ground. Design (no photograph used): door count, sizes,
pier rhythm, colours, retaining-wall coping. World metres, +X east, +Z north, Y up.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from shapely import LineString, Point, Polygon, constrained_delaunay_triangles, get_parts

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / 'Smichov'))
sys.path.insert(0, str(TOOLS / 'Architecture/KonvarceHouse'))

KEYS = tuple(json.loads((HERE / 'selection.json').read_text(encoding='utf-8'))['chosen'])
STRIP = .5          # wall strip width, m
PLINTH = .30        # wall runs this far below the game ground
COPING = .20        # retaining wall rises this far above ground where the bank is higher than the roof
SLAB = .22          # roof slab edge depth
DOOR_W, DOOR_H, BAY = 2.40, 2.10, 2.95   # design values
LINTEL = .15
RECESS = .12
PIER = .05          # pier projection; contacts tolerate 0.06 m below 2.5 m
COLORS = {           # original design colours
    'concrete': (168, 165, 156), 'slab': (140, 138, 130), 'door': (93, 106, 100),
    'reveal': (118, 116, 110), 'coping': (154, 149, 138), 'roof': (112, 110, 104),
}


def records():
    rows = {r['id']: r for r in json.loads((TOOLS / 'Smichov/data/buildings.json').read_text(encoding='utf-8'))}
    return [rows[k] for k in KEYS]


def measured():
    return {b['target_id']: b for b in json.loads((HERE / 'measured.json').read_text(encoding='utf-8'))['buildings']}


def drive_line():
    import select_house as S
    st = S.resample(S.route())
    return LineString([(x, z) for _, x, z, _, _ in st])


class Mesh:
    def __init__(self):
        self.batches = {}

    def quad(self, batch, a, b, c, d):
        """a b c d run left to right along the bottom, then back along the top,
        as seen from the visible side in (x, z) ccw outline order; with Y up the
        front-facing winding is a c b, a d c."""
        self.tri(batch, a, c, b)
        self.tri(batch, a, d, c)

    def tri(self, batch, a, b, c):
        p = np.array([a, b, c], dtype=float)
        n = np.cross(p[1]-p[0], p[2]-p[0])
        length = np.linalg.norm(n)
        if length < 1e-9:
            return
        self.batches.setdefault(batch, []).append((p, n/length))


def build():
    from geometry import elevation
    line = drive_line()
    meas = measured()
    mesh = Mesh()
    info = []
    doors = []
    for rec in records():
        flat = np.reshape(rec['outline'], (-1, 2))
        poly = Polygon(flat)
        # Orient the ring counter-clockwise in (x, z) so that the outward wall
        # normal of edge a->b is (u_z, -u_x); checked below.
        if not poly.exterior.is_ccw:
            flat = flat[::-1]
            poly = Polygon(flat)
        ring = np.vstack([flat, flat[:1]])
        a0, b0 = ring[0], ring[1]
        u0 = (b0-a0)/np.hypot(*(b0-a0))
        mid = (a0+b0)/2 + .05*np.array([u0[1], -u0[0]])
        if poly.contains(Point(*mid)):
            raise ValueError('outline orientation: outward normal points inside')
        # The generator's pad rule: median game ground every 2.5 m on the outline.
        pts = np.array(poly.exterior.segmentize(2.5).coords)
        base = float(np.median(elevation(pts[:, 0], pts[:, 1])))
        m = meas[rec['id']]
        roof = base + m['roof_low_m']
        mids = [(ring[i]+ring[i+1])/2 for i in range(len(flat))]
        lengths = [float(np.hypot(*(ring[i+1]-ring[i]))) for i in range(len(flat))]
        # Door face: the edge (at least one door wide) with the most clear height
        # under the measured roof, i.e. the downhill face cut into the bank.
        def clear(i):
            a, b = ring[i], ring[i+1]
            g = elevation(*(a+np.outer(np.linspace(0, 1, 9), b-a)).T)
            return roof - float(np.median(g))
        usable = [i for i in range(len(flat)) if lengths[i] >= 2.6]
        near = lambda i: line.distance(LineString([ring[i], ring[i+1]]))
        tall = [i for i in usable if clear(i) >= DOOR_H+LINTEL]
        street = min(tall, key=near) if tall else max(usable, key=clear)
        for i in range(len(flat)):
            a, b = ring[i], ring[i+1]
            L = lengths[i]
            u = (b-a)/L
            out = np.array([u[1], -u[0]])     # outward for a ccw ring (x east, z north)
            spans = []
            if i == street:
                width = min(DOOR_W, L-.5)
                count = max(1, int((L-.6) // BAY))
                first = (L - count*BAY)/2 if count > 1 else L/2 - BAY/2
                for k in range(count):
                    c = first + (k+.5)*BAY
                    lo, hi = c-width/2, c+width/2
                    g = elevation(*(a+np.outer([lo, c, hi], u)).T)
                    sill = float(np.max(g))
                    if roof - LINTEL - sill >= DOOR_H:
                        spans.append((lo, hi, sill))
                doors.append({'target_id': rec['id'], 'edge': i, 'count': len(spans),
                              'clear_height_m': [round(roof-LINTEL-s, 2) for _, _, s in spans]})
            n = max(1, int(math.ceil(L/STRIP)))
            for k in range(n):
                s0, s1 = L*k/n, L*(k+1)/n
                p0, p1 = a+u*s0, a+u*s1
                g0, g1 = (float(v) for v in elevation(np.array([p0[0], p1[0]]), np.array([p0[1], p1[1]])))
                t0, t1 = max(roof, g0+COPING), max(roof, g1+COPING)
                low0, low1 = g0-PLINTH, g1-PLINTH
                inside = [sp for sp in spans if sp[0] < (s0+s1)/2 < sp[1]]
                if inside:
                    sill = inside[0][2]
                    head = sill + DOOR_H
                    # wall above the door head
                    mesh.quad('Concrete', _p(p0, head), _p(p1, head), _p(p1, t1), _p(p0, t0))
                    mesh.quad('Concrete', _p(p0, low0), _p(p1, low1), _p(p1, sill), _p(p0, sill))
                    r0, r1 = p0 - out*RECESS, p1 - out*RECESS
                    mesh.quad('Door', _p(r0, sill), _p(r1, sill), _p(r1, head), _p(r0, head))
                    # door head soffit, facing down
                    mesh.quad('Reveal', _p(p0, head), _p(r0, head), _p(r1, head), _p(p1, head))
                else:
                    mesh.quad('Concrete', _p(p0, low0), _p(p1, low1), _p(p1, t1), _p(p0, t0))
                    if t0 > roof + 1e-6 or t1 > roof + 1e-6:
                        # retaining-wall coping cap where the bank stands above the roof
                        ci0, ci1 = p0 - out*.25, p1 - out*.25
                        mesh.quad('Coping', _p(p0, t0), _p(p1, t1), _p(ci1, t1), _p(ci0, t0))
            # door jambs
            for lo, hi, sill in spans:
                for s, sign in ((lo, 1), (hi, -1)):
                    p = a+u*s
                    r = p - out*RECESS
                    head = sill + DOOR_H
                    if sign > 0:
                        mesh.quad('Reveal', _p(p, sill), _p(r, sill), _p(r, head), _p(p, head))
                    else:
                        mesh.quad('Reveal', _p(r, sill), _p(p, sill), _p(p, head), _p(r, head))
            # piers between doors on the street face, projecting PIER
            if i == street and len(spans) > 1:
                for (lo0, hi0, s0_), (lo1, hi1, s1_) in zip(spans, spans[1:]):
                    c = (hi0+lo1)/2
                    w = min(.30, (lo1-hi0)*.8)
                    q0, q1 = a+u*(c-w/2), a+u*(c+w/2)
                    g = float(np.min(elevation(np.array([q0[0], q1[0]]), np.array([q0[1], q1[1]]))))-PLINTH
                    f0, f1 = q0+out*PIER, q1+out*PIER
                    mesh.quad('Slab', _p(f0, g), _p(f1, g), _p(f1, roof), _p(f0, roof))
                    mesh.quad('Slab', _p(q0, g), _p(f0, g), _p(f0, roof), _p(q0, roof))
                    mesh.quad('Slab', _p(f1, g), _p(q1, g), _p(q1, roof), _p(f1, roof))
            # roof slab fascia band
            mesh.quad('Slab', _p(a+out*.03, roof-SLAB), _p(b+out*.03, roof-SLAB), _p(b+out*.03, roof+.04), _p(a+out*.03, roof+.04))
        # flat roof slab, facing up
        for t in get_parts(constrained_delaunay_triangles(poly)):
            c = np.array(t.exterior.coords)[:3]
            tri = [(float(x), roof+.04, float(z)) for x, z in c]
            p = np.array(tri)
            if np.cross(p[1]-p[0], p[2]-p[0])[1] < 0:
                tri = tri[::-1]
            mesh.tri('Roof', *tri)
        g_out = elevation(pts[:, 0], pts[:, 1])
        info.append({
            'target_id': rec['id'], 'osm_way': int(rec['id'])-2**45, 'area_m2': round(poly.area, 1),
            'game_base_y': round(base, 3), 'roof_y': round(roof, 3),
            'roof_above_median_ground_m': m['roof_low_m'],
            'game_ground_range_m': [round(float(g_out.min())-base, 2), round(float(g_out.max())-base, 2)],
            'lidar_ground_range_m': m['ground_range_on_outline_m'],
            'door_edge': street, 'door_edge_length_m': round(lengths[street], 2),
            'nearest_drive_line_m': round(poly.distance(line), 2),
            'door_edge_to_drive_line_m': round(line.distance(LineString([ring[street], ring[street+1]])), 2),
        })
    return mesh, info, doors


def _p(xz, y):
    return (float(xz[0]), float(y), float(xz[1]))


def _xz(xz, y):
    return _p(xz, y)


def pack_meshes(mesh):
    out = []
    for name in sorted(mesh.batches):
        tris = mesh.batches[name]
        pos = np.concatenate([p for p, _ in tris])
        nrm = np.repeat(np.array([n for _, n in tris]), 3, axis=0)
        col = np.tile(np.array([*COLORS[name.lower()], 255]), (len(pos), 1))
        out.append({'name': f'KonvarceBend/{name}', 'positions': pos.ravel().tolist(),
                    'normals': nrm.ravel().tolist(), 'indices': list(range(len(pos))),
                    'colors': col.ravel().tolist(), 'smoothness': .12})
    return out


def summary():
    mesh, info, doors = build()
    tris = {k: len(v) for k, v in sorted(mesh.batches.items())}
    digest = hashlib.sha256()
    for k in sorted(mesh.batches):
        for p, _ in mesh.batches[k]:
            digest.update(np.round(p, 4).astype('<f8').tobytes())
    return {
        'note': 'Generated by bend.py. Measured: outlines (OSM), flat roof heights (IPR Budovy 3D over DMR 5G). '
                'Design: doors, piers, colours, coping. Game ground: Smichov/geometry.elevation.',
        'buildings': info, 'doors': doors, 'triangles': tris, 'triangles_total': sum(tris.values()),
        'geometry_sha256': digest.hexdigest(),
        'design': {'door_w_m': DOOR_W, 'door_h_m': DOOR_H, 'bay_m': BAY, 'lintel_m': LINTEL, 'recess_m': RECESS,
                   'pier_m': PIER, 'coping_m': COPING, 'plinth_m': PLINTH},
    }


def main(argv):
    if '--pack' in argv:
        from geometry import write_pack
        mesh, _, _ = build()
        write_pack(argv[argv.index('--pack')+1], pack_meshes(mesh))
        return
    out = HERE / 'bend.json'
    text = json.dumps(summary(), indent=1) + '\n'
    if '--check' in argv:
        if out.read_text(encoding='utf-8') != text:
            sys.exit('bend.json is stale')
        print('bend.json is current')
        return
    out.write_text(text, encoding='utf-8')
    print(text[:2500])


if __name__ == '__main__':
    main(sys.argv[1:])
