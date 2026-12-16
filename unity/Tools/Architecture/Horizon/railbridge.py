"""Scenic single-track plate-girder bridge southwest of Na Konvářce.

The rail and road axes come from the supplied OSM/Protomaps extract
(ODbL 1.0, see SOURCE.md). The steelwork, masonry, grades, gauge detail
and finishes are an original estimate for the game's view from the hill.
All geometry is outside the playable atlas. No collision rows are emitted.
"""

import json
from pathlib import Path

import numpy as np
import shapely as sh

BRIDGE_ID = 35184380174211
APPROACH_ID = 35184376412150
ROAD_ID = 35184398371630
TERRAIN_EDGE = -2160.0
ROAD_Y = 60.20
RAIL_Y = 65.25
SOFFIT_Y = 64.60
LEVEL_LENGTH = 18.0
TRACK_LENGTH = 33.0
GAUGE = 1.435
HEAD_WIDTH = .074

STEEL = (77, 89, 90)
FLANGE = (90, 101, 100)
EDGE = (111, 121, 117)
STEEL_DARK = (56, 61, 58)
RAIL_WEB = (95, 78, 64)
RAIL_HEAD = (139, 143, 137)
MASONRY = (150, 143, 126)
CONCRETE = (159, 152, 136)
MORTAR = (128, 122, 107)
BALLAST = (104, 100, 91)
SLEEPER = (104, 86, 66)


class Mesh:
    def __init__(self, name, smoothness, metallic=0.):
        self.name = name
        self.smoothness = smoothness
        self.metallic = metallic
        self.positions = []
        self.normals = []
        self.colors = []

    def face(self, points, outward, color):
        """Triangulate and orient each face, including a warped approach quad."""
        points = np.asarray(points, dtype='<f4').astype(float)
        for i in range(1, len(points) - 1):
            a, b, c = points[[0, i, i + 1]]
            cross = np.cross(b - a, c - a)
            if np.dot(cross, outward) < 0:
                b, c = c, b
                cross = -cross
            size = np.linalg.norm(cross)
            if size > 1e-8:
                self.positions.extend((a, b, c))
                self.normals.extend((cross / size,) * 3)
                self.colors.extend(((*color, 255),) * 3)

    def prism(self, bottom, top, color, omit=()):
        bottom, top = np.asarray(bottom), np.asarray(top)
        center = np.concatenate((bottom, top)).mean(axis=0)
        faces = [bottom, top]
        faces.extend(np.array([bottom[i], bottom[j], top[j], top[i]])
                     for i in range(4) for j in [(i+1) % 4])
        for i, face in enumerate(faces):
            if i not in omit:
                shade = .80 if i == 0 else 1.06 if i == 1 else 1.
                self.face(face, face.mean(axis=0) - center, tint(color, shade))

    def export(self):
        # MeshLibrary's existing white texture carries the opaque vertex colors.
        positions = np.asarray(self.positions, dtype='<f4')
        return {
            'name': self.name, 'part': 'static', 'mode': 'solid', 'texture': '',
            'smoothness': self.smoothness, 'metallic': self.metallic,
            'positions': positions, 'normals': np.asarray(self.normals, dtype='<f4'),
            'colors': np.asarray(self.colors, dtype='u1'),
            'indices': np.arange(len(positions), dtype='<u4'),
        }


def tint(color, factor):
    return tuple(min(255, round(v * factor)) for v in color)


class Alignment:
    """Bridge-local station (toward the southeast) and lateral offset."""
    def __init__(self, features):
        bridge, = (f for f in features if f['id'] == BRIDGE_ID and f['bridge'])
        road, = (f for f in features if f['id'] == ROAD_ID)
        ends = np.asarray(bridge['xz'], dtype=float)
        if ends[0, 1] < ends[-1, 1]:
            ends = ends[::-1]
        self.north, self.south = ends
        delta = self.south - self.north
        self.length = np.linalg.norm(delta)
        self.tangent = delta / self.length
        self.normal = self.tangent[[1, 0]] * (1., -1.)
        bridge_line = sh.LineString(ends)
        road_line = sh.LineString(road['xz'])
        crossing = bridge_line.intersection(road_line)
        if crossing.geom_type != 'Point':
            raise ValueError('Expected a single railway crossing in the horizon extract')
        self.crossing = np.array(crossing.coords[0])
        self.cross_station = bridge_line.project(crossing)
        road_station = road_line.project(crossing)
        forward = (np.array(road_line.interpolate(road_station + 1).coords[0])
                   - np.array(road_line.interpolate(road_station - 1).coords[0]))
        forward /= np.linalg.norm(forward)
        self.road_normal = forward[[1, 0]] * (1., -1.)
        if self.road_normal @ self.tangent < 0:
            self.road_normal = -self.road_normal
        # Place supports outside the 6.30 m terrain cut. The road crossing is
        # off-center in the mapped bridge, so the near seat needs a short return.
        projected_width = abs(self.road_normal @ self.normal) * 2.45
        keepout = (3.20 + projected_width) / (self.road_normal @ self.tangent)
        self.seat_north = min(0., self.cross_station - keepout)
        self.seat_south = max(self.length, self.cross_station + keepout)
        approaches = [np.asarray(f['xz'], dtype=float) for f in features
                      if f['id'] == APPROACH_ID and not f['bridge']]
        north = self.join(self.north, approaches)
        south = self.join(self.south, approaches)
        self.line = sh.LineString(np.concatenate((north[:0:-1], ends, south[1:])))
        self.start = self.line.project(sh.Point(self.north))

    @staticmethod
    def join(end, approaches):
        for segment in approaches:
            if np.linalg.norm(segment[0] - end) < .02:
                return segment
            if np.linalg.norm(segment[-1] - end) < .02:
                return segment[::-1]
        raise ValueError('Rail approach does not meet the mapped bridge end')

    def bridge(self, s, u, y):
        x, z = self.north + s * self.tangent + u * self.normal
        return x, y, z

    def track(self, s, u, y):
        t = self.start + s
        point = np.array(self.line.interpolate(t).coords[0])
        before = np.array(self.line.interpolate(t-.18).coords[0])
        after = np.array(self.line.interpolate(t+.18).coords[0])
        tangent = after - before
        tangent /= np.linalg.norm(tangent)
        x, z = point + u * tangent[[1, 0]] * (1., -1.)
        return x, y, z

    def road_offset(self, xyz):
        return (np.asarray(xyz)[..., [0, 2]] - self.crossing) @ self.road_normal


def beam(mesh, transform, start, end, inner, outer, low, high, color):
    """A box beam, optionally with a different elevation at each end."""
    low = np.broadcast_to(low, (2,))
    high = np.broadcast_to(high, (2,))
    corners = ((start, inner, 0), (end, inner, 1), (end, outer, 1), (start, outer, 0))
    mesh.prism([transform(s, u, low[k]) for s, u, k in corners],
               [transform(s, u, high[k]) for s, u, k in corners], color)


def ground_at(height, point):
    x, _, z = point
    if z > TERRAIN_EDGE:
        raise ValueError('Bridge geometry escaped the horizon')
    y = float(height(x, z))
    if not np.isfinite(y):
        raise ValueError('Missing terrain beneath the bridge')
    return y


def stone_face(mesh, frame, s, away, out, half, base, top, seed):
    """Subtle staggered masonry courses on the face visible from the road."""
    rng = np.random.default_rng(seed)
    mesh.face([frame(s, -half, base), frame(s, half, base),
               frame(s, half, top), frame(s, -half, top)], out, MORTAR)
    # Individual stone faces sit 12 mm proud of the dark recessed joints.
    lows = np.arange(base, top, .53)
    face = s - away*.012
    for i, low in enumerate(lows):
        high = min(top, low + .53)
        if high-low < .04:
            continue
        u = -half
        if i % 2:
            u += .41
            mesh.face([frame(face, -half, low+.014), frame(face, u-.016, low+.014),
                       frame(face, u-.016, high-.014), frame(face, -half, high-.014)],
                      out, tint(MASONRY, rng.uniform(.87, 1.02)))
        while u < half-.05:
            v = min(half, u + rng.uniform(.58, .92))
            mesh.face([frame(face, u+.016, low+.014), frame(face, v-.016, low+.014),
                       frame(face, v-.016, high-.014), frame(face, u+.016, high-.014)],
                      out, tint(MASONRY, rng.uniform(.86, 1.06)))
            u = v


def abutments(alignment, mesh, height):
    point = alignment.bridge
    half = 2.28
    for s, away in ((alignment.seat_north, -1), (alignment.seat_south, 1)):
        toe = s + away * 1.24
        limits = sorted((s, toe))
        uvs = ((s, -half), (toe, -half), (toe, half), (s, half))
        floor = min(ROAD_Y-.80, *(ground_at(height, point(k, u, 0))-.26 for k, u in uvs))
        # The visible street-facing stone panel replaces one face of the solid.
        mesh.prism([point(k, u, floor) for k, u in uvs],
                   [point(k, u, 64.41) for k, u in uvs],
                   MASONRY, omit=(5,))
        outward = np.array((-away * alignment.tangent[0], 0., -away * alignment.tangent[1]))
        stone_face(mesh, point, s, away, outward, half, floor, 64.41, 28 + away)
        cap_start, cap_end = sorted((s-away*.026, toe+away*.04))
        beam(mesh, point, cap_start, cap_end, -half-.09, half+.09, 64.40, 64.60, CONCRETE)
        for u in (-1.42, 1.42):
            beam(mesh, point, *limits, u-.25, u+.25, 64.58, 64.70, tint(CONCRETE, .84))
        for side in (-1, 1):
            wing(alignment, mesh, height, s, away, side)


def wing(alignment, mesh, height, s, away, side):
    point = alignment.bridge
    stations = s + away * np.array([.60, 1.78, 3.00, 4.48])
    offsets = side * np.array([2.10, 2.57, 3.14, 3.70])
    heights = np.array([ground_at(height, point(k, u, 0)) for k, u in zip(stations, offsets)])
    heights = np.maximum(heights+.24, np.linspace(64.27, 61.2, len(stations)))
    heights = np.minimum(64.27, heights)
    datum = min(ROAD_Y-.55, heights.min()-.35,
                *(ground_at(height, point(k, u, 0))-.33 for k, u in zip(stations, offsets)))
    for i in range(len(stations)-1):
        j = i + 1
        a, b = stations[i], stations[j]
        u, v = offsets[i], offsets[j]
        plan = ((a, u-.22, i), (b, v-.22, j), (b, v+.22, j), (a, u+.22, i))
        mesh.prism([point(k, w, datum) for k,w,_ in plan],
                   [point(k, w, heights[q]) for k,w,q in plan], tint(MASONRY, .96-.045*i))
        cap = ((a, u-.245, i), (b, v-.245, j), (b, v+.245, j), (a, u+.245, i))
        mesh.prism([point(k, w, heights[q]+.001) for k,w,q in cap],
                   [point(k, w, heights[q]+.105) for k,w,q in cap], CONCRETE)


def steelwork(alignment, mesh):
    frame = alignment.bridge
    a, b = alignment.seat_north-.37, alignment.seat_south+.39
    beam(mesh, frame, a, b, -1.50, 1.50, 64.83, 64.985, STEEL_DARK)
    for s in np.linspace(a+.27, b-.27, 9):
        beam(mesh, frame, s-.095, s+.095, -1.50, 1.50, SOFFIT_Y, 64.855, STEEL_DARK)
    for side in (-1, 1):
        u = 1.47 * side
        beam(mesh, frame, a, b, u-.057, u+.057, 64.67, 65.66, STEEL)
        beam(mesh, frame, a, b, u-.133, u+.133, SOFFIT_Y, 64.675, FLANGE)
        beam(mesh, frame, a, b, u-.142, u+.142, 65.646, 65.733, FLANGE)
        beam(mesh, frame, a, b, u-.165, u+.165, 65.728, 65.755, EDGE)
        outer = (u+min(0., side*.158), u+max(0., side*.158))
        for i, s in enumerate(np.linspace(a+.15, b-.15, 9)):
            w = .057 if i in (0, 8) else .037
            beam(mesh, frame, s-w, s+w, *outer, 64.684, 65.645, tint(FLANGE, .91))
            for y in (64.76, 65.04, 65.57):
                face = u + side*.158
                inner, outer_tip = sorted((face-side*.008, face+side*.021))
                beam(mesh, frame, s-.023, s+.023, inner, outer_tip, y-.020, y+.020,
                     tint(EDGE, .91))
        # Narrow maintenance walkway and two-bar guard rail outside the girder.
        lo, hi = sorted((side*1.58, side*1.99))
        beam(mesh, frame, a, b, lo, hi, 64.93, 65.02, FLANGE)
        post = side*1.94
        for y in (65.52, 65.98):
            beam(mesh, frame, a, b, post-.028, post+.028, y, y+.047, EDGE)
        for s in np.linspace(a+.07, b-.07, 8):
            beam(mesh, frame, s-.028, s+.028, post-.029, post+.029, 64.99, 66.034, FLANGE)


class Track:
    def __init__(self, alignment, height):
        self.alignment = alignment
        self.height = height
        self.ends = []
        for side in (-1, 1):
            s = alignment.cross_station + side*TRACK_LENGTH
            ground = ground_at(height, alignment.track(s, 0., 0.))
            self.ends.append(np.clip(ground+.28, RAIL_Y-.52, RAIL_Y+.52))

    def top(self, s):
        offset = s - self.alignment.cross_station
        d = abs(offset)
        if d <= LEVEL_LENGTH:
            return RAIL_Y
        blend = np.clip((d - LEVEL_LENGTH) / (TRACK_LENGTH - LEVEL_LENGTH), 0., 1.)
        blend = blend*blend*(3. - 2.*blend)
        # The surrounding land owns the grade away from the straight deck.
        # Limit the visually dressed transition to a modest slope.
        target = self.ends[int(offset > 0.)]
        return RAIL_Y + blend * (target - RAIL_Y)

    def ballast_edge(self, s, y, sign):
        ground = ground_at(self.height, self.alignment.track(s, sign*1.88, 0.))
        width = 1.88 + min(1.38, max(0., y-ground-.38) * 1.08)
        top = ground_at(self.height, self.alignment.track(s, sign*width, 0.))
        return self.alignment.track(s, sign*width, min(y-.31, top-.06))

    def ballast(self, mesh, stations, far_end):
        path = self.alignment.track
        for i, (left,right) in enumerate(zip(stations[:-1], stations[1:])):
            yl, yr = self.top(left), self.top(right)
            inner = [path(left,-1.34,yl-.275), path(right,-1.34,yr-.275),
                     path(right,1.34,yr-.275), path(left,1.34,yl-.275)]
            mesh.face(inner, (0, 1, 0), tint(BALLAST, .95+.025*(i%5)))
            for sign in (-1, 1):
                outer_a = self.ballast_edge(left, yl, sign)
                outer_b = self.ballast_edge(right, yr, sign)
                bed_a = path(left, sign*1.34, yl-.275)
                bed_b = path(right, sign*1.34, yr-.275)
                outward = np.array((0, .6, 0))
                outward[[0, 2]] = sign*self.alignment.normal
                mesh.face((outer_a, outer_b, bed_b, bed_a), outward, tint(BALLAST, .86+.026*(i%5)))
        # Closing earth face at the outer end, sunk to local ground across the cut.
        s = stations[far_end]
        y = self.top(s)
        left = self.ballast_edge(s, y, -1)
        right = self.ballast_edge(s, y, 1)
        out = np.zeros(3)
        out[[0, 2]] = self.alignment.tangent * (1 if far_end < 0 else -1)
        mesh.face((left, path(s, -1.34, y-.275), path(s, 1.34, y-.275), right),
                  out, tint(BALLAST, .87))

    def lay(self, bed, metal):
        center = self.alignment.cross_station
        first, last = center-TRACK_LENGTH, center+TRACK_LENGTH
        left = self.alignment.seat_north-.25
        right = self.alignment.seat_south+.25
        cuts = np.unique(np.r_[np.linspace(first,last,57), center-LEVEL_LENGTH,
                               center+LEVEL_LENGTH, left, right, 0., self.alignment.length])
        self.ballast(bed, cuts[cuts <= left], 0)
        self.ballast(bed, cuts[cuts >= right], -1)
        for i, s in enumerate(np.arange(first+.21,last-.17,.62)):
            y = self.top(s)
            # The steel floor lies just below the bridge sleepers. On land the
            # sleeper edges are embedded in the raised ballast shoulder.
            beam(bed, self.alignment.track, s-.119, s+.119, -1.23, 1.23,
                 y-.292, y-.146, tint(SLEEPER, .89+.027*(i%7)))
        gauge = (GAUGE + HEAD_WIDTH) / 2.
        for a,b in zip(cuts[:-1],cuts[1:]):
            y = np.array((self.top(a), self.top(b)))
            for u in (-gauge,gauge):
                # Approximate I section, polished heads and browned lower webs.
                beam(metal, self.alignment.track, a,b,u-.061,u+.061,y-.146,y-.117,RAIL_WEB)
                beam(metal, self.alignment.track, a,b,u-.020,u+.020,y-.118,y-.037,RAIL_WEB)
                beam(metal, self.alignment.track, a,b,u-.037,u+.037,y-.038,y,RAIL_HEAD)
        for u in (-.43,.43):
            beam(metal, self.alignment.track, left-.55,right+.57,u-.027,u+.027,
                 RAIL_Y-.146, RAIL_Y-.031, tint(RAIL_WEB,.85))


def build(features, height):
    """Return opaque distance-style PD01 batches for the scenic railway bridge."""
    alignment = Alignment(features)
    stone = Mesh('South railway bridge · masonry and bearings', .17)
    steel = Mesh('South railway bridge · plate girders and guard rails', .34, .27)
    bed = Mesh('South railway bridge · ballast and timber sleepers', .16)
    rail = Mesh('South railway bridge · running and inner check rails', .41, .32)
    abutments(alignment, stone, height)
    steelwork(alignment, steel)
    Track(alignment, height).lay(bed, rail)
    meshes = [mesh.export() for mesh in (stone, steel, bed, rail)]
    if any(mesh['positions'][:, 2].max() > TERRAIN_EDGE for mesh in meshes):
        raise ValueError('Bridge extends into the playable world')
    if sum(len(mesh['indices']) for mesh in meshes) // 3 > 10000:
        raise ValueError('South railway bridge exceeds the triangle budget')
    return meshes


def _check():
    """Run geometry checks on the archived alignment and a synthetic terrain."""
    features = json.loads(Path(__file__).with_name('horizon.json').read_text(encoding='utf-8'))['features']
    alignment = Alignment(features)

    def terrain(x, z):
        assert z <= TERRAIN_EDGE
        road = abs(alignment.road_offset((x, 0, z)))
        if road < 3.15:
            return ROAD_Y + .008*(x-alignment.crossing[0])
        return 63.53 + .018*(x-alignment.crossing[0]) - .026*(z-alignment.crossing[1])

    center = alignment.cross_station
    track = Track(alignment, terrain)
    samples = np.linspace(center-TRACK_LENGTH, center+TRACK_LENGTH, 661)
    grades = np.array([track.top(s) for s in samples])
    assert np.all(grades[np.abs(samples-center) <= LEVEL_LENGTH] == RAIL_Y)
    assert np.max(np.abs(np.diff(grades)/np.diff(samples))) <= .053
    assert .01 < abs(alignment.seat_north) < .50
    np.testing.assert_allclose(alignment.crossing, [27.337, -2203.307], atol=.002)

    meshes = build(features, terrain)
    assert 1 <= len(meshes) <= 6
    triangles = []
    for mesh in meshes:
        v, n = mesh['positions'].astype(float), mesh['normals'].astype(float)
        idx = mesh['indices'].reshape(-1, 3)
        tri = v[idx]
        cross = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
        assert np.isfinite(v).all() and np.isfinite(n).all()
        assert (v[:, 2] <= TERRAIN_EDGE).all() and len(v) < 65536
        assert np.all(np.einsum('ij,ij->i', cross, n[idx].sum(1)) > 1e-8)
        np.testing.assert_allclose(np.linalg.norm(n,axis=1), 1., atol=1e-6)
        assert mesh['colors'].shape == (len(v), 4)
        assert (mesh['colors'][:, 3] == 255).all()
        assert mesh['mode'] == 'solid' and mesh['part'] == 'static'
        triangles.append(tri)

    tris = np.concatenate(triangles)
    assert len(tris) <= 10000
    # The low abutment and wing walls never enter the road cut, including
    # their stone relief. Keep clearance through the entire skewed opening.
    stone = triangles[0]
    q = alignment.road_offset(stone)
    negative = q[q<0]
    positive = q[q>0]
    assert np.all((q < -3.15).all(1) | (q > 3.15).all(1))
    clear_width = float(positive.min()-negative.max())
    # All geometry projected over the road lies above the 4.2 m envelope.
    road_offsets = alignment.road_offset(tris)
    sky = (road_offsets.min(1)<3.15) & (road_offsets.max(1)>-3.15)
    lowest = float(tris[sky, :, 1].min())
    assert lowest-ROAD_Y > 4.2
    np.testing.assert_allclose(lowest,SOFFIT_Y, atol=.0001)

    # Opaque deck triangles cover the road opening across the full width.
    # Check projection through the center and toward both girder edges.
    road_lateral = np.linspace(-3.15, 3.15, 31)
    road_forward = np.array((-alignment.road_normal[1], alignment.road_normal[0]))
    deck_projection = sh.polygons(triangles[1][:, :, [0, 2]])
    deck_projection = sh.union_all(deck_projection[sh.area(deck_projection) > 1e-8])
    for advance in (-1.25, 0., 1.25):
        points = alignment.crossing + advance*road_forward + road_lateral[:, None]*alignment.road_normal
        assert sh.covers(deck_projection, sh.points(points)).all()

    # Rail running edge-to-edge is standard gauge on the level deck.
    rail = triangles[-1].reshape(-1, 3)
    v = rail[np.isclose(rail[:, 1],RAIL_Y,rtol=0.,atol=.00005)]
    u = (v[:, [0,2]]-alignment.north)@alignment.normal
    inside_span = ((v[:, [0,2]]-alignment.north)@alignment.tangent > .2)
    inside_span &= ((v[:, [0,2]]-alignment.north)@alignment.tangent < alignment.length-.2)
    np.testing.assert_allclose(np.abs(u[inside_span]).min(), GAUGE*.5, atol=.002)
    print(f'{len(meshes)} solid PD01 batches, {len(tris):,} triangles; winding, normals, deck projection and gauge pass.')
    print(f'{clear_width:.3f} m between inner wall limits, minimum soffit {lowest-ROAD_Y:.3f} m above road datum.')
    print(f'Crossing at {alignment.crossing.round(3)}, near seat extended {-alignment.seat_north:.3f} m.')


if __name__ == '__main__':
    _check()
