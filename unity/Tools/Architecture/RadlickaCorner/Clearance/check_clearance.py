"""From repository root. Audit the in-game RadlickaCorner shell and installed fleet. Read only."""
import csv, gzip, hashlib, json, math, struct, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import shapely as sh

tools = Path('unity/Tools').resolve()
sys.path[:0] = [str(tools/'Architecture/RadlickaCorner'),str(tools/'Fleet'),str(tools/'Architecture')]
import check_corner as cc
import parking as f
from street import wall_boxes
from coach import Coach, Mesh

def mesh(path):
    with gzip.open(path) as stream:
        magic, size = struct.unpack('<4sI', stream.read(8))
        assert magic == b'PD01'
        for b in json.loads(stream.read(size))['batches']:
            n = b['nv']
            xyz = np.frombuffer(stream.read(12*n),'<f4').reshape(-1,3)
            stream.read((12+8*b['hasUV']+4*b['hasColor'])*n)
            idx = np.frombuffer(stream.read(4*b['ni']),'<u4').reshape(-1,3)
            yield b, xyz, idx

def ground():
    with gzip.open(f.RES/'Ground.bytes') as stream:
        magic, n, count = struct.unpack('<4sII', stream.read(12))
        assert magic == b'PG01'
        sites = {}
        film=[]
        for i in range(n):
            kind, k = struct.unpack('<BI',stream.read(5))
            xyz=np.frombuffer(stream.read(36*k),'<f4').reshape(-1,3,3)
            t=xyz[:,:,(0,2)]
            mask=np.all((t.min(1)<=pos+10)&(t.max(1)>=pos-10),axis=1)
            if mask.any(): sites.setdefault(kind,[]).extend(t[mask])
            if kind==0 and mask.any(): film.extend(xyz[mask])
        return np.array(film,dtype=float), {k:sh.union_all(sh.polygons(v)) for k,v in sites.items()},np.frombuffer(stream.read(),'<f4').reshape(count,5)

def projection(t):
    return sh.convex_hull(sh.multipoints(t[:,:,(0,2)]))

def report(label,ref,p):
    if isinstance(p,np.ndarray): p=p[sh.distance(ref,p).argmin()]
    line=sh.shortest_line(ref,p)
    print(f'{label:39s} {line.length:.5f} m  {sh.to_wkt(line,rounding_precision=4)}')
    return line.length

rows = json.loads(f.BOXFILE.read_text())
index = next(i for i,row in enumerate(rows) if row[:2] == [-192.801,-73.386])
row = rows[index]
pos=np.array(row[:2])
body=f.footprint(*row)
axis=f.axes(row[-1])
asphalt,street,boxes=ground()
assert (boxes==np.array(row,dtype='<f4')).all(1).sum()==1
kind = next(i for i,item in enumerate(f.SHAPES) if np.allclose(item.envelope,row[2:4]))
model=f.SHAPES[kind]
print(f'Fleet row {index} {model.style} {row}')
print('Whole parked vehicle on asphalt',street[0].covers(body))
assert street[0].covers(body)
report('parked bounds to pavement',body,street[2])
assert body.distance(street[0].boundary)>.04
vehicle=[]
mirrors=[]
for b,xyz,idx in mesh(f.RESOURCE/'Parked.bytes'):
    if b['texture']=='Car/Contact':continue
    loc=(xyz[:,(0,2)]-pos)@axis.T
    mask=(abs(loc)<=row[2:4]).all(1)
    if not mask.any(): continue
    assert (mask[idx].any(1)==mask[idx].all(1)).all()
    tri=idx[mask[idx].all(1)]
    vehicle.append(xyz[tri])
vehicle=np.concatenate(vehicle)

# Isolate complete stalks, mirrors and their indicator strips by generating
# the last six grids per side through the same Coach.doors. Match all
# float32 triangles byte-for-byte to the installed Parked asset.
road=f.Asphalt.__new__(f.Asphalt)
road.points=points=asphalt[:,:,(0,2)]
road.tree=sh.STRtree(sh.polygons(points))
heights=asphalt[:,:,1]
road.y0=heights[:,0]
road.grad=np.linalg.solve(points[:,1:]-points[:,:1],(heights[:,1:]-heights[:,:1])[:,:,None])[:,:,0]
bay=f.Bay(pos,row[-1],model,sh.LineString(f.samples()[:,(1,3)]).project(sh.Point(pos)),'spine',road)
assert bay.suspend()
class Probe(Coach):
    def grid(self,*args,**kwargs):
        self.parts.append((args,kwargs))
car=Probe(bay,index,{},defaultdict(Mesh))
for side in (-1,1):
    car.parts=[]
    car.doors(side)
    for args,kwargs in car.parts[-6:]:
        Coach.grid(car,*args,**kwargs)
for key,meshpart in car.group.items():
    frame=meshpart.export(key,bay.section)
    mirrors.append(frame['positions'][frame['indices']])
mirrors=np.concatenate(mirrors)
used={v.tobytes() for v in vehicle}
assert all(t.tobytes() in used for t in mirrors)
assert len(vehicle)==6244 and len(mirrors)==196
hull=sh.convex_hull(sh.multipoints(vehicle[:,:,(0,2)].reshape(-1,2)))
mirror=sh.convex_hull(sh.multipoints(mirrors[:,:,(0,2)].reshape(-1,2)))
assert body.covers(hull)
print('Vehicle triangles',len(vehicle),'including complete folded mirrors',len(mirrors),'vertical range',vehicle[:,:,1].min(),vehicle[:,:,1].max())
report('outermost vehicle to own box',hull,body.boundary)
city,house,shape,_,_=cc.drawn()
t=cc.new_triangles(house).astype('<f4')
spec=house.radlicka
edge=[sh.LineString([a,b]) for street_name,a,b in spec['edges']]
reach=cc.corner.SPEC['band_out']+.03+cc.TOLERANCE
circle=min(sh.distance(sh.Point(pos),e.offset_curve(-reach)) for e in edge)-math.hypot(*row[2:4])
print('Old circle bound',circle)
report('box to mapped building',body,shape)
report('box to 9cm offset line',body,np.array([e.offset_curve(-reach) for e in edge]))
wall=sh.union_all([f.footprint(*box) for box in wall_boxes(list(shape.exterior.coords)[:-1])])
real=sh.union_all([f.footprint(*box) for box in boxes if np.linalg.norm(box[:2]-pos)<sum(box[2:4])+9 and box[2]<.11])
assert report('box to mapped wall colliders',body,wall)>1.35
assert report('box to PG01 thin colliders',body,real)>1.35
report('box to all new projected triangles',body,projection(t))
report('whole body hull to all new triangles',hull,projection(t))
low=t[(t[:,:,1].min(1)<=vehicle[:,:,1].max())&(t[:,:,1].max(1)>=vehicle[:,:,1].min())]
lowproj=projection(low)
assert report('body hull to new car-height facade',hull,lowproj)>1.4
report('mirror span to car-height facade',mirror,lowproj)
# Check installed Houses geometry including any adjacent building at car height.
baked=[]
found=set()
for b,xyz,idx in mesh(f.RES/'Houses.bytes'):
    tr=xyz[idx]
    over=(tr[:,:,(0,2)].min(1)<=pos+10).all(1)&(tr[:,:,(0,2)].max(1)>=pos-10).all(1)
    floor=(tr[:,:,1].min(1)<=vehicle[:,:,1].max())&(tr[:,:,1].max(1)>=vehicle[:,:,1].min())
    if over.any(): found.update(v.tobytes() for v in tr[over])
    if (over&floor).any():baked.append(tr[over&floor])
bakedproj=projection(np.concatenate(baked))
near=(t[:,:,(0,2)].min(1)<=pos+10).all(1)&(t[:,:,(0,2)].max(1)>=pos-10).all(1)
a,b,c=t.transpose(1,0,2)
survives=np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-7
missing=[v for v in t[near&survives] if v.tobytes() not in found]
print('Nearby new triangles present in installed Houses',np.count_nonzero(near&survives)-len(missing),'of',np.count_nonzero(near&survives),'after degenerate culling')
assert not missing, 'Installed Houses differs from the fitted facade'
assert report('body hull to installed walls',hull,bakedproj) > 1.4
assert report('mirror span to installed walls',mirror,bakedproj) > 1.4
route=sh.LineString(f.samples()[:,(1,3)])
assert report('box to GT route centre',body,route) > 1.43
assert report('box to nearest other car',body,np.array([f.footprint(*q) for i,q in enumerate(rows) if i!=index])) > 0.94
crowd=[]
for r in csv.DictReader((f.RES.parent/'Crowd/Promenades.csv').open()):
    a,b=([float(r[f'x{i}']),float(r[f'z{i}'])] for i in range(2))
    crowd.append(sh.Point(a) if a==b else sh.LineString([a,b]))
assert report('box to nearest crowd centre path',body,np.array(crowd)) > 0.5
assert report('wall to nearest local crowd path',wall,np.array([line for line in crowd if line.distance(body)<15])) > 0.5
lanes=[]
for line in (f.RES.parent/'Traffic/Lanes.csv').read_text().splitlines()[1:]:
    if line.startswith('@'):lanes.append([])
    else:lanes[-1].append([float(q) for q in line.split(',')[:2]])
assert report('box to nearest lane centre',body,np.array([sh.LineString(l) for l in lanes if len(l)>1])) > 1.5
for u in (1.45,1.55,1.65,1.75,1.85):
    path=sh.LineString(np.array([[u,-4],[u,4]])@axis+pos)
    assert street[2].covers(path) and min(real.distance(path),body.distance(path)) > .40
    print(f'walk +{u:.2f}m',sh.to_wkt(path,rounding_precision=4), 'vehicle',round(body.distance(path),3),'wall',round(real.distance(path),3), 'surfaces',[(k,round(v.intersection(path).length,3)) for k,v in street.items()])
for p in [f.RES/'Houses.bytes',f.RES/'Ground.bytes',f.RESOURCE/'Parked.bytes']:
    print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
print("PASS")
