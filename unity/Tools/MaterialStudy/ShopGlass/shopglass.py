"""Shop glass study for one Anděl storefront (tasks 356–358).

A numpy copy of today's glass branch in PragueSurface.shader (_Mode 2) and of
the proposed ShopGlass.hlsl, compared over a sweep of view angles and four
lighting cases. Writes results.json next to this file.

    python3 -I unity/Tools/MaterialStudy/ShopGlass/shopglass.py          # rewrite results.json
    python3 -I unity/Tools/MaterialStudy/ShopGlass/shopglass.py --check  # exit 1 if stale

Needs numpy and Pillow (to read the existing AndelGlass.jpg atlas). No network,
no Unity. Scene luminances are stated assumptions, not game captures.
"""
import gzip
import json
import math
import re
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RES = ROOT / 'unity/Assets/PragueDrive/Resources'
HLSL = (HERE / 'ShopGlass.hlsl').read_text(encoding='utf-8')
LUM = np.array([.2126, .7152, .0722])


def const(name):
    m = re.search(r'\b%s\s*=\s*(float2\([^)]*\)|\{[^}]*\}|[-0-9.]+)' % re.escape(name), HLSL)
    if not m:
        raise KeyError(name)
    text = m.group(1)
    if text.startswith('float2('):
        return tuple(float(x) for x in text[7:-1].split(','))
    if text.startswith('{'):
        return tuple(float(x) for x in text.strip('{} ').split(','))
    return float(text)


ORIGIN = np.array(const('ShopGlassOrigin'))
ALONG = np.array(const('ShopGlassAlong'))
OUT = np.array(const('ShopGlassOut'))
LENGTH = const('ShopGlassLength')
JAMBS = np.array(const('ShopGlassJambs[6]'))
BAR = const('ShopGlassBar')
DOOR = (const('ShopGlassDoor0'), const('ShopGlassDoor1'))
KICK, HEADER, HEAD = const('ShopGlassKick'), const('ShopGlassHeader'), const('ShopGlassHead')
TRANSOM = (const('ShopGlassTransom0'), const('ShopGlassTransom1'))
GASKET, STREAK = const('ShopGlassGasket'), const('ShopGlassStreak')
BODY = np.array([.972, .984, .978])


def batches(names):
    out = {}
    with gzip.open(RES / 'Architecture/Andel.bytes', 'rb') as f:
        magic, length = struct.unpack('<4sI', f.read(8))
        assert magic == b'PD01'
        for b in json.loads(f.read(length))['batches']:
            n = b['nv']
            stride = 24 + 8 * b['hasUV'] + 4 * b['hasColor']
            key = next((k for k in names if b['name'].startswith(k)), None)
            if key is None:
                f.seek(stride * n + 4 * b['ni'], 1)
                continue
            pos = np.frombuffer(f.read(12 * n), '<f4').reshape(n, 3)
            nor = np.frombuffer(f.read(12 * n), '<f4').reshape(n, 3)
            uv = np.frombuffer(f.read(8 * n), '<f4').reshape(n, 2) if b['hasUV'] else None
            col = np.frombuffer(f.read(4 * n), 'u1').reshape(n, 4) if b['hasColor'] else None
            f.read(4 * b['ni'])
            out[key] = dict(pos=pos, nor=nor, uv=uv, col=col, info=b)
    return out


def inside(p):
    q = p[..., [0, 2]] - ORIGIN
    u, d = q @ ALONG, q @ OUT
    return (np.abs(d) < .03) & (u > 0) & (u < LENGTH) & (p[..., 1] > .15) & (p[..., 1] < 4.40)


def srgb_to_linear(c):
    c = c / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def atlas_mean(v0, v1):
    im = np.asarray(Image.open(RES / 'Architecture/AndelGlass.jpg').convert('RGB'))
    h = im.shape[0]
    rows = im[int((1 - v1) * h):int(math.ceil((1 - v0) * h))]
    return srgb_to_linear(rows.reshape(-1, 3).astype(np.float64)).mean(0)


def today(c, paint_rgb, opacity):
    """Today's glass branch: returns (env weight, painted add, transmission), luminance."""
    g = (1 - c) ** 4
    alpha = np.clip(opacity * (1.30 + .88 * g), 0, 1)
    tint = np.array([.65, .81, .94]) @ LUM
    env_w = alpha * tint * (.33 + 1.08 * g)
    painted = alpha * .21 * (paint_rgb @ LUM)
    return env_w, painted, 1 - alpha


def proposed(c, streak=0.0):
    r = .04 + .96 * (1 - c) ** 5
    mirror = 2 * r / (1 + r)
    cos_t = np.sqrt(1 - (1 - c * c) / 2.25)
    body = (BODY[None, :] ** (1 / np.maximum(cos_t, .2))[:, None]) @ LUM
    through = (1 - mirror) * body * (1 - .06 * streak)
    haze = .022 * streak
    return mirror + haze, 0 * c, through


def hashf(x):
    v = np.sin(x * 12.9898) * 43758.5453
    return v - np.floor(v)  # HLSL frac


def frame_distance(u, y):
    jamb = np.min(np.abs(u[..., None] - JAMBS) - BAR, axis=-1)
    door = (u > DOOR[0]) & (u < DOOR[1])
    rail = np.minimum(np.abs(y - HEAD), np.where(door, np.abs(y - HEADER), np.abs(y - KICK)))
    rail = np.minimum(rail, np.maximum(TRANSOM[0] - y, y - TRANSOM[1]))
    return jamb, np.maximum(np.minimum(jamb, rail), 0)


def gasket_cover(edge, foot):
    return np.clip((GASKET - edge) / foot + .5, 0, 1) * np.clip(2 * GASKET / foot, 0, 1)


def streak_field(u, y, jamb, foot, weather=0):
    column = np.floor(u * 180)
    mark = (hashf(column) >= .66) * (.5 + .5 * hashf(column + 17.0))
    mark = mark + (.17 - mark) * np.clip(foot / .0055, 0, 1)
    near = 1 - smoothstep(0, STREAK, np.maximum(jamb, 0))
    low = .35 + .65 * (1 - np.clip((y - .5) / 2.4, 0, 1))
    return mark * near * low * (1.6 if weather == 1 else 1.0)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# Assumed scene luminances in the shader's linear units (not captures).
# env: what the pane mirrors (street probe stand-in); display: retail
# displays behind the pane as drawn (_Finish 13).
SCENES = {
    'day': dict(env=.30, display=.12, weather=0),
    'dusk': dict(env=.035, display=.30, weather=2),
    'rain': dict(env=.20, display=.10, weather=1),
    'night': dict(env=.008, display=.30, weather=3),
}


def study():
    b = batches(['Shop glass', 'Shop aluminium', 'Shop painted steel'])
    glass = b['Shop glass']
    quads = glass['pos'].reshape(-1, 4, 3)
    # 9 x 9 interior samples per quad (bilinear), so shared corner vertices
    # cannot hide an overlap.
    s = np.linspace(.001, .999, 9)
    A, B = np.meshgrid(s, s)
    w = np.stack([(1 - A) * (1 - B), A * (1 - B), A * B, (1 - A) * B], -1).reshape(-1, 4)
    samples = np.einsum('sk,qkd->qsd', w, quads)
    hit = inside(samples).all(axis=1)
    centres_inside = inside(quads.mean(axis=1))
    col = glass['col'].reshape(-1, 4, 4)[:, 0]
    target = int(np.flatnonzero(hit)[0])
    uv = glass['uv'].reshape(-1, 4, 2)[target]
    paint = col[target, :3] / 255.0 * atlas_mean(uv[:, 1].min(), uv[:, 1].max())
    # Production tags these vertices with 55. Recreate the original opacity
    # for the study comparison while still reading the current pane geometry.
    alpha = col[target, 3]
    opacity = (54 if alpha == 55 else alpha) / 255.0

    # Frame bars actually baked in front of this pane.
    alu = b['Shop aluminium']['pos']
    q = alu[:, [0, 2]] - ORIGIN
    near_plane = (np.abs(q @ OUT) < .2) & (q @ ALONG > -.1) & (q @ ALONG < LENGTH + .1)
    tall = near_plane & (alu[:, 1] > 4.2)
    bar_u = np.unique(np.round(q[tall] @ ALONG, 3))

    deg = np.arange(0, 90, 5.0)
    c = np.cos(np.radians(deg))
    env_t, paint_t, t_t = today(c, paint, opacity)
    env_p, paint_p, t_p = proposed(c)
    sweep = [dict(angle=float(a), today_reflect=round(float(e), 4), today_painted=round(float(p), 4),
                  today_transmit=round(float(t), 4), new_reflect=round(float(e2), 4),
                  new_transmit=round(float(t2), 4))
             for a, e, p, t, e2, t2 in zip(deg, env_t, paint_t, t_t, env_p, t_p)]

    scenes = {}
    for name, s in SCENES.items():
        row = {}
        for a in (0, 35, 60, 75):
            i = int(a / 5)
            veil_t = env_t[i] * s['env'] + paint_t[i]
            veil_p = env_p[i] * s['env']
            sig_t, sig_p = t_t[i] * s['display'], t_p[i] * s['display']
            row[str(a)] = dict(today_ratio=round(float(sig_t / veil_t), 3), new_ratio=round(float(sig_p / veil_p), 3),
                               today_painted_share=round(float(paint_t[i] / veil_t), 3))
        scenes[name] = row

    # Gasket and streak over the pane, at 1 mm sampling.
    u = np.arange(0, LENGTH, .001)
    y = np.arange(.2, 4.34, .001)
    U, Y = np.meshgrid(u, y[::10])
    jamb, edge = frame_distance(U, Y)
    open_glass = (edge > 0) | (jamb > 0)
    pane = (jamb > 0) & (edge > 0)
    gasket = {}
    for d in (1, 3, 10, 25):
        foot = d * 2 * math.tan(math.radians(30)) / 1080
        cov = gasket_cover(edge, foot)
        line_px = 2 * GASKET / foot
        gasket[str(d)] = dict(pixel_footprint_mm=round(foot * 1000, 2), line_width_px=round(line_px, 2),
                              pane_area_mean_cover=round(float(cov[pane].mean()), 5))
    streak = {}
    for d in (1, 10):
        foot = d * 2 * math.tan(math.radians(30)) / 1080
        s = streak_field(U, Y, jamb, foot)
        streak[str(d)] = dict(band_share=round(float((s[pane] > 0).mean()), 4),
                              mean=round(float(s[pane].mean()), 4), max=round(float(s[pane].max()), 4))
    # Flicker check: the gasket cover mean over 16 sub-pixel shifts of a far view.
    foot = 25 * 2 * math.tan(math.radians(30)) / 1080
    shifts = []
    for k in range(16):
        us = np.arange(k * foot / 16, LENGTH, foot)
        j, e = frame_distance(us, np.full_like(us, 1.5))
        shifts.append(gasket_cover(e, foot).mean())
    flicker = float(np.std(shifts) / max(np.mean(shifts), 1e-9))

    return dict(
        storefront=dict(quad=target, other_quads=int(len(quads) - 1),
                        others_touching_box=int(inside(np.delete(samples, target, axis=0)).any(axis=1).sum()),
                        target_samples_inside=int(inside(samples[target]).sum()), samples_per_quad=81,
                        centre_inside=bool(centres_inside[target]), vertex_alpha=round(float(opacity), 4),
                        paint_linear=[round(float(x), 4) for x in paint],
                        baked_tall_bar_u=[float(x) for x in bar_u]),
        sweep=sweep, scenes=scenes, gasket=gasket, streak=streak,
        far_gasket_flicker=round(flicker, 4),
        cost=dict(texture_fetches=0, extra_passes=0, extra_cameras=0, render_targets=0,
                  other_glass_pixels='one fwidth and one box test, then unchanged',
                  storefront_pixels='6-step unrolled bar loop, 2 sin hashes, pow5, sqrt, half3 pow, one divide'))


def main():
    out = HERE / 'results.json'
    text = json.dumps(study(), indent=1, ensure_ascii=False) + '\n'
    if '--check' in sys.argv:
        if not out.exists() or out.read_text(encoding='utf-8') != text:
            print('results.json is stale')
            return 1
        print('results.json is current')
        return 0
    out.write_text(text, encoding='utf-8')
    print(text[:2000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
