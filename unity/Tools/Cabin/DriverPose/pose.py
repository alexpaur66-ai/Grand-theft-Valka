"""Seat one existing crowd resident at the wheel of the GT or the crossover.

Everything here is offline and deterministic. The figure is the crowd's own
skinned wardrobe from Residents.bytes (no new rig, no imported people). The
joint chain and bone lengths follow Crowd/Stride.cs: spine and pelvis share a
point, shoulders at (+-0.19, 0.444) above it, upper arm 0.300 m, forearm
0.254 m, thigh and shin 0.432 m each. Rotations use the same algebra as
System.Numerics (yaw about Y, pitch about X, roll about Z, right-hand rule)
so a pose solved here can be fed to the runtime rig unchanged.

Anchors, all read from the game's own files:
  * the eye midpoint is placed on the seat camera (GtCabin.Eye,
    CrossoverCabin.Eye), so the exterior figure and the seat view agree;
  * both fists close on the rim centreline at the grip angles that
    GloveMotion gives at a straight wheel (right +12 deg, left 166 deg);
  * hips go down onto the cushion found by a vertical ray into the car's
    own interior triangles, and the feet onto the floor found the same way.
"""
import math
from dataclasses import dataclass

import numpy as np

import pack

UPPER, FORE, LEG, SOLE = .300, .254, .432, .086
# Bind-space joint origins (Stride.Bind), spine at the origin.
BIND = np.array([
    (0, 0, 0), (0, .66, .028), (0, .66, .028), (0, .66, .028), (0, 0, 0), (0, 0, 0),
    (-.19, .444, 0), (-.19, .144, 0), (-.19, -.11, 0),
    (-.083, 0, 0), (-.083, -.432, 0), (-.083, -.864, 0),
    (.19, .444, 0), (.19, .144, 0), (.19, -.11, 0),
    (.083, 0, 0), (.083, -.432, 0), (.083, -.864, 0),
    (-.19, -.196, 0), (.19, -.196, 0)], float)
# Centre of the closed fist's grip gap in the wrist frame of the right hand
# (Stride.GripOffset, measured from Residents.bytes); mirrored for the left.
GRIP = np.array([-.011, -.104, 0.])
# Eye midpoint relative to the head joint: mean of the eyelid-weighted
# vertices of the near mesh (joint 2), measured by eye_offset() below.
HEAD_BIND = BIND[1]


def rot(axis, a):
    c, s = math.cos(a), math.sin(a)
    x, y, z = axis
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


def ypr(yaw=0., pitch=0., roll=0.):
    """System.Numerics Quaternion.CreateFromYawPitchRoll as a matrix."""
    return rot((0, 1, 0), yaw) @ rot((1, 0, 0), pitch) @ rot((0, 0, 1), roll)


def basis(x, y, z):
    return np.stack((x, y, z), 1)


def unit(v):
    return v / np.linalg.norm(v)


@dataclass(frozen=True)
class Car:
    name: str
    pack: str
    driver: tuple          # (part, name) of the existing static driver batch
    eye: tuple             # seat camera, car body frame
    wheel: tuple           # rim centre, car body frame
    column_deg: float      # Euler X of the column (GtCabin/CrossoverCabin)
    rim: float             # rim centreline radius, measured
    tube: float            # rim half-thickness, measured
    extra: tuple = ()      # other packs/parts that form the interior
    hinge: tuple = (0, 0, 0)  # closed driver's door origin (GtDoorSwing / DriveModel)


GT = Car('gt', 'Car/Vltava.bytes', ('body', 'Driver'), (-.361, 1.085, -.090),
         (-.361, .799, .338), 23., .177, .015,
         extra=(('Cabin/Cockpit.bytes', ('fixed',)),), hinge=(-.87, 0, .881))
CROSSOVER = Car('crossover', 'Car/Crossover.bytes', ('driver', 'driver'), (-.37065, 1.1982, .24705),
                (-.37065, .833, .599), 34., .165, .016, hinge=(-.845, 0, .765))
CARS = (GT, CROSSOVER)

# GloveMotion at a straight wheel: Right = Grip(12), Left = Stroke(0)+2 = 14,
# reflected in the column, i.e. 180 - 14 degrees.
GRIP_DEG = {+1: 12., -1: 166.}


def rim_point(car, side, degrees):
    a = math.radians(degrees)
    col = rot((1, 0, 0), math.radians(car.column_deg))
    p = np.array(car.wheel) + col @ (car.rim * np.array([math.cos(a), math.sin(a), 0]))
    # Rim tangent pointing up the rim, and the wheel's forward normal.
    t = col @ np.array([-math.sin(a), math.cos(a), 0]) * (1 if side > 0 else -1)
    n = col @ np.array([0, 0, 1.])
    return p, unit(t), n


def reach_arm(car, side, origin, size, posture, degrees, outward=.7, setback=-.25, arm_scale=1.):
    """Solve a closed fist and its elbow at a point on the measured rim."""
    sh = posture @ np.array([side * .19, .444, 0])
    p, tangent, normal = rim_point(car, side, degrees)
    pl = (p - origin) / size
    inward = unit(np.array(car.wheel) - p)
    hand = unit(normal * .55 + inward * .45 - .15 * np.array([0, 1., 0]))
    hand = unit(hand - hand.dot(tangent) * tangent)
    Rf = basis(np.cross(-hand, tangent), -hand, tangent)
    grip = GRIP * np.array([side, 1, 1])
    wrist = pl - Rf @ grip
    upper, fore = arm_scale * UPPER, arm_scale * FORE
    d_vec = wrist - sh
    d_raw = float(np.linalg.norm(d_vec))
    d = min(max(d_raw, .1), upper + fore - .002)
    dirv = d_vec / d_raw
    along = (upper ** 2 - fore ** 2 + d * d) / (2 * d)
    lift = math.sqrt(max(0., upper ** 2 - along ** 2))
    pole = posture @ unit(np.array([side * outward, -1, setback]))
    sidev = unit(pole - pole.dot(dirv) * dirv)
    elbow = sh + along * dirv + lift * sidev
    u = unit(elbow - sh)
    f = unit(sh + d * dirv - elbow)
    bend = unit(f - f.dot(u) * u)
    Ru = basis(np.cross(-u, bend), -u, bend)
    Rfore = Ru @ rot((1, 0, 0), -math.acos(np.clip(u.dot(f), -1, 1)))   # Stride.Reach
    wrist_drawn = elbow + Rfore @ np.array([0, -fore, 0])
    thumb = (wrist_drawn + Rf @ np.array([0, -.086, 0]), Rf @ ypr(roll=-side * .89))
    reach = dict(shoulder_to_wrist=d_raw * size, limit=(upper + fore) * size,
                 grip_error=float(np.linalg.norm(wrist_drawn + Rf @ grip - pl)) * size,
                 elbow_bend_deg=math.degrees(math.acos(np.clip(u.dot(f), -1, 1))))
    return [(sh, Ru), (elbow, Rfore), (wrist_drawn, Rf)], thumb, reach


def residents():
    return pack.read(pack.RES / 'Crowd/Residents.bytes')


def eye_offset(near):
    uv = near['UV']
    a, b = np.floor(uv[:, 0]).astype(int), np.floor(uv[:, 1]).astype(int)
    sel = (a == 2) | (b == 2)
    return near['P'][sel].mean(0) - HEAD_BIND


def interior(car, glass=False):
    """Interior triangles of the car body frame without any driver, wheels or
    shadow. The closed driver's door is moved onto its hinge. Glass only when
    asked (for the window-line check)."""
    tris = []
    for b in pack.read(pack.RES / car.pack):
        i = b['info']
        if i['part'] == 'doorL' and (i.get('mode') == 'solid' or glass and i.get('mode') == 'glass'):
            tris.append(b['P'][b['I']] + np.array(car.hinge))
            continue
        if glass and i['part'] == 'body' and i.get('mode') == 'glass':
            tris.append(b['P'][b['I']])
            continue
        if (i['part'], i['name']) == car.driver or i.get('mode') != 'solid':
            continue
        if i['part'] not in ('body', 'cabin'):
            continue
        tris.append(b['P'][b['I']])
    for path, parts in car.extra:
        for b in pack.read(pack.RES / path):
            i = b['info']
            if i['part'] in parts and i.get('mode') == 'solid':
                tris.append(b['P'][b['I']])
    return np.concatenate(tris)


def ray_hits(tris, origin, direction):
    """Distances along a ray to every triangle it crosses (Moller-Trumbore)."""
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    p = np.cross(direction, e2)
    det = np.einsum('ij,ij->i', e1, p)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = origin - v0
    u = np.einsum('ij,ij->i', s, p) * inv
    q = np.cross(s, e1)
    v = (q @ direction) * inv
    t = np.einsum('ij,ij->i', e2, q) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
    return np.sort(t[hit])


@dataclass
class Pose:
    joints: list            # 20 (point, 3x3 rotation) in the figure's local frame (hip at 0)
    origin: np.ndarray      # hip joint in the car body frame
    size: float             # uniform figure scale (crowd Size)
    recline: float
    cushion: float
    floor: float
    eye: np.ndarray         # drawn eye midpoint, car body frame
    reach: dict

    @property
    def sink(self):
        """How far the seat surface lies above the pelvis mesh underside."""
        return self.cushion - (self.origin[1] - self.size * (.108 + .030))

    def world(self, p):
        return self.origin + self.size * np.asarray(p)


def solve(car, near, recline_deg=20., size=1.012, look_down_deg=6., tris=None):
    """One seated driving pose with the drawn eye on the seat camera.

    The seat cameras sit only 0.46-0.47 m above the cushion tops (measured by
    cushion_profile), while this figure's eye is about 0.8 m above its seat
    surface. Anchoring the eye keeps head, shoulders and hands where the
    first-person view and the windows expect them; the pelvis then sinks
    into the cushion by Pose.sink, hidden by the doors and the seat."""
    tris = interior(car) if tris is None else tris
    eo = eye_offset(near)
    E = np.array(car.eye)
    pitch = -math.radians(recline_deg)
    Rs = ypr(pitch=pitch)
    Rh = Rs @ ypr(pitch=-pitch + math.radians(look_down_deg))
    eye_local = Rs @ HEAD_BIND + Rh @ eo
    origin = E - size * eye_local
    cushion = cushion_at(tris, origin[0], origin[2], car.eye[1] - .30)
    probe = np.array([origin[0], origin[1] - .10, origin[2] + .40])
    fh = ray_hits(tris, probe, np.array([0, -1., 0]))
    floor_y = float(probe[1] - fh[0]) if len(fh) else origin[1] - .30
    J = [None] * 20
    hip = np.zeros(3)
    J[0] = (hip, Rs)
    J[4] = (hip, np.eye(3))
    head = Rs @ HEAD_BIND
    J[1] = J[2] = J[3] = (head, Rh)
    J[5] = (hip, Rs)
    reach = {}
    for side in (-1, 1):
        k = 0 if side < 0 else 1
        arm, thumb, reach[side] = reach_arm(car, side, origin, size, Rs, GRIP_DEG[side])
        i = 6 + 6 * k
        J[i:i+3] = arm
        J[18 + k] = thumb
        hj = np.array([side * .083, 0, 0])
        foot_y = (floor_y - origin[1]) / size + SOLE
        dy = hj[1] - foot_y
        span = 2 * LEG - .06   # near-straight: keeps the knees under the rim
        dz = math.sqrt(max(0., span * span - dy * dy))
        bend_leg = math.acos(min(1., span / (2 * LEG)))
        Rth = ypr(pitch=-math.atan2(dz, dy) - bend_leg, yaw=side * .06)
        knee = hj + Rth @ np.array([0, -LEG, 0])
        Rsh = Rth @ ypr(pitch=2 * bend_leg)
        ankle = knee + Rsh @ np.array([0, -LEG, 0])
        J[9 + 6 * k] = (hj, Rth)
        J[10 + 6 * k] = (knee, Rsh)
        J[11 + 6 * k] = (ankle, ypr(pitch=-.30, yaw=side * .10))
    eye = origin + size * eye_local
    return Pose(J, origin, size, recline_deg, cushion, floor_y, eye, reach)


def cushion_at(tris, x, z, below):
    """Highest interior surface under (x, z) that lies below a height."""
    h = ray_hits(tris, np.array([x, 2., z]), np.array([0, -1., 0]))
    ys = 2. - h
    ys = ys[ys < below]
    return float(ys[0]) if len(ys) else float('nan')



def skin(mesh, pose, arm_scale=1.):
    """Skin the wardrobe into the car body frame, allowing longer sleeves."""
    uv, col = mesh['UV'], mesh['C']
    a, b = np.floor(uv[:, 0]).astype(int), np.floor(uv[:, 1]).astype(int)
    w = col[:, 3] / 255.
    flip = w > .5
    a, b = np.where(flip, b, a), np.where(flip, a, b)
    w = np.where(flip, 1 - w, w)
    mats = np.zeros((20, 3, 4))
    normals = np.zeros((20, 3, 3))
    s = pose.size
    for j, (p, R) in enumerate(pose.joints):
        stretch = np.array([1., arm_scale, 1.]) if j in (6, 7, 12, 13) else np.ones(3)
        mats[j, :, :3] = s * R * stretch
        mats[j, :, 3] = pose.origin + s * p - mats[j, :, :3] @ BIND[j]
        normals[j] = R / stretch
    P1 = np.concatenate((mesh['P'], np.ones((len(uv), 1))), 1)
    pa = np.einsum('nij,nj->ni', mats[a], P1)
    pb = np.einsum('nij,nj->ni', mats[b], P1)
    P = (1 - w)[:, None] * pa + w[:, None] * pb
    na = np.einsum('nij,nj->ni', normals[a], mesh['N'])
    nb = np.einsum('nij,nj->ni', normals[b], mesh['N'])
    N = (1 - w)[:, None] * na + w[:, None] * nb
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    return P, N, a, b, w


def joint_groups(a, b, w):
    """Dominant joint per vertex."""
    return np.where(w > .5, b, a)
