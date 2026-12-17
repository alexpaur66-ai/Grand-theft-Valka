"""Original open bay for the hill garage on Pod Děvínem (way 50215454).

Replaces the closed steel door that buildings.Building.mapped_door draws on
this one face with an open, sheltered pull-in:

* the front wall re-clad around the opening (two 0.31 m piers and a lintel),
* panelled jamb casings, a lintel beam and a drip cap,
* an up-and-over door raised under the ceiling: recessed leaf, cross slats,
  pull handle and two guide rails,
* a concrete floor that follows the baked ground the wheels stand on,
* interior wall faces and a ceiling, so the shell reads from inside,
* side fixtures: a wall lamp and a small utility box on the piers.

The interior and the open door are fictional. OpenStreetMap records only
building=garage; the door position on the road face is the game's existing
assumption, not a photograph. Uses only the existing FacadeLime and
FacadeBays materials and the building's own seeded colours.

    python3 bay.py --obj /tmp/hillgarage.obj      # scratch preview only
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.append(str(HERE))

import buildings  # noqa: E402
from buildings import LIME, PANE, Batch, Wall, tint  # noqa: E402
from ground import Ground  # noqa: E402
import garage as garage_site  # noqa: E402

WALL = .18          # drawn wall thickness (collision rows are 2 × 0.09 m)
FLOOR = .012        # floor finish above the baked ground
LEAF = .045         # raised leaf thickness
SLATS = 9


def inner_ring(ring, inset):
    """Offset a clockwise-or-CCW quad ring inward by `inset` (straight skeleton for a convex quad)."""
    ring = np.asarray(ring, float)
    poly = __import__('shapely').Polygon(ring)
    inner = poly.buffer(-inset, join_style='mitre')
    pts = np.asarray(inner.exterior.coords)[:-1]
    # Keep the original vertex order: match each inner corner to the nearest outer corner.
    order = [int(np.argmin(np.linalg.norm(pts-p, axis=1))) for p in ring]
    return pts[order]


def build(s=None, ground=None, *, paint=None):
    """Return {material: Batch} in world metres (+X east, +Y up, +Z north)."""
    s = s or garage_site.site()
    ground = ground or Ground()
    house = garage_site.building()
    batches = defaultdict(Batch)
    door, h = s['door'], s['house']
    eaves, sill, head, half = h['eaves'], door['sill'], door['head'], door['half_width']
    walls, steel = h['walls'], h['steel']
    frame = tint(walls, 1.09 if house.ornate % 2 else .93)
    zinc = tint(steel, 1.48)
    paint = paint or garage_site.door_paint()
    a, b = np.asarray(s['face']['a']), np.asarray(s['face']['b'])
    face = Wall(a, b, batches)
    left, right = door['along']-half, door['along']+half
    ceiling = s['ceiling']['height']
    base = min(eaves-.22, h['base']+.61)
    foot = tint(walls, .66)

    # 1. Front cladding with the opening cut out (exterior() uses band for this).
    face.openings.append((left, right, sill, head))
    face.band(h['bottom'], base, 0, foot, bottom=tint(foot, .58))
    face.band(base, eaves, 0, walls, bottom=tint(walls, .84))
    house.garage_wall(face)            # the existing steel coping, unchanged

    # 2. Reveals through the wall thickness and the lintel soffit.
    for u, sign in ((left, 1), (right, -1)):
        p = [face.at(u, sill-.02, 0), face.at(u, head, 0), face.at(u, head, -WALL), face.at(u, sill-.02, -WALL)]
        batches[LIME].face(p if sign < 0 else p[::-1], tint(walls, .8))
    batches[LIME].face((face.at(left, head, 0), face.at(right, head, 0),
                        face.at(right, head, -WALL), face.at(left, head, -WALL)), tint(walls, .7))

    # 3. Panelled jamb casings, lintel beam and drip cap (outside the opening).
    for x0, x1 in ((left-.13, left-.012), (right+.012, right+.13)):
        face.ledge(x0, x1, sill-.02, head, .085, frame)
        for y0, y1 in ((sill+.18, sill+1.08), (sill+1.24, head-.16)):
            face.ledge(x0+.028, x1-.028, y0, y1, .094, tint(frame, .86), inset=.085)
    face.ledge(left-.13, right+.13, head, head+.115, .105, frame)
    face.ledge(left-.16, right+.16, head+.115, head+.142, .145, zinc)
    face.ledge(left-.05, right+.05, sill-.02, sill+.012, .06, steel)       # threshold strip

    # 4. Up-and-over door, raised: the leaf lies under the ceiling, painted face down.
    leaf_lo = head+.008
    leaf_hi = min(leaf_lo+LEAF, ceiling-.004)
    lw, rw = left+.05, right-.05
    d0, d1 = -WALL-.02, -WALL-2.30
    under = Wall(np.asarray(face.xz(lw, 0)), np.asarray(face.xz(rw, 0)), batches)   # same frame
    top = [face.at(lw, leaf_hi, d0), face.at(rw, leaf_hi, d0), face.at(rw, leaf_hi, d1), face.at(lw, leaf_hi, d1)]
    bot = [face.at(lw, leaf_lo, d0), face.at(lw, leaf_lo, d1), face.at(rw, leaf_lo, d1), face.at(rw, leaf_lo, d0)]
    batches[LIME].face(top[::-1], tint(paint, .8))       # faces up
    batches[LIME].face(bot[::-1], paint)                 # faces down: the painted outside of the leaf
    for u0, u1 in ((lw, rw),):
        batches[LIME].face((face.at(u0, leaf_lo, d0), face.at(u1, leaf_lo, d0),
                            face.at(u1, leaf_hi, d0), face.at(u0, leaf_hi, d0)), tint(paint, .7))
    # Recessed panels and cross slats under the leaf.
    span = (d0-d1)
    for i in range(SLATS):
        d = d0-span*(i+.5)/SLATS
        slat(batches, face, lw+.06, rw-.06, leaf_lo-.028, leaf_lo, d-.022, d+.022, tint(paint, .78))
    # Pull handle at the leading edge, two guide rails.
    slat(batches, face, door['along']-.12, door['along']+.12, leaf_lo-.05, leaf_lo, d0-.09, d0-.05, zinc)
    for u in (left+.01, right-.05):
        slat(batches, face, u, u+.04, leaf_lo-.05, ceiling, -WALL, d1-.15, tint(steel, .8))

    # 5. Interior: wall faces facing the room, ceiling, floor that follows the ground.
    outer = np.asarray(s['outline'])
    inner = inner_ring(outer, WALL)
    floor_lo = h['bottom']
    n = len(inner)
    for i in range(n):
        p, q = inner[i], inner[(i+1) % n]
        room = Wall(q, p, batches)                 # reversed: depth points into the room
        if np.allclose(outer[i], a, atol=1e-3) and np.allclose(outer[(i+1) % n], b, atol=1e-3):
            # Front wall inside: keep the opening.
            u_left = room.length-right
            u_right = room.length-left
            room.openings.append((u_left, u_right, sill, head))
        room.band(floor_lo, ceiling, 0, tint(walls, .92), bottom=tint(walls, .74))
    lo = [(*inner[i][:1], ceiling, inner[i][1]) for i in range(n)]
    pts = [(x, y, z) for x, y, z in lo]
    for j in range(1, n-1):
        tri = [pts[0], pts[j], pts[j+1]]
        nrm = np.cross(np.subtract(tri[1], tri[0]), np.subtract(tri[2], tri[0]))
        batches[LIME].face(tri if nrm[1] < 0 else tri[::-1], tint(walls, .78))
    floor(batches, ground, inner, door, face)

    # 6. Side fixtures on the piers (outside): lamp and utility box.
    lamp = left-.13-.02
    face.ledge(lamp-.09, lamp+.0, sill+1.86, sill+2.10, .14, steel)
    face.panel(lamp-.08, lamp-.01, sill+1.90, sill+2.06, .141, 'f3e5c4', bay=('office', 1))
    box = right+.13+.01
    face.ledge(box, box+.15, sill+.92, sill+1.24, .11, tint(steel, 1.15))
    face.ledge(box+.03, box+.12, sill+1.06, sill+1.10, .118, zinc)
    return batches


def slat(batches, face, u0, u1, y0, y1, d0, d1, color):
    """Closed box in the wall frame from depth d0 to d1 (either order)."""
    d0, d1 = max(d0, d1), min(d0, d1)
    P = {(i, j, k): face.at((u0, u1)[i], (y0, y1)[j], (d1, d0)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
    quads = [
        [(0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)],     # +d
        [(1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 0)],     # -d
        [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)],     # top
        [(0, 0, 1), (1, 0, 1), (1, 0, 0), (0, 0, 0)],     # bottom
        [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)],     # -u
        [(1, 0, 1), (1, 1, 1), (1, 1, 0), (1, 0, 0)],     # +u
    ]
    for q in quads:
        batches[LIME].face([P[k] for k in q], color)


def floor(batches, ground, inner, door, face, step=.5):
    """Concrete floor quads on a grid, each corner at the baked ground plus FLOOR."""
    import shapely
    poly = shapely.Polygon(inner)
    t = np.array([face.tx, face.tz])
    o = np.array([face.x, face.z])
    nrm = np.array(face.xz(0, 1))-o
    u = (inner-o) @ t
    d = (inner-o) @ nrm
    us = np.arange(u.min(), u.max()+step*.999, step)
    ds = np.arange(d.min(), d.max()+step*.999, step)
    for i in range(len(us)-1):
        for j in range(len(ds)-1):
            cell = shapely.box(us[i], ds[j], us[i+1], ds[j+1])
            quad = shapely.Polygon([o+t*uu+nrm*dd for uu, dd in cell.exterior.coords[:-1]])
            part = quad.intersection(poly)
            if part.is_empty or part.area < 1e-4:
                continue
            for geom in getattr(part, 'geoms', [part]):
                if geom.geom_type != 'Polygon':
                    continue
                ring = np.asarray(geom.exterior.coords)[:-1]
                pts = [(x, ground.sample(x, z)[0]+FLOOR, z) for x, z in ring]
                for k in range(1, len(pts)-1):
                    tri = [pts[0], pts[k], pts[k+1]]
                    n = np.cross(np.subtract(tri[1], tri[0]), np.subtract(tri[2], tri[0]))
                    if abs(n[1]) < 1e-9:
                        continue
                    batches[LIME].face(tri if n[1] > 0 else tri[::-1], 'a7a39b')


def meshes(batches):
    return [batch.export(('HillGarage', '50215454'), material)
            for material, batch in sorted(batches.items())]


def write_obj(path, ms):
    with open(path, 'w', encoding='utf-8') as f:
        base = 1
        for m in ms:
            f.write(f"o {m['name'].replace(' ', '_')}\n")
            for p, c in zip(m['positions'], m['colors']):
                f.write('v %.4f %.4f %.4f %.3f %.3f %.3f\n' % (*p, *(c[:3]/255)))
            for tri in np.asarray(m['indices']).reshape(-1, 3):
                f.write('f %d %d %d\n' % tuple(tri+base))
            base += len(m['positions'])


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--obj', help='write a scratch OBJ preview (not for git)')
    args = ap.parse_args()
    ms = meshes(build())
    for m in ms:
        print(m['name'], len(m['positions']), 'vertices', len(m['indices'])//3, 'triangles')
    if args.obj:
        write_obj(args.obj, ms)
