"""Measure the MotorPool shapes against the Vltava GT and adapt one of them for the player.

Everything is read from the checked-in generators and packs:
- the five street cars are rebuilt in memory with Tools/MotorPool/bake.py
  (which loads Tools/Fleet/coach.py and parking.SHAPES);
- the GT comes from Assets/PragueDrive/Resources/Car/Vltava.bytes and the
  constants in Simulation/DriveModel.cs and Cabin/GtCabin.cs.

Units are metres in the Unity car frame: +X right, +Y up, +Z forward, the
origin on the road midway between the axles.
"""
from collections import defaultdict
import gzip
import json
import math
from pathlib import Path
import re
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[1]
ASSETS = UNITY / 'Assets/PragueDrive'
sys.path.insert(0, str(UNITY / 'Tools/MotorPool'))
import bake  # noqa: E402  (also puts Tools/Fleet and Tools/Smichov on the path)
from coach import Mesh, color  # noqa: E402

SHAPES, SCALE, RIG_TRACK = bake.SHAPES, bake.SCALE, bake.TRACK
NAMES = ('hatchback', 'saloon', 'estate', 'crossover', 'delivery van')
GT_PACK = ASSETS / 'Resources/Car/Vltava.bytes'


# ---------------------------------------------------------------------------
# GT reference, read from the game source rather than restated by hand

def _floats(text, pattern):
    m = re.search(pattern, text)
    if not m:
        raise ValueError('Pattern not found: ' + pattern)
    return [float(v.rstrip('f')) for v in m.groups()]


def gt_constants():
    drive = (ASSETS / 'Simulation/DriveModel.cs').read_text(encoding='utf8')
    cabin = (ASSETS / 'Cabin/GtCabin.cs').read_text(encoding='utf8')
    axle, track, radius = _floats(drive, r'Axle = ([\d.]+f), Track = ([\d.]+f), TyreRadius = ([\d.]+f)')
    half_width, half_length = _floats(drive, r'HalfWidth = ([\d.]+f), HalfLength = ([\d.]+f)')
    lock, = _floats(drive, r'fullLock = ([\d.]+f) /')
    eye = _floats(cabin, r'Eye = new Vector3\((-?[\d.]+f), (-?[\d.]+f), (-?[\d.]+f)\)')
    return dict(axle=axle, track=track, radius=radius, half_width=half_width,
                half_length=half_length, lock_rad=lock, eye=eye)


def read_pack(path):
    """PD01 pack as a list of dicts with part, name, mode, P (n,3) and I (m,3)."""
    data = gzip.decompress(Path(path).read_bytes())
    if data[:4] != b'PD01':
        raise ValueError('Expected a PD01 pack')
    size = struct.unpack_from('<I', data, 4)[0]
    manifest = json.loads(data[8:8 + size])
    offset, out = 8 + size, []
    for b in manifest['batches']:
        nv, ni = b['nv'], b['ni']
        P = np.frombuffer(data, '<f4', 3 * nv, offset).reshape(-1, 3).astype(float)
        N = np.frombuffer(data, '<f4', 3 * nv, offset + 12 * nv).reshape(-1, 3).astype(float)
        offset += 24 * nv + (8 * nv if b['hasUV'] else 0) + (4 * nv if b['hasColor'] else 0)
        I = np.frombuffer(data, '<u4', ni, offset).reshape(-1, 3).astype(np.int64)
        offset += 4 * ni
        out.append(dict(part=b['part'], name=b['name'], mode=b['mode'], P=P, N=N, I=I))
    if offset != len(data):
        raise ValueError('Trailing pack data')
    return out


def gt_model():
    """Opaque GT body triangles in the car frame, plus the measured reference."""
    c = gt_constants()
    opaque, glass = [], []
    for b in read_pack(GT_PACK):
        if b['part'] == 'shadow' or b['name'] == 'Driver' or b['part'].startswith(('wheel', 'caliper')):
            continue
        (glass if b['mode'] == 'glass' else opaque).append(b['P'][b['I']])
    body = np.concatenate(opaque)
    pts = body.reshape(-1, 3)
    return dict(name='Vltava GT', half_width=float(np.abs(pts[:, 0]).max()),
                half_length=float(np.abs(pts[:, 2]).max()), roof=float(pts[:, 1].max()),
                half_wheelbase=c['axle'], half_track=c['track'], tyre=c['radius'],
                eye=list(c['eye']), lock_deg=math.degrees(c['lock_rad']),
                contact=(c['half_width'], c['half_length']), triangles=body)


# ---------------------------------------------------------------------------
# Street cars, rebuilt with their parts kept apart

class Player(bake.Motor):
    """A MotorPool shape with the driver, cabin fittings and glass kept separate."""

    def __init__(self, index, cells, paintable=True, drivable=False):
        super().__init__(index, cells)
        self.drivable = drivable
        if drivable and self.suv:
            # Leave 11 mm more at the lip for steering while braking on
            # the downhill return. The unadapted survey keeps stock arches.
            self.arch += .012
        self.extra = defaultdict(lambda: defaultdict(Mesh))
        if paintable:
            # White coachwork keeps the baked panel shading and takes the
            # paint colour from the material, as the GT's body does.
            self.paint = self.roof = color('ffffff')

    # Colour ramp of the single-sided inner greenhouse in Coach.cabin. It faces
    # into the car so that street views through one window meet the far
    # wall, which also blinds a driver sitting inside.
    INNER = np.array([color(h) for h in ('252f36', '38434a', '47555e', '536270', '314151', '18222b')])

    def grid(self, points, hint, rgb=255, key='Paint', cell=None, uv=None):
        # Coach.shell spans both axles with a single underside quad. Cut
        # back the tray over each tyre, retaining the full span at the sills.
        if self.drivable and key == 'Trim' and np.shape(points) == (2, 2, 3):
            end, width = self.l - .11, self.w - .15
            tray = [[[-width, self.low, z], [width, self.low, z]] for z in (-end, end)]
            if np.allclose(points, tray):
                axle, gap = self.m.axle, self.arch + .025
                front, rear = self.m.track - .35, self.m.track - .148
                sections = ((-end, width), (-axle-gap-.04, width), (-axle-gap, rear),
                            (-axle+gap, rear), (-axle+gap+.04, width), (axle-gap-.04, width),
                            (axle-gap, front), (axle+gap, front), (axle+gap+.04, width), (end, width))
                points = [[[-x, self.low, z], [x, self.low, z]] for z, x in sections]
        # Coach.cabin submits one grid per pane. Classify the whole side
        # pane by its centre so the leaning B-pillar cannot cut triangles
        # off the upper rear corner. Windscreen and rear glass have hint.x=0.
        if key == 'Glass' and abs(hint[0]) == 1:
            p = np.asarray(points)
            if p[..., 2].mean() > -.16:
                tag = 'windowL' if hint[0] < 0 else 'windowR'
                self._into(tag, super().grid, points, hint, rgb, key, cell, uv)
                return
        if np.shape(rgb) == (6, 1, 3) and np.allclose(np.asarray(rgb)[:, 0], self.INNER):
            target = self.extra['innerShell']
            saved, self.group = self.group, target
            try:
                super().grid(points, hint, rgb, key, cell, uv)
            finally:
                self.group = saved
            return
        super().grid(points, hint, rgb, key, cell, uv)

    def _into(self, tag, fn, *args):
        saved = self.group
        self.group = self.extra[tag]
        try:
            fn(*args)
        finally:
            self.group = saved

    def interior(self, lid):
        self._into('cabin', super().interior, lid)
        self._into('cabin', self.fascia_panel)

    def fascia_panel(self):
        # An original instrument binnacle and fascia board in front of the
        # driver. Two dials and a centre column, all in trim colours.
        h, f = self.belt, self.front
        x = -self.m.track * .52
        self.bar((-.62, h - .02, f - .27), (.62, h - .02, f - .27), (0, .06, 0), (0, 0, .07),
                 color('1c2228'), 'Trim')
        self.bar((x - .17, h + .055, f - .33), (x + .17, h + .055, f - .33), (0, .05, -.01), (0, 0, .035),
                 color('161b20'), 'Trim')
        ring = np.linspace(0, math.tau, 17)
        for dx in (-.075, .075):
            c = np.array([x + dx, h + .06, f - .367])
            disc = [c + np.stack((np.cos(ring) * r, np.sin(ring) * r, np.zeros_like(ring)), -1)
                    for r in (.052, .001)]
            self.grid(disc, [0, 0, -1], color('d9d6c8'), 'Trim')
        self.bar((-.09, h - .09, f - .42), (.09, h - .09, f - .42), (0, .09, 0), (0, 0, .05),
                 color('20262c'), 'Trim')

    def person(self, driving=True):
        if driving:
            self._into('driver', super().person, True)

    def parts(self):
        """Yield PD01 batch dicts for one adapted player car."""
        self.shell()
        self.person()
        self.running_lights()
        yield from split_paint(self.batch('Paint', self.group['Paint'], 'Paint'))
        yield self.batch('Inserts', self.group['Inserts'], 'Inserts')
        yield self.batch('Glass', self.group['Glass'], 'Glass')
        for tag in ('windowL', 'windowR'):
            b = self.batch(tag, self.extra[tag]['Glass'], 'Glass')
            b['part'] = tag
            yield b
        for tag in ('cabin', 'driver', 'innerShell'):
            g = self.extra[tag]
            b = self.batch(tag, g['Inserts'], 'Inserts')
            b['part'] = tag
            yield b
        for key in bake.LIGHTS:
            yield self.batch(key, self.group[key], 'Trim')
        for i, key in enumerate(bake.WHEELS):
            x, z = self.hub(i)
            self.bay.hubs = {(x / self.scale, z / self.scale): self.m.wheel}
            self.origin = np.array([-x, -self.m.wheel * self.scale, -z]) / self.scale
            self.group = defaultdict(Mesh)
            self.wheels()
            b = self.batch(key, self.group['Inserts'], 'Inserts')
            b['part'] = key
            yield b

    def hub(self, i):
        """Hub centre (x, z) used by the body's arches, in scaled metres."""
        m = self.m
        return (m.track * self.scale * (-1 if i % 2 == 0 else 1),
                m.axle * self.scale * (1 if i < 2 else -1))

    def eye(self):
        """Eye midpoint of the seated driver figure drawn by Motor.person."""
        x = -self.m.track * .52
        y = self.belt + .50 * (self.m.roof - self.belt) - .012 + .013
        z = .146 + .124
        return [v * self.scale for v in (x, y, z)]


def subset(batch, mask, name, part=None):
    tri = batch['indices']
    used, remap = np.unique(tri[mask], return_inverse=True)
    out = dict(batch)
    out.update(name=name, part=part or batch['part'], positions=batch['positions'][used],
               normals=batch['normals'][used], colors=batch['colors'][used],
               uvs=None if batch['uvs'] is None else batch['uvs'][used],
               indices=remap.reshape(-1, 3).astype(np.int32))
    return out


def split_paint(batch):
    """Keep neutral (white x shading) panels for the paint tint. Chrome, rubber
    and lamp housings drawn with the Paint material go to 'Fittings'."""
    c = batch['colors'][:, :3].astype(int)
    neutral = (np.abs(c[:, 0] - c[:, 1]) + np.abs(c[:, 1] - c[:, 2])) < 3
    paint = neutral[batch['indices']].all(axis=1)
    yield subset(batch, paint, 'Paint')
    yield subset(batch, ~paint, 'Fittings')


_CELLS = None


def cells():
    global _CELLS
    if _CELLS is None:
        _CELLS = bake.details()[0]
    return _CELLS


def build(index, paintable=True, drivable=False):
    car = Player(index, cells(), paintable, drivable)
    batches = list(car.parts())
    for b in batches:
        if b['part'] == f'm{index}':
            b['part'] = b['name'] if b['name'] in bake.LIGHTS else 'body'
    return car, batches


# ---------------------------------------------------------------------------
# Measurements

def triangles(batches, skip=('driver', 'innerShell'), skip_modes=('glass',)):
    out = []
    for b in batches:
        if b['part'] in skip or b['mode'] in skip_modes or b['part'].startswith('wheel'):
            continue
        out.append(b['positions'][b['indices']].astype(float))
    return np.concatenate(out)


def ray_distances(origin, direction, tris):
    """Ray distance per triangle, with infinity for a miss (Möller–Trumbore)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = b - a, c - a
    h = np.cross(direction, e2)
    det = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = origin - a
    u = np.einsum('ij,ij->i', s, h) * inv
    q = np.cross(s, e1)
    v = (q @ direction) * inv
    t = np.einsum('ij,ij->i', e2, q) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4)
    return np.where(hit, t, math.inf)


def first_hit(origin, direction, tris):
    """Distance along a ray to the nearest triangle, or infinity."""
    return float(ray_distances(origin, direction, tris).min(initial=math.inf))


def road_visible_from(eye, tris, step=.05):
    """Nearest road distance ahead of the eye that the driver can see over the
    bonnet and fascia, looking straight ahead. Returns (depression deg, metres
    from the eye along +Z)."""
    eye = np.asarray(eye, float)
    best = None
    # Scan down from just below the horizon. The edge is the last clear ray
    # before the first that meets the body: the cabin has no floor, so a
    # scan up from steep angles could see the road through the footwell.
    for k in range(1, 1200):
        a = math.radians(k * step)
        d = np.array([0., -math.sin(a), math.cos(a)])
        if first_hit(eye, d, tris) < eye[1] / math.sin(a):
            break
        best = a
    if best is None:
        return None, math.inf
    return math.degrees(best), eye[1] / math.tan(best)


def wheel_sweep(half_track, tyre, half_tread, lock_deg):
    """Outer reach (|x|) and fore-aft reach of a steered front wheel at lock."""
    a = math.radians(lock_deg)
    return (half_track + half_tread * math.cos(a) + tyre * math.sin(a),
            half_tread * math.sin(a) + tyre * math.cos(a))


def max_lock(hub_x, liner_x, tyre, half_tread):
    """Largest steer angle (deg) before the inner tyre edge crosses the arch liner."""
    for k in range(0, 900):
        a = math.radians(k * .05)
        if hub_x - (half_tread * math.cos(a) + tyre * math.sin(a)) < liner_x:
            return (k - 1) * .05
    return 45.


def turn_radius(half_wheelbase, lock_deg):
    """Bicycle-model radius at the rear axle centre for a given lock."""
    return 2 * half_wheelbase / math.tan(math.radians(lock_deg))


def measure_motor(index, gt):
    car, batches = build(index)
    tris = triangles(batches)
    pts = np.concatenate([b['positions'] for b in batches if not b['part'].startswith('wheel')])
    wheel = next(b['positions'] for b in batches if b['part'] == 'wheelFL')
    half_tread = float(np.abs(wheel[:, 0]).max())
    hub_x, hub_z = car.hub(1)
    tyre = SHAPES[index].wheel * SCALE[index]
    eye = car.eye()
    _, see = road_visible_from(eye, tris)
    # Arch: the inner liner and the outer flank at the front axle line.
    paint = next(b for b in batches if b['name'] == 'Paint')['positions']
    near = paint[np.abs(paint[:, 2] - hub_z) < .03]
    reach, fore = wheel_sweep(hub_x, tyre, half_tread, gt['lock_deg'])
    return dict(index=index, name=NAMES[index], half_width=float(np.abs(pts[:, 0]).max()),
                half_length=float(np.abs(pts[:, 2]).max()), roof=float(pts[:, 1].max()),
                half_wheelbase=hub_z, half_track=hub_x, rig_half_track=RIG_TRACK, tyre=tyre,
                half_tread=half_tread, eye=eye, road_seen_ahead_of_eye=see,
                road_seen_ahead_of_bumper=see + eye[2] - float(pts[:, 2].max()),
                flank_at_front_axle=float(np.abs(near[:, 0]).max()),
                lock_reach_x=reach, lock_reach_z=hub_z + fore,
                liner_x=(SHAPES[index].track - .148) * SCALE[index],
                lock_before_liner=max_lock(hub_x, (SHAPES[index].track - .148) * SCALE[index], tyre, half_tread),
                turn_radius_at_gt_lock=turn_radius(hub_z, gt['lock_deg']),
                triangles=int(sum(len(b['indices']) for b in batches)))


def measure_all():
    gt = gt_model()
    see_angle, see = road_visible_from(gt['eye'], gt['triangles'])
    wheel = [b for b in read_pack(GT_PACK) if b['part'] == 'wheelFR']
    half_tread = max(float(np.abs(b['P'][:, 0]).max()) for b in wheel)
    reach, fore = wheel_sweep(gt['half_track'], gt['tyre'], half_tread, gt['lock_deg'])
    ref = {k: v for k, v in gt.items() if k != 'triangles'}
    ref.update(road_seen_ahead_of_eye=see, road_seen_ahead_of_bumper=see + gt['eye'][2] - gt['half_length'],
               half_tread=half_tread, lock_reach_x=reach,
               turn_radius_at_gt_lock=turn_radius(gt['half_wheelbase'], gt['lock_deg']), lock_reach_z=gt['half_wheelbase'] + fore)
    return ref, [measure_motor(i, gt) for i in range(len(SHAPES))]


def rank(gt, cars):
    """Order the candidates, best first.

    1. The body must fit the GT's contact box, so DriveContacts keeps its
       dimensions and no new obstacle size is needed.
    2. The panels must be plain so the body can take a material paint colour.
       The van carries lettered side panels (Coach.cabin, 'sign' cells).
    3. Among the rest, prefer the largest change in driving position from the
       GT (eye height plus roof height), so the second car feels different.
    Wheelbase and track differences are reported, not ranked: every candidate's
    track differs from the GT's, so DriveModel needs per-car axle, track and
    tyre values in any case.
    """
    hw, hl = gt['contact']
    rows = []
    for c in cars:
        reasons = []
        if c['half_width'] > hw:
            reasons.append(f"wider than GT contact ({c['half_width']:.3f} > {hw})")
        if c['half_length'] > hl:
            reasons.append(f"longer than GT contact ({c['half_length']:.3f} > {hl})")
        if SHAPES[c['index']].style == 'delivery':
            reasons.append('lettered side panels, not plain paint')
        distinct = abs(c['eye'][1] - gt['eye'][1]) + abs(c['roof'] - gt['roof'])
        rows.append(dict(name=c['name'], index=c['index'], fits=not reasons,
                         wheelbase_diff=c['half_wheelbase'] / gt['half_wheelbase'] - 1,
                         distinct=distinct, reasons=reasons))
    rows.sort(key=lambda r: (not r['fits'], -r['distinct']))
    return rows


def liner_for_lock(car, half_tread, lock_deg, margin=.01):
    """Arch liner x that clears the inner tyre edge at a steer angle."""
    i = car.index
    hub_x = car.hub(1)[0]
    tyre = SHAPES[i].wheel * SCALE[i]
    return hub_x - (half_tread * math.cos(math.radians(lock_deg)) +
                    tyre * math.sin(math.radians(lock_deg))) - margin


def widen_front_liners(car, batches, lock_deg):
    """Move the front arch liners inboard so the GT's full lock clears them.
    The liner vertices are the only ones drawn at |x| = (track - 0.148) * scale."""
    i = car.index
    old = (SHAPES[i].track - .148) * SCALE[i]
    half_tread = max(float(np.abs(b['positions'][:, 0]).max())
                     for b in batches if b['part'] in ('wheelFL', 'wheelFR'))
    new = liner_for_lock(car, half_tread, lock_deg)
    moved = 0
    for b in batches:
        if b['name'] != 'Inserts':
            continue
        p = b['positions']
        hit = (np.abs(np.abs(p[:, 0]) - old) < 2e-4) & (p[:, 2] > 0)
        p[hit, 0] = np.sign(p[hit, 0]) * new
        moved += int(hit.sum())
    if not moved:
        raise ValueError('No front liner vertices found')
    return old, new, moved
