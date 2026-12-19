"""Bake original kinetic variants of the parked cars into one PD01 model library."""
from collections import defaultdict
from dataclasses import replace
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TRAFFIC = HERE.parents[1] / 'Assets/PragueDrive/Resources/Traffic'
sys.path.insert(0, str(HERE.parent/'Fleet'))
from coach import Coach, Mesh, color, mix
from geometry import write_pack
from livery import disk, grille, lens, plate, sign
from parking import SHAPES
from CitySaloon import city_saloon
from CitySaloon.road_finish import BUMPER_HEIGHT, MIRROR_HEIGHT, RoadSaloon, WHEEL_Z


SCALE = (1., .94, .906, .915, .89)
TRACK = .680
# Design colours for today's streets, chosen from new-car colour shares in
# README.md (grey, white, black, blue lead; red is rarer). Order follows SHAPES.
FINISHES = ('e4e6e3', '22272c', 'b4bdc7', '7b8289', 'dcdfdb')
SECOND_HATCH = '2f4f78'   # blue, dark roof kept from the shared hatch body
CITY_SALOON = 'brick'     # muted dark red from CitySaloon.PALETTE
WHEELS = ('wheelFL', 'wheelFR', 'wheelRL', 'wheelRR')
LIGHTS = ('front', 'stop', 'turnL', 'turnR')


def details():
    """Small atlas for the moving models. No touches to the static fleet."""
    out = Image.new('RGB', (1024,1024), '#141a20')
    cells = {}

    def put(key,x,y,w,h,image):
        tile = image.resize((w,h), Image.Resampling.LANCZOS)
        border = np.pad(np.asarray(tile), ((6,6),(6,6),(0,0)), mode='edge')
        out.paste(Image.fromarray(border), (x-6,y-6))
        cells[key] = np.array([[x,1024-y-h],[x+w,1024-y]])/1024

    for i in range(4):
        x = i*256+8
        put(f'rim{i}',x,8,240,240,disk(i))
        put(f'lamp{i}',x,264,240,114,lens(i>=2,i%2))
        put(f'grille{i}' if i<2 else f'sign{i-2}',x,393,240,96,grille(i) if i<2 else sign(i-2))
    for i in range(len(SCALE)+1):
        put(f'plate{i}', 8+(i%3)*340, 510+(i//3)*92, 322, 72, plate(68+i))
    # A wide white tile lets the wheel rubber and painted hub share one draw.
    put('white',370,715,284,283,Image.new('RGB',(1,1),'white'))
    return cells, out


class Motor(Coach):
    """Model geometry is authored once at neutral pose with hubs at the origin."""
    def __init__(self,index,cells):
        bay = SimpleNamespace(model=SHAPES[index],xz=(0.,0.),y=0.,
                              normal=np.eye(3),frame=np.eye(2))
        super().__init__(bay,index,cells,defaultdict(Mesh))
        self.paint = color(FINISHES[index])
        self.roof = color('232a35') if self.hatch or self.suv else self.paint
        self.scale = SCALE[index]
        self.driver_skin = color(('c99372','a06946','edb995','c58b6e','9b6246')[index])
        self.coat = color(('345464','63424e','594933','263441','647261')[index])
        self.hair = color(('39271d','171b1d','574c43','95563a','392b25')[index])

    def grid(self,points,hint,rgb=255,key='Paint',cell=None,uv=None):
        # Combine coloured trim and upholstery with patterned details.
        if key == 'Trim':
            cell = 'white'
            uv = np.broadcast_to([.5,.5],(*np.shape(points)[:2],2))
        if key == 'Glass':
            rgb = list(rgb)
            rgb[3] = round(.68*rgb[3])
        super().grid(points,hint,rgb,key,cell,uv)

    def cloth(self,rows,swatch,n=9):
        # Tailored horizontal sections. Each row gives a centre and two radii.
        ts = np.linspace(0,math.tau,n+1)
        normal = np.stack((np.cos(ts),np.zeros_like(ts),np.sin(ts)),axis=-1)
        pts = [[x,y,z]+normal*[rx,0,rz] for x,y,z,rx,rz in rows]
        self.grid(pts,normal,swatch,'Trim')

    def tube(self,start,end,r0,r1,swatch,n=7):
        d = np.subtract(end,start)
        d /= np.linalg.norm(d)
        a = np.cross([0,1,0],d)
        if np.linalg.norm(a) < 1.e-5:
            a = np.cross([0,0,1],d)
        a /= np.linalg.norm(a)
        b = np.cross(d,a)
        angles = np.linspace(0,math.tau,n+1)[:,None]
        normals = np.cos(angles)*a + np.sin(angles)*b
        self.grid([start+normals*r0,end+normals*r1],normals,swatch,'Trim')

    def person(self,driving=True):
        """Adults seated in the existing driver's seat and optional passenger seat."""
        x = self.m.track*(-.52 if driving else .52)
        z = .146 if driving else .122
        y = self.belt + .50*(self.m.roof-self.belt) - .012
        top = self.coat if driving else color('8b7165')
        skin = self.driver_skin if driving else color('d49c7c')
        hair = self.hair if driving else color('3b3029')
        neck = y-.123
        self.cloth([(x,self.belt-.016,z+.065,.146,.115),
                    (x,neck-.042,z+.02,.201,.103),
                    (x,neck,z,.184,.088),
                    (x,neck+.032,z,.072,.066)],top)
        self.tube((x,neck-.004,z),(x,neck+.09,z+.024),.061,.051,skin)
        # Chin, cheekbones, brow, and a hairline which wraps under the ears.
        self.cloth([(x,y-.102,z+.068,.039,.040),
                    (x,y-.072,z+.042,.070,.079),
                    (x,y-.023,z+.020,.090,.106),
                    (x,y+.057,z+.014,.086,.105),
                    (x,y+.105,z+.008,.065,.076),
                    (x,y+.118,z,.001,.001)],skin,10)
        self.cloth([(x,y-.059,z-.018,.074,.066),
                    (x,y+.031,z-.012,.095,.098),
                    (x,y+.074,z+.017,.098,.116),
                    (x,y+.119,z+.02,.061,.075),
                    (x,y+.136,z+.014,.001,.001)],hair,10)
        self.cloth([(x,y-.027,z+.123,.017,.017),
                    (x,y+.017,z+.117,.007,.007)],skin,5)
        for s in (-1,1):
            self.bar((x+s*.019,y+.026,z+.125),(x+s*.054,y+.027,z+.111),
                     (0,.003,0),(0,0,.004),hair,'Trim')
            self.bar((x+s*.023,y+.013,z+.124),(x+s*.044,y+.014,z+.117),
                     (0,.003,0),(0,0,.003),self.black,'Trim')
            self.bar((x,y-.054,z+.122),(x+s*.028,y-.052,z+.115),
                     (0,.0025,0),(0,0,.003),color('78443c'),'Trim')
            self.tube((x+s*.086,y-.036,z+.005),(x+s*.086,y-.002,z+.004),
                      .013,.016,skin,6)
            elbow = np.array([x+s*.184,self.belt+.016,z+.18])
            self.tube((x+s*.14,neck-.02,z+.031),elbow,.063,.054,top)
            if driving:
                hand = np.array([x+s*.154,self.belt+.108,self.front-.456])
                sleeve = mix(elbow,hand,.79)
                self.tube(elbow,sleeve,.055,.038,top)
                self.tube(sleeve,hand,.031,.039,skin)
                self.tube(hand,hand+[0,.012,.037],.039,.001,skin)
        # Broad shoulder strap. The lower anchor sits inside the window line.
        self.bar((x-.13,neck+.016,z+.103),(x+.083,self.belt,z+.173),
                 (.017,.011,0),(0,0,.007),color('262728'),'Trim')

    def running_lights(self):
        # These luminous strips have their own batches. The rest of each
        # projector, chrome surround and reflector stays with the body.
        for s in (-1,1):
            turn = 'turnL' if s<0 else 'turnR'
            for e in (-1,1):
                fore = e == 1
                sport = self.saloon or self.suv
                base = (.452 if sport else .413) if fore else (.63 if self.van else .417)
                edge = .835 if fore else .85

                def housing(u,v):
                    t = mix(base,edge,u)+.021*(v-.5)
                    low = (.607 if fore else .683) + (.088 if fore else -.013)*u
                    high = (.876 if fore else .904) + .044*u
                    if self.van and not fore:
                        low, high = .319, .942
                    if self.saloon:
                        low += .043
                    return self.cap(e,s*t,mix(low,high,v),.036)

                hint = [s*.6,0,e]
                if fore:
                    h = .129 if sport else .881
                    self.skin(housing,(.041,.16,.4,.62,.745),(h-.048,h+.048),hint,
                              color('e9f3fa'),'front')
                    # Layer the darker chrome cups behind a cooler projector.
                    for u,tones in ((.264,('364553','b1b5b8','525e68','435260','9da6b0')),
                                    (.584,('728393','c3cbd4','8c9eab','eef4fa','fefaf1'))):
                        points = []
                        for radius in (1.,.91,.80,.64,.001):
                            ring = []
                            for a in np.linspace(0,math.tau,13):
                                pt = housing(u+.109*radius*math.cos(a),.50+.224*radius*math.sin(a))
                                ring.append(np.add(pt,[0,0,.003*(1-radius)]))
                            points.append(ring)
                        shade = np.array([color(tone) for tone in tones])[:,None,:]
                        self.grid(points,hint,shade,'front')
                    self.skin(housing,(.785,.87,.95),(.309,.67),hint,color('ff9b27'),turn)
                else:
                    for high in ((.741,) if sport else (.741,.421)):
                        self.skin(housing,(.044,.16,.4,.62,.84,.945),(high-.062,high+.062),
                                  hint,color('f4362b'),'stop')
                    self.skin(housing,(.697,.78,.92),(.14,.298),hint,color('ffa93c'),turn)
            # Repeater in the door mirror.
            x = s*(self.w+.074)
            z = self.front-.26
            y = self.top(z)+.077
            self.grid([[(x,y+v,z+u) for u in (-.061,.071)] for v in (-.015,-.005)],
                      [s,0,0],color('ffa936'),turn)
        if self.hatch or self.estate or self.suv:
            y = self.m.roof-.077
            z = self.rtop-.161
        else:
            _,y,z = self.opening(0,.894)
            y += self.crown
            z -= .019
        self.grid([[(x,y+v,z) for x in (-.197,.197)] for v in (-.01,.01)],
                  [0,.17,-1],color('f5261c'),'stop')

    def batch(self,name,source,kind):
        b = source.export(kind,self.index)
        b.update(name=name,part=f'm{self.index}')
        b['positions'] *= self.scale
        if kind == 'Inserts':
            b.update(texture='Traffic/Details',smoothness=.397,metallic=.125)
        if name in LIGHTS:
            b.update(mode='unlit',metallic=0,smoothness=0)
        return b

    def export(self):
        self.shell()
        self.person()
        if self.saloon or self.estate:
            self.person(False)
        self.running_lights()
        for key in ('Paint','Inserts','Glass'):
            yield self.batch(key,self.group[key],key)
        for key in LIGHTS:
            yield self.batch(key,self.group[key],'Trim')
        for i,key in enumerate(WHEELS):
            m = self.m
            x = m.track*(-1 if i%2==0 else 1)
            z = m.axle*(1 if i<2 else -1)
            self.bay.hubs = {(x,z):m.wheel}
            self.origin = np.array([-x,-m.wheel,-z])
            self.group = defaultdict(Mesh)
            self.wheels()
            yield self.batch(key,self.group['Inserts'],'Inserts')


def contact():
    # The same UV footprint serves every model. The runtime scales X and Z
    # by the actual half-track and half-wheelbase and projects Y onto PG01.
    u,v = np.meshgrid([0,.17,.226,.5,.774,.83,1],[0,.17,.27,.36,.5,.64,.73,.83,1])
    points = np.stack(((u-.5)/.282,np.zeros_like(u),(v-.5)/.234),axis=-1)
    mesh = Mesh()
    mesh.patch(points,[0,1,0],255,np.stack((u,v),axis=-1))
    result = mesh.export('Contact',0)
    result.update(name='contact',part='shadow')
    return result


def moving_saloon(cells):
    body = RoadSaloon(CITY_SALOON).build()
    # Use the existing seated figure in the original left-hand seat and trim
    # batch. The driver geometry is emitted directly in the saloon's metres.
    occupant = Motor(1, cells)
    occupant.group = body.group
    occupant.m = replace(occupant.m, track=city_saloon.TRACK, roof=city_saloon.ROOF)
    occupant.belt = city_saloon.BELT
    occupant.front = WHEEL_Z + .456
    occupant.coat = color('394e57')
    occupant.person()
    batches = city_saloon.mesh_batches(body)
    glass = next(batch for batch in batches if batch['name'] == 'Glass')
    glass['colors'][:, 3] = 102   # Same transmission as the other moving cars.
    return batches


def generate():
    cells, image = details()
    meshes = []
    for i,m in enumerate(SHAPES):
        batches = list(Motor(i,cells).export())
        count = sum(len(b['indices']) for b in batches)
        # The repeaters have the widest X coordinates of each vehicle.
        indicator = next(b['positions'] for b in batches if b['name']=='turnR')
        mirror = indicator[indicator[:,0] == indicator[:,0].max(),1].mean()
        print(f'{m.style:<10} {count+96:,} triangles, axle {m.axle*SCALE[i]:.6f}, '
              f'radius {m.wheel*SCALE[i]:.6f}, mirror {mirror:.3f}')
        meshes.extend(batches)
    # Two road slots use a hatch. Keep wheels, lamps and glass shared,
    # replacing only the bodywork, occupants and plate of the second car.
    second = Motor(0,cells)
    second.serial = 5
    second.paint = color(SECOND_HATCH)
    second.coat = color('87432a')
    second.driver_skin = color('d09a78')
    second.hair = color('664637')
    for b in second.export():
        if b['name'] in ('Paint','Inserts'):
            b['part'] = 'hatchTrim'
            meshes.append(b)
    meshes.append(contact())
    saloon = moving_saloon(cells)
    count = sum(len(b['indices']) for b in saloon)
    print(f'city saloon {count+96:,} triangles, axle {city_saloon.AXLE:.6f}, '
          f'radius {city_saloon.TYRE_R:.6f}, mirror {MIRROR_HEIGHT:.3f}, bumper {BUMPER_HEIGHT:.3f}')
    meshes.extend(saloon)
    return meshes, image


if __name__ == '__main__':
    batches,atlas = generate()
    TRAFFIC.mkdir(exist_ok=True,parents=True)
    write_pack(TRAFFIC/'Motors.bytes',batches)
    atlas.save(TRAFFIC/'Details.png',compress_level=9)
