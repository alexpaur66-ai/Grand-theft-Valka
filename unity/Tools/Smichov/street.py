"""Bake the same surveyed street surfaces for the renderer and the tyre model."""
import gzip
import json
from pathlib import Path
import struct
import numpy as np
import shapely as sh
from shapely import LineString
from geometry import DATA, RES, elevation, samples, write_pack
from DriveLinks import corridor, planting
from DriveLinks.Verge import build as verge
from HillGarage.ground import Ground
from surfaces import district, make_layers, OUTER, CURB, layer, STEP
from markings import add_markings
from andel_contacts import arcade_outline
from DomovyLife import placement as recycling
from HillGarage import garage as hill_garage
from NovySmichov import entrance
from RadlickaShop import shop as radlicka_shop
from hill_footway import assign as assign_hill_footways
from KerbRamps.integration import Openings

# The codes correspond to DriveSurfaceKind.
PAVING = {
    'asphalt': (0,'Asphalt', 4.7, (236,236,237)),
    'stone': (1,'Setts', 2.85, (233,229,226)),
    'sidewalk': (2,'Mosaic', 2.85, (219,216,212)),
    'grass': (3,'Verge', 7.60, (187,198,168)),
    'gravel': (4,'Verge', 3.60, (218,190,154))
}


def tiles():
    # Keep batches geographically local, also in the hairpins where two
    # directions of travel can share a single camera frustum.
    x0,z0,x1,z1 = OUTER
    for z in range(z0,z1,192):
        for x in range(x0,x1,192):
            yield x,z,min(x+192,x1),min(z+192,z1)


def cells(tile, pitch):
    x,z,e,n = tile
    a,b = np.meshgrid(np.arange(x,e,pitch),np.arange(z,n,pitch))
    return sh.box(a.ravel(),b.ravel(),np.minimum(a+pitch,e).ravel(),np.minimum(b+pitch,n).ravel())


def triangles(shape, tile, near, *, refine=True):
    # Clip to the imprinted height field. All types share the same cell
    # boundaries at their seams. Constrained triangulation preserves holes.
    crop = sh.intersection(shape, sh.box(*tile), grid_size=STEP)
    if crop.area < .00001:
        return None
    if refine and corridor.active(tile):
        squares = corridor.contours()[tile[0]]
    else:
        squares = cells(tile, 6 if near else 12)
    cuts = sh.intersection(squares, crop, grid_size=STEP)
    cuts = cuts[sh.area(cuts)>.00001]
    faces = sh.get_parts(sh.constrained_delaunay_triangles(cuts))
    if not len(faces): return None
    xy = sh.get_coordinates(faces).reshape(-1,4,2)[:,:3]
    xy = np.round(xy,3).astype('<f4')
    d = xy[:,1] - xy[:,0]
    v = xy[:,2] - xy[:,0]
    cross = d[:,0]*v[:,1]-d[:,1]*v[:,0]
    xy[cross>0] = xy[cross>0][:,[0,2,1]]
    xy = xy[abs(cross)>1e-6]
    return xy if len(xy) else None


def seam_heights(pieces):
    """Terrain heights that close the cracks where two ground tiles meet.

    Tiles near the route use 6 m cells and the rest 12 m, and the DriveLinks
    corridor tile follows its own contours. On a shared tile line a vertex of
    one side can sit in the middle of an edge of the other side (a T-junction).
    Every such vertex takes the height interpolated along that edge between the
    nearest vertices both sides share, so the two surfaces meet exactly.

    pieces: (tile, kind code, float32 triangles). Returns {(x, z): elevation}
    keyed by the float32 plan position, without the footway curb offset.
    """
    x0, z0, x1, z1 = OUTER
    lines = [(0, v) for v in range(x0+192, x1, 192)] + [(1, v) for v in range(z0+192, z1, 192)]
    found = {}
    for tile, code, tri in pieces:
        for axis, value in lines:
            if not tile[axis] <= value <= tile[axis+2]:
                continue
            side = 0 if tile[axis] < value else 1
            for i, j in ((0, 1), (1, 2), (2, 0)):
                a, b = tri[:, i], tri[:, j]
                on = (a[:, axis] == np.float32(value)) & (b[:, axis] == np.float32(value))
                if on.any():
                    t = np.stack((a[on, 1-axis], b[on, 1-axis]), axis=1)
                    found.setdefault((axis, value, code, side), []).append(np.sort(t, axis=1))
    result = {}
    for (axis, value, code, side), spans in found.items():
        if side or (axis, value, code, 1) not in found:
            continue
        edges = [np.unique(np.concatenate(spans), axis=0),
                 np.unique(np.concatenate(found[axis, value, code, 1]), axis=0)]
        verts = [set(e.ravel().tolist()) for e in edges]
        shared = np.array(sorted(verts[0] & verts[1]))
        if len(shared) < 2:
            continue
        for e, own, other in ((edges[0], verts[0], verts[1]), (edges[1], verts[1], verts[0])):
            for t in sorted(own - other):
                k = np.searchsorted(shared, t)
                if k == 0 or k == len(shared):
                    continue
                lo, hi = shared[k-1], shared[k]
                # Both sides must run continuously between the two shared vertices.
                if not all(covered(s, lo, hi) for s in edges):
                    continue
                ends = np.array([[value, lo], [value, hi]] if axis == 0 else [[lo, value], [hi, value]], dtype=float)
                h0, h1 = elevation(ends[:, 0], ends[:, 1])
                w = (np.float64(t) - lo) / (hi - lo)
                key = (np.float32(value), np.float32(t)) if axis == 0 else (np.float32(t), np.float32(value))
                result[key] = h0 + w*(h1 - h0)
    return result


def covered(edges, lo, hi):
    """True when the sorted (start, end) spans cover [lo, hi] without a hole."""
    inside = edges[(edges[:, 1] > lo) & (edges[:, 0] < hi)]
    if not len(inside):
        return False
    inside = inside[np.argsort(inside[:, 0])]
    reach = lo
    for a, b in inside:
        if a > reach:
            return False
        reach = max(reach, b)
    return reach >= hi


def terrain(x, z, seams):
    """elevation() with the tile seam corrections from seam_heights()."""
    h = np.asarray(elevation(x, z), dtype=float)
    if seams:
        fx, fz = np.asarray(x, dtype='<f4').ravel(), np.asarray(z, dtype='<f4').ravel()
        flat = h.reshape(-1)
        for i, key in enumerate(zip(fx.tolist(), fz.tolist())):
            if key in seams:
                flat[i] = seams[key]
    return h


def build_ground(tiles_out, collision, tri, name, key, openings=None, *, levels=None, seams=None):
    code, tex, scale, rgb = PAVING[name]
    changed = None
    if name == 'sidewalk' and openings is not None:
        xz = tri.astype(float)
        changed = openings.grade(tri, terrain(xz[:, :, 0], xz[:, :, 1], seams))
    if changed is not None:
        xy,y = changed
        pos = np.stack((xy[:,:,0],y,xy[:,:,1]),axis=-1).astype('<f4')
        pos, indices = np.unique(pos.reshape(-1,3),axis=0,return_inverse=True)
        x,z = pos[:,[0,2]].astype(float).T
    else:
        xz, indices = np.unique(tri.reshape(-1,2),axis=0,return_inverse=True)
        x,z = xz.astype(float).T
        h = terrain(x,z,seams) + (CURB if code>=2 else 0)
        if levels:
            for i, xy in enumerate(xz):
                h[i] = levels.get(tuple(xy), h[i])
        pos = np.column_stack((x,h,z)).astype('<f4')
    # Analytic gradients make the surface smooth across adjacent tile splits.
    norm = np.column_stack((elevation(x-.5,z)-elevation(x+.5,z),np.ones_like(x),elevation(x,z-.5)-elevation(x,z+.5)))
    norm /= np.linalg.norm(norm,axis=1)[:,None]
    shade = .964 + .028*np.sin(.58*x+1.6*np.cos(.36*z)) + .023*np.cos(1.11*z)
    tint = np.column_stack((np.outer(shade,rgb), np.full(len(x),255))).clip(0,255).astype('u1')
    uv = np.column_stack((x/scale,z/scale))
    tiles_out.append(dict(name=name+' '+key,positions=pos,normals=norm,uvs=uv,colors=tint,indices=indices,
                         smoothness=.22 if code==0 else .13, texture='Smichov/'+tex))
    coords = pos[indices.reshape(-1,3)]
    collision.append((code,coords))


def kerbs(meshes, road, openings=None, *, connector=False):
    # The border is raised, but it is never registered as a solid obstacle.
    # Both the near-vertical fascia and the granite cap follow every curve.
    polys = sh.get_parts(sh.orient_polygons(road,exterior_cw=True))
    lines = sh.get_rings(polys)
    chunks = [sh.get_coordinates(seg) for seg in sh.segmentize(lines,1.05)]
    edges = np.vstack([np.stack([c[:-1], c[1:]],axis=1) for c in chunks])
    edges = edges[np.linalg.norm(edges[:,0]-edges[:,1],axis=1)>.0002]
    # The road crossing the southern terrain seam continues off the map.
    # Do not draw a raised kerb across the end of the asphalt.
    edges = edges[~np.all(np.isclose(edges[:, :, 1], OUTER[1], rtol=0, atol=.001), axis=1)]
    t = edges.mean(axis=1)
    groups = np.floor(t[:,0]/192).astype(int)*100+np.floor(t[:,1]/192).astype(int)
    for group in np.unique(groups):
        # Segmentation controls the material order. Rebuild only the two
        # kerb groups on this road when joining the previously separate rings.
        if (group in (-108, -107)) != connector:
            continue
        visible, order = hill_garage.open_kerb(edges[groups==group])
        if openings is not None:
            visible, order, lo, hi, lengths = openings.unchanged_kerbs(visible, order)
        a,b = visible.transpose(1,0,2)
        d = b-a
        d /= np.linalg.norm(d,axis=1)[:,None]
        # Clockwise exterior means the street is on our right.
        out = np.column_stack((-d[:,1], d[:,0]))
        blocks = []
        for xz,y in ((a,-.06),(b,-.06),(b,.12),(a,.12),(a,.12),(b,.12),(b+.028*out,.148),(a+.028*out,.148),
                     (a+.028*out,.148),(b+.028*out,.148),(b+.19*out,.148),(a+.19*out,.148)):
            x,z = xz.T
            blocks.append(np.stack((x,elevation(x,z)+y,z),axis=-1))
        v = np.stack(blocks,axis=1).reshape(-1,4,3)
        face = np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
        face /= np.maximum(1e-10,np.linalg.norm(face,axis=1))[:,None]
        sign = np.where(face[:,1]<0,-1.,1.)
        sign[0::3] = -1.  # face the street
        face *= sign[:,None]
        n = len(v)
        q = np.tile([0,1,2,0,2,3],(n,1))
        q[sign<0] = [2,1,0,3,2,0]
        q += np.arange(n)[:,None]*4
        # Variation runs around the kerb in real metre intervals. The
        # underside, weathered bevel and pale top have separate UV strips.
        start = (order % 5) * .2
        if openings is None:
            end = start + np.linalg.norm(b-a,axis=1) / 5.05
        else:
            end = start + lengths * hi / 5.05
            start += lengths * lo / 5.05
        uv = np.zeros((len(a),3,4,2))
        for i,(lo,hi) in enumerate(((.015,.96),(.78,.94),(.01,.99))):
            uv[:,i,:,0] = [lo,lo,hi,hi]
            uv[:,i,:,1] = np.stack([start,end,end,start], axis=1)
        shade = np.repeat(order, 3)
        shade = np.clip(.94+.05*np.sin(shade*413.7),.86,1)
        tint = np.tile([[212,210,207,255],[255,254,246,255],[242,241,234,255]],(n//3,1))
        tint[:,:3] = tint[:,:3]*shade[:,None]
        meshes.append(dict(name='Granite '+str(group), positions=v, normals=np.repeat(face,4,axis=0),
                     uvs=uv, texture='Smichov/Granite', colors=np.repeat(tint,4,axis=0),
                     indices=q, doubleSided=True,smoothness=.23))


def wall_boxes(points, *, closed=True):
    """Thin oriented wall boxes along a building ring or an open wall run."""
    points = np.asarray(points)
    ends = np.roll(points, -1, axis=0) if closed else points[1:]
    result = []
    for a, b in zip(points, ends):
        delta = b - a
        length = np.linalg.norm(delta)
        if length >= .005:
            x, z = (a + b) * .5
            result.append([x, z, .09, length * .5 + .03, np.degrees(np.arctan2(*delta))])
    return result


# Preserve all pre-existing PG01 indices. The original street cars and the
# SouthCourt selection precede the gardens. Later Fleet sections follow them.
STREET_FLEET_COUNT = 62
# The four Na Konvářce hatchbacks keep their early place in the obstacle stream.
# Surveyed parked cars after them (Fleet/survey_rows.py) are appended last, so
# every pinned prefix in check_route_heights.py still matches.
HILL_FLEET_COUNT = 4
# The hill passes append rows to these two layers. Only the earlier rows keep
# their original place in PG01; the later ones follow the gate contacts.
FIXTURE_ORIGINAL_COUNT = 442
# Fixture rows 442-493 are the hill furniture of #384. Later fixture rows (corner-shop lockers, city lamps) close
# the stream, so the pinned hill-planting and survey rows keep their indices.
FIXTURE_HILL_COUNT = 494
FOLIAGE_ORIGINAL_COUNT = 2136


def fleet_groups():
    rows = layer('fleet-collisions')
    court = DATA.parent / 'SouthCourt/fleet.json'
    split = STREET_FLEET_COUNT + (len(json.loads(court.read_text(encoding='utf-8'))) if court.exists() else 0)
    return rows[:split], rows[split:]


EDGE_HOUSES = {r['id'] for r in json.loads(
    (Path(__file__).parent / 'EdgeHouses/edge-houses.json').read_text(encoding='utf-8'))}


def obstacles(ceilings=None, *, fleet=True, link_furniture=True):
    collect_ceilings = ceilings is not None
    if ceilings is None:
        ceilings = []
    result = []
    # Thin wall rectangles follow the actual outer edges and courtyards. A car
    # can reach its neighbouring pavement without crossing into a building.
    for building in layer('buildings'):
        if building['id'] in EDGE_HOUSES:
            continue  # their walls close the stream below, so every earlier row keeps its index
        for ring in [building['outline'],*building['holes']]:
            points = np.reshape(ring,(-1,2))
            if building['id'] == '35184402725535' and ring is building['outline']:
                points = arcade_outline(DATA.parents[1] / 'Architecture', points, result, ceilings)
            if building['id'] == hill_garage.TARGET and ring is building['outline']:
                result.extend(hill_garage.contacts(points, ceilings))
                continue
            if building['id'] == entrance.KEY and ring is building['outline']:
                points = entrance.contact_outline(list(points))
            result.extend(wall_boxes(points))
    extra_cars = []
    hill_rows = []
    late_rows = []
    for name in ['fixture-collisions','foliage-collisions','distance-collisions',
                 'fleet-collisions','garden-collisions','terminal-collisions']:
        if name == 'fleet-collisions':
            if fleet:
                original, extra_cars = fleet_groups()
                result.extend(original)
        elif (DATA / (name+'.json')).exists():
            rows = layer(name)
            keep = {'fixture-collisions': FIXTURE_ORIGINAL_COUNT,
                    'foliage-collisions': FOLIAGE_ORIGINAL_COUNT}.get(name, len(rows))
            result.extend(rows[:keep])
            if name == 'fixture-collisions':
                hill_rows.append(rows[keep:FIXTURE_HILL_COUNT])
                late_rows.extend(rows[FIXTURE_HILL_COUNT:])
            else:
                hill_rows.append(rows[keep:])
    # These generators own both the visible fixtures and the matching solid
    # contacts. Never include planting, gate openings or unbuilt proposals.
    for folder, groups in (
        ('Konvarce', ('stone', 'garden')),
        ('DomovyEdge', ('stairhead_e1', 'stairhead_e2', 'lift_gate', 'bicycle_parking')),
    ):
        source = Path(__file__).parent / folder / 'proposed-collisions.json'
        rows = json.loads(source.read_text(encoding='utf-8'))
        for key in groups:
            if not rows[key]:
                raise ValueError(f'Empty {folder}/{key} collision group')
            result.extend(rows[key])
    # Keep both SouthGardens groups together in source order. The garden
    # generator recognises this exact PG01 block on a subsequent bake.
    from SouthGardens.build import contacts
    rows, _ = contacts()
    result.extend(rows)
    # Keep the original obstacle sequence intact, followed by the four
    # recycling boxes and then the extra parked cars on Na Konvářce.
    data = Path(__file__).parent / 'DomovyLife' / 'proposed-collisions.json'
    boxes = json.loads(data.read_text(encoding='utf-8'))['recycling']
    if len(boxes) != recycling.COUNT:
        raise ValueError('Missing recycling contacts. Rebuild DomovyLife first.')
    result.extend(boxes)
    result.extend(extra_cars[:HILL_FLEET_COUNT])
    # Append the porch cheek after the established collision groups.
    source = Path(__file__).parent / 'HillHomes/proposed-collisions.json'
    result.extend(json.loads(source.read_text(encoding='utf-8'))['cheek'])
    # Low retaining walls at the newly cut Franty Kocourka bend.
    result.extend(verge.contacts())
    if link_furniture:
        # Assemble the same earlier rows when fitting the new posts. Do
        # not let the previous bake block the posts' own locations.
        from LinkFurniture.link_furniture import contacts
        result.extend(contacts())
    if collect_ceilings:
        from HouseEntries import house_entries
        ceilings.extend(radlicka_shop.roofs())
        ceilings.extend(house_entries.roofs())
    # Keep the stepped wall, three piers and open gate after all older contacts.
    source = Path(__file__).parent / 'HillGates/cluster.json'
    result.extend(json.loads(source.read_text(encoding='utf-8'))['solid'])
    # Hill furniture first, then hill planting, after every earlier contact.
    for rows in hill_rows:
        result.extend(rows)
    # Surveyed parked cars close the stream.
    result.extend(extra_cars[HILL_FLEET_COUNT:])
    result.extend(late_rows)
    # The edge houses (EdgeHouses/edge-houses.json) come last: their outlines are in the buildings layer,
    # but inserting their walls among the building walls would renumber every later row.
    for building in layer('buildings'):
        if building['id'] in EDGE_HOUSES:
            for ring in [building['outline'], *building['holes']]:
                result.extend(wall_boxes(np.reshape(ring, (-1, 2))))
    return np.array(result,dtype='<f4').reshape(-1,5)


def write_ground(parts):
    ceilings = []
    walls = obstacles(ceilings)
    if not ceilings or not np.all(np.isfinite(ceilings)):
        raise ValueError('Missing or invalid overhang geometry')
    np.savetxt(RES/'Overhangs.csv', ceilings, delimiter=',', fmt='%.6f',
               header='x,z,halfWidth,halfLength,yaw,ceiling', comments='')
    if not np.all(np.isfinite(walls)) or np.any(walls[:,2:4]<=0):
        raise ValueError('Invalid collision geometry')
    # One header, then groups of exact float32 XYZ triangles, then the
    # oriented boxes shared by building, fixture and vegetation designers.
    with (RES/'Ground.bytes').open('wb') as out, gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0,compresslevel=5) as f:
        f.write(struct.pack('<4sII',b'PG01',len(parts),len(walls)))
        for kind,coords in parts:
            f.write(struct.pack('<BI',kind,len(coords)))
            f.write(coords.astype('<f4',copy=False).tobytes())
        f.write(walls.tobytes())
    print('Ground',sum(len(p[1]) for p in parts),'surface triangles,',len(walls),'obstacles',flush=True)


def tile_pieces(layers, original):
    """(tile, kind code, triangles or None) in bake order for every tile and paving."""
    path = LineString(samples()[:,[1,3]])
    for shape in layers.values(): sh.prepare(shape)
    pieces = []
    for tile in tiles():
        near = sh.distance(path,sh.box(*tile))<170
        for name, (code, *_) in PAVING.items():
            # Preserve the exact triangulation and texture order elsewhere.
            local = layers if corridor.active(tile) else original
            pieces.append((tile, code, triangles(local[name], tile, near)))
    return pieces


def tile_seams():
    """The seam corrections street.py applies, for checks that re-derive heights."""
    pieces = tile_pieces(make_layers(), district())
    return seam_heights([p for p in pieces if p[2] is not None])


def build():
    layers = make_layers()
    original = district()
    openings = Openings(original['road'])
    meshes, ground, floor, pad = [], [], [], []
    pad_levels = {}
    recycling_pad = recycling.strip()
    area = np.array([0.]*5)
    pieces = tile_pieces(layers, original)
    seams = seam_heights([p for p in pieces if p[2] is not None])
    for tile, code, tri in pieces:
        key = str(tile[0])+' '+str(tile[1])
        name = next(n for n, (c, *_) in PAVING.items() if c == code)
        if tri is None: continue
        # Audit the area of the source layers before the local transfer.
        a, b = tri[:,1]-tri[:,0], tri[:,2]-tri[:,0]
        area[code] += np.sum(a[:,1]*b[:,0]-a[:,0]*b[:,1],dtype=float)*.5
        if name in ('sidewalk', 'grass'):
            tri = hill_garage.floor_cut(tri, floor)
        levels = None
        if name == 'grass' and sh.intersects(sh.box(*tile), recycling_pad):
            levels = pad_levels
            tri = recycling.cut_grass(tri, recycling_pad, pad, levels, lambda x, z: elevation(x,z) + CURB)
        build_ground(meshes, ground, tri, name, key, openings, levels=levels, seams=seams)
    for (name,(code,*_)) in PAVING.items():
        err = area[code]-layers[name].area
        print(name,round(area[code]),'m2, area discrepancy',round(err,4),flush=True)
        if abs(err)>max(1,layers[name].area*.00005): raise ValueError(name)
    # The garage floor and recycling pad carry no lane lines.
    street_groups = len(ground)
    build_ground(meshes, ground, np.concatenate(floor), 'asphalt', 'Pod Děvínem garage')
    build_ground(meshes, ground, np.concatenate(pad), 'stone', 'Domovy recycling pad', levels=pad_levels)
    write_ground(ground)
    kerbs(meshes,original['road'],openings)
    kerbs(meshes,layers['road'],openings,connector=True)
    openings.finish(meshes)
    add_markings(meshes,ground[:street_groups],layers)
    installed = Ground(RES / "Ground.bytes")
    meshes.extend(verge.meshes(installed))
    meshes.extend(planting.meshes(installed))
    write_pack(RES / 'Street.bytes', assign_hill_footways(meshes))


if __name__ == '__main__':
    build()
