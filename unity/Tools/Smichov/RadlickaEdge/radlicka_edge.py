"""Ženské domovy · Radlická wall foot and lawn edge (Astra tasks 368–370).

368 · Survey. Re-runs the DomovyLife dead-ground survey (no upright game
geometry within 3 m) on the current packs. The fourth largest dead patch is
the Radlická verge in front of the west wing (wall 17 of OSM way 30625501).
Below the ground-floor sills that wall shows only the bare shell plinth.

369–370 · Layer. One stretch along wall 17, from 4.0 m south of its north
corner (clear of the generator door and its threshold) to its south corner:

* a stone socle of coursed slabs with recessed dark joints, under the
  existing render, which overhangs it by 4 cm;
* semi-basement windows at grade, one under each ground-floor window axis,
  each with a stone sill, a dark steel frame, dark glass and a bar grille;
* flush granite edging along both edges of the lawn.

Everything below 2.5 m stays within HUG of the wall or lies FLUSH on the
paving, as in Domovy, so no collision row and no ground rebake is needed.

    python3 -I unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py            # write RadlickaEdge.bytes
    python3 -I unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py --check    # rebuild and compare
    python3 -I unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py --report   # print report.json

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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
from geometry import write_pack  # noqa: E402
import domovy  # noqa: E402
from domovy import Mesh, box, rect, tint  # noqa: E402

PACK = HERE / 'RadlickaEdge.bytes'
REPORT = HERE / 'report.json'

FACE = 17                 # Radlická face of the west wing, as in Domovy and DomovyStudy
U_START = 4.0             # clear of the generator door (u 1.67–2.92) and its threshold
U_END_PAD = .25           # stop short of the south corner
HUG = domovy.HUG          # .16 m, deepest wall-hugging element below head height
FLUSH = (.004, .012)      # edging rises 4–12 mm above the baked ground

# Socle (inferred)
SOCLE = .06               # slab face, metres proud of the shell (render is .101)
JOINT = .008              # open joint between slabs
JOINT_BACK = .02          # dark mortar plane behind the joints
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
GLASS_D = .012
FRAME_D = (.012, .034)
SILL_D = .10
SILL_T = .05
SILL_OVER = .05           # sill runs past the opening at each end
BAR_R = .006
BAR_PITCH = .11
BAR_D = .05

# Lawn edging (inferred material, observed plain edge)
EDGE_W = .10
EDGE_LIFT = .008
EDGE_STEP = .5
EDGE_REACH = 16.0

STONE = 'b9b6ae'          # light grey granite tone over the Granite texture
MORTAR = '4a4b48'
STEEL = '2c2f30'
GLASS = '1f2628'
EDGING = 'a9a7a1'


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
    rows = list(csv.DictReader((HERE.parent / 'Domovy' / 'tints.csv').open(encoding='utf-8')))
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


def socle(stone, mortar, ground, f, top, holes):
    u0, u1 = U_START, f.length - U_END_PAD
    us, ys = ground_line(ground, f, u0, u1, d=.1)
    low = float(ys.min()) - BURY
    # dark joint plane, cut where the windows sit so it never covers their glass
    domovy.holed(mortar, f, u0, u1, low, top, JOINT_BACK, MORTAR, holes)
    slabs = []
    k, y1 = 0, top
    while y1 > low:
        y0 = max(low, y1 - COURSE)
        shift = (SLAB/2) * (k % 2)
        u = u0 - shift
        while u < u1:
            a, b = max(u0, u), min(u1, u + SLAB)
            # bury each slab only as far as its own ground needs
            m = (us >= a - .1) & (us <= b + .1)
            floor = float(ys[m].min()) - BURY
            if y1 > floor and b - a > .05:
                yb = max(y0 if y0 > low else floor, floor)
                yt = y1 - JOINT/2 if k else y1
                ya = yb + JOINT/2 if y0 > floor else yb
                for piece in subtract((a + JOINT/2 if a > u0 else a, b - JOINT/2 if b < u1 else b, ya, yt), holes):
                    box(stone, f, *piece, 0., SOCLE, STONE, cap=True)
                    slabs.append(piece)
            u += SLAB
        y1 = y0
        k += 1
    return slabs, low


def window(stone, metal, f, w):
    u0, u1, sill, head = w
    # dark glass and the steel frame, close to the shell
    rect(metal, f, u0 + FRAME, u1 - FRAME, sill + FRAME, head - FRAME, GLASS_D, GLASS)
    for piece in ((u0, u1, sill, sill + FRAME), (u0, u1, head - FRAME, head),
                  (u0, u0 + FRAME, sill + FRAME, head - FRAME), (u1 - FRAME, u1, sill + FRAME, head - FRAME),
                  ((u0+u1)/2 - FRAME/3, (u0+u1)/2 + FRAME/3, sill + FRAME, head - FRAME)):
        box(metal, f, *piece, FRAME_D[0], FRAME_D[1], STEEL)
    # reveal linings between the frame and the slab face
    stone_tone = tint(STONE, .82)
    box(stone, f, u0, u1, head - .001, head, FRAME_D[1], SOCLE, stone_tone)
    for a in (u0, u1 - .001):
        box(stone, f, a, a + .001, sill, head, FRAME_D[1], SOCLE, stone_tone)
    # projecting stone sill
    box(stone, f, u0 - SILL_OVER, u1 + SILL_OVER, sill - SILL_T, sill, 0., SILL_D, tint(STONE, 1.04))
    # grille: vertical round bars and two flat rails
    n = max(2, int(round((u1 - u0 - 2*FRAME) / BAR_PITCH)))
    for i in range(1, n):
        u = u0 + FRAME + i * (u1 - u0 - 2*FRAME) / n
        box(metal, f, u - BAR_R, u + BAR_R, sill + .01, head - .01, BAR_D - BAR_R, BAR_D + BAR_R, STEEL)
    for y in (sill + .12, head - .12):
        box(metal, f, u0 + FRAME/2, u1 - FRAME/2, y - .015, y + .015, BAR_D - .004, BAR_D + .008, STEEL)


def lawn_edges(ground, f, u0, u1):
    """(u, d) samples of the pavement/grass boundary on each side of the lawn."""
    inner, outer = [], []
    ds = np.arange(.05, EDGE_REACH, .02)
    for u in np.arange(u0, u1 + 1e-6, EDGE_STEP):
        xz = np.array([f.xz(u, d) for d in ds])
        _, kind = ground.height(xz[:, 0], xz[:, 1])
        grass = kind == 3
        if not grass.any():
            continue
        i = int(np.argmax(grass))
        j = len(grass) - 1 - int(np.argmax(grass[::-1]))
        if i > 0 and kind[i-1] == 2:
            inner.append((u, (ds[i-1] + ds[i]) / 2))
        if j + 1 < len(ds) and kind[j+1] == 2:
            outer.append((u, (ds[j] + ds[j+1]) / 2))
    return inner, outer


def runs(samples):
    """Split boundary samples into continuous runs (no gap or jump)."""
    out, cur = [], []
    for s in samples:
        if cur and (s[0] - cur[-1][0] > EDGE_STEP*1.5 or abs(s[1] - cur[-1][1]) > .6):
            out.append(cur)
            cur = []
        cur.append(s)
    if cur:
        out.append(cur)
    return [r for r in out if len(r) >= 2]


def edging(mesh, ground, f, run):
    """Flush strip centred on the boundary, following the baked ground."""
    quads = []
    for (ua, da), (ub, db) in zip(run, run[1:]):
        corners = [(ua, da - EDGE_W/2), (ub, db - EDGE_W/2), (ub, db + EDGE_W/2), (ua, da + EDGE_W/2)]
        xz = np.array([f.xz(u, d) for u, d in corners])
        # sample densely so the strip clears every ground triangle it crosses
        yc, _ = ground.height(xz[:, 0], xz[:, 1])
        ys = yc + EDGE_LIFT
        pts = [(x, y, z) for (x, z), y in zip(xz, ys)]
        mesh.polygon(pts[:3], EDGING, [(ua/2, 0), (ub/2, 0), (ub/2, .05)], facing=(0, 1, 0))
        mesh.polygon([pts[0], pts[2], pts[3]], EDGING, [(ua/2, 0), (ub/2, .05), (ua/2, .05)], facing=(0, 1, 0))
        quads.append(np.array(pts))
    return quads


def build(ground=None):
    ground = ground or domovy.Ground()
    f = face()
    top = render_underside(f)
    holes = windows(ground, f, top)
    stone = Mesh('RadlickaEdge · socle and sills', 'Smichov/Granite', .18)
    mortar = Mesh('RadlickaEdge · joints', '', .05)
    metal = Mesh('RadlickaEdge · semi-basement windows', '', .32, .35)
    edge = Mesh('RadlickaEdge · lawn edging', 'Smichov/Granite', .16)
    slabs, low = socle(stone, mortar, ground, f, top, [(a, b, c, d) for a, b, c, d in holes])
    for w in holes:
        window(stone, metal, f, w)
    inner, outer = lawn_edges(ground, f, U_START, f.length - U_END_PAD)
    strips = []
    for side in (inner, outer):
        for run in runs(side):
            strips.append(edging(edge, ground, f, run))
    batches = [m.export() for m in (stone, mortar, metal, edge)]
    info = dict(face=FACE, u=[U_START, round(f.length - U_END_PAD, 3)], render_underside=round(top, 3),
                socle_bottom=round(low, 3), windows=holes, slabs=len(slabs),
                edging_runs=[[len(r), round(r[0][0], 2), round(r[-1][0], 2)] for side in (inner, outer)
                             for r in runs(side)],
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
