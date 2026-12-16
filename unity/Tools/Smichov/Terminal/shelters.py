"""Na Knížecí bus canopies and the three eastern Anděl stairheads.

Footprints and 5 m metro heights from the supplied layer=1 extract, ©
OpenStreetMap contributors via Protomaps, ODbL 1.0. Roof profiles, 4.7 m
bus height, structure, furniture and finishes are original estimates. The
opaque bus deck and red steel follow the dated canopy reference in
CANOPY-TRIAL.md. The closed metro landings leave the ground mesh intact.
"""
import math
import numpy as np

from fixtures import Scene, INK, ALLOY, ZINC, PALE, TIMBER, GLASS

BUS = ('35185151926195', '35185151926196', '35185151926197')
METRO = {'35184402725373': '5', '35184402725375': '4', '35184402725376': '3'}
STEEL = '28535b'
RIM = '578184'
RED = 'c6382b'
GOLD = 'fbbd32'


class Signs:
    # Pixel interiors of existing Smichov/FixtureSigns (fixtures.Labels).
    # Crop the generic BUS pictogram above the first stop's place name.
    regions = {name: ((x+.5)/2048, 1-(y+h-.5)/2048, (x+w-.5)/2048, 1-(y+.5)/2048)
               for name, x, y, w, h in [('metro', 12, 12, 320, 264),
                                        ('schedule', 756, 12, 224, 384),
                                        ('poster', 1004, 12, 320, 512),
                                        ('bus', 12, 548, 272, 234)]}


class Station(Scene):
    bus_steel = RED

    def __init__(self, y):
        super().__init__(Signs())
        self.ground = y
        self.boxes = []

    def site(self, polygon, metro):
        # Longest eave runs east. Width near the west end excludes
        # the north-east flare on the longest bus platform.
        points = np.array(polygon.exterior.coords)[:-1]
        edges = np.roll(points, -1, axis=0) - points
        axis = edges[np.argmax(np.linalg.norm(edges, axis=1))]
        axis = axis * np.sign(axis[0]) / np.linalg.norm(axis)
        basis = np.array([axis, (-axis[1], axis[0])])
        u, v = (points @ basis.T).T
        origin = np.array([u.min(), np.mean(v[u < u.min()+1])])
        self.yaw = math.degrees(math.atan2(-axis[1], axis[0]))
        x, z = origin @ basis
        self.origin(x, 0, z, self.yaw, 160 if metro else 0)
        self.length = np.ptp(u) - .70
        self.half = np.ptp(v[u < u.min()+1]) / 2 - .19
        self.x, _, self.z = self.point(.35, 0, 0)
        self.outline = points @ basis.T - origin - [.35, 0]

    def base(self, x, z):
        x, _, z = self.point(x, 0, z)
        return float(self.ground(x, z))

    def block(self, x, z, length, width):
        x, _, z = self.point(x, 0, z)
        self.boxes.append((x, z, length/2, width/2, self.yaw))

    def rib(self, x, a, b, w, h, color):
        """Vertical-web rafter from (height, offset) a to b."""
        if b[1] < a[1]:
            a, b = b, a
        for side in (-1, 1):
            u = x + side*w/2
            face = [(u, y+t*h, z) for (y,z),t in ((a,0), (a,1), (b,1), (b,0))]
            self.face(face[::side], color)
        for t in (0, 1):
            face = [(x+s*w/2, y+t*h, z) for (y,z),s in ((a,-1),(b,-1),(b,1),(a,1))]
            self.face(face[::2*t-1], color)

    def bus_roof(self, top, count):
        length, half = self.length, self.half
        over = .05
        # Opaque deck, dark underside and a grey fascia above the red beam.
        self.box(length/2, top-.02, 0, length+2*over, .06, 2*(half+over), ZINC)
        self.face([(0, top-.315, -half), (length, top-.315, -half),
                   (length, top-.315, half), (0, top-.315, half)], INK)
        # Recessed joints between the dark ceiling panels. The thin
        # backing above closes the slots without coplanar faces.
        pitch = length/count
        for i in range(count):
            x0, x1 = pitch*i+.019, pitch*(i+1)-.019
            for j in range(4):
                a = half*(j/2-1)+.019
                b = half*((j+1)/2-1)-.019
                finish = ('464c51','41484d','474b4c')[(i+j)%3]
                self.face([(x,top-.34,z) for x,z in ((x0,a),(x1,a),(x1,b),(x0,b))],finish)
        for (lo, hi), color in (((-.40, .05), ZINC), ((-.56, -.40), RED)):
            h = hi - lo
            y = top + (lo+hi)/2
            for side in (-1, 1):
                self.box(length/2, y, side*half, length+2*over, h, .10, color)
            for end in (0, length):
                self.box(end, y, 0, .10, h, 2*(half+over)-.2, color)

    def roof(self, top, count, metro=False):
        if not metro:
            self.bus_roof(top, count)
            return
        length, half = self.length, self.half
        # Folded barrel lights over the metro stairheads.
        profile = [(0, 0), (.44, -.09), (.79, -.35), (1, -.76)]
        for side in (-1, 1):
            for i, ((a, dy), (b, ey)) in enumerate(zip(profile, profile[1:])):
                za, zb = side*a*half, side*b*half
                ya, yb = top+dy, top+ey
                self.face([(0,ya,za),(0,yb,zb),(length,yb,zb),(length,ya,za)][::side],
                          '96c0c6a9' if i%2 else 'b0c9ccae', 'glass')
                for j, x in enumerate(np.linspace(0, length, count+1)):
                    main = j%2 == 0
                    depth = .17 if main else .08
                    self.rib(x, (ya+.03-depth, za), (yb+.03-depth, zb),
                             .12 if main else .06, depth, STEEL if main else ALLOY)
                self.box(length/2, yb-.035, zb, length+.1, .1, .075, RIM)
            self.box(length/2, yb-.16, zb, length+.14, .36, .12, STEEL)
            self.box(length/2, yb+.025, zb, length+.16, .055, .15, ZINC)
            self.box(length/2, yb-.23, zb, length+.15, .057, .14, GOLD)
        self.box(length/2, top+profile[0][1]-.02, 0, length+.145, .13, .16, INK)

    def mast(self, x, z, top, shaft=STEEL):
        y = self.base(x, z)
        self.block(x, z, .47, .47)
        self.box(x, y+.04, z, .47, .37, .47, ALLOY)
        self.tube((x,y+.20,z), (x,top,z), .155, shaft, 10)
        for h, r, d, color in [(.25,.201,.18,INK), (1.22,.16,.13,PALE), (1.38,.16,.05,RED)]:
            self.tube((x,y+h,z), (x,y+h+d,z), r, color, 10, caps=True)

    def holdall(self, x, y, z):
        # Soft canvas, reinforced base, zip and two continuous webbing loops.
        def rim(h, a, b):
            k = .026
            return [(x+u,y+h,z+v) for u,v in ((-a+k,-b),(-a,-b+k),(-a,b-k),(-a+k,b),
                                               (a-k,b),(a,b-k),(a,-b+k),(a-k,-b))]

        base = rim(-.002, .137, .088)
        seam = rim(.025, .146, .096)
        shoulder = rim(.147, .146, .096)
        top = rim(.205, .119, .042)
        self.face(base[::-1], INK)
        self.tube_sides(base, seam, INK)
        self.tube_sides(seam, shoulder, STEEL)
        self.tube_sides(shoulder, top, RIM)
        self.face(top, RIM)
        self.box(x, y+.205, z, .227, .009, .013, INK)
        self.box(x-.083, y+.211, z-.009, .014, .009, .029, GOLD)
        for side in (-1, 1):
            def strap(angle, height, depth):
                c, s = math.cos(angle), math.sin(angle)
                return [(x-r*c, y+height+r*s, z+side*depth+d)
                        for r,d in ((.078,-.004),(.078,.004),(.058,.004),(.058,-.004))]

            arc = [strap(i*math.pi/6, .222, .042) for i in range(7)]
            loop = [strap(0,.014,.086), strap(0,.025,.098), strap(0,.148,.098), *arc,
                    strap(math.pi,.148,.098), strap(math.pi,.025,.098), strap(math.pi,.014,.086)]
            for a, b in zip(loop, loop[1:]):
                self.tube_sides(a, b, TIMBER[1])

    def windbreak(self, x, y, z):
        # Red frames, concrete plinth and timber ledge in the 2021 views.
        # Estimated dimensions keep the sill behind the seat brackets.
        foot = min(self.base(x+u, z) for u in (-2.28, 0, 2.28))-.06
        self.box(x, (foot+y+.42)/2, z-.021, 4.56, y+.42-foot, .116, ZINC)
        self.box(x, y+.444, z-.023, 4.584, .056, .146, TIMBER[1])
        for u in (-2.25, 0, 2.25):
            self.box(x+u, y+1.403, z, .078, 1.884, .08, RED)
        for h in (.497, 1.25, 2.31):
            self.box(x, y+h, z, 4.5, .058, .068, RED)
        for a, b in ((-2.215, -.035), (.035, 2.215)):
            for low, high in ((.52, 1.227), (1.273, 2.287)):
                self.face([(x+a,y+low,z), (x+b,y+low,z), (x+b,y+high,z), (x+a,y+high,z)],
                          GLASS, 'glass')
        # Short clips attach the existing sign cases to the middle rail.
        for u in (-1.933, -1.267, .627, 1.613):
            self.box(x+u, y+1.25, z-.044, .026, .035, .028, INK)

    def furniture(self, x, z, *, occupied=False):
        # Windbreak, timetable and seat face the bus side (-Z).
        y = self.base(x, z)
        self.block(x, z-.055, 4.6, .22)
        self.windbreak(x, y, z)
        self.sign(x+1.12, y+1.29, z-.105, .97, 1.56, .11, 'poster', INK)
        self.sign(x-1.6, y+1.38, z-.1, .65, 1.12, .11, 'schedule', INK)
        self.block(x-.32, z-.36, 1.70, .52)
        for j in range(4):
            self.box(x-.32, y+.46, z-.19-.108*j, 1.7, .07, .094, TIMBER[j])
        for offset in (-.98, .34):
            self.box(x+offset, y+.39, z-.36, .105, .08, .51, INK)
            self.box(x+offset, y+.12, z-.36, .09, .56, .12, STEEL)
            self.tube((x+offset,y+.40,z-.2),(x+offset,y+.78,z-.09),.031,STEEL)
            self.tube((x+offset,y+.50,z-.49),(x+offset,y+.67,z-.49),.029,ALLOY)
            self.box(x+offset, y+.68, z-.32, .06, .06, .4, STEEL)
        for i in range(2):
            self.box(x-.32, y+.61+i*.12, z-.146+i*.034, 1.66, .101, .046, TIMBER[2-i])

        if occupied:
            # Right of the watch wearer in Crowd/routes.py, inside the seat box.
            self.holdall(x-.32-.46, y+.495, z-.36-.024)

    def bay_light(self, x, y):
        # Keep the 1.74 m diffuser continuous, with no internal end caps.
        # Only the middle 78 cm enters LampField. Its full diagonal must fit
        # inside the 1 m lens grouping distance.
        def ring(z):
            return [(x+dx, y+dy, z-.52) for dx, dy in
                    ((-.11, -.0125), (.11, -.0125), (.11, .0125), (-.11, .0125))]

        a, b, c, d = (ring(z) for z in (-.87, -.39, .39, .87))
        self.face(a[::-1], 'fff3d4', 'unlit')
        self.face(d, 'fff3d4', 'unlit')
        for lo, hi, batch in ((a, b, 'unlit'), (b, c, 'lens'), (c, d, 'unlit')):
            for j in range(4):
                self.face([lo[j-1], lo[j], hi[j], hi[j-1]], 'fff3d4', batch)

    def bus(self, bays):
        length = self.length
        spacing = length / (3*bays)
        if bays == 3:
            self.half -= .13  # Allow for the inset before the northern flare.
        z = 1.56
        supports = [(i+.5)*spacing for i in range(3*bays)]
        top = max(self.base(x, z) for x in supports) + 4.70
        self.roof(top, 6*bays)
        for end in (0, length):
            self.box(end, top-.35, 0, .18, .16, 2*self.half, self.bus_steel)
            self.box(end, top-.39, 0, .19, .035, 2*self.half-.02, RED)
        for index, x in enumerate(supports):
            self.mast(x, z, top-.38, shaft=self.bus_steel)
            self.box(x, top-.45, 0, .19, .23, 2*self.half, self.bus_steel)
            self.box(x, top-.553, 0, .23, .052, 2*self.half+.022, RIM)
            for d in (-1.88, 2.22):
                self.tube((x,top-1.67,z), (x,top-.49,d), .084, RIM, 8)
            self.box(x, top-.58, -.52, .29, .08, 1.86, INK)
            if index % 3 == 1:  # Middle support over each waiting area
                self.bay_light(x, top-.629)
            else:
                self.box(x, top-.629, -.52, .22, .025, 1.74, 'fff3d4', 'unlit')
        for i in range(bays):
            x = (3*i+1)*spacing
            self.furniture(x, z, occupied=bays == 3 and i == 1)
            for offset in (-.29, .29):
                self.box(x+offset, top-.79, -.44, .045, 1.1, .045, STEEL)
            self.sign(x, top-1.67, -.44, 1.12, .96, .13, 'bus', RED)
            self.box(x, top-1.18, -.44, 1.18, .052, .20, STEEL)
        if bays == 3:
            self.annex(top)

    def annex(self, top):
        # The third island widens on its north side. Follow the three
        # outer corners with a separate, slightly lower metal canopy.
        peak = np.argmax(self.outline[:,1])
        a,b,c = sorted(self.outline[[peak-1,peak,(peak+1)%len(self.outline)]].tolist())
        x, z = b[0]+1.0, b[1]-2.2
        corners = [(a[0]+.1,self.half-.02), (b[0]+.1,b[1]-.28),
                   (c[0]-.2,c[1]-.14), (c[0]-.2,self.half-.02)]
        self.mast(x, z, top-.34)
        for h, sign, color in [(-.29,1,ALLOY), (-.55,-1,RIM)]:
            self.face([(u,top+h,v) for u,v in corners][::sign],color)
        for (u,v),(r,s) in zip(corners,corners[1:]+corners[:1]):
            self.face([(u,top-.55,v),(r,top-.55,s),(r,top-.29,s),(u,top-.29,v)],STEEL)
            self.tube((x,top-1.49,z),((u+r)/2,top-.48,(v+s)/2),.093,STEEL)
            self.tube((u,top-.31,v),(r,top-.31,s),.045,ZINC)

    def exit_sign(self, x, y, number):
        # Front faces east (+X). Screen right is +Z.
        self.box(x, y, 0, .23, 1.22, 2.71, INK)
        self.face([(x+.12,y+h,z) for z,h in [(.14,-.59),(-1.29,-.59),(-1.29,.59),(.14,.59)]],
                  'ffffff',label='metro')
        self.box(x+.119, y, .21, .02, 1.16, .036, GOLD)
        # E3, E4, E5 in a simple segmented typeface.
        for z, segments in [(.54,'adefg'), (1.04,{'3':'abcdg','4':'bcfg','5':'acdfg'}[number])]:
            for seg in segments:
                if seg in 'adg':
                    dz, dy = 0, {'a':.33,'d':-.33,'g':0}[seg]
                    width, height = .40, .074
                else:
                    dz, dy = (.163 if seg in 'bc' else -.163), (.165 if seg in 'bf' else -.165)
                    width, height = .074, .26
                self.box(x+.13, y+dy, z+dz, .022, height, width, PALE)

    def landing(self, half):
        # Shallow, raised threshold with a few descending nosings inside
        # a dark well. A locked cross-bar and glazing close off the rest.
        x0, x1 = 1.15, self.length-1.6
        mid = (x0+x1)/2
        y = max(self.base(x1, z) for z in (-half,0,half))
        self.block(mid-.035, 0, x1-x0+.07, half*2)
        sill = y+.46
        for i in range(3):
            x = x1-.195-.34*i
            h = sill-.15*(2-i)
            self.box(x,h-.22,0,.34,.44,2*half-.42,ALLOY)
            self.box(x+.122,h+.006,0,.084,.013,2*half-.56,GOLD if i==2 else PALE)
        stop = x1-1.045
        sides = (.12-half, half-.12)
        low = min(self.base(x,z) for x in (x0,mid,x1) for z in sides)-.22
        rail = max(sill+.78, max(self.base(x0,z) for z in sides)+.72)
        for z in sides:
            self.box(mid,(rail+low)/2,z,x1-x0,rail-low,.24,'657478')
            self.box(mid,rail+.035,z,x1-x0+.03,.08,.23,ZINC)
            for x in np.linspace(x0+.18,x1-.16,6):
                self.box(x,rail+.19,z,.04,.32,.045,STEEL)
            self.tube((x0+.18,rail+.35,z),(x1-.16,rail+.35,z),.045,INK,8,caps=True)
            self.tube((stop,sill+.92,z),(x1-.12,y+1,z),.042,STEEL,8,caps=True)
        for i in range(3):
            x = stop-.16-.32*i
            h = sill-.12*i
            self.box(x,h-.14,0,.32,.28,2*half-.44,'34454c')
            self.box(x+.134,h+.008,0,.05,.023,2*half-.48,ALLOY)
        back = stop-.96
        # Keep the covered section just above the sloping terrain.
        end = x0+.14
        for i in range(8):
            left, right = end+(back-end)*i/8, end+(back-end)*(i+1)/8
            high = max(self.base(x,z) for x in (left,right) for z in (*sides,0))+.09
            self.box((left+right)/2,(high+low)/2,0,right-left,high-low-.032,2*half-.4,'162329')
        # Cap the rear parapet and set louvres into its street face.
        self.box(x0+.11,(rail+low)/2,0,.24,rail-low+.012,2*half-.42,ALLOY)
        self.box(x0+.12,rail+.035,0,.25,.08,2*half-.48,ZINC)
        self.box(x0+.12,rail+.19,0,.04,.32,.045,STEEL)
        self.tube((x0+.18,rail+.35,-half+.11),(x0+.18,rail+.35,half-.11),.045,INK,8)
        self.box(x0-.015,rail-.30,0,.035,.43,2*half-.86,INK)
        for i in range(5):
            self.box(x0-.04,rail-.45+.072*i,0,.06,.027,2*half-.94,RIM)
        for z in np.linspace(-half+.34,half-.34,13):
            self.box(stop,sill+.45,z,.036,.90,.031,ALLOY)
        self.box(stop,sill+.92,0,.09,.08,2*half-.34,INK)
        self.box(stop+.047,sill+.91,0,.017,.041,2*half-.46,GOLD)
        self.box(stop+.075,sill+.75,0,.18,.26,.24,STEEL)

    def metro(self, number):
        # An existing tram support stands inside the E3 footprint. Keep
        # the eastern lip clear of its stem without moving the mapped post.
        if number == '3':
            self.x, _, self.z = self.point(0, 0, .48)
            self.half -= .48
        length, half = self.length, self.half
        top = self.base(length/2, 0) + 5.0
        self.roof(top, 12, metro=True)
        self.landing(half-.95)
        for x in (length/6, length/2, length*5/6):
            self.box(x,top-.94,0,.24,.25,2*half,STEEL)
            self.box(x,top-1.088,0,.27,.055,2*half-.44,ZINC)
            for side in (-1, 1):
                z = side*(half-.56)
                self.mast(x,z,top-.83)
                self.tube((x,top-1.77,z), (x,top-.93,side*.64), .084, RIM)
                self.tube((x,top-.87,z), (x,top-.10,0), .075, RIM)
                self.box(x,top-1.13,side*.9,.16,.045,1.56,'fff3d4','unlit')
        for side in (-1,1):
            z = side*(half-.56)
            base = self.base(length/2,z)
            self.block(length/2, z+side*.055, length*2/3, .23)
            for i in range(4):
                x = (1.5+i)*length/6
                self.face([(x+u,h,z) for u,h in [(-length/12,base+.6), (length/12,base+.6),
                           (length/12,top-1.18),(-length/12,top-1.18)]],GLASS,'glass')
                self.box(x-length/12,(top+base-.56)/2,z,.06,top-base-1.74,.06,RIM)
            for h in (base+.6, base+1.48, base+1.62, top-1.18):
                self.box(length/2,h,z,length*2/3,.047,.07,PALE)
            self.sign(length/3,base+1.8,z+side*.12,1.2,1.92,.1,'poster',INK)
            self.sign(length*2/3,base+2.35,z+side*.12,1.06,.87,.1,'metro',INK)
        x = length-.22
        for z in (-.96,.96):
            self.box(x,top-.69,z,.064,1.30,.065,STEEL)
        self.exit_sign(x,top-1.71,number)


def build(footprints, y, *, station=Station):
    """Return PD01 meshes and PG01 (x, z, halfX, halfZ, yaw°) obstacles.

    Supply world-space Shapely polygons by string feature ID and a scalar
    y(x,z) callback sampling the final walkable surface in metres.
    """
    scene = station(y)
    for key in BUS:
        scene.site(footprints[key], False)
        scene.bus(3 if key == BUS[-1] else 2)
    for key, number in METRO.items():
        scene.site(footprints[key], True)
        scene.metro(number)
    for (section, material), mesh in scene.batches.items():
        site = 'Anděl' if section else 'Na Knížecí'
        mesh['name'] = f'{site} canopies {material}'
        if material == 'lens':
            # MeshPack.IsFixtureBatch recognises the terminal furniture prefix.
            mesh.update(name='Terminal edge Furniture bay lights', mode='unlit')
        elif material == 'glass':
            mesh.update(doubleSided=True, smoothness=.77)
    return list(scene.batches.values()), scene.boxes
