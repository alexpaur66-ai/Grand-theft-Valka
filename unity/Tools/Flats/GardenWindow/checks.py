"""Measured checks for the garden-flat window box (tasks 311-313).

Reads only installed data: Smichov packs via Tools/PhotoWalk/world.py, the
walking ground, the Hill flat plan and the #229 print slot. Writes nothing.
"""
from __future__ import annotations

import csv
import math

import numpy as np

import window_box as wb
from layout import HILL, FRONT, RES as FLATS_RES, turn_vectors
from world import World, Ground, LIGHTS, PACKS, light_towards_source

ORG = np.array([HILL.door[0], HILL.floor, HILL.door[1]])
# Eye points inside the room (local frame). Standing 1.62 m, seated 1.18 m.
EYES = {
    'standing at the window': (wb.U, 1.62, 1.20),
    'standing by the turntable': (-1.60, 1.62, 2.60),
    'armchair': (-4.09, 1.18, 1.95),
    'kitchen end': (0.0, 1.62, 4.00),
}
SOIL_EYES = {
    'directly above': (wb.U, 1.56, -.187),
    'at the window': (wb.U+.17, 1.65, .55),
    'bedroom doorway': (-2.88, 1.65, 5.66),
    'entrance landing': (0., HILL.approach+1.65-HILL.floor, -.68),
}
GREEN = ('Garden', 'Foliage', 'grass', 'Konvarce', 'Konvářce', 'Bank')


def local(points):
    return turn_vectors(np.atleast_2d(points) - ORG, -HILL.yaw)


def world(points):
    return wb.to_world(points)


def tri_array(m):
    v = np.asarray(m.vertices, float)
    return v[np.asarray(m.triangles)]


def ray_tris(o, d, tris):
    """Nearest positive t of ray o + t d against triangles, inf if none."""
    v0, e1, e2 = tris[:, 0], tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0]
    p = np.cross(d, e2)
    det = (e1*p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1/np.where(ok, det, 1), 0)
    tv = o - v0
    u = (tv*p).sum(1)*inv
    q = np.cross(tv, e1)
    v = (q*d).sum(1)*inv
    t = (q*e2).sum(1)*inv
    hit = ok & (u >= 0) & (v >= 0) & (u+v <= 1) & (t > 1e-6)
    return float(t[hit].min()) if hit.any() else math.inf


def soil_visibility(hard, soft):
    """Count visible soil samples against the solid shell and planting."""
    hard_faces = tri_array(hard)
    soil_rgb = tuple(bytes.fromhex(wb.COLORS['soil'][1:]))
    soil = np.all((np.asarray(hard.colors) == soil_rgb).all(axis=1)[hard.triangles], axis=1)
    soil_faces = hard_faces[soil]
    other_faces = np.concatenate([hard_faces[~soil], tri_array(soft)])
    x0, x1 = wb.BOX['x']
    z0, z1 = wb.BOX['z']
    inset = wb.WALL+.004
    soil_points = [(x, wb.SOIL_Y, z)
                   for x in np.linspace(x0+inset, x1-inset, 17)
                   for z in np.linspace(z0+inset, z1-inset, 9)]
    out = {}
    for label, eye in SOIL_EYES.items():
        shown = 0
        for point in soil_points:
            d = np.asarray(point) - eye
            d /= np.linalg.norm(d)
            visible = ray_tris(eye, d, soil_faces)
            shown += int(visible < ray_tris(eye, d, other_faces))
        out[label] = dict(soil_samples=len(soil_points), visible=shown)
    return out


def measure_opening(W):
    """Recover the stone sill and reveal from Houses.bytes in the local frame."""
    c = world([(wb.U, 0, -.2)])[0]
    near = np.flatnonzero(np.linalg.norm(W.centroid[:, [0, 2]] - c[[0, 2]], axis=1) < 4 + W.extent)
    loc = local(W.tri[near].reshape(-1, 3)).reshape(-1, 3, 3)
    lo, hi = loc.min(1), loc.max(1)
    flat_y = np.isclose(lo[:, 1], hi[:, 1], atol=1e-4)
    sill = flat_y & (lo[:, 0] < wb.U) & (hi[:, 0] > wb.U) & (lo[:, 2] < -.15) & (hi[:, 1] < wb.SILL+.05) & (hi[:, 1] > wb.SILL-.05)
    top = float(hi[sill, 1].max())
    nose = float(lo[sill & np.isclose(hi[:, 1], top, atol=1e-4), 2].min())
    # Splayed stone reveals: narrowest where they meet the glass.
    reveal = (lo[:, 1] <= wb.SILL+.01) & (hi[:, 1] >= wb.HEAD-.01) & (lo[:, 2] < -.06) & (hi[:, 2] > -.045)
    left = reveal & (np.abs(hi[:, 0] - (wb.U-wb.WIDTH/2)) < .15)
    right = reveal & (np.abs(lo[:, 0] - (wb.U+wb.WIDTH/2)) < .15)
    xs = [round(float(hi[left, 0].max()), 3), round(float(lo[right, 0].min()), 3)]
    glass = (lo[:, 0] > wb.U-wb.WIDTH/2-.01) & (hi[:, 0] < wb.U+wb.WIDTH/2+.01) & np.isclose(lo[:, 2], hi[:, 2], atol=1e-4) \
        & (lo[:, 1] < wb.SILL+.01) & (hi[:, 1] > wb.HEAD-.01)
    mounts = [round(-.5 + ray_tris(np.array([wb.U+dx, .529, -.5]), (0., 0., 1.), loc), 4)
              for dx in (-.55, .55)]
    return dict(sill_top=round(top, 4), sill_nose=round(nose, 4), reveal_faces=xs,
                glass_z=sorted(set(round(float(z), 3) for z in lo[glass, 2])),
                mount_wall_z=mounts, near_ids=near, near_local=loc)


def overlaps(near_local, solids, shrink=.001):
    """Existing district triangles whose bounds enter a solid (shrunk 1 mm)."""
    lo, hi = near_local.min(1), near_local.max(1)
    out = {}
    for name, a, b in solids:
        a, b = np.array(a)+shrink, np.array(b)-shrink
        out[name] = int(((hi > a) & (lo < b)).all(1).sum())
    return out


def window_rays(eye, nx=17, ny=21):
    xs = np.linspace(wb.U-wb.WIDTH/2+.06, wb.U+wb.WIDTH/2-.06, nx)
    ys = np.linspace(wb.SILL+.03, wb.HEAD-.03, ny)
    pts = np.array([(x, y, -.056) for y in ys for x in xs])
    d = pts - np.asarray(eye, float)
    return pts, d/np.linalg.norm(d, axis=1)[:, None]


def classify(name, dist):
    if name is None:
        return 'sky'
    green = any(g in name for g in GREEN)
    band = 'near' if dist < 5 else 'mid' if dist < 30 else 'far'
    return f'{"green" if green else "built"} {band}'


def view(W, hard, soft):
    box, planting = tri_array(hard), tri_array(soft)
    result = {}
    far_hits = []
    for label, eye in EYES.items():
        pts, d = window_rays(eye)
        starts, ends = world(pts), world(pts + d*600)
        ids = np.unique(np.concatenate([W.near_segment(s, e, 1) for s, e in zip(starts[::30], ends[::30])]))
        before, after = {}, {}
        blocked = 0
        for p, dd, s, e in zip(pts, d, starts, ends):
            t, w, _ = W.first_hit(s, e[None], ids)
            name = None if w[0] < 0 else W.names[W.label[w[0]]]
            dist = t[0]*600 if w[0] >= 0 else math.inf
            k = classify(name, dist)
            before[k] = before.get(k, 0) + 1
            box_distance = ray_tris(p, dd, box)
            plant_distance = ray_tris(p, dd, planting)
            if min(box_distance, plant_distance) < dist:
                blocked += 1
                k = 'planting (green near)' if plant_distance < box_distance else 'box (built near)'
            elif label == 'standing at the window' and math.isfinite(dist):
                far_hits.append(dist)
            after[k] = after.get(k, 0) + 1
        n = len(pts)
        share = lambda dct, pred: round(100*sum(v for k, v in dct.items() if pred(k))/n, 1)
        result[label] = dict(eye_local=list(eye), rays=n, masked_pct=round(100*blocked/n, 1),
                             sky_pct_before=share(before, lambda k: k == 'sky'),
                             sky_pct_after=share(after, lambda k: k == 'sky'),
                             near_green_pct_before=share(before, lambda k: k == 'green near'),
                             near_green_pct_after=share(after, lambda k: k in ('green near', 'planting (green near)')),
                             built_pct_before=share(before, lambda k: k.startswith('built')),
                             before=dict(sorted(before.items())), after=dict(sorted(after.items())))
    return result, (float(np.median(far_hits)) if far_hits else None)


def parallax(median_far):
    """Angular shift of the box against the background for a 0.30 m head step."""
    eye = np.array(EYES['standing at the window'])
    target = np.array([wb.U, wb.SOIL_Y, sum(wb.BOX['z'])/2])
    d_box = float(np.linalg.norm(target - eye))
    step = .30
    shift_box = math.degrees(math.atan(step/d_box))
    shift_far = math.degrees(math.atan(step/median_far)) if median_far else 0.
    return dict(head_step_m=step, box_distance_m=round(d_box, 3),
                median_background_m=round(median_far, 1) if median_far else None,
                relative_shift_deg=round(shift_box - shift_far, 2))


def light(W, hard, soft):
    """Front face N·L and a shadow ray toward each light preset."""
    front_world = turn_vectors([(0, 0, -1)], HILL.yaw)[0]
    top_world = np.array([0, 1., 0])
    probe = world([(wb.U, wb.BOX['y'][1]-.02, wb.BOX['z'][0]-.02)])[0]
    out = {}
    for look in LIGHTS:
        l = light_towards_source(look)
        end = probe + l*400
        ids = W.near_segment(probe, end, 1)
        t, w, soft_hit = W.first_hit(probe, end[None], ids)
        out[look] = dict(front_n_dot_l=round(float(front_world @ l), 3), top_n_dot_l=round(float(top_world @ l), 3),
                         direct=bool(w[0] < 0) and float(front_world @ l) > 0,
                         shadow_from=None if w[0] < 0 else W.names[W.label[w[0]]])
    out['facing_bearing_deg'] = round(math.degrees(math.atan2(front_world[0], front_world[2])) % 360, 1)
    return out


def daylight_loss(hard, soft, point, samples=4000):
    """Share of the sky seen through the window from point that the box hides."""
    rng = np.random.default_rng(313)
    new = np.concatenate([tri_array(hard), tri_array(soft)])
    d = rng.normal(size=(samples*6, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    d = d[(d[:, 1] > 0) & (d[:, 2] < -.05)][:samples]
    p = np.asarray(point, float)
    t = (0 - p[2]) / d[:, 2]
    hit = p + d*t[:, None]
    through = (np.abs(hit[:, 0]-wb.U) < wb.WIDTH/2) & (hit[:, 1] > wb.SILL) & (hit[:, 1] < wb.HEAD)
    rays = d[through]
    lost = sum(math.isfinite(ray_tris(p, r, new)) for r in rays)
    return dict(point_local=list(point), sky_rays_through_window=int(through.sum()),
                hidden_by_box_pct=round(100*lost/max(1, len(rays)), 2))


def room(hard, soft):
    plan = list(csv.reader((FLATS_RES/'HillPlan.csv').read_text().splitlines()))
    uses = [(r[1], float(r[2]), float(r[3])) for r in plan if r[0] == 'use']
    v = np.concatenate([np.asarray(hard.vertices), np.asarray(soft.vertices)])
    nearest = {k: round(float(np.min(np.hypot(v[:, 0]-x, v[:, 2]-z))), 3) for k, x, z in uses}
    return dict(max_local_z=round(float(v[:, 2].max()), 4), room_front_wall_z=FRONT,
                inside_room_vertices=int((v[:, 2] > FRONT).sum()),
                above_sill_in_cutaway_vertices=int(((v[:, 2] > wb.CLIP_Z) & (v[:, 1] >= wb.SILL_TOP)).sum()),
                nearest_use_point_m=nearest)


def print_slot(hard, soft):
    import json
    slots = json.loads((wb.TOOLS/'Photo'/'WallPrint'/'slots.json').read_text())['slots']
    s = next(x for x in slots if x['id'] == 'hill.sofa')
    c = local([s['centre']])[0]
    res = daylight_loss(hard, soft, tuple(np.round(c, 4)), 3000)
    res['slot'] = s['id']
    res['slot_on_window_wall'] = bool(abs(c[2]-FRONT) < .1)
    return res


def street(W, G, hard, soft):
    """Ground under the box and whether it is seen from the entrance approach."""
    v = np.concatenate([np.asarray(hard.vertices), np.asarray(soft.vertices)])
    low = float(v[:, 1].min())
    under = []
    for dx in (-.7, 0, .7):
        for dz in (-.10, -.26, -.50):
            p = world([(wb.U+dx, 0, dz)])[0]
            h, kind = G.sample(p[0], p[2])
            under.append((round(h-HILL.floor, 3), kind, G.blocked(p[0], p[2], .28)))
    clear = min(low - h for h, _, _ in under)
    eye_xz = HILL.world(0, -.68)
    eye = np.array([eye_xz[0], HILL.approach+1.65, eye_xz[1]])
    new = np.concatenate([tri_array(hard), tri_array(soft)])
    target = world([(wb.U, wb.SOIL_Y, wb.BOX['z'][0])])[0]
    ids = W.near_segment(eye, target, 1)
    t, w, _ = W.first_hit(eye, target[None], ids)
    return dict(lowest_part_local_y=round(low, 3), ground_below_local_y=[u[0] for u in under],
                ground_kinds=sorted(set(u[1] for u in under)),
                walker_box_blocked_below=sorted(set(u[2] for u in under)),
                min_clearance_above_ground_m=round(clear, 3),
                seen_from_entrance_landing=bool(w[0] < 0),
                entrance_view_blocked_by=None if w[0] < 0 else W.names[W.label[w[0]]])


def run(hard, soft):
    W = World(packs=tuple(pack for pack in PACKS if pack != wb.PACK))
    G = Ground()
    op = measure_opening(W)
    solids = wb.solid_boxes()
    report = dict(opening_measured=dict(sill_top=op['sill_top'], sill_nose=op['sill_nose'],
                                        reveal_faces=op['reveal_faces'], glass_z=op['glass_z'],
                                        mount_wall_z=op['mount_wall_z']),
                  overlap_triangles=overlaps(op['near_local'], solids))
    vw, median_far = view(W, hard, soft)
    report['view'] = vw
    report['soil_visibility'] = soil_visibility(hard, soft)
    report['parallax'] = parallax(median_far)
    report['light'] = light(W, hard, soft)
    report['daylight'] = {
        'interior sill': daylight_loss(hard, soft, (wb.U, .80, .40)),
        'room floor 1 m in': daylight_loss(hard, soft, (wb.U, .05, 1.0)),
        'armchair seat': daylight_loss(hard, soft, (-4.09, .45, 1.95)),
    }
    report['print_slot'] = print_slot(hard, soft)
    report['room'] = room(hard, soft)
    report['street'] = street(W, G, hard, soft)
    report['triangles'] = dict(box=len(hard.triangles), planting=len(soft.triangles),
                               total=len(hard.triangles)+len(soft.triangles))
    s = vw['standing at the window']
    report['summary'] = dict(
        masked_pct={k: v['masked_pct'] for k, v in vw.items()},
        near_green_pct_before_after={k: [v['near_green_pct_before'], v['near_green_pct_after']] for k, v in vw.items()},
        sky_pct_before={k: v['sky_pct_before'] for k, v in vw.items()},
        overlap_triangles=report['overlap_triangles'], triangles=report['triangles']['total'],
        parallax_deg=report['parallax']['relative_shift_deg'],
        daylight_hidden_pct={k: v['hidden_by_box_pct'] for k, v in report['daylight'].items()},
        seen_from_entrance=report['street']['seen_from_entrance_landing'])
    return report
