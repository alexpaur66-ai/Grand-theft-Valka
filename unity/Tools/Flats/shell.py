"""Street-facing rooms, plaster returns and local timberwork."""
from math import cos, pi, sin

from layout import HILL, FRONT, Mesh


def moulding(m, across, height, z, color):
    m.box((0, height, z), (across, .074, .063), color, "wood")
    m.box((0, height+.033, z+.028), (across+.025, .017, .025), color, "wood")


def window(room, center, sill, head, width):
    m = room.mesh
    right = center + width/2
    left = center - width/2
    h = head - sill
    mid = (sill + head)/2
    trim = "#ecdec6" if room.flat == HILL else "#f0e9d8"
    plaster = "#e7d5bb"
    # The front of the box sits just beyond the baked street pane. No room
    # surface is in the outdoor camera. The exterior sill remains visible.
    room.panel((left, sill, .28), (0, 0, -.34), (0, h, 0), plaster)
    room.panel((right, sill, -.06), (0, 0, .34), (0, h, 0), plaster)
    room.panel((left, head, -.06), (width, 0, 0), (0, 0, .34), plaster)
    m.box((center, sill-.026, .18), (width+.19, .076, .5), "#c3a783", "wood", radius=.009)
    m.box((center, sill-.098, .29), (width+.09, .09, .074), trim, "wood")
    for x in (left+.036, right-.036):
        m.box((x, mid, .071), (.075, h, .152), trim, "wood")
        m.box((x, mid, .219), (.062, h, .062), trim, "wood")
    # Two opening timber casements with a transom and paired brass latches.
    cut = head-.42
    for y in (sill+.047, head-.045, cut):
        m.box((center, y, .085), (width-.15, .076, .14), trim, "wood")
    for side in (-1, 1):
        m.box((center+side*.024, mid, .069), (.042, h-.09, .16), trim, "wood")
        m.box((center+side*.024, mid, .154), (.035, h-.09, .024), "#dcc6a1", "wood")
        m.box((center+side*.34, sill-.193, .292), (.051, .19, .10), "#d8c6b3", "wood")
        brass = "#af8349"
        for y in (sill+.41, cut-.28):
            x = center+side*.033
            m.rod((x, y, .151), (x, y, .218), .017, brass)
            m.rod((x, y+.014, .218), (x+side*.018, y-.077, .218), .011, brass)
    # A quiet painted radiator. Keep the sill surface clear for the desk.
    m.box((center, sill*.44, .298), (width*.74, sill*.69, .045), "#b0a694", "metal")
    for k in range(18):
        x = center + (k-8.5)*width*.038
        m.box((x, sill*.43, .332), (width*.033, sill*.64, .048), trim, "metal", radius=.007)
    for x in (left+.125, right-.125):
        m.rod((x, 0, .344), (x, sill*.68, .344), .012, "#c8bba9")
        m.rod((x-.069, sill*.66, .344), (x+.069, sill*.66, .344), .016, "#998168")
    room.block("radiator", center, .318, width+.12, .212)


def curtains(room, center, sill, head, width):
    m = room.mesh
    bar = head+.111
    span = width*.5+.305
    m.rod((center-span, bar, .404), (center+span, bar, .404), .018, "#7c6246")
    hill = room.flat == HILL
    for side in (-1, 1):
        x = center + side*(span-.008)
        m.oval((x, bar, .404), (.039, .035, .035), "#bd965d", "metal")
        u = center+side*(span-.085)
        m.rod((u, bar, .24), (u, bar, .404), .018, "#7b6149")
        colors = ("#998369", "#c5a876", "#c8ad82") if hill else ("#568080", "#709494", "#85aaa3")
        # Narrow woven panels, drawn to each side. Every fold is two-sided.
        def pos(i, j):
            t, d = i/24, j/16
            width_here = .41 + .06*d - .119*sin(pi*d)**2
            edge = span-.045+t*(-width_here) + .049*sin(pi*d)
            z = .443 + (.048+.016*d)*cos(t*8*pi+.16*d) + .025*sin(2*pi*d)
            y = bar - .04 - d*(bar-.15) + d*.022*cos(t*4*pi)
            return (center + side*edge, y, z)
        for i in range(24):
            for j in range(16):
                p = (pos(i,j), pos(i+1,j), pos(i+1,j+1), pos(i,j+1))
                for tri in ((p[0],p[1],p[2]), (p[0],p[2],p[3])):
                    color = colors[1 if i % 6 < 3 else 2] if i > 0 else colors[0]
                    m.face(tri, color, "fabric")
                    m.face(tri[::-1], color, "fabric")
        for i in range(5):
            x, _, z = pos(i*6, 0)
            m.box((x, bar-.032, .432), (.025, .091, .070), "#b18d59", "metal")
        x, y, z = pos(11, 8)
        m.box((x, y, .521), (.378, .047, .029), "#b4874d", "fabric", radius=.009)


def door(room, x, z, turn, height, floor):
    # The outer threshold is part of the existing street scene. This is its
    # inner face, or the inside of a first-floor door overlooking the stairs.
    m = Mesh()
    dark = "#663224" if room.flat == HILL else "#38595a"
    base = "#a34f39" if room.flat == HILL else "#466f70"
    m.box((0, height/2, .012), (1.002, height, .062), dark, "wood")
    for side in (-1, 1):
        m.box((side*.541, height/2, .032), (.093, height+.07, .115), "#e8d8ba", "wood")
        for cy, h in ((.42, .61), (1.10, .45), (1.7, .54)):
            m.box((side*.225, cy, .05), (.391, h, .022), base, "wood", radius=.009)
            m.box((side*.225, cy, .062), (.311, h-.094, .013), dark, "wood")
    moulding(m, 1.23, height+.04, .058, "#e2cfaf")
    gold = "#b78a54"
    m.box((.382, 1.003, .088), (.068, .228, .015), gold, "metal")
    m.rod((.382, 1.052, .085), (.382, 1.052, .152), .018, gold)
    m.rod((.233, 1.052, .152), (.382, 1.052, .152), .017, gold)
    m.rod((.382, .951, .093), (.382, .951, .1), .011, "#422d23")
    m.rod((0, 1.53, .05), (0, 1.53, .075), .022, gold)
    m.rod((0, 1.53, .074), (0, 1.53, .08), .013, "#232629")
    # A clustered pair of rocker switches beside the timber casing.
    for side in (-1, 1):
        m.box((.767+side*.026, 1.14, .035), (.048, .088, .023), "#fff0d3", "ceramic", radius=.005)
    m.box((.767, 1.14, .012), (.137, .123, .028), "#997d59", "metal")
    room.piece(m, x, z, turn, floor)
    room.action("exit", x, z)


def divide(room, name, x0, x1, z0, z1, color, height=None):
    """Skirted partition. A partial height return needs a solid top."""
    low = 0.
    high = height or room.flat.height
    room.block(name, (x0+x1)/2, (z0+z1)/2, x1-x0, z1-z0)
    room.panel((x0, low, z1), (x1-x0, 0, 0), (0, high, 0), color)
    room.panel((x1, low, z0), (x0-x1, 0, 0), (0, high, 0), color)
    room.panel((x1, low, z1), (0, 0, z0-z1), (0, high, 0), color)
    room.panel((x0, low, z0), (0, 0, z1-z0), (0, high, 0), color)
    if height:
        room.panel((x0, high, z1), (x1-x0, 0, 0), (0, 0, z0-z1), "#ae8561", "wood")
    room.mesh.box(((x0+x1)*.5, .068, (z0+z1)*.5),
                  (x1-x0+.048, .136, z1-z0+.048), "#704f3c", "wood")


def walls(room):
    f = room.flat
    left, right, back, high = f.left, f.right, f.back, f.height
    hill = f == HILL
    oak = "#a98058" if hill else "#af7950"
    plaster = "#f4e5cf" if hill else "#e2e4d7"
    cream = "#fff6e3"
    m = room.mesh
    w, d = right-left, back-FRONT
    mid, centre = (left+right)*.5, (back+FRONT)*.5
    room.panel((left, high, FRONT), (w, 0, 0), (0, 0, d), cream, pitch=.124)
    room.panel((right, 0, back), (-w, 0, 0), (0, high, 0), plaster)
    room.panel((left, 0, back), (0, 0, -d), (0, high, 0), "#79a19a" if not hill else "#c9bc90")
    room.panel((right, 0, FRONT), (0, 0, d), (0, high, 0), plaster)
    x = left
    for u, sill, head, width in f.windows:
        begin = u - width/2
        room.panel((x, 0, FRONT), (begin-x,0,0), (0,high,0), plaster)
        room.panel((begin, 0, FRONT), (width,0,0), (0,sill,0), plaster)
        room.panel((begin, head, FRONT), (width,0,0), (0,high-head,0), plaster)
        window(room, u, sill, head, width)
        curtains(room, u, sill, head, width)
        x = u + width/2
    room.panel((x, 0, FRONT), (right-x,0,0), (0,high,0), plaster)

    for x in (left, right):
        room.block("wall", x, centre, .032, d+.32)
    for z in (FRONT, back):
        room.block("wall", mid, z, w+.32, .032)
    for h, thickness, depth, tint in ((.074, .148, .04, "#714931"),
                                        (high-.084, .156, .089, "#eddfc9"),
                                        (high-.155, .041, .125, "#c9bcab")):
        for i in (-1, 1):
            m.box((mid+i*(w-depth)*.5, h, centre), (depth, thickness, d), tint, "wood")
            m.box((mid, h, centre+i*(d-depth)*.5), (w-depth*2, thickness, depth), tint, "wood")
    if hill:
        # Keep a stairwell opening in the floor. The small side walls
        # prevent a lateral shortcut through the exposed risers.
        end = 2.12
        for a,b in ((left,-.63), (.63,right)):
            room.panel((a, 0, end), (b-a, 0, 0), (0, 0, FRONT-end), oak, "oak", .061)
        room.panel((left, 0, back), (w, 0, 0), (0, 0, end-back), oak, "oak", .061)
        for x in (-.69, .69):
            divide(room, "banister", x-.06, x+.06, FRONT+.01, end, plaster, .87)
            m.box((x, -.386, (FRONT+end)*.5), (.12, .785, end-FRONT), "#825b3c", "wood")
            m.box((x, .875, (FRONT+end)*.5), (.161, .079, end-FRONT), "#a37549", "wood", radius=.016)
        m.box((0, -.385, FRONT), (1.4, .77, .074), plaster)
        # 0.152 m high risers on the way up from the existing entrance.
        for i in range(5):
            a = FRONT if i == 0 else end-(5-i)*.289
            b = end-(4-i)*.289
            level = (i-5)*.152
            room.steps.append((0., (a+b)/2, 1.26, b-a, level))
            m.box((0, level-.052, (a+b)*.5), (1.26, .104, b-a), "#956d44", "wood")
            m.box((0, level+.061, b-.013), (1.26, .144, .026), "#875538", "wood")
            m.box((0, level+.134, b-.009), (1.26, .036, .063), "#b88956", "wood", radius=.008)
        for a,b in ((left,-.63), (.63,right)):
            room.steps.append(((a+b)/2, (FRONT+end)/2, b-a, end-FRONT, 0.))
        room.steps.append((mid, (back+end)/2, w, back-end, 0.))
        door(room, 0., FRONT+.04, 0, 2.11, -.76)
    else:
        room.panel((left, 0, back), (w, 0, 0), (0, 0, -d), oak, "parquet", .066)
        door(room, 2.67, back-.041, 180, 2.18, 0)
