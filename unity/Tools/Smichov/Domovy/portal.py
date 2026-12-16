"""Stone-clad main entrance portal for Ženské domovy (tasks 77–79).

A drop-in replacement for `Layer.main_door` in domovy.py. It keeps the
present closed double door, its position, its sett threshold and the walking
line from the north courtyard path. It removes the projecting canopy and
dresses the doorway as a light stone-clad portal carrying the mapped name in
dark raised capitals. Where the shell already has a window column directly
above the doorway, it extends that column into a taller glazed stair bay in
dark blue frames.

    from portal import portal
    portal(builder, face, u, ground)   # builder: domovy.Layer

Evidence: finding F12 in DomovyStudy (PR #127), from Commons photographs R3
and R4 by ŠJů, CC BY-SA 4.0. They show the name in dark capitals on a light
stone-clad portal, no projecting canopy, and tall glazed stair bays in dark
blue frames beside it. Nothing here is copied from those photographs. All
dimensions, colours, the joint pattern, the single-line layout of the name and
the metal details are estimates. The letter outlines are the original
CAPITALS already used by domovy.py. No font, image or logo is used.

Depths are metres in front of the backing wall (face.n). Heights are metres
above the paving at the mapped entrance node.
"""
from collections import defaultdict
import math

import numpy as np
import shapely as sh

import domovy as D
from buildings import tile_uv, tint

# ---------------------------------------------------------------- estimates

# Present door opening and transom, unchanged from Layer.main_door.
DOOR_HALF = .98
DOOR_TOP = 2.86
# Portal. HALF and TOP shrink automatically to clear the shell's own windows.
HALF = 1.5            # stone half width (approximate, by eye from R3/R4)
TOP = 4.3             # stone top above the paving (approximate)
LINTEL = 3.30         # top of the plain lintel course; the name sits above it
MARGIN = .14          # clear stone either side of the name
JOINT_W = .006        # open joint between slabs
BACK = .101           # = domovy.INFILL, the plaster face
DOOR_D = .07          # door glass, set back to give the stone a 8.5 cm reveal
FRONT = .155          # stone face, inside domovy.HUG
INK_D = .014          # raised capitals stand this far proud of the stone
# Capitals: tracking and word space in glyph units (one unit = cap height / 10).
TRACK, SPACE = 3.0, 6.0
MAX_UNIT = .026       # the canopy lettering's unit, used if there is room
# Stair glass. A window column qualifies when its centre is this close to the
# door axis and it has at least three panes stacked above the portal.
STAIR_REACH = 2.0
STAIR_D = .118        # spandrel glass, in front of the plaster
FRAME_D = .14         # front of the dark blue frames

STONE = 'e9e5dc'      # light limestone-like cladding (colour approximate)
JOINT = '9c968a'
INK = '24282b'        # dark capitals (F12)
INK_SIDE = '3b3f41'
DOOR_FRAME = '2a3033'  # anthracite door frame (inferred, not observed)
STEEL = '9ea4a6'      # brushed stainless pulls, kick plates, call panel
BLUE = '22385a'       # stair bay frames (F12: dark blue)
STAIR_TINT = 'c4d0dc'


def _part(mesh, face, a, b, y0, y1, d0, d1, color, *, closed=False):
    """Box standing on the wall plane; `closed` adds the back face."""
    D.box(mesh, face, a, b, y0, y1, d0, d1, color)
    if closed:
        mesh.polygon([face.at(a, y0, d0), face.at(b, y0, d0), face.at(b, y1, d0), face.at(a, y1, d0)],
                     tint(color, .75), facing=(-face.n[0], 0, -face.n[1]))


def _glass_uv():
    """Clear centre of the glazed door tile, as Layer.main_door uses it."""
    (l, low), (_, high), (r, _), _ = tile_uv('door', D.DOOR_TILE)
    l, r = l+.09*(r-l), r-.14*(r-l)
    low, high = low+.11*(high-low), high-.17*(high-low)
    return [(l, low), (l, high), (r, high), (r, low)]


def panes(builder, face):
    """Window panes already on this face: (u0, u1, y0, y1) at domovy.PANE."""
    p = np.asarray(builder.glazing.points, float)
    if not len(p):
        return []
    p = p[:len(p)//4*4]
    u, d = face.local(p[:, 0], p[:, 2])
    q = np.stack([u, p[:, 1], d], 1).reshape(-1, 4, 3)
    lo, hi = q.min(1), q.max(1)
    on = ((abs(lo[:, 2]-D.PANE) < .003) & (abs(hi[:, 2]-D.PANE) < .003)
          & (lo[:, 0] > -.01) & (hi[:, 0] < face.length+.01))
    return [tuple(round(float(v), 4) for v in (a[0], b[0], a[1], b[1])) for a, b in zip(lo[on], hi[on])]


def limits(builder, face, u, ground):
    """Portal half width and top that keep clear of the shell's windows and sills."""
    half, top = HALF, TOP
    for a, b, y0, y1 in panes(builder, face):
        if y0 < ground+TOP+.1:          # ground-floor windows beside the portal
            if b < u:
                half = min(half, u-b-.13)
            elif a > u:
                half = min(half, a-u-.13)
        elif a < u+half and b > u-half:  # first window above the portal
            top = min(top, y0-ground-.4)
    return half, top


def layout(name, width):
    """Proportional single-line layout. Returns unit and [(letter, ink, x0)]."""
    items, x = [], 0.
    for letter in name:
        if letter == ' ':
            x += SPACE - TRACK
            continue
        ink = sh.MultiLineString(D.CAPITALS[letter]).buffer(
            .64, join_style='mitre', cap_style='flat', mitre_limit=1.6)
        x0, _, x1, _ = ink.bounds
        items.append((letter, ink, x - x0))
        x += x1 - x0 + TRACK
    total = x - TRACK
    unit = min(MAX_UNIT, width/total)
    return unit, items, total


def lettering(builder, face, u, ground, half, top):
    name = D.feature('complex')[0]['tags']['name'].upper()
    unit, items, total = layout(name, 2*(half-MARGIN))
    # Centre the capitals (not the accents) in the band above the lintel.
    base = ground + (LINTEL+top)/2 - 5*unit
    left = u - total*unit/2
    mesh = builder.metal
    out = []
    for letter, ink, shift in items:
        def point(pair, depth):
            return face.at(left + (pair[0]+shift)*unit, base + pair[1]*unit, depth)
        for piece in sh.get_parts(sh.orient_polygons(ink)):
            for tri in sh.get_parts(sh.constrained_delaunay_triangles(piece)):
                mesh.polygon([point(p, FRONT+INK_D) for p in list(tri.exterior.coords)[:3]],
                             INK, facing=(face.n[0], 0, face.n[1]))
            for ring in [piece.exterior, *piece.interiors]:
                for a, b in zip(ring.coords, list(ring.coords)[1:]):
                    mesh.polygon([point(a, FRONT), point(a, FRONT+INK_D),
                                  point(b, FRONT+INK_D), point(b, FRONT)], INK_SIDE)
        x0, y0, x1, y1 = ink.bounds
        out.append(dict(letter=letter, u0=left+(x0+shift)*unit-u, u1=left+(x1+shift)*unit-u,
                        y0=base+y0*unit-ground, y1=base+y1*unit-ground))
    return unit, out


def clad(mesh, face, a, b, y0, y1, courses, *, cap=False):
    """One block of cladding: outer ends and soffit, fronts split by open joints.

    Joints are gaps between the front faces that show the darker joint plate
    behind them, so no hidden faces are stacked between the courses.
    """
    flat = [(0, 0), (0, 1), (1, 1), (1, 0)]
    t = (face.t[0], 0, face.t[1])
    for u, sign in ((a, -1), (b, 1)):
        mesh.polygon([face.at(u, y0, DOOR_D), face.at(u, y1, DOOR_D), face.at(u, y1, FRONT),
                      face.at(u, y0, FRONT)], tint(STONE, .86), flat, facing=tuple(sign*v for v in t))
    mesh.polygon([face.at(a, y0, DOOR_D), face.at(b, y0, DOOR_D), face.at(b, y0, FRONT),
                  face.at(a, y0, FRONT)], tint(STONE, .78), flat, facing=(0, -1, 0))
    if cap:
        mesh.polygon([face.at(a, y1, DOOR_D), face.at(b, y1, DOOR_D), face.at(b, y1, FRONT),
                      face.at(a, y1, FRONT)], tint(STONE, 1.04), flat, facing=(0, 1, 0))
    j = JOINT_W/2
    for c0, c1 in courses:
        D.rect(mesh, face, max(a, c0[0]+j if c0[0] > a else a), min(b, c0[1]-j if c0[1] < b else b),
               c1[0]+(j if c1[0] > y0 else 0), c1[1]-(j if c1[1] < y1 else 0), FRONT, STONE)


def stone(builder, face, u, ground, half, top, foot):
    """Light stone cladding around the door opening, over a darker joint plate."""
    mesh = builder.lime(face)
    D.holed(mesh, face, u-half, u+half, ground+foot, ground+top, .125, JOINT,
            [(u-DOOR_HALF, u+DOOR_HALF, ground+foot-1, ground+DOOR_TOP)])
    g = ground
    pier = [foot, .70, 1.42, 2.14, DOOR_TOP]             # four courses per jamb
    for sign in (-1, 1):
        a, b = sorted((u+sign*DOOR_HALF, u+sign*half))
        clad(mesh, face, a, b, g+foot, g+DOOR_TOP,
             [((a, b), (g+y0, g+y1)) for y0, y1 in zip(pier, pier[1:])])
    # Lintel course and name band, three slabs each, breaking joint with the jambs.
    cuts = [u-half, u-half/3, u+half/3, u+half]
    courses = [((c0, c1), (g+y0, g+y1)) for y0, y1 in ((DOOR_TOP, LINTEL), (LINTEL, top))
               for c0, c1 in zip(cuts, cuts[1:])]
    clad(mesh, face, u-half, u+half, g+DOOR_TOP, g+top, courses, cap=True)
    # A thin metal coping keeps the top of the cladding dry.
    _part(builder.metal, face, u-half-.01, u+half+.01, g+top, g+top+.025, BACK, FRONT+.012, STEEL)


def door(builder, face, u, ground):
    """The present closed twin door, set back in the stone reveal."""
    rect = D.rect
    rect(builder.glazing, face, u-DOOR_HALF, u+DOOR_HALF, ground-.03, ground+DOOR_TOP, DOOR_D,
         'ffffff', _glass_uv())
    metal = builder.metal
    f0, f1 = DOOR_D, DOOR_D+.03

    def fit(a, b, y0, y1, d0, d1, color, **kw):
        _part(metal, face, u+a, u+b, ground+y0, ground+y1, d0, d1, color, **kw)

    for a, b in ((-.98, -.90), (-.044, .044), (.90, .98)):
        fit(a, b, -.025, DOOR_TOP, f0, f1, DOOR_FRAME)
    for side in (-1, 1):
        x = side*.472
        for y0, y1 in ((-.025, .19), (2.23, 2.32), (2.79, DOOR_TOP)):
            fit(x-.428, x+.428, y0, y1, f0, f1, DOOR_FRAME)
        fit(x-.018, x+.018, 2.32, 2.79, f0, f1-.005, DOOR_FRAME)
        fit(x-.397, x+.397, .036, .153, f1, f1+.004, STEEL)            # kick plate
        # Pull bar on each meeting stile, on two stand-offs.
        x = side*.135
        for y in (.91, 1.38):
            fit(x-.012, x+.012, y-.012, y+.012, f1, .13, STEEL)
        fit(x-.016, x+.016, .85, 1.44, .13, .159, STEEL, closed=True)
    # Call panel and button on the right-hand stone jamb.
    fit(1.065, 1.255, .97, 1.38, FRONT, FRONT+.003, STEEL)
    for y in (1.28, 1.303, 1.326):
        fit(1.10, 1.22, y, y+.009, FRONT+.003, FRONT+.0045, '141c1e')
    fit(1.127, 1.193, 1.025, 1.091, FRONT+.003, D.HUG, '2b2f31')


def stair_glass(builder, face, u, ground, top):
    """Tall glazed stair bays: glass through the spandrels of qualifying columns."""
    columns = defaultdict(list)
    for a, b, y0, y1 in panes(builder, face):
        if y0 > ground+top:
            columns[(a, b)].append((y0, y1))
    out = []
    uv = _glass_uv()
    for (a, b), rows in sorted(columns.items()):
        if abs((a+b)/2-u) > STAIR_REACH or len(rows) < 3:
            continue
        rows.sort()
        bottom = ground + top + .025
        gaps = [(bottom, rows[0][0])] + [(h, l) for (_, h), (l, _) in zip(rows, rows[1:])]
        for y0, y1 in gaps:
            if y1 - y0 > .05:
                D.rect(builder.glazing, face, a, b, y0, y1, STAIR_D, STAIR_TINT, uv)
        head = rows[-1][1]
        for s0, s1 in ((a-.07, a), (b, b+.07)):
            _part(builder.metal, face, s0, s1, bottom, head+.05, BACK, FRAME_D, BLUE)
        for y0, y1 in [(bottom, bottom+.05)] + [(h, h+.05) for _, h in rows]:
            _part(builder.metal, face, a, b, y0, y1, BACK, FRAME_D, BLUE)
        out.append(dict(u0=round(a-u, 3), u1=round(b-u, 3), bottom=round(bottom-ground, 3),
                        top=round(head+.05-ground, 3), panes=len(rows)))
    return out


def portal(builder, face, u, ground):
    """Dress the mapped main entrance. Call in place of builder.main_door(face, u, ground).

    builder: a domovy.Layer after its windows are laid (uses lime(), glazing,
    metal, mat(), ground, report). Returns a summary, also stored in
    builder.report['portal'], including the vertex spans that it added.
    """
    meshes = {'lime': builder.lime(face), 'glazing': builder.glazing, 'metal': builder.metal}
    start = {k: len(m.points) for k, m in meshes.items()}
    half, top = limits(builder, face, u, ground)
    if half < DOOR_HALF + .3 or top < LINTEL + .5:
        raise ValueError(f'No room for the portal: half {half:.2f}, top {top:.2f}')
    # Footing: start below the lowest paving along the front of the stone.
    samples = np.linspace(u-half, u+half, 9)
    xz = np.array([face.xz(s, d) for s in samples for d in (.2, .35)])
    y, _ = builder.ground.height(xz[:, 0], xz[:, 1])
    foot = min(-.05, float(y.min()) - ground - .05)

    stone(builder, face, u, ground, half, top, foot)
    door(builder, face, u, ground)
    unit, letters = lettering(builder, face, u, ground, half, top)
    stairs = stair_glass(builder, face, u, ground, top)
    builder.mat(face, u-1.6, u+1.6, 2.3)  # the present threshold, unchanged

    builder.report['main entrance'] = dict(face=face.index, u=round(u, 2), ground=round(ground, 3))
    summary = dict(half=round(half, 3), top=round(top, 3), foot=round(foot, 3),
                   cap_height=round(10*unit, 3), letters=letters, stairs=stairs,
                   spans={k: (start[k], len(m.points)) for k, m in meshes.items()})
    builder.report['portal'] = dict(cap_height=summary['cap_height'], half=summary['half'],
                                    top=summary['top'], stair_bays=len(stairs))
    return summary
