"""Generate road markings and recessed tram rail graphics, in metres.

The polygons are cut by the *same* triangles that support the tyres. Vertex
heights use the plane of the intersected face, including on steep sections.
Source geometry © OpenStreetMap contributors, ODbL 1.0. See markings-design.md.
"""
from collections import defaultdict
import math

import numpy as np
import shapely as sh
from shapely import LineString, Point, Polygon

from geometry import samples
from surfaces import layer, width


GAUGE = 1.435
# The horizontal texture coordinate in railMaterial describes .622 to .827 m.
# Its bright outer running head reaches half brightness at .744 - 1.15 / 55.
RAIL_WIDTH = .205
HEAD_EDGE = .744 - 1.15 / 55
RAIL_IN = GAUGE / 2 - (HEAD_EDGE - .622)
RAIL_OUT = RAIL_IN + RAIL_WIDTH
ZEBRA_LENGTH = 3.60
DASH_WIDTH = .135
DASH_LENGTH = 3.00
ANDEL_ZEBRA = 'route crossing 8'
ANDEL_PAINT = 'Andel zebra'


class Strips:
    """One polygon and two affine texture axes per piece, in the XZ plane."""
    def __init__(self):
        self.shapes = []
        self.uv = []
        self.labels = []

    def add(self, shape, a, across, along, u, v, label):
        if not shape.is_valid or shape.area < 1e-6:
            raise ValueError(f'Invalid strip {label}')
        self.shapes.append(shape)
        self.uv.append(((across[0],across[1],u-np.dot(a,across)),
                        (along[0],along[1],v-np.dot(a,along))))
        self.labels.append(label)

    def stripe(self, center, axis, w, length, label, phase):
        a,b = axis
        along = np.array([a,b])
        transverse = np.array([b,-a])
        p = along * (.5*length)
        q = transverse * (.5*w)
        self.add(Polygon([center-p-q,center-p+q,center+p+q,center+p-q]),center,
                 transverse/w,along/(8*w),.5,phase,label)

    def trim_overlaps(self):
        # At a turnout keep the continuous through rail. A crossing or a
        # shorter branch must not place a second coplanar surface over it.
        items = np.array(self.shapes,dtype=object)
        i,j = sh.STRtree(items).query(items,predicate='intersects')
        prior = defaultdict(list)
        for a,b in zip(i,j):
            if b<a and items[a].intersection(items[b]).area > 1e-9:
                prior[a].append(items[b])
        for a,cuts in prior.items():
            self.shapes[a] = items[a].difference(sh.union_all(cuts))


def tram_lines():
    # Tile seams can split a line into parts with endpoints up to 25 cm
    # apart. Join only endpoints. Preserve shared turnout vertices.
    rails = [*layer('tram')['features'], *layer('terminal')['track']]
    pieces = [np.array(f['xz'],dtype=float) for f in rails
              if not f['tunnel'] and not f['bridge']]
    ends = [(i,j) for i in range(len(pieces)) for j in (0,-1)]
    points = np.array([pieces[i][j] for i,j in ends])
    used = set()
    for k,p in enumerate(points):
        if k in used:
            continue
        group = np.flatnonzero(np.linalg.norm(points-p,axis=1)<.27)
        center = points[group].mean(axis=0)
        for key in group:
            i,j = ends[key]
            pieces[i][j] = center
            used.add(int(key))
    tracks = sh.line_merge(sh.MultiLineString(pieces))
    # Two turnouts at Anděl are encoded as a single line approaching the
    # switch and doubling back along the branch. Split the reversal at its tip.
    runs = []
    for track in sh.get_parts(tracks):
        points = np.array(sh.remove_repeated_points(track,.001).coords)
        d = np.diff(points,axis=0)
        d /= np.linalg.norm(d,axis=1)[:,None]
        cuts = np.flatnonzero((d[:-1]*d[1:]).sum(axis=1)<-.5)+1
        for a,b in zip([0,*cuts],[*cuts,len(points)-1]):
            runs.append(LineString(points[a:b+1]))
    return sorted(runs,key=lambda track:-track.length)


def rail_strips(tracks):
    result = Strips()
    for track in tracks:
        coords = np.array(sh.remove_repeated_points(track,.001).coords)
        delta = np.diff(coords,axis=0)
        lengths = np.linalg.norm(delta,axis=1)
        tangent = delta/lengths[:,None]
        normal = np.column_stack((tangent[:,1],-tangent[:,0]))
        # Mitre adjacent offsets. For every straight segment both inside
        # running edges remain exactly GAUGE apart, even across a skewed join.
        joint = np.empty_like(coords)
        joint[0],joint[-1] = normal[0],normal[-1]
        dot = (normal[1:]*normal[:-1]).sum(axis=1)
        if np.any(dot<-.5):
            raise ValueError('Abrupt tram reversal requires a separate turnout')
        joint[1:-1] = (normal[1:]+normal[:-1])/(1+dot[:,None])
        chain = 0.
        for i,length in enumerate(lengths):
            a = coords[i]
            for side in (-1,1):
                def edge(k,amount):
                    return coords[k]+side*joint[k]*amount
                shape = Polygon([edge(i,RAIL_IN),edge(i,RAIL_OUT),
                                 edge(i+1,RAIL_OUT),edge(i+1,RAIL_IN)])
                result.add(shape,a,normal[i]*side/RAIL_WIDTH,tangent[i]/3.5,
                           -RAIL_IN/RAIL_WIDTH,chain/3.5,'rail')
            chain += length
    result.trim_overlaps()
    return result


def crossing_stripes(paint,roads,path,terminal=()):
    lines = []
    motors = carriageways(roads)
    route_count = 0
    for feature in roads:
        if feature['detail']!='crossing':
            continue
        line = LineString(feature['xz'])
        direct = path.intersects(line)
        if not direct and line.distance(path)>30 and feature not in terminal:
            continue
        if not direct and not any(line.intersects(c) for c in motors):
            continue
        if direct:
            route_count += 1
        lines.append(line)
        # Each crossing follows the mapped pedestrian axis. A zebra's long
        # bars run perpendicular to that axis. Keep the centre of the group
        # symmetric even when the source ends slightly short of the verge.
        label = f'route crossing {route_count}' if direct else 'side crossing'
        count = max(3,round(line.length))
        x,z = line.coords[0]
        for j in range(count):
            s = (j+.5)*line.length/count
            a = np.array(line.interpolate(s-.35).coords[0])
            b = np.array(line.interpolate(s+.35).coords[0])
            direction = (b-a)/np.linalg.norm(b-a)
            paint.stripe(np.array(line.interpolate(s).coords[0]),
                         (direction[1],-direction[0]),.51,ZEBRA_LENGTH,
                         label,(j*.277 + x*.019 + z*.036)%1)
    if route_count!=13:
        raise ValueError(f'Expected 13 route crossings, found {route_count}')
    return lines,route_count


def carriageways(roads):
    return [LineString(f['xz']) for f in roads if f['kind'] in ('major_road','minor_road')]


def lane_stripes(paint,roads,tracks,crossings):
    """Estimate a divider only on broad approaches, with gaps at junctions."""
    ways = carriageways(roads)
    index = sh.STRtree(ways)
    block = [c.buffer(ZEBRA_LENGTH/2+2.6,quad_segs=3) for c in crossings]
    block += [line.buffer(1.40,quad_segs=3) for line in tracks]
    block += [Point(j['x'],j['z']).buffer(7.5) for j in layer('junctions')['junctions']]
    # Include minor-road T junctions, even if they have no street name.
    for a,b in index.query(ways,predicate='intersects').T:
        if a<b:
            crossing = ways[a].intersection(ways[b])
            if not crossing.is_empty:
                block.append(crossing.buffer(6.7,quad_segs=3))
    exclude = sh.STRtree(block)
    for feature in roads:
        if feature['detail'] not in ('primary','secondary','trunk','tertiary') or width(feature)<3.5:
            continue
        line = LineString(feature['xz'])
        if line.length<30:
            continue
        for distance in np.arange(7.5,line.length-6.,9.):
            a = np.array(line.interpolate(distance-DASH_LENGTH/2).coords[0])
            b = np.array(line.interpolate(distance+DASH_LENGTH/2).coords[0])
            axis = b-a
            d = np.linalg.norm(axis)
            if d<2.95 or exclude.query(LineString([a,b]),predicate='intersects').size:
                continue
            paint.stripe((a+b)*.5,axis/d,DASH_WIDTH,DASH_LENGTH,'lane dash',
                         (distance*.163+a[0]*.05)%1)


def andel_zebra(paint):
    """The Plzeňská zebra beside platforms A and B, at route metre 97.96."""
    bars = [shape for label,shape in zip(paint.labels,paint.shapes) if label==ANDEL_ZEBRA]
    zebra = sh.union_all(bars)
    if len(bars)!=16 or zebra.is_empty or zebra.distance(Point(-95.76,-7.449))>.65:
        raise ValueError('The Anděl paint finish needs the surveyed Plzeňská crossing')
    return zebra


def split_andel_paint(mesh,zebra):
    """Give the clipped crossing a separate finish without changing its mesh attributes."""
    points = mesh['positions']
    triangles = mesh['indices'].reshape(-1,3)
    centre = points[triangles][:,:,[0,2]].astype(float).mean(axis=1)
    on_zebra = sh.contains_xy(zebra,centre[:,0],centre[:,1])
    if not on_zebra.any() or on_zebra.all():
        raise ValueError('Expected the zebra and other street paint in the Anděl tile')
    parts = []
    for use,name in ((~on_zebra,mesh['name']),(on_zebra,ANDEL_PAINT)):
        vertices,indices = np.unique(triangles[use].ravel(),return_inverse=True)
        geometry = {key: mesh[key][vertices] for key in ('positions','normals','uvs','colors')}
        parts.append(dict(mesh,**geometry,name=name,indices=indices))
    return parts


def markings(road):
    path = LineString(samples()[:,[1,3]])
    tracks = tram_lines()
    rails = rail_strips(tracks)
    paint = Strips()
    roads = [f for f in layer('roads')['features'] if not (f['tunnel'] or f['bridge'])]
    terminal = layer('terminal')
    roads.extend([*terminal['street'], *terminal['yard'], *terminal['crossing']])
    crossings,count = crossing_stripes(paint,roads,path,terminal['crossing'])
    lane_stripes(paint,roads,tracks,crossings)
    # Trim paint at kerbs and rail inlays before subdividing it into ground
    # triangles. Keep the rail texture uninterrupted through the crosswalks.
    paint.trim_overlaps()
    mask = sh.set_precision(road,0).buffer(-.16,quad_segs=3)
    rail_mask = sh.union_all(rails.shapes).buffer(.018,quad_segs=2)
    paint.shapes = list(sh.difference(sh.intersection(paint.shapes,mask),rail_mask))
    visible = defaultdict(float)
    for label,shape in zip(paint.labels,paint.shapes):
        visible[label] += shape.area
    if sum(label.startswith('route crossing ') and area>3. for label,area in visible.items())!=count:
        raise ValueError('A zebra crossing was clipped away')
    print(f'{count} route crossings and {len(crossings)-count} adjacent crossings, '
          f'{paint.labels.count("lane dash")} dashes, {sum(t.length for t in tracks):.1f} m of track')
    return rails,paint


class PavedFaces:
    def __init__(self,ground,kinds=(0,1)):
        # PG01 asphalt and cobbles by default. Sidewalk inlays select group 2.
        self.xyz = np.concatenate([r for code,r in ground if code in kinds]).astype(float)
        self.faces = sh.polygons(self.xyz[:,:,[0,2]])
        self.tree = sh.STRtree(self.faces)
        a,b,c = np.transpose(self.xyz,(1,0,2))
        normal = np.cross(b-a,c-a)
        if np.min(normal[:,1])<=0:
            raise ValueError('Expected upward facing road triangles')
        self.normal = normal/np.linalg.norm(normal,axis=1)[:,None]

    def project(self,strips,lift):
        polygons = np.asarray(strips.shapes,dtype=object)
        strip_id,face_id = self.tree.query(polygons,predicate='intersects')
        pieces = sh.intersection(polygons[strip_id],self.faces[face_id])
        useful = sh.area(pieces)>1e-7
        # A clipped piece can have disconnected parts or a hole, e.g. where
        # a grooved rail crosses a zebra stripe. Respect all boundaries.
        tris,owners = sh.get_parts(sh.constrained_delaunay_triangles(pieces[useful]),return_index=True)
        face_id = face_id[useful][owners]
        strip_id = strip_id[useful][owners]
        xz = sh.get_coordinates(tris).reshape(-1,4,2)[:,:3].astype('<f4')
        a,b,c = np.transpose(xz,(1,0,2))
        signed = (b[:,1]-a[:,1])*(c[:,0]-a[:,0])-(b[:,0]-a[:,0])*(c[:,1]-a[:,1])
        xz[signed<0] = xz[signed<0,::-1]
        ok = abs(signed)>1e-7
        xz,face_id,strip_id = xz[ok].astype(float),face_id[ok],strip_id[ok]
        origin = self.xyz[face_id,0]
        normals = self.normal[face_id]
        delta = xz-origin[:,None,[0,2]]
        y = origin[:,1,None] - np.einsum('ijk,ik->ij',delta,normals[:,[0,2]])/normals[:,1,None]
        p = np.stack((xz[:,:,0],y+lift,xz[:,:,1]),axis=2).astype('<f4')
        uv = np.asarray(strips.uv)[strip_id]
        tex = np.einsum('ijk,ilk->ijl',xz,uv[:,:,:2])+uv[:,None,:,2]
        if tex[:,:,0].min()<-.002 or tex[:,:,0].max()>1.002:
            raise ValueError('Texture projection escaped its strip')
        tex[:,:,0] = np.clip(tex[:,:,0],.0005,.9995)
        # Recheck float32 vertices as stored by PD01, including the last
        # rounding on a hillside and any slivers made by clipping.
        n = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        ok = (n*normals).sum(axis=1) > .995*np.linalg.norm(n,axis=1)
        ok &= n[:,1]>0
        if np.max(abs(p[:,:,1]-y-lift))>1.e-5 or ok.mean()<.985:
            raise ValueError('Ground projection failed')
        return p[ok],normals[ok],tex[ok]


def add_markings(meshes,ground,layers):
    """Append render-only PD01 batches. Ground geometry and collisions are unchanged."""
    rails,paint = markings(layers['road'])
    faces = PavedFaces(ground)
    for strips,name,offset in [(rails,'Rail',.012),(paint,'Paint',.009)]:
        pos,normals,tex = faces.project(strips,offset)
        # Match the street mesh's 192 m tiles to bound the draw distance cost.
        groups = np.floor(pos[:,:,[0,2]].mean(axis=1)/192).astype(int)
        keys = groups[:,0]*100+groups[:,1]
        steel = name=='Rail'
        for key in np.unique(keys):
            select = keys==key
            xyz = pos[select].reshape(-1,3)
            uv = tex[select].reshape(-1,2)
            v = np.repeat(normals[select],3,axis=0)
            attrs = np.column_stack((xyz,v,uv)).astype('<f4')
            vertices,idx = np.unique(attrs,axis=0,return_inverse=True)
            mesh = dict(name=f'{name} {key}',positions=vertices[:,:3],
                        normals=vertices[:,3:6],uvs=vertices[:,6:],indices=idx.ravel(),
                        colors=np.full((len(vertices),4),255,dtype=np.uint8),
                        texture='Smichov/'+name,mode='solid' if steel else 'cutout',
                        smoothness=.60 if steel else .22,metallic=.42 if steel else 0)
            if mesh['name']=='Paint -101':
                meshes.extend(split_andel_paint(mesh,andel_zebra(paint)))
            else:
                meshes.append(mesh)
        print(f'{name}: {len(pos):,} triangles in {len(np.unique(keys))} batches')
