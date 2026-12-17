"""Offline mirror and checks for PragueRainGlass.hlsl.

The shader include lives in Assets/PragueDrive/Resources/Shaders. The
constants are read from that file, so the mirror and the shader
share one source of numbers. Arithmetic runs in float32 like the GPU.

    python3 -I unity/Tools/RainGlass/rainglass.py --check
    python3 -I unity/Tools/RainGlass/rainglass.py --preview /tmp/rain.png

The preview is a flat map of the pane coverage, for reading only. Do not commit it.
"""
import argparse
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
HLSL = (HERE / '../../Assets/PragueDrive/Resources/Shaders/PragueRainGlass.hlsl').resolve()
SURFACE = HLSL.parent / 'PragueSurface.shader'
F = np.float32


def constants(text=None):
    text = text if text is not None else HLSL.read_text()
    out = {}
    for line in re.findall(r'static const float ([^;]+);', text):
        for name, value in re.findall(r'(RG_\w+)\s*=\s*([-+.\deE]+)', line):
            out[name] = float(value)
    return out


C = constants()


def f32(x):
    return np.asarray(x, dtype=F)


# --- Geometry -------------------------------------------------------------

def pane_point(x, s):
    """WiperDrive.Pane in float64: (x, s) metres -> cabin-frame point."""
    x, s = np.asarray(x, float), np.asarray(s, float)
    v = s / .841005
    for _ in range(3):
        u = x / (.785 - .149 * v)
        v = (s - u * u * (.059006 - .063828 * v)) / .841005
    side = x / (.785 - .149 * v)
    return np.stack([x, .801 + .507 * v - .008 * side * side,
                     .985 - .671 * v - .080 * side * side * (1 - v)], axis=-1)


def bake_grid():
    """The lens grid of Tools/Cabin/bake.py, converted to metres."""
    u, v = np.meshgrid(np.linspace(-1, 1, 23), np.linspace(0, 1, 13))
    p = np.stack([u * (785 - 149 * v), 793 + 507 * v + 8 * (1 - u * u),
                  905 - 591 * v + 80 * (1 - u * u) * (1 - v)], axis=-1)
    return p / 1000, u, v


def pane(p):
    p = f32(p)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    v = (y - F(C['RG_PANE_Y0'])) / F(C['RG_PANE_YV'])
    side = x / (F(C['RG_HALF0']) - F(C['RG_HALFV']) * v)
    for _ in range(2):
        v = (y - F(C['RG_PANE_Y0']) + F(C['RG_PANE_YU']) * side * side) / F(C['RG_PANE_YV'])
        side = x / (F(C['RG_HALF0']) - F(C['RG_HALFV']) * v)
    zz = F(C['RG_PANE_Z0']) - F(C['RG_PANE_ZV']) * v - F(C['RG_PANE_ZU']) * side * side * (1 - v)
    s = F(C['RG_S_V']) * v + side * side * (F(C['RG_S_UU']) - F(C['RG_S_UUV']) * v)
    ok = (np.abs(side) <= F(1.001)) & (v >= F(-.001)) & (v <= F(1.001))
    off = np.where(ok, np.abs(z - zz), F(C['RG_NEVER']))
    return x, s, off


def contact(pivot, limit, x, s, prefix='RG_'):
    across, up = F(pivot) - x, s - F(C[prefix + 'HEIGHT'])
    r2 = across * across + up * up
    inside = (up >= 0) & (r2 >= F(C[prefix + 'INNER'] ** 2)) & (r2 <= F(C[prefix + 'OUTER'] ** 2))
    return np.where(inside, np.arctan2(up, across).astype(F) / F(limit), F(2))


def age(c, now, start, previous, stroke):
    c = f32(c)
    t1 = F(stroke) * np.arccos(np.clip(1 - 2 * c, -1, 1)).astype(F) * F(.15915494)
    never = F(C['RG_NEVER'])
    best = np.full(c.shape, -never, F)
    for origin in (previous, start):
        if origin <= -never:
            continue
        for t in (origin + t1, origin + stroke - t1):
            best = np.where(t <= now, np.maximum(best, t), best)
    out = np.minimum(F(now) - best, never)
    return np.where(c > 1, never, out).astype(F)


def hash2(cx, cy, salt):
    a = np.mod(f32(cx) * F(.7548777) + f32(cy) * F(.5698403) + F(salt) * F(.6180340), F(1))
    return np.mod(a * (a * F(211.37) + F(47.13)), F(1)).astype(F)


def frac(x):
    return (x - np.floor(x)).astype(F)


def creep_step(creep, speed, dt):
    """The CPU accumulator for _PragueRainGlass.w: creep distance in metres."""
    excess = max(0., speed - C['RG_CREEP_START'])
    return math.fmod(creep + C['RG_CREEP_RATE'] * excess * dt, C['RG_CREEP_WRAP'])


def facing(n):
    """RainGlassFacing on object-space normals."""
    n = f32(n)
    n = n / np.linalg.norm(n, axis=-1, keepdims=True)
    return np.abs(n[..., 1] * F(C['RG_RAKE_NY']) + n[..., 2] * F(C['RG_RAKE_NZ'])) >= F(C['RG_FACING'])


def evaluate(p, rain, speed, now, start, previous, stroke=1.18, creep=0., crossover=False):
    """Returns drop, rim, runoff, film arrays, as RainGlassEvaluate.

    For the GT, p is object-space XYZ. For the crossover, p is the screen's
    (x, s) UV in metres. creep is _PragueRainGlass.w from creep_step."""
    if crossover:
        p = f32(p)
        x, s = p[..., 0], p[..., 1]
        off = np.zeros_like(x)
    else:
        x, s, off = pane(p)
    zero = np.zeros(x.shape, F)
    if rain <= 0:
        return zero, zero, zero, zero
    gate = off <= F(C['RG_GATE'])
    prefix = 'RG_CROSS_' if crossover else 'RG_'
    aD = age(contact(C[prefix + 'DRIVER'], C[prefix + 'LIMIT_DRIVER'], x, s, prefix), now, start, previous, stroke)
    aP = age(contact(C[prefix + 'PASSENGER'], C[prefix + 'LIMIT_PASSENGER'], x, s, prefix), now, start, previous, stroke)
    a = np.minimum(aD, aP)
    never = F(C['RG_NEVER'])
    swept = a < never
    epoch = np.where(swept, np.mod(np.floor((F(now) - a) * 4), 997), 0).astype(F)
    clock = np.where(swept, a, F(now)).astype(F)
    cell_size = F(C['RG_CELL'])
    mx, my = x / cell_size, (s - F(creep)) / cell_size
    cx, cy = np.floor(mx), np.floor(my)
    fx, fy = mx - cx, my - cy
    rows = F(C['RG_CREEP_ROWS'])
    cy = (cy - rows * np.floor(cy / rows)).astype(F)
    h1, h2 = (hash2(cx, cy, epoch + k) for k in (1.5, 2.5))
    life = F(C['RG_LIFE_MIN']) + F(C['RG_LIFE_RANGE']) * h1
    delay = F(C['RG_DELAY_MIN']) + F(C['RG_DELAY_RANGE']) * h2 * h2 * F(1.6 - .6 * rain)
    local = (clock - delay).astype(F)
    cycles = (local / life).astype(F)
    phase = np.where(local >= 0, frac(cycles), F(-1))
    turn = F(4) * np.mod(np.maximum(0, np.floor(cycles)), F(C['RG_CYCLE_SALTS'])).astype(F)
    h0 = hash2(cx, cy, epoch + turn)
    h3 = hash2(cx, cy, epoch + F(3.5) + turn)
    radius = F(C['RG_RADIUS_MIN']) + F(C['RG_RADIUS_RANGE']) * h0 * h0
    present = ((phase >= 0) & (h3 < F(.12 + .33 * rain))).astype(F)
    shrink = 1 - 2 * (radius / cell_size + F(.02))
    ux, uy = F(.5) + (h1 - F(.5)) * shrink, F(.5) + (h2 - F(.5)) * shrink
    dx, dy = (fx - ux) * cell_size / radius, (fy - uy) * cell_size / radius
    r2 = dx * dx + dy * dy
    rise = np.clip(phase * life * 18, 0, 1)
    fade = np.clip((1 - phase) * life * 4, 0, 1)
    level = present * rise * fade * F(rain)
    drop = np.clip(1 - r2, 0, 1) * level
    rim = np.clip(1 - r2, 0, 1) * np.clip(-dy - F(.45), 0, 1) * 2 * level
    pitch = F(C['RG_RUN_PITCH'])
    column = np.floor(x / pitch)
    hr = hash2(column, F(7), epoch)
    centre = (column + F(.25) + F(.5) * hr) * pitch + F(.002) * np.sin(s * 61 + hr * F(6.283)).astype(F)
    run_age = np.where(a >= F(C['RG_NEVER']), F(now) + hr * F(C['RG_RUN_CYCLE']), np.maximum(0, a - F(.6) - 2 * hr))
    head = F(C['RG_RUN_TOP']) - F(C['RG_RUN_SPEED']) * np.fmod(run_age, F(C['RG_RUN_CYCLE']))
    wide = np.clip(1 - np.abs(x - centre) / F(C['RG_RUN_WIDTH']), 0, 1)
    slow = F(np.clip((C['RG_RUN_SLOW'] - speed) / C['RG_RUN_SLOW'], 0, 1))
    along = (s > head) & (s < head + F(C['RG_RUN_LENGTH']))
    runoff = wide * along * (hr > F(.6)) * slow * F(np.clip(rain * 2 - .6, 0, 1))
    film = np.exp(-a / F(C['RG_FILM_DECAY'])).astype(F) * F(rain)
    out = [np.where(gate, v, 0).astype(F) for v in (drop, rim, runoff, film)]
    return tuple(out)


def apply(window, alpha, env, p, rain, normal=None, **kw):
    if rain <= 0:
        return window, alpha
    drop, rim, runoff, film = evaluate(p, rain, **kw)
    if normal is not None and not kw.get('crossover', False):
        face = facing(normal)
        drop, rim, runoff, film = (np.where(face, v, 0).astype(F) for v in (drop, rim, runoff, film))
    body, bright = f32([.094, .129, .169]), f32([.898, .957, .980])
    water = np.maximum(drop, runoff)[..., None]
    w = window + (body + env * F(.35) - window) * (water * F(.55))
    w = w + bright * rim[..., None] * F(.45)
    w = w + (env * f32([.68, .86, 1]) - w) * (film[..., None] * F(.18))
    a = np.clip(alpha + water[..., 0] * F(.30) + film * F(.04), 0, 1)
    return w.astype(F), a.astype(F)


# --- Wipers, ported from WiperDrive.cs for brute-force comparison --------

class Wiper:
    STROKE = 1.18

    def __init__(self):
        self.time = self.rain = self.sweep = 0.0
        self.elapsed = self.dwell = 0.0
        self.moving = False
        self.starts = []          # stroke start times, what the cabin would publish
        self.low = self.high = 0.0

    def presented(self):
        self.low = self.high = self.sweep

    def step(self, intensity, drive_time):
        dt = min(max(drive_time - self.time, 0), .1)
        self.time = drive_time
        self.rain = min(max(intensity, 0), 1)
        if not self.moving:
            if self.rain < .02:
                self.dwell = 0
                return
            self.dwell -= dt
            if self.dwell > 0:
                return
            self.moving = True
            self.elapsed = -self.dwell
            self.starts.append(self.time - self.elapsed)
        else:
            if self.elapsed < self.STROKE * .5 <= self.elapsed + dt:
                self.high = 1
            self.elapsed += dt
        if self.elapsed < self.STROKE:
            self.sweep = .5 - .5 * math.cos(2 * math.pi * self.elapsed / self.STROKE)
            self.low = min(self.low, self.sweep)
            self.high = max(self.high, self.sweep)
            return
        self.low = self.sweep = 0
        self.moving = False
        light = 1 - self.rain
        self.dwell = .13 + 2.45 * light * light - (self.elapsed - self.STROKE)

    def uniforms(self):
        s = self.starts
        return (s[-1] if s else -1000.0, s[-2] if len(s) > 1 else -1000.0)


def pane_samples(step=.004):
    xs = np.arange(-.70, .70, step)
    ss = np.arange(.0, .84, step)
    X, S = np.meshgrid(xs, ss)
    return pane_point(X, S), X, S


# --- Budget ---------------------------------------------------------------

def budget(text=None):
    text = text if text is not None else HLSL.read_text()
    code = re.sub(r'//.*', '', text)
    count = lambda pat: len(re.findall(pat, code))
    return {
        'texture_samples': count(r'\b(SAMPLE_TEXTURE\w*|tex2D\w*|\.Sample\w*)\s*\('),
        'keywords': count(r'#pragma\s+(multi_compile|shader_feature)'),
        'loops': count(r'\b(for|while)\s*\('),
        'derivatives': count(r'\b(ddx|ddy|fwidth)\w*\s*\('),
        'transcendentals': count(r'\b(acos|atan2|sin|cos|exp|sqrt|pow)\s*\('),
        'hashes': count(r'RainGlassHash\s*\(') - 1,  # minus the definition
        'uniform_vectors': len(re.findall(r'\b_PragueRain(?:Glass|Wipe)\b',
                                          SURFACE.read_text().split('CBUFFER_START(UnityPerMaterial)')[1]
                                          .split('CBUFFER_END')[0])),
    }


def mesh_cost():
    """Per-frame cost of the current WindscreenWater mesh, from its constants."""
    src = (HERE / '../../Assets/PragueDrive/Cabin/WindscreenWater.cs').resolve().read_text()
    count = int(re.search(r'Count = (\d+)', src).group(1))
    ring = int(re.search(r'Ring = (\d+)', src).group(1))
    return {'drops': count, 'vertices': count * (ring + 1), 'triangles': count * ring,
            'colour_bytes_per_frame': count * (ring + 1) * 4}


def check():
    p, X, S = pane_samples()
    _, s0, off = pane(p)
    report = {}
    report['pane_round_trip_mm'] = float(np.max(np.abs(s0 - S)) * 1000)
    grid, _, _ = bake_grid()
    report['bake_grid_off_glass_mm'] = float(np.max(pane(grid)[2]) * 1000)
    w = Wiper()
    t = 0.0
    while t < 12:
        t += 1 / 60
        w.step(.8, t)
    start, prev = w.uniforms()
    covers = []
    for k in range(5):
        drop, rim, run, film = evaluate(p, .8, 0., t + .3 * k, start, prev)
        covers.append(float(np.mean(drop > .05)))
    report['drop_cover_at_rain_0.8'] = sum(covers) / len(covers)
    m = mesh_cost()
    # Mesh drops: mean disc area over the pane, as Build() draws them.
    r = np.random.default_rng(1).random(200000)
    radius = np.where(np.arange(r.size) % 5 == 4, .0008, .00083 + .0021 * r * r)
    pane_area = float(np.sum(off < 1) * .004 * .004)
    report['mesh_cover_upper_bound'] = float(m['drops'] * np.mean(np.pi * radius ** 2) / pane_area)
    report['mesh'] = m
    report['budget'] = budget()
    return report


def preview(path, rain=.8, speed=0., when=12.3):
    from PIL import Image
    p, X, S = pane_samples(.001)
    w = Wiper()
    t = 0.0
    while t < when:
        t += 1 / 60
        w.step(rain, t)
    start, prev = w.uniforms()
    drop, rim, run, film = evaluate(p, rain, speed, t, start, prev)
    img = np.stack([np.maximum(drop, run), rim, film], -1)[::-1]
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--preview')
    args = ap.parse_args(argv)
    if args.preview:
        preview(args.preview)
        print('wrote', args.preview)
    if args.check or not args.preview:
        for k, v in check().items():
            print(f'{k}: {v}')


if __name__ == '__main__':
    sys.exit(main())
