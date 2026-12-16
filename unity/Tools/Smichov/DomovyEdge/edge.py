"""Bake Smichov/DomovyEdge, the public edge of Ženské domovy.

The game loads this pack alongside Smichov/Domovy. Both metro stairheads,
the raised lift gate and cycle stands have matching PG01 obstacles baked by
street.py from proposed-collisions.json. The path inlays are visual only.

    python3 unity/Tools/Smichov/DomovyEdge/edge.py           # write the pack and rows
    python3 unity/Tools/Smichov/DomovyEdge/edge.py --check   # rebuild and compare

Map features: © OpenStreetMap contributors, ODbL 1.0 (sources.json).
Thicknesses, heights above the mapped 1 m, colours, stand and gate
dimensions are estimates. Both mapped steps have handrails. Rail profiles,
panel joints and tile layouts are estimates. E1 maps tactile paving. E2's
matching strip is illustrative. The wells remain flat. See README.md.
"""
import argparse
import gzip
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
from geometry import RES, write_pack  # noqa: E402
from buildings import rgb, tint  # noqa: E402
import domovy  # noqa: E402

PACK = RES / 'DomovyEdge.bytes'
ROWS = HERE / 'proposed-collisions.json'
SOURCES = HERE / 'sources.json'

# Stairhead. OSM gives the line and height=1. The rest is estimated.
STAIRHEADS = {'stairhead_e1': 30625500, 'stairhead_e2': 988089795}
WALL_HALF = .11                     # 0.22 m wall, centred on the mapped line
PARAPET = 1.0                       # mean height above the baked ground
COPING_HALF, COPING_HIGH = .15, .07
FOOTING = .12                       # wall faces start this far below the lowest ground
WELL_LIFT, NOSING_LIFT = .008, .011
NOSING_PITCH, NOSING_DEPTH = .30, 2.6

# Lift gate, shown raised. Housing on the verge left of an entering car.
HOUSING = (.36, .30, 1.02)          # along the drive, across, height
VERGE_SETBACK = .30                 # housing centre beyond the pavement edge

# Cycle stands. OSM: bicycle_parking=stands, capacity=5, covered=no.
STANDS, STAND_PITCH = 3, 1.9
STAND_LENGTH, STAND_HEIGHT, STAND_TUBE = .70, .75, .024
STAND_DEPTH = 1.05                  # stand axis from the wall plane
CORNER_CLEAR = 1.0                  # first stand from the entrance projection

# Paving stones on the mapped courtyard paths (surface=paving_stones).
PAVER_LIFT = .004
PAVER_SCALE = 2.2
PAVER_TONE = (190, 186, 178)
KEEP_OFF = .03                      # gap around Domovy thresholds and caps

CONCRETE = 'b9b6ae'
COPING = 'cfccc4'
WELL_TOP, WELL_DEEP = (72, 74, 76), (20, 21, 23)
NOSING = (150, 150, 146)
HOUSING_GREY, HOUSING_DARK = 'c9ccc8', '4a4f52'
BOOM_RED, BOOM_WHITE = 'c32a2e', 'f1efe8'
STEEL = '9aa0a3'
FRAME, TYRE, SADDLE, CHROME = '2f5d50', '1d1d1e', '2a2522', 'b9bec1'


# ---------------------------------------------------------------- inputs

def sources():
    return json.loads(SOURCES.read_text(encoding='utf-8'))


def feature(ident):
    data = sources()
    found = [f for f in data['ways'] + data['nodes'] if f['id'] == ident]
    if len(found) != 1:
        raise KeyError(ident)
    return found[0]


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def yaw_of(direction):
    """PG01 yaw of a length axis: degrees clockwise from +Z (north)."""
    return math.degrees(math.atan2(direction[0], direction[1]))


def fit_row(xz, axis, pad=.02):
    """Tight oriented box (x, z, half width, half length, yaw) around points."""
    axis = unit(axis)
    across = np.array([axis[1], -axis[0]])
    p = np.asarray(xz, float).reshape(-1, 2)
    a, c = p @ axis, p @ across
    mid_a, mid_c = (a.min()+a.max())/2, (c.min()+c.max())/2
    centre = mid_a*axis + mid_c*across
    return [float(centre[0]), float(centre[1]), float((c.max()-c.min())/2+pad),
            float((a.max()-a.min())/2+pad), yaw_of(axis)]


# ---------------------------------------------------------------- meshes

class Mesh:
    def __init__(self, name, texture='', smoothness=.2, metallic=0.):
        self.name, self.texture = name, texture
        self.smoothness, self.metallic = smoothness, metallic
        self.points, self.colors, self.uvs, self.normals, self.indices = [], [], [], [], []
        self.solid = []          # XZ footprints of parts that would stop a walker

    def polygon(self, points, colors, uvs=None, facing=None):
        """Convex planar polygon. One colour or one per vertex."""
        p = np.asarray(points, float)
        cols = [rgb(colors)]*len(p) if isinstance(colors, str) or np.ndim(colors) == 1 else [rgb(c) for c in colors]
        uv = list(uvs) if uvs is not None else [(0., 0.)]*len(p)
        n = np.cross(p[1]-p[0], p[2]-p[0])
        if facing is not None and n @ np.asarray(facing, float) < 0:
            p, cols, uv, n = p[::-1], cols[::-1], uv[::-1], -n
        area = np.linalg.norm(n)
        if area < 1e-7:
            return
        start = len(self.points)
        self.points.extend(map(tuple, p))
        self.normals.extend([tuple(n/area)]*len(p))
        self.colors.extend([(*map(int, c[:3]), 255) for c in cols])
        self.uvs.extend(uv)
        for i in range(1, len(p)-1):
            self.indices.append((start, start+i, start+i+1))

    def triangles(self):
        return len(self.indices)

    def export(self):
        return dict(name=self.name, part='static', texture=self.texture, mode='solid',
                    smoothness=self.smoothness, metallic=self.metallic,
                    positions=np.asarray(self.points, np.float32),
                    normals=np.asarray(self.normals, np.float32),
                    uvs=np.asarray(self.uvs, np.float32),
                    colors=np.asarray(self.colors, np.uint8),
                    indices=np.asarray(self.indices, np.uint32))


def prism(mesh, a, b, half, y0, y1, color, scale=4., top=True, ends=(True, True), solid=True):
    """Upright box between XZ points a and b, `half` either side of the line."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = unit(b-a)
    n = np.array([t[1], -t[0]])
    corners = [a-half*n, b-half*n, b+half*n, a+half*n]
    side = tint(color, .9)

    def upright(p, q, facing, tone):
        s0, s1 = p @ np.array([t[0], t[1]]), q @ np.array([t[0], t[1]])
        if abs(facing @ np.array([t[0], 0, t[1]])) > .5:
            s0, s1 = p @ n, q @ n
        mesh.polygon([(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1])], tone,
                     [(s0/scale, y0/scale), (s1/scale, y0/scale), (s1/scale, y1/scale), (s0/scale, y1/scale)],
                     facing=facing)

    upright(corners[0], corners[1], (-n[0], 0, -n[1]), color)
    upright(corners[2], corners[3], (n[0], 0, n[1]), color)
    if ends[1]:
        upright(corners[1], corners[2], (t[0], 0, t[1]), side)
    if ends[0]:
        upright(corners[3], corners[0], (-t[0], 0, -t[1]), side)
    if top:
        mesh.polygon([(p[0], y1, p[1]) for p in corners], tint(color, 1.05),
                     [(p[0]/scale, p[1]/scale) for p in corners], facing=(0, 1, 0))
    if solid:
        mesh.solid.append(sh.Polygon(corners))


def block(mesh, centre, axis, along, across, y0, y1, color, solid=True):
    """Box centred on an XZ point, `along` and `across` are full sizes."""
    axis = unit(axis)
    c = np.asarray(centre, float)
    prism(mesh, c-axis*along/2, c+axis*along/2, across/2, y0, y1, color, solid=solid)


def tube(mesh, a, b, r, color, n=8, solid=True):
    """Prism of n sides between two 3D points, with caps."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b-a)
    ref = np.array([0, 1., 0]) if abs(d[1]) < .9 else np.array([1., 0, 0])
    u = unit(np.cross(d, ref))
    v = np.cross(d, u)
    ring = [r*(math.cos(2*math.pi*k/n)*u + math.sin(2*math.pi*k/n)*v) for k in range(n)]
    for k in range(n):
        p, q = ring[k], ring[(k+1) % n]
        out = (p+q)/2
        mesh.polygon([a+p, a+q, b+q, b+p], color, facing=out)
    mesh.polygon([b+p for p in ring], tint(color, 1.05), facing=d)
    mesh.polygon([a+p for p in ring], tint(color, .8), facing=-d)
    if solid:
        mesh.solid.append(sh.LineString([a[[0, 2]], b[[0, 2]]]).buffer(r) if np.linalg.norm((b-a)[[0, 2]]) > 1e-6
                          else sh.Point(a[[0, 2]]).buffer(r))


# ---------------------------------------------------------------- layer

class Edge:
    def __init__(self):
        self.ground = domovy.Ground()
        self.lime = Mesh('DomovyEdge · stairhead walls', 'Smichov/FacadeLime', .12)
        self.stone = Mesh('DomovyEdge · coping', 'Smichov/Granite', .18)
        self.tactile = Mesh('DomovyEdge · tactile thresholds', 'Smichov/TactilePaving', .16)
        self.pavers = Mesh('DomovyEdge · court pavers', 'Smichov/Setts', .1)
        self.metal = Mesh('DomovyEdge · metalwork and well', '', .35, .3)
        self.rows = {}
        self.report = {}

    def level(self, xz):
        xz = np.asarray(xz, float).reshape(-1, 2)
        y, kind = self.ground.height(xz[:, 0], xz[:, 1])
        if (kind < 0).any():
            raise ValueError(f'No baked ground at {xz[kind < 0][0]}')
        return y, kind

    def drape(self, mesh, area, lift, color, kinds=None, uv_scale=None, shade=None, tile=None):
        """Lay a polygon exactly on the baked ground triangles it covers."""
        laid = 0.
        for i in sorted(self.ground.tree.query(area, predicate='intersects')):
            if kinds is not None and self.ground.kinds[i] not in kinds:
                continue
            piece = self.ground.shapes[i].intersection(area)
            a, b, c = self.ground.tris[i]
            n = np.cross(b-a, c-a)
            for part in getattr(piece, 'geoms', [piece]):
                if part.geom_type != 'Polygon' or part.area < 1e-4:
                    continue
                # Pieces can be concave or hold holes: triangulate them.
                for tri in sh.get_parts(sh.constrained_delaunay_triangles(part)):
                    if tri.area < 1e-6:
                        continue
                    xz = np.asarray(tri.exterior.coords)[:3]
                    y = a[1] - (n[0]*(xz[:, 0]-a[0]) + n[2]*(xz[:, 1]-a[2]))/n[1] + lift
                    pts = np.column_stack([xz[:, 0], y, xz[:, 1]])
                    # Drop slivers that would collapse at float32 precision.
                    f32 = pts.astype(np.float32).astype(float)
                    if abs(np.cross(f32[1]-f32[0], f32[2]-f32[0])[1]) < 2e-4:
                        continue
                    colors = [shade(p) for p in xz] if shade else [color]*3
                    uvs = xz/uv_scale if uv_scale else None
                    if tile is not None:
                        origin, u, v = tile
                        uvs = (xz-origin) @ np.column_stack([u, v])
                    mesh.polygon(pts, colors, uvs, facing=(0, 1, 0))
                laid += part.area
        return laid

    # -- E1 and E2 metro stairheads

    def rail_wall(self, start, end, inward, base, top):
        """Recess the grip and its returns inside the original PG01 wall."""
        along = unit(end-start)
        half = WALL_HALF
        length = np.linalg.norm(end-start)
        recess = 2.35
        sill = top-.81

        def point(s, y, d):
            x, z = start + along*s + inward*d
            return np.array([x, y, z])

        def panel(a, b, low, high, d, tone):
            face = inward if d >= 0 else -inward
            corners = [(a, low), (b, low), (b, high), (a, high)]
            self.lime.polygon([point(s, y, d) for s, y in corners], tone,
                              [(s/4, y/4) for s, y in corners], facing=(face[0], 0, face[1]))

        # Small cast panels, with narrow dark joints sharing their edges.
        for side, first in ((-half, 0.), (half, recess)):
            a = first
            while a+recess < length:
                b = a+recess
                panel(a, b-.018, base, top, side, CONCRETE)
                panel(b-.018, b, base, top, side, tint(CONCRETE, .55))
                a = b
            panel(a, length, base, top, side, CONCRETE)
        # The lower wall remains full depth. Close the exposed sill, upper
        # reveal, front face and return, without hidden overlapping faces.
        panel(0, recess, base, sill, half, CONCRETE)
        panel(0, recess, sill, top, 0., tint(CONCRETE, .62))
        for y, sign in ((sill, 1), (top, -1)):
            corners = [(0, 0), (recess, 0), (recess, half), (0, half)]
            self.lime.polygon([point(s, y, d) for s, d in corners], CONCRETE,
                              [(s/4, d/4) for s, d in corners], facing=(0, sign, 0))
        for s, lo, hi, d0, d1 in ((0, base, sill, -half, half), (0, sill, top, -half, 0),
                                  (recess, sill, top, 0, half)):
            corners = [(d0, lo), (d1, lo), (d1, hi), (d0, hi)]
            self.lime.polygon([point(s, y, d) for d, y in corners], tint(CONCRETE, .9),
                              [(d/4, y/4) for d, y in corners], facing=(-along[0], 0, -along[1]))
        self.lime.solid.append(sh.LineString([start, end]).buffer(half, cap_style='flat'))

        # Stainless 48 mm rail with short level run, inclined section and
        # wall returns. Brackets meet the underside, leaving the grip clear.
        grip = .077
        high, low = top-.13, sill+.105
        for s, y in ((.17, high), (1.96, low)):
            tube(self.metal, point(s, y, -.005), point(s, y, .018), .045, STEEL)
            tube(self.metal, point(s, y, .014), point(s, y, grip), .024, CHROME)
        tube(self.metal, point(.15, high, grip), point(.57, high, grip), .024, CHROME)
        tube(self.metal, point(.56, high, grip), point(1.98, low, grip), .024, CHROME)
        for s in (.40, 1.21):
            y = high-(high-low)*max(0., s-.56)/1.42
            tube(self.metal, point(s, y-.065, -.005), point(s, y-.065, .018), .04, STEEL)
            tube(self.metal, point(s, y-.065, .014), point(s, y-.065, grip), .012, STEEL)
            tube(self.metal, point(s, y-.075, grip), point(s, y, grip), .012, STEEL)

    def stairhead(self, ident):
        way = feature(ident)
        pts = np.asarray(way['xz'], float)
        legs = list(zip(pts[:-1], pts[1:]))
        line = sh.LineString(pts)
        band = line.buffer(WALL_HALF, cap_style='flat', join_style='mitre')
        samples = np.asarray(sh.get_coordinates(sh.segmentize(band.exterior, .25)))
        y, _ = self.level(samples)
        top = float(y.mean()) + PARAPET
        base = float(y.min()) - FOOTING
        rows = []
        mouth = (pts[0]+pts[-1])/2
        for i, (a, b) in enumerate(legs):
            t = unit(b-a)
            a2 = a - t*(WALL_HALF if i > 0 else 0)
            b2 = b + t*(WALL_HALF if i < len(legs)-1 else 0)
            rows.append(fit_row([a2-WALL_HALF*np.array([t[1], -t[0]]), a2+WALL_HALF*np.array([t[1], -t[0]]),
                                 b2-WALL_HALF*np.array([t[1], -t[0]]), b2+WALL_HALF*np.array([t[1], -t[0]])], t, 0.))
            if i == 1:
                prism(self.lime, a2, b2, WALL_HALF, base, top, CONCRETE, top=False, ends=(False, False))
            else:
                start, end = (a2, b2) if i == 0 else (b2, a2)
                n = np.array([t[1], -t[0]])
                self.rail_wall(start, end, n if n @ (mouth-start) > 0 else -n, base, top)
        # One mitred coping. Separate rectangular caps would overlap at
        # both rear corners, leaving two pairs of coplanar top faces.
        rim = pts.copy()
        rim[0] += .02*unit(pts[0]-pts[1])
        rim[-1] += .02*unit(pts[-1]-pts[-2])
        cap = sh.orient_polygons(sh.LineString(rim).buffer(
            COPING_HALF, cap_style='flat', join_style='mitre'))
        for a, b in zip(cap.exterior.coords, list(cap.exterior.coords)[1:]):
            dx, dz = np.subtract(b, a)
            length = math.hypot(dx, dz)
            xy = [(x, y, z) for (x, z), y in ((a, top), (b, top), (b, top+COPING_HIGH), (a, top+COPING_HIGH))]
            self.stone.polygon(xy, COPING, [(0, 0), (length/1.6, 0),
                                         (length/1.6, COPING_HIGH/1.6), (0, COPING_HIGH/1.6)],
                               facing=(dz, 0, -dx))
        for tri in sh.get_parts(sh.constrained_delaunay_triangles(cap)):
            xz = sh.get_coordinates(tri)[:3]
            self.stone.polygon([(x, top+COPING_HIGH, z) for x, z in xz],
                               tint(COPING, 1.05), xz/1.6, facing=(0, 1, 0))
        closed = (pts[1]+pts[2])/2
        axis = unit(closed-mouth)
        depth = float(np.linalg.norm(closed-mouth))
        ring = sh.Polygon(pts)
        if not ring.exterior.is_ccw:
            ring = sh.orient_polygons(ring)
        inner = ring.buffer(-WALL_HALF, join_style='mitre')
        record = dict(id=ident, top=round(top, 3), mouth=[round(v, 2) for v in mouth],
                      depth=round(depth, 2), width=round(float(np.linalg.norm(pts[0]-pts[-1])), 2),
                      lowest_parapet=round(top-float(y.max()), 3), highest_parapet=round(top-float(y.min()), 3))

        def shade(p):
            k = float(np.clip((np.asarray(p)-mouth) @ axis / NOSING_DEPTH, 0, 1))
            return tuple(round(s*(1-k)+e*k) for s, e in zip(WELL_TOP, WELL_DEEP))

        record['well m²'] = round(self.drape(self.metal, inner, WELL_LIFT, WELL_TOP, shade=shade), 2)
        width = float(np.linalg.norm(pts[0]-pts[-1]))
        across = np.array([axis[1], -axis[0]])
        # Three whole tiles on the approach paving, ahead of the sign feet.
        # The paved tongue runs ~20 cm off the centre of each opening.
        tile = .48
        start = mouth-axis*.72+across*(.20-1.5*tile)
        a, b = 3*tile*across, -tile*axis
        strip = sh.Polygon([start, start+a, start+a+b, start+b])
        laid = self.drape(self.tactile, strip, .006, (255, 255, 255), kinds=(2,),
                          tile=(start, -axis/tile, across/tile))
        if abs(laid-strip.area) > .001:
            raise ValueError(f'Check the paved approach to stairhead {ident}')
        steps = 0
        s = .22
        while s < min(NOSING_DEPTH, depth-.3):
            k = s / NOSING_DEPTH
            strip = sh.Polygon([mouth+axis*s-across*width, mouth+axis*s+across*width,
                                mouth+axis*(s+.04)+across*width, mouth+axis*(s+.04)-across*width])
            tone = tuple(round(v*(1-k*.8)) for v in NOSING)
            self.drape(self.metal, strip.intersection(inner), NOSING_LIFT, tone)
            steps += 1
            s += NOSING_PITCH
        record['nosings'] = steps
        return rows, record

    # -- lift gate on the south drive

    def lift_gate(self):
        node = feature(338726882)
        drive = feature(30625498)
        gate = np.asarray(node['xz'], float)
        prev = np.asarray(drive['xz'][-2], float)
        if np.linalg.norm(np.asarray(drive['xz'][-1]) - gate) > .01:
            raise ValueError('Lift gate is not the end node of the drive')
        along = unit(gate-prev)                     # direction of an entering car
        left = np.array([-along[1], along[0]])
        steps = np.arange(0, 6, .01)
        probe = gate + steps[:, None]*left
        _, kind = self.level(probe)
        if kind[0] != 0:
            raise ValueError('Lift gate node is not on the baked drive')
        asphalt_edge = steps[np.argmax(kind != 0)]
        verge = np.argmax((kind == 3) & (steps > asphalt_edge))
        if not verge:
            raise ValueError('No verge beside the lift gate')
        pavement_edge = steps[verge]
        right = gate - steps[:, None]*left
        _, kind_r = self.level(right)
        far_edge = steps[np.argmax(kind_r != 0)]
        centre = gate + left*(pavement_edge + VERGE_SETBACK)
        length, width, height = HOUSING
        foot = self.level(sh.get_coordinates(sh.Point(centre).buffer(.3, quad_segs=2)))[0]
        y0 = float(foot.min()) - .05
        top = float(foot.max()) + height
        m = self.metal
        before = len(m.solid)
        block(m, centre, along, length+.04, width+.04, y0, float(foot.max())+.06, HOUSING_DARK)
        block(m, centre, along, length, width, y0, top, HOUSING_GREY)
        block(m, centre, along, length+.03, width+.03, top, top+.035, HOUSING_DARK)
        # Raised boom on the drive side, banded red and white.
        hub = centre - left*(width/2+.06)
        block(m, hub, along, .2, .12, top-.25, top-.03, HOUSING_DARK)
        boom = float(np.linalg.norm(hub - (gate - left*far_edge))) + .3
        pole = hub
        y = top - .18
        for i in range(int(math.ceil(boom/.5))):
            y1 = min(top-.18+boom, y+.5)
            block(m, pole, along, .075, .055, y, y1, BOOM_RED if i % 2 else BOOM_WHITE, solid=False)
            y = y1
        row = fit_row(sh.get_coordinates(sh.union_all(m.solid[before:]).exterior), along)
        self.rows['lift_gate'] = [row]
        self.report['lift gate'] = dict(
            housing=[round(v, 2) for v in centre], drive_asphalt_left=round(float(asphalt_edge), 2),
            drive_asphalt_right=round(float(far_edge), 2), pavement_left=round(float(pavement_edge-asphalt_edge), 2),
            boom_length=round(boom, 2), boom_top=round(top-.18+boom-float(foot.min()), 2))

    # -- cycle stands in the north court

    def bicycle_parking(self):
        node = feature(2499135997)
        p = np.asarray(node['xz'], float)
        faces = domovy.faces_of(domovy.outline('buildings.json', domovy.COMPLEX))
        # The nearest wall that the mapped point lies in front of.
        def place(f):
            u, d = (float(v[0]) for v in f.local(np.array([p[0]]), np.array([p[1]])))
            return (d if 0 < u < f.length and d > 0 else np.inf), u, d, f
        _, u, d, face = min((place(f) for f in faces), key=lambda r: r[0])
        if not 1 < d < 4:
            raise ValueError(f'Bicycle parking {d:.2f} m from the wall')
        # Run away from the nearer end of the wall: the entrance projection.
        towards_far = 1 if u < face.length/2 else -1
        near_end = 0. if towards_far > 0 else face.length
        first = near_end + towards_far*max(abs(u-near_end), CORNER_CLEAR + STAND_LENGTH/2)
        t = face.t
        out = face.n
        m = self.metal
        rows = []
        for i in range(STANDS):
            c = face.xz(first + towards_far*i*STAND_PITCH, STAND_DEPTH)
            before = len(m.solid)
            self.stand(c, t)
            if i == 0:
                # The bicycle box already covers the stand inside it.
                self.bicycle(c - out*.09, t*towards_far, out)
            rows.append(fit_row(sh.get_coordinates(sh.union_all(m.solid[before:]).convex_hull), t))
        self.rows['bicycle_parking'] = rows
        self.report['cycle stands'] = dict(face=face.index, mapped_from_wall=round(d, 2),
                                           first_stand_u=round(first, 2), stands=STANDS)

    def stand(self, c, t):
        y = float(self.level(np.array([c - t*STAND_LENGTH/2, c + t*STAND_LENGTH/2]))[0].max())
        low = y - .1
        r, bend = STAND_TUBE, .09
        h = y + STAND_HEIGHT
        ends = [c - t*STAND_LENGTH/2, c + t*STAND_LENGTH/2]
        p = lambda xz, yy: np.array([xz[0], yy, xz[1]])
        for e, sign in ((ends[0], 1), (ends[1], -1)):
            tube(self.metal, p(e, low), p(e, h-bend), r, STEEL)
            tube(self.metal, p(e, h-bend), p(e + t*sign*bend, h), r, STEEL)
        tube(self.metal, p(ends[0]+t*bend, h), p(ends[1]-t*bend, h), r, STEEL)
        tube(self.metal, p(ends[0], y+.32), p(ends[1], y+.32), r*.8, STEEL)

    def bicycle(self, c, forward, out):
        """An original upright city bicycle leaning on the first stand."""
        y = float(self.level(c[None])[0][0])
        m = self.metal

        def p(along, up, side=0.):
            xz = c + forward*along + out*side
            return np.array([xz[0], y+up, xz[1]])

        rad = .335
        for axle in (-.53, .53):
            ring = [p(axle + rad*math.cos(a), rad + rad*math.sin(a)) for a in np.linspace(0, 2*math.pi, 17)]
            for a, b in zip(ring, ring[1:]):
                tube(m, a, b, .019, TYRE, 6)
            for k in range(4):
                ang = k*math.pi/4
                d = np.array([math.cos(ang), math.sin(ang)])*(rad-.02)
                tube(m, p(axle-d[0], rad-d[1]), p(axle+d[0], rad+d[1]), .004, CHROME, 4, solid=False)
            tube(m, p(axle, rad, -.05), p(axle, rad, .05), .012, CHROME, 6, solid=False)
        bb, seat, head_top, head_low = p(-.02, .29), p(-.17, .86), p(.39, .80), p(.42, .66)
        rear, front = p(-.53, rad), p(.53, rad)
        for a, b in ((bb, seat), (p(-.14, .77), head_top), (bb, head_low), (head_top, head_low)):
            tube(m, a, b, .017, FRAME, 7)
        for side in (-.045, .045):
            shift = np.array([out[0]*side, 0., out[1]*side])
            tube(m, bb + shift, rear + shift, .009, FRAME, 6)
            tube(m, p(-.14, .77), rear + shift, .009, FRAME, 6)
            tube(m, head_low, front + shift, .011, FRAME, 6)
        tube(m, head_top, p(.37, .98), .012, CHROME, 6)
        tube(m, p(.40, .98, -.28), p(.40, .98, .28), .011, CHROME, 6)
        for side in (-.28, .28):
            tube(m, p(.40, .98, side*.78), p(.40, .98, side), .016, SADDLE, 6, solid=False)
        tube(m, seat, p(-.19, .91), .011, CHROME, 6)
        block(m, (c + forward*-.2)[[0, 1]], forward, .26, .12, y+.91, y+.965, SADDLE)
        # Mudguards and a chainring keep the silhouette readable at walking pace.
        for axle in (-.53, .53):
            arc = [p(axle + (rad+.035)*math.cos(a), rad + (rad+.035)*math.sin(a))
                   for a in np.linspace(math.radians(20), math.radians(160), 7)]
            for a, b in zip(arc, arc[1:]):
                tube(m, a, b, .022, FRAME, 5, solid=False)
        ring = [p(-.02 + .1*math.cos(a), .29 + .1*math.sin(a), .05) for a in np.linspace(0, 2*math.pi, 11)]
        for a, b in zip(ring, ring[1:]):
            tube(m, a, b, .008, CHROME, 4, solid=False)

    # -- paving-stone inlays on the mapped court paths

    def court_pavers(self):
        green = sh.Polygon(feature(318903039)['xz'])
        holes = []
        for batch in domovy.read_pack(RES / 'Domovy.bytes'):
            tri = batch['positions'][batch['indices']].astype(float)
            y, _ = self.ground.height(tri[:, :, 0].ravel(), tri[:, :, 2].ravel())
            low = np.all(tri[:, :, 1] - y.reshape(-1, 3) < .03, axis=1)
            low &= sh.intersects(sh.polygons(tri[:, :, [0, 2]]), green.buffer(1))
            holes.extend(sh.polygons(tri[low][:, :, [0, 2]]))
        keep_off = sh.union_all([h.buffer(KEEP_OFF) for h in holes if h.area > 1e-8])
        area = green.difference(keep_off)
        tone = PAVER_TONE
        laid = self.drape(self.pavers, area, PAVER_LIFT, tone, kinds=(2,), uv_scale=PAVER_SCALE)
        self.report['court pavers m²'] = round(laid, 2)
        self.report['kept off Domovy m²'] = round(green.intersection(keep_off).area, 2)

    def build(self):
        self.report['stairheads'] = []
        for key, ident in STAIRHEADS.items():
            self.rows[key], record = self.stairhead(ident)
            self.report['stairheads'].append(record)
        self.lift_gate()
        self.bicycle_parking()
        self.court_pavers()
        meshes = [self.lime, self.stone, self.pavers, self.metal, self.tactile]
        batches = [m.export() for m in meshes if m.triangles()]
        self.report['triangles'] = sum(m.triangles() for m in meshes)
        self.report['batches'] = len(batches)
        return batches

    def rows_json(self):
        doc = {
            'note': 'Active obstacles for street.py and the PG01 obstacle table.',
            'units': ('Each row is [x, z, half width, half length, yaw]: x east and z north in metres '
                      'from the route origin (data/projection.py), half extents in metres, yaw in degrees '
                      'clockwise from +Z along the length axis.'),
        }
        for key, rows in self.rows.items():
            doc[key] = [[round(v, 5) for v in r] for r in rows]
        return json.dumps(doc, ensure_ascii=False, indent=1) + '\n'


def generate():
    edge = Edge()
    return edge.build(), edge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    batches, edge = generate()
    rows = edge.rows_json()
    if args.check:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / PACK.name
            write_pack(path, batches)
            if gzip.decompress(path.read_bytes()) != gzip.decompress(PACK.read_bytes()):
                raise SystemExit('Rebuild ' + str(PACK))
        if ROWS.read_text(encoding='utf-8') != rows:
            raise SystemExit('Rebuild ' + str(ROWS))
    else:
        write_pack(PACK, batches)
        ROWS.write_text(rows, encoding='utf-8')
    print(json.dumps(edge.report, ensure_ascii=False))


if __name__ == '__main__':
    main()
