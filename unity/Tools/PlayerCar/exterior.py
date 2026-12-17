"""Give the MotorPool crossover real front door apertures in the player pack.

Car coordinates use metres, +X right, +Y up and +Z forward. Only door batches
are stored relative to hinges; the fixed shell and lights keep their origins.
"""
import math

import numpy as np
from shapely import get_coordinates
from shapely.geometry import MultiPoint, Polygon

import playercar as pc


HINGE_X = .845
HINGE_Z = .765
MAX_OPEN = 60
MIRROR_SETBACK = .158

# The original dark sill moulding finishes just below the cut. The lower
# corners break the long shut line before it meets the rear and front posts.
LOWER = np.array([
    [-.166, .299], [-.146, .890], [.755, .864],
    [.742, .312], [.709, .274], [-.137, .274],
])
# The greenhouse's shallow lower band must move with the door as well.
BELT = np.array([[-.146, .857], [-.146, .949], [.755, .923], [.755, .832]])
SILL_GAP = .004
PANE_MARGIN = .021


def hinge(side):
    return np.array([side * HINGE_X, 0., HINGE_Z])


def swing(points, side, angle):
    """Position hinge-local points at an outward opening, in degrees."""
    a = math.radians(-side * angle)
    c, s = math.cos(a), math.sin(a)
    rotation = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
    return np.asarray(points) @ rotation + hinge(side)


def planes(ring):
    """Signed distances whose negative half-spaces enclose a ring in ZY."""
    start = np.asarray(ring, float)
    delta = np.roll(start, -1, axis=0) - start
    normal = np.column_stack((-delta[:, 1], delta[:, 0]))
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    reverse = np.sum(normal * (start.mean(0) - start), axis=1) > 0
    normal[reverse] *= -1
    return np.column_stack((normal, -np.sum(normal * start, axis=1)))


def attributes(batch):
    """Position, normal, colour and UV, in that order, for interpolation."""
    p = batch['positions']
    uv = batch['uvs'] if batch['uvs'] is not None else np.zeros((len(p), 2))
    return np.column_stack((p, batch['normals'], batch['colors'], uv))


def split_polygon(poly, distance):
    inside, outside = [], []
    for i, a in enumerate(poly):
        j = (i + 1) % len(poly)
        d, e = distance[i], distance[j]
        if d <= 0:
            inside.append(a)
        if d >= 0:
            outside.append(a)
        if d * e < 0:
            edge = a + (poly[j] - a) * (d / (d - e))
            inside.append(edge)
            outside.append(edge)
    return np.asarray(inside), np.asarray(outside)


def clip(poly, boundaries, inset=0.):
    """Cut one polygon against a convex section and retain each outside piece."""
    remainder = []
    for z, y, offset in boundaries:
        distance = z * poly[:, 2] + y * poly[:, 1] + offset + inset
        if np.all(distance <= 0):
            continue
        if np.all(distance >= 0):
            remainder.append(poly)
            return None, remainder
        poly, outside = split_polygon(poly, distance)
        if len(outside) > 2:
            remainder.append(outside)
        if len(poly) < 3:
            return None, remainder
    return poly, remainder


def triangles(polygons):
    return [poly[[0, i, i + 1]] for poly in polygons for i in range(1, len(poly) - 1)]


def from_faces(template, polygons, name=None, part=None):
    points = np.asarray(triangles(polygons), dtype=np.float32)
    if not len(points):
        raise ValueError('No faces for ' + (name or template['name']))
    area = np.cross(points[:, 1, :3] - points[:, 0, :3], points[:, 2, :3] - points[:, 0, :3])
    aligned = np.einsum('ij,ij->i', area, points[:, :, 3:6].sum(1))
    points = points[aligned > 1e-9].reshape(-1, points.shape[2])
    if not len(points):
        raise ValueError('No nondegenerate faces for ' + (name or template['name']))
    normal = points[:, 3:6]
    normal = normal / np.linalg.norm(normal, axis=1)[:, None]
    return dict(template, name=name or template['name'], part=part or template['part'],
                positions=points[:, :3], normals=normal, colors=np.rint(points[:, 6:10]).astype('u1'),
                uvs=points[:, 10:12] if template['uvs'] is not None else None,
                indices=np.arange(len(points), dtype=np.int32).reshape(-1, 3))


def components(batch):
    """Faces in the same source patch share indices, even across quad seams."""
    index = batch['indices']
    parent = list(range(len(batch['positions'])))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in index:
        a = root(a)
        parent[root(b)] = a
        parent[root(c)] = a
    groups = {}
    for i, face in enumerate(index):
        groups.setdefault(root(face[0]), []).append(i)
    return list(groups.values())


def component_kind(points, scale):
    # Mirror cap, stalk and lens are complete small primitives. Moving the
    # whole hardware keeps their faces and the original atlas samples intact.
    p = points / scale
    p[:, 0] = np.abs(p[:, 0])
    lo, hi = p.min(0), p.max(0)
    if np.all(lo >= [.785, .950, .775]) and np.all(hi <= [.968, 1.080, 1.051]):
        return 'mirror'
    # The painted-on lower seams at B pillar and hinge are replaced by gaps.
    if hi[2] - lo[2] < .040 and hi[1] - lo[1] > .70 and lo[0] > .80:
        if abs(.5 * (hi[2] + lo[2]) + .172) < .013 or abs(.5 * (hi[2] + lo[2]) - .818) < .013:
            return 'seam'
    return ''


def flank_mask(car, batch):
    """Find the continuous source flank by matching its actual loft vertices."""
    points = batch['positions'] / car.scale
    profile = []
    for x, y, z in points:
        low = car.side_base(z)
        v = (y - low) / (car.top(z) - low) if abs(car.top(z) - low) > 1e-6 else -1
        if abs(x) < .65 or not -1e-5 <= v <= 1.00001:
            profile.append(False)
            continue
        ref = car.flank(1, z, min(1., max(0., v)))
        profile.append(abs(abs(x) - ref[0]) < 4e-6)
    return np.asarray(profile)[batch['indices']].all(1)


def boundary_edges(tris):
    """Return oriented exterior edges while joining equal split vertices."""
    edges = {}
    for face in tris:
        for i, a in enumerate(face):
            b = face[(i + 1) % len(face)]
            key = tuple(sorted((tuple(a[:3].round(6)), tuple(b[:3].round(6)))))
            if key in edges:
                del edges[key]
            else:
                edges[key] = (a[:3], b[:3])
    return list(edges.values())


def patch(mesh, corners, hint, color):
    mesh.patch(np.asarray(corners), hint, color)


def cap(mesh, face, hint, color):
    # The one repeated corner makes a single triangle after Mesh.export
    # discards the degenerate half of this quad.
    a, b, c = face[:, :3]
    patch(mesh, [[a, c], [b, b]], hint, color)


def pack_detail(mesh, template, name=None, part=None):
    detail = mesh.export('Trim', 3)
    if template['uvs'] is not None:
        uv = pc.cells()['white'].mean(0)
        detail['uvs'] = np.broadcast_to(uv, (len(detail['positions']), 2)).copy()
    return dict(template, name=name or template['name'], part=part or template['part'],
                **{k: detail[k] for k in ('positions', 'normals', 'colors', 'uvs', 'indices')})


def combine(a, b):
    result = dict(a)
    for field in ('positions', 'normals', 'colors', 'uvs'):
        if a[field] is not None:
            result[field] = np.concatenate((a[field], b[field]))
    result['indices'] = np.concatenate((a['indices'], b['indices'] + len(a['positions'])))
    return result


def bead(mesh, centre, along, across, depth, color, sides=14):
    """A filled small oval in the plane defined by two vectors."""
    a = np.linspace(0., math.tau, sides + 1)
    ring = np.cos(a)[:, None] * along + np.sin(a)[:, None] * across
    mesh.patch([centre + ring, centre + depth + ring * .84, centre + depth + ring * .01],
               depth / np.linalg.norm(depth), color)


def jamb(mesh, edges, side, lower):
    # Keep the tread flat until it is inboard of the moving card, then
    # meet the higher cabin floor.
    for a, b in edges:
        distances = np.array([a[[2, 1]], b[[2, 1]]]) @ lower[:, :2].T + lower[:, 2]
        cut = np.max(np.abs(distances - SILL_GAP), axis=0) < 2e-6
        if not cut.any() or cut[1]:  # leave the top of the aperture open
            continue
        cy, cz = (a[1:] + b[1:]) * .5
        edge = b - a
        normal = np.cross(edge, [side, 0, 0])
        inside = np.array([0., .55 - cy, .29 - cz])
        if normal @ inside < 0:
            normal = -normal
        a0, b0 = a.copy(), b.copy()
        a0[0] -= side * .012
        b0[0] -= side * .012
        a1, b1 = a.copy(), b.copy()
        a1[0] -= side * .078
        b1[0] -= side * .078
        patch(mesh, [[a, b], [a0, b0]], normal, pc.color('3c4245'))
        patch(mesh, [[a0, b0], [a1, b1]], normal, pc.color('232a2e'))
        if cut[4]:  # the level sill between the two rounded corners
            a2, b2 = [side * .711, .319, a1[2]], [side * .711, .319, b1[2]]
            patch(mesh, [[a1, b1], [a2, b2]], [0, 1, 0], pc.color('2d3639'))


def door_card(mesh, skin, side):
    def inboard(p):
        p = p.copy()
        p[..., 0] -= side * .054
        p[..., 2] += .029 * np.clip((.1 - p[..., 2]) / .26, 0, 1)
        p[..., 2] -= .034 * np.clip((p[..., 2] - .48) / .27, 0, 1)
        p[..., 1] += .012 * np.clip((.50 - p[..., 1]) / .23, 0, 1)
        return p

    for face in triangles(skin):
        inner = inboard(face[:, :3])
        mid = inner[:, 1].mean()
        color = '293239' if mid > .70 else '3a454b' if mid > .48 else '262f36'
        cap(mesh, inner, [-side, 0, 0], pc.color(color))
    for a, b in boundary_edges(triangles(skin)):
        edge = b - a
        normal = np.cross(edge, [side, 0, 0])
        outward = np.array([0., (a[1] + b[1]) * .5 - .55, (a[2] + b[2]) * .5 - .29])
        if normal @ outward < 0:
            normal = -normal
        patch(mesh, [[a, b], [inboard(a), inboard(b)]], normal, pc.color('354046'))

    # Padded pull, small release, and lower speaker. All are inside the
    # metal return and sit outboard of the fixed seat and fascia.
    points = [[side * .752, .668, -.036], [side * .728, .668, .018],
              [side * .724, .656, .241], [side * .742, .644, .323],
              [side * .768, .628, .363]]
    for a, b in zip(points[:-1], points[1:]):
        a, b = np.asarray(a), np.asarray(b)
        profile = np.array([[0, -.018, 0], [0, .019, 0], [side * .028, .018, 0],
                            [side * .028, -.027, 0], [0, -.018, 0]])
        mesh.patch([a + profile, b + profile], [[-side, -.7, 0], [-side, .5, 0], [0, 1, 0],
                                                [side, -1, 0], [-side, -.7, 0]], pc.color('192126'))
    bead(mesh, np.array([side * .744, .752, .226]), [0, .019, 0], [0, 0, .058],
         np.array([-side * .010, 0, 0]), pc.color('151b20'))
    bead(mesh, np.array([side * .736, .754, .219]), [0, .009, 0], [0, 0, .031],
         np.array([-side * .005, 0, 0]), pc.color('afbac1'))
    bead(mesh, np.array([side * .738, .399, .474]), [0, .059, 0], [0, 0, .067],
         np.array([-side * .010, 0, 0]), pc.color('131b21'))


def sash(mesh, pane, side):
    # Follow the source glass outline. The metal section sits just outside
    # the tinted pane, and a narrow rubber lip holds the transparent edge.
    faces = attributes(pane)[pane['indices']]
    centre = pane['positions'].mean(0)

    def lip(p, radial, x):
        q = p.copy()
        out = q[1:] - centre[1:]
        q[1:] += radial * out / np.linalg.norm(out)
        q[0] += side * x
        return q

    for a, b in boundary_edges(faces):
        outside = [lip(a, .012, .002), lip(b, .012, .002)]
        inside = [lip(a, -.003, .002), lip(b, -.003, .002)]
        back = [lip(a, .012, -.006), lip(b, .012, -.006)]
        edge = b - a
        normal = np.cross(edge, [side, 0, 0])
        if normal @ (a - centre) < 0:
            normal = -normal
        patch(mesh, [outside, inside], [side, 0, 0], pc.color('23292f'))
        patch(mesh, [back, [lip(a, -.003, -.006), lip(b, -.003, -.006)]],
              [-side, 0, 0], pc.color('252e33'))
        patch(mesh, [outside, back], normal, pc.color('323c41'))

    # Upper belt cap links the glazing and inner card behind the hinge.
    z_span = np.linspace(-.115, .677, 8)
    for z0, z1 in zip(z_span[:-1], z_span[1:]):
        outer = [[side * .774, .888 - .028 * z, z] for z in (z0, z1)]
        inner = [[side * .747, .869 - .028 * z, z] for z in (z0, z1)]
        patch(mesh, [outer, inner], [0, 1, 0], pc.color('232a2e'))


def mirror_depth(point, housing):
    distances = pc.ray_distances(point, [0., 0., 1.], housing)
    hit = distances.min(initial=math.inf)
    if not math.isfinite(hit):
        raise ValueError('Mirror glass exceeds its housing')
    faces = housing[np.abs(distances - hit) < 1e-7]
    normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    slopes = np.abs(normals[:, 2]) / np.linalg.norm(normals, axis=1)
    # Set the glass 1.5 mm off the nearest face along its normal. Limit the
    # depth change to 10 mm at the shallow underside of the mount.
    return hit - .0015 / max(float(slopes.max()), .15)


def mirror_setback(points, indices, housing, clearance=.0005):
    """Extra depth needed to clear each housing facet across a whole mirror triangle."""
    normals = np.cross(housing[:, 1] - housing[:, 0], housing[:, 2] - housing[:, 0])
    rear = normals[:, 2] < -1e-10
    housing, normals = housing[rear], normals[rear]
    corners = housing[:, 0]
    slopes = normals[:, :2] / normals[:, 2, None]
    margin = clearance * np.linalg.norm(normals, axis=1) / -normals[:, 2]
    outlines = [Polygon(tri[:, :2]) for tri in housing]
    low, high = housing[:, :, :2].min(axis=1), housing[:, :, :2].max(axis=1)
    setback = np.zeros(len(points))
    for face in indices:
        tri = points[face]
        xy = tri[:, :2]
        near = ((low <= xy.max(axis=0)) & (high >= xy.min(axis=0))).all(axis=1)
        mirror = Polygon(xy)
        normal = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        slope = normal[:2] / normal[2]
        for j in np.flatnonzero(near):
            overlap = mirror.intersection(outlines[j])
            if overlap.is_empty:
                continue
            # The depth difference is linear over the shared projection, so
            # its maximum is at an overlap corner, including the edges.
            samples = get_coordinates(overlap)
            mirror_z = tri[0, 2] - (samples - xy[0]) @ slope
            housing_z = corners[j, 2] - (samples - corners[j, :2]) @ slopes[j]
            needed = (mirror_z - housing_z).max() + margin[j]
            setback[face] = np.maximum(setback[face], needed)
    return setback


def mirror_face(car, wrapped, template, tag, side):
    """Set a reflective insert directly against the stock mirror housing."""
    housing = np.asarray(triangles(wrapped))[:, :, :3]
    angle = np.linspace(0., math.tau, 17)
    radii = (.001, .78, .95, 1.)
    mesh = pc.Mesh()
    y = (car.top(car.front - .26) + .077) * car.scale - .013
    x = side * (car.w + .014) * car.scale
    z = (car.front - .26) * car.scale - MIRROR_SETBACK - .18
    profile = []
    for radius in radii:
        row = []
        for u in angle:
            point = np.array([x + side * .036 * radius * math.cos(u),
                              y + .022 * radius * math.sin(u), z])
            point[2] += mirror_depth(point, housing)
            row.append(point)
        profile.append(row)
    colors = np.array([pc.color(c) for c in ('a3b5bd', '98aab3', '82949e', '1a2024')])[:, None]
    patch(mesh, profile, [0, 0, -1], colors)
    mirror = pack_detail(mesh, template, 'Mirror', tag)
    points = mirror['positions']
    setback = mirror_setback(points.astype(float), mirror['indices'], housing)
    # The first ring is effectively the centre. Keep it level and join the
    # coincident ends of each ring before applying the interpolated depth.
    setback = setback.reshape(len(radii), len(angle))
    setback[0] = setback[0].max()
    setback[:, [0, -1]] = np.maximum(setback[:, 0], setback[:, -1])[:, None]
    points[:, 2] -= setback.ravel()
    return dict(mirror, metallic=.62, smoothness=.89)


def reverse_lights(car, turn):
    mesh = pc.Mesh()
    for side in (-1, 1):
        points = []
        for v in (.35, .43, .51):
            row = []
            for u in (.118, .24, .39, .52):
                t = .417 + (.85 - .417) * u + .021 * (v - .5)
                v0, v1 = .683 - .013 * u, .904 + .044 * u
                row.append(np.asarray(car.cap(-1, side * t, v0 + (v1 - v0) * v, .038)) * car.scale)
            points.append(row)
        patch(mesh, points, [side * .53, 0, -1], pc.color('e0e9ec'))
    return pack_detail(mesh, turn, 'reverse', 'reverse')


def finish(car, batches):
    """Cut, dress and hinge the two front doors, then add reverse and contact."""
    if not car.suv:
        raise ValueError('The door aperture is cut to the crossover profile')
    lookup = {(b['part'], b['name']): b for b in batches}
    panes = {s: lookup[('window' + side, 'window' + side)]
             for s, side in ((-1, 'L'), (1, 'R'))}
    window_regions = {
        s: planes(MultiPoint(b['positions'][:, [2, 1]]).convex_hull.exterior.coords[:-1])
        for s, b in panes.items()
    }
    lower = planes(LOWER)
    belt = planes(BELT)
    rest = []
    stores = ('Paint', 'Trim', 'Fittings', 'skin', 'frame', 'mirror')
    moving = {side: {key: [] for key in stores} for side in panes}
    shell = pc.Mesh()

    for batch in batches:
        part, name = batch['part'], batch['name']
        if part.startswith('window'):
            continue
        if part in ('turnL', 'turnR'):
            side = -1 if part == 'turnL' else 1
            mirror = batch['positions'][batch['indices']].mean(1)[:, 1] > .86
            rest.append(pc.subset(batch, ~mirror, name))
            child = pc.subset(batch, mirror, 'Repeater', 'door' + part[-1])
            child['positions'][:, 2] -= MIRROR_SETBACK
            moving[side]['Repeater'] = child
            continue
        if part not in ('body', 'innerShell', 'cabin'):
            rest.append(batch)
            continue

        faces = attributes(batch)[batch['indices']]
        if part == 'cabin':
            # This street-car panel spans the cabin at belt height to hide
            # the ground through the windows. A real floor lives below the
            # rocker in the completed player cockpit.
            p = faces[:, :, :3]
            old_floor = (np.ptp(p[:, :, 0], axis=1) > 1.30) & (np.ptp(p[:, :, 2], axis=1) > 2.50)
            rest.append(pc.subset(batch, ~old_floor, name))
            continue

        classes = {}
        if part == 'body' and name in ('Paint', 'Fittings', 'Inserts'):
            for component in components(batch):
                kind = component_kind(faces[component, :, :3].reshape(-1, 3), car.scale)
                if kind:
                    classes.update(dict.fromkeys(component, kind))
        profiled = flank_mask(car, batch) if part == 'body' and name == 'Paint' else np.zeros(len(faces), bool)
        fixed = []
        for i, face in enumerate(faces):
            side = int(np.sign(face[:, 0].mean()))
            if side == 0 or np.min(side * face[:, 0]) < .60:
                fixed.append(face)
                continue
            kind = classes.get(i)
            if kind == 'seam':
                continue
            if kind == 'mirror':
                mirror = face.copy()
                mirror[:, 2] -= MIRROR_SETBACK
                # The stock mirror started inside a fixed A-pillar. The
                # moving mount ends at the door's own belt instead.
                mirror[:, 0] = side * np.maximum(side * mirror[:, 0], .755)
                moving[side]['Trim' if name == 'Inserts' else name].append(mirror)
                if name in ('Paint', 'Inserts'):
                    moving[side]['mirror'].append(mirror)
                continue
            remaining = [face]
            if name in ('Paint', 'Inserts') and part == 'body':
                if profiled[i]:
                    panel, _ = clip(face, lower, SILL_GAP)
                    outer, remaining = clip(face, lower, -SILL_GAP)
                    if panel is not None:
                        moving[side]['Paint'].append(panel)
                        moving[side]['skin'].append(panel)
                    if outer is not None:
                        moving[side]['frame'].append(outer)
                elif face[:, 1].mean() < .82:
                    panel, _ = clip(face, lower, SILL_GAP)
                    _, remaining = clip(face, lower, -SILL_GAP)
                    if panel is not None:
                        moving[side]['Trim' if name == 'Inserts' else 'Paint'].append(panel)
            for piece in remaining:
                # Preserve the end-facing windscreen and backlight.
                side_normal = abs(piece[:, 3].mean()) > .55
                if name == 'Glass' or not side_normal or piece[:, 1].max() < .83:
                    fixed.append(piece)
                    continue
                relief = .027 if part == 'innerShell' else SILL_GAP
                _, outside_belt = clip(piece, belt, -relief)
                if part == 'body' and name in ('Paint', 'Fittings', 'Inserts'):
                    belt_piece, _ = clip(piece, belt, SILL_GAP)
                    if belt_piece is not None:
                        moving[side]['Trim' if name == 'Inserts' else name].append(belt_piece)
                for outside in outside_belt:
                    _, outside_pane = clip(outside, window_regions[side], -PANE_MARGIN)
                    fixed.extend(outside_pane)
        rest.append(from_faces(batch, fixed))

    trim = lookup[('body', 'Inserts')]
    paint = lookup[('body', 'Paint')]
    fittings = lookup[('body', 'Fittings')]
    for side, letter in ((-1, 'L'), (1, 'R')):
        tag = 'door' + letter
        data = moving[side]
        jamb(shell, boundary_edges(triangles(data['frame'])), side, lower)
        detail = pc.Mesh()
        door_card(detail, data['skin'], side)
        sash(detail, panes[side], side)
        items = [from_faces(paint, data['Paint'], 'Paint', tag),
                 combine(from_faces(trim, data['Trim'], 'Trim', tag), pack_detail(detail, trim, 'Trim', tag)),
                 from_faces(fittings, data['Fittings'], 'Fittings', tag),
                 dict(panes[side], name='Glass', part=tag, doubleSided=True),
                 mirror_face(car, data['mirror'], fittings, tag, side),
                 data['Repeater']]
        for batch in items:
            rest.append(dict(batch, positions=(batch['positions'] - hinge(side)).astype('<f4')))

    rest.append(pack_detail(shell, trim, 'Jambs and sills', 'body'))
    rest.append(reverse_lights(car, lookup[('turnL', 'turnL')]))
    shadow = pc.bake.contact()
    track, axle = car.hub(1)
    shadow['positions'] *= np.array([track, 1., axle])
    rest.append(shadow)
    return rest
