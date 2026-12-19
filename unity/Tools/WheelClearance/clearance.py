"""Clearance between the Vltava GT tyres and its body, arches and liners.

Geometry comes from the shipped pack, Assets/PragueDrive/Resources/Car/Vltava.bytes,
read with Tools/PlayerCar/playercar.read_pack. Poses follow GtView.Place: the
wheel hub sits at (Side, WheelHeight, End) in the yaw-only root, turned by the
steer angle about +Y; the shell sits at BodyHeight, leaned by
Quaternion.Euler(pitch, 0, roll) about a pivot 0.508 m above the origin.

The tyre is the solid of revolution of the shipped wheel mesh (its largest
radius in 5 mm axial bins). The body is every opaque shell triangle near the
wheel, resampled at no more than 12 mm spacing. Clearance is the smallest distance
from a body sample to the tyre solid; a negative value is the depth of the
deepest body sample inside the tyre.
"""
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[1]
sys.path.insert(0, str(UNITY / 'Tools/PlayerCar'))
from playercar import GT_PACK, read_pack  # noqa: E402

ASSETS = UNITY / 'Assets/PragueDrive'
PIVOT = .508            # GtView.Pivot
BIN = .005              # axial profile bin, m
SPACING = .012          # body resampling, m
NAMES = ('FL', 'FR', 'RL', 'RR')


def constants():
    """Read the GT hub layout, tyre, lock and bump stop from the game source."""
    model = (ASSETS / 'Simulation/DriveModel.cs').read_text(encoding='utf8')
    ride = (ASSETS / 'Simulation/DriveRide.cs').read_text(encoding='utf8')
    axle, track, tyre = (float(v) for v in re.search(
        r'Axle = ([\d.]+)f, Track = ([\d.]+)f, TyreRadius = ([\d.]+)f', model).groups())
    lock = float(re.search(r'fullLock = ([\d.]+)f', model).group(1))
    stop = float(re.search(r'minHeight = contact\[i\] \+ tilt \* End\(i\) - lean \* Side\(i\) - ([\d.]+)f;', ride).group(1))
    pivot = float(re.search(r'Pivot = Vector3.up \* ([\d.]+)f', (ASSETS / 'Runtime/GtView.cs').read_text(encoding='utf8')).group(1))
    return dict(axle=axle, track=track, tyre=tyre, lock_deg=math.degrees(lock), stop=stop, pivot=pivot)


def side(i, c):
    return -c['track'] if i % 2 == 0 else c['track']


def end(i, c):
    return c['axle'] if i < 2 else -c['axle']


# ---------------------------------------------------------------------------
# Unity rotations (left-handed, degrees)

def rot_x(deg):
    a = math.radians(deg); s, c = math.sin(a), math.cos(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(deg):
    a = math.radians(deg); s, c = math.sin(a), math.cos(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(deg):
    a = math.radians(deg); s, c = math.sin(a), math.cos(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def lean(pitch, roll):
    """Quaternion.Euler(pitch, 0, roll): Z first, then X."""
    return rot_x(pitch) @ rot_z(roll)


# ---------------------------------------------------------------------------
# Geometry

def load(pack=GT_PACK):
    batches = read_pack(pack)
    wheel = {n: np.concatenate([b['P'] for b in batches if b['part'] == 'wheel' + n]) for n in NAMES}
    tris = [b['P'][b['I']] for b in batches
            if b['part'] in ('body', 'brakes', 'reverse', 'signalL', 'signalR')
            and b['name'] != 'Driver' and b['mode'] != 'glass']
    return wheel, np.concatenate(tris)


def profile(points):
    """Largest radius per axial bin: the tyre as a solid of revolution.
    Returns sorted (axial, radius) pairs; axial is +X in the wheel frame."""
    a, r = points[:, 0], np.hypot(points[:, 1], points[:, 2])
    k = np.floor(a / BIN).astype(int)
    out = []
    for b in range(k.min(), k.max() + 1):
        m = k == b
        if m.any():
            out.append(((b + .5) * BIN, r[m].max()))
    return np.array(out)


def resample(tris, centre, half=(.42, .55, .62)):
    """Points on every triangle that touches a box around a hub (body frame)."""
    lo, hi = np.array(centre) - half, np.array(centre) + half
    keep = ((tris.max(1) >= lo) & (tris.min(1) <= hi)).all(1)
    pts, owner = [], []
    for k, t in zip(np.flatnonzero(keep), tris[keep]):
        e = max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[1]), np.linalg.norm(t[0] - t[2]))
        n = max(1, int(math.ceil(e / SPACING)))
        u, v = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        m = (u + v) <= n
        u, v = u[m] / n, v[m] / n
        pts.append(t[0] + np.outer(u, t[1] - t[0]) + np.outer(v, t[2] - t[0]))
        owner.append(np.full(len(u), k))
    pts, owner = np.concatenate(pts), np.concatenate(owner)
    m = ((pts >= lo) & (pts <= hi)).all(1)
    return pts[m], owner[m]


def solid_distance(prof, a, r):
    """Signed distance from points (axial a, radial r) to the revolved profile.
    Positive outside, negative inside (depth to the nearest surface)."""
    pa, pr = prof[:, 0], prof[:, 1]
    # Distance to the polyline outline: tread (pa, pr), plus the two flat faces.
    outline_a = np.concatenate([[pa[0]], pa, [pa[-1]]])
    outline_r = np.concatenate([[0.], pr, [0.]])
    best = np.full(a.shape, np.inf)
    for j in range(len(outline_a) - 1):
        a0, r0, a1, r1 = outline_a[j], outline_r[j], outline_a[j + 1], outline_r[j + 1]
        da, dr = a1 - a0, r1 - r0
        L = da * da + dr * dr
        t = np.clip(((a - a0) * da + (r - r0) * dr) / L, 0, 1) if L > 0 else np.zeros_like(a)
        best = np.minimum(best, np.hypot(a - (a0 + t * da), r - (r0 + t * dr)))
    lo, hi = pa[0] - BIN / 2, pa[-1] + BIN / 2
    inside = (a >= lo) & (a <= hi) & (r <= np.interp(a, pa, pr))
    return np.where(inside, -best, best)


def closest_sample(prof, axial, radius):
    # The tyre's enclosing cylinder supplies a lower bound on outside
    # distance. Keep every point inside it, and any outside point that can
    # beat the exact distance to the closest point on that cylinder.
    side = np.maximum.reduce((prof[0, 0] - BIN/2 - axial,
                              axial - prof[-1, 0] - BIN/2, np.zeros_like(axial)))
    lower = np.hypot(side, np.maximum(radius - prof[:, 1].max(), 0))
    seed = int(np.argmin(lower))
    limit = solid_distance(prof, axial[seed:seed+1], radius[seed:seed+1])[0]
    candidates = np.flatnonzero(lower <= max(0, limit) + 1e-12)
    gaps = solid_distance(prof, axial[candidates], radius[candidates])
    best = int(np.argmin(gaps))
    return float(gaps[best]), int(candidates[best])


class Gt:
    def __init__(self, pack=GT_PACK, *, baseline=False):
        self.c = constants()
        self.baseline = baseline
        wheel, tris = load(pack)
        self.prof = {n: profile(wheel[n]) for n in NAMES}
        self.body, self.rest = {}, {}
        for i, n in enumerate(NAMES):
            hub = np.array([side(i, self.c), self.c['tyre'], end(i, self.c)])
            pts, owner = resample(tris, hub)
            local = pts - hub
            d = solid_distance(self.prof[n], local[:, 0], np.hypot(local[:, 1], local[:, 2]))
            # Report existing penetrations separately for the historical
            # baseline. Always retain these triangles in the production fit.
            cut = np.unique(owner[d < 0])
            self.rest[n] = pts[d < 0]
            self.rest_tris = getattr(self, 'rest_tris', {})
            self.rest_tris[n] = tris[cut]
            reachable = np.linalg.norm(local, axis=1) < self.c['tyre'] + .32
            if baseline:
                reachable &= ~np.isin(owner, cut)
            self.body[n] = pts[reachable]

    def rest_overlap(self, i):
        """Shell samples inside wheel i's tyre at rest: count, depth (m), box."""
        n = NAMES[i]
        hub = np.array([side(i, self.c), self.c['tyre'], end(i, self.c)])
        pts = self.rest[n]
        if not len(pts):
            return 0, 0.0, None
        local = pts - hub
        d = solid_distance(self.prof[n], local[:, 0], np.hypot(local[:, 1], local[:, 2]))
        return len(pts), float(-d.min()), (pts.min(0), pts.max(0))

    def hub_in_body(self, i, wheel_height, body_height, pitch, roll):
        R = lean(pitch, roll)
        hub = np.array([side(i, self.c), wheel_height, end(i, self.c)])
        off = np.array([0, body_height + self.c['pivot'], 0])
        return R.T @ (hub - off) + np.array([0, self.c['pivot'], 0]), R

    def clearance(self, i, steer=0.0, rise=0.0, pitch=0.0, roll=0.0, body_height=0.0, wheel_height=None, skip=None):
        """Smallest gap (m) between wheel i and the body, and where it is.
        rise lifts the hub towards the arch (compression; negative = droop)
        when wheel_height is not given."""
        n = NAMES[i]
        if wheel_height is None:
            wheel_height = self.c['tyre'] + rise + body_height
        hub, R = self.hub_in_body(i, wheel_height, body_height, pitch, roll)
        W = R.T @ rot_y(steer)              # wheel axes in the body frame
        body = self.body[n]
        if skip:
            body = body[~np.isin(zones(body, baseline=self.baseline), skip)]
        local = (body - hub) @ W            # body samples in the wheel frame
        gap, k = closest_sample(self.prof[n], local[:, 0], np.hypot(local[:, 1], local[:, 2]))
        return gap, str(zones(body[k:k + 1], baseline=self.baseline)[0]), body[k]


# ---------------------------------------------------------------------------
# Tyre surface and the underbody box

def zones(pts, *, baseline=False):
    """Label sampled regions in the old and fitted shell for the reports."""
    x, y, z = np.abs(pts[:, 0]), pts[:, 1], pts[:, 2]
    if baseline:
        tray, liner = .6125, .583
    else:
        tray, liner = .4805, np.where(z > .87, .480, .583)
    out = np.full(len(pts), 'body', dtype=object)
    out[(x <= tray) & (y >= .149) & (y <= .247)] = 'undertray'
    out[(x >= liner-.026) & (x <= liner) & (y > .247)] = 'inner liner'
    out[(out == 'body') & (x > liner) & (x < .87) & (y > .55)] = 'arch'
    out[(out == 'body') & (x >= .87)] = 'outer lip'
    return out


def tyre_points(prof, steps=96):
    """Points on the revolved tyre outline in the wheel frame."""
    ang = np.linspace(0, 2 * math.pi, steps, endpoint=False)
    a = np.repeat(prof[:, 0], steps)
    r = np.repeat(prof[:, 1], steps)
    t = np.tile(ang, len(prof))
    return np.stack([a, r * np.cos(t), r * np.sin(t)], 1)


def inner_reach(gt, i, steer, rise, band):
    """Smallest |x| (body frame) the tyre reaches within a height band and a
    z range, with the hub raised by rise. band = (y_lo, y_hi, z_lo, z_hi)."""
    n = NAMES[i]
    pts = tyre_points(gt.prof[n]) @ rot_y(steer).T + np.array([side(i, gt.c), gt.c['tyre'] + rise, end(i, gt.c)])
    m = (pts[:, 1] >= band[0]) & (pts[:, 1] <= band[1]) & (pts[:, 2] >= band[2]) & (pts[:, 2] <= band[3])
    return float(np.abs(pts[m, 0]).min()) if m.any() else math.inf
