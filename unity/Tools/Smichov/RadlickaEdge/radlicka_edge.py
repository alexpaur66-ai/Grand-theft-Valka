"""Ženské domovy · Radlická wall foot and lawn edge (Astra tasks 368–370).

368 · Survey. Re-runs the DomovyLife dead-ground survey (no upright game
geometry within 3 m) on the current packs. The fourth largest dead patch is
the Radlická verge in front of the west wing (wall 17 of OSM way 30625501).
Below the ground-floor sills that wall shows only the bare shell plinth.

369–370 · Layer. One stretch along wall 17, from 4.0 m south of its north
corner (clear of the generator door and its threshold) to its south corner:

* a stone socle of coursed slabs with recessed dark joints, under the
  existing plaster, which overhangs it by 32 mm;
* semi-basement windows at grade, under eight ground-floor axes,
  each with a stone sill, a dark steel frame, dark glass and a bar grille;
* flush granite edging along both edges of the lawn.

Everything below 2.5 m stays within HUG of the wall or lies FLUSH on the
the paving, as in Domovy. The existing wall contact encloses every upright.

    python3 -B unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py            # write RadlickaEdge.bytes
    python3 -B unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py --check    # rebuild and compare
    python3 -B unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py --report   # print mesh counts and stations

Observed (approximate, DomovyStudy F2 and F11, Commons R1/R2 2014): semi-basement
windows at grade on the Radlická face; a plain kerb edge to the lawn with no
fence or hedge. Inferred here: one semi-basement window per ground-floor
axis, every size, the stone socle, its coursing, the grille and all colours.
Map data © OpenStreetMap contributors, ODbL 1.0 (sources.json).
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
from geometry import write_pack  # noqa: E402
import domovy  # noqa: E402
from domovy import Mesh, box, rect, tint  # noqa: E402

PACK = domovy.RES / 'RadlickaEdge.bytes'
REPORT = HERE / 'report.json'

FACE = 17                 # Radlická face of the west wing, as in Domovy and DomovyStudy
U_START = 4.0             # clear of the generator door (u 1.67–2.92) and its threshold
U_END_PAD = .18           # align to the edge of the existing plaster
HUG = domovy.HUG          # .16 m, deepest wall-hugging element below head height
FLUSH = (.004, .012)      # edging rises 4–12 mm above the baked ground

# Socle (inferred)
SOCLE = .069              # slab face, metres proud of the shell (render is .101)
JOINT = .008              # open joint between slabs
JOINT_BACK = .049         # dark mortar plane behind the joints
COURSE = .5               # course height, counted down from the render underside
SLAB = 1.2                # slab length; alternate courses are offset by half
BURY = .05                # slabs run this far below the local ground

# Semi-basement windows (inferred sizes)
WIN_W = .9
WIN_SILL = .30            # above the highest ground under the opening
WIN_MAX_H = .70
WIN_MIN_H = .40
WIN_HEAD_GAP = .20        # stone kept between head and render underside
FRAME = .05               # frame width
GLASS_D = .023
FRAME_D = (.021, .042)
SILL_D = .088
SILL_T = .056
SILL_OVER = .05           # sill runs past the opening at each end
BAR_R = .007
BAR_PITCH = .11
BAR_D = .058

# Lawn edging (inferred material, observed plain edge)
EDGE_W = .124
EDGE_REACH = 16.0

STONE = 'c5cfd6'          # light grey granite tone over the Granite texture
MORTAR = '6c7071'
STEEL = '394143'
EDGING = 'e3e2d9'


def face():
    return domovy.faces_of(domovy.outline('buildings.json', domovy.COMPLEX))[FACE]


def render_underside(f):
    """Lowest point of the Domovy render (plaster) on this face, u >= U_START."""
    out = []
    for batch in domovy.read_pack(domovy.PACK):
        if 'plaster' not in batch['name']:
            continue
        p = batch['positions'].astype(float)
        u, d = f.local(p[:, 0], p[:, 2])
        m = (u > U_START) & (u < f.length) & (d > .05) & (d < HUG)
        out.append(p[m, 1])
    return float(np.concatenate(out).min())


def ground_low_row(f):
    """U centres of the lowest Domovy sash row on this face (tints.csv)."""
    import csv
    with (HERE.parent / 'Domovy' / 'tints.csv').open(encoding='utf-8') as source:
        rows = list(csv.DictReader(source))
    pts = []
    for r in rows:
        u, d = f.local(np.array([float(r['x'])]), np.array([float(r['z'])]))
        if abs(d[0]) < .3 and 0 < u[0] < f.length:
            pts.append((round(float(u[0]), 3), float(r['y'])))
    low = min(y for _, y in pts)
    return sorted(u for u, y in pts if abs(y - low) < .01)


def ground_line(ground, f, u0, u1, d=.2, step=.1):
    us = np.arange(u0, u1 + step/2, step)
    xz = np.array([f.xz(u, d) for u in us])
    y, _ = ground.height(xz[:, 0], xz[:, 1])
    return us, y


def windows(ground, f, top):
    """Semi-basement openings (u0, u1, sill, head) under each ground-floor axis."""
    out = []
    for uc in ground_low_row(f):
        u0, u1 = uc - WIN_W/2, uc + WIN_W/2
        if u0 < U_START + .3 or u1 > f.length - U_END_PAD - .3:
            continue
        _, y = ground_line(ground, f, u0 - SILL_OVER, u1 + SILL_OVER, d=.3)
        sill = float(y.max()) + WIN_SILL
        head = min(sill + WIN_MAX_H, top - WIN_HEAD_GAP)
        if head - sill >= WIN_MIN_H:
            out.append((round(u0, 4), round(u1, 4), round(sill, 4), round(head, 4)))
    return out


def subtract(r, holes):
    """Rectangle (u0, u1, y0, y1) minus holes, as up to 4 pieces per hole."""
    pieces = [r]
    for hu0, hu1, hy0, hy1 in holes:
        nxt = []
        for u0, u1, y0, y1 in pieces:
            if hu0 >= u1 or hu1 <= u0 or hy0 >= y1 or hy1 <= y0:
                nxt.append((u0, u1, y0, y1))
                continue
            if y0 < hy0:
                nxt.append((u0, u1, y0, hy0))
            if hy1 < y1:
                nxt.append((u0, u1, hy1, y1))
            a, b = max(y0, hy0), min(y1, hy1)
            if u0 < hu0:
                nxt.append((u0, hu0, a, b))
            if hu1 < u1:
                nxt.append((hu1, u1, a, b))
        pieces = nxt
    return [p for p in pieces if p[1] - p[0] > 1e-3 and p[3] - p[2] > 1e-3]


def slab(mesh, f, piece, course, block, tone):
    """Course with a recessed bed, an eased upper edge and a continuous grain."""
    a, b, y0, y1 = piece
    start, top = block
    # Granite.png is a strip of five stones, each 96 x 182 px. The
    # 96-pixel axis runs up a course. Stay inside the printed kerb joints.
    v0 = (round((start-U_START)/SLAB) + 2*course) % 5 * .2

    def corner(u, y, d, side=False):
        across = (y - (top-COURSE)) / COURSE
        along = (u-start)/SLAB
        bevel = (SOCLE-d) / (SLAB if side else COURSE)
        return (.048+.904*(across if side else across-bevel),
                v0+.008+.184*(along+bevel if side else along))

    def plate(coords, facing, color, side=False):
        mesh.polygon([f.at(*p) for p in coords], color,
                     [corner(*p, side) for p in coords], facing=facing)
    n = (f.n[0], 0, f.n[1])
    bevel = .006 if abs(y1-top) < .006 and y1-y0 > .018 else 0.
    plate([(a, y0, SOCLE), (b, y0, SOCLE), (b, y1-bevel, SOCLE), (a, y1-bevel, SOCLE)], n, tone)
    if bevel:
        plate([(a, y1-bevel, SOCLE), (b, y1-bevel, SOCLE), (b, y1, SOCLE-bevel), (a, y1, SOCLE-bevel)],
              n, tint(tone, 1.045))
    # The backing fills each recessed joint. At the end of the row
    # turn the exposed side all the way back to the existing shell.
    for u, sign in ((a, -1), (b, 1)):
        end = abs(u-U_START) < 1e-4 or abs(u-f.length+U_END_PAD) < 1e-4
        d = .0 if end else JOINT_BACK
        points = [(u, y0, d), (u, y0, SOCLE), (u, y1-bevel, SOCLE)]
        if bevel:
            points.append((u, y1, SOCLE-bevel))
        points.append((u, y1, d))
        plate(points, (sign*f.t[0], 0, sign*f.t[1]), tint(tone, .84), True)
    for y, edge, sign in ((y0, SOCLE, -1), (y1, SOCLE-bevel, 1)):
        # The plaster above closes the upper course.
        if sign > 0 and course == 0 and abs(y-top) < 1e-4:
            continue
        plate([(a, y, JOINT_BACK), (b, y, JOINT_BACK), (b, y, edge), (a, y, edge)],
              (0, sign, 0), tint(tone, .79 if sign < 0 else .98))


def socle(stone, mortar, ground, f, top, holes):
    u0, u1 = U_START, f.length - U_END_PAD
    us, ys = ground_line(ground, f, u0, u1, d=SOCLE)
    low = float(ys.min()) - BURY
    cuts = list(holes)
    cuts += [(a-SILL_OVER, b+SILL_OVER, y-SILL_T, y) for a, b, y, _ in holes]
    domovy.holed(mortar, f, u0, u1, low, top, JOINT_BACK, MORTAR, cuts)
    slabs = []
    k, y1 = 0, top
    while y1 > low:
        y0 = max(low, y1 - COURSE)
        shift = (SLAB/2) * (k % 2)
        u = u0 - shift
        while u < u1:
            a, b = max(u0, u), min(u1, u + SLAB)
            m = (us >= a - .1) & (us <= b + .1)
            floor = float(ys[m].min()) - BURY
            if y1 > floor and b - a > .05:
                yb = max(y0 if y0 > low else floor, floor)
                yt = y1 - JOINT/2 if k else y1
                ya = yb + JOINT/2 if y0 > floor else yb
                tone = tint(STONE, .98 + .035*np.sin(u*31.71+k))
                whole = (a + JOINT/2 if a > u0 else a, b - JOINT/2 if b < u1 else b, ya, yt)
                for piece in subtract(whole, cuts):
                    slab(stone, f, piece, k, (u, y1), tone)
                    slabs.append(piece)
            u += SLAB
        y1 = y0
        k += 1
    return slabs, low


def sill(mesh, f, left, right, sill_y):
    """A dressed sill with a sloped top and a short bevel beneath the nose."""
    y, base = sill_y, sill_y-SILL_T
    section = [(base, .02), (base, SILL_D-.008), (base+.008, SILL_D),
               (y-.009, SILL_D), (y, FRAME_D[0]), (y, .02)]
    for i, ((h, d), (k, e)) in enumerate(zip(section, section[1:])):
        color = ('969595', 'b4b4ac', 'deddd5', 'e3e4df', 'd9d6d4')[i]
        # On the two long faces, use the actual nose height or projection.
        a = .42 + (h-base)*1.8
        b = a + np.hypot(h-k, d-e)*1.8
        mesh.polygon([f.at(left, h, d), f.at(right, h, d), f.at(right, k, e), f.at(left, k, e)],
                     color, [(a, .21), (a, .39), (b, .39), (b, .21)],
                     facing=(f.n[0]*(k-h), d-e, f.n[1]*(k-h)))
    for u, sign in ((left, -1), (right, 1)):
        # Start at the nose so the fan is well conditioned on both sides.
        profile = section[2:] + section[:2]
        mesh.polygon([f.at(u, h, d) for h, d in profile], 'babbb8',
                     [(.42+(h-base)*1.8, .32+d/6) for h, d in profile],
                     facing=(f.t[0]*sign, 0, f.t[1]*sign))


def window(stone, metal, panes, f, w):
    u0, u1, base, head = w
    left, right = u0+FRAME, u1-FRAME
    y0, y1 = base+FRAME, head-FRAME
    mid = (u0+u1)/2
    # The existing shell carries a horizontal plinth projecting 12 mm
    # at y=6.382–6.490. Glazing needs positive depth even across that band.
    # Use the upper reflection painting, above the corner's gold graphic.
    offset = .594 + (mid-47.)*.018
    for a, b in ((left, mid-.017), (mid+.017, right)):
        u, v = offset+(a-left)/15., .605
        rect(panes, f, a, b, y0, y1, GLASS_D, '9da7a8',
             [(u, v), (u, v+.062), (u+.038, v+.062), (u+.038, v)])
    for p in ((u0, u1, base, y0), (u0, u1, y1, head),
              (u0, left, y0, y1), (right, u1, y0, y1), (mid-.017, mid+.017, y0, y1)):
        box(metal, f, *p, *FRAME_D, '81908d')
    # The two leaves share a small lever catch behind the security grille.
    cy = (head+base)/2
    box(metal, f, mid-.014, mid+.014, cy-.035, cy+.035, FRAME_D[1], .046, 'b6b8b1')
    box(metal, f, mid-.006, mid+.054, cy+.003, cy+.013, .046, .051, '958669')
    # Three splayed reveals. Vertical jambs meet a single pitching sill.
    d = FRAME_D[1]
    outer = [(u0, base), (u0, head), (u1, head), (u1, base)]
    inner = [(u0+.016, base), (u0+.016, head-.018), (u1-.016, head-.018), (u1-.016, base)]
    for i, shade in enumerate(('adb1af', '787e7f', 'adb1af')):
        j = i+1
        stone.polygon([f.at(*outer[i], SOCLE), f.at(*outer[j], SOCLE),
                       f.at(*inner[j], d), f.at(*inner[i], d)], shade,
                      [(.21, .44), (.21, .56), (.25, .56), (.25, .44)],
                      facing=(f.n[0], 0, f.n[1]))
    sill(stone, f, u0-SILL_OVER, u1+SILL_OVER, base)
    # Six small round steel rods cross two flat rails. The rails physically
    # reach the jamb stones, and the round rods enter the sloping sill.
    n = max(2, round((right-left)/BAR_PITCH))
    phi = np.arange(7)*np.pi/3
    for u in np.linspace(left, right, n+1)[1:-1]:
        ring = list(zip(u+BAR_R*np.sin(phi), BAR_D+BAR_R*np.cos(phi)))
        for (a, d), (b, e) in zip(ring, ring[1:]):
            radial = ((a+b)/2-u)*f.t + ((d+e)/2-BAR_D)*f.n
            metal.polygon([f.at(a, base-.008, d), f.at(b, base-.008, e), f.at(b, head, e), f.at(a, head, d)],
                          STEEL, facing=(radial[0], 0, radial[1]))
    for y in (base+.094, head-.094):
        box(metal, f, u0-.046, u1+.046, y-.014, y+.014, .061, .078, STEEL, top='606564')
        for u in (u0-.023, u1+.023):
            box(metal, f, u-.007, u+.007, y-.007, y+.007, .078, .083, '83817a')


def lawn_edges(ground, f):
    """Shared edges of the west lawn and pavement in the installed PG01.

    A second sliver of grass lies near the kerb. Select the polygon on
    the doorstep, then follow its exact edge around the parcel cabinets.
    """
    from tactile import ground as obstacles
    limits = sh.Polygon([f.xz(a, d) for a, d in (
        (U_START+.1, 1), (f.length-U_END_PAD-.1, 1),
        (f.length-U_END_PAD-.1, EDGE_REACH), (U_START+.1, EDGE_REACH))])
    rows = ground.tree.query(limits, predicate='intersects')
    grass, walk = [sh.union_all(ground.shapes[rows[ground.kinds[rows] == kind]]) for kind in (3, 2)]
    centre = sh.Point(f.xz(f.length/2, 5))
    lawn, = [p for p in sh.get_parts(grass) if p.contains(centre)]
    edges = sh.line_merge(lawn.boundary.intersection(walk.boundary).intersection(limits))
    # Keep clear of the three bench footprints and the outermost locker.
    # Use their actual baked rectangles, including each placement margin.
    _, boxes = obstacles({'Radlická': limits})
    keep = boxes[sh.dwithin(boxes, edges, EDGE_W)]
    trim = edges.difference(sh.union_all(sh.buffer(keep, EDGE_W*.75, join_style='mitre')))
    out = []
    for line in sh.get_parts(trim):
        if line.length < EDGE_W:
            continue
        points = sh.get_coordinates(line)
        u, _ = f.local(*points[[0, -1]].T)
        out.append(line if u[0] < u[-1] else sh.reverse(line))
    return sorted(out, key=lambda line: f.local(*np.array(line.coords[0]))[0])


def edging(mesh, ground, line):
    """Mitred granite edging with a shallow bevel at the paving and turf."""
    p = sh.get_coordinates(sh.segmentize(line, 1.0))
    delta = np.diff(p, axis=0)
    length = np.linalg.norm(delta, axis=1)
    normal = np.column_stack((-delta[:, 1], delta[:, 0])) / length[:, None]
    a, b = normal[:-1], normal[1:]
    mitre = np.vstack((normal[0], (a+b)/(1 + np.sum(a*b, axis=1))[:, None], normal[-1]))
    # Use a continuous coordinate along the strip. Granite.png includes
    # five printed bed joints in V. In U the entire tile is a kerb width.
    v = np.r_[0., np.cumsum(length)]/5.05
    u = np.array([.037, .135, .865, .963])
    xz = p[:, None, :] + mitre[:, None, :] * ((u-.5)*EDGE_W/(u[-1]-u[0]))[:, None]
    y, kind = ground.height(*xz.reshape(-1, 2).T)
    if not np.isin(kind, (2, 3)).all():
        raise ValueError('Lawn edging leaves the grass and footway')
    y = y.reshape(len(p), 4) + np.array([.006, .010, .010, .006])
    points = np.stack((xz[:, :, 0], y, xz[:, :, 1]), axis=-1)
    for i in range(len(p)-1):
        for k, color in enumerate((tint(EDGING, .94), EDGING, tint(EDGING, .94))):
            for a, b in (((i, i+1, i+1), (k, k, k+1)), ((i, i+1, i), (k, k+1, k+1))):
                mesh.polygon(points[a, b], color, list(zip(u[list(b)], v[list(a)])), facing=(0, 1, 0))


def weathering(stone, ground, top):
    """A slight splash stain along the toe, with shade under the plaster lip."""
    x, y, z = np.array(stone.points).T
    floor, _ = ground.height(x, z)
    toe = np.clip(1 - (y-floor)/.24, 0, 1)
    head = np.clip(1 - (top-y)/.14, 0, 1)
    for i, shade in enumerate(1 - .12*toe - .09*head):
        stone.colors[i] = (*tint(stone.colors[i][:3], shade), 255)


def build(ground=None):
    ground = ground or domovy.Ground()
    f = face()
    top = render_underside(f)
    holes = windows(ground, f, top)
    stone = Mesh('RadlickaEdge · socle and sills', 'Smichov/Granite', .18)
    mortar = Mesh('RadlickaEdge · joints', '', .05)
    metal = Mesh('RadlickaEdge · semi-basement windows', '', .32, .35)
    panes = Mesh('RadlickaEdge · recessed glass', 'Architecture/AndelGlass', .79, .16)
    edge = Mesh('RadlickaEdge · lawn edging', 'Smichov/Granite', .16)
    slabs, low = socle(stone, mortar, ground, f, top, holes)
    for w in holes:
        window(stone, metal, panes, f, w)
    weathering(stone, ground, top)
    strips = lawn_edges(ground, f)
    for strip in strips:
        edging(edge, ground, strip)
    batches = [m.export() for m in (stone, mortar, metal, panes, edge)]
    info = dict(face=FACE, u=[U_START, round(f.length - U_END_PAD, 3)], render_underside=round(top, 3),
                socle_bottom=round(low, 3), windows=holes, slabs=len(slabs),
                edging_runs=[dict(length=round(line.length, 3),
                                  u=f.local(*np.array(line.coords)[[0,-1]].T)[0].round(3).tolist())
                             for line in strips],
                triangles={b['name']: int(len(b['indices'])) for b in batches})
    return batches, info


def dump(obj):
    return json.dumps(obj, indent=1, ensure_ascii=False) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--report', action='store_true')
    args = parser.parse_args()
    batches, info = build()
    if args.report:
        print(dump(info), end='')
        return
    if args.check:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PACK.name
            write_pack(path, batches)
            if not PACK.is_file() or PACK.read_bytes() != path.read_bytes():
                raise SystemExit('Rebuild RadlickaEdge.bytes')
        print('RadlickaEdge pack current')
        return
    write_pack(PACK, batches)


if __name__ == '__main__':
    main()
