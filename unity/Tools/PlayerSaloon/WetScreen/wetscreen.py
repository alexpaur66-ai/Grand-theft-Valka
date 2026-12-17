"""Saloon windscreen, wipers and wet seat screen (tasks 428–430).

Fits two tandem wiper linkages to the real #308 windscreen and writes:
  layout.json        fit, coverage, clearances and seat-view results
  SaloonWipers.cs    mount poses for 101 sweep samples (System.Numerics)
  SaloonWet.bytes    PD01 pack: spindleL/R, bladeL/R in their own pivot
                     frames, and a seat-only wet screen with pane (x, s) UV0

The glass is the CitySaloon windscreen built by Coachwork at #308 (pinned in
pinned.py). The fitting, part shapes and seat-view sampling reuse the
crossover tools in unity/Tools/PlayerCar/WetCabin, unchanged. The crank is the
shared WiperDrive; the glass shader is PragueRainGlass.hlsl with a third arc
set (see install.py). Frame: metres, +X right, +Y up, +Z forward, origin on
the road midway between the axles. Linkage values are design values chosen
by a deterministic search, not measurements of any real car.

    python3 -B unity/Tools/PlayerSaloon/WetScreen/wetscreen.py           # rewrite outputs
    python3 -B unity/Tools/PlayerSaloon/WetScreen/wetscreen.py --check   # outputs are current
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(TOOLS / 'PlayerCar/WetCabin'))
sys.path.insert(0, str(TOOLS / 'PlayerCar'))
sys.path.insert(0, str(TOOLS / 'Smichov'))
import pinned  # noqa: E402
import wetcabin as wc  # noqa: E402  crossover fit, parts and seat-view helpers

LAYOUT = HERE / 'layout.json'
CSHARP = HERE / 'SaloonWipers.cs'
PACK = HERE / 'SaloonWet.bytes'
SAMPLES = wc.SAMPLES
OPAQUE = ('Paint', 'Inserts', 'doorFL', 'doorFLTrim')
GLASS_V = (.035, .15, .32, .5, .68, .85, .965)   # windscreen glass rows in city_saloon.greenhouse


def windscreen(cs):
    """The CitySaloon windscreen glass as a rows x 13 grid, bottom row first.

    Rebuilt from the same formulas as Saloon.greenhouse; check_grid() proves
    every vertex is in the built Glass batch."""
    rows = []
    for v in GLASS_V:
        z = cs.mix(cs.COWL_Z, cs.SCREEN_TOP_Z, v)
        yb = float(cs.belt(z))
        y = cs.mix(yb, cs.ROOF, v)
        x = cs.mix(float(cs.side_x(z, yb)), cs.ROOF_W, v)
        c = cs.mix(.02, .030, v)
        rows.append([(u * x, y + c * (1 - u * u), z + .025 * (1 - u * u) * math.sin(math.pi * v))
                     for u in np.linspace(-1, 1, 13)])
    return np.array(rows)


def check_grid(grid, glass):
    p = np.asarray(glass['positions'], float)
    d = np.array([np.linalg.norm(p - q, axis=1).min() for q in grid.reshape(-1, 3)])
    return float(d.max())


def view(cb):
    """Seat camera from #311 and the shared CabinLook limits."""
    look = (wc.pc.ASSETS / 'Cabin/CabinLook.cs').read_text(encoding='utf8')
    fov, = wc.pc._floats(look, r'FieldOfView = ([\d.]+)f')
    pitch = wc.pc._floats(look, r'Pitch - \(mouseY - y\) \* scale, (-?[\d.]+)f, (-?[\d.]+)f\)')
    yaw, = wc.pc._floats(look, r'Math\.Min\((\d+), 90 -')
    return dict(eye=list(cb.EYE), down=cb.EYE_PITCH, fov=fov, pitch=pitch, yaw=yaw,
                rim=540.0, vfov311=cb.VFOV)


def tris(batches, names):
    return np.concatenate([np.asarray(b['positions'], float)[np.asarray(b['indices']).reshape(-1, 3)]
                           for b in batches if b['name'] in names])


def pose_points(pane, layout, driver, sweep):
    a = wc.arm(pane, layout, driver, sweep)
    s = wc.transform(wc.spindle_parts(layout)[0], a['pivot'], a['spindle'])
    b = wc.transform(wc.blade_parts(layout)[0], a['hinge'], a['blade'])
    return a, s, b


def clearances(pane, layout, body, scene, cabin_tris, eye):
    """Full sweep of both linkages against glass, cowl, header, pillars, cabin and eye."""
    opaque = tris(body, OPAQUE)
    near = opaque[(opaque[:, :, 2].max(1) > .15) & (opaque[:, :, 1].max(1) > .80)]
    centre = near.mean(1)
    region = np.where(centre[:, 1] < .93, 'cowl', np.where(centre[:, 1] > 1.33, 'header', 'pillar'))
    out = dict(cowl=9., header=9., pillar=9., cabin=9., eye=9., under_glass=0, lip_hover_max=0.,
               lip_cut_max=0., linkage_gap_min=9.)
    sweeps = np.linspace(0, 1, SAMPLES)
    for driver in (True, False):
        for sw in sweeps:
            a, s, b = pose_points(pane, layout, driver, sw)
            # The rubber socket (first 8+8 ring vertices) sits on the cowl by design.
            pts = np.concatenate([s[32:], b])
            x, sc = pane.coords(pts)
            surf, u, v = pane.point(x, sc)
            off = (pts - surf) @ pane.out
            inside = (np.abs(u) < .999) & (v > .001) & (v < len(pane.grid) - 1.001)
            out['under_glass'] += int(((off < -1e-4) & inside).sum())
            for key in ('cowl', 'header', 'pillar'):
                t = near[region == key]
                for p in pts[::3]:
                    out[key] = min(out[key], float(scene.point_triangle_distance(p, t)[0].min()))
            # Lip line (blade local z = 0) against the glass under it.
            k = np.linspace(-1, 1, 21)[:, None]
            lip = a['hinge'] + a['blade'][:, 1] * layout['half'] * k
            lx, ls = pane.coords(lip)
            gap = (lip - pane.point(lx, ls)[0]) @ pane.out
            out['lip_hover_max'] = max(out['lip_hover_max'], float(gap.max()))
            out['lip_cut_max'] = max(out['lip_cut_max'], float(-gap.min()))
            out['eye'] = min(out['eye'], float(np.linalg.norm(pts - eye, axis=1).min()))
            sub = pts[::5]
            d = np.linalg.norm(cabin_tris.reshape(-1, 3)[None] - sub[:, None], axis=2).min()
            out['cabin'] = min(out['cabin'], float(d))
    p, a0, a1, _ = wc.blade_ends(layout['driver'], sweeps, layout['driverLimit'], layout['hinge'], layout['half'])
    q, b0, b1, _ = wc.blade_ends(layout['passenger'], sweeps, layout['passengerLimit'], layout['hinge'], layout['half'])
    out['linkage_gap_min'] = float(wc.segment_gap(np.broadcast_to(p, a1.shape), a1,
                                                  np.broadcast_to(q, b1.shape), b1).min())
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in out.items()}


def seat_view(pane, layout, v, sight, occluder, wheel_at, scene):
    """Share of the visible glass that a blade sweeps, over CabinLook and wheel poses."""
    eye = np.array(v['eye'])
    top = pane.coords(pane.grid[-1, -1])[1]
    xs = np.arange(-pane.half.max(), pane.half.max(), .02) + .01
    ss = np.arange(0, top, .02) + .01
    cells = np.stack(np.meshgrid(xs, ss), -1).reshape(-1, 2)
    cells = cells[pane.edge_margin(*cells.T) > .005]
    points = pane.point(cells[:, 0], cells[:, 1])[0] - pane.out * .002

    def hidden(targets, tri):
        t, _ = scene.first_hits(eye, targets, tri)
        return np.isfinite(t)

    fixed = hidden(points, occluder)
    sweep = (wc.swept(cells, layout['driver'], layout['driverLimit'], layout['hinge'], layout['half']) |
             wc.swept(cells, layout['passenger'], layout['passengerLimit'], layout['hinge'], layout['half']))
    sight_pt = pane.point(sight[0], sight[1])[0] - pane.out * .002
    rows, sight_clear = [], True
    rims = np.arange(-540, 541, 135.)
    for aspect, name in ((16 / 9, '16:9'), (4 / 3, '4:3'), (21 / 9, '21:9')):
        half_w = aspect * math.tan(math.radians(v['fov'] / 2))
        limit = min(v['yaw'], 90 - math.degrees(math.atan(half_w)))
        for rim in rims:
            wheel = wheel_at(rim)
            free = ~fixed & ~hidden(points, wheel)
            sight_clear &= not hidden(sight_pt[None], np.concatenate([occluder, wheel]))[0]
            for yaw in (-limit, 0, limit):
                for pitch in v['pitch']:
                    seen = free & wc.in_view(eye, points, v, yaw, pitch, aspect)
                    rows.append(dict(aspect=name, rim=float(rim), yaw=round(float(yaw), 2), pitch=pitch,
                                     glassSeen=int(seen.sum()),
                                     sweptShare=round(float(sweep[seen].mean()) if seen.any() else 0, 4)))
    shares = [r['sweptShare'] for r in rows]
    worst = min(rows, key=lambda r: r['sweptShare'])
    return dict(rims=[float(r) for r in rims], sightlineClear=bool(sight_clear),
                sweptShareMin=min(shares), sweptShareMax=max(shares), worstPose=worst, poses=len(rows))


def parked_hidden(pane, layout, occluder, scene, eye):
    pts = np.concatenate([np.concatenate(pose_points(pane, layout, d, 0)[1:]) for d in (True, False)])
    t, _ = scene.first_hits(eye, pts, occluder)
    return round(float(np.isfinite(t).mean()), 4)


def sightline(pane, eye, down):
    a = math.radians(down)
    d = np.array([0, -math.sin(a), math.cos(a)])
    g = pane.grid
    tri = np.concatenate([np.stack((g[j, k], g[j, k + 1], g[j + 1, k + 1]), 0)[None] for j in range(len(g) - 1)
                          for k in range(g.shape[1] - 1)] +
                         [np.stack((g[j, k], g[j + 1, k + 1], g[j + 1, k]), 0)[None] for j in range(len(g) - 1)
                          for k in range(g.shape[1] - 1)])
    t = wc.pc.first_hit(np.array(eye), d, tri)
    return np.array(pane.coords(np.array(eye) + t * d)), t


def build():
    cw, cb, scene = pinned.load()
    cs = cw.cs
    body, door = cw.build('pine')
    batches = body + cw.door_world(door, 0)
    grid = windscreen(cs)
    glass = next(b for b in body if b['name'] == 'Glass')
    grid_error = check_grid(grid, glass)
    pane = wc.Pane(grid)
    v = view(cb)
    sight, sight_dist = sightline(pane, v['eye'], v['down'])
    layout = wc.fit(pane, sight)
    cells = wc.raster(pane)
    dsw = wc.swept(cells, layout['driver'], layout['driverLimit'], layout['hinge'], layout['half'])
    psw = wc.swept(cells, layout['passenger'], layout['passengerLimit'], layout['hinge'], layout['half'])
    asm = scene.assemble(wheel_deg=0, include_body=False)
    keep = (asm['kind'] != 1) & (asm['part'] != 'cabin:wheel')
    cabin_static = asm['tri'][keep]
    cabin_all = asm['tri'][asm['kind'] != 1]

    def wheel_at(rim):
        a = scene.assemble(wheel_deg=rim, include_body=False)
        return a['tri'][a['part'] == 'cabin:wheel']

    occluder = np.concatenate([tris(batches, OPAQUE), cabin_static])
    eye = np.array(v['eye'])
    mounts = {}
    for driver, side in ((True, 'L'), (False, 'R')):
        rows = []
        for sw in (0, .5, 1):
            a = wc.arm(pane, layout, driver, sw)
            rows.append(dict(sweep=sw, pivot=np.round(a['pivot'], 5).tolist(),
                             hinge=np.round(a['hinge'], 5).tolist(), lift=round(a['lift'], 4)))
        mounts[side] = rows
    shader = dict(RG_SALOON_HEIGHT=wc.PIVOT_S, RG_SALOON_DRIVER=layout['driver'],
                  RG_SALOON_PASSENGER=layout['passenger'],
                  RG_SALOON_INNER=round(layout['hinge'] - layout['half'], 4),
                  RG_SALOON_OUTER=round(layout['hinge'] + layout['half'], 4),
                  RG_SALOON_LIMIT_DRIVER=round(math.radians(layout['driverLimit']), 7),
                  RG_SALOON_LIMIT_PASSENGER=round(math.radians(layout['passengerLimit']), 7))
    data = dict(
        pinned=dict(coachwork_pr=308, coachwork=pinned.COACHWORK, contract_version=cw.CONTRACT['version'],
                    cabin_pr=311, cabin=pinned.CABIN, eye=v['eye'], eye_down_deg=v['down']),
        source='CitySaloon windscreen glass rows (city_saloon.py greenhouse) as built by Coachwork at #308',
        grid_max_error_m=round(grid_error, 7),
        grid=np.round(grid, 5).tolist(),
        up=np.round(pane.up, 6).tolist(), out=np.round(pane.out, 6).tolist(),
        origin=np.round(pane.origin, 5).tolist(), pivotS=wc.PIVOT_S,
        sightline=np.round(sight, 4).tolist(), sightline_eye_to_glass_m=round(float(sight_dist), 4),
        layout=layout, shader=shader,
        coverage=dict(driver=round(float(dsw.mean()), 4), passenger=round(float(psw.mean()), 4),
                      union=round(float((dsw | psw).mean()), 4),
                      paneArea=round(len(cells) * wc.CELL * wc.CELL, 4)),
        mounts=mounts,
        clearance=clearances(pane, layout, batches, scene, cabin_all, eye),
        parkedHidden=parked_hidden(pane, layout, occluder, scene, eye),
        seat=seat_view(pane, layout, v, sight, occluder, wheel_at, scene),
        look=dict(fov=v['fov'], pitch=v['pitch'], yawCap=v['yaw'], vfov311=v['vfov311']))
    return data, pane


def csharp(pane, layout):
    code = wc.csharp(pane, layout)
    code = code.replace('// Generated by unity/Tools/PlayerCar/WetCabin/wetcabin.py from Crossover.bytes.',
                        '// Generated by unity/Tools/PlayerSaloon/WetScreen/wetscreen.py from the #308 windscreen.')
    code = code.replace('crossover body frame', 'saloon body frame').replace('crossover glass', 'saloon glass')
    return code.replace('static class CrossoverWipers', 'static class SaloonWipers')


def pack_batches(pane, layout):
    return wc.batches(pane, layout)


def write_pack(path, pane, layout):
    import geometry
    geometry.write_pack(path, pack_batches(pane, layout))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    data, pane = build()
    text = json.dumps(data, indent=1) + '\n'
    code = csharp(pane, data['layout'])
    tmp = Path('/tmp/saloon-wet-check.bytes')
    write_pack(tmp, pane, data['layout'])
    if args.check:
        bad = [p.name for p, body in ((LAYOUT, text.encode()), (CSHARP, code.encode()), (PACK, tmp.read_bytes()))
               if not p.is_file() or p.read_bytes() != body]
        if bad:
            sys.exit(', '.join(bad) + ' stale. Run unity/Tools/PlayerSaloon/WetScreen/wetscreen.py')
        print('layout.json, SaloonWipers.cs and SaloonWet.bytes are current')
        return
    LAYOUT.write_text(text, encoding='utf8')
    CSHARP.write_text(code, encoding='utf8')
    PACK.write_bytes(tmp.read_bytes())
    print(json.dumps(data['layout']), json.dumps(data['coverage']))
    print(json.dumps(data['clearance']))
    print(json.dumps({k: data['seat'][k] for k in ('sightlineClear', 'sweptShareMin', 'sweptShareMax', 'poses')}),
          'parkedHidden', data['parkedHidden'])


if __name__ == '__main__':
    main()
