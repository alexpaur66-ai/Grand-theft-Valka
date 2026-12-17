"""CitySaloon: an original boxy compact family saloon, era around 1980.

Third vehicle silhouette for the hill neighbourhood (tasks 347–349). The body is
lofted from plain metre coordinates with the Fleet `Mesh` primitive, using the
motor pool conventions: origin on the road midway between the axles, +X right,
+Y up, +Z forward, units in metres. Each wheel is exported in its own hub frame
so the runtime can spin it about local +X and steer it about local +Y.

No real model, brand, badge, emblem or registration plate is copied or drawn.
Dimensions below are design values chosen to fit the existing traffic box
(half-width 0.90, half-length 2.15) and the shared half-track of 0.680.

    python3 unity/Tools/MotorPool/CitySaloon/city_saloon.py            # summary
    python3 unity/Tools/MotorPool/CitySaloon/city_saloon.py --obj OUT  # preview OBJ
    python3 unity/Tools/MotorPool/CitySaloon/city_saloon.py --pack OUT # preview PD01
"""
from collections import defaultdict
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS/'Fleet'))
from coach import Mesh, color, mix  # noqa: E402  existing mesh primitive


# ---- design values (metres) --------------------------------------------------
L = 2.060          # half length of the body shell at the bumper line
W = 0.800          # half width of the body sides
AXLE = 1.210       # half wheelbase (2.42 m wheelbase)
TRACK = 0.680      # shared half-track of the motor pool
TYRE_R = 0.285     # tyre radius (static hub height on level ground)
TYRE_W = 0.165     # tyre section width
ARCH_R = 0.400     # wheel arch radius about the static hub
SILL = 0.180       # underbody height at rest
LINER_X = 0.450    # inner wheelhouse wall
ROOF = 1.375       # roof edge height; crown adds 0.03 at the centre line
ROOF_W = 0.665     # half width at the roof edge (tumblehome)
COWL_Z, SCREEN_TOP_Z = 0.950, 0.300      # windscreen base and top
BACKLIGHT_TOP_Z, DECK_Z = -0.950, -1.400  # rear screen top and base
STEP_Z = -0.610    # stepped belt: the rear quarter window sits 5 cm higher
BELT, BELT_STEP = 0.840, 0.890
BUMP, DROOP = 0.075, 0.090   # wheel travel relative to the body
MAX_STEER = math.radians(24)  # same steering limit as the motor pool check

PALETTE = {  # original period-style paints, not taken from any maker's chart
    'oat': 'c8b27e', 'brick': '7e2f2a', 'pine': '3d5c49',
    'harbour': '2f4b6e', 'cream': 'e1dac8', 'graphite': '4a4f55',
}
CHROME, RUBBER, BLACK = color('b9c1c5'), color('202428'), color('121619')
CLOTH, DASH, HUB = color('5b4a3c'), color('26292c'), color('a7adb0')
WHEELS = {'wheelFL': (-TRACK, AXLE), 'wheelFR': (TRACK, AXLE),
          'wheelRL': (-TRACK, -AXLE), 'wheelRR': (TRACK, -AXLE)}
LIGHTS = ('front', 'stop', 'turnL', 'turnR')


def belt(z):
    """Top of the lower body along the car (bonnet, cabin belt, boot)."""
    z = np.asarray(z, float)
    bonnet = BELT - .060*(z-COWL_Z)/(L-COWL_Z)
    boot = BELT_STEP + .010*(DECK_Z-z)/(L+DECK_Z)
    cabin = np.interp(z, [STEP_Z-.02, STEP_Z], [BELT_STEP, BELT])
    return np.where(z > COWL_Z, bonnet, np.where(z < DECK_Z, boot, cabin))


def half_width(z):
    """Plan view: straight sides, corners rounded over the last 0.22 m."""
    over = np.clip((np.abs(z)-(L-.22))/.22, 0, 1)
    return W - .050*over**2


def side_x(z, y):
    """Slight tumblehome in section: the side is fullest at 0.60 m."""
    return half_width(z)*(1-.018*((y-.60)/.30)**2)


def arch_low(z):
    """Lower edge of the side panel: sill, raised into an arch over each wheel."""
    low = np.full_like(np.asarray(z, float), SILL)
    for zw in (AXLE, -AXLE):
        d = np.asarray(z)-zw
        inside = np.abs(d) < ARCH_R
        low = np.where(inside, np.maximum(low, TYRE_R+np.sqrt(np.maximum(ARCH_R**2-d**2, 0))), low)
    return low


class Saloon:
    deck_width_samples = np.linspace(-1, 1, 13)

    def __init__(self, paint='oat'):
        self.paint = color(PALETTE[paint])
        self.group = defaultdict(Mesh)

    # -- primitive helpers (same orientation logic as Fleet Coach.grid) --------
    def grid(self, points, hint, rgb, key):
        p = np.array(points, float)
        hint = np.broadcast_to(np.asarray(hint, float), p.shape)
        down, across = np.gradient(p, axis=(0, 1))
        n = np.cross(down, across)
        n = np.where(np.sum(n*hint, axis=-1, keepdims=True) < 0, -n, n)
        n = np.where(np.linalg.norm(n, axis=-1, keepdims=True) < 1e-10, hint, n)
        self.group[key].patch(p, n, rgb)

    def box(self, lo, hi, rgb, key):
        lo, hi = np.array(lo, float), np.array(hi, float)
        c = (lo+hi)/2
        for axis in range(3):
            for s in (-1, 1):
                a, b = [i for i in range(3) if i != axis]
                q = np.zeros((2, 2, 3))
                for i, u in enumerate((lo[a], hi[a])):
                    for j, v in enumerate((lo[b], hi[b])):
                        q[i, j, axis] = hi[axis] if s > 0 else lo[axis]
                        q[i, j, a], q[i, j, b] = u, v
                h = np.zeros(3)
                h[axis] = s
                self.grid(q, h, rgb, key)
        return c

    def bar(self, path, half_h, half_d, rgb, key):
        """Thin square-section bar along a polyline in the XZ plane at fixed y."""
        path = np.asarray(path, float)
        t = np.gradient(path, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        out = np.cross(t, [0, 1, 0])
        ring = [(-1, -1), (-1, 1), (1, 1), (1, -1), (-1, -1)]
        pts = [[p+out[i]*a*half_d+np.array([0, b*half_h, 0]) for a, b in ring] for i, p in enumerate(path)]
        hint = [[out[i]*a+np.array([0, b, 0]) for a, b in ring] for i in range(len(path))]
        self.grid(pts, hint, rgb, key)
        for end, sgn in ((0, -1), (-1, 1)):
            p, o = path[end], out[end]
            cap = [[p+o*a*half_d+np.array([0, b*half_h, 0]) for a in (-1, 1)] for b in (-1, 1)]
            self.grid(cap, sgn*t[end], rgb, key)

    # -- body ------------------------------------------------------------------
    def lower_body(self):
        zs = np.unique(np.concatenate([np.linspace(-L, L, 61),
                                       AXLE+np.linspace(-ARCH_R, ARCH_R, 17)*.999,
                                       -AXLE+np.linspace(-ARCH_R, ARCH_R, 17)*.999,
                                       [STEP_Z-.02, STEP_Z, COWL_Z, DECK_Z]]))
        rows = np.linspace(0, 1, 6)
        for s in (-1, 1):
            pts = []
            for v in rows:
                row = []
                for z in zs:
                    y = mix(arch_low(z), belt(z), v)
                    row.append((s*side_x(z, y), y, z))
                pts.append(row)
            self.grid(pts, [s, 0, 0], self.paint, 'Paint')
            # Rubbing strip and sill shadow line, both slightly proud of the door.
            mid = zs[(zs > -AXLE+ARCH_R) & (zs < AXLE-ARCH_R)]
            for y0, y1, rgb in ((.505, .535, BLACK), (SILL+.02, SILL+.05, RUBBER)):
                strip = [[(s*(side_x(z, y)+.006), y, z) for z in mid] for y in (y0, y1)]
                self.grid(strip, [s, 0, 0], rgb, 'Inserts')
            # Arch liners: ceiling following each opening, then the inner wall.
            for zw in (AXLE, -AXLE):
                a = np.linspace(0, math.pi, 25)
                edge = [(zw+ARCH_R*.999*math.cos(t), max(SILL, TYRE_R+ARCH_R*math.sin(t))) for t in a]
                ceiling = [[(s*x, y, z) for z, y in edge] for x in (LINER_X, W-.004)]
                self.grid(ceiling, [[[0, TYRE_R-y, zw-z] for z, y in edge]]*2, RUBBER, 'Inserts')
                wall = [[(s*LINER_X, mix(SILL, y, v), z) for z, y in edge] for v in (0, 1)]
                self.grid(wall, [-s, 0, 0], RUBBER, 'Inserts')
        # Underbody, kept clear of the wheelhouses.
        for z0, z1, x0, x1 in ((-L, L, -LINER_X, LINER_X),
                               (AXLE+ARCH_R, L, LINER_X, W), (-AXLE+ARCH_R, AXLE-ARCH_R, LINER_X, W),
                               (-L, -AXLE-ARCH_R, LINER_X, W)):
            for s in ((1,) if x0 < 0 else (-1, 1)):
                xs = sorted((s*x0, s*x1))
                floor = [[(x, SILL, z) for x in xs] for z in (z0, z1)]
                self.grid(floor, [0, -1, 0], BLACK, 'Inserts')

    def deck(self, z0, z1, crown):
        zs = np.linspace(z0, z1, 12)
        us = self.deck_width_samples
        pts = [[(u*side_x(z, belt(z)), belt(z)+crown*(1-u*u), z) for u in us] for z in zs]
        self.grid(pts, [0, 1, 0], self.paint, 'Paint')

    def faces(self):
        """Front and rear panels, lamps, grille and thin chrome bumpers."""
        for e in (1, -1):
            z = e*L
            top = float(belt(z))
            ys = np.linspace(SILL, top, 9)
            us = self.deck_width_samples
            pts = [[(u*side_x(z, y), y, z+e*.012*(1-u*u)) for u in us] for y in ys]
            self.grid(pts, [0, 0, e], self.paint, 'Paint')
            # Rectangular detail plates sit just proud of the panel.
            def plate(x0, x1, y0, y1, rgb, key, out=.006):
                q = [[(x, y, z+e*(.012+out)) for x in (x0, x1)] for y in (y0, y1)]
                self.grid(q, [0, 0, e], rgb, key)
            if e > 0:
                plate(-.43, .43, .555, .725, BLACK, 'Inserts')               # grille
                for k in range(1, 6):
                    y = .555+.170*k/6
                    plate(-.42, .42, y-.004, y+.004, CHROME, 'Inserts', .009)
                for s in (-1, 1):
                    plate(*sorted((s*.46, s*.71)), .555, .725, CHROME, 'Inserts', .007)
                    plate(*sorted((s*.475, s*.695)), .57, .71, color('f4efd8'), 'front', .010)
                    plate(*sorted((s*.53, s*.70)), .455, .505, color('f0a020'), 'turnR' if s > 0 else 'turnL', .008)
            else:
                for s in (-1, 1):
                    plate(*sorted((s*.40, s*.745)), .575, .745, BLACK, 'Inserts')
                    plate(*sorted((s*.415, s*.60)), .59, .73, color('c0201c'), 'stop', .009)
                    plate(*sorted((s*.61, s*.73)), .59, .73, color('f0a020'), 'turnR' if s > 0 else 'turnL', .009)
                plate(-.26, .26, .60, .72, color('2a2e31'), 'Inserts')       # plain recess, no plate
            # Bumper: a 6 cm chrome blade with short wrap-round returns.
            y = .405
            front = e*(L+.045)
            path = [(-(W-.02), y, e*(L-.13)), (-(W-.035), y, front-e*.02), (-(W-.10), y, front),
                    (0, y, front+e*.008), (W-.10, y, front), (W-.035, y, front-e*.02), (W-.02, y, e*(L-.13))]
            dense = np.concatenate([np.linspace(path[i], path[i+1], 5, endpoint=False) for i in range(len(path)-1)]
                                   + [[path[-1]]])
            self.bar(dense, .030, .018, CHROME, 'Inserts')
            self.bar([(-(W-.06), y-.045, front-e*.01), (W-.06, y-.045, front-e*.01)],
                     .012, .012, RUBBER, 'Inserts')

    def greenhouse(self):
        """Pillars, side glass with a stepped rear quarter, screens and roof."""
        def edge(v, front=True):
            z = mix(COWL_Z, SCREEN_TOP_Z, v) if front else mix(DECK_Z, BACKLIGHT_TOP_Z, v)
            return z

        def side_point(s, u, v):
            zf, zr = edge(v), edge(v, False)
            z = mix(zf, zr, u)
            yb = float(belt(z))
            y = mix(yb, ROOF, v)
            x = mix(side_x(z, yb), ROOF_W, v)
            return (s*x, y, z)

        # u segments: A pillar, front door glass, B pillar, rear door glass,
        # divider, stepped quarter glass, C pillar.
        segs = [(0, .035, 'Paint'), (.035, .395, 'Glass'), (.395, .425, 'Inserts'),
                (.425, .655, 'Glass'), (.655, .685, 'Inserts'), (.685, .855, 'Glass'), (.855, 1., 'Paint')]
        vglass, vrail = .045, .92
        for s in (-1, 1):
            hint = [s, .35, 0]
            for u0, u1, key in segs:
                us = np.linspace(u0, u1, 6 if key != 'Inserts' else 2)
                vs = [0, vglass, vrail, 1] if key == 'Glass' else np.linspace(0, 1, 6)
                if key == 'Glass':
                    # chrome belt seal, glass, black upper frame
                    for (va, vb), k, rgb in (((0, vglass), 'Inserts', CHROME),
                                             ((vglass, vrail), 'Glass', color('9db3bd')),
                                             ((vrail, 1), 'Inserts', BLACK)):
                        pts = [[side_point(s, u, v) for u in us] for v in np.linspace(va, vb, 3)]
                        if k == 'Glass':
                            pts = [[(p[0]-s*.012, p[1], p[2]) for p in row] for row in pts]
                            self.grid(pts, hint, np.append(color('9db3bd'), 150), k)
                            # frame return so the inset glass shows no gap
                            for uu in (u0, u1):
                                ret = [[side_point(s, uu, v), (side_point(s, uu, v)[0]-s*.012,) + side_point(s, uu, v)[1:]]
                                       for v in np.linspace(va, vb, 3)]
                                self.grid(ret, [0, 0, 1 if uu == u1 else -1], BLACK, 'Inserts')
                        else:
                            self.grid(pts, hint, rgb, k)
                else:
                    rgb = self.paint if key == 'Paint' else BLACK
                    pts = [[side_point(s, u, v) for u in us] for v in vs]
                    self.grid(pts, hint, rgb, key)
            # Drip rail along the roof edge.
            rail = [(s*(ROOF_W+.012), ROOF+.004, z) for z in np.linspace(SCREEN_TOP_Z+.02, BACKLIGHT_TOP_Z-.02, 12)]
            self.bar(rail, .008, .008, CHROME, 'Inserts')
            # Door handles and a black period mirror on the front door.
            for z in (.18, -.56):
                y = float(belt(z))-.06
                x0 = side_x(z, y)
                lo, hi = sorted((s*(x0-.002), s*(x0+.010)))
                self.box((lo, y-.012, z-.06), (hi, y+.012, z+.06), CHROME, 'Inserts')
            self.mirror(s)
        crown = .030
        # Windscreen and rear screen share their edges with the side frames.
        for front, crown0 in ((True, .02), (False, .02)):
            us = np.linspace(-1, 1, 13)
            rows = []
            for v in (0, .035, .15, .32, .5, .68, .85, .965, 1):
                p = side_point(1, 0. if front else 1., v)
                c = mix(crown0, crown, v)
                bulge = (.025 if front else .015)*(1 if front else -1)
                rows.append([(u*p[0], p[1]+c*(1-u*u), p[2]+bulge*(1-u*u)*math.sin(math.pi*v)) for u in us])
            rows = np.array(rows)
            inner = rows.copy()
            inner[:, :, 0] *= .985
            self.grid(rows[1:-1], [0, .6, 1 if front else -1], np.append(color('9db3bd'), 150), 'Glass')
            self.grid(rows[:2], [0, .6, 1 if front else -1], BLACK, 'Inserts')
            self.grid(rows[-2:], [0, .6, 1 if front else -1], BLACK, 'Inserts')
        # Roof with a 3 cm crown and shallow fore-aft rise.
        us = np.linspace(-1, 1, 13)
        roof = []
        for z in np.linspace(SCREEN_TOP_Z, BACKLIGHT_TOP_Z, 10):
            roof.append([(u*ROOF_W, ROOF+crown*(1-u*u), z) for u in us])
        self.grid(roof, [0, 1, 0], self.paint, 'Paint')

    def mirror(self, side):
        z, y = .80, .915
        x = side_x(z, y)
        lo, hi = sorted((side*(x-.01), side*(x+.075)))
        self.box((lo, y-.035, z-.025), (hi, y+.035, z+.025), BLACK, 'Inserts')

    def cabin(self):
        """Dark interior seen through the glass: liners, floor, seats and dash."""
        k, wall = 'Inserts', W-.05
        zs = np.linspace(DECK_Z, COWL_Z, 14)
        for s in (-1, 1):
            pts = [[(s*side_x(z, y)*.94, y, z) for z in zs] for y in (.30, .83)]
            self.grid(pts, [-s, 0, 0], DASH, k)
        self.grid([[(x, .30, z) for x in (-wall, wall)] for z in (DECK_Z, COWL_Z)], [0, 1, 0], DASH, k)
        self.grid([[(x, y, COWL_Z-.01) for x in (-wall, wall)] for y in (.30, .84)], [0, 0, -1], DASH, k)
        self.grid([[(x, y, DECK_Z+.01) for x in (-wall, wall)] for y in (.30, .88)], [0, 0, 1], DASH, k)
        head = [[(u*ROOF_W*.97, ROOF-.025, z) for u in (-1, 1)] for z in (SCREEN_TOP_Z, BACKLIGHT_TOP_Z)]
        self.grid(head, [0, -1, 0], color('8d877c'), k)
        self.box((-wall, .70, .62), (wall, .86, .92), DASH, k)                # dashboard
        self.box((-.55, .80, .66), (-.20, .95, .70), DASH, k)               # wheel shroud (LHD)
        for x in (-.38, .38):                                               # front seats
            self.box((x-.24, .30, -.05), (x+.24, .52, .45), CLOTH, k)
            self.box((x-.23, .52, -.12), (x+.23, 1.08, -.03), CLOTH, k)
            self.box((x-.12, 1.08, -.11), (x+.12, 1.22, -.05), CLOTH, k)
        self.box((-.70, .30, -1.08), (.70, .50, -.62), CLOTH, k)            # rear bench
        self.box((-.70, .50, -1.20), (.70, 1.00, -1.08), CLOTH, k)
        self.grid([[(x, .885, z) for x in (-wall, wall)] for z in (DECK_Z+.01, -1.20)], [0, 1, 0], DASH, k)

    # -- wheels and lamps --------------------------------------------------------
    def wheel(self, mesh, side):
        """Hub-local wheel: axis +X, outer face towards `side`."""
        a = np.linspace(0, math.tau, 25)
        ring = np.stack((np.zeros_like(a), -np.cos(a), np.sin(a)), axis=-1)
        hw = TYRE_W/2

        def circle(x, r):
            return side*x*hw*np.array([1, 0, 0]) + TYRE_R*r*ring
        prof = [(-1., .63), (-1., .93), (-.86, 1.), (.86, 1.), (1., .93), (1., .63)]
        hints = [-1., -.7, -.2, .2, .7, 1.]
        pts = [circle(x, r) for x, r in prof]
        hint = [ring*.6 + np.array([side*h, 0, 0]) for h in hints]
        cols = RUBBER*np.array([.8, .9, 1., 1., .9, .8])[:, None, None]
        p = np.array(pts)
        down, across = np.gradient(p, axis=(0, 1))
        n = np.cross(down, across)
        n = np.where(np.sum(n*np.array(hint), axis=-1, keepdims=True) < 0, -n, n)
        mesh.patch(p, n, cols)
        # Steel wheel with a plain domed cap on the outer face, dark on the inner.
        for face, rgb in ((1, HUB), (-1, RUBBER)):
            disc = [circle(face*x, r) for x, r in ((1., .63), (.80, .45), (.55, .22), (.45, 0.))]
            disc = np.array(disc)
            mesh.patch(disc, np.broadcast_to([side*face, 0, 0], disc.shape), rgb)

    def lamp_repeaters(self):
        for s, name in ((-1, 'turnL'), (1, 'turnR')):
            z, y = 1.62, .62
            x = side_x(z, y)
            q = [[(s*(x+.006), yy, zz) for zz in (z-.035, z+.035)] for yy in (y-.012, y+.012)]
            self.grid(q, [s, 0, 0], color('f0a020'), name)

    def build(self):
        self.lower_body()
        self.deck(COWL_Z, L, .020)
        self.deck(-L, DECK_Z, .020)
        self.faces()
        self.greenhouse()
        self.cabin()
        self.lamp_repeaters()
        return self


def mesh_batches(car, part='m5'):
    """Pack an assembled saloon using the motor pool part names."""
    out = []
    for key, kind in (('Paint', 'Paint'), ('Inserts', 'Trim'), ('Glass', 'Glass')):
        b = car.group[key].export(kind, 0)
        b.update(name=key, part=part)
        if key == 'Paint':
            b.update(smoothness=.70, metallic=.05)   # 1980 solid enamel, not metallic
        out.append(b)
    for key in LIGHTS:
        b = car.group[key].export('Trim', 0)
        b.update(name=key, part=part, mode='unlit', metallic=0, smoothness=0)
        out.append(b)
    for name, (x, _z) in WHEELS.items():
        m = Mesh()
        car.wheel(m, 1 if x > 0 else -1)
        b = m.export('Trim', 0)
        b.update(name=name, part=part)
        out.append(b)
    return out


def batches(paint='oat', part='m5'):
    return mesh_batches(Saloon(paint).build(), part)


def hubs():
    return {name: (x, TYRE_R, z) for name, (x, z) in WHEELS.items()}


def summary(bs):
    body = np.concatenate([b['positions'] for b in bs if not b['name'].startswith('wheel')])
    tris = {b['name']: len(b['indices']) for b in bs}
    return dict(
        triangles=int(sum(tris.values())), per_batch=tris,
        vertices=int(sum(len(b['positions']) for b in bs)),
        half_width_body=round(W, 4), half_width_with_mirrors=round(float(np.abs(body[:, 0]).max()), 4),
        half_length=round(float(np.abs(body[:, 2]).max()), 4),
        height=round(float(body[:, 1].max()), 4), lowest_body_point=round(float(body[:, 1].min()), 4),
        wheelbase=2*AXLE, track=2*TRACK, tyre_radius=TYRE_R, tyre_width=TYRE_W,
        hubs={k: [round(c, 4) for c in v] for k, v in hubs().items()},
        wheel_travel=dict(bump=BUMP, droop=DROOP), max_steer_deg=24,
    )


def write_obj(bs, path):
    lines, base = ['# CitySaloon preview, metres, +X right, +Y up, +Z forward'], 1
    for b in bs:
        p = b['positions'].astype(float)
        if b['name'] in WHEELS:
            p = p + np.array(hubs()[b['name']])
        lines.append(f"o {b['name']}")
        lines += [f'v {x:.5f} {y:.5f} {z:.5f}' for x, y, z in p]
        lines += [f'vn {x:.4f} {y:.4f} {z:.4f}' for x, y, z in b['normals']]
        lines += [f'f {a+base}//{a+base} {c+base}//{c+base} {d+base}//{d+base}' for a, c, d in b['indices']]
        base += len(p)
    Path(path).write_text('\n'.join(lines)+'\n')


def digest(bs):
    h = hashlib.sha256()
    for b in bs:
        for k in ('positions', 'normals', 'colors', 'indices'):
            h.update(np.ascontiguousarray(b[k]).tobytes())
    return h.hexdigest()


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--paint', default='oat', choices=sorted(PALETTE))
    ap.add_argument('--obj')
    ap.add_argument('--pack')
    args = ap.parse_args()
    bs = batches(args.paint)
    if args.obj:
        write_obj(bs, args.obj)
    if args.pack:
        sys.path.insert(0, str(TOOLS/'Smichov'))
        from geometry import write_pack
        write_pack(args.pack, bs)
    s = summary(bs)
    s['sha256'] = digest(bs)
    print(json.dumps(s, indent=1))
