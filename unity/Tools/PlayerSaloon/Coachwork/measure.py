"""Measured checks for the PlayerSaloon coachwork.

    python3 unity/Tools/PlayerSaloon/Coachwork/measure.py           # print
    python3 unity/Tools/PlayerSaloon/Coachwork/measure.py --write   # refresh report.json

Checks: study identity, triangle counts, winding and normals, door aperture
(rays), door sweep against the body and the steered, compressed front tyre,
player walk-in clearance with the door open, steering and suspension clearance
(the study's sweep), traffic box and open-door envelope, paint options and tyre
contact.
"""
import json
import math
from pathlib import Path
import sys

import numpy as np
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coachwork as cw  # noqa: E402
cs = cw.cs
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location('study_measure', HERE.parents[1]/'MotorPool'/'CitySaloon'/'measure.py')
study = importlib.util.module_from_spec(_spec)  # the study's own checks (#280)
_spec.loader.exec_module(study)

BOX_HALF_WIDTH, BOX_HALF_LENGTH = .90, 2.15
PLAYER_HALF = cw.CONTRACT['entry']['player_half_width_assumed']
STAND = np.array(cw.CONTRACT['entry']['standing_point_left'], float)
SILL_ENTRY = (-.76, cw.CONTRACT['entry']['walk_in_line_z'])      # x, z where the walk-in path reaches the door card plane
BAND = (.35, 1.30)            # height band from above the sill step to the head
ANGLES = np.arange(0, cw.OPEN_DEG+1e-9, 2.)


def tris(bs):
    out = []
    for b in bs:
        p = b['positions'].astype(float)
        if b['name'] in cs.WHEELS:
            p = p+np.array(cs.hubs()[b['name']])
        out.append(p[b['indices']])
    return np.concatenate(out)


def reversed_count(b):
    t = b['positions'][b['indices']].astype(float)
    area = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    return int(np.sum(np.sum(area*b['normals'][b['indices']].sum(axis=1), axis=1) <= 0))


def ray_hits(T, origins, direction, tmax):
    """Möller–Trumbore: does each ray hit any triangle before tmax?"""
    hit = np.zeros(len(origins), bool)
    v0, e1, e2 = T[:, 0], T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]
    pv = np.cross(direction, e2)
    det = np.sum(e1*pv, axis=1)
    ok = np.abs(det) > 1e-12
    v0, e1, e2, pv, det = v0[ok], e1[ok], e2[ok], pv[ok], det[ok]
    for i, o in enumerate(origins):
        tv = o-v0
        u = np.sum(tv*pv, axis=1)/det
        qv = np.cross(tv, e1)
        v = (qv@direction)/det
        t = np.sum(e2*qv, axis=1)/det
        hit[i] = bool(np.any((u >= 0) & (v >= 0) & (u+v <= 1) & (t > 0) & (t < tmax)))
    return hit


def aperture(body_T):
    """Cast rays inward (+X) from outside the left side across the door opening.

    Sample points: lower door (y 0.32–0.80, above the cabin floor) between the shut lines with 2 cm
    inset; window (y 0.90–1.25) between the A- and B-pillar edges with 2 cm inset.
    A ray passes if no body triangle lies between x = -1.2 and x = -0.76 (just
    outboard of the door card plane; the dashboard end at x = -0.75 is cabin)."""
    pts = []
    for y in np.linspace(.32, .80, 11):
        for z in np.linspace(cw.REAR_Z+.02, cw.front_z(y)-.02, 15):
            pts.append((-1.2, y, z))
    for y in np.linspace(.90, 1.25, 8):
        v = (y-cs.BELT)/(cs.ROOF-cs.BELT)
        zf, zr = cs.mix(cs.COWL_Z, cs.SCREEN_TOP_Z, v), cs.mix(cs.DECK_Z, cs.BACKLIGHT_TOP_Z, v)
        z0, z1 = zf+(zr-zf)*cw.U_FRONT, zf+(zr-zf)*cw.U_REAR
        for z in np.linspace(z1+.02, z0-.02, 12):
            pts.append((-1.2, y, z))
    pts = np.array(pts)
    near = body_T[(body_T[:, :, 0].min(axis=1) < -.69)]
    hits = ray_hits(near, pts, np.array([1., 0, 0]), .44)
    return int(len(pts)), int(hits.sum())


def door_points(door, deg):
    out = []
    for d in cw.door_world(door, deg):
        t = d['positions'][d['indices']].astype(float)
        out += [d['positions'].astype(float), t.mean(axis=1),
                (t[:, 0]+t[:, 1])/2, (t[:, 1]+t[:, 2])/2, (t[:, 2]+t[:, 0])/2]
    return np.concatenate(out)


def door_sweep(door):
    """Worst intrusion of the moving door into the body ahead of the hinge plane.

    Ahead of the hinge plane the body is solid out to its skin (wing below the
    belt, A-pillar above it with the study's tumblehome). A door point there must
    be outboard of that skin. Intrusion is reported in metres (0 = clear); the
    smallest outboard margin found is also reported."""
    worst, margin = 0., 9.
    for deg in ANGLES[1:]:
        p = door_points(door, deg)
        ahead = cw.front_plane(p) > 1e-4
        if not ahead.any():
            continue
        q = p[ahead]
        v = np.clip((q[:, 1]-cs.BELT)/(cs.ROOF-cs.BELT), 0, 1)
        skin = cs.mix(cs.side_x(q[:, 2], np.minimum(q[:, 1], cs.BELT)), cs.ROOF_W, v)
        inside = q[:, 1] < cs.ROOF
        gap = -q[:, 0]-skin          # positive: outboard of the skin
        if inside.any():
            worst = max(worst, float(np.max(-gap[inside])))
            margin = min(margin, float(np.min(gap[inside])))
    return round(max(worst, 0.), 4), (round(margin, 4) if margin < 9 else None)


def tyre_vs_door(door):
    """Smallest distance from the door (closed to fully open) to the front-left tyre
    swept through ±24° steer and full droop to full bump."""
    tyre = []
    for steer in np.radians(np.linspace(-24, 24, 9)):
        for lift in (-cs.DROOP, 0., cs.BUMP):
            tyre.append(study.tyre_points(steer, lift, -1)+np.array(cs.hubs()['wheelFL']))
    tyre = np.concatenate(tyre)
    best = 9.
    for deg in ANGLES[::4]:
        p = door_points(door, deg)
        p = p[p[:, 2] > .5]
        if len(p):
            d = np.linalg.norm(p[:, None, :]-tyre[None, ::3, :], axis=2)
            best = min(best, float(d.min()))
    return round(best, 4)


def plan(T, y0, y1):
    """Union of the XZ footprints of triangles that reach into the y band."""
    keep = (T[:, :, 1].max(axis=1) >= y0) & (T[:, :, 1].min(axis=1) <= y1)
    polys = []
    for t in T[keep]:
        pg = Polygon(t[:, [0, 2]])
        if pg.area > 1e-10:
            polys.append(pg)
        else:
            polys.append(LineString(t[:, [0, 2]]).buffer(1e-4))
    return unary_union(polys)


def walk_in(body_T, door):
    """Plan-view clearance for a player of half width PLAYER_HALF walking from the
    standing point to the sill line with the door fully open. Obstacles: the open
    door and the outer shell (triangles lying wholly outboard of x = -0.70)."""
    open_T = tris(cw.door_world(door, cw.OPEN_DEG))
    shell = body_T[body_T[:, :, 0].max(axis=1) < -.70]
    shell_plan = plan(shell, *BAND)
    door_plan = plan(open_T, *BAND)
    path = LineString([(STAND[0], STAND[2]), SILL_ENTRY])
    return dict(door=round(path.distance(door_plan), 4), body=round(path.distance(shell_plan), 4),
                stand_to_door=round(Point(STAND[0], STAND[2]).distance(door_plan), 4))


def measure():
    body, door = cw.build('pine')
    bs = body+door
    closed = body+cw.door_world(door, 0)
    T_body = tris(body)
    T_closed = tris(closed)
    nonwheel = np.concatenate([t for t, b in zip([tris([b]) for b in closed], closed) if b['name'] not in cs.WHEELS])
    ceiling, liner, outer = study.arch_clearance()
    sweep_len = cs.AXLE+max(float(np.max(np.abs(study.tyre_points(a, 0, 1)[:, 2])))
                            for a in np.radians(np.linspace(-24, 24, 25)))
    rays, blocked = aperture(T_body)
    intrusion, margin = door_sweep(door)
    open_pts = np.concatenate([door_points(door, d) for d in ANGLES])
    paints = {}
    for k in cw.PAINTS:
        b2, d2 = cw.build(k)
        paints[k] = cw.digest([dict(b, colors=b['colors'][:0]) for b in b2+d2])
    wheel = [b for b in body if b['name'] == 'wheelFL'][0]['positions'].astype(float)+cs.hubs()['wheelFL']
    return dict(
        study_sha256_oat=cs.digest(cs.batches('oat')),
        study_identity_ok=cs.digest(cs.batches('oat')) == cw.STUDY_SHA256,
        triangles=int(sum(len(b['indices']) for b in bs)),
        triangles_per_batch={b['name']: int(len(b['indices'])) for b in bs},
        vertices=int(sum(len(b['positions']) for b in bs)),
        reversed_triangles=sum(reversed_count(b) for b in bs),
        min_normal_length=round(float(min(np.linalg.norm(b['normals'], axis=1).min() for b in bs)), 6),
        door=dict(hinge_point=cw.HINGE.tolist(), hinge_axis=[round(v, 5) for v in cw.AXIS], open_deg=cw.OPEN_DEG,
                  triangles=int(sum(len(d['indices']) for d in door)),
                  aperture_rays=rays, aperture_rays_blocked=blocked,
                  sweep_intrusion_m=intrusion, sweep_min_outboard_margin_m=margin,
                  front_tyre_min_distance_m=tyre_vs_door(door),
                  swept_min_x=round(float(open_pts[:, 0].min()), 4),
                  swept_z=[round(float(open_pts[:, 2].min()), 4), round(float(open_pts[:, 2].max()), 4)]),
        walk_in_clearance_m=walk_in(T_body, door), player_half_width_assumed=PLAYER_HALF,
        length=round(2*float(np.abs(nonwheel[:, :, 2]).max()), 4),
        width_with_mirrors=round(2*float(np.abs(nonwheel[:, :, 0]).max()), 4),
        height=round(float(nonwheel[:, :, 1].max()), 4),
        ground_clearance_static=round(float(nonwheel[:, :, 1].min()), 4),
        arch_ceiling_gap_min=round(ceiling, 4), inner_liner_gap_min=round(liner, 4),
        steered_tyre_max_half_width=round(outer, 4), steered_tyre_max_half_length=round(sweep_len, 4),
        fits_traffic_box_door_closed=bool(np.abs(T_closed[:, :, 0]).max() <= BOX_HALF_WIDTH
                                          and np.abs(T_closed[:, :, 2]).max() <= BOX_HALF_LENGTH
                                          and outer <= BOX_HALF_WIDTH and sweep_len <= BOX_HALF_LENGTH),
        paints=sorted(cw.PAINTS), paints_change_only_colour=len(set(paints.values())) == 1,
        tyre_contact=dict(static_lowest_wheel_y=round(float(wheel[:, 1].min()), 6),
                          full_bump=cw.tyre_contact(cs.BUMP)['wheelFL']['point'],
                          full_droop=cw.tyre_contact(-cs.DROOP)['wheelFL']['point']),
        sha256=cw.digest(bs),
    )


if __name__ == '__main__':
    r = measure()
    text = json.dumps(r, indent=1, ensure_ascii=False)+'\n'
    if '--write' in sys.argv:
        (HERE/'report.json').write_text(text)
    print(text)
