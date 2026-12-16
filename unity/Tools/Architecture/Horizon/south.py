"""Join the southern skyline to the actual Nový Zlíchov fork.

Only render triangles beyond the playable seam. The source supplies the
street and rail centre lines. Widths, vertical curves and art are estimates.
"""
import json
from pathlib import Path

import numpy as np
import shapely as sh

from . import railbridge, verge_scenery

EDGE = railbridge.TERRAIN_EDGE
FEATURES = json.loads(Path(__file__).with_name('horizon.json').read_text(encoding='utf-8'))['features']


def smooth(x):
    t = np.clip(x, 0, 1)
    return t*t*(3-2*t)


class Heights:
    """Interpolate the triangles that the camera will actually see."""

    def __init__(self, tri):
        self.tri = tri
        self.tree = sh.STRtree(sh.polygons(tri[:, :, [0, 2]]))

    def samples(self, x, z):
        x, z = np.broadcast_arrays(x, z)
        pts = sh.points(x.ravel(), z.ravel())
        # Nearest finds the supporting triangle even at an edge shared with
        # the untouched terrain, where rounding can put a point just outside.
        pos = self.tree.nearest(pts)
        a, b, c = self.tri[pos].transpose(1, 0, 2)
        n = np.cross(b-a, c-a)
        y = a[:, 1] - ((x.ravel()-a[:, 0])*n[:, 0] + (z.ravel()-a[:, 2])*n[:, 2])/n[:, 1]
        return y.reshape(x.shape)

    def at(self, x, z):
        return float(self.samples(x, z))


class Junction:
    """Layout and formation levels for the cutting at the rail crossing."""

    def __init__(self, original):
        self.source = original
        self.rail = railbridge.Alignment(FEATURES)
        self.north, = [sh.LineString(f['xz']) for f in FEATURES if f['id'] == 35184408235286]
        self.west, = [sh.LineString(f['xz'][::-1]) for f in FEATURES if f['id'] == railbridge.ROAD_ID]
        self.east, = [sh.LineString(f['xz'][::-1]) for f in FEATURES
                      if f['name'] == 'Nový Zlíchov' and f['xz'][-1] == list(self.north.coords[-1])]
        assert self.west.coords[0] == self.north.coords[-1] == self.east.coords[0]
        self.road = sh.union_all([line.buffer(width, quad_segs=5) for line, width in (
            (self.north, 3.15), (self.west, 2.70), (self.east, 2.76))])
        # Tuck in the re-entrant corner at the junction. End both paving
        # strips here. The path joining the two eastern roads stays unpaved.
        self.road = self.road.buffer(1.7, quad_segs=5).buffer(-1.7, quad_segs=5).simplify(.015)
        self.walk = self.north.buffer(4.53).difference(self.road)
        trail, = [sh.LineString(f['xz']) for f in FEATURES
                  if f['kind'] == 'path' and f['xz'][0] == list(self.east.coords[-1])]
        self.path = trail.buffer(.79, cap_style='flat').difference(self.road)
        self.cross = self.west.project(sh.Point(self.rail.crossing))
        self.rail_cross = self.rail.line.project(sh.Point(self.rail.crossing))
        self.cut_y = railbridge.ROAD_Y
        self.seam = self.north.project(sh.Point(47.59, EDGE))

    def grade(self, xz):
        x, z = xz.T
        base = self.source.samples(x, z)
        pts = sh.points(x, z)
        results = []
        junction = 56.9
        for line in (self.north, self.west, self.east):
            s = sh.line_locate_point(line, pts)
            d = sh.distance(line, pts)
            if line is self.north:
                y = np.interp(s, (self.seam, line.length), (55.50, junction))
                y -= .018*(x-47.59)
            elif line is self.west:
                y = np.interp(s, [0, self.cross-6, self.cross+6, line.length],
                              [junction, self.cut_y-.53, self.cut_y+.53, 81.33])
            else:
                y = np.interp(s, [0, 7, line.length], [junction, 56.48, 42.21])
            results.append((d, y))
        d, levels = np.asarray(results).transpose(1, 0, 2)
        distance = d.min(axis=0)
        weights = np.exp(-(d*d-distance*distance)/10)
        formation = (levels*weights).sum(axis=0) / weights.sum(axis=0)
        # Cut each road into the slope under the rails. The embankment
        # shoulders meet the outside faces of the bridge masonry.
        blend = 1 - smooth((distance-3.24)/5.8)
        y = base + (formation-base)*blend
        rail_d = sh.distance(self.rail.line, pts)
        along = abs(sh.line_locate_point(self.rail.line, pts)-self.rail_cross)
        # Carry a shallow formation under the full length of the rails.
        # An earlier taper let the far bank bury the last ten metres.
        amount = (1-smooth((rail_d-2.05)/3.7))*(1-smooth((along-33.5)/4.5))
        bank = railbridge.RAIL_Y-.57
        # The crossing is off-centre within the mapped bridge. The road
        # and both shoulders must run flat behind the two inside faces.
        q = (xz-self.rail.crossing) @ self.rail.road_normal
        station = (xz-self.rail.crossing) @ self.rail.normal
        seat = np.where(q < 0, self.rail.cross_station-self.rail.seat_north,
                        self.rail.seat_south-self.rail.cross_station)
        wall = abs(q)-seat
        within = 1-smooth((abs(station)-2.4)/2.8)
        top = bank-.36*smooth((abs(station)-1.9)/.75)
        cut = formation + (top-formation)*smooth((wall-.35)/.94)
        y += (bank-y)*amount*smooth((distance-3.17)/1.20)
        y += (cut-y)*within*(1-smooth((wall-1.6)/1.8))
        # Keep the entire height profile at the last playable row intact.
        return base + (y-base)*smooth((EDGE-z)/2.5)

    def footway(self, xz):
        # The original skirt stores the lower of the two kerb heights at
        # the seam. Restore the upper edge across the width of the walkway.
        pts = sh.points(xz)
        distance = sh.distance(self.road, pts)
        rise = .14 * np.clip(1 - distance / 1.38, 0, 1)
        return self.grade(xz) + rise * (1-smooth((EDGE-xz[:, 1]-5)/5))


def kerbs(walk, layout, terrain):
    """Continue the granite trim on the first part of the two footways."""
    p = walk['positions'][walk['indices']]
    edges = np.stack((p, np.roll(p, -1, axis=1)), axis=2).reshape(-1, 2, 3)
    ends = edges[:, :, [0, 2]]
    on_road = sh.distance(layout.road.boundary, sh.points(ends)).max(axis=1) < 1e-5
    along = ends.mean(axis=1)[:, 1] > EDGE - 9
    a, b = edges[on_road & along].transpose(1, 0, 2)
    lengths = np.linalg.norm((b-a)[:, [0, 2]], axis=1)
    good = lengths > .004
    a, b, lengths = a[good], b[good], lengths[good]
    across = (b-a)[:, [2, 1, 0]] * (1, 0, -1) / lengths[:, None]

    def under(row):
        low = row.copy()
        low[:, 1] = layout.grade(row[:, [0,2]]) - .025
        return low

    # Facing strip and cap beside the pavement. Stop the cap just above
    # the lifted edge to avoid grazing-angle gaps.
    ap, bp = a + [0,.006,0], b + [0,.006,0]
    ai, bi = ap+.18*across, bp+.18*across
    ai[:, 2] = np.minimum(ai[:, 2], EDGE)
    bi[:, 2] = np.minimum(bi[:, 2], EDGE)
    ai[:, 1] = terrain.samples(ai[:, 0], ai[:, 2]) + .008
    bi[:, 1] = terrain.samples(bi[:, 0], bi[:, 2]) + .008
    xyz = np.stack((under(a), under(b), bp, ap, ap, bp, bi, ai), axis=1).reshape(-1,4,3)
    n = len(xyz)
    face = np.cross(xyz[:,1]-xyz[:,0], xyz[:,2]-xyz[:,0])
    face /= np.linalg.norm(face, axis=1, keepdims=True)
    idx = np.tile([0,1,2,0,2,3], (n,1))
    flip = face[:,1] < 0
    face[flip] *= -1
    idx[flip] = [2,1,0,3,2,0]
    uv = np.zeros((n,4,2))
    uv[:, :, 0] = [.015,.015,.96,.96]
    uv[:, 1:3, 1] = np.repeat(lengths/5.05, 2)[:,None]
    tint = np.tile([[212,210,207,255], [242,241,234,255]], (len(a),1))
    return dict(name='Na Konvářce · granite edging', texture='Smichov/Granite',
                positions=xyz.reshape(-1, 3), normals=np.repeat(face, 4, axis=0),
                indices=idx + 4*np.arange(n)[:,None], colors=np.repeat(tint,4,axis=0),
                doubleSided=True, smoothness=.23, uvs=uv.reshape(-1,2))


def pieces(shape, grid):
    """Split all materials on the same grid so graded shoulders stay welded."""
    cuts = sh.intersection(grid, shape)
    polygons = cuts[sh.area(cuts) > 1e-8]
    tris = sh.get_parts(sh.constrained_delaunay_triangles(polygons))
    face = sh.get_coordinates(tris).reshape(-1, 4, 2)[:, :3]
    # PD01 stores binary32 coordinates. Discard only unresolved slivers.
    q = face.astype('<f4').astype(float)
    u, v = q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]
    area = u[:, 1]*v[:, 0]-u[:, 0]*v[:, 1]
    face[area < 0] = face[area < 0][:, ::-1]
    return face[abs(area) > 1e-7]


def patch(label, surface, rgb, pitch, triangles, level):
    xz, inverse = np.unique(triangles.reshape(-1, 2), axis=0, return_inverse=True)
    index = inverse.reshape(-1, 3)
    x, z = xz.T
    xyz = np.column_stack((x, level(xz), z))
    p = xyz.astype('<f4').astype(float)[index]
    vectors = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
    normals = np.zeros_like(xyz)
    for ids in index.T:
        np.add.at(normals, ids, vectors)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    # A vertex on two sharply opposing bank slopes can average to a normal
    # looking into the steeper face. Use the up vector there.
    bad = np.sum(normals[index]*vectors[:, None], axis=2) <= 0
    normals[index[bad]] = [0, 1, 0]
    shade = .964 + .028*np.sin(.58*x+1.6*np.cos(.36*z)) + .023*np.cos(1.11*z)
    colors = np.column_stack((np.outer(shade, rgb), np.full(len(x), 255))).clip(0, 255)
    return dict(name=label, part='static', texture='Smichov/'+surface, positions=xyz,
                colors=colors, uvs=xz/pitch, normals=normals, indices=index,
                smoothness=.22 if surface == 'Asphalt' else .13)


def build(skirt, sites):
    """Refine the southern strip. Leave the other three sides and PG01 intact."""
    index = skirt['indices']
    faces = skirt['positions'][index]
    x, _, z = faces.transpose(2, 0, 1)
    selected = (x.max(1) > -73) & (x.min(1) < 150) & (z.max(1) > -2240)
    old = faces[selected]
    layout = Junction(Heights(old))
    area = sh.union_all(sh.polygons(old[:, :, [0, 2]]))
    if area.geom_type != 'Polygon' or area.interiors:
        raise ValueError('Holes or islands in southern terrain crop')
    left, low, right, high = area.bounds
    # Tighter tangents at the bridge cut. Keep the exact outer boundary,
    # including every point of the playable road edge.
    grid_x = np.r_[np.arange(np.floor(left)-2, 16, 2), np.arange(16, 38, .65),
                   np.arange(38, np.ceil(right)+3, 2)]
    grid_z = np.r_[np.arange(np.floor(low)-2, -2212, 2), np.arange(-2212, -2194, .65),
                   np.arange(-2194, high+3, 2)]
    grid = sh.box(grid_x[:-1, None], grid_z[:-1], grid_x[1:, None], grid_z[1:]).ravel()
    road = area.intersection(layout.road)
    walk = area.intersection(layout.walk)
    trail = area.intersection(layout.path)
    lawn = area.difference(sh.union_all([road, walk, trail]))
    extra = [patch('Na Konvářce · grass', 'Verge', (187,198,168), 7.60,
                   pieces(lawn, grid), layout.grade),
             patch('Na Konvářce · to Nový Zlíchov', 'Asphalt', (236,236,237), 4.7,
                   pieces(road, grid), layout.grade),
             patch('Na Konvářce · footways', 'Mosaic', (219,216,212), 2.85,
                   pieces(walk, grid), layout.footway),
             patch('Nový Zlíchov · trail', 'Verge', (218,190,154), 3.60,
                   pieces(trail, grid), layout.grade)]
    # Retain this batch name. The hill garden generator samples the grass.
    turf = extra.pop(0)
    skirt['indices'] = np.vstack([index[~selected], turf['indices']+len(skirt['positions'])])
    for key in ('positions', 'colors', 'uvs', 'normals'):
        skirt[key] = np.vstack((skirt[key], turf[key]))

    terrain = np.concatenate([mesh['positions'][mesh['indices']] for mesh in [skirt, *extra]])
    ground = Heights(terrain)
    extra.append(kerbs(extra[1], layout, ground))
    extra.extend(railbridge.build(FEATURES, ground.at))
    plots = sh.STRtree([p for _, p in sites])
    keepouts = sh.union_all([sh.LineString(f['xz']).buffer(
        {'rail':4, 'path':1.7}.get(f['kind'], 4.3)) for f in FEATURES])
    sh.prepare(keepouts)

    def blocked(x, z, radius):
        pt = sh.Point(x, z)
        return sh.dwithin(keepouts, pt, radius) or bool(len(plots.query(
            pt, predicate='dwithin', distance=radius)))

    extra.extend(verge_scenery.build(FEATURES, ground.at, blocked))
    return extra, terrain, layout
