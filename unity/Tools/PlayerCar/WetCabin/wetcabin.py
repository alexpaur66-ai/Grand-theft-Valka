"""Fit wipers and a seat-view windscreen layer to the crossover's own glass.

Everything is measured from the checked-in resource
crossover body bake (body/Glass) and from the crossover constants in
Cabin/CrossoverCabin.cs and Cabin/GtCabin.cs. The writer updates the local
fit and the production linkage table. Units are metres in the car frame: +X right, +Y up,
+Z forward, origin on the road between the axles.

    python3 -B unity/Tools/PlayerCar/WetCabin/wetcabin.py            # rewrite layout.json
    python3 -B unity/Tools/PlayerCar/WetCabin/wetcabin.py --check    # layout.json is current
    python3 -B unity/Tools/PlayerCar/WetCabin/wetcabin.py --pack /tmp/wet/CrossoverWet.bytes
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import playercar as pc  # noqa: E402

PACK = pc.ASSETS / 'Resources/Car/Crossover.bytes'
LAYOUT = HERE / 'layout.json'
SAMPLES = 101          # sweep samples, as in Checks/Cabin for the GT
TIP_MARGIN = .035      # blade tip to the glass edge (pillar trim, header)
BLADE_GAP = .03        # closest approach of the two linkages, in the pane
PIVOT_S = .045         # pivots on the lower black band, as the GT's sockets
CELL = .01             # coverage raster
MAX_LIMIT = 110        # assumption: no wider than the GT's 105° plus one step


# ---------------------------------------------------------------------------
# Contracts read from the game

def crossover_view():
    """Eye, look-down and wheel mount from the crossover cabin sources."""
    cabin = (pc.ASSETS / 'Cabin/CrossoverCabin.cs').read_text(encoding='utf8')
    gt = (pc.ASSETS / 'Cabin/GtCabin.cs').read_text(encoding='utf8')
    readings = (pc.ASSETS / 'Cabin/CabinReadings.cs').read_text(encoding='utf8')
    look = (pc.ASSETS / 'Cabin/CabinLook.cs').read_text(encoding='utf8')
    model = (pc.ASSETS / 'Simulation/DriveModel.cs').read_text(encoding='utf8')
    eye = pc._floats(cabin, r'Eye = new Vector3\((-?[.\d]+)f, (-?[.\d]+)f, (-?[.\d]+)f\)')
    wheel = pc._floats(cabin, r'Mount\("cabinWheel", new Vector3\((-?[.\d]+)f, (-?[.\d]+)f, (-?[.\d]+)f\)')
    column, = pc._floats(cabin, r'Column = Quaternion\.Euler\((\d+), 0, 0\)')
    down, = pc._floats(gt, r'IsCrossover \? (\d+)f : \d+f\) \+ look\.Pitch')
    ratio, = pc._floats(readings, r'Wheel = -([\d.]+)f \* car\.SteerAngle')
    lock, = pc._floats(model, r'fullLock = ([\d.]+)f /')
    fov, = pc._floats(look, r'FieldOfView = ([\d.]+)f')
    pitch = pc._floats(look, r'Pitch - \(mouseY - y\) \* scale, (-?[\d.]+)f, (-?[\d.]+)f\)')
    yaw, = pc._floats(look, r'Math\.Min\((\d+), 90 -')
    return dict(eye=eye, wheel=wheel, column=column, down=down, fov=fov,
                rim=ratio * math.degrees(lock), pitch=pitch, yaw=yaw)


def windscreen(pack):
    """The forward pane of body/Glass as a rows x columns vertex grid.

    MotorPool draws it as one bowed grid. Rows run up the rake, columns
    across; every row uses the same fractions of its own half-width."""
    glass = next(b for b in pack if b['part'] == 'body' and b['name'] == 'Glass')
    tris = glass['P'][glass['I']]
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    front = (n[:, 2] > .3) & (tris.mean(1)[:, 2] > 0)
    pts = np.unique(tris[front].reshape(-1, 3).round(6), axis=0)
    rows = sorted(set(pts[:, 2].round(4)), reverse=True)
    grid = []
    for z in rows:
        row = pts[np.abs(pts[:, 2] - z) < 1e-3]
        grid.append(row[np.argsort(row[:, 0])])
    grid = np.array(grid)
    if grid.ndim != 3:
        raise ValueError('Windscreen rows have different column counts')
    return grid, tris[front]


class Pane:
    """Piecewise-bilinear windscreen surface with (x, s) pane coordinates.

    x is the car-frame X. s runs up the rake from the edge of the lowest row,
    measured along Up. The column fractions are shared by every row, so x is
    linear in the column parameter and only s needs iterating."""

    def __init__(self, grid):
        self.grid = grid
        edge = grid[:, -1]
        self.half = edge[:, 0]                                   # per row
        self.frac = grid[0, :, 0] / self.half[0]
        if np.abs(grid[:, :, 0] / self.half[:, None] - self.frac).max() > 2e-4:
            raise ValueError('Columns are not shared fractions')
        up = edge[-1] - edge[0]
        up[0] = 0
        self.up = up / np.linalg.norm(up)
        self.out = np.array([0, -self.up[2], self.up[1]])
        self.origin = np.array([0, edge[0, 1], edge[0, 2]])

    def at(self, u, v):
        """Point for column fraction u in [-1, 1] and row parameter v."""
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        rows = len(self.grid) - 1
        j = np.clip(np.floor(v).astype(int), 0, rows - 1)
        t = (v - j)[..., None]
        k = np.clip(np.searchsorted(self.frac, u) - 1, 0, len(self.frac) - 2)
        w = ((u - self.frac[k]) / (self.frac[k + 1] - self.frac[k]))[..., None]
        a = self.grid[j, k] * (1 - w) + self.grid[j, k + 1] * w
        b = self.grid[j + 1, k] * (1 - w) + self.grid[j + 1, k + 1] * w
        return a * (1 - t) + b * t

    def coords(self, p):
        p = np.asarray(p, float)
        return p[..., 0], (p - self.origin) @ self.up

    def width(self, v):
        rows = len(self.grid) - 1
        j = np.clip(np.floor(v).astype(int), 0, rows - 1)
        t = v - j
        return self.half[j] * (1 - t) + self.half[j + 1] * t

    def point(self, x, s):
        """Inverse of coords: the surface point with pane coordinates (x, s)."""
        x, s = np.broadcast_arrays(np.asarray(x, float), np.asarray(s, float))
        rows = len(self.grid) - 1
        top = self.coords(self.grid[-1, -1])[1]
        v = np.clip(s / top * rows, 0, rows)
        for _ in range(12):
            p = self.at(np.clip(x / self.width(v), -1, 1), v)
            _, s1 = self.coords(p)
            _, s2 = self.coords(self.at(np.clip(x / self.width(v + 1e-3), -1, 1), v + 1e-3))
            v = v + (s - s1) / np.maximum((s2 - s1) / 1e-3, 1e-6)
        u = x / self.width(v)
        return self.at(np.clip(u, -1, 1), v), u, v

    def edge_margin(self, x, s):
        """Distance inside the side and top edges, negative outside."""
        rows = len(self.grid) - 1
        top = self.coords(self.grid[-1, -1])[1]
        v = np.clip(np.asarray(s) / top * rows, 0, rows)
        return np.minimum(self.width(v) - np.abs(x), top - np.asarray(s))


# ---------------------------------------------------------------------------
# Linkage in pane coordinates. Same convention as Cabin/WiperDrive.cs:
# at sweep 0 the arm points to -X along the base, and turns up by Limit.

def blade_ends(pivot_x, sweep, limit, hinge, half):
    a = np.radians(limit) * np.asarray(sweep)[..., None]
    d = np.stack((-np.cos(a), np.sin(a)), -1)[..., 0, :]
    p = np.array([pivot_x, PIVOT_S])
    return p, p + d * (hinge - half), p + d * (hinge + half), d


def segment_gap(p0, p1, q0, q1):
    """Smallest distance between 2-D segments, vectorised over leading axes."""
    def point_seg(p, a, b):
        ab = b - a
        t = np.clip(((p - a) * ab).sum(-1) / (ab * ab).sum(-1), 0, 1)
        return np.linalg.norm(p - (a + ab * t[..., None]), axis=-1)
    def cross2(a, b):
        return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
    d1, d2 = p1 - p0, q1 - q0
    r = q0 - p0
    den = cross2(d1, d2)
    t = cross2(r, d2) / np.where(den == 0, 1, den)
    u = cross2(r, d1) / np.where(den == 0, 1, den)
    crossing = (den != 0) & (t >= 0) & (t <= 1) & (u >= 0) & (u <= 1)
    gap = np.minimum.reduce([point_seg(p0, q0, q1), point_seg(p1, q0, q1),
                             point_seg(q0, p0, p1), point_seg(q1, p0, p1)])
    return np.where(crossing, 0, gap)


def swept(cells, pivot_x, limit, hinge, half):
    rel = cells - [pivot_x, PIVOT_S]
    r = np.linalg.norm(rel, axis=1)
    ang = np.degrees(np.arctan2(rel[:, 1], -rel[:, 0]))
    return (r >= hinge - half) & (r <= hinge + half) & (ang >= 0) & (ang <= limit)


def fits(pane, pivot_x, limit, hinge, half):
    sweep = np.linspace(0, 1, SAMPLES)
    _, inner, tip, _ = blade_ends(pivot_x, sweep, limit, hinge, half)
    return (pane.edge_margin(*tip.T).min() >= TIP_MARGIN and
            pane.edge_margin(*inner.T).min() >= TIP_MARGIN and
            min(inner[:, 1].min(), tip[:, 1].min()) >= .5 * PIVOT_S)


def raster(pane):
    top = pane.coords(pane.grid[-1, -1])[1]
    xs = np.arange(-pane.half.max(), pane.half.max(), CELL) + CELL / 2
    ss = np.arange(0, top, CELL) + CELL / 2
    cells = np.stack(np.meshgrid(xs, ss), -1).reshape(-1, 2)
    return cells[pane.edge_margin(*cells.T) > 0]


def sightline(pane, tris, view):
    """Where the straight-ahead seat ray meets the windscreen."""
    eye = np.array(view['eye'])
    a = math.radians(view['down'])
    t = pc.first_hit(eye, np.array([0, -math.sin(a), math.cos(a)]), tris)
    return pane.coords(eye + t * np.array([0, -math.sin(a), math.cos(a)]))


def fit(pane, sight):
    """Deterministic grid search. The driver's linkage must clear the seat
    sightline with room either side; the passenger linkage then adds the most
    area without approaching the driver's blade."""
    cells = raster(pane)
    zone = cells[(np.abs(cells[:, 0] - sight[0]) <= .25) & (np.abs(cells[:, 1] - sight[1]) <= .12)]
    drivers = []
    for hinge in np.arange(.26, .401, .01):
        for half in np.arange(.18, .261, .01):
            for dx in np.arange(-.45, .051, .025):
                for limit in range(85, MAX_LIMIT + 1, 5):
                    if not fits(pane, dx, limit, hinge, half):
                        continue
                    if swept(zone, dx, limit, hinge, half).mean() < .9:
                        continue
                    area = swept(cells, dx, limit, hinge, half).mean()
                    drivers.append(((round(area, 6), round(-hinge, 3), round(-abs(dx), 3)),
                                    dict(hinge=hinge, half=half, driver=dx, driverLimit=limit)))
    if not drivers:
        raise SystemExit('No driver linkage fits the crossover windscreen')
    drivers.sort(key=lambda c: c[0], reverse=True)
    sweep = np.linspace(0, 1, SAMPLES)
    best = None
    for _, d in drivers:
        covered = swept(cells, d['driver'], d['driverLimit'], d['hinge'], d['half'])
        p, a0, a1, _ = blade_ends(d['driver'], sweep, d['driverLimit'], d['hinge'], d['half'])
        for px in np.arange(d['driver'] + .3, .601, .025):
            for limit in range(70, d['driverLimit'] + 1, 5):
                if not fits(pane, px, limit, d['hinge'], d['half']):
                    continue
                q, b0, b1, _ = blade_ends(px, sweep, limit, d['hinge'], d['half'])
                arms = segment_gap(np.broadcast_to(p, a1.shape), a1, np.broadcast_to(q, b1.shape), b1)
                if arms.min() < BLADE_GAP:
                    continue
                area = (covered | swept(cells, px, limit, d['hinge'], d['half'])).mean()
                key = (round(area, 6), -round(px, 3))
                if best is None or key > best[0]:
                    best = (key, dict(passenger=px, passengerLimit=limit))
        if best is not None:
            break
    if best is None:
        raise SystemExit('No passenger linkage fits beside the driver blade')
    d.update(best[1])
    return {k: round(float(v), 4) if isinstance(v, float) else int(v) if isinstance(v, (int, np.integer)) else v
            for k, v in d.items()}


# ---------------------------------------------------------------------------
# Mount transforms, mirroring WiperDrive.Arm

def frame(pane, delta):
    """Rotation matrix whose +Y follows delta along the glass and +Z leaves it."""
    y = delta / np.linalg.norm(delta)
    z = pane.out - (y @ pane.out) * y
    z /= np.linalg.norm(z)
    return np.stack((np.cross(y, z), y, z), 1)


def quaternion(m):
    """(x, y, z, w) from a proper rotation matrix with columns as axes."""
    w = math.sqrt(max(0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0, 1 + m[0, 0] - m[1, 1] - m[2, 2])) / 2, m[2, 1] - m[1, 2])
    y = math.copysign(math.sqrt(max(0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2, m[0, 2] - m[2, 0])
    z = math.copysign(math.sqrt(max(0, 1 - m[0, 0] - m[1, 1] + m[2, 2])) / 2, m[1, 0] - m[0, 1])
    return [x, y, z, w]


def arm(pane, layout, driver, sweep):
    px = layout['driver' if driver else 'passenger']
    limit = layout['driverLimit' if driver else 'passengerLimit']
    p, inner, tip, d = blade_ends(px, np.array([sweep]), limit, layout['hinge'], layout['half'])
    hinge = p + d * layout['hinge']
    P = lambda q: pane.point(q[..., 0], q[..., 1])[0]
    pivot, h, i, t = P(p), P(hinge[0]), P(inner[0]), P(tip[0])
    # The straight blade passes through the hinge on the glass. Where the
    # crown rises above that line, lift the blade so the lip never cuts it.
    k = np.linspace(0, 1, 21)[:, None]
    surface = P(inner[0] * (1 - k) + tip[0] * k)
    line = h + (t - i) * (k - .5)
    lift = max(0.0, float(((surface - line) @ pane.out).max()))
    h = h + pane.out * lift
    return dict(pivot=pivot, hinge=h, spindle=frame(pane, h - pivot), blade=frame(pane, t - i), lift=lift)


# ---------------------------------------------------------------------------
# Original parts, in the WiperDrive local frame (+Y along, +Z off the glass)

def box(centre, size):
    c, h = np.asarray(centre, float), np.asarray(size, float) / 2
    faces, normals = [], []
    for axis in range(3):
        for sign in (-1, 1):
            n = np.zeros(3)
            n[axis] = sign
            u, v = [(axis + 1) % 3, (axis + 2) % 3][::sign]
            quad = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = n * h
                p[u] += a * h[u]
                p[v] += b * h[v]
                quad.append(c + p)
            faces.append(quad)
            normals.append(n)
    P = np.repeat(np.array(faces), 1, 0).reshape(-1, 3)
    N = np.repeat(normals, 4, 0)
    I = np.array([[q, q + 1, q + 2, q, q + 2, q + 3] for q in range(0, 24, 4)]).reshape(-1)
    return P, N, I


def disc(centre, radius, height, sides=12):
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ring = np.stack((np.cos(a) * radius, np.sin(a) * radius, np.zeros(sides)), 1)
    lo, hi = ring + centre, ring + centre + [0, 0, height]
    side_n = np.stack((np.cos(a), np.sin(a), np.zeros(sides)), 1)
    P = [lo, hi, hi, lo]
    N = [side_n, side_n, np.tile([0, 0, 1.], (sides, 1)), np.tile([0, 0, -1.], (sides, 1))]
    I = []
    for i in range(sides):
        j = (i + 1) % sides
        I += [i, j, sides + j, i, sides + j, sides + i]
    cap = 2 * sides
    for i in range(1, sides - 1):
        I += [cap, cap + i, cap + i + 1]
        I += [3 * sides, 3 * sides + i + 1, 3 * sides + i]
    return np.concatenate(P), np.concatenate(N), np.array(I)


def merge(parts):
    P, N, I, off = [], [], [], 0
    colors = []
    for (p, n, i), color in parts:
        P.append(p)
        N.append(n)
        I.append(i + off)
        colors.append(np.tile(np.array(color, np.uint8), (len(p), 1)))
        off += len(p)
    return np.concatenate(P), np.concatenate(N), np.concatenate(I), np.concatenate(colors)


SATIN = (38, 40, 43, 255)
RUBBER = (20, 21, 23, 255)


def spindle_parts(layout):
    r = layout['hinge']
    pressed_steel = (50, 54, 58, 255)
    return merge([
        (disc((0, 0, .004), .013, .014, sides=8), RUBBER),             # rubber socket
        (disc((0, 0, .010), .0105, .004, sides=8), pressed_steel),     # spindle cap
        (box((0, r * .5, .015), (.012, r, .007)), SATIN),
        (box((0, r * .43, .018), (.006, r * .65, .002)), pressed_steel),
        (box((0, r - .008, .014), (.011, .030, .007)), SATIN), # hook
    ])


def blade_parts(layout):
    h = layout['half']
    spring = (42, 46, 48, 255)
    return merge([
        (box((0, 0, .0025), (.0024, 2 * h, .005)), RUBBER),   # rubber lip
        (box((0, 0, .0065), (.006, 2 * h - .010, .003)), spring),
        (box((0, 0, .010), (.006, 1.15 * h, .005)), SATIN),   # bridge
        (box((0, 0, .014), (.010, .024, .008)), spring),      # clip
    ])


def screen_parts(pane):
    """Seat-only inner face of the windscreen, 0.5 mm inside the glass.
    CrossoverCabin hides body/Glass in the seat, so drops need their own
    surface. UV0 carries pane (x, s) in metres for the wet mask."""
    g = pane.grid
    rows, cols = g.shape[:2]
    P = (g - pane.out * .0005).reshape(-1, 3)
    x, s = pane.coords(g.reshape(-1, 3))
    I = []
    for j in range(rows - 1):
        for k in range(cols - 1):
            a, b, c, d = j * cols + k, j * cols + k + 1, (j + 1) * cols + k + 1, (j + 1) * cols + k
            I += [a, c, b, a, d, c]      # faces the driver
    N = -np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)).reshape(-1, 3)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    return P, N, np.array(I), np.stack((x, s), 1)


def batches(pane, layout):
    out = []
    for name, (P, N, I, C) in [('spindle', spindle_parts(layout)), ('blade', blade_parts(layout))]:
        for side in 'LR':
            out.append(dict(name='ebonite', part=name + side, positions=P, normals=N, indices=I,
                            colors=C, smoothness=.3, metallic=.05))
    P, N, I, uv = screen_parts(pane)
    out.append(dict(name='Glass', part='wetScreen', mode='glass', positions=P, normals=N, indices=I,
                    uvs=uv, colors=np.tile(np.array([82, 132, 144, 0], np.uint8), (len(P), 1)),
                    smoothness=.819, metallic=.09))
    return out


def transform(points, pivot, rot):
    return points @ rot.T + pivot

# ---------------------------------------------------------------------------
# Seat view: what the driver sees of the glass and the linkages

OPAQUE_BODY = ('Paint', 'Fittings', 'Inserts', 'Jambs and sills')


def occluders(pack):
    """Fixed opaque triangles between the eye and the glass. The driver
    figure is left out because the eye sits inside its head."""
    tris = [b['P'][b['I']] for b in pack
            if (b['part'] == 'body' and b['name'] in OPAQUE_BODY) or b['part'] == 'cabin']
    return np.concatenate(tris)


def wheel_tris(pack, view, rim_deg):
    col = math.radians(view['column'])
    rx = np.array([[1, 0, 0], [0, math.cos(col), -math.sin(col)], [0, math.sin(col), math.cos(col)]])
    a = math.radians(rim_deg)
    rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    tris = np.concatenate([b['P'][b['I']] for b in pack if b['part'] == 'cabinWheel'])
    return tris @ (rx @ rz).T + view['wheel']


def blocked(eye, targets, tris):
    """True where an opaque triangle lies between the eye and the target."""
    out = np.zeros(len(targets), bool)
    for i, q in enumerate(targets):
        d = q - eye
        dist = np.linalg.norm(d)
        out[i] = pc.first_hit(eye, d / dist, tris) < dist - 2e-3
    return out


def in_view(eye, targets, view, yaw, pitch, aspect=16 / 9):
    """Inside the seat camera frustum for a CabinLook yaw and pitch."""
    d = targets - eye
    a = math.radians(view['down'] + pitch)
    b = math.radians(yaw)
    # Camera axes after Euler(down + pitch, yaw, 0): yaw about Y, then pitch about X.
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    cam = d @ (ry @ rx)
    tan = math.tan(math.radians(view['fov'] / 2))
    return (cam[:, 2] > 0) & (np.abs(cam[:, 1]) <= tan * cam[:, 2]) & (np.abs(cam[:, 0]) <= tan * aspect * cam[:, 2])


def seat_view(pack, pane, layout, view, sight):
    eye = np.array(view['eye'])
    opaque = occluders(pack)
    top = pane.coords(pane.grid[-1, -1])[1]
    xs = np.arange(-pane.half.max(), pane.half.max(), .02) + .01
    ss = np.arange(0, top, .02) + .01
    cells = np.stack(np.meshgrid(xs, ss), -1).reshape(-1, 2)
    cells = cells[pane.edge_margin(*cells.T) > .005]
    points = pane.point(cells[:, 0], cells[:, 1])[0]
    fixed = blocked(eye, points, opaque)
    sweep = (swept(cells, layout['driver'], layout['driverLimit'], layout['hinge'], layout['half']) |
             swept(cells, layout['passenger'], layout['passengerLimit'], layout['hinge'], layout['half']))
    aspect = 16 / 9
    half_w = aspect * math.tan(math.radians(view['fov'] / 2))
    limit = min(view['yaw'], 90 - math.degrees(math.atan(half_w)))
    rims = np.linspace(-view['rim'], view['rim'], 9)
    rows, worst_sight = [], 1.0
    sight_pt = pane.point(sight[0], sight[1])[0]
    for rim in rims:
        wheel = wheel_tris(pack, view, rim)
        free = ~fixed & ~blocked(eye, points, wheel)
        sight_free = not blocked(eye, sight_pt[None], np.concatenate([opaque, wheel]))[0]
        for yaw in (-limit, 0, limit):
            for pitch in view['pitch']:
                seen = free & in_view(eye, points, view, yaw, pitch)
                rows.append(dict(rim=round(float(rim), 1), yaw=round(limit if yaw else 0, 1) * (1 if yaw >= 0 else -1),
                                 pitch=pitch, glassSeen=int(seen.sum()),
                                 sweptShare=round(float(sweep[seen].mean()) if seen.any() else 0, 4)))
        worst_sight = min(worst_sight, float(sight_free))
    # The linkages at rest, tip to pivot, against the dash, cowl and pillars.
    parked = []
    for driver in (True, False):
        a = arm(pane, layout, driver, 0)
        for P in (transform(spindle_parts(layout)[0], a['pivot'], a['spindle']),
                  transform(blade_parts(layout)[0], a['hinge'], a['blade'])):
            parked.append(P)
    parked = np.concatenate(parked)
    hidden = blocked(eye, parked, opaque)
    shares = [r['sweptShare'] for r in rows]
    return dict(yawLimit=round(limit, 2), rims=[round(float(r), 1) for r in rims],
                sightlineClear=bool(worst_sight == 1.0),
                sweptShareMin=min(shares), sweptShareMax=max(shares),
                parkedHidden=round(float(hidden.mean()), 4), poses=rows)



CSHARP = HERE / 'CrossoverWipers.cs'
RUNTIME_CSHARP = pc.ASSETS / 'Cabin/CrossoverWipers.cs'


def csharp(pane, layout):
    """System.Numerics table of mount poses, like WiperDrive.Arm, driven by
    the same WiperDrive.Sweep. Generated; edit wetcabin.py instead."""
    def v(p):
        return 'new Vector3({:.5f}f, {:.5f}f, {:.5f}f)'.format(*p)
    def q(m):
        return 'new Quaternion({:.6f}f, {:.6f}f, {:.6f}f, {:.6f}f)'.format(*quaternion(m))
    lines = ['// Generated by unity/Tools/PlayerCar/WetCabin/wetcabin.py from Crossover.bytes.',
             '// Do not edit. Mount poses in the crossover body frame for 101 sweep samples.',
             'using System;', 'using System.Numerics;', '', 'namespace PragueDrive', '{',
             '    static class CrossoverWipers', '    {',
             f'        public const int Samples = {SAMPLES};',
             f'        public const float DriverLimitDeg = {layout["driverLimit"]}f, PassengerLimitDeg = {layout["passengerLimit"]}f;',
             f'        public const float Hinge = {layout["hinge"]}f, HalfBlade = {layout["half"]}f;',
             '']
    for driver, side in ((True, 'Driver'), (False, 'Passenger')):
        arms = [arm(pane, layout, driver, i / (SAMPLES - 1)) for i in range(SAMPLES)]
        lines.append(f'        public static readonly Vector3 {side}Pivot = {v(arms[0]["pivot"])};')
        for key, fmt in (('spindle', q), ('hinge', v), ('blade', q)):
            kind = 'Quaternion' if fmt is q else 'Vector3'
            lines.append(f'        static readonly {kind}[] {side}{key.title()} = {{')
            lines += ['            ' + fmt(a[key]) + ',' for a in arms]
            lines.append('        };')
    lines += ['',
              '        // Same output as WiperDrive.Arm, for the crossover glass.',
              '        public static void Pose(bool driver, float sweep, out Vector3 pivot, out Quaternion spindle,',
              '                                out Vector3 hinge, out Quaternion blade)',
              '        {',
              '            float f = Math.Clamp(sweep, 0, 1) * (Samples - 1);',
              '            int i = Math.Min((int)f, Samples - 2);',
              '            float t = f - i;',
              '            pivot = driver ? DriverPivot : PassengerPivot;',
              '            var s = driver ? DriverSpindle : PassengerSpindle;',
              '            var h = driver ? DriverHinge : PassengerHinge;',
              '            var b = driver ? DriverBlade : PassengerBlade;',
              '            spindle = Quaternion.Slerp(s[i], s[i + 1], t);',
              '            hinge = Vector3.Lerp(h[i], h[i + 1], t);',
              '            blade = Quaternion.Slerp(b[i], b[i + 1], t);',
              '        }', '    }', '}', '']
    return '\n'.join(lines)


# ---------------------------------------------------------------------------

def baked_geometry(batches):
    # PD01 stores float32 positions. Use the same values when fitting from source.
    return [dict(part=b['part'], name=b['name'], mode=b.get('mode', 'solid'),
                 P=np.asarray(b['positions'], np.float32).astype(float),
                 I=np.asarray(b['indices'], np.int64).reshape(-1, 3)) for b in batches]


def production_batches(body):
    grid, _ = windscreen(baked_geometry(body))
    data = json.loads(LAYOUT.read_text(encoding='utf8'))
    if np.round(grid, 5).tolist() != data['grid']:
        raise ValueError('The crossover pane changed. Run unity/Tools/PlayerCar/WetCabin/wetcabin.py')
    return batches(Pane(grid), data['layout'])


def build():
    sys.path.insert(0, str(HERE.parent))
    from build import generate_body
    pack = baked_geometry(generate_body())
    grid, front = windscreen(pack)
    pane = Pane(grid)
    view = crossover_view()
    sight = sightline(pane, front, view)
    layout = fit(pane, sight)
    cells = raster(pane)
    d = swept(cells, layout['driver'], layout['driverLimit'], layout['hinge'], layout['half'])
    p = swept(cells, layout['passenger'], layout['passengerLimit'], layout['hinge'], layout['half'])
    mounts = {}
    for driver, side in ((True, 'L'), (False, 'R')):
        rows = []
        for sweep in (0, .25, .5, .75, 1):
            a = arm(pane, layout, driver, sweep)
            rows.append(dict(sweep=sweep, pivot=np.round(a['pivot'], 5).tolist(),
                             spindle=np.round(quaternion(a['spindle']), 6).tolist(),
                             hinge=np.round(a['hinge'], 5).tolist(),
                             blade=np.round(quaternion(a['blade']), 6).tolist()))
        mounts[side] = rows
    return dict(
        source='Assets/PragueDrive/Resources/Car/Crossover.bytes body/Glass, forward grid',
        grid=np.round(grid, 5).tolist(),
        up=np.round(pane.up, 6).tolist(), out=np.round(pane.out, 6).tolist(),
        origin=np.round(pane.origin, 5).tolist(), pivotS=PIVOT_S,
        sightline=np.round(sight, 4).tolist(),
        layout=layout,
        coverage=dict(driver=round(float(d.mean()), 4), passenger=round(float(p.mean()), 4),
                      union=round(float((d | p).mean()), 4), paneArea=round(len(cells) * CELL * CELL, 4)),
        mounts=mounts,
        seat=seat_view(pack, pane, layout, view, sight)), pane


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--pack', type=Path, help='write a scratch PD01 with the wiper parts and wet screen')
    args = ap.parse_args()
    data, pane = build()
    text = json.dumps(data, indent=1) + '\n'
    if args.pack:
        args.pack.parent.mkdir(parents=True, exist_ok=True)
        sys.path.insert(0, str(pc.UNITY / 'Tools/Smichov'))
        import geometry  # noqa: E402
        geometry.write_pack(args.pack, batches(pane, data['layout']))
        print('wrote', args.pack)
    if args.check:
        code = csharp(pane, data['layout'])
        for path, body in ((LAYOUT, text), (CSHARP, code), (RUNTIME_CSHARP, code)):
            if not path.is_file() or path.read_text(encoding='utf8') != body:
                sys.exit(path.name + ' is stale. Run unity/Tools/PlayerCar/WetCabin/wetcabin.py')
        print('layout.json and CrossoverWipers.cs are current')
    elif not args.pack:
        LAYOUT.write_text(text, encoding='utf8')
        code = csharp(pane, data['layout'])
        CSHARP.write_text(code, encoding='utf8')
        RUNTIME_CSHARP.write_text(code, encoding='utf8')
        print(json.dumps(data['layout']), json.dumps(data['coverage']))


if __name__ == '__main__':
    main()
