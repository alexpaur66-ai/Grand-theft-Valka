"""Fit or verify Smíchov side-road grades against the actual PG01 wheel mesh.

The district controls fit the original corridor. Its extensions have local
grading. Verify the complete installed wheel mesh after applying both layers.
"""
import argparse
import gzip
import io
import struct
from types import SimpleNamespace

import numpy as np
from scipy import sparse as sp
from scipy.ndimage import gaussian_filter1d
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
import shapely as sh

from DomovyLife import placement as recycling
from geometry import RES, elevation, samples, ungraded
from road_grade import FILE, GRID, PITCH, SCALE, X0, Z0, controls as load_controls, weights
from surfaces import CURB, layer, make_layers, polygon, width

AXLE, HALF_TRACK = 1.24, .766  # DriveModel contact coordinates in metres
TYRES = np.array([[AXLE, -HALF_TRACK], [AXLE, HALF_TRACK],
                  [-AXLE, -HALF_TRACK], [-AXLE, HALF_TRACK], [0., 0.]])


def route_buffer():
    return sh.LineString(samples()[:, [1, 3]]).buffer(3.1)


def on_route(controls):
    """A quadratic control can affect only its 3 × 3 support square."""
    support = sh.box(*(controls-1.5*PITCH).T, *(controls+1.5*PITCH).T)
    return sh.intersects(support, route_buffer())


def read_ground():
    chunks, kinds = [], []
    with gzip.open(RES / 'Ground.bytes', 'rb') as stream:
        magic, groups, _ = struct.unpack('<4sII', stream.read(12))
        if magic != b'PG01':
            raise ValueError('Expected PG01 street mesh')
        for _ in range(groups):
            surface, n = struct.unpack('<BI', stream.read(5))
            chunks.append(np.frombuffer(stream.read(n*36), '<f4').reshape(n, 3, 3))
            kinds.append(np.full(n, surface, np.uint8))
    xyz, kind = np.vstack(chunks).astype(float), np.concatenate(kinds)
    return mesh(xyz[:, :, [0, 2]], kind, xyz[:, :, 1])


def control_mesh():
    """Reproduce the 3 m spline's input before cutting local streets or aprons.

    Refining the terrain beneath the connector must not change the source
    for the entire district on a later fit. All inputs are regenerated from
    the original polygons. No stored, already fitted heights enter the solve.
    """
    from street import PAVING, tiles, triangles
    layers = make_layers(include_extensions=False)
    path = sh.LineString(samples()[:, [1, 3]])
    chunks, kinds = [], []
    for tile in tiles():
        near = sh.distance(path, sh.box(*tile)) < 170
        for name, (code, *_) in PAVING.items():
            faces = triangles(layers[name], tile, near, refine=False)
            if faces is not None:
                chunks.append(faces)
                kinds.append(np.full(len(faces), code, np.uint8))
    return mesh(np.vstack(chunks).astype(float), np.concatenate(kinds))


def mesh(xz, kind, built=None):
    vertices, faces = np.unique(xz.reshape(-1, 2), axis=0, return_inverse=True)
    faces = faces.reshape(-1, 3)
    raised = kind >= 2
    stone = np.flatnonzero(kind == 1)
    raised[stone] = sh.covers(recycling.strip(), sh.points(xz[stone].mean(axis=1)))
    curb = raised[:, None] * CURB
    base = (ungraded(*vertices.T)[faces] + curb).astype('<f4').astype(float)
    tree = sh.STRtree(sh.polygons(xz))
    locked = tree.query(route_buffer(), predicate='intersects')
    return SimpleNamespace(xz=xz, vertices=vertices, faces=faces, kind=kind, curb=curb,
                           base=base, built=base if built is None else built, tree=tree, locked=locked)


def locate(g, points):
    """First containing face at float32 XZ precision and its barycentric weights."""
    coords = points.reshape(-1, 2).astype('<f4').astype(float)
    pts = sh.points(coords)
    query, face = g.tree.query(pts, predicate='intersects')
    first = np.full(len(pts), len(g.kind), int)
    np.minimum.at(first, query, face)
    outside = first == len(g.kind)
    if np.any(outside):
        first[outside] = g.tree.nearest(pts[outside])
        distance = sh.distance(pts[outside], g.tree.geometries[first[outside]])
        if distance.max() > .0001:
            raise ValueError('A road contact left the PG01 mesh')
    tri = g.xz[first]
    x, z = (coords-tri[:, 0]).T
    ax, az = (tri[:, 1]-tri[:, 0]).T
    bx, bz = (tri[:, 2]-tri[:, 0]).T
    det = ax*bz-az*bx
    u, v = (x*bz-z*bx)/det, (z*ax-x*az)/det
    return first, np.column_stack((1-u-v, u, v))


def strips(g, offset=False):
    """Sample at most 50 cm apart. Estimate heading from a full wheelbase."""
    rows = []
    for i, f in enumerate(layer('roads')['features']):
        motor = f['kind'] in ('major_road', 'minor_road') or f['detail'] in ('living_street', 'busway')
        if f['tunnel'] or not (motor or (f['detail'] == 'tram' and not offset)):
            continue
        line = np.asarray(f['xz'])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        n = max(1, int(np.ceil(s[-1]/.5)))
        ds = s[-1]/n
        stations = np.arange(n)*ds+ds/2

        def at(distance):
            return np.column_stack([np.interp(stations+distance, s, c) for c in line.T])

        tangent = at(AXLE)-at(-AXLE)
        tangent /= np.linalg.norm(tangent, axis=1)[:, None]
        right = tangent[:, [1, 0]]*[1, -1]
        shift = min(1.45, width(f)-1.14)
        for lane in ((-shift, shift) if offset else (0.,)):
            centre = at(0) + right*lane
            points = (centre[:, None, :] + TYRES[None, :, :1]*tangent[:, None, :]
                      + TYRES[None, :, 1:]*right[:, None, :])
            rows.append((np.full(n, i), np.full(n, motor), np.full(n, ds), centre, tangent, points))
    feature, motor, ds, centre, tangent, points = [np.concatenate(a) for a in zip(*rows)]
    face, coeff = locate(g, points)
    road = motor & (g.kind[face].reshape(-1, 5)[:, :4] < 2).all(axis=1)
    contact = sp.csr_matrix((coeff.ravel(), g.faces[face].ravel(), np.arange(len(face)+1)*3),
                            shape=(len(face), len(g.vertices)))
    y = (g.base[face]*coeff).sum(axis=1).reshape(-1, 5)
    built = (g.built[face]*coeff).sum(axis=1).reshape(-1, 5)
    return SimpleNamespace(feature=feature, motor=motor, ds=ds, centre=centre, tangent=tangent,
                           road=road, contact=contact, y=y, built=built)


def attitude(heights):
    fl, fr, rl, rr = heights[:4]
    return (((fr-fl)+(rr-rl))/(4*HALF_TRACK), ((fl-rl)+(fr-rr))/(4*AXLE), (fl+rr-fr-rl)*.25)


def interpolation(vertices):
    """Each point takes a weighted sum of at most nine adjacent controls."""
    def axis(t):
        i = np.floor(t+.5).astype(int)
        return np.column_stack((i-1, i, i+1)), np.column_stack(weights(t-i))

    i, a = axis((vertices[:, 0]-X0)/PITCH)
    j, b = axis((vertices[:, 1]-Z0)/PITCH)
    values = a[:, None, :]*b[:, :, None]
    nodes = i[:, None, :]+j[:, :, None]*GRID[1]
    count = np.prod(GRID)
    spline = sp.csr_matrix((values.ravel(), nodes.ravel(), np.arange(len(i)+1)*9),
                           shape=(len(i), count))
    spline.eliminate_zeros()
    return spline


def basis(g, s):
    """No analytic or baked spline support within the protected route."""
    spline = interpolation(g.vertices)
    count = np.prod(GRID)
    roll, pitch, twist = np.abs(attitude(s.y.T))
    steep = s.road & ((roll > .067) | (pitch > .16) | (twist > .029))
    steep |= ~s.motor & ((roll > .10) | (pitch > .20))
    z, x = np.unravel_index(np.arange(count), GRID)
    controls = np.column_stack((x*PITCH+X0, z*PITCH+Z0))
    active = cKDTree(s.centre[steep]).query(controls, distance_upper_bound=27)[0] < 27
    protected = np.unique(g.faces[g.locked])
    active[np.unique(spline[protected].indices)] = False
    candidates = np.flatnonzero(active)
    active[candidates[on_route(controls[candidates])]] = False

    # The curvature penalty extends one control past the free boundary.
    def second_difference(step):
        used = np.flatnonzero(active)
        centre = np.unique(np.r_[used, used+step, used-step])
        index = centre[:, None]+np.array([-step, 0, step])
        return sp.csr_matrix((np.tile([1, -2, 1], len(centre)), index.ravel(),
                              np.arange(len(centre)+1)*3), shape=(len(centre), count))[:, active]

    curvature = sp.vstack([second_difference(1), second_difference(GRID[1])])
    return spline[:, active], controls[active], curvature, active


def gradients(g, spline, base):
    """X and Z derivatives on each plane, excluding the raised curb step."""
    touched = np.flatnonzero(np.any(np.diff(spline.indptr)[g.faces] > 0, axis=1))
    faces = g.faces[touched]
    tri = g.vertices[faces]
    span = tri[:, 1:] - tri[:, :1]
    area = np.abs(np.linalg.det(span))*.5
    mat = np.linalg.inv(span)
    gradient = np.concatenate([-mat.sum(axis=2, keepdims=True), mat], axis=2)

    def along(axis):
        return sp.csr_matrix((gradient[:, axis].ravel(), faces.ravel(), np.arange(len(faces)+1)*3),
                             shape=(len(faces), len(g.vertices)))

    x, z = along(0), along(1)
    return x@spline, z@spline, x@base, z@base, tri.mean(axis=1), area, g.kind[touched]


def boundaries():
    lines = [sh.segmentize(polygon(b).boundary, 2.5) for b in layer('buildings')]
    edges, parcel = sh.get_coordinates(lines, return_index=True)
    return lines, edges, parcel


def plots(active):
    """Keep a gentle gradient under each house while allowing the whole pad to move."""
    lines, edges, parcel = boundaries()
    centres = sh.get_coordinates(sh.centroid(lines))
    y = ungraded(*edges.T)
    median = np.array([np.median(y[parcel == j]) for j in range(len(lines))])
    boundary = interpolation(edges)[:, active]
    centre = interpolation(centres)[:, active]
    return boundary-centre[parcel], y-median[parcel]


def wheel_rows(s):
    contact = s.contact[s.road.repeat(5)]
    return attitude([contact[i::5] for i in range(4)])


def fit(g, s):
    spline, controls, curvature, active = basis(g, s)
    h = np.zeros(len(g.vertices))
    h[g.faces] = g.base-g.curb
    X, Z, gx, gz, centre, area, kind = gradients(g, spline, h)
    road, walk = kind < 2, kind == 2
    distance, nearest = cKDTree(s.centre[s.road]).query(centre)

    # Follow the direction of the original grade along each feature. Smooth
    # bumps over 8 m and blend through junctions in a single shared field.
    prior = np.zeros(len(s.feature))
    for i in np.unique(s.feature[s.road]):
        pick = s.feature == i
        step = s.ds[pick][0]
        prior[pick] = gaussian_filter1d(s.y[pick, 4], 8./step, order=1, mode='reflect')/step
    target = np.clip(prior[s.road], -.125, .125)
    tx, tz = s.tangent[s.road][nearest].T
    along = np.clip(.34*(gx*tx+gz*tz)+.66*target[nearest], -.129, .129)
    cross = np.clip(gx*tz-gz*tx, -.021, .021)
    blend = np.where(road, 1., np.where(walk, .38*np.clip((9-distance)/6, 0, 1), 0.))
    scale = np.minimum(1, np.where(walk, .22, .37)/np.maximum(1.e-10, np.hypot(gx, gz)))
    aimx = (along*tx+cross*tz)*blend + gx*scale*(1-blend)
    aimz = (along*tz-cross*tx)*blend + gz*scale*(1-blend)
    size = np.sqrt(np.clip(area/4, .0025, 2.5))
    importance = size*np.select([road, walk], [1.73, .31], default=.17)

    bank, grade, twist = wheel_rows(s)
    roll0, pitch0 = bank@h, grade@h
    rolls, pitches = bank@spline, grade@spline
    pad, relief = plots(active)
    outer = strips(g, offset=True)
    outer_bank, outer_grade, outer_twist = wheel_rows(outer)
    # Keep both verges of the hillside parking rows suitable for the parked fleet.
    names = np.array([r['name'] for r in layer('roads')['features']])
    bays = np.isin(names[outer.feature[outer.road]], ('K Závěrce', 'Pod Závěrkou'))
    parking = outer_grade[bays]

    limits = [(parking@spline, parking@h, .086, 3.6),
              (pitches, pitch0, .152, 3.6), (rolls, roll0, .060, 2.1),
              (twist@spline, twist@h, .007, 7.0), (outer_bank@spline, outer_bank@h, .070, 1.6),
              (outer_grade@spline, outer_grade@h, .152, 2.4),
              (outer_twist@spline, outer_twist@h, .009, 9.0), (pad, relief, 1.45, .14)]
    rows, rhs = [], []

    def add(matrix, goal, weight):
        rows.append(matrix.multiply(weight[:, None]) if isinstance(weight, np.ndarray) else matrix*weight)
        rhs.append(goal*weight)

    add(rolls, np.clip(roll0, -.019, .019)-roll0, 1.1)
    add(pitches, np.clip(.27*pitch0+.73*target, -.135, .135)-pitch0, .82)
    add(twist@spline, -(twist@h), 1.30)
    add(X, aimx-gx, importance)
    add(Z, aimz-gz, importance)
    add(pad, np.clip(relief*.65, -.82, .82)-relief, .10)
    add(curvature, np.zeros(curvature.shape[0]), .04)
    add(sp.eye(len(controls)), np.zeros(len(controls)), .007)
    a, b = sp.vstack(rows, format='csr'), np.concatenate(rhs)
    normal, demand = a.T@a, a.T@b

    # Four refinement passes add one-sided penalties only for remaining
    # outliers. All limits are soft to avoid steps at the fixed boundary.
    for step in range(5):
        if step:
            dx, dz = gx+X@solution, gz+Z@solution
            norm = np.hypot(dx, dz)
            bound = np.select([road, walk], [.164, .29], default=.54)
            high = norm > bound
            wx, wz = dx[high]/norm[high], dz[high]/norm[high]
            residual = bound[high] - wx*gx[high] - wz*gz[high]
            extra = np.sqrt(size[high])*np.select([road[high], walk[high]], [2.25, .55], default=.138)
            c = X[high].multiply((wx*extra)[:, None]) + Z[high].multiply((wz*extra)[:, None])
            normal += c.T@c
            demand += c.T@(residual*extra)
            for matrix, initial, cap, weight in limits:
                current = initial+matrix@solution
                high = np.abs(current) > cap
                c = matrix[high]*weight
                residual = np.sign(current[high])*cap-initial[high]
                normal += c.T@c
                demand += c.T@(residual*weight)
        solution = spsolve(normal.tocsc(), demand, permc_spec='MMD_AT_PLUS_A', use_umfpack=False)
    if not np.all(np.isfinite(solution)):
        raise ValueError('Non-finite road grade correction')
    delta = np.rint(solution*SCALE).astype(int)
    result = np.column_stack((controls, delta))
    buf = io.StringIO()
    np.savetxt(buf, result[delta != 0], fmt='%d', delimiter=',', header='x_m,z_m,delta_tenth_mm', comments='')
    return buf.getvalue()


def verify(g, centre):
    z, x = np.nonzero(load_controls())
    controls = np.column_stack((x*PITCH+X0, z*PITCH+Z0))
    if np.any(on_route(controls)):
        raise ValueError('A grade correction overlaps the protected route')
    # The street bake closes tile seams by moving one-sided seam vertices.
    from street import terrain, tile_seams
    seams = tile_seams()
    expected = (terrain(*g.vertices.T, seams)[g.faces]+g.curb).astype('<f4')
    ramp_faces = np.zeros(len(g.faces), dtype=bool)
    if not np.array_equal(g.built, expected):
        # Rebuild the local cuts. Their new points use the original triangle
        # planes, with an additional height profile at the four dropped kerbs.
        from street import Openings, tiles, triangles
        layers = make_layers()
        openings = Openings(layers['road'])
        pad = recycling.strip()
        route = sh.LineString(samples()[:, [1, 3]])
        levels = {}
        ramp_heights = {}
        for tile in tiles():
            rect = sh.box(*tile)
            near = sh.distance(route, rect) < 170
            if sh.intersects(rect, pad):
                faces = triangles(layers['grass'], tile, near)
                recycling.cut_grass(faces, pad, [], levels, lambda x, z: elevation(x,z) + CURB)
            if sh.intersects(rect, openings.footprint):
                faces = triangles(layers['sidewalk'], tile, near)
                xy = faces.astype(float)
                altered = openings.grade(faces, terrain(xy[:, :, 0], xy[:, :, 1], seams))
                if altered is not None:
                    xy, y = altered
                    ramp_heights.update((face.tobytes(), height) for face, height in zip(xy.astype('<f4'), y.astype('<f4')))
        for face in np.flatnonzero(np.any(g.built != expected, axis=1)):
            if g.kind[face] == 2:
                height = ramp_heights.get(g.xz[face].astype('<f4').tobytes())
                if height is not None:
                    expected[face] = height
                    ramp_faces[face] = True
            elif g.kind[face] in (1, 3):
                for corner, point in enumerate(g.xz[face]):
                    expected[face, corner] = levels.get(tuple(point), expected[face, corner])
    if not np.array_equal(g.built, expected):
        raise ValueError('Ground.bytes and the current height source differ. Rebuild street.py')
    locked = g.locked[~ramp_faces[g.locked]]
    if not np.array_equal(g.built[locked], g.base[locked]):
        raise ValueError('Grade changed a triangle touching the protected 3.1 m corridor')
    lines, edges, parcel = boundaries()
    y = elevation(*edges.T)
    lo, hi = np.full(len(lines), np.inf), np.full(len(lines), -np.inf)
    np.minimum.at(lo, parcel, y)
    np.maximum.at(hi, parcel, y)
    if (hi-lo).max() > 6:
        raise ValueError('Review steep foundations on the hillside')
    print(f'{len(lines)} footprints, largest ground height range {(hi-lo).max():.2f} m')
    print(f'{len(locked)} protected faces unchanged, {len(g.locked)-len(locked)} sidewalk faces fit the mapped kerbs')
    print(f'Heights and curbs verified on {len(g.faces)} faces')
    for name, s in [('Centre', centre), ('Offsets', strips(g, offset=True))]:
        if np.sum(s.ds[s.motor & ~s.road]) > (0 if name == 'Centre' else 12):
            raise ValueError(f'{name} road shoulders no longer match the wheel strips')
        roll, pitch, twist = np.abs(attitude(s.built[s.road].T))
        distance = s.ds[s.road].sum()
        print(f'{name} {distance:.1f} m, peak bank {roll.max():.2%}, grade {pitch.max():.2%}, '
              f'twist {twist.max()*100:.2f} cm')
        if roll.max() > .13 or pitch.max() > .18 or twist.max() > .03:
            raise ValueError(f'Steep {name.lower()} wheel contact')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true', help='fit and save road-grade.csv before rebaking')
    mode.add_argument('--check', action='store_true', help='verify the baked PG01 without solving')
    mode.add_argument('--check-fit', action='store_true', help='also regenerate and compare the corrections')
    args = parser.parse_args()
    if args.write or args.check_fit:
        original = control_mesh()
        controls = fit(original, strips(original))
    if args.write:
        FILE.write_text(controls, encoding='ascii', newline='\n')
        print(f'Wrote {FILE.name}. Rebuild street heights and adjacent scenery.')
    else:
        ground = read_ground()
        verify(ground, strips(ground))
        if args.check_fit:
            if FILE.read_text(encoding='ascii') != controls:
                raise ValueError('road-grade.csv is stale for this district')
            print('Regenerated a matching spline')
