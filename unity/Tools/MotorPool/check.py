"""Validate the installed motor pool without editing resources or the parked fleet."""
import gzip
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from bake import (CITY_SALOON, FINISHES, LIGHTS, SCALE, SECOND_HATCH, SHAPES, TRACK, TRAFFIC,
                  WHEELS, generate, write_pack)
from CitySaloon import city_saloon


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_files(batches, image):
    with tempfile.TemporaryDirectory() as d:
        fresh = Path(d)/'Motors.bytes'
        write_pack(fresh, batches)
        require(gzip.decompress(fresh.read_bytes()) ==
                gzip.decompress((TRAFFIC/'Motors.bytes').read_bytes()), 'Stale traffic meshes')
    with Image.open(TRAFFIC/'Details.png') as baked:
        require(np.array_equal(np.asarray(image),np.asarray(baked)), 'Stale traffic atlas')


def check_wheel(points, radius, axle):
    # A full turn around X sweeps each vertex through a circle in YZ. At
    # steer angle a the largest lateral excursion is |x| cos a + r sin a.
    x = np.abs(points[:,0])
    r = np.linalg.norm(points[:,1:],axis=1)
    require(abs(r.max()-radius) < 1e-6, 'Tyre radius mismatch')
    # Rim dish and tread have different depths along X.
    center = (points.max(axis=0)+points.min(axis=0))*.5
    require(np.max(abs(center[1:])) < 1.e-5 and abs(center[0]) < .003,
            'Wheel must be centred on its pivot')
    limit = np.radians(24)
    a = np.minimum(np.arctan2(r,x),limit)
    b = np.minimum(np.arctan2(x,r),limit)
    require(TRACK + np.max(x*np.cos(a)+r*np.sin(a)) <= .90, 'Wheel sweeps outside collision width')
    require(axle + np.max(x*np.sin(b)+r*np.cos(b)) <= 2.15, 'Wheel sweeps outside collision length')


def first_hit(mesh, eye, ray):
    """Nearest triangle along a camera ray in model space."""
    a,b,c = mesh['positions'][mesh['indices']].transpose(1,0,2)
    ab,ac = b-a,c-a
    normal = np.cross(ray,ac)
    det = np.sum(ab*normal,axis=1)
    inv = np.divide(1,det,out=np.zeros_like(det),where=np.abs(det)>1e-8)
    start = eye-a
    side = np.cross(start,ab)
    u = np.sum(start*normal,axis=1)*inv
    v = (side@ray)*inv
    t = np.sum(ac*side,axis=1)*inv
    depths = np.where((u>=0)&(v>=0)&(u+v<=1)&(t>0),t,np.inf)
    index = int(np.argmin(depths))
    return depths[index],index


def check_saloon_cabin(parts):
    glass = parts['Glass']
    require(np.all(glass['colors'][:,3] == 102), 'City saloon glazing obscures the cabin')
    for pose in ((-3.60,1.66,4.85),(-4.00,1.50,.63)):
        eye = np.array(pose)
        ray = np.array([-.355,1.12,.21])-eye
        window,_ = first_hit(glass,eye,ray)
        paint,_ = first_hit(parts['Paint'],eye,ray)
        trim = parts['Inserts']
        face,index = first_hit(trim,eye,ray)
        require(window < face < min(1.05,paint), 'Saloon driver hidden from street level')
        require(np.all(trim['colors'][trim['indices'][index],:3] == [160,105,70]),
                'The sight line through the saloon glass misses the driver')


def check_finishes(lookup):
    # The most common Paint colour of each template is its body finish.
    def body(batch):
        rows,counts = np.unique(batch['colors'][:,:3],axis=0,return_counts=True)
        return '%02x%02x%02x' % tuple(rows[np.argmax(counts)])
    want = {f'm{i}':hex_ for i,hex_ in enumerate(FINISHES)}
    want['m5'] = city_saloon.PALETTE[CITY_SALOON]
    want['hatchTrim'] = SECOND_HATCH
    for part,hex_ in want.items():
        require(body(lookup[part]['Paint']) == hex_, f'{part} body is not its present-day finish')
    require(len(set(want.values())) == len(want), 'Two road models share one finish')


def check_rigs(batches):
    lookup = {}
    for b in batches:
        face = b['positions'][b['indices']]
        a,c,d = face.transpose(1,0,2)
        area = np.cross(c-a,d-a)
        alignment = np.sum(area*b['normals'][b['indices']].sum(axis=1),axis=1)
        require(np.all(alignment>0), 'Reversed or collapsed geometry in '+b['name'])
        by_name = lookup.setdefault(b['part'],{})
        require(b['name'] not in by_name, 'Duplicate part name '+b['name'])
        by_name[b['name']] = b
    wheel_geometry = [(m.wheel*scale,m.axle*scale) for m,scale in zip(SHAPES,SCALE)]
    wheel_geometry.append((city_saloon.TYRE_R,city_saloon.AXLE))
    require(set(lookup)=={'shadow','hatchTrim',*[f'm{i}' for i in range(len(wheel_geometry))]},
            'Missing motor or contact template')
    shadow = lookup['shadow']['contact']
    require(shadow['texture']=='Car/Contact' and shadow['mode']=='glass', 'Missing contact decal')
    require(shadow['positions'].shape==(63,3) and len(shadow['indices'])==96,
            'Expected a 7 × 9 contact mesh')
    require(set(lookup['hatchTrim'])=={'Paint','Inserts'}, 'Unexpected hatch trim override')
    for i,(radius,axle) in enumerate(wheel_geometry):
        parts = lookup[f'm{i}']
        if i==0:
            for name,replacement in lookup['hatchTrim'].items():
                require(parts[name]['texture']==replacement['texture'] and
                        parts[name]['mode']==replacement['mode'], 'Replacement material mismatch')
        for variant in (parts, parts|lookup['hatchTrim']) if i==0 else (parts,):
            require(set(variant)=={'Paint','Inserts','Glass',*LIGHTS,*WHEELS}, 'Incorrect part names')
            triangles = sum(len(b['indices']) for b in variant.values())+len(shadow['indices'])
            require(len(variant)+1 <= 12 and triangles <= 9000, 'Vehicle exceeds renderer or triangle budget')
            require(variant['Glass']['mode']=='glass', 'Opaque windscreen')
            for name,batch in variant.items():
                p = batch['positions']
                if name in WHEELS:
                    check_wheel(p,radius,axle)
                else:
                    require(max(abs(p[:,0])) <= .9 and
                            max(abs(p[:,2])) <= 2.15, 'Body exceeds approved dimensions')
                if name in LIGHTS:
                    require(batch['mode']=='unlit', 'Lamp must work independently of direct sun')
                if name=='front':
                    require(p[:,2].min()>0, 'Headlamp behind driver')
                if name=='stop':
                    require(p[:,2].max()<0, 'Brake lamp in front of driver')
                if name in ('turnL','turnR'):
                    side = -1 if name=='turnL' else 1
                    require(np.all(side*p[:,0]>0) and p[:,2].min() < 0 < p[:,2].max(),
                            'Turn signal missing or on wrong side')
    check_saloon_cabin(lookup['m5'])
    check_finishes(lookup)


if __name__=='__main__':
    parts,atlas = generate()
    check_rigs(parts)
    check_files(parts,atlas)
    print('PASS  six road models, alternative hatch trim, all hubs, lamp directions and installed payloads')
