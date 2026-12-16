"""Validate the installed motor pool without editing resources or the parked fleet."""
import gzip
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from bake import LIGHTS, SCALE, SHAPES, TRACK, TRAFFIC, WHEELS, generate, write_pack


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
    require(set(lookup)=={'shadow','hatchTrim',*[f'm{i}' for i in range(len(SHAPES))]},
            'Missing motor or contact template')
    shadow = lookup['shadow']['contact']
    require(shadow['texture']=='Car/Contact' and shadow['mode']=='glass', 'Missing contact decal')
    require(shadow['positions'].shape==(63,3) and len(shadow['indices'])==96,
            'Expected a 7 × 9 contact mesh')
    require(set(lookup['hatchTrim'])=={'Paint','Inserts'}, 'Unexpected hatch trim override')
    for i,m in enumerate(SHAPES):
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
                    check_wheel(p,m.wheel*SCALE[i],m.axle*SCALE[i])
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


if __name__=='__main__':
    parts,atlas = generate()
    check_rigs(parts)
    check_files(parts,atlas)
    print('PASS  five road models, alternative hatch trim, all hubs, lamp directions and installed payloads')
