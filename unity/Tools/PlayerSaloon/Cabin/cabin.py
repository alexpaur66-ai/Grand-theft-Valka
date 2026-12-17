"""SaloonCabin: the period interior of the city saloon (tasks 389–391).

Original geometry in the saloon's own frame: metres, origin on the road midway
between the axles, +X right, +Y up, +Z forward (the frame of the CitySaloon
body, pinned at PR #280 head d56b3c5). Moving parts are exported in their own
local frames so the runtime can drive them:

* `wheel`: rim in the local XY plane, centre at the origin, driver on local -Z.
  Place at WHEEL_PIVOT, rotate about local +X by WHEEL_TILT (top of the rim
  forward), then by the steering-wheel angle about local +Z.
* `needleSpeed`, `needleFuel`, `needleTemp`: upright neutral needles on a face
  in the local XY plane, driver on local -Z. Place at the dial pivot, tilt about
  local +X by DIAL_TILT, then rotate about local +Z by `dial_angle(...)`.
* `pedalClutch`, `pedalBrake`, `pedalThrottle`: hinge at the origin on local
  +X; rotate about local +X by up to PEDAL_TRAVEL (positive = pressed).

All dimensions are design values chosen to fit the pinned body; none is a
measurement of a real car. No brand, badge or copied pattern is drawn.

    python3 -B unity/Tools/PlayerSaloon/Cabin/cabin.py               # summary
    python3 -B unity/Tools/PlayerSaloon/Cabin/cabin.py --pack OUT    # PD01 pack
    python3 -B unity/Tools/PlayerSaloon/Cabin/cabin.py --anchors     # rewrite anchors.json
"""
from collections import defaultdict
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(TOOLS / 'MotorPool' / 'CitySaloon'))
sys.path.insert(0, str(TOOLS / 'Fleet'))
import city_saloon as cs  # noqa: E402
from coach import Mesh, color, mix  # noqa: E402

CONTRACT = dict(path='unity/Tools/PlayerSaloon/Coachwork/contract.json', version=1,
                commit='67bb8178caded9cf91a3ea496ef64a43e89dbb5c')
PINNED_SALOON = dict(pr=280, head='d56b3c59dd77403af996bbe30763d89bf9f9a307',
                     path='unity/Tools/MotorPool/CitySaloon/city_saloon.py',
                     body_sha256='be67e1f74bc54c402db67f5ac027c72ce6e778115b64f7d2225cdef46aa47aa6')

# ---- anchors (design values, metres, saloon frame) ---------------------------
DRIVER_X = -0.38                       # left-hand drive, same seat line as the #280 body
H_POINT = (DRIVER_X, 0.500, 0.060)     # Coachwork contract v1 seat_driver.h_point
EYE = (DRIVER_X, 1.130, -0.020)        # Coachwork contract v1 seat_driver.eye
EYE_PITCH = 8.0                        # degrees down at rest, as the GT seat view
VFOV = 68.0                            # vertical field of view, as the GT seat view
NEAR_PLANE = 0.08                      # PragueGame.cs street camera
WHEEL_PIVOT = (DRIVER_X, 0.820, 0.480)  # Coachwork contract v1 steering.wheel_centre
WHEEL_TILT = 22.0                      # contract column 22 deg from horizontal = rim plane 22 deg from vertical
RIM_R, RIM_TUBE = 0.190, 0.0115        # 380 mm wheel with a 23 mm rim
STEER_RATIO = 17.0                     # wheel degrees per road-wheel degree
DIAL_TILT = 20.0
SPEED_PIVOT = (-0.335, 0.860, 0.740)
COMBI_PIVOT = (-0.452, 0.860, 0.740)
SPEED_R, COMBI_R = 0.046, 0.034
SPEED_MAX, SPEED_SWEEP = 160.0, 240.0  # km/h over 240 degrees
COMBI_SWEEP = 70.0                     # each half needle
BINNACLE, RECESS_Y = 0.17, 0.79
PEDALS = {'pedalClutch': (-0.505, 0.62, 0.83), 'pedalBrake': (-0.395, 0.62, 0.83),
          'pedalThrottle': (-0.275, 0.61, 0.86)}
NUMERAL_H = 0.0085
PEDAL_TRAVEL = 18.0
MIRROR_CENTRE = (0.000, 1.270, 0.365)
SEAT_RAIL_Z = (-0.08, 0.10)            # Coachwork contract v1 seat_driver.rail_travel_z

# ---- palette: original period interior --------------------------------------
TWEED_A, TWEED_B, TWEED_C = color('5a4636'), color('6e5843'), color('3f3128')
VINYL, DASH_C, DASH_TOP = color('2f2a26'), color('2b2826'), color('22201e')
LINER, HEADLINER = color('6b5c4c'), color('b9b0a0')
FLOOR_C, METAL, CHROME = color('1f1c1a'), color('80878a'), color('b9c1c5')
FACE, INK, RED, AMBER, GREEN = color('15171a'), color('e8e2cf'), color('cf4b3a'), color('e0a030'), color('6fbf73')
RIM_C, MIRROR_GLASS = color('1c1a19'), color('9aa6ad')
# Alpha in the pack is multiplied by 1.30–2.18 in PragueSurface's glass pass.
DIAL_LENS_ALPHA = 18


def rot_x(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def speed_angle(kmh):
    """Needle angle in degrees about local +Z (positive = anticlockwise as seen
    by the driver is negative here, so readings rotate clockwise)."""
    v = min(max(abs(kmh), 0.0), SPEED_MAX)
    return SPEED_SWEEP / 2 - SPEED_SWEEP * v / SPEED_MAX


def combi_angle(fraction, left):
    """Fuel (left half) or temperature (right half), fraction 0..1."""
    f = min(max(fraction, 0.0), 1.0)
    base = 90 + 55 if left else -90 - 55
    return base - COMBI_SWEEP * f if left else base + COMBI_SWEEP * f


def tweed(shape, pitch=(5, 3)):
    """Original two-tone woven check on a grid: per-vertex colours."""
    r, c = shape
    i, j = np.meshgrid(np.arange(r), np.arange(c), indexing='ij')
    warp = (i // 1) % pitch[0] == 0
    weft = (j // 1) % pitch[1] == 0
    out = np.where((warp ^ weft)[..., None], TWEED_B, TWEED_A)
    return np.where((warp & weft)[..., None], TWEED_C, out)


class Shell(cs.Saloon):
    """The pinned body without its placeholder interior blocks."""

    def cabin(self):
        pass


class Interior(cs.Saloon):
    def __init__(self):
        super().__init__('oat')
        self.group = defaultdict(Mesh)
        self.parts = {}

    # ---- helpers ----
    def part(self, name):
        return self.parts.setdefault(name, Mesh())

    def pgrid(self, mesh, points, hint, rgb):
        p = np.array(points, float)
        hint = np.broadcast_to(np.asarray(hint, float), p.shape)
        down, across = np.gradient(p, axis=(0, 1))
        n = np.cross(down, across)
        n = np.where(np.sum(n*hint, axis=-1, keepdims=True) < 0, -n, n)
        n = np.where(np.linalg.norm(n, axis=-1, keepdims=True) < 1e-10, hint, n)
        mesh.patch(p, n, rgb)

    def pbox(self, mesh, lo, hi, rgb):
        self.box(lo, hi, rgb, '__tmp')
        for p, n, c, uv, tri in self.group['__tmp'].items:
            mesh.items.append((p, n, c, uv, tri - tri.min() + mesh.base))
            mesh.base += len(p)
        del self.group['__tmp']

    # ---- fixed trim ----
    def lining(self, side, ys, zs, part='Trim', plane=None):
        zs = np.broadcast_to(zs, (len(ys), np.shape(zs)[-1]))
        if plane is None:
            pts = [[(side*cs.side_x(z, y)*.94, y, z) for z in row] for y, row in zip(ys, zs)]
        else:
            pts = [[(plane, y, z) for z in row] for y, row in zip(ys, zs)]
        rgb = np.broadcast_to(LINER, (*zs.shape, 3)).copy()
        band = (ys > .52) & (ys < .70)
        if band.any():
            rgb[band] = tweed((band.sum(), zs.shape[1]))
        self.grid(pts, [-side, 0, 0], rgb, part)

    def side_liner(self, side):
        self.lining(side, np.linspace(.30, .83, 12), np.linspace(cs.DECK_Z, cs.COWL_Z, 16))
        # Door pull and window winder on the front door card.
        x = side*(cs.side_x(.25, .62)*.94 - .02)
        self.box(*sorted_box((x, .60, .10), (x - side*.035, .625, .34)), VINYL, 'Trim')
        xw = side*(cs.side_x(.45, .55)*.94 - .015)
        self.box(*sorted_box((xw, .535, .43), (xw - side*.05, .55, .445)), CHROME, 'Trim')

    def floor_and_walls(self):
        k = 'Trim'
        wall = cs.W - .05
        for side in (-1, 1):
            self.side_liner(side)
        # Ribbed rubber floor mat.
        xs = np.linspace(-wall, wall, 2)
        zf = np.linspace(cs.DECK_Z, cs.COWL_Z, 40)
        rib = np.where(np.arange(len(zf)) % 2 == 0, 1.0, .82)[:, None, None]
        self.grid([[(x, .30, z) for x in xs] for z in zf], [0, 1, 0], FLOOR_C*rib, k)
        # Firewall and toe board under the dash.
        self.grid([[(x, y, .93) for x in (-wall, wall)] for y in (.30, .70)], [0, 0, -1], FLOOR_C, k)
        self.grid([[(x, .30 + .25*t, .78 + .15*t) for x in (-wall, wall)] for t in (0, 1)],
                  [0, .6, -.8], FLOOR_C, k)
        # Headliner with a perforated dot pattern (alternating rows of light vertices).
        us = np.linspace(-1, 1, 15)
        zh = np.linspace(cs.BACKLIGHT_TOP_Z, cs.SCREEN_TOP_Z, 30)
        dots = np.where(((np.arange(len(zh))[:, None] + np.arange(len(us))[None]) % 2 == 0), 1.0, .93)
        self.grid([[(u*cs.ROOF_W*.97, cs.ROOF - .025 + .02*(1 - u*u), z) for u in us] for z in zh],
                  [0, -1, 0], HEADLINER*dots[..., None], k)
        # Parcel shelf and rear panel.
        self.grid([[(x, .885, z) for x in (-wall, wall)] for z in (cs.DECK_Z + .01, -1.20)], [0, 1, 0], DASH_C, k)
        self.grid([[(x, y, cs.DECK_Z + .01) for x in (-wall, wall)] for y in (.30, .885)], [0, 0, 1], DASH_C, k)

    def dashboard(self):
        k = 'Trim'
        wall = cs.W - .06
        # Padded top: a roll from the screen base towards the driver.
        lo, hi = DRIVER_X - BINNACLE, DRIVER_X + BINNACLE
        xs = np.unique(np.concatenate((np.linspace(-wall, wall, 9), [lo - .001, lo, hi, hi + .001])))
        prof = [(.935, .835), (.86, .855), (.74, .862), (.66, .850), (.625, .815), (.62, .76), (.64, .60)]
        # The instruments sit in a recess: inside the binnacle the roll drops to RECESS_Y.
        pts = [[(x, min(y, RECESS_Y) if (lo <= x <= hi and z >= .66) else y, z) for x in xs] for z, y in prof]
        hint = [[0, .7, -.7]] * len(prof)
        self.grid(pts, np.array(hint)[:, None, :].repeat(len(xs), 1), DASH_TOP, k)
        self.grid([[(x, .60, z) for x in (-wall, wall)] for z in (.64, .93)], [0, -1, 0], DASH_C, k)
        # Binnacle hood over the instruments.
        hood = [[(x, .955 + .015*(1 - ((x - DRIVER_X)/.17)**2), z) for x in np.linspace(DRIVER_X - .17, DRIVER_X + .17, 9)]
                for z in (.69, .80)]
        self.grid(hood, [0, 1, 0], DASH_TOP, k)
        self.grid([[(x, y, .69) for x in np.linspace(DRIVER_X - .17, DRIVER_X + .17, 9)] for y in (.955, .965)],
                  [0, 0, -1], DASH_TOP, k)
        for s in (-1, 1):
            x = DRIVER_X + s*.17
            self.grid([[(x, y, z) for z in (.66, .80)] for y in (RECESS_Y, .96)], [s, 0, 0], DASH_C, k)
        # Recessed cluster panel behind both dials.
        c = rot_x(DIAL_TILT)
        panel = [[(np.array((x, y, .006)) @ c.T) + (DRIVER_X, SPEED_PIVOT[1], .740) for x in np.linspace(-.16, .16, 2)]
                 for y in np.linspace(-.07, .075, 2)]
        self.grid(panel, np.array([0, 0, -1]) @ c.T, FACE, k)
        # Centre console: heater slides and a radio with a blank fascia.
        self.box((-.13, .66, .64), (.13, .80, .665), VINYL, k)
        for i, x in enumerate(np.linspace(-.09, .09, 3)):
            self.box((x - .006, .74, .632), (x + .006, .755, .64), CHROME, k)
        self.box((-.09, .675, .632), (.09, .715, .64), color('121314'), k)
        self.box((-.07, .69, .628), (-.02, .70, .633), AMBER, k)          # tuning scale
        self.box((-.13, .30, .20), (.13, .42, .64), VINYL, k)             # tunnel
        # Glovebox lid with a chrome push button.
        self.box((.16, .66, .615), (.56, .79, .63), DASH_C, k)
        self.box((.34, .755, .608), (.38, .77, .616), CHROME, k)

    def seats(self):
        k = 'Trim'
        for x0 in (DRIVER_X, -DRIVER_X):
            # Cushion: tweed centre panel between vinyl bolsters.
            xs = np.linspace(x0 - .22, x0 + .22, 13)
            zs = np.linspace(-.02, .44, 12)
            top = lambda x, z: .52 + .025*(np.abs(x - x0)/.22)**4 + .015*(z/.44)  # noqa: E731
            pts = [[(x, top(x, z), z) for x in xs] for z in zs]
            rgb = tweed((len(zs), len(xs)))
            rgb[:, :2] = VINYL
            rgb[:, -2:] = VINYL
            self.grid(pts, [0, 1, 0], rgb, k)
            self.box((x0 - .23, .32, -.04), (x0 + .23, .52, .45), VINYL, k)
            # Backrest, reclined 14 degrees, pleated tweed front.
            ys = np.linspace(.54, 1.10, 14)
            back = [[(x, y, -.03 - (y - .54)*math.tan(math.radians(14)) + .012*(np.abs(x - x0)/.22)**4)
                     for x in xs] for y in ys]
            rgb = tweed((len(ys), len(xs)), (2, 3))
            rgb[:, :2] = VINYL
            rgb[:, -2:] = VINYL
            self.grid(back, [0, 0, 1], rgb, k)
            zb = -.03 - .56*math.tan(math.radians(14))
            self.grid([[(x, y, z - .08) for x in (x0 - .22, x0 + .22)] for y, z in ((.54, -.03), (1.10, zb))],
                      [0, 0, -1], VINYL, k)
            # Head restraint.
            self.box((x0 - .12, 1.12, zb - .10), (x0 + .12, 1.27, zb - .02), VINYL, k)
            for s in (-1, 1):
                self.box((x0 + s*.07 - .006, 1.08, zb - .07), (x0 + s*.07 + .006, 1.12, zb - .05), CHROME, k)
        # Rear bench.
        xs = np.linspace(-.70, .70, 21)
        zs = np.linspace(-1.08, -.62, 6)
        self.grid([[(x, .50, z) for x in xs] for z in zs], [0, 1, 0], tweed((len(zs), len(xs))), k)
        self.box((-.70, .30, -1.08), (.70, .50, -.62), VINYL, k)
        self.grid([[(x, y, -1.08) for x in xs] for y in np.linspace(.50, 1.0, 8)], [0, 0, 1],
                  tweed((8, len(xs))), k)

    def controls(self):
        k = 'Trim'
        # Column shroud from the dash towards the wheel.
        c = rot_x(WHEEL_TILT)
        axis = np.array((0, 0, 1)) @ c.T  # rim normal away from the driver
        base = np.array(WHEEL_PIVOT) + axis*.05
        top = np.array(WHEEL_PIVOT) + axis*.26
        self.bar([base, top], .030, .032, VINYL, k)
        # Indicator stalk on the left of the column.
        p = np.array(WHEEL_PIVOT) + axis*.09
        self.bar([p, p + (-.13, .01, -.02)], .005, .005, color('2a2a2a'), k)
        # Gear lever: four speeds plus reverse, plain round knob.
        self.bar([(-.03, .42, .33), (-.05, .70, .28)], .007, .007, METAL, k)
        self.box((-.075, .695, .255), (-.025, .745, .305), color('1b1a19'), k)
        self.box((-.08, .42, .25), (.02, .44, .41), VINYL, k)              # gaiter boot
        # Handbrake lever between the seats.
        self.bar([(.02, .43, .05), (.02, .52, -.15)], .012, .015, VINYL, k)

    def wing_mirror(self, side, part='Mirror'):
        # Glass on the rear face of the exterior mirror case.
        zm, ym = .80, .915
        xm = cs.side_x(zm, ym)
        lo, hi = sorted((side*xm, side*(xm + .065)))
        self.grid([[(xx, yy, zm - .026) for xx in (lo, hi)] for yy in (ym - .029, ym + .029)],
                  [0, 0, -1], MIRROR_GLASS, part)

    def mirrors(self):
        # Interior mirror on the screen header: case and glass facing the driver.
        x, y, z = MIRROR_CENTRE
        self.box((x - .115, y - .032, z + .004), (x + .115, y + .032, z + .03), DASH_C, 'Trim')
        self.bar([(x, y + .02, z + .02), (x, cs.ROOF - .04, .325)], .006, .006, DASH_C, 'Trim')  # stalk to the header
        self.grid([[(xx, yy, z + .002) for xx in (x - .108, x + .108)] for yy in (y - .026, y + .026)],
                  [0, 0, -1], MIRROR_GLASS, 'Mirror')
        for side in (-1, 1):
            self.wing_mirror(side)
        # Sun visors folded flat to the headliner.
        for x0 in (DRIVER_X, -DRIVER_X):
            self.box((x0 - .17, cs.ROOF - .052, .14), (x0 + .17, cs.ROOF - .034, .29), HEADLINER*.9, 'Trim')

    # ---- moving parts ----
    def wheel(self):
        m = self.part('wheel')
        a = np.linspace(0, math.tau, 49)
        b = np.linspace(0, math.tau, 9)
        rim = [[((RIM_R + RIM_TUBE*math.cos(v))*math.cos(u), (RIM_R + RIM_TUBE*math.cos(v))*math.sin(u),
                 RIM_TUBE*math.sin(v)) for v in b] for u in a]
        hint = [[(math.cos(v)*math.cos(u), math.cos(v)*math.sin(u), math.sin(v)) for v in b] for u in a]
        grip = np.where((np.arange(len(a)) % 4 == 0)[:, None, None], RIM_C*1.35, RIM_C)
        self.pgrid(m, rim, hint, np.broadcast_to(grip, (len(a), len(b), 3)))
        # Two spokes dropping below the centre (period layout), leaving the top half open.
        for s in (-1, 1):
            ang = math.radians(-90 + s*65)
            tip = (RIM_R*math.cos(ang), RIM_R*math.sin(ang), 0)
            self.pbar(m, [(s*.03, -.012, -.004), tip], .011, .004, color('262422'))
        # Horn pad (plain, no emblem).
        aa = np.linspace(0, math.tau, 25)
        disc = [[(r*math.cos(t), r*math.sin(t) - .01, -.012 - .006*(1 - r/.05)) for t in aa] for r in (.05, .03, 0.)]
        self.pgrid(m, disc, [0, 0, -1], color('2c2926'))
        # Top-dead-centre stripe on the rim.
        self.pbox(m, (-.006, RIM_R - RIM_TUBE - .001, -RIM_TUBE - .001), (.006, RIM_R + RIM_TUBE + .001, RIM_TUBE + .001),
                  color('8a7a5a'))

    def pbar(self, mesh, path, half_h, half_d, rgb):
        self.bar(path, half_h, half_d, rgb, '__bar')
        for p, n, c, uv, tri in self.group['__bar'].items:
            mesh.items.append((p, n, c, uv, tri - tri.min() + mesh.base))
            mesh.base += len(p)
        del self.group['__bar']

    def dial_faces(self):
        """Faces, ticks and numerals in each dial frame, then placed in the cabin."""
        for pivot, r, kind in ((SPEED_PIVOT, SPEED_R, 'speed'), (COMBI_PIVOT, COMBI_R, 'combi')):
            face, marks = Mesh(), Mesh()
            aa = np.linspace(0, math.tau, 37)
            self.pgrid(face, [[(rr*math.cos(t), rr*math.sin(t), 0.) for t in aa] for rr in (r, 0.)], [0, 0, -1], FACE)
            bezel = [[((r + w)*math.cos(t), (r + w)*math.sin(t), d) for t in aa] for w, d in ((0, 0), (.004, -.006), (.007, -.006))]
            self.pgrid(face, bezel, [0, 0, -1], CHROME)
            if kind == 'speed':
                for v in range(0, 161, 10):
                    t = math.radians(90 + speed_angle(v))
                    major = v % 20 == 0
                    l = .010 if major else .005
                    self.stroke(marks, (r - .003)*np.array((math.cos(t), math.sin(t))),
                                (r - .003 - l)*np.array((math.cos(t), math.sin(t))), .0018 if major else .0010, INK)
                    if v % 40 == 0:
                        self.numeral(marks, str(v), (r - .023)*np.array((math.cos(t), math.sin(t))), NUMERAL_H, INK)
            else:
                for left in (True, False):
                    for f in np.linspace(0, 1, 5):
                        t = math.radians(90 + combi_angle(f, left))
                        rgb = RED if ((left and f == 0) or (not left and f == 1)) else INK
                        self.stroke(marks, (r - .003)*np.array((math.cos(t), math.sin(t))),
                                    (r - .010)*np.array((math.cos(t), math.sin(t))), .0016, rgb)
                # Pictograms reduced to letters: E/F and C/H, original strokes.
                for text, f, left in (('E', 0, True), ('F', 1, True), ('C', 0, False), ('H', 1, False)):
                    t = math.radians(90 + combi_angle(f, left))
                    self.numeral(marks, text, (r - .018)*np.array((math.cos(t), math.sin(t))), .006, INK)
            c = rot_x(DIAL_TILT)
            for mesh, key in ((face, 'Trim'), (marks, 'Markings')):
                for p, n, col, uv, tri in mesh.items:
                    g = self.group[key]
                    g.items.append((p @ c.T + pivot, n @ c.T, col, uv, tri - tri.min() + g.base))
                    g.base += len(p)
            # Lens over the dial.
            lens = [[(np.array((rr*math.cos(t), rr*math.sin(t), -.009)) @ c.T + pivot) for t in aa] for rr in (r + .004, 0.)]
            self.grid(lens, np.array((0, 0, -1)) @ c.T, np.append(color('c8d0d4'), DIAL_LENS_ALPHA), 'Glass')
        # Warning lamps between the dials: charge, oil, indicator, main beam.
        c = rot_x(DIAL_TILT)
        for i, rgb in enumerate((RED, RED, GREEN, color('4a78d0'))):
            p = np.array((0, .055, -.001)) @ c.T + (0, SPEED_PIVOT[1], .740)
            p = np.array((DRIVER_X - .03 + .02*i, p[1], p[2]))
            q = [[p + np.array((dx, dy, 0)) @ c.T for dx in (-.006, .006)] for dy in (-.004, .004)]
            self.grid(q, np.array((0, 0, -1)) @ c.T, rgb*.45, 'Trim')

    def stroke(self, mesh, p0, p1, width, rgb):
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        d = p1 - p0
        d = d / max(np.linalg.norm(d), 1e-9)
        nrm = np.array((-d[1], d[0]))*width/2
        pts = [[(*(p0 + s*nrm), -.0005), (*(p1 + s*nrm), -.0005)] for s in (-1, 1)]
        self.pgrid(mesh, pts, [0, 0, -1], rgb)

    SEGMENTS = {  # original seven-segment-like glyphs: (x0,y0,x1,y1) in a 0..1 x 0..2 box
        '0': [(0, 0, 1, 0), (1, 0, 1, 2), (1, 2, 0, 2), (0, 2, 0, 0)],
        '1': [(.5, 0, .5, 2)],
        '2': [(0, 2, 1, 2), (1, 2, 1, 1), (1, 1, 0, 1), (0, 1, 0, 0), (0, 0, 1, 0)],
        '4': [(0, 2, 0, 1), (0, 1, 1, 1), (1, 2, 1, 0)],
        '6': [(1, 2, 0, 2), (0, 2, 0, 0), (0, 0, 1, 0), (1, 0, 1, 1), (1, 1, 0, 1)],
        '8': [(0, 0, 1, 0), (1, 0, 1, 2), (1, 2, 0, 2), (0, 2, 0, 0), (0, 1, 1, 1)],
        'E': [(1, 2, 0, 2), (0, 2, 0, 0), (0, 0, 1, 0), (0, 1, .7, 1)],
        'F': [(1, 2, 0, 2), (0, 2, 0, 0), (0, 1, .7, 1)],
        'C': [(1, 2, 0, 2), (0, 2, 0, 0), (0, 0, 1, 0)],
        'H': [(0, 0, 0, 2), (1, 0, 1, 2), (0, 1, 1, 1)],
    }

    def numeral(self, mesh, text, centre, height, rgb):
        w = height*.5
        gap = w*.45
        total = len(text)*w + (len(text) - 1)*gap
        for i, ch in enumerate(text):
            x0 = centre[0] - total/2 + i*(w + gap)
            y0 = centre[1] - height/2
            for a, b, c2, d in self.SEGMENTS[ch]:
                self.stroke(mesh, (x0 + a*w, y0 + b*height/2), (x0 + c2*w, y0 + d*height/2), height*.14, rgb)

    def needles(self):
        for name, length, rgb in (('needleSpeed', SPEED_R - .006, color('f06a30')),
                                  ('needleFuel', COMBI_R - .008, color('f06a30')),
                                  ('needleTemp', COMBI_R - .008, color('f06a30'))):
            m = self.part(name)
            self.pgrid(m, [[(-.0016, -.008, -.003), (.0016, -.008, -.003)],
                           [(-.0004, length, -.003), (.0004, length, -.003)]], [0, 0, -1], rgb)
            aa = np.linspace(0, math.tau, 13)
            self.pgrid(m, [[(.0045*math.cos(t), .0045*math.sin(t), z) for t in aa] for z in (-.0035, -.0065)],
                       [0, 0, -1], color('202020'))
            self.pgrid(m, [[(rr*math.cos(t), rr*math.sin(t), -.0065) for t in aa] for rr in (.0045, 0.)],
                       [0, 0, -1], color('202020'))

    def pedals(self):
        for name, (x, y, z) in PEDALS.items():
            m = self.part(name)
            pad_w = .085 if name == 'pedalBrake' else (.06 if name == 'pedalClutch' else .045)
            if name == 'pedalThrottle':  # floor-hinged organ throttle reaching up to its pivot
                drop = (0, -.22, -.08)
            else:
                drop = (0, -.21, -.07)
            self.pbar(m, [(0, 0, 0), drop], .008, .006, METAL)
            px, py, pz = drop
            self.pbox(m, (px - pad_w/2, py - .035, pz - .012), (px + pad_w/2, py + .035, pz), color('1e1e1e'))

    def build(self):
        self.floor_and_walls()
        self.dashboard()
        self.seats()
        self.controls()
        self.mirrors()
        self.dial_faces()
        self.wheel()
        self.needles()
        self.pedals()
        return self


def sorted_box(a, b):
    lo = tuple(min(p, q) for p, q in zip(a, b))
    hi = tuple(max(p, q) for p, q in zip(a, b))
    return lo, hi


def batches(part='saloonCabin'):
    """PD01-ready batches. Fixed trim in the body frame, moving parts in their own frames."""
    return mesh_batches(Interior().build(), part)


def mesh_batches(car, part='saloonCabin'):
    out = []
    for key, kind, extra in (('Trim', 'Trim', dict(smoothness=.18, metallic=0.)),
                             ('Markings', 'Trim', dict(mode='unlit', smoothness=0., metallic=0.)),
                             ('Mirror', 'Trim', dict(smoothness=.96, metallic=1.)),
                             ('Glass', 'Glass', {})):
        b = car.group[key].export(kind, 0)
        b.update(name=key, part=part, **extra)
        out.append(b)
    for name, mesh in car.parts.items():
        b = mesh.export('Trim', 0)
        b.update(name=name, part=part, smoothness=.25 if name == 'wheel' else .4)
        out.append(b)
    return out


def shell_batches():
    return cs.mesh_batches(Shell('oat').build())


def anchors():
    return dict(
        frame='CitySaloon body frame: metres, origin on the road midway between the axles, +X right, +Y up, +Z forward',
        pinned_saloon=PINNED_SALOON,
        status='Eye, H-point, wheel centre, rim radius and column angle adopted from Coachwork contract.json v1 '
               '(branch agent/386-saloon-coachwork, commit 67bb817). Dial, pedal and mirror anchors are this packet\'s design values.',
        contract=CONTRACT,
        h_point=H_POINT, eye=EYE, eye_pitch_deg=EYE_PITCH, vfov_deg=VFOV, near_plane=NEAR_PLANE,
        seat_rail_z=SEAT_RAIL_Z,
        wheel=dict(pivot=WHEEL_PIVOT, tilt_deg=WHEEL_TILT, rim_radius=RIM_R, rim_tube=RIM_TUBE,
                   steer_ratio=STEER_RATIO, rotate='local +Z after the X tilt'),
        dials=dict(tilt_deg=DIAL_TILT,
                   needleSpeed=dict(pivot=SPEED_PIVOT, radius=SPEED_R, max_kmh=SPEED_MAX, sweep_deg=SPEED_SWEEP),
                   needleFuel=dict(pivot=COMBI_PIVOT, radius=COMBI_R, sweep_deg=COMBI_SWEEP),
                   needleTemp=dict(pivot=COMBI_PIVOT, radius=COMBI_R, sweep_deg=COMBI_SWEEP)),
        pedals=dict({k: v for k, v in PEDALS.items()}, travel_deg=PEDAL_TRAVEL, rotate='local +X'),
        interior_mirror=MIRROR_CENTRE,
    )


def write_anchors(path=HERE / 'anchors.json'):
    Path(path).write_text(json.dumps(anchors(), indent=1) + '\n')


def summary(bs):
    return dict(triangles=int(sum(len(b['indices']) for b in bs)),
                per_batch={b['name']: int(len(b['indices'])) for b in bs},
                body_sha256=cs.digest(cs.batches('oat')),
                cabin_sha256=cs.digest(bs))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--pack')
    ap.add_argument('--anchors', action='store_true')
    args = ap.parse_args()
    bs = batches()
    if args.pack:
        sys.path.insert(0, str(TOOLS / 'Smichov'))
        from geometry import write_pack
        write_pack(args.pack, bs)
    if args.anchors:
        write_anchors()
    print(json.dumps(summary(bs), indent=1))
