"""Audit the crossover's rear sightline and interior mirror.

Reads the game's own crossover pack (Resources/Car/Crossover.bytes), the
parking places in Parking/ParkingPlaces.cs and the mirror geometry and lens
written by the .NET check from the production ReverseMirrorShape.cs. Units:
metres, crossover body frame, +X right,
+Y up, +Z forward, road at y = 0.

    dotnet run -c Release --project unity/Tools/Cabin/ReverseView/check -- --dump /tmp/reverse-view.json
    python3 -I unity/Tools/Cabin/ReverseView/reverse_view.py /tmp/reverse-view.json [--write]
"""
import json
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
sys.path.insert(0, str(UNITY / 'Tools/PlayerCar'))
import playercar as pc  # noqa: E402

PACK = UNITY / 'Assets/PragueDrive/Resources/Car/Crossover.bytes'
PLACES = UNITY / 'Assets/PragueDrive/Parking/ParkingPlaces.cs'
SEAT_PITCH = 13.0       # GtCabin.Aim, crossover seat camera pitch (degrees down)
SEAT_VFOV = 68.0        # CabinLook.FieldOfView (Unity vertical field of view)
LOOK_YAW = 40.0         # CabinLook clamp
GT_IMAGE = (384, 102)   # CabinMirror today


def car():
    batches = pc.read_pack(PACK)
    # The shut doors' vertices are stored relative to their pivots. The
    # cabin wheel also carries its own rotation and origin in CrossoverCabin.
    for b in batches:
        if b['part'] in ('doorL', 'doorR'):
            b['P'] += [-.845 if b['part'] == 'doorL' else .845, 0, .765]
        elif b['part'] == 'cabinWheel':
            tilt = math.radians(34)
            m = np.array([[1., 0, 0], [0, math.cos(tilt), -math.sin(tilt)], [0, math.sin(tilt), math.cos(tilt)]])
            b['P'] = b['P'] @ m.T + [-.37065, .833, .599]
    def tris(keep):
        return np.concatenate([b['P'][b['I']] for b in batches if keep(b)])
    body = ('body', 'cabin', 'doorL', 'doorR', 'clusterScale', 'cabinWheel')
    opaque = tris(lambda b: b['mode'] == 'solid' and b['part'] in body)
    glass = tris(lambda b: b['mode'] == 'glass' and b['part'] in ('body', 'doorL', 'doorR'))
    wet = tris(lambda b: b['part'] == 'wetScreen')
    cluster = np.concatenate([b['P'] for b in batches if b['part'] in ('clusterScale', 'telltaleL', 'telltaleR',
                                                                      'telltaleBrake', 'telltaleLights')])
    pts = np.concatenate([b['P'] for b in batches if b['part'] == 'body'])
    return dict(opaque=opaque, glass=glass, wet=wet, cluster=cluster,
                rear=float(pts[:, 2].min()), front=float(pts[:, 2].max()), half_width=float(np.abs(pts[:, 0]).max()))


def mesh_tris(part):
    P = np.asarray(part['positions'], float)
    I = np.asarray(part['indices'], int).reshape(-1, 3)
    return P[I]


def places():
    text = PLACES.read_text(encoding='utf8')
    out = []
    for m in re.finditer(r'new ParkingPlace\("([^"]+)", "([^"]+)",\s*([-\d.]+)f, ([-\d.]+)f, ([-\d.]+)f, ([\d.]+)f, ([\d.]+)f, (true|false)',
                         text):
        out.append(dict(id=m.group(1), name=m.group(2), width=float(m.group(6)), length=float(m.group(7))))
    return out


def hits(origins, dirs, tris):
    """Nearest hit distance for many rays (inf for a miss)."""
    out = np.full(len(origins), math.inf)
    for k, (o, d) in enumerate(zip(origins, dirs)):
        out[k] = pc.first_hit(o, d, tris)
    return out


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def glass_samples(shape, nu=48, nv=12):
    n = np.array(shape['normal'])
    u = unit(np.cross([0, 1, 0], n))
    v = np.cross(n, u)
    c = np.array(shape['centre'])
    G = shape['glass']['positions']
    P = np.asarray(G, float)
    w = float(np.ptp((P - c) @ u)); h = float(np.ptp((P - c) @ v))
    s, t = np.meshgrid((np.arange(nu) + .5) / nu - .5, (np.arange(nv) + .5) / nv - .5)
    return c + s.reshape(-1, 1) * w * u + t.reshape(-1, 1) * h * v, n


def reflected_rays(shape, samples, n):
    eye = np.array(shape['eye'])
    inc = unit(samples - eye)
    return inc - 2 * (inc @ n)[:, None] * n


def ground(origins, dirs):
    """Road hit (z behind the car's rear, x) or None where a ray does not go down."""
    t = np.where(dirs[:, 1] < -1e-6, -origins[:, 1] / np.where(dirs[:, 1] < -1e-6, dirs[:, 1], -1), math.inf)
    return origins + t[:, None] * dirs, t


def audit(shape):
    c = car()
    mirror = np.concatenate([mesh_tris(shape['glass']), mesh_tris(shape['housing'])])
    eye = np.array(shape['eye'])
    out = {}

    # --- Fit in the cabin ------------------------------------------------
    allpts = np.concatenate([np.asarray(shape['glass']['positions']), np.asarray(shape['housing']['positions'])])
    # Mount plate against the wet pane, measured along +Z. The last 20 housing
    # vertices are the plate; its 8 glass-side corners are the 8 nearest.
    plate = np.asarray(shape['housing']['positions'])[-20:]
    gap = np.sort(hits(plate - [0, 0, .02], np.tile([0, 0, 1.], (len(plate), 1)), c['wet']) - .02)[:8]
    out['mount_glass_face_to_wet_pane_m'] = [round(float(gap.min()), 4), round(float(gap.max()), 4)]
    body = np.concatenate([np.asarray(shape['glass']['positions']), np.asarray(shape['housing']['positions'])[:-20]])
    wgap = hits(body - [0, 0, .2], np.tile([0, 0, 1.], (len(body), 1)), c['wet']) - .2
    out['glass_and_housing_to_wet_pane_min_m'] = round(float(wgap.min()), 4)
    # The mirror is drawn in front of the wet pane from the driver's eye.
    to_mirror = unit(body - eye)
    d_mirror = np.linalg.norm(body - eye, axis=1)
    d_wet = hits(np.tile(eye, (len(body), 1)), to_mirror, c['wet'])
    out['wet_pane_in_front_of_mirror'] = int((d_wet < d_mirror - 1e-4).sum())
    out['eye_to_glass_m'] = round(float(np.linalg.norm(np.array(shape['centre']) - eye)), 4)

    # --- What the mirror costs the forward view ----------------------------
    aspect = 16 / 9
    ty = math.tan(math.radians(SEAT_VFOV / 2)); tx = ty * aspect
    gx, gy = np.meshgrid(np.linspace(-tx, tx, 97), np.linspace(-ty, ty, 37))
    pitch = math.radians(SEAT_PITCH)
    f = np.array([0, -math.sin(pitch), math.cos(pitch)]); r = np.array([1., 0, 0]); u = np.cross(f, r)
    dirs = unit(f + gx.reshape(-1, 1) * r + gy.reshape(-1, 1) * u)
    o = np.tile(eye, (len(dirs), 1))
    dm = hits(o, dirs, mirror)
    dc = hits(o, dirs, c['opaque'])
    through_glass = dc > dm  # mirror nearer than any cabin surface
    blocked = np.isfinite(dm) & through_glass
    road = (dirs[:, 1] < 0) & (dc > -eye[1] / np.where(dirs[:, 1] < 0, dirs[:, 1], -1) * 1)  # road visible in principle
    out['seat_view_blocked_by_mirror_pct'] = round(100 * float(blocked.mean()), 2)
    clear = np.isinf(dc)
    out['outside_view_blocked_by_mirror_pct'] = round(100 * float((blocked & clear).sum() / max(clear.sum(), 1)), 2)
    # Mirror's angular box seen from the eye.
    rel = unit(allpts - eye)
    yaw = np.degrees(np.arctan2(rel[:, 0], rel[:, 2])); el = np.degrees(np.arcsin(rel[:, 1]))
    out['mirror_from_eye_deg'] = dict(yaw=[round(float(yaw.min()), 1), round(float(yaw.max()), 1)],
                                      elevation=[round(float(el.min()), 1), round(float(el.max()), 1)])
    # Instruments from #278: no sightline from the eye to the cluster crosses the mirror.
    cl = c['cluster']
    dcl = hits(np.tile(eye, (len(cl), 1)), unit(cl - eye), mirror)
    out['cluster_points_hidden_by_mirror'] = int((dcl < np.linalg.norm(cl - eye, axis=1)).sum())
    out['cluster_points_checked'] = int(len(cl))
    # Share of the glass on screen while looking around (16:9, 68 deg vertical,
    # the seat camera's 13 deg pitch; CabinLook turns the view, not the eye).
    gs, _ = glass_samples(shape, 24, 6)
    rel_g = gs - eye
    share = {}
    for look in (0, 10, 20, 30, 40):
        rot = np.array([[math.cos(math.radians(look)), 0, math.sin(math.radians(look))], [0, 1, 0],
                        [-math.sin(math.radians(look)), 0, math.cos(math.radians(look))]])
        ff, rr, uu = rot @ f, rot @ r, rot @ u
        z = rel_g @ ff
        inside = (z > 0) & (np.abs(rel_g @ rr / z) < tx) & (np.abs(rel_g @ uu / z) < ty)
        share[str(look)] = round(100 * float(inside.mean()), 1)
    out['glass_on_screen_pct_by_look_yaw'] = share

    # --- What the mirror shows ------------------------------------------
    S, n = glass_samples(shape)
    R = reflected_rays(shape, S, n)
    d_op = hits(S + R * 1e-3, R, c['opaque'])
    d_gl = hits(S + R * 1e-3, R, c['glass'])
    G, t = ground(S, R)
    exits_rear = (d_gl < d_op)
    # Which window: rear glass sits behind z = -1.2.
    exit_pts = S + R * np.where(np.isfinite(d_gl), d_gl, 0)[:, None]
    rear_window = exits_rear & (exit_pts[:, 2] < -1.2)
    out['reflected_rays'] = int(len(S))
    out['physical_through_rear_window_pct'] = round(100 * float(rear_window.mean()), 1)
    out['physical_blocked_by_interior_pct'] = round(100 * float((d_op < d_gl).mean()), 1)
    out['physical_other_glass_pct'] = round(100 * float((exits_rear & ~rear_window).mean()), 1)
    behind = c['rear']
    out['car_rear_z_m'] = round(behind, 3)
    gd = behind - G[:, 2]
    down = np.isfinite(t)
    out['unmasked_ground_nearest_behind_bumper_m'] = round(float(gd[down].min()), 2) if down.any() else None
    phys = down & rear_window & (t < d_op)
    out['physical_ground_nearest_behind_bumper_m'] = round(float(gd[phys].min()), 2) if phys.any() else None
    out['rays_above_horizon_pct'] = round(100 * float((R[:, 1] >= 0).mean()), 1)
    # Horizontal coverage 10 m behind the rear bumper at eye height.
    yaw_r = np.degrees(np.arctan2(R[:, 0], -R[:, 2]))
    out['reflected_yaw_span_deg'] = [round(float(yaw_r.min()), 1), round(float(yaw_r.max()), 1)]
    dist = (S[:, 2] - (behind - 10)) / -R[:, 2]
    xs = S[:, 0] + R[:, 0] * dist
    out['width_seen_10m_behind_m'] = round(float(xs.max() - xs.min()), 2)
    visible = d_op > dist
    out['unobstructed_width_10m_behind_m'] = round(float(np.ptp(xs[visible])), 2)

    # --- Before: no interior mirror. Turning the head at most 40 deg each way.
    out['before_rear_view'] = ('none from the seat: no interior mirror; look-around is clamped to +-40 deg yaw; '
                               'B is an exterior chase view; wing mirrors use a static reflective material')

    # --- Reversing into the three parking places -------------------------
    V = np.array(shape['virtualEye']); fwdL = np.array(shape['forward']); rL = np.array(shape['right']); uL = np.array(shape['up'])
    tX = math.tan(math.radians(shape['hfov'] / 2)); tY = math.tan(math.radians(shape['vfov'] / 2))
    near = shape['near']

    def in_image(points):
        d = points - V
        z = d @ fwdL
        return (z > near) & (np.abs((d @ rL) / z) <= tX) & (np.abs((d @ uL) / z) <= tY)

    bays = []
    for p in places():
        row = dict(id=p['id'], width=p['width'], length=p['length'])
        for back in (0.0, 2.0, 4.0):
            # Car centred across the place, `back` metres short of its final pose.
            edge_z = -p['length'] / 2 - back
            xs_ = np.linspace(-p['width'] / 2, p['width'] / 2, 41)
            pts = np.stack([xs_, np.full_like(xs_, .02), np.full_like(xs_, edge_z)], 1)
            seen = in_image(pts)
            # Physically: the reflected ray to the point must pass the rear window clear of the cabin.
            dirs_ = unit(pts - V)
            # Point on glass where the line V->point crosses the mirror plane.
            c0 = np.array(shape['centre'])
            tt = ((c0 - V) @ n) / (dirs_ @ n)
            on_glass = V + dirs_ * tt[:, None]
            ux = unit(np.cross([0, 1, 0], n))
            vy = np.cross(n, ux)
            extents = np.asarray(shape['glass']['positions']) - c0
            rel_ = on_glass - c0
            seen &= (np.abs(rel_ @ ux) <= np.max(np.abs(extents @ ux))) & (
                     np.abs(rel_ @ vy) <= np.max(np.abs(extents @ vy)))
            Rr = unit(pts - on_glass)
            dop = hits(on_glass + Rr * 1e-3, Rr, c['opaque'])
            clear = dop > np.linalg.norm(pts - on_glass, axis=1)
            row[f'rear_edge_in_mirror_pct_at_{back:g}m'] = round(100 * float(seen.mean()), 1)
            row[f'rear_edge_physically_clear_pct_at_{back:g}m'] = round(100 * float((seen & clear).mean()), 1)
            row[f'rear_edge_behind_bumper_m_at_{back:g}m'] = round(float(behind - edge_z), 2)
        bays.append(row)
    out['bays'] = bays

    # --- Image mapping accuracy -------------------------------------------
    W, H = shape['width'], shape['height']
    P = np.asarray(shape['glass']['positions'], float)
    UV = np.asarray(shape['glass']['uvs'], float)
    I = np.asarray(shape['glass']['indices'], int).reshape(-1, 3)
    worst = 0.0
    bary = np.array([(a, b, 1 - a - b) for a in np.linspace(0, 1, 9) for b in np.linspace(0, 1, 9) if a + b <= 1])
    for tri in I:
        X = bary @ P[tri]
        affine = bary @ UV[tri]
        d = X - V
        z = d @ fwdL
        exact = np.stack([.5 + .5 * (d @ rL) / z / tX, .5 + .5 * (d @ uL) / z / tY], 1)
        err = np.abs(affine - exact) * [W, H]
        worst = max(worst, float(err.max()))
    out['uv_mapping_worst_px'] = round(worst, 3)
    out['lens'] = dict(hfov_deg=round(shape['hfov'], 2), vfov_deg=round(shape['vfov'], 2), near_m=round(shape['near'], 4),
                       image=[W, H], virtual_eye=[round(x, 4) for x in shape['virtualEye']])
    out['cost'] = dict(
        triangles=dict(glass=len(I), housing=len(shape['housing']['indices']) // 3),
        colour_bytes=W * H * 4, depth_bytes=W * H * 2, gt_colour_bytes=GT_IMAGE[0] * GT_IMAGE[1] * 4,
        renders_per_second=15, note='one 15 Hz request while seated with the mirror in view and enabled')
    return out


def main():
    shape = json.loads(Path(sys.argv[1]).read_text())
    result = audit(shape)
    text = json.dumps(result, indent=1, ensure_ascii=False)
    print(text)
    if '--write' in sys.argv:
        (HERE / 'results.json').write_text(text + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
