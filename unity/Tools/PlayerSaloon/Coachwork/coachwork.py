"""PlayerSaloon Coachwork: player-quality exterior for the city saloon (tasks 386–388).

Starts from the CitySaloon study (PR #280, pinned head d56b3c5) and adds what a
car the player drives and walks around needs: an operable front-left (driver's)
door in its own hinge frame, door shut lines on both sides, door jambs and a
door card, period lamp optics and a tyre contact model. Values come from
`contract.json` in this folder. They are design values, not measurements of a
real car. Frame: origin on the road midway between the axles, +X right, +Y up,
+Z forward, metres.

    python3 unity/Tools/PlayerSaloon/Coachwork/coachwork.py                 # summary
    python3 unity/Tools/PlayerSaloon/Coachwork/coachwork.py --paint cream --obj OUT.obj --pack OUT.bytes --door 68
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS/'MotorPool'/'CitySaloon'))
import city_saloon as cs  # noqa: E402  pinned study geometry (see STUDY_SHA256)
from coach import color  # noqa: E402

CONTRACT = json.loads((HERE/'contract.json').read_text())
# Digest of the unmodified study build with paint 'oat' at the pinned #280 head.
STUDY_SHA256 = 'be67e1f74bc54c402db67f5ac027c72ce6e778115b64f7d2225cdef46aa47aa6'

PAINTS = {'pine': 'pine', 'cream': 'cream'}   # the two offered player paints
PART = 'saloon'
DOOR = CONTRACT['door_front_left']
HINGE = np.array(DOOR['hinge_point'], float)
AXIS = np.array(DOOR['hinge_axis'], float)
AXIS /= np.linalg.norm(AXIS)
OPEN_DEG = float(DOOR['open_deg'])
FRONT_N = np.array([0., -AXIS[2], AXIS[1]])   # normal of the hinge (front shut) plane, points forward
REAR_Z = 0.022        # rear shut line of the front door below the belt (B-pillar front at the belt)
REAR_DOOR_Z = -0.790  # rear shut line of the rear doors (just ahead of the rear arch at -0.81)
BOTTOM_Y = 0.240      # door bottom; the sill below stays on the body
U_FRONT, U_REAR = .035, .395   # front-door glass segment in the study's greenhouse parameter
SEAM = color('15191c')
LIGHTS = cs.LIGHTS


def front_plane(p):
    """Signed distance to the front shut plane; negative is behind it (door side)."""
    return (np.asarray(p, float)-HINGE)@FRONT_N


def front_z(y):
    return HINGE[2]+(y-HINGE[1])*AXIS[2]/AXIS[1]


class Coachwork(cs.Saloon):
    pull_handle_z = .600
    """Study body plus shut lines, jambs and lamp optics (all on the body)."""

    def seam(self, a, b, side, width=.004, out=.0012):
        """Thin dark strip on the body skin from point a to b, offset outward."""
        a, b = np.array(a, float), np.array(b, float)
        d = b-a
        d /= np.linalg.norm(d)
        across = np.cross(d, [side, 0, 0])
        if np.linalg.norm(across) < 1e-6:
            across = np.array([0., 0., 1.])
        across /= np.linalg.norm(across)
        ts = np.linspace(0, 1, 7)
        rows = []
        for k in (0, 1):
            row = []
            for t in ts:
                p = a+(b-a)*t
                x = side*cs.side_x(p[2], p[1])+side*out
                row.append((x, p[1], p[2])+across*width*k)
            rows.append(row)
        self.grid(rows, [side, 0, 0], SEAM, 'Inserts')

    def shut_lines(self):
        belt = cs.BELT
        for s in (-1, 1):
            y0, y1 = BOTTOM_Y, belt-.004
            # front door: front (slanted along the hinge), rear and bottom lines, on the body side of the gap
            self.seam((0, y0, front_z(y0)+.004), (0, y1, front_z(y1)+.004), s)
            self.seam((0, y0, REAR_Z-.004), (0, y1, REAR_Z-.004), s)
            self.seam((0, y0-.004, REAR_Z), (0, y0-.004, front_z(y0)), s)
            # rear door (not operable): rear and bottom lines
            self.seam((0, y0, REAR_DOOR_Z), (0, y1, REAR_DOOR_Z), s)
            self.seam((0, y0-.004, REAR_DOOR_Z), (0, y0-.004, REAR_Z-.008), s)

    def jambs(self):
        """Body faces that show when the driver's door is open."""
        x_in, k = -.752, 'Paint'
        ys = np.linspace(BOTTOM_Y, cs.BELT, 5)
        # B-pillar / rear door front face, facing forward
        self.grid([[(x, y, REAR_Z-.001) for x in (-cs.W+.004, x_in)] for y in ys], [0, 0, 1], self.paint, k)
        # A-pillar / wing rear face along the hinge plane, facing back
        self.grid([[(x, y, front_z(y)+.001) for x in (-cs.W+.004, x_in)] for y in ys], [0, 0, -1], self.paint, k)
        # sill step, facing up
        zs = np.linspace(REAR_Z, front_z(BOTTOM_Y), 6)
        self.grid([[(x, BOTTOM_Y-.001, z) for z in zs] for x in (-cs.W+.004, x_in)], [0, 1, 0], self.paint, k)
        # cabin floor edge so the sill reads as a step down to the floor
        self.grid([[(x, y, z) for z in zs] for x, y in ((x_in, BOTTOM_Y-.001), (x_in, .30))], [-1, 0, 0], color('26292c'), 'Inserts')

    def lamp_optics(self):
        """Fluted headlamp lenses with a bulb shield, ribbed rear lenses."""
        z = cs.L
        lens = color('fbf6e4')
        for s in (-1, 1):
            x0, x1 = sorted((s*.475, s*.695))
            for k in range(1, 6):                       # vertical flutes
                x = x0+(x1-x0)*k/6
                q = [[(xx, y, z+.025) for xx in (x-.003, x+.003)] for y in (.575, .705)]
                self.grid(q, [0, 0, 1], lens, 'front')
            for y in (.605, .675):                      # horizontal flutes
                q = [[(xx, yy, z+.025) for xx in (x0+.005, x1-.005)] for yy in (y-.003, y+.003)]
                self.grid(q, [0, 0, 1], lens, 'front')
            c = (x0+x1)/2                               # bulb shield, chrome
            self.box((c-.022, .618, z+.022), (c+.022, .662, z+.034), cs.CHROME, 'Inserts')
            # rear: three horizontal ribs over each stop lens
            r0, r1 = sorted((s*.415, s*.60))
            for y in (.625, .66, .695):
                q = [[(xx, yy, -z-.0225) for xx in (r0+.006, r1-.006)] for yy in (y-.004, y+.004)]
                self.grid(q, [0, 0, -1], color('8f1512'), 'stop')

    def door_hardware(self):
        """Inner door hardware on the driver's door card (x = -0.752, facing +X).

        Pull handle in a chrome cup near the front, window winder (boss, arm and
        knob) below the belt, and a cloth pull strap with two end blocks. All
        boxes stand at most 38 mm proud of the card and lie inside the door
        mask, so build() moves them into doorFLTrim. Design values."""
        x0, k = -.752, 'Inserts'
        strap = color('3b2f27')
        # pull handle: chrome escutcheon with a black recess and lever
        z0 = self.pull_handle_z
        self.box((x0, .715, z0), (x0+.010, .775, z0+.100), cs.CHROME, k)
        self.box((x0+.010, .735, z0+.015), (x0+.028, .755, z0+.090), cs.BLACK, k)
        # window winder: boss, crank arm, knob
        self.box((x0, .565, .280), (x0+.018, .605, .320), cs.CHROME, k)
        self.box((x0+.018, .577, .300), (x0+.026, .593, .390), cs.CHROME, k)
        self.box((x0+.026, .572, .375), (x0+.052-.014, .598, .401), cs.BLACK, k)
        # pull strap between two screwed end blocks
        for z in (.140, .460):
            self.box((x0, .650, z-.020), (x0+.016, .690, z+.020), cs.BLACK, k)
        self.box((x0+.016, .655, .140), (x0+.026, .685, .460), strap, k)

    def build(self):
        super().build()
        self.shut_lines()
        self.jambs()
        self.lamp_optics()
        self.door_hardware()
        return self


# ---- triangle clipping and door separation -------------------------------------

def split(b, dist):
    """Split every triangle of batch b that crosses the plane dist(p)=0."""
    P, N, C, T = b['positions'].astype(float), b['normals'].astype(float), b['colors'].astype(float), b['indices']
    P, N, C = list(P), list(N), list(C)
    out = []
    cache = {}

    def mid(i, j):
        key = (min(i, j), max(i, j))
        if key not in cache:
            di, dj = dist(P[i]), dist(P[j])
            t = di/(di-dj)
            P.append(P[i]+(P[j]-P[i])*t)
            n = N[i]+(N[j]-N[i])*t
            N.append(n/np.linalg.norm(n))
            C.append(C[i]+(C[j]-C[i])*t)
            cache[key] = len(P)-1
        return cache[key]

    for tri in T:
        d = [dist(P[i]) for i in tri]
        sgn = [1 if v > 1e-9 else -1 if v < -1e-9 else 0 for v in d]
        if not (1 in sgn and -1 in sgn):
            out.append(tuple(tri))
            continue
        # rotate so that the lone vertex (or the zero vertex) comes first
        for r in range(3):
            a, bb, c = tri[r], tri[(r+1) % 3], tri[(r+2) % 3]
            sa, sb, sc = sgn[r], sgn[(r+1) % 3], sgn[(r+2) % 3]
            if sa == 0 and sb*sc < 0:
                m = mid(bb, c)
                out += [(a, bb, m), (a, m, c)]
                break
            if sa != 0 and sb != sa and sc != sa and (sb != 0 or sc != 0):
                if sb == 0:
                    m = mid(a, c)
                    out += [(a, bb, m), (bb, c, m)]
                elif sc == 0:
                    m = mid(a, bb)
                    out += [(a, m, c), (m, bb, c)]
                else:
                    m1, m2 = mid(a, bb), mid(a, c)
                    out += [(a, m1, m2), (m1, bb, c), (m1, c, m2)]
                break
    nb = dict(b)
    nb.update(positions=np.array(P, '<f4'), normals=np.array(N, '<f4'),
              colors=np.clip(np.rint(C), 0, 255).astype('u1'), indices=np.array(out, dtype=b['indices'].dtype))
    return nb


def greenhouse_u(c):
    """Study greenhouse parameter u for a point above the belt (0 = A-pillar root)."""
    v = (c[..., 1]-cs.BELT)/(cs.ROOF-cs.BELT)
    zf = cs.mix(cs.COWL_Z, cs.SCREEN_TOP_Z, v)
    zr = cs.mix(cs.DECK_Z, cs.BACKLIGHT_TOP_Z, v)
    return (c[..., 2]-zf)/(zr-zf)


def door_mask(b):
    p = b['positions'][b['indices']].astype(float)
    c = p.mean(axis=1)
    xmax = p[:, :, 0].max(axis=1)
    ymin = p[:, :, 1].min(axis=1)
    n = b['normals'][b['indices']].mean(axis=1)
    side = (c[:, 0] < 0)
    behind = front_plane(c) < 0
    lower = side & (xmax < -.68) & (c[:, 1] > BOTTOM_Y) & (c[:, 1] <= cs.BELT+5e-4) & (c[:, 2] > REAR_Z) & behind
    dash = np.all(np.abs(b['colors'][b['indices']][:, :, :3].astype(int)-cs.DASH.astype(int)) <= 1, axis=(1, 2))
    lower &= ~dash | (n[:, 0] > .5)            # keep the dashboard end, take the side liner as the door card
    u = greenhouse_u(c)
    rail = (xmax < -.668) & (ymin > 1.36)
    upper = side & (xmax < -.6) & (c[:, 1] > cs.BELT-5e-4) & (c[:, 1] < cs.ROOF) & ~rail \
        & (u > U_FRONT-1e-6) & (u < U_REAR+1e-6)
    mirror = side & (c[:, 0] < -.77) & (c[:, 1] > .875) & (c[:, 1] < .955) & (c[:, 2] > .77) & (c[:, 2] < .83)
    return lower | upper | mirror


def take(b, mask):
    t = b['positions'][b['indices']].astype(float)
    mask = mask & (np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1) > 1e-9)
    used = np.unique(b['indices'][mask])
    remap = np.full(len(b['positions']), -1)
    remap[used] = np.arange(len(used))
    nb = dict(b)
    nb.update(positions=b['positions'][used], normals=b['normals'][used], colors=b['colors'][used],
              indices=remap[b['indices'][mask]])
    if b.get('uvs') is not None:
        nb['uvs'] = b['uvs'][used]
    return nb


def door_edges(paint):
    """Shut faces of the door shell (front, rear, bottom), hinge-relative."""
    m = cs.Mesh()
    x_out, x_in = -cs.W, -.752
    ys = np.linspace(BOTTOM_Y, cs.BELT, 5)

    def g(pts, hint):
        p = np.array(pts, float)
        down, across = np.gradient(p, axis=(0, 1))
        nn = np.cross(down, across)
        h = np.broadcast_to(np.asarray(hint, float), p.shape)
        nn = np.where(np.sum(nn*h, axis=-1, keepdims=True) < 0, -nn, nn)
        m.patch(p, nn, paint)
    g([[(x, y, REAR_Z+.003) for x in (x_out-.003, x_in)] for y in ys], [0, 0, -1])
    g([[(x, y, front_z(y)-.003) for x in (x_out-.003, x_in)] for y in ys], [0, 0, 1])
    zs = np.linspace(REAR_Z+.003, front_z(BOTTOM_Y)-.003, 6)
    g([[(x, BOTTOM_Y+.003, z) for z in zs] for x in (x_out-.003, x_in)], [0, -1, 0])
    b = m.export('Paint', 0)
    return b


def build(paint='pine', model=Coachwork):
    """Return (body batches, door batches); door positions are relative to HINGE."""
    car = model(PAINTS.get(paint, paint)).build()
    bs = cs.mesh_batches(car, PART)
    body, door = [], []
    planes = (lambda p: front_plane(p) if p[0] < -.5 else 1.,
              lambda p: p[2]-REAR_Z if p[0] < -.5 else 1.,
              lambda p: p[1]-BOTTOM_Y if p[0] < -.5 else 1.)
    for b in bs:
        if b['name'] not in ('Paint', 'Inserts', 'Glass'):
            body.append(b)
            continue
        for f in planes:
            b = split(b, f)
        mask = door_mask(b)
        body.append(take(b, ~mask))
        d = take(b, mask)
        d['name'] = {'Paint': 'doorFL', 'Inserts': 'doorFLTrim', 'Glass': 'doorFLGlass'}[b['name']]
        door.append(d)
    edges = door_edges(car.paint)
    paint_door = door[0]
    base = len(paint_door['positions'])
    paint_door.update(positions=np.concatenate([paint_door['positions'], edges['positions']]),
                      normals=np.concatenate([paint_door['normals'], edges['normals']]),
                      colors=np.concatenate([paint_door['colors'], edges['colors']]),
                      indices=np.concatenate([paint_door['indices'], edges['indices']+base]))
    for d in door:
        d['positions'] = (d['positions'].astype(float)-HINGE).astype('<f4')
        d['part'] = PART
    return body, door


def rotation(deg):
    """Rodrigues rotation about the hinge axis (right-handed, degrees)."""
    a = math.radians(deg)
    k = AXIS
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3)+math.sin(a)*K+(1-math.cos(a))*K@K


def door_world(door, deg):
    R = rotation(deg)
    out = []
    for d in door:
        nd = dict(d)
        nd['positions'] = (d['positions'].astype(float)@R.T+HINGE).astype('<f4')
        nd['normals'] = (d['normals'].astype(float)@R.T).astype('<f4')
        out.append(nd)
    return out


def assembled(paint='pine', deg=0.):
    body, door = build(paint)
    return body+door_world(door, deg)


def tyre_contact(lift=0., steer_deg=0.):
    """Contact point of each tyre in body space for a hub lift (bump +) and steer.

    Rigid tyre on level ground: the contact point is straight below the hub, so it
    moves with the hub; steer turns the patch heading, not its centre."""
    out = {}
    for name, hub in cs.hubs().items():
        x, y, z = hub
        out[name] = dict(point=[x, round(y+lift-cs.TYRE_R, 6), z],
                         heading_deg=steer_deg if name in ('wheelFL', 'wheelFR') else 0.)
    return out


def digest(bs):
    h = hashlib.sha256()
    for b in bs:
        h.update(b['name'].encode())
        for k in ('positions', 'normals', 'colors', 'indices'):
            h.update(np.ascontiguousarray(b[k]).tobytes())
    return h.hexdigest()


def write_obj(bs, path):
    lines, base = ['# PlayerSaloon coachwork, metres, +X right, +Y up, +Z forward'], 1
    for b in bs:
        p = b['positions'].astype(float)
        if b['name'] in cs.WHEELS:
            p = p+np.array(cs.hubs()[b['name']])
        lines.append(f"o {b['name']}")
        lines += [f'v {x:.5f} {y:.5f} {z:.5f}' for x, y, z in p]
        lines += [f"f {a+base} {c+base} {d+base}" for a, c, d in b['indices']]
        base += len(p)
    Path(path).write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--paint', default='pine', choices=sorted(PAINTS))
    ap.add_argument('--door', type=float, default=0.)
    ap.add_argument('--obj')
    ap.add_argument('--pack')
    args = ap.parse_args()
    body, door = build(args.paint)
    if args.obj:
        write_obj(body+door_world(door, args.door), args.obj)
    if args.pack:
        sys.path.insert(0, str(TOOLS/'Smichov'))
        from geometry import write_pack
        write_pack(args.pack, body+door)
    print(json.dumps(dict(triangles={b['name']: int(len(b['indices'])) for b in body+door},
                          total=int(sum(len(b['indices']) for b in body+door)),
                          sha256=digest(body+door)), indent=1))
