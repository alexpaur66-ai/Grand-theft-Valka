"""Fit covers, gullies, tar seams, leaves and verge wear to the street.

Locations are original set dressing. The surface triangles used to clip every
inlay come straight from the tyre mesh. This file never changes the terrain.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import math
from pathlib import Path
import random
import struct
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import shapely as sh
from shapely import LineString, Polygon

from buildings import Batch, Building, City
from geometry import RES, elevation, samples, write_pack
from markings import PavedFaces, Strips, ZEBRA_LENGTH, markings
from surfaces import layer, make_layers

TILE = 384
GUTTER = 8
W = 4 * TILE
STEEL = 'Ironwork.png'
PACK = 'Details.bytes'
NA_KONVARCE_GARAGE = '35184538896345'


def cover(d, i):
    """Two patterns of ribbed cast iron, modelled in elevation."""
    tone = '#655a4f' if i == 1 else '#585857'

    def rim(radius, col, dy=0):
        d.ellipse((192-radius,192-radius+dy,192+radius,192+radius+dy), fill=col)

    for radius, col in [(180,'#282626'),(176,'#48423e'),(170,'#aaa191'),(166,'#6b6861'),
                        (161,'#1e1e20'),(154,'#272524'),(150,'#9e9689'),(146,tone),
                        (139,'#3b3533'),(136,tone)]:
        rim(radius,col)
    if i < 2:
        # Two concentric bands of raised bars, staggered to catch daylight.
        for n,r,size in ((38,119,23),(31,89,22),(23,61,18)):
            for k in range(n):
                a = (k+.5*(n%3))*math.tau/n
                x,y = 192+math.cos(a)*r,192+math.sin(a)*r
                a += i*.75
                u,v = math.cos(a)*size*.5, math.sin(a)*size*.5
                for dy, col, width in ((3,'#37312d',9),(-2,'#a29984',7),(1,'#757167',6)):
                    d.line((x-u,y-v+dy,x+u,y+v+dy), col, width)
    else:
        for y in range(-6,7):
            for x in range(-6,7):
                if 48 < math.hypot(x*20,y*20) < 125:
                    u,v=192+x*20,192+y*20
                    for offset,col in ((2,'#312e2b'),(-2,'#a09580'),(0,'#77746b')):
                        t=v+offset
                        d.polygon(((u-8,t),(u,t+7),(u+8,t),(u,t-7)),col)
    rim(49, '#2c2b28')
    rim(46, '#a29986', -1)
    rim(43, tone)
    font = ImageFont.truetype(str(RES.parent/'Hud/BarlowCondensed-SemiBold.ttf'),26)
    d.text((192,194),'PRAHA',font=font,anchor='mm',fill='#383433')
    d.text((192,192),'PRAHA',font=font,anchor='mm',fill='#c4bba4')
    for sign in (-1,1):
        u=192+sign*115
        d.rounded_rectangle((u-13,175,u+13,209),4,fill='#858073')
        d.rounded_rectangle((u-10,177,u+10,205),3,fill='#24211d')


def drain(d, i):
    for r, col in [(12,'#232325'),(17,'#aaa394'),(21,'#635f56'),(33,'#4c4841'),
                   (38,'#252321'),(46,'#877f73')]:
        d.rounded_rectangle((r,r,384-r,384-r),9,fill=col)
    for x in (29,355):
        for y in (29,355):
            d.ellipse((x-6,y-6,x+6,y+6),fill='#413e39',outline='#b6b0a1',width=2)
    # Some slots are slightly clogged, with rust along the lower edge.
    for k in range(8):
        y=56+35*k
        for side in range(2):
            x=58+143*side
            for dy,color in ((-3,'#b7ae9c'),(2,'#403832'),(0,'#201e1c')):
                d.rounded_rectangle((x,y+dy,x+125,y+20+dy),6,fill=color)
            if (k+side+i)%3==0:
                d.line((x+5,y+17,x+49,y+17),'#62523b',3)


def crack(d, i, rng):
    def running(x,y,angle,n,width):
        pts=[(x,y)]
        for _ in range(n):
            a=angle+rng.uniform(-.71,.71)
            x+=math.cos(a)*rng.uniform(8,21)
            y+=math.sin(a)*rng.uniform(12,19)
            if not (12<x<372 and 12<y<372):
                break
            pts.append((x,y))
        if len(pts)>2:
            d.line(pts,'#69665f',width+2)
            d.line(pts,'#3c3938' if i%2==0 else '#343333',width,joint='curve')
            d.line(pts,'#252424',max(1,width//3))
        return pts
    if i<7:
        pts=running(rng.uniform(140,220),13,math.pi/2,34,8)
        for k in (4,11,17,22):
            if k<len(pts):
                running(*pts[k],rng.choice([.24,2.77]),rng.randrange(4,13),4)
    else:
        # Resurfaced rectangle with a hand-tarred perimeter.
        ring=[]
        for x,y,dx,dy in ((35,28,1,0),(347,28,0,1),(347,346,-1,0),(35,346,0,-1)):
            for _ in range(15):
                ring.append((x+rng.uniform(-4,4),y+rng.uniform(-4,4)))
                x+=dx*21
                y+=dy*21
        d.polygon(ring,'#545457' if i==7 else '#49494a')
        d.line(ring+[ring[0]],'#383738',5,joint='curve')
        d.line(ring+[ring[0]],'#2f2f2f',2)


def leaves(d, i, rng):
    colors=['#8b6a36','#ba822b','#b59653','#843f26','#926634','#968346','#a39a57']
    for _ in range(rng.randrange(13,35)):
        x,y=rng.uniform(32,352),rng.uniform(27,357)
        radius=rng.uniform(4,18)
        angle=rng.uniform(0,math.tau)
        a,b=radius*math.cos(angle),radius*math.sin(angle)
        def at(u,v):
            return x+u*a-v*b,y+u*b+v*a
        pts=[at(u,v) for u,v in ((-1,0),(-.55,-.55),(-.34,-.27),(.05,-.67),(.25,-.4),
                                  (1.2,0),(.34,.25),(.17,.7),(-.21,.34),(-.38,.63))]
        d.polygon([(u+1.3,v+1.8) for u,v in pts],'#493e2d')
        d.polygon(pts,rng.choice(colors))
        d.line([at(-1.2,0),at(.75,0)],'#d4aa5a',1)
        if radius>13:
            d.polygon([at(-.8,.05),at(.05,.5),at(.8,0)],'#83532c')


def atlas(directory):
    rng,noise=random.Random(1948),np.random.default_rng(1948)
    art=Image.new('RGBA',(W,W),(68,64,60,0))
    for i in range(16):
        canvas=Image.new('RGBA',(TILE,TILE),(68,64,60,0))
        d=ImageDraw.Draw(canvas)
        if i<3:
            cover(d,i)
        elif i==3:
            drain(d,i)
        elif i<=8:
            crack(d,i,rng)
        else:
            leaves(d,i,rng)
        # Neutral grain from casting sand and exposed aggregate.
        a=np.array(canvas)
        coarse=noise.normal(0,4,(24,24)).repeat(16,0).repeat(16,1)
        fine=noise.normal(0,13 if i<9 else 7,(TILE,TILE))
        v=a[:,:,:3].astype(float)+(coarse+fine)[:,:,None]
        a[:,:,:3]=np.where(a[:,:,3,None]>0,np.clip(v,0,255),a[:,:,:3])
        art.paste(Image.fromarray(a),(TILE*(i%4),TILE*(i//4)))
    art.save(directory/STEEL,compress_level=8)


def pavement(kinds=(0, 1), bounds=None):
    groups=[]
    with gzip.open(RES/'Ground.bytes','rb') as stream:
        magic,n,_=struct.unpack('<4sII',stream.read(12))
        if magic!=b'PG01':
            raise ValueError('Ground format')
        for _ in range(n):
            kind,size=struct.unpack('<BI',stream.read(5))
            tri=np.frombuffer(stream.read(size*36),dtype='<f4').reshape(-1,3,3)
            if kind not in kinds:
                continue
            if bounds is not None:
                x0, z0, x1, z1 = bounds
                x, z = tri[:, :, 0], tri[:, :, 2]
                keep = ((x.max(1) >= x0) & (x.min(1) <= x1) &
                        (z.max(1) >= z0) & (z.min(1) <= z1))
                tri = tri[keep]
            groups.append((kind,tri))
    return PavedFaces(groups,kinds)


def scatter():
    layers=make_layers()
    road=sh.set_precision(layers['road'],0)
    original=sh.set_precision(make_layers(include_extensions=False)['road'],0)
    rails,paint=markings(layers['road'])
    reserved=sh.STRtree([*rails.shapes,*paint.shapes])
    path=LineString(samples()[:,[1,3]])
    context=path.buffer(47)
    sh.prepare(road)
    sh.prepare(context)
    sh.prepare(layers['asphalt'])
    rng=random.Random(1976)
    strips=Strips()
    # A small planar grid prevents overlapping inlays before they are clipped.
    used={}
    def lay(center,axis,width,length,tile,tag,zone=None):
        other=np.array([axis[1],-axis[0]])
        p,q=axis*(length*.5),other*(width*.5)
        shape=Polygon([center-p-q,center-p+q,center+p+q,center+p-q])
        if not sh.contains(road,shape) or reserved.query(shape,predicate='intersects').size:
            return
        if zone is not None and not zone.contains(shape):
            return
        if tag=='patch' and not sh.contains(layers['asphalt'],shape):
            return
        x,z=np.floor(center/5).astype(int)
        for u in range(x-1,x+2):
            for v in range(z-1,z+2):
                if any(o.intersects(shape) for o in used.get((u,v),())):
                    return
        used.setdefault((x,z),[]).append(shape)
        span=(TILE-2*GUTTER)/W
        strips.add(shape,center,other*span/width,axis*span/length,
                   (tile%4+.5)/4,1-(tile//4+.5)/4,tag)

    def gutters(paving,area,rng,spacing,zone=None):
        # Clockwise outer rings and anticlockwise holes put the gutter to the right.
        parts=sh.get_rings(sh.get_parts(sh.orient_polygons(paving,exterior_cw=True)))
        for ring in parts:
            length=ring.length
            if length<3 or not area.intersects(ring):
                continue
            s=rng.uniform(.9,3.4)
            next_drain=s+rng.uniform(0,9)
            while s<length-.6:
                pt=ring.interpolate(s)
                if area.contains(pt):
                    a=np.array(ring.interpolate(s+.44).coords[0])-np.array(ring.interpolate(s-.44).coords[0])
                    size=np.linalg.norm(a)
                    if size>.82:
                        axis=a/size
                        inward=np.array([axis[1],-axis[0]])
                        mid=np.array(pt.coords[0])
                        if s>=next_drain:
                            lay(mid+.266*inward,axis,.39,.59,3,'drain',zone)
                            next_drain=s+rng.uniform(22,46)
                        elif rng.random()<.51:
                            w=rng.uniform(.15,.56)
                            lay(mid+(w*.52+rng.uniform(.03,.38))*inward,axis,w,
                                rng.uniform(.49,1.09),rng.randrange(9,16),'leaves',zone)
                        else:
                            lay(mid+rng.uniform(.88,1.98)*inward,axis,rng.uniform(.51,1.53),
                                rng.uniform(.68,2.46),rng.randrange(4,9),'patch',zone)
                s+=rng.uniform(*spacing)

    def covers(line,rng,zone=None):
        # Stagger the covers across the roadway.
        for s in np.arange(8,line.length-1,24):
            c=min(s+rng.uniform(-5,5),line.length-.5)
            a=np.array(line.interpolate(c+.5).coords[0])-np.array(line.interpolate(c-.5).coords[0])
            a/=np.linalg.norm(a)
            mid=np.array(line.interpolate(c).coords[0])+rng.uniform(-1.75,1.75)*np.array([a[1],-a[0]])
            t=rng.uniform(0,math.tau)
            w=rng.uniform(.64,.76)
            lay(mid,np.array([math.cos(t),math.sin(t)]),w,w,rng.randrange(3),'lid',zone)

    # Keep the original chainages and random sequence against the new paving.
    gutters(original,context,rng,(1.14,4.79))
    covers(path,rng)
    original_count=len(strips.labels)

    terminal=layer('terminal')
    station=sh.box(-5,-430,180,-290)
    hill=sh.box(-35,-2155,60,-1965)
    # Reserve the spaces between zebra bars and between the tram rails too.
    gaps=[LineString(f['xz']).buffer(ZEBRA_LENGTH/2+.24) for f in terminal['crossing']]
    gaps.extend(LineString(f['xz']).buffer(1.43) for f in terminal['track'])
    zone=sh.union(station,hill).difference(sh.union_all(gaps))
    area=zone.difference(context.intersection(original.buffer(.05)))
    sh.prepare(zone)
    sh.prepare(area)
    rng=random.Random(3847)
    gutters(road,area,rng,(3.4,8.2),zone)
    spur,=terminal['south']
    ways=[f for f in terminal['street'] if f['access']!='private']
    ways.extend(f for f in layer('roads')['features'] if f['id']==spur['id'])
    for f in [*ways,spur]:
        for line in sh.get_parts(LineString(f['xz']).intersection(area)):
            covers(line,rng,zone)
    print('Extension street details',dict(Counter(strips.labels[original_count:])))
    print('Fitted street details',dict(Counter(strips.labels)))
    return strips


def wear_strip(origin, across, along, length, stations, drift, half, width):
    rows = (origin + (length*stations)[:, None, None]*along +
            (drift[:, None]+half[:, None]*np.array([-1, 0, 1]))[:, :, None]*across)
    strips = Strips()
    for a, b in zip(rows[:-1], rows[1:]):
        for col in (0, 1):
            shape = Polygon((a[col], b[col], b[col+1], a[col+1]))
            strips.add(shape, origin, across/width, along/length, .5, 0., 'garage wear')
    return strips


def garage_treads():
    """Four short wear marks on grass, inferred only at the two garage sills.

    Way 166807513 is tagged garage. The nearby service branch is mapped, but
    no mapped drive connects it to these doors. The marks stop in the verge.
    """
    city = City()
    index, (record, shape) = next((i, (record, shape))
                                  for i, (record, shape) in enumerate(city.parcels)
                                  if record['id'] == NA_KONVARCE_GARAGE)
    house = Building(record, shape, city.parts[index], city, defaultdict(Batch))
    if not house.mapped_garage or not house.bank_sills:
        raise ValueError('Check the mapped Na Konvářce garage and its bank sills')
    descriptors = house.descriptors()
    face, grade, direction = next(spec for spec in descriptors if spec[0] is house.primary)
    bays = [bay for bay in house.bays(face, grade, direction, house.base, house.eaves)
            if bay.entry == 'garage']
    if len(bays) != 2:
        raise ValueError('Expected the two Na Konvářce garage openings')
    across, along = np.array([face.tx, face.tz]), np.array([face.tz, -face.tx])
    patterns = ((2.20, 1.), (2.03, .95), (1.64, .75), (1.52, .64))
    for i, (bay, side) in enumerate((bay, side) for bay in bays for side in (-1, 1)):
        length, strength = patterns[i]
        rng = np.random.default_rng(216400+i)
        origin = np.array(face.xz(bay.center+side*.74, .225))
        stations = np.linspace(0, 1, 8)
        drift = rng.uniform(-.026, .026, len(stations))
        half = rng.uniform(.097, .127, len(stations))*(1-.64*stations**1.65)
        width = .34
        strips = wear_strip(origin, across, along, length, stations, drift, half, width)
        yield strips, stations, drift, half, width, strength


def junction_garage_wear():
    """Faint grass wear below the two shutters of mapped way 50215343."""
    # The Distance footprint (35184422304175) places the two shutters here.
    # This bank has no mapped driveway. Soften just the grass by the doors
    # and keep the whole mark away from the raised pavement.
    start, end = np.array([(40.577, -2095.712), (42.544, -2101.063)])
    edge = end-start
    across = edge/np.linalg.norm(edge)
    along = np.array([across[1], -across[0]])
    stations = np.array([0., .14, .29, .45, .64, .83, 1.])
    profile = np.array([.56, .88, 1., .94, .79, .59, .31])
    width = .70
    for bay, length, spread, strength, side in ((.25, 1.03, .26, .24, 1),
                                                (.75, 1.15, .29, .21, -1)):
        origin = start + bay*edge + .18*along
        drift = side*np.array([0., -.015, .009, .021, .002, -.012, -.021])
        half = spread*profile
        strips = wear_strip(origin, across, along, length, stations, drift, half, width)
        yield strips, stations, drift, half, width, strength


def verge_wear_rows(treads, fade_start=0.):
    treads = list(treads)
    if not treads:
        return []
    bounds = sh.union_all([shape for tread, *_ in treads for shape in tread.shapes]).bounds
    verge = pavement(kinds=(3,), bounds=bounds)
    patches = []
    for strips, stations, drift, half, width, strength in treads:
        p, _, uv = verge.project(strips, .006)
        x, y, z = p.reshape(-1, 3).astype(float).T
        across, along = uv.reshape(-1, 2).T
        off = (across-.5)*width - np.interp(along, stations, drift)
        middle = np.clip(1-abs(off)/np.interp(along, stations, half), 0, 1)
        wear = strength * middle * np.clip(1-along, 0, 1)**.65
        if fade_start:
            wear *= np.clip(along/fade_start, 0, 1)
        wear *= .85+.15*np.sin(10.3*x+9.1*z)**2
        # Match the underlying turf at each edge, and use the same Verge
        # material and UV scale. Only the worn centres are warmer and lighter.
        grass, earth = np.array([187,198,168]), np.array([255,121,71])
        shade = .964 + .028*np.sin(.58*x+1.6*np.cos(.36*z)) + .023*np.cos(1.11*z)
        colors = (grass + wear[:, None]*(earth-grass))*shade[:, None]
        normals = np.column_stack((elevation(x-.5,z)-elevation(x+.5,z), np.ones_like(x),
                                   elevation(x,z-.5)-elevation(x,z+.5)))
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        patches.append(np.column_stack((x, y, z, normals, x/7.6, z/7.6, colors, np.full(len(x),255))))
    return patches


def garage_verge_wear():
    # Project each site in its own bounds so the order and vertices of the
    # original wear are retained when adding the second site to its batch.
    original = verge_wear_rows(garage_treads())
    junction = verge_wear_rows(junction_garage_wear(), fade_start=.2)
    rows = np.concatenate([*original, *junction])
    return dict(name='Na Konvářce garage verge wear', positions=rows[:,:3], normals=rows[:,3:6],
                uvs=rows[:,6:8], colors=rows[:,8:].clip(0,255).astype('u1'),
                indices=np.arange(len(rows)), texture='Smichov/Verge', smoothness=.13)


def bake(directory):
    atlas(directory)
    strips=scatter()
    # Follow every grade change and preserve lane paint, rails and tyre contact.
    p,n,uv=pavement().project(strips,.006)
    if not (np.all(uv>=0) and np.all(uv<=1)):
        raise ValueError('Detail atlas outside [0,1]')
    tile=np.floor(p[:,:,[0,2]].mean(axis=1)/192).astype(int)
    key=tile[:,0]*100+tile[:,1]
    batches=[]
    for k in np.unique(key):
        take=key==k
        stream=np.column_stack([p[take].reshape(-1,3),np.repeat(n[take],3,axis=0),uv[take].reshape(-1,2)])
        rows,idx=np.unique(stream.astype('<f4'),axis=0,return_inverse=True)
        batches.append(dict(name=f'Inlays {k}',positions=rows[:,:3],normals=rows[:,3:6],
            uvs=rows[:,6:],indices=idx.ravel(),texture='Smichov/Ironwork',mode='cutout',
            smoothness=.33,metallic=.16))
    batches.append(garage_verge_wear())
    write_pack(directory/PACK,batches)


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check',action='store_true')
    if cli.parse_args().check:
        with TemporaryDirectory() as temp:
            target=Path(temp)
            bake(target)
            for key in (PACK,STEEL):
                if not (target/key).read_bytes()==(RES/key).read_bytes():
                    raise SystemExit(f'Out of date: {key}')
            print('Both street detail assets match.')
    else:
        bake(RES)
