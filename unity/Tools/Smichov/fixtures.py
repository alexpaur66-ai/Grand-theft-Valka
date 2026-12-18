"""Bake the freestanding street furniture for the Smíchov drive.

The road mask, occupied building outlines and mapped trees take precedence over
any placement. Distances are in metres, with positive z north and y up.
"""
from collections import Counter, defaultdict
from functools import lru_cache
import argparse
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import shapely as sh
from shapely import Point, LineString, Polygon

from geometry import DATA, RES, elevation, samples, write_pack
from surfaces import make_layers, OUTER, CURB, layer, polygon


# Dark blue-grey powder coating, galvanized edges and Czech transit colours.
INK = '20292f'
STEEL = '39494f'
BLACK = '171c21'
ALLOY = '788588'
ZINC = 'a0a9a8'
PALE = 'd8dad4'
PAD_STONE = 'b9b6ae'
  # estimated finish of a level bench pad
RED = 'b52d29'
GOLD = 'eeb63c'
TIMBER = ['995838', 'bc7542', 'aa6337', 'af7043']
GLASS = '88becd64'

# Furniture IDs for the four OSM vehicle nodes shown by AndelJunction.HeadPoses.
# The live models share the existing poles and keep their baked contact boxes.
LIVE_VEHICLE_SIGNALS = frozenset({
    '17593435920637', '17594011335395', '17594011335396', '17597581865028',
})

# Anděl crossing pairs in AndelHeads.cs order, from the fitted pavement.
WALK_SIGNAL_POLES = (
    (-221.061, -6.632), (-200.279, -4.105),   # WalkNorth
    (-196.313, -38.166), (-212.459, -39.903), # WalkSouth
    (-190.589, -9.490), (-189.356, -30.866),  # WalkEast
)

# Loose end -> start pairs on the same running line, confirmed against two
# unsplit OSM tram ways. Tile quantisation left gaps of 4 and 25 cm here.
# Never infer an electrical connection from proximity alone.
WIRE_SEAMS = (
    ((39.55, -869.18), (39.51, -869.18)),      # way 1201211346
    ((-54.76, -637.06), (-54.76, -636.81)),    # way 464921460
)


def heading(dx, dz):
    return math.degrees(math.atan2(dx, dz))


def polar(yaw):
    a = math.radians(yaw)
    return math.sin(a), math.cos(a)


def bearing(line, s):
    a = line.interpolate(max(s-1.6, 0))
    b = line.interpolate(min(s+1.6, line.length))
    return heading(b.x-a.x, b.y-a.y)


class Labels:
    """An original, opaque sign sheet with padded texels for filtered mipmaps."""
    W = 2048

    def __init__(self, font):
        self.font = font
        self.sheet = Image.new('RGB', (self.W, self.W), '#343d40')
        self.regions = {}
        self.x, self.y, self.row = 0, 0, 0

    def tile(self, key, w, h, background, paint):
        if key in self.regions:
            return key
        gap = 12
        if self.x + w + gap * 2 > self.W:
            self.y += self.row
            self.x = self.row = 0
        if self.y + h + gap * 2 > self.W:
            raise ValueError(f'Sign atlas full at {key}')
        x, y = self.x + gap, self.y + gap
        canvas = Image.new('RGB', (w,h), background)
        draw = ImageDraw.Draw(canvas)

        def text(value, cx, cy, width, height, fill='white'):
            font = ImageFont.truetype(self.font, height)
            box = draw.textbbox((0,0), value, font=font)
            if box[2]-box[0] > width:
                font = ImageFont.truetype(self.font, int(height*width/(box[2]-box[0])))
                box = draw.textbbox((0,0), value, font=font)
            draw.text((cx-(box[2]+box[0])/2, cy-(box[3]+box[1])/2), value, font=font, fill=fill)

        paint(draw, text)
        self.sheet.paste(Image.fromarray(np.pad(np.array(canvas), ((gap,gap),(gap,gap),(0,0)), 'edge')),
                         (self.x,self.y))
        self.regions[key] = ((x+.5)/self.W, 1-(y+h-.5)/self.W, (x+w-.5)/self.W, 1-(y+.5)/self.W)
        self.x += w + 2*gap
        self.row = max(self.row, h + 2*gap)
        return key

    def street(self, name):
        def draw(d, text):
            cream = '#fff4dc'
            d.rounded_rectangle((7,7,440,144), 7, outline=cream, width=4)
            d.line((17,101,430,101), cream, 2)
            text(name.upper(),224,57,404,58,cream)
            text('PRAHA 5',106,122,155,25,cream)
            text('SMÍCHOV',343,122,167,25,cream)
            for x in (16,431):
                for y in (16,135):
                    d.ellipse((x-3,y-3,x+3,y+3),'#ab9478')
        return self.tile('street-'+name,448,152,'#ae1721',draw)

    def stop(self, name, tram):
        def draw(d, text):
            dark = '#162830'
            d.rounded_rectangle((10,10,261,223), 6, '#fdfbf4')
            if tram:
                d.line([(96,41),(137,18),(174,41),(137,60),(96,41)],dark,6)
            d.rounded_rectangle((86,51 if tram else 35,186,141),14,dark)
            d.rectangle((95,66 if tram else 50,177,106),'#f8f6e8')
            d.line((136,56,136,106),dark,5)
            for x in (105,167):
                d.rounded_rectangle((x-10,134,x+9,149),4,dark)
                d.ellipse((x-8,114,x+8,130),'#f8f6e8')
            text('TRAM' if tram else 'BUS',136,185,224,53,dark)
            d.rectangle((9,236,262,337),'#11364c')
            if len(name)>19:
                text('Správa sociálního',136,264,237,30)
                text('zabezpečení',136,306,237,30)
            else:
                text(name,136,284,238,49)
            d.rectangle((10,348,261,405),'#f5f2e7')
            text('PRAHA   •   TRAM' if tram else 'PRAHA   •   BUS',136,376,230,25,dark)
        return self.tile(('tram-' if tram else 'bus-')+name,272,416,'#d6342e',draw)

    def common(self):
        def metro(d,t):
            d.rectangle((0,0,318,186),'#11191e')
            d.polygon([(34,154),(34,22),(73,22),(112,65),(151,22),(190,22),
                       (190,154),(155,154),(155,75),(112,117),(69,75),(69,154)],'#fbfaf3')
            d.rectangle((212,23,301,153),'#f7bf2d')
            t('B',257,87,73,103,'#10181b')
            t('ANDĚL',160,221,281,55,'#1c2528')

        def crossing(d,t):
            d.rounded_rectangle((2,2,189,189),13,outline='#fffdf7',width=5)
            d.polygon([(14,162),(96,20),(178,162)],'#fffdf5')
            d.ellipse((87,59,103,75),'#1c2731')
            d.line([(69,106),(95,82),(108,99),(127,105)],'#1c2731',8)
            d.line([(96,81),(105,112),(83,137)],'#1c2731',11)
            d.line([(104,110),(127,137)],'#1c2731',10)
            for i in range(5):
                x = 43+i*23
                d.polygon([(x+3,145),(x+17,145),(x+14,153),(x,153)],'#1c2731')

        def parking(d,t):
            d.rounded_rectangle((3,3,155,155),10,outline='white',width=6)
            t('P',80,80,106,141)

        def bulletin(d,t):
            d.rectangle((0,0,222,38),'#163542')
            t('JÍZDNÍ ŘÁDY',112,19,199,24)
            for i in range(3):
                y = 52 + i*99
                d.rectangle((11,y,212,y+15),'#c43c2e')
                for j in range(8):
                    x = 12+j*25
                    d.line((x,y+18,x,y+87),'#6b7369',1)
                for k in range(7):
                    y1 = y+20+k*10
                    for j in range((8+k)%3,8):
                        x = 16+j*25
                        d.rectangle((x,y1,x+13-(j*k)%6,y1+4),'#495356')
            t('PRAHA  5    •    SMÍCHOV',112,359,206,16,'#3c4b50')

        def poster(d,t):
            d.ellipse((77,127,253,303),'#f4b65f')
            for i,fill in enumerate(['#5597a0','#366979','#14374a']):
                y = 255+i*34
                d.polygon([(0,y),(70,y-42),(163,y-12),(229,y-45),(319,y-70),(319,513),(0,513)],fill)
                for x in range(i*17,318,43):
                    h = 22+(x*13)%51
                    d.rectangle((x,y-h,x+34,y+19),fill)
                    d.polygon([(x-2,y-h),(x+15,y-h-23),(x+37,y-h)],fill)
                    if i==2:
                        for col in range(3):
                            d.rectangle((x+4+col*10,y-h+9,x+9+col*10,y-h+18),'#eaa656')
            d.rectangle((0,369,320,374),'#f4b65f')
            t('SMÍCHOV',160,55,287,69,'#15384a')
            t('Z ANDĚLA NA DÍVČÍ HRADY',160,114,293,26,'#15384a')
            t('PRAHA  5',160,444,223,56,'#ffe8b5')

        self.tile('metro',320,264,'#f7bf2d',metro)
        self.tile('crossing',192,192,'#13589d',crossing)
        self.tile('parking',160,160,'#165992',parking)
        self.tile('schedule',224,384,'#efeee7',bulletin)
        self.tile('poster',320,512,'#efd7af',poster)


def normalize(v):
    x,y,z = v
    k = (x*x+y*y+z*z)**-.5
    return x*k,y*k,z*k


def cross(a,b):
    x,y,z = a
    u,v,w = b
    return y*w-z*v,z*u-x*w,x*v-y*u


@lru_cache(maxsize=256)
def rgba(color):
    return tuple(bytes.fromhex(color.lstrip('#'))) + ((255,) if len(color.lstrip('#'))==6 else ())


class Scene:
    """Batch by material and 160 m sections. Local +Z points out from a sign."""
    def __init__(self, labels):
        self.labels = labels
        self.batches = {}

    def origin(self, x, y, z, yaw, s):
        self.x,self.y,self.z = x,y,z
        self.sn,self.cs = polar(yaw)
        self.section = int(max(0,s)//160)

    def point(self, x, y, z):
        return self.x+self.cs*x+self.sn*z,self.y+y,self.z-self.sn*x+self.cs*z

    def face(self, vertices, color, mode='solid', label=None):
        mat = 'labels' if label else mode
        key = self.section,mat
        if key not in self.batches:
            self.batches[key] = dict(name=f'Furniture {self.section:02} {mat}', mode=mode,
                positions=[],normals=[],indices=[],colors=[],smoothness=.29 if label else .4,
                metallic=.17 if mat=='solid' else 0)
            if label:
                self.batches[key].update(uvs=[], texture='Smichov/FixtureSigns')
        m = self.batches[key]
        pts = [self.point(*v) for v in vertices]
        a,b,c = pts[:3]
        n = normalize(cross((b[0]-a[0],b[1]-a[1],b[2]-a[2]),(c[0]-a[0],c[1]-a[1],c[2]-a[2])))
        count = len(vertices)
        base = len(m['positions'])
        m['positions'].extend(pts)
        m['normals'].extend([n]*count)
        m['colors'].extend([rgba(color)]*count)
        for i in range(1,count-1):
            m['indices'].extend((base,base+i,base+i+1))
        if label:
            u,v,r,t = self.labels.regions[label]
            # In Unity, looking from local +Z towards -Z, screen right is -X.
            m['uvs'].extend([(r,v),(u,v),(u,t),(r,t)])

    def box(self,x,y,z,w,h,d,color,mode='solid'):
        a,b,c = w/2,h/2,d/2
        corners = [(x+i*a,y+j*b,z+k*c) for k in [-1,1] for j in [-1,1] for i in [-1,1]]
        for order in [(4,5,7,6),(1,0,2,3),(0,4,6,2),(5,1,3,7),(2,6,7,3),(0,1,5,4)]:
            self.face([corners[i] for i in order],color,mode)

    def tube(self,a,b,r,color,n=7,end=None,caps=False,mode='solid'):
        axis = normalize([q-p for p,q in zip(a,b)])
        u = normalize(cross(axis,(0,1,0) if abs(axis[1])<.9 else (0,0,1)))
        v = cross(axis,u)
        def ring(o,radius):
            pts = []
            for j in range(n):
                theta = 2*math.pi*j/n
                ca,sa = math.cos(theta)*radius,math.sin(theta)*radius
                pts.append(tuple(o[k]+ca*u[k]+sa*v[k] for k in range(3)))
            return pts
        lo,hi = ring(a,r),ring(b,end if end is not None else r)
        self.tube_sides(lo,hi,color,mode)
        if caps:
            self.face(lo[::-1],color,mode)
            self.face(hi,color,mode)
        return lo,hi

    def tube_sides(self,lo,hi,color,mode='solid'):
        for j in range(len(lo)):
            self.face([lo[j-1],lo[j],hi[j],hi[j-1]],color,mode)

    def post(self,height,r=.047,color=ALLOY):
        self.tube((0,-.17,0),(0,height,0),r,color,8,end=.8*r,caps=True)
        self.tube((0,-.12,0),(0,.17,0),r*1.6,STEEL,8,caps=True)

    def sign(self,x,y,z,w,h,d,key,color,sides=2):
        self.box(x,y,z,w,h,d,color)
        a,b = w*.49,h*.49
        for side in [1,-1][:sides]:
            z1 = z+(d/2+.002)*side
            self.face([(x-a*side,y-b,z1),(x+a*side,y-b,z1),
                       (x+a*side,y+b,z1),(x-a*side,y+b,z1)],'ffffff',label=key)

    def lamp(self, hill=False, plaza=False):
        h = 4.65 if plaza else 5.55 if hill else 7.30
        col = '304443' if plaza or hill else '596971'
        arm = .58 if plaza else 1.15 if hill else 1.72
        self.tube((0,-.20,0),(0,h,0),.102,col,9,end=.052,caps=True)
        for lo,hi,r,upper in [(-.12,.16,.173,.173),(.16,.27,.173,.137),
                              (.27,.76,.137,.126),(.76,.84,.127,.097)]:
            self.tube((0,lo,0),(0,hi,0),r,col,9,end=upper)
        for y in (.16,.75,1.10,h-.32):
            self.tube((0,y,0),(0,y+.038,0),.141 if y<.8 else .107 if y<2 else .076,STEEL,9,caps=True)
        self.box(0,.50,.124,.115,.26,.022,STEEL)
        self.box(0,.58,.137,.075,.037,.006,GOLD)
        if plaza:
            self.tube((0,h-.25,0),(0,h,0),.12,STEEL,10,end=.38,caps=True)
            self.tube((0,h,0),(0,h+.43,0),.37,'ffedc7',10,end=.28,mode='unlit')
            self.tube((0,h+.42,0),(0,h+.52,0),.48,col,10,end=.26,caps=True)
            self.tube((0,h+.51,0),(0,h+.64,0),.25,col,10,end=.055,caps=True)
            for i in range(5):
                x,z = polar(i*72)
                self.tube((x*.37,h,z*.37),(x*.285,h+.43,z*.285),.014,col,5)
            return
        self.tube((0,h-.13,0),(0,h+.21,.25),.055,col,7)
        self.tube((0,h+.21,.25),(0,h+.38,arm),.049,col,7,end=.035)
        self.tube((0,h-.62,0),(0,h+.29,.66*arm),.022,col,6)
        self.box(0,h+.38,arm,.38,.14,.81,ALLOY)
        self.box(0,h+.47,arm-.02,.315,.055,.65,STEEL)
        self.box(0,h+.30,arm+.05,.375,.047,.50,INK)
        self.box(0,h+.271,arm+.05,.315,.018,.438,'fff3d4','unlit')

    def bench(self, y=0, z=0, w=1.77):
        for i in range(5):
            self.box(0,y+.448,z+.205-i*.108,w,.056,.095,TIMBER[i%4])
        for i in range(3):
            self.box(0,y+.625+i*.112,z-.257-i*.022,w,.095,.044,TIMBER[(i+2)%4])
        for side in (-1,1):
            x = side*(w/2-.20)
            for foot in (-1,1):
                self.box(x,y+.012,z+foot*.20,.133,.046,.169,STEEL)
                self.tube((x,y-.13,z+foot*.20),(x,y+.412,z+foot*.146),.044,STEEL)
            self.box(x,y+.396,z,.076,.057,.54,INK)
            self.tube((x,y+.395,z-.173),(x,y+.89,z-.342),.035,STEEL,caps=True)
            self.tube((x,y+.418,z+.162),(x,y+.683,z+.162),.024,STEEL)
            self.box(x,y+.675,z-.042,.062,.047,.46,STEEL)
            for i in range(5):
                self.box(x,y+.479,z+.205-i*.108,.015,.006,.015,ALLOY)

    def bus_stop(self, name, tram):
        # Sign pole, two-sided stop flag and glass-fronted paper timetable.
        self.post(2.28,.055,RED)
        self.tube((0,.73,0),(0,.93,0),.055,PALE,8)
        self.tube((0,1.77,0),(0,1.92,0),.053,PALE,8)
        self.sign(0,2.77,0,.68,1.04,.111,self.labels.stop(name,tram),RED)
        self.sign(0,1.40,0,.396,.674,.107,'schedule',STEEL)
        self.box(0,3.302,0,.705,.032,.162,'912729')
        self.box(0,1.749,0,.421,.03,.146,ALLOY)

    def metro(self):
        for x in (-.424,.424):
            self.box(x,1.525,0,.095,3.51,.11,STEEL)
            self.box(x,.12,0,.13,.31,.16,ALLOY)
        self.sign(0,2.933,0,1.1,.91,.221,'metro',INK)
        self.box(0,3.398,0,1.14,.051,.247,ALLOY)

    def shelter(self):
        for x in (-1.84,0,1.84):
            self.box(x,1.159,-.568,.083,2.75,.087,STEEL)
            self.box(x,.118,-.568,.125,.355,.14,ALLOY)
            self.tube((x,2.0,-.568),(x,2.48,.46),.04,STEEL)
            self.box(x,2.482,0,.085,.097,1.54,INK)
        for side in (-1,1):
            self.box(side*1.84,1.194,.545,.075,2.702,.075,STEEL)
            self.box(side*.92,1.263,-.555,1.77,2.22,.013,GLASS,'glass')
            for y in (.17,1.01,1.37,2.366):
                self.box(side*.92,y,-.55,1.80,.032,.043,ALLOY if y in (.17,2.366) else PALE)
            self.box(side*1.84,1.25,0,.014,2.21,1.068,GLASS,'glass')
            self.box(side*1.84,1.17,0,.047,.046,1.093,PALE)
        self.sign(1.13,1.288,-.505,1.10,1.76,.085,'poster',INK)
        self.box(0,2.536,0,3.94,.054,1.62,'889a9d')
        for z in (-.78,.78):
            self.box(0,2.514,z,4.0,.157,.068,STEEL)
        self.box(0,2.561,.827,3.91,.039,.024,RED)
        self.box(0,2.446,.762,3.75,.028,.057,'fff1d2','unlit')
        for x in (-1.38,-.92,-.46,.46,.92,1.38):
            self.box(x,2.573,0,.034,.033,1.525,ALLOY)
        # Recessed slatted seat along the weather screen.
        for i in range(4):
            self.box(-.67,.448,-.36+i*.104,1.98,.062,.089,TIMBER[i])
        for x in (-1.41,.07):
            self.box(x,.132,-.203,.082,.574,.079,STEEL)
            self.box(x,.39,-.203,.088,.061,.445,STEEL)

    def signal(self, green, *, static_head=True):
        self.post(3.90,.075,ALLOY)
        for h in (1.0,1.26):
            self.tube((0,h,0),(0,h+.145,0),.079,PALE if h==1 else RED,8)
        if static_head:
            self.signal_head(green)
        self.box(.074,1.028,.07,.092,.164,.093,GOLD)
        self.box(.073,1.031,.118,.053,.054,.013,BLACK)

    def signal_head(self, green):
        self.box(0,3.053,.104,.182,.821,.095,INK)
        self.box(0,3.06,.174,.50,1.20,.071,PALE)
        self.box(0,3.06,.221,.455,1.149,.068,BLACK)
        self.box(0,3.06,.294,.335,1.074,.136,INK)
        for i,cl in enumerate(('fa4432','ffbd39','44f5ac')):
            y = 3.405-i*.345
            lit = i==(2 if green else 0)
            self.tube((0,y,.352),(0,y,.39),.144,BLACK,14,caps=True)
            self.tube((0,y,.381),(0,y,.409),.119,cl if lit else ['532628','4c3b25','143e34'][i],
                      14,end=.111,caps=True,mode='unlit' if lit else 'solid')
            # Curved visor, open below. Both faces visible at driver height.
            for j in range(6):
                a,b = (j*math.pi/6,(j+1)*math.pi/6)
                pts = [(.15*math.cos(t),y+.15*math.sin(t),.368+u*(.083+.103*math.sin(t)))
                       for t,u in ((a,0),(b,0),(b,1),(a,1))]
                self.face(pts,BLACK)
                self.face(pts[::-1],INK)

    def plate(self, key, width, height, y, color=STEEL):
        self.post(y-height*.46,.043)
        self.sign(0,y,0,width,height,.069,key,color)
        self.box(0,y+height/2+.009,0,width+.02,.024,.094,ALLOY)

    def bin(self, post=False):
        if post:
            self.post(.96,.073,STEEL)
            orange = 'e75a23'
            self.box(0,1.102,0,.49,.632,.322,orange)
            self.box(0,1.414,0,.529,.079,.367,'cf4924')
            self.box(0,1.24,.168,.364,.051,.034,BLACK)
            self.box(0,1.283,.182,.392,.028,.091,orange)
            self.box(0,1.067,.168,.237,.147,.019,PALE)
            self.box(0,1.086,.181,.172,.013,.012,INK)
            return
        self.tube((0,-.11,0),(0,.87,0),.177,INK,12,end=.228,caps=True)
        for j in range(12):
            x,z = polar(30*j)
            self.tube((.169*x,.101,.169*z),(.219*x,.789,.219*z),.026,STEEL,5)
        for h,r in ((.09,.202),(.788,.247)):
            self.tube((0,h,0),(0,h+.055,0),r,ALLOY,12,caps=True)
        self.tube((0,.857,0),(0,.871,0),.183,BLACK,12,caps=True)

    def bicycle_stand(self):
        for i in range(3):
            x = -.60+i*.6
            for z in [-.27,.27]:
                self.tube((x,-.15,z),(x,.73,z),.029,ALLOY,7)
                self.tube((x,.73,z),(x,.82,z*.67),.029,ALLOY,7)
            self.tube((x,.82,-.185),(x,.82,.185),.029,ALLOY,7)
            self.tube((x,.42,-.27),(x,.42,.27),.024,ALLOY,7)

    def bollard(self):
        self.tube((0,-.118,0),(0,.84,0),.091,STEEL,8,end=.069,caps=True)
        for y,r,tint in ((.08,.107,INK),(.683,.076,PALE),(.795,.081,ALLOY)):
            self.tube((0,y,0),(0,y+.06,0),r,tint,8,caps=True)


def rectangle(x,z,w,d,yaw):
    """Oriented box half-extents in the same convention as the car physics."""
    sn,cs = polar(yaw)
    return Polygon([(x+i*cs+j*sn, z-i*sn+j*cs) for i,j in [(-w,-d),(w,-d),(w,d),(-w,d)]])


BENCH_PINS = {tuple(b['source']): (b['x'], b['z'], b['yaw'], b.get('max_pad', 1.))
              for b in json.loads((DATA/'bench-pins.json').read_text(encoding='utf-8'))['benches']}
BENCH_SPOTS = {key: rectangle(x, z, .90, .38, yaw).buffer(.46, quad_segs=3) for key, (x, z, yaw, _) in BENCH_PINS.items()}


class Placement:
    def __init__(self, mesh):
        self.mesh = mesh
        self.layers = make_layers()
        self.path = LineString(samples()[:,[1,3]])
        self.roads = [r for r in layer('roads')['features'] if not (r['tunnel'] or r['bridge'])]
        self.lanes = [LineString(r['xz']) for r in self.roads
                      if r['kind'] in ('major_road','minor_road') or r['detail'] in ('pedestrian','busway')]
        self.lanes.append(self.path)
        self.index = sh.STRtree(self.lanes)
        self.objects = layer('furniture')
        self.collisions = []
        self.placed = []
        self.counts = Counter()
        self.skipped = Counter()
        self.pads = []
        self.occupied = defaultdict(list)

        self.road = self.layers['road'].buffer(.225,quad_segs=3)
        self.sidewalk = self.layers['sidewalk']
        self.envelope = sh.box(*OUTER)
        self.route_clearance = self.path.buffer(3.46,quad_segs=10)
        for mask in (self.road,self.sidewalk,self.envelope,self.route_clearance):
            sh.prepare(mask)
        avoid = [polygon(b).buffer(.51,quad_segs=3) for b in layer('buildings')]
        avoid += [LineString(r['xz']).buffer(1.23,quad_segs=3)
                  for r in self.roads if r['detail']=='crossing']
        avoid += [Point(f['x'],f['z']).buffer(.89) for f in self.objects if f['kind']=='tree']
        if (DATA/'foliage-collisions.json').is_file():
            avoid += [rectangle(*row).buffer(.72,quad_segs=3) for row in layer('foliage-collisions')]
        self.exclude = sh.STRtree(avoid)

    def collision(self, w, d, x=0, z=0):
        m = self.mesh
        x1,_,z1 = m.point(x,0,z)
        self.collisions.append([round(x1,3),round(z1,3),w,d,round(heading(m.sn,m.cs),3)])

    def orient(self, x, z, route=False):
        p = Point(x,z)
        ln = self.path if route else self.lanes[self.index.nearest(p)]
        s = ln.project(p)
        road = ln.interpolate(s)
        along = bearing(ln,s)
        a,b = polar(along)
        side = 1 if b*(x-road.x)-a*(z-road.y)>=0 else -1
        return along + (0 if side==1 else 180)

    def valid(self, footprint, x, z):
        if (self.road.intersects(footprint) or self.route_clearance.intersects(footprint)
                or not self.envelope.contains(footprint)
                or self.exclude.query(footprint,predicate='intersects').size):
            return False
        for i in range(math.floor(x/5)-1,math.floor(x/5)+2):
            for j in range(math.floor(z/5)-1,math.floor(z/5)+2):
                if any(f.intersects(footprint) for f in self.occupied[i,j]):
                    return False
        return True

    def place(self, kind, x, z, yaw, w, d, radius, outward=None, spacing=.46, pad=False):
        """Search near the source, preferring its curb side and paved ground.

        With pad=True a mapped item that finds no level plot is set on a
        small level pad at the best clear plot instead of being dropped.
        """
        if self._place(kind, x, z, yaw, w, d, radius, outward, spacing, steep=False):
            return True
        if pad and self._place(kind, x, z, yaw, w, d, radius, outward, spacing, steep=True):
            self.counts[kind+'_on_pad'] += 1
            self.skipped[kind] -= 1
            return True
        return False

    def place_pinned(self, kind, x, z, yaw, w, d, spacing=.46, max_depth=1.):
        """Place exactly at a pinned pose: level, or on a pad no deeper than max_depth."""
        foot = rectangle(x,z,w,d,yaw)
        if not self.valid(foot,x,z):
            return False
        corners = np.asarray(foot.exterior.coords)
        dy = float(np.ptp(elevation(corners[:,0],corners[:,1])))
        steep = max(w,d)>.58 and dy>.18
        if steep and dy+.06>max_depth:
            return False
        self._commit(kind,x,z,yaw,foot,spacing,steep,x,z,w,d)
        if steep:
            self.counts[kind+'_on_pad'] += 1
        return True

    def _place(self, kind, x, z, yaw, w, d, radius, outward, spacing, steep):
        # For road-facing benches/fronts the outward direction is behind them.
        toward = yaw+180 if outward is None else outward
        best, selected = float('inf'), None
        for dist in [0,.55,1.2,1.96,2.77,3.54,4.35,5.17,6.12,7.36,8.7,10.4,12.6,15.2,18.3]:
            if dist>radius or dist>best:
                break
            for turn in ([0] if dist==0 else [0,-15,15,-32,32,-55,55,-80,80,-116,116,-150,150,180]):
                a,b = polar(toward+turn)
                xx,zz = x+a*dist,z+b*dist
                score = dist*(1+abs(turn)/315)
                if score>=best:
                    continue
                foot = rectangle(xx,zz,w,d,yaw)
                if not self.valid(foot,xx,zz):
                    continue
                # A bench that has to search keeps off the other benches' pinned spots.
                if kind=='bench' and any(r.intersects(foot) for key,r in BENCH_SPOTS.items() if key!=(round(x,3),round(z,3))):
                    continue
                if not self.sidewalk.contains(Point(xx,zz)):
                    score += 1.86
                if score>=best:
                    continue
                if max(w,d)>.58 and not steep:
                    # Reject steep plots that would leave a free-standing leg.
                    corners = np.asarray(foot.exterior.coords)
                    dy = np.ptp(elevation(corners[:,0],corners[:,1]))
                    if dy>.18:
                        continue
                best,selected = score,(xx,zz,foot)
        if selected is None:
            self.skipped[kind] += 1
            return False
        xx,zz,foot = selected
        self._commit(kind,xx,zz,yaw,foot,spacing,steep,x,z,w,d)
        return True

    def _commit(self, kind, xx, zz, yaw, foot, spacing, steep, x, z, w, d):
        y = elevation(xx,zz)+CURB
        if steep:
            # Level pad: the seat stands on the highest corner and a slab
            # fills down to the lowest one, as on a sloping pavement.
            corners = np.asarray(foot.exterior.coords)
            ground = elevation(corners[:,0],corners[:,1])+CURB
            y = float(ground.max())
            depth = y-float(ground.min())+.06
            self.mesh.origin(xx,y,zz,yaw,self.path.project(Point(xx,zz)))
            self.mesh.box(0,-depth/2+.02,0,2*w+.16,depth,2*d+.16,PAD_STONE)
            self.pads.append((kind,round(xx,3),round(zz,3),round(depth,3)))
        else:
            self.mesh.origin(xx,y,zz,yaw,self.path.project(Point(xx,zz)))
        self.occupied[math.floor(xx/5),math.floor(zz/5)].append(foot.buffer(spacing,quad_segs=3))
        self.placed.append((kind,xx,zz,yaw,math.hypot(xx-x,zz-z)))
        self.counts[kind] += 1

    def furniture(self):
        m = self.mesh
        stops = layer('transit')['stops']
        # Source points can denote the track itself. Search outward to a safe verge.
        for kind in ('subway_entrance','shelter','tram_stop','bus_stop','traffic_signals',
                     'street_lamp','bench','post_box','bicycle_parking','waste_basket','parking_entrance'):
            for o in self.objects:
                if o['kind']!=kind:
                    continue
                x,z = o['x'],o['z']
                s = self.path.project(Point(x,z))
                limit = 125 if kind=='subway_entrance' else 64 if kind in ('bench','street_lamp') else 49
                if self.path.distance(Point(x,z))>limit:
                    continue
                along = self.orient(x,z)
                face = along-90
                if kind=='subway_entrance':
                    if o['id']=='17595965232313':  # Indoor E6 is part of the Anděl building.
                        continue
                    if self.place(kind,x,z,face,.575,.146,12):
                        m.metro()
                        self.collision(.482,.058)
                elif kind=='shelter':
                    # Preserve the established Křížová shelter position now the verge is flatter.
                    if o['id']=='17599226976812':
                        x,z = 149.521823,-1500.833079
                    if self.place(kind,x,z,face,2.016,.86,13):
                        m.shelter()
                        self.collision(1.90,.055,z=-.56)
                        self.collision(.054,.578,x=-1.84)
                        self.collision(.054,.578,x=1.84)
                        self.collision(1.0,.206,x=-.67,z=-.20)
                elif kind in ('tram_stop','bus_stop'):
                    nearest = min(stops,key=lambda f:math.hypot(x-f['x'],z-f['z']))
                    if math.hypot(x-nearest['x'],z-nearest['z'])>50:
                        continue
                    name = nearest['stop']
                    tram = kind=='tram_stop' or name=='Anděl' and z>-12
                    if self.place('tram_stop' if tram else 'bus_stop',x,z,along+180,.36,.10,14,along+90):
                        m.bus_stop(name,tram)
                        self.collision(.06,.06)
                elif kind=='traffic_signals':
                    # A signal mapped on the selected lane should be visible
                    # to approaching traffic even if the source way is reversed.
                    if self.path.distance(Point(x,z))<.8:
                        along = bearing(self.path,s)
                    if self.place(kind,x,z,along+180,.25,.56,13,along+90,1.1):
                        m.signal(abs(math.cos(math.radians(along-bearing(self.path,s))))>.73,
                                 static_head=o['id'] not in LIVE_VEHICLE_SIGNALS)
                        self.collision(.085,.085)
                elif kind=='street_lamp':
                    if self.place(kind,x,z,face,.182,.182,5.4,spacing=1.1):
                        m.lamp(plaza=s<98)
                        self.collision(.147,.147)
                elif kind=='bench':
                    radius = 3.8
                    if o['id']=='17606180578318':
                        # The Radlická seat centre now misses the snapped
                        # pavement edge by 0.47 mm. Retain its fitted pose,
                        # subject to the same clearance and slope checks.
                        a,b = polar(face)
                        x,z = x+.55*a,z+.55*b
                        radius = 0
                    # Mapped seats keep their 6ce140b plan position (data/bench-pins.json)
                    # on a level pad up to 1 m deep (max_pad for named exceptions);
                    # only then search nearby.
                    pin = BENCH_PINS.get((round(x,3),round(z,3)))
                    if (pin and self.place_pinned(kind,*pin[:3],.90,.38,max_depth=pin[3])) or \
                            self.place(kind,x,z,face,.90,.38,radius,pad=True):
                        m.bench()
                        self.collision(.883,.312)
                elif kind in ('post_box','waste_basket'):
                    if self.place(kind,x,z,face,.28,.279,3.1):
                        m.bin(post=kind=='post_box')
                        self.collision(.234,.157 if kind=='post_box' else .234)
                elif kind=='bicycle_parking':
                    if self.place(kind,x,z,face,.652,.317,4.8):
                        m.bicycle_stand()
                        for dx in (-.6,0,.6):
                            self.collision(.041,.286,x=dx)
                elif kind=='parking_entrance':
                    if self.place(kind,x,z,along+180,.30,.087,6.6,along+90):
                        m.plate('parking',.58,.58,2.41)
                        self.collision(.048,.048)

    def crossing_signs(self):
        signals = [Point(o['x'],o['z']) for o in self.objects if o['kind']=='traffic_signals']
        for o in self.objects:
            if o['kind']!='crossing':
                continue
            p = Point(o['x'],o['z'])
            s = self.path.project(p)
            if s<62 or p.distance(self.path)>1 or min(p.distance(pt) for pt in signals)<18:
                continue
            for side in (-1,1):
                along = bearing(self.path,s)+(0 if side==1 else 180)
                a,b = polar(along)
                x,z = p.x-a*2.7+b*4.4,p.y-b*2.7-a*4.4
                if self.place('crossing_sign',x,z,along+180,.33,.09,7.6,along+90):
                    self.mesh.plate('crossing',.63,.63,2.48)
                    self.collision(.048,.048)

    def street_plates(self):
        # A pair of Prague-style enamel signs at the major changes, then one
        # at each named side road. Built as free-standing corner assemblies.
        names = set()
        for row in layer('junctions')['junctions']:
            if row['index']==16:  # parallel carriageway connections
                continue
            s = row['s_m']
            labels = []
            if row['out_street']!=row['in_street'] and row['out_street']:
                labels.append(row['out_street'])
            for arm in row['arms']:
                if arm['name'] not in (row['in_street'],row['out_street']) and arm['name'] not in names:
                    labels.append(arm['name'])
            for j,name in enumerate(dict.fromkeys(labels)):
                if name in names:
                    continue
                # Place the first plaque a short way ahead of the start line.
                at = self.path.interpolate(s if s>0 else 21)
                angle = bearing(self.path,max(0,s-4) if s>0 else 21) + (180 if j else 0)
                a,b = polar(angle)
                x = at.x + 4.82*b - .5*a
                z = at.y - 4.82*a - .5*b
                w = 1.42 if len(name)>13 else 1.15
                if self.place('street_plate',x,z,angle+180,w/2+.03,.10,16,angle+90,1.35):
                    self.mesh.plate(self.mesh.labels.street(name),w,.395 if w<1.3 else .477,2.39,RED)
                    self.collision(.049,.049)
                    names.add(name)
        print('Street plates',sorted(names))

    def lighting(self):
        # Infill where the mapped street_lamp layer has little local coverage.
        # Alternate verges to keep the residential climb open for curb driving.
        for i,s in enumerate(range(28,3199,32)):
            hill = s>2068
            for side in ([1,-1] if 218<s<1280 else [(-1)**i]):
                along = bearing(self.path,s)+(180 if side<0 else 0)
                a,b = polar(along)
                p = self.path.interpolate(s)
                x,z = p.x+b*4.42,p.y-a*4.42
                if any(k in ('street_lamp','infill_lamp') and math.hypot(x-px,z-pz)<16
                       for k,px,pz,_,_ in self.placed):
                    continue
                if self.place('infill_lamp',x,z,along-90,.182,.182,12.6,spacing=1.2):
                    self.mesh.lamp(hill=hill,plaza=s<95)
                    self.collision(.147,.147)

    def domovy_light(self):
        # Design detail under the north portal lintel. Pin the pose to
        # Domovy's projected door axis, ground and outward normal, so this
        # earlier bake needs no building or ground pack. test_portal checks
        # the finished geometry against the actual transom and soffit.
        x, y, z = -76.578703, 6.074494, -373.878453
        m = self.mesh
        m.origin(x, y, z, -8.72259, self.path.project(Point(x, z)))

        # Section (height above threshold, depth from the wall). The back
        # seats on the frame and the top meets the stone. Omit both faces.
        base, heel = (2.812, .100), (2.812, .120)
        rim, lip = (2.849, .144), (2.849, .152)
        crown = (2.860, .152)
        for a, b in ((base, heel), (rim, lip), (lip, crown)):
            m.face([(-.4, *a), (.4, *a), (.4, *b), (-.4, *b)], INK)
        for end in (-.4, .4):
            for corners in ((base, (2.849, .100), rim, heel),
                            ((2.849, .100), (2.860, .100), crown, lip)):
                m.face([(end, *p) for p in (corners if end > 0 else corners[::-1])], INK)

        # One downward-canted lens between dark cheeks. All four vertices
        # fit inside LampField's 1 m grouping radius.
        for a, b, mode in ((-.4, -.36, 'solid'), (-.36, .36, 'unlit'), (.36, .4, 'solid')):
            m.face([(a, *heel), (b, *heel), (b, *rim), (a, *rim)],
                   'fff3d4' if mode == 'unlit' else INK, mode)

    def bollards(self):
        # Short runs only along the plaza and near the two transit interchanges.
        for start,count,side in [(12,8,1),(57,7,1),(21,6,-1),(147,6,-1),
                                 (528,6,1),(599,5,1),(1185,7,1),(1288,7,-1)]:
            for i in range(count):
                s = start+i*2.85
                p = self.path.interpolate(s)
                along = bearing(self.path,s)+(180 if side<0 else 0)
                a,b = polar(along)
                x,z = p.x+b*4.30,p.y-a*4.30
                if self.place('bollard',x,z,along-90,.115,.115,1.35,spacing=1.15):
                    self.mesh.bollard()
                    self.collision(.088,.088)


    def tram_wires(self):
        """Contact lines follow the tram layer. The suspension hardware is designed."""
        m = self.mesh
        paths = [LineString(r['xz']) for r in self.roads if r['detail']=='tram']
        wires = sh.line_merge(sh.MultiLineString(paths))
        shade = '393835'
        walls = sh.STRtree([polygon(b) for b in layer('buildings')])
        # Segmentation keeps the contact wire level with the road and lets the
        # drops attach exactly even where the simulated terrain changes rapidly.
        wire_edges = {}
        ends = defaultdict(list)
        for track in wires.geoms:
            path = sh.segmentize(track,7.)
            coords = np.array(path.coords)
            coords3 = np.column_stack((coords[:,0], elevation(coords[:,0],coords[:,1])+5.55, coords[:,1]))
            for a,b in zip(coords3,coords3[1:]):
                s = self.path.project(Point(a[0],a[2]))
                m.origin(0,0,0,0,s)
                lo,hi = m.tube(a,b,.016,shade,4)
                ends[a[0],a[2]].append(('start',lo))
                ends[b[0],b[2]].append(('end',hi))
                wire_edges[LineString([a[[0,2]],b[[0,2]]])] = a,b
        edges = list(wire_edges)
        index = sh.STRtree(edges)
        anchors = []
        # Prefer existing tall lamp posts. Plaza lanterns are only 4.65 m high.
        poles = [(x,z) for kind,x,z,_,_ in self.placed if kind in ('infill_lamp','street_lamp')
                 and 98<=self.path.project(Point(x,z))<1300]
        used = set()

        def support(cx,cz,dx,dz):
            trial = LineString([(cx-8*dx,cz-8*dz),(cx+8*dx,cz+8*dz)])
            offsets = [0.]
            for j in index.query(trial,predicate='intersects'):
                edge = edges[j]
                q = edge.intersection(trial)
                if q.geom_type!='Point':
                    continue
                a,b = wire_edges[edge]
                vx,vz = b[0]-a[0],b[2]-a[2]
                if abs(vx*dx+vz*dz)<.32*math.hypot(vx,vz):
                    offsets.append((q.x-cx)*dx+(q.y-cz)*dz)
            # Post slots are checked along the verge and then a few metres
            # either side. Existing lamp columns can take a transverse stay.
            chosen = []
            for side,outer in ((-1,min(offsets)),(1,max(offsets))):
                possibilities = []
                for i,(x,z) in enumerate(poles):
                    along = dx*(x-cx)+dz*(z-cz)
                    across = dz*(x-cx)-dx*(z-cz)
                    if i not in used and abs(across)<8.8 and 1.75<side*(along-outer)<14:
                        possibilities.append((abs(across)+abs(along-outer)*.23,x,z,i))
                if not possibilities:
                    for lateral in [0,1.35,-1.35,3.8,-3.8]:
                        if possibilities:
                            break
                        for span in (1.87,2.04,2.31,2.68,3.09,4.0,4.95,6.09,7.15,8.36,9.95,11.31,12.58):
                            x = cx+dx*(outer+span*side)+dz*lateral
                            z = cz+dz*(outer+span*side)-dx*lateral
                            if self.valid(rectangle(x,z,.154,.154,0),x,z) and all(
                                    math.hypot(px-x,pz-z)>3.6 for px,pz in poles):
                                possibilities.append((span,x,z,None))
                                break
                if not possibilities:
                    return
                _,x,z,idx = min(possibilities)
                chosen.append((x,z,idx))
            (x1,z1,_),(x2,z2,_) = chosen
            run = LineString([(x1,z1),(x2,z2)])
            if run.length>35 or walls.query(run,predicate='intersects').size or run.distance(Point(cx,cz))>9:
                return
            y1,y2 = elevation(x1,z1)+6.52,elevation(x2,z2)+6.52

            def at(t):
                return x1+(x2-x1)*t,y1+(y2-y1)*t-.48*t*(1-t),z1+(z2-z1)*t

            drops = []
            for j in index.query(run,predicate='intersects'):
                edge = edges[j]
                q = edge.intersection(run)
                if q.geom_type!='Point':
                    continue
                a,b = wire_edges[edge]
                ab = edge.project(q,normalized=True)
                contact = a+(b-a)*ab
                t = run.project(q,normalized=True)
                if at(t)[1]-contact[1]<.28:
                    return
                if all(math.dist(c,contact)>.24 for _,c in drops):
                    drops.append((t,contact))
            if not drops:
                return
            for x,z,idx in chosen:
                m.origin(x,elevation(x,z)+CURB,z,0,self.path.project(Point(x,z)))
                if idx is not None:
                    used.add(idx)
                else:
                    foot = rectangle(x,z,.154,.154,0)
                    self.occupied[math.floor(x/5),math.floor(z/5)].append(foot.buffer(1.39))
                    m.tube((0,-.17,0),(0,6.77,0),.111,'495656',9,end=.078,caps=True)
                    m.tube((0,-.143,0),(0,.75,0),.134,STEEL,9,caps=True)
                    m.tube((0,.74,0),(0,.81,0),.145,ALLOY,9,caps=True)
                    self.collision(.125,.125)
                    self.placed.append(('tram_post',x,z,0.,0.))
                    self.counts['tram_post'] += 1
                m.tube((0,6.31,0),(0,6.45,0),.112,INK,9,caps=True)
            m.origin(0,0,0,0,self.path.project(Point(cx,cz)))
            previous = 0.
            for t,contact in sorted(drops,key=lambda r:r[0]):
                node = at(t)
                m.tube(at(previous),node,.014,shade,4)
                m.tube(contact,node,.012,shade,4)
                m.tube(contact+[0,.085,0],contact+[0,.22,0],.041,PALE,6,caps=True)
                m.tube(contact+[0,.045,0],contact+[0,.087,0],.058,INK,6,caps=True)
                previous = t
                anchors.append(Point(contact[0],contact[2]))
            m.tube(at(previous),at(1),.014,shade,4)
            self.counts['tram_span'] += 1

        # Work down the longest shared track first so a single transverse
        # support carries both directions, including most of Radlická.
        for track in sorted(wires.geoms,key=lambda v:-v.length):
            if track.length<13:
                continue
            for s in np.linspace(6,track.length-6,1+math.ceil((track.length-12)/32)):
                q = track.interpolate(float(s))
                if any((a.x-q.x)**2+(a.y-q.y)**2 < 20**2 for a in anchors):
                    continue
                angle = bearing(track,s)+90
                support(q.x,q.y,*polar(angle))
        # Long gaps can remain where a track branches or the first support
        # landed beside a building. Search a few additional nearby sections.
        for track in wires.geoms:
            if track.length<8:
                continue
            for s in np.linspace(1,track.length-1,2+math.ceil(track.length/8)):
                q = track.interpolate(float(s))
                if any((a.x-q.x)**2+(a.y-q.y)**2 < 25**2 for a in anchors):
                    continue
                support(q.x,q.y,*polar(bearing(track,s)+90))
        # Bridge the original four-sided rings exactly, after placement so
        # no new edge can move a hanger or change a span or support post.
        for a,b in WIRE_SEAMS:
            if ([kind for kind,_ in ends[a]] != ['end'] or [kind for kind,_ in ends[b]] != ['start']):
                raise ValueError(f'Review changed wire endpoints {a} and {b}')
            lo,hi = ends[a][0][1],ends[b][0][1]
            if np.ptp(np.subtract(hi,lo),axis=0).max() > .0005:
                raise ValueError(f'Review misaligned contact wire rings at {a}')
            m.origin(0,0,0,0,self.path.project(Point(a)))
            m.tube_sides(lo,hi,shade)
        distances = [min(p.distance(a) for a in anchors) for g in wires.geoms for p in
                     [Point(c) for c in sh.segmentize(g,11).coords]]
        print('Tram wire',round(wires.length),'metres,',len(anchors),'hangers. Distance to nearest hanger',
              np.round(np.percentile(distances,[50,90,100]),1))

    def walk_signal_poles(self):
        # Run after all other fitting so these posts cannot move any fixture.
        radius = .096  # includes the galvanized base of the 60 mm post
        for x, z in WALK_SIGNAL_POLES:
            foot = rectangle(x, z, radius, radius, 0)
            if not self.sidewalk.contains(foot) or not self.valid(foot, x, z):
                raise ValueError(f'Walk signal pole is obstructed at ({x}, {z})')
            self.mesh.origin(x, elevation(x, z) + CURB, z, 0, self.path.project(Point(x, z)))
            self.mesh.post(2.70, .06, ALLOY)
            self.collision(radius, radius)
            self.placed.append(('walk_signal_pole', x, z, 0, 0))
            self.counts['walk_signal_pole'] += 1

    def validate(self):
        collision = [rectangle(*b) for b in self.collisions]
        if any(self.layers['road'].intersects(obj) for obj in collision):
            raise ValueError('A fixture intersects the road')
        if self.exclude.query(collision,predicate='intersects').size:
            raise ValueError('A fixture intersects a building, tree or crossing')
        if (len(self.placed)<250 or self.counts['street_plate']!=14 or self.counts['shelter']!=3
                or self.counts['tram_span']<58 or self.counts['subway_entrance']!=2):
            raise ValueError('Unexpected fixture count. Check input data and placement constraints.')
        closest = min(self.path.distance(obj) for obj in collision)
        if closest<=3.4:
            raise ValueError(f'Obstruction at {closest:.3f} metres')
        print('Installed',dict(self.counts))
        print('No suitable space',dict(self.skipped))
        print('On level pads',self.pads)
        print('Colliders',len(collision),'Minimum road-line clearance',round(closest,3))
        total = 0
        for key,m in self.mesh.batches.items():
            pos = np.asarray(m['positions'],dtype=np.float32)
            i = np.asarray(m['indices']).reshape(-1,3)
            normals = np.asarray(m['normals'])
            a,b,c = pos[i].transpose(1,0,2)
            v = np.cross(b-a,c-a)
            norm = np.linalg.norm(v,axis=1)
            dot = (v*normals[i[:,0]]).sum(axis=1)
            if norm.min()<=1e-8 or (dot<=0).any() or np.min(dot/norm)<.98:
                raise ValueError(f'Degenerate or inverted triangle in {key}')
            total += len(i)
        if total>200000 or len(self.mesh.batches)>120:
            raise ValueError(f'Budget exceeded: {total} triangles in {len(self.mesh.batches)} batches')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font',default='DejaVuSansCondensed-Bold.ttf',
                        help='Path to DejaVu Sans Condensed Bold TTF')
    parser.add_argument('--check',action='store_true',help='Validate without writing game resources')
    args = parser.parse_args()
    labels = Labels(args.font)
    labels.common()
    scene = Scene(labels)
    world = Placement(scene)
    world.furniture()
    world.crossing_signs()
    world.street_plates()
    world.lighting()
    world.bollards()
    world.tram_wires()
    world.domovy_light()
    world.walk_signal_poles()
    # Keep the original fixture and collision sequences intact. The road
    # bake appends these posts after the two low walls on the same hill.
    from LinkFurniture.link_furniture import installed_batches
    for key, batch in installed_batches().items():
        scene.batches['Kesnerkou', key] = batch
    world.validate()
    if not args.check:
        write_pack(RES/'Fixtures.bytes',list(scene.batches.values()))
        labels.sheet.save(RES/'FixtureSigns.png')
        (DATA/'fixture-collisions.json').write_text(json.dumps(world.collisions,separators=(',',':'))+'\n',
                                                   encoding='utf-8')


if __name__=='__main__':
    main()
