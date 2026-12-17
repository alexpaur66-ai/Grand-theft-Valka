"""RearView audit: what the saloon's interior mirror shows, from the pinned #311 eye.

    python3 -B unity/Tools/PlayerSaloon/RearView/rear_view.py            # print results
    python3 -B unity/Tools/PlayerSaloon/RearView/rear_view.py --check    # compare with results.json
    python3 -B unity/Tools/PlayerSaloon/RearView/rear_view.py --write    # refresh results.json
    python3 -B unity/Tools/PlayerSaloon/RearView/rear_view.py --views OUT.png   # offline mirror images

Needs NumPy and Shapely (the Fleet coach module), Pillow for --views and the
#311 head 4001b7a in the local clone (see pinned.py). Geometry only: no Unity
shaders, lighting or glass shader.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lens as L  # noqa: E402
import pinned  # noqa: E402

RESULTS = HERE / 'results.json'
ASPECTS = {'4:3': 4/3, '16:9': 16/9, '21:9': 21/9}
YAWS = (0, 10, 20, 30, 40)       # seat look-around, PragueGame clamps at +-40 degrees
GRID = (64, 20)                  # image rays per mirror (columns, rows)
FOLLOWER = dict(half_w=0.85, height=1.45, length=4.2)   # design box for a car behind
CAR_BEHIND_GAPS = (2.0, 5.0, 10.0, 20.0, 40.0)
WALL_GAP = 0.30                  # garage wall this far behind the rear bumper


def r(v, n=4):
    return round(float(v), n)


def head_mask(sc):
    """Triangles of #311's interior mirror (glass, case and stalk) in the assembled scene."""
    c = sc['tri'].mean(1)
    near = (np.abs(c[:, 0]) < .13) & (c[:, 1] > 1.23) & (c[:, 2] > .31) & (c[:, 2] < .40)
    return near & np.isin(sc['part'], ['cabin:Mirror', 'cabin:Trim'])


def classify_glass(sc):
    tri = sc['tri']
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    c = tri.mean(1)
    glass = sc['kind'] == 1
    back = glass & (c[:, 2] < -.6) & (np.abs(n[:, 2]) > .5)
    front = glass & (c[:, 2] > .3) & (np.abs(n[:, 2]) > .5)
    return glass, back, front


def mirror_rays(lens, cols=GRID[0], rows=GRID[1]):
    """Rays as the live camera samples them: from the virtual eye through the image grid,
    starting where they cross the glass plane."""
    f, rr, up = lens.basis()
    xs = (np.arange(cols) + .5)/cols*2 - 1
    ys = (np.arange(rows) + .5)/rows*2 - 1
    X, Y = np.meshgrid(xs, ys)
    d = f + rr*(X[..., None]*lens.tan_x) + up*(Y[..., None]*lens.tan_y)
    d = d.reshape(-1, 3)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    n = lens.normal
    t = ((lens.centre - lens.virtual_eye) @ n)/(d @ n)
    start = lens.virtual_eye + d*t[:, None]
    return start, d


def box_hit(o, d, lo, hi):
    """Slab test, distance or inf."""
    with np.errstate(divide='ignore', invalid='ignore'):
        t1 = (np.asarray(lo) - o)/d
        t2 = (np.asarray(hi) - o)/d
    tmin = np.nanmax(np.minimum(t1, t2), 1)
    tmax = np.nanmin(np.maximum(t1, t2), 1)
    ok = (tmax >= np.maximum(tmin, 0))
    return np.where(ok, np.maximum(tmin, 0), np.inf)


def trace(lens, sc, sc_scene, rear_bumper, far=110.0, obstacles=()):
    """Classify each image ray: cabin/body (opaque car part), outside through back or side glass,
    plus road distance behind the bumper and obstacle hits."""
    start, d = mirror_rays(lens)
    keep = ~head_mask(sc)
    tri = sc['tri'][keep]
    kind = sc['kind'][keep]
    glass, back, _ = classify_glass(dict(tri=tri, kind=kind))
    scene = sc_scene
    t_op, who_op = scene.first_hits(start, start + d*far, tri[~glass])
    t_gl, who_gl = scene.first_hits(start, start + d*far, tri[glass])
    back_idx = back[glass]
    t_op = t_op*far
    t_gl = t_gl*far
    through_back = np.isfinite(t_gl) & (t_gl < t_op) & back_idx[np.maximum(who_gl, 0)]
    through_glass = np.isfinite(t_gl) & (t_gl < t_op)
    # Opaque hits beyond the car's own extent are scenery, not car.
    hit = start + d*np.where(np.isfinite(t_op), t_op, 0)[:, None]
    inside_car = np.isfinite(t_op) & (hit[:, 2] > rear_bumper - .01) & (np.abs(hit[:, 0]) < 1.0) & (hit[:, 1] > .05)
    out = ~inside_car
    # Road: y = 0 behind the car.
    with np.errstate(divide='ignore'):
        tg = np.where(d[:, 1] < 0, -start[:, 1]/d[:, 1], np.inf)
    ground = out & np.isfinite(tg)
    gpt = start + d*np.where(ground, tg, 0)[:, None]
    behind = rear_bumper - gpt[:, 2]
    res = dict(rays=int(len(d)), car=r(inside_car.mean()), outside=r(out.mean()),
               outside_back_glass=r((out & through_back).mean()),
               outside_side_glass=r((out & through_glass & ~through_back).mean()),
               sky=r((out & ~ground).mean()))
    road = ground & (behind > 0)
    res['nearest_road_behind_bumper_m'] = r(behind[road].min(), 3) if road.any() else None
    # Width of the image 10 m behind the bumper on the road plane (outside rays only).
    if road.any():
        band = road & (np.abs(behind - 10) < 1.5)
        if band.any():
            res['road_width_at_10m'] = r(gpt[band, 0].max() - gpt[band, 0].min(), 2)
    hits = {}
    for name, (lo, hi) in obstacles:
        tb = box_hit(start, d, lo, hi)
        vis = out & np.isfinite(tb) & (tb < np.where(np.isfinite(t_op), t_op, np.inf)) & (tb < np.where(ground, tg, np.inf) + 1e-6)
        hits[name] = vis
    return res, hits, start, d


def seat_visibility(lens, sc, scene):
    """Share of the glass the driver sees: on screen at each aspect and yaw, and not hidden."""
    pts = lens.glass_grid()
    keep = ~head_mask(sc)
    eye = np.asarray(L.EYE)
    t, _ = scene.first_hits(eye, pts, sc['tri'][keep & (sc['kind'] != 1)])
    clear = ~np.isfinite(t)
    out = dict(unoccluded=r(clear.mean()))
    for name, a in ASPECTS.items():
        row = {}
        for yaw in YAWS:
            f, rr, up = scene.view_basis(yaw)
            dd = pts - eye
            z = dd @ f
            x = dd @ rr/z
            y = dd @ up/z
            t68 = math.tan(math.radians(34))
            on = (z > 0) & (np.abs(x) <= t68*a) & (np.abs(y) <= t68)
            row[str(yaw)] = r((on & clear).mean(), 3)
        out[name] = row
    return out


def head_points(lens):
    """Corners of #311's case and glass turned with the aimed glass about the glass centre."""
    n, u, v = lens.axes()
    c = lens.centre
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for back in (-(L.CASE['back'] - L.GLASS_Z_OFFSET), -(L.CASE['front'] - L.GLASS_Z_OFFSET)):
                # in #311 the case lies ahead of the glass (+Z), i.e. behind the silvering along -normal
                pts.append(c + u*L.CASE['half_w']*sx + v*L.CASE['half_h']*sy + n*back)
    return np.array(pts)


def head_clearance(lens, sc, scene):
    keep = ~head_mask(sc)
    tri = sc['tri'][keep]
    body = np.array([p.startswith('body:') for p in sc['part'][keep]])
    pts = head_points(lens)
    dmin_body = min(scene.point_triangle_distance(p, tri[body])[0].min() for p in pts)
    dmin_cabin = min(scene.point_triangle_distance(p, tri[~body])[0].min() for p in pts)
    # Stalk end to the case's back face centre.
    n, _, _ = lens.axes()
    back_centre = lens.centre - n*(L.CASE['front'] - L.GLASS_Z_OFFSET)
    stalk_gap = float(np.linalg.norm(back_centre - np.asarray(L.STALK_END)))
    return dict(case_to_body_m=r(dmin_body), case_to_cabin_m=r(dmin_cabin), stalk_end_to_case_back_m=r(stalk_gap))


def orientation(lens):
    """An object behind on the driver's left must appear on the left end of the glass as the
    driver sees it, through the projective UV mapping."""
    obj = np.array((-1.5, 0.9, -12.0))
    uv_obj = lens.uv(obj)
    grid = lens.glass_grid()
    uvs = lens.uv(grid)
    k = np.argmin(np.linalg.norm(uvs - uv_obj, axis=1))
    # Reflected ray from that glass point must pass the object.
    p = grid[k]
    d = lens.reflect(p - np.asarray(L.EYE))
    d /= np.linalg.norm(d)
    miss = np.linalg.norm(np.cross(obj - p, d))
    eye = np.asarray(L.EYE)
    # Driver's screen: left end has the smaller x along the driver's right axis.
    right_axis = np.array((1.0, 0, 0))
    glass_side = float((p - lens.centre) @ right_axis)
    grid_x = (grid - lens.centre) @ right_axis
    return dict(object=obj.tolist(), image_u=r(uv_obj[0]), glass_point_x=r(p[0]),
                appears_on_left_of_glass=bool(glass_side < 0),
                reflected_ray_miss_m=r(miss, 3), glass_cell_m=r(np.ptp(grid_x)/L.COLUMNS, 4),
                eye_side_ok=bool(((eye - lens.centre) @ lens.normal) > 0))


def uv_error_px(lens):
    """Largest error from affine UV interpolation on the 12 x 4 grid, in image pixels."""
    grid = lens.glass_grid().reshape(L.ROWS + 1, L.COLUMNS + 1, 3)
    uvs = lens.uv(grid.reshape(-1, 3)).reshape(L.ROWS + 1, L.COLUMNS + 1, 2)
    worst = 0.0
    for j in range(L.ROWS):
        for i in range(L.COLUMNS):
            for a, b in ((.5, .5), (.25, .75), (.75, .25)):
                p = grid[j, i]*(1 - a)*(1 - b) + grid[j, i + 1]*a*(1 - b) + grid[j + 1, i]*(1 - a)*b + grid[j + 1, i + 1]*a*b
                q = uvs[j, i]*(1 - a)*(1 - b) + uvs[j, i + 1]*a*(1 - b) + uvs[j + 1, i]*(1 - a)*b + uvs[j + 1, i + 1]*a*b
                e = (lens.uv(p) - q)*(lens.pixel_width, lens.pixel_height)
                worst = max(worst, float(np.abs(e).max()))
    return r(worst, 3)


def run():
    cabin, scene, _ = pinned.load()
    sc = scene.assemble()
    body = np.array([p.startswith('body:') for p in sc['part']])
    rear_bumper = float(sc['tri'][body].reshape(-1, 3)[:, 2].min())
    out = dict(pinned=dict(cabin_pr=311, cabin_head=pinned.COMMIT, body_sha256=pinned.BODY_SHA256,
                           eye=list(L.EYE), mirror_centre=list(L.MOUNT_CENTRE)),
               rear_bumper_z=r(rear_bumper, 3), aim=list(L.AIM))
    for name, lens in (('as_built', L.as_built()), ('aimed', L.aimed())):
        res, _, _, _ = trace(lens, sc, scene, rear_bumper)
        out[name] = dict(lens=lens.summary(), image=res, seat=seat_visibility(lens, sc, scene),
                         uv_error_px=uv_error_px(lens))
    aimed = L.aimed()
    out['aimed']['head_clearance'] = head_clearance(aimed, sc, scene)
    out['aimed']['orientation'] = orientation(aimed)
    # A car following in the same lane and one in the next lane on the driver's side,
    # and a garage wall: one trace, analytic boxes.
    obstacles = []
    for gap in CAR_BEHIND_GAPS:
        for lane, x in (('same_lane', 0.0), ('left_lane', -3.0)):
            z1 = rear_bumper - gap
            obstacles.append(((str(gap), lane), ((x - FOLLOWER['half_w'], 0.0, z1 - FOLLOWER['length']),
                                                 (x + FOLLOWER['half_w'], FOLLOWER['height'], z1))))
    wall_z = rear_bumper - WALL_GAP
    obstacles.append((('wall', ''), ((-3, 0, wall_z - .2), (3, 3, wall_z))))
    _, hits, _, _ = trace(aimed, sc, scene, rear_bumper, obstacles=obstacles)
    cols = GRID[0]
    follow = {}
    for (gap, lane), vis in hits.items():
        if gap == 'wall':
            continue
        u = (np.flatnonzero(vis) % cols + .5)/cols
        follow.setdefault(gap, {})[lane] = dict(image_share=r(vis.mean(), 3),
                                                mean_image_u=r(u.mean(), 3) if vis.any() else None)
    out['aimed']['car_behind'] = follow
    wall_depth = float(((np.array((0, 1.0, wall_z)) - aimed.virtual_eye) @ aimed.forward))
    out['aimed']['garage_wall'] = dict(gap_m=WALL_GAP, image_share=r(hits[('wall', '')].mean(), 3),
                                       camera_depth_m=r(wall_depth, 3), near_m=r(aimed.near, 4),
                                       beyond_near=bool(wall_depth > aimed.near))
    return out


def views(path):
    """Offline flat-shaded mirror images: as built, aimed with a car 8 m behind, aimed at a garage wall."""
    from PIL import Image, ImageDraw
    cabin, scene, raster = pinned.load()
    sc = scene.assemble()
    keep = ~head_mask(sc)
    body = np.array([p.startswith('body:') for p in sc['part']])
    rear_bumper = float(sc['tri'][body].reshape(-1, 3)[:, 2].min())

    def boxtris(lo, hi, rgb):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        c = np.array([[lo[0] if i & 1 == 0 else hi[0], lo[1] if i & 2 == 0 else hi[1], lo[2] if i & 4 == 0 else hi[2]]
                      for i in range(8)])
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        t = []
        for a, b, cc, dd in faces:
            t += [(c[a], c[b], c[cc]), (c[a], c[cc], c[dd])]
        return np.array(t), np.tile(rgb, (len(t), 1))

    def road():
        xs = np.linspace(-6, 6, 13)
        zs = np.linspace(rear_bumper - 60, rear_bumper + 2, 32)
        t, col = [], []
        for i in range(len(xs) - 1):
            for j in range(len(zs) - 1):
                a, b = (xs[i], 0, zs[j]), (xs[i + 1], 0, zs[j])
                c, d = (xs[i + 1], 0, zs[j + 1]), (xs[i], 0, zs[j + 1])
                shade = (95, 95, 98) if (i + j) % 2 else (110, 110, 112)
                if abs(xs[i] + .25) < .3 and j % 3 == 0:
                    shade = (220, 220, 210)
                t += [(a, b, c), (a, c, d)]
                col += [shade, shade]
        return np.array(t), np.array(col, float)

    panels = []
    scenes = [('as built (#311, glass facing straight back)', L.as_built(), 'car'),
              ('aimed, car following 8 m behind', L.aimed(), 'car'),
              ('aimed, garage wall 0.30 m behind', L.aimed(), 'wall')]
    for title, lens, extra in scenes:
        f, rr, up = lens.basis()
        W = 384
        H = lens.pixel_height
        cam = raster.Camera(lens.virtual_eye, f, rr, up, lens.vertical_fov, W, H, near=lens.near, far=120)
        rt, rc = road()
        if extra == 'car':
            z1 = rear_bumper - 8
            bt, bc = boxtris((-.85, .25, z1 - 4.2), (.85, 1.45, z1), (150, 40, 40))
        else:
            bt, bc = boxtris((-3, 0, rear_bumper - WALL_GAP - .2), (3, 3, rear_bumper - WALL_GAP), (170, 160, 140))
        opaque = keep & (sc['kind'] != 1)
        tri = np.concatenate([sc['tri'][opaque], rt, bt])
        col = np.concatenate([sc['col'][opaque], rc, bc])
        img, z, _ = raster.rasterize(cam, tri, col)
        sky = ~np.isfinite(z)
        img[sky] = (175, 195, 215)
        raster.blend_glass(cam, sc['tri'][keep & (sc['kind'] == 1)], sc['col'][keep & (sc['kind'] == 1)], img, z)
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
        canvas = Image.new('RGB', (W, H + 16), (30, 30, 30))
        canvas.paste(im, (0, 16))
        ImageDraw.Draw(canvas).text((4, 2), title, fill=(230, 230, 230))
        panels.append(canvas)
    Wt = max(p.width for p in panels)
    out = Image.new('RGB', (Wt, sum(p.height for p in panels) + 4*len(panels)), (20, 20, 20))
    y = 0
    for p in panels:
        out.paste(p, (0, y))
        y += p.height + 4
    out.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--views')
    a = ap.parse_args()
    if a.views:
        views(a.views)
        return 0
    res = run()
    text = json.dumps(res, indent=1) + '\n'
    if a.write:
        RESULTS.write_text(text)
    elif a.check:
        if RESULTS.read_text() != text:
            print('results.json is stale', file=sys.stderr)
            return 1
        print('results.json is current')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
