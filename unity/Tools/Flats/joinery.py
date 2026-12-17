"""Lamps, furniture and the small things left out by each resident.

All props face local -Z. Their feet sit on Y zero. Rotating the complete
piece keeps details and contact footprints together in the floor plan.
"""
from math import cos, sin, pi, tau

from posters import PRINTS

from layout import HILL, Mesh, turn_vectors

BRASS = "#b69058"
PINE = "#b98044"
WALNUT = "#72503c"
PAPER = "#efe5cc"
PORCELAIN = "#e9e9d8"


def pendant(room, x, z, y, color, radius=.246):
    m = Mesh()
    dark = "#493831"
    high = room.flat.height - y
    m.rod((0, high-.07, 0), (0, high-.006, 0), .051, BRASS, sides=18, top=.103)
    m.rod((0, .145, 0), (0, high, 0), .006, dark, sides=6)
    m.rod((0, .157, 0), (0, .237, 0), .026, BRASS)
    m.rod((0, .045, 0), (0, .172, 0), radius, color, "paint", 28, .064)
    m.rod((0, .031, 0), (0, .046, 0), radius*1.03, BRASS, sides=28)
    m.rod((0, .026, 0), (0, .032, 0), radius*.94, "#fff3c7", "glow", 28)
    m.oval((0, .01, 0), (.081, .085, .081), "#fff5d4", "glow")
    room.piece(m, x, z, y=y, shade=False, glow="glow")
    room.ceiling.append((x, y-.065, z))


def pot(room, x, z, scale=1, y=0, tint="#b66446", seed=0):
    m = Mesh()
    s = scale
    m.rod((0, 0, 0), (0, .31*s, 0), .14*s, tint, "ceramic", 19, .191*s)
    m.rod((0, .261*s, 0), (0, .304*s, 0), .2*s, tint, "ceramic", 19)
    m.rod((0, .308*s, 0), (0, .315*s, 0), .161*s, "#433129", "paint", 19)
    # A bent stalk carries each ribbed leaf. Varying the azimuth by the
    # golden angle keeps the silhouette readable through several windows.
    for i in range(13):
        a = i * 2.4 + seed*.286
        dx, dz = cos(a), sin(a)
        h = (.28 + i*.043)*s
        d = (.114 + .073*sin(17*a))*s
        m.rod((0, .31*s, 0), (dx*d, .31*s+h, dz*d), .006*s, "#586a36", "paint", 6)
        tip = (.205 + .047*sin(a*13))*s

        def knot(t, u):
            w = (.014 + .054*sin(pi*t))*s*u
            b = h + .31*s + tip * (.48*sin(t*pi) - .22*t) - .38*abs(w)
            return ((d+t*tip)*dx+w*dz, b, (d+t*tip)*dz-w*dx)
        for k in range(4):
            t, t1 = k/4, (k+1)/4
            for side in (-1, 1):
                q = knot(t,0), knot(t,side), knot(t1,side), knot(t1,0)
                color = ("#607c45", "#839655", "#49704b", "#39604a")[(i+side)%4]
                for tri in ((q[0],q[1],q[2]), (q[0],q[2],q[3])):
                    m.face(tri, color, "paint")
                    m.face(tri[::-1], color, "paint")
    room.piece(m, x, z, y=y)
    if y == 0:
        room.block("plant", x, z, .45*s, .45*s)


def kilim(room, x, z, w, d):
    room.rugs.append((x, z, w, d))
    hill = room.flat == HILL
    red, cream, blue = ("#923f31", "#d0a36d", "#39565a") if hill else ("#315b62", "#dec99d", "#af5b3e")
    m = room.mesh
    for off, height, paint in ((0., .008, red), (.071, .010, cream), (.089, .012, blue),
                               (.149, .014, cream), (.163, .016, red)):
        a, b = w/2-off, d/2-off
        room.panel((x-a, height, z+b), (a*2, 0, 0), (0, 0, -b*2), paint, "rug", .092)
    for i in range(-2, 3):
        for j in range(-1, 2):
            u = x+i*(w-.38)/5
            v = z+j*(d-.38)/3
            # Shallow, concentric diamond motifs in a subdued palette.
            for k, paint in enumerate((cream, blue, red)):
                a, b = .082*(2.15-.72*k), .11*(2.15-.72*k)
                h = .018+k*.0015
                m.face(((u-a,h,v),(u,h,v+b),(u+a,h,v),(u,h,v-b)), paint, "fabric")
    for side in (-1, 1):
        for k in range(38):
            m.box((x+w*((k+.5)/38-.5), .0045, z+side*(d+.044)*.5), (.019,.008,.057), cream, "fabric")


def couch(room, x, z, turn):
    m = Mesh()
    hill = room.flat == HILL
    under, seats, piping = ("#4d604c", "#74805e", "#8d9768") if hill else ("#155052", "#346c72", "#6a9191")
    for side in (-1, 1):
        for t in (-1, 1):
            m.rod((.837*side, 0, .358*t), (.802*side, .239, .306*t), .024, WALNUT, "wood", 8, .048)
        m.box((.883*side,.49,.01), (.163,.39,.84), under, "fabric", radius=.057)
        m.box((.886*side,.694,.01), (.145,.047,.789), WALNUT, "wood", radius=.017)
        m.box((.40*side, .395, -.061), (.787,.205,.706), seats, "fabric", radius=.068)
        m.box((.40*side, .406, -.414), (.662,.013,.008), piping, "fabric")
        m.box((.40*side,.719,.257), (.792,.584,.202), seats, "fabric", radius=.096)
        for k in (-1,1):
            m.oval((.4*side+.14*k,.782,.153), (.019,.017,.007), under, "fabric")
    m.box((0,.229,.0), (1.84,.168,.782), under, "fabric", radius=.046)
    m.box((0,.62,.357), (1.82,.746,.127), under, "fabric", radius=.05)
    m.box((-.592,.683,.06), (.368,.37,.172), "#d69d42", "fabric", -14, .079)
    m.box((.566,.654,.032), (.445,.307,.185), "#b35743" if not hill else "#e2d5a5", "fabric", 23, .085)
    for j in range(4):
        m.box((-.586,.558+j*.081,-.035), (.244,.011,.007), "#f0d998", "fabric", -14)
    room.piece(m, x, z, turn)
    room.block("sofa", x, z, 1.94, .855, turn)


def coffee(room, x, z, turn):
    m = Mesh()
    for sx in (-1,1):
        for sz in (-1,1):
            m.rod((sx*.509,.022,sz*.229), (sx*.432,.424,sz*.18), .019, WALNUT, "wood", 9, .034)
    m.box((0,.422,0), (1.131,.046,.592), PINE, "wood", radius=.019)
    for k,color in enumerate(("#324e62", "#a34637", "#435d4a")):
        y = .449 + .033*k
        for offset in (0., .029):
            m.box((-.19,y+offset,.01), (.28,.004,.208), color, "paper", 18-k*7)
        m.box((-.19,y+.014,.01), (.269,.027,.194), PAPER, "paper", 18-k*7)
    m.rod((.183,.445,-.081), (.183,.449,-.081), .108, PORCELAIN, "ceramic", 22)
    m.rod((.183,.449,-.081), (.183,.539,-.081), .039, "#376366", "ceramic", 18, .061)
    m.rod((.183,.537,-.081), (.183,.541,-.081), .053, "#35261f", "paint", 18)
    m.oval((.242,.496,-.081), (.031, .026, .009), "#376366", "ceramic")
    room.piece(m, x, z, turn)
    room.block("coffee", x, z, 1.14, .6, turn)


def bed(room, x, z, width):
    m = Mesh()
    h = width/2
    for side in (-1, 1):
        for end in (-1,1):
            m.box((side*(h-.098),.106,end*.899), (.111,.212,.118), WALNUT, "wood")
    m.box((0, .274, 0), (width,.296,2.067), WALNUT, "wood", radius=.016)
    m.box((0, .674, .977), (width, .734, .126), PINE, "wood", radius=.028)
    m.box((0, .453,-.044), (width-.082,.212,1.98), "#ece3d3", "fabric", radius=.063)
    cover = "#c09459" if room.flat == HILL else "#708a85"
    for side in (-1,1):
        m.box((side*h*.46,.641,.62), (h*.81,.187,.412), PAPER, "fabric", 6*side, .088)
    for i in range(6):
        m.box(((i-2.5)*(width-.05)/6, .571, -.339), (width/6,.165,1.44), cover, "fabric", radius=.061)
    m.box((0,.642,.259), (width-.052,.129,.222), PAPER, "fabric", radius=.058)
    m.box((0,.667,-.711), (width-.016,.064,.378), "#994f3b", "fabric", radius=.03)
    for zz in (-.844,-.789,-.632,-.58):
        m.box((0,.701,zz), (width-.082,.009,.021), "#f1d696", "fabric")
    room.piece(m, x, z)
    room.block("bed", x, z-.012, width, 2.11)


def wardrobe(room, x, z, turn, width=1.36):
    m = Mesh()
    m.box((0,.097,0), (width-.08,.191,.48), WALNUT, "wood")
    m.box((0,1.101,.012), (width,1.94,.517), WALNUT, "wood", radius=.016)
    m.box((0,2.088,0), (width+.024,.049,.57), PINE, "wood")
    for side in (-1,1):
        m.box((side*width*.248,1.102,-.26), (width*.485,1.881,.048), PINE, "wood", radius=.01)
        m.box((side*width*.248,1.111,-.283), (width*.403,1.69,.019), "#a16c43", "wood")
        m.rod((side*.051,1.05,-.284), (side*.051,1.05,-.357), .017, BRASS)
        m.oval((side*.051,1.05,-.351), (.031,.031,.026), BRASS, "metal")
    room.piece(m, x, z, turn)
    room.block("wardrobe", x, z, width, .614, turn)


def framed_view(room, x, y, z, turn, *, interactive=False, design=None):
    """A small original linocut. Printing places a 3:2 photograph over it."""
    m = Mesh()
    hill = room.flat == HILL
    m.box((0,0,0), (1.29,.94,.062), WALNUT, "wood")
    m.box((0,0,-.038), (1.222,.878,.029), BRASS, "metal")
    m.box((0,0,-.056), (1.20,.85,.009), PAPER, "paper")
    if design is not None:
        PRINTS[design](m)
    else:
        skyline(m, hill)
    room.piece(m, x, z, turn, y=y)
    if interactive:
        local = turn_vectors([(-.492,-.328,-.086), (-.492,.328,-.086),
                              (.492,.328,-.086), (.492,-.328,-.086)], turn)
        room.print_plane = local + (x, y, z)
        room.print_normal = turn_vectors([(0,0,-1)], turn)[0]
        room.action("print", x, z)


def hall(room, x, z, turn):
    m = Mesh()
    m.box((0,1.66,0), (1.27,.14,.064), PINE, "wood", radius=.013)
    m.box((0,1.95,-.089), (1.34,.045,.244), WALNUT, "wood")
    for i in range(5):
        cx = .254*(i-2)
        m.rod((cx,1.634,-.02),(cx,1.687,-.131),.017,BRASS)
        m.oval((cx,1.687,-.132),(.027,.027,.027),BRASS,"metal")
        if i not in (0,3):
            continue
        coat = "#344964" if i == 0 else "#bd7739"
        m.box((cx,1.188,-.142), (.296,.928,.128), coat, "fabric", radius=.064)
        for side in (-1,1):
            m.rod((cx+side*.185,.868,-.182), (cx+side*.112,1.564,-.139),
                  .053, coat, "fabric", 10, .088)
        m.box((cx,1.19,-.211), (.018,.807,.012), "#905840", "fabric")
    m.box((0,.383,-.168), (1.27,.068,.343), PINE, "wood", radius=.018)
    for side in (-1,1):
        m.box((side*.554,.181,-.168), (.054,.36,.33), WALNUT, "wood")
        for i in (0,1):
            cx = side*.29+i*.128
            m.oval((cx,.054,-.179),(.059,.049,.142), "#543a33", "wood")
            m.box((cx,.109,-.097),(.113,.149,.112), "#684c39", "wood", radius=.04)
    room.piece(m,x,z,turn)
    room.block("coat rack", x-.16*sin(turn*pi/180),z-.16*cos(turn*pi/180),1.27,.37,turn)


def counter(room, x, z, turn, width=1.36):
    m = Mesh()
    m.box((0,.46,.02), (width,.87,.544), "#476d69", "paint")
    m.box((0,.912,0), (width+.016,.052,.598), "#e8d6b6", "ceramic")
    m.box((0,1.192,.292), (width,.551,.026), "#b5d0c7", "paint")
    m.box((0,1.889,.121), (width,.804,.329), "#f4e3c2", "wood")
    for j in range(3):
        cx = width*(j-1)/3
        for y, h, offset, col in ((.382,.492,-.255,"#548780"),(.768,.21,-.255,"#548780"),
                                    (1.892,.788,-.054,"#e3cfad")):
            m.box((cx,y,offset),(width/3-.013,h,.031),col,"wood",radius=.009)
            m.box((cx,y+.061 if y<1 else y-.294,offset-.044),(.176,.019,.049),BRASS,"metal")
    for i in range(3):
        px = -.287 + .139*i
        h = .144 + .031*i
        m.rod((px,.94,.068),(px,.94+h,.068),.059,("#b15a34","#8d8259",PAPER)[i],"ceramic",16)
        m.rod((px,.94+h,.068),(px,.97+h,.068),.061,WALNUT,"wood",16)
    room.piece(m,x,z,turn)
    room.block("pantry",x,z,width,.599,turn)


def skyline(m, hill):
    def paper(cx, cy, w, h, dx, col):
        m.box((cx, cy, -dx), (w, h, .002), col, "paper")
    sky = "#6e9a98" if hill else "#b05644"
    paper(0, 0, .978, .652, .063, sky)
    m.rod((.263,.132,-.063),(.263,.132,-.067),.134,"#ffd168","paper",26)
    # River, terraces and roofs cut from four ink colours.
    for j in range(12):
        h = .074 + .182*(.5+.45*cos(j*2.7))
        px = -.447+j*.081
        color = ("#1c424b","#9a573d","#e3bb75","#524560")[j%4]
        paper(px, -.15+h*.5, .079, h, .0675, color)
        m.face(((px-.04,-.15+h,-.069), (px,-.097+h,-.069),
                (px+.04,-.15+h,-.069)), "#893827", "paper")
        for i in range(2):
            paper(px+i*.037-.017, h-.198, .021, .034, .070, "#ffe2ac")
    paper(0,-.225,.977,.193,.073,"#194b57")
    for j in range(13):
        px = -.398 + .751*((11*j)%13)/13
        paper(px, -.161-.011*j, .088+.036*cos(j), .0045, .076, "#dda869")
    for px in (-.232, -.151):
        paper(px,.069,.061,.266,.077,"#132c39")
        m.face(((px-.039,.199,-.079),(px,.302,-.079),(px+.039,.199,-.079)), "#132c39", "paper")
    paper(-.191,-.07,.19,.093,.08,"#132c39")


def receiver(room, x, z):
    """Walnut radio and cloth grille on a tapered bedside console."""
    m = Mesh()
    walnut = "#74432a"
    ink = "#2d3837"
    cream = "#e3d6af"
    for side in (-1, 1):
        for end in (-1, 1):
            m.rod((side*.47, 0, end*.178), (side*.416, .175, end*.158),
                  .019, WALNUT, "wood", 10, .032)
    m.box((0,.394,0), (.992,.464,.415), walnut, "wood", radius=.013)
    m.box((0,.632,0), (1.014,.042,.442), PINE, "wood", radius=.009)
    for i in range(2):
        m.box((0,.283+i*.219,-.207), (.955,.203,.031), "#a67247","wood",radius=.009)
        m.box((0,.286+i*.219,-.229), (.344,.021,.027), BRASS,"metal",radius=.006)
    for side in (-1,1):
        m.box((side*.258,.678,0), (.092,.05,.22), ink, "paint", radius=.008)
    m.box((0,.883,0), (.734,.381,.264), walnut, "wood", radius=.051)
    m.box((0,.879,-.121), (.693,.341,.036), BRASS, "metal", radius=.015)
    m.box((0,.927,-.14), (.661,.221,.012), "#99774e", "fabric")
    for j in range(8):
        m.box((0,.839+j*.026,-.148), (.662,.011,.008), cream, "fabric")
    for j in range(31):
        m.box((-.311+j*.021,.926,-.15), (.006,.218,.006), "#84674b", "fabric")
    m.box((0,.768,-.14), (.658,.084,.013), ink)
    m.box((0,.77,-.155), (.397,.054,.009), "#bb8b40", "glow")
    for j in range(27):
        m.box((-.186+j*.014,.782,-.163), (.0035,.032 if j%5==0 else .015,.004), ink)
    m.box((.051,.769,-.166), (.005,.047,.004), "#a53f29")
    for side in (-1, 1):
        cx = .258*side
        m.rod((cx,.767,-.149),(cx,.767,-.18),.043,BRASS,sides=23)
        m.rod((cx,.767,-.178),(cx,.767,-.189),.035,cream,"ceramic",22)
        m.box((cx,.784,-.19),(.004,.023,.005),ink)
    for j in range(5):
        m.box((-.11+j*.055,.712,-.165), (.045,.016,.047), cream, "ceramic", radius=.004)
    m.rod((-.246,1.05,.082),(-.398,1.494,.121),.005,BRASS,sides=7)
    m.oval((-.398,1.494,.121), (.012,.012,.012), ink, "metal")
    room.piece(m, x, z, glow="record")
    room.block("receiver", x, z, 1.015, .475)
    room.action("music", x, z-.177)


def stool(room, x, z, yaw, color):
    m = Mesh()
    for sx in (-1,1):
        for sz in (-1,1):
            m.rod((.14*sx,0,.14*sz), (.101*sx,.437,.101*sz),
                  .018, WALNUT, "wood", 10, .026)
        m.rod((.125*sx,.177,-.125), (.125*sx,.177,.125),
              .013, PINE, "wood", 8)
        m.rod((-.117,.238,.117*sx), (.117,.238,.117*sx),
              .014, PINE, "wood", 8)
    m.rod((0,.409,0),(0,.445,0),.202,WALNUT,"wood",24)
    m.rod((0,.442,0),(0,.482,0),.19,color,"fabric",24,.178)
    m.rod((0,.462,0),(0,.469,0),.186,BRASS,"metal",24)
    room.piece(m,x,z,yaw)
    room.block("stool", x, z, .359, .359, yaw)


def splashback(room, x, z, turn):
    """Ceramic backsplash, narrow shelf and small copper pans."""
    m = Mesh()
    # Local +Z points into the wall. The painted rectangles leave a
    # grout line even on low detail settings.
    for j in range(4):
        for i in range(12):
            cx = (i-5.5)*.148
            tone = ("#92aea1", "#acbda7", "#81a699", "#a9bfad")[(7*i+j*11+i*j*17)%4]
            m.box((cx,1.006+j*.148,0), (.145,.145,.019),tone,"ceramic")
    m.box((0,1.57,-.098),(1.834,.045,.211), PINE,"wood",radius=.008)
    for side in (-1,1):
        m.rod((.738*side,1.332,-.011),(.738*side,1.558,-.137),.012,BRASS)
    for k,color in enumerate(("#904132","#dac4a1","#4d8476","#9f5d31")):
        cx = -.717+k*.178
        m.rod((cx,1.593,-.094),(cx,1.771,-.094),.069,color,"ceramic",18)
        m.rod((cx,1.714,-.094),(cx,1.742,-.094),.07,"#fff2cb","ceramic",18)
        m.rod((cx,1.771,-.094),(cx,1.802,-.094),.073,WALNUT,"wood",18,.05)
    for k in range(3):
        cx = .195+k*.205
        y = 1.634+k*.054
        m.rod((cx,y,-.101),(cx,y+.116,-.101),.083, "#ad6033","metal",24,.076)
        m.rod((cx,y-.032,-.101),(cx,y,-.101),.066, "#70452f","metal",24,.083)
        m.rod((cx,y+.113,-.101),(cx,y+.118,-.101),.072, "#502d23","paint",24)
        m.rod((cx,y+.031,-.102),(cx+.143,y+.088,-.147),.009,BRASS)
    room.piece(m, x, z, turn)
