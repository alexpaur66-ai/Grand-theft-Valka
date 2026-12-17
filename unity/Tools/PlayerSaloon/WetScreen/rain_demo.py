"""Offline proof that the saloon blades clear the driver's sightline (tasks 428–430).

Uses the production rain mapping from PragueRainGlass.hlsl through the
existing Python port (unity/Tools/RainGlass/rainglass.py), with the saloon arc
constants from layout.json standing in for the crossover arc set, exactly as
the installed shader selects them when _PragueRainWipe.w is 2. The crank is the
same port of WiperDrive. Writes rain-demo.json and rain-demo.jpg (a flat-shaded
software render from the #311 eye, not a Unity frame).

    python3 -B unity/Tools/PlayerSaloon/WetScreen/rain_demo.py [--check] [--no-image]
"""
import argparse
from contextlib import contextmanager
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'RainGlass'))
import rainglass as rg  # noqa: E402
import wetscreen as ws  # noqa: E402

OUT_JSON = HERE / 'rain-demo.json'
OUT_JPG = HERE / 'rain-demo.jpg'
RAIN, HZ = .8, 60


@contextmanager
def saloon_constants(shader):
    """Swap the crossover arc set for the saloon one, as the shader branch does."""
    saved = dict(rg.C)
    for name, value in shader.items():
        rg.C[name.replace('RG_SALOON_', 'RG_CROSS_')] = float(value)
    try:
        yield
    finally:
        rg.C.clear()
        rg.C.update(saved)


def crank(seconds):
    w = rg.Wiper()
    states = []
    for i in range(int(seconds * HZ) + 1):
        t = i / HZ
        w.step(RAIN, t)
        start, prev = w.uniforms()
        states.append((t, w.sweep, start, prev))
    return states


def coverage(data, pane_cells, when, start, prev, stroke=1.18):
    with saloon_constants(data['shader']):
        drop, rim, run, film = rg.evaluate(pane_cells, RAIN, 0., when, start, prev, stroke, 0., crossover=True)
    return np.maximum(drop, run)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--no-image', action='store_true')
    a = ap.parse_args()
    data = json.loads(ws.LAYOUT.read_text(encoding='utf8'))
    grid = np.array(data['grid'])
    pane = ws.wc.Pane(grid)
    sx, ss = data['sightline']
    # Sightline patch, the same 0.5 x 0.24 m zone the fit requires the driver's arc to cover.
    xs = np.arange(sx - .25, sx + .25, .002) + .001
    sv = np.arange(ss - .12, ss + .12, .002) + .001
    patch = np.stack(np.meshgrid(xs, sv), -1).reshape(-1, 2)
    patch = patch[pane.edge_margin(*patch.T) > 0].astype(np.float32)
    states = crank(8.0)
    first = next(s for s in states if s[2] > -1000)
    # Control: the same patch after 6 s of rain with no blade (the crank starts at once in game).
    before = coverage(data, patch, 6., -1000., -1000.)
    # Just after the first full stroke (blade back at rest).
    after_t = first[2] + 1.18 + 1 / HZ
    after = coverage(data, patch, after_t, first[2], -1000.)
    # Steady rain: every frame of the last 4 s, mean wet share in the patch vs unswept glass.
    top = pane.coords(pane.grid[-1, -1])[1]
    cells = ws.wc.raster(pane).astype(np.float32)
    L = data['layout']
    unswept = ~(ws.wc.swept(cells, L['driver'], L['driverLimit'], L['hinge'], L['half']) |
                ws.wc.swept(cells, L['passenger'], L['passengerLimit'], L['hinge'], L['half']))
    steady_patch, steady_unswept = [], []
    for t, sweep, start, prev in states[::6]:
        if t < 4:
            continue
        steady_patch.append(float((coverage(data, patch, t, start, prev) > .05).mean()))
        steady_unswept.append(float((coverage(data, cells[unswept], t, start, prev) > .05).mean()))
    with saloon_constants(data['shader']):
        dry_out = rg.evaluate(patch, 0., 0., 5., first[2], -1000., 1.18, 0., crossover=True)
    result = dict(rain=RAIN, rate_hz=HZ, first_stroke_s=round(first[2], 4),
                  patch_cells=int(len(patch)),
                  wet_share_no_wiper_6s=round(float((before > .05).mean()), 4),
                  wet_share_after_first_stroke=round(float((after > .05).mean()), 4),
                  steady_wet_share_sightline_mean=round(float(np.mean(steady_patch)), 4),
                  steady_wet_share_unswept_glass_mean=round(float(np.mean(steady_unswept)), 4),
                  dry_rain_zero_all_zero=bool(all(float(np.abs(o).max()) == 0 for o in dry_out)),
                  note='Python port of PragueRainGlass.hlsl; saloon arc constants substituted for the crossover set.')
    text = json.dumps(result, indent=1) + '\n'
    if a.check:
        if not OUT_JSON.is_file() or OUT_JSON.read_text(encoding='utf8') != text:
            sys.exit('rain-demo.json is stale. Run rain_demo.py')
        print('rain-demo.json is current')
        return
    OUT_JSON.write_text(text, encoding='utf8')
    print(text)
    if not a.no_image:
        render(data, pane, first)


def render(data, pane, first, w=256, h=144):
    from PIL import Image
    cw, cb, scene = ws.pinned.load()
    body, door = cw.build('pine')
    batches = body + cw.door_world(door, 0)
    asm = scene.assemble(wheel_deg=0, include_body=False)
    cab = asm['tri'][asm['kind'] != 1]
    eye = np.array(data['pinned']['eye'])
    L = data['layout']
    panels = []
    for label, when, start, prev, sweep in (('no wiper, 6 s', 6., -1000., -1000., 0.),
                                            ('mid stroke', first[2] + .59, first[2], -1000., 1.),
                                            ('after first stroke', first[2] + 1.2, first[2], -1000., 0.)):
        wtri = []
        for driver in (True, False):
            a = ws.wc.arm(pane, L, driver, sweep)
            for (P, N, I, C), piv, rot in ((ws.wc.spindle_parts(L), a['pivot'], a['spindle']),
                                          (ws.wc.blade_parts(L), a['hinge'], a['blade'])):
                wtri.append(ws.wc.transform(P, piv, rot)[I.reshape(-1, 3)])
        occ = np.concatenate([ws.tris(batches, ws.OPAQUE), cab] + wtri)
        c = occ.mean(1) - eye
        keep = (c[:, 2] > .05) & (np.abs(c[:, 0]) < 1.6 * c[:, 2] + .3) & (np.abs(c[:, 1]) < 1.0 * c[:, 2] + .3)
        occ = occ[keep]
        g = pane.grid
        gt = np.concatenate([np.stack((g[j, k], g[j, k + 1], g[j + 1, k + 1]))[None] for j in range(len(g) - 1)
                             for k in range(g.shape[1] - 1)] +
                            [np.stack((g[j, k], g[j + 1, k + 1], g[j + 1, k]))[None] for j in range(len(g) - 1)
                             for k in range(g.shape[1] - 1)])
        tan = math.tan(math.radians(68 / 2))
        jj, ii = np.mgrid[0:h, 0:w]
        cx = ((ii + .5) / w * 2 - 1) * tan * w / h
        cy = (1 - (jj + .5) / h * 2) * tan
        pd = math.radians(data['pinned']['eye_down_deg'])
        dirs = np.stack((cx, cy * math.cos(pd) - math.sin(pd), cy * math.sin(pd) + math.cos(pd)), -1).reshape(-1, 3)
        dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
        targets = eye + dirs * 4
        to, wo = scene.first_hits(eye, targets, occ)
        tg, _ = scene.first_hits(eye, targets, gt)
        img = np.zeros((len(dirs), 3))
        sky = np.array([170, 178, 186.]) - 60 * np.clip(dirs[:, 1:2], 0, 1)
        road = np.array([78, 80, 82.])
        img[:] = np.where(dirs[:, 1:2] > -.06, sky, road)
        glass = np.isfinite(tg) & (tg < to)
        hit = eye + dirs[glass] * (tg[glass, None] * 4)
        x, s = pane.coords(hit)
        q = np.stack((x, s), 1).astype(np.float32)
        with saloon_constants(data['shader']):
            win = img[glass]
            dr, ri, ru, fi = rg.evaluate(q, RAIN, 0., when, start, prev, 1.18, 0., crossover=True)
        water = np.maximum(dr, ru)[:, None]
        body_c = np.array([.094, .129, .169]) * 255
        win = win * (1 - water * .55) + (body_c + win * .35) * water * .55
        win = win + np.array([.898, .957, .980]) * 255 * ri[:, None] * .45
        img[glass] = win * .92
        solid = np.isfinite(to) & ~(glass)
        img[solid] = np.array([34, 36, 38.]) + 25 * (wo[solid] % 3)[:, None]
        panels.append(np.clip(img.reshape(h, w, 3), 0, 255).astype(np.uint8))
    sheet = np.concatenate(panels, 1)
    Image.fromarray(sheet).save(OUT_JPG, quality=82)
    print('wrote', OUT_JPG, sheet.shape)


if __name__ == '__main__':
    main()
