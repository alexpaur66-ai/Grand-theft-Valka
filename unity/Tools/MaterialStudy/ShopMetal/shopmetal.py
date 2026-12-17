"""Brushed aluminium and painted steel for shopfront mullions and kick plates (tasks 320–322).

Builds two small original, deterministic material tiles in numpy:

* brushed aluminium for the Anděl bay mullions, transoms and head rails
  (`Architecture/andel.mjs` `bay()`), and the Radlická ribbon-window mullions
  (`Architecture/RadlickaCorner/corner.py`, PR #224);
* painted steel for the Anděl kick plates (same `bay()` call, 0.02–0.30 m).

It then lights them with a numpy copy of the URP GGX terms and the
`PragueSurface.shader` paths they would use, and measures oblique sun, distant
shimmer through the mip chain, blue hour, storage and a texture-free fallback.

Nothing here touches the bake, the game code or the shader. Textures are never
written into the repository; `--export DIR` writes them where you ask.

    python3 -I unity/Tools/MaterialStudy/ShopMetal/shopmetal.py            # rewrite results.json
    python3 -I unity/Tools/MaterialStudy/ShopMetal/shopmetal.py --check    # exit 1 if stale
    python3 -I unity/Tools/MaterialStudy/ShopMetal/shopmetal.py --export /tmp/shopmetal
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RESULTS = HERE / 'results.json'

# Scale -----------------------------------------------------------------------
SIZE = 256                 # texels per tile edge
ALU_TEXEL_M = 0.0005       # 0.5 mm: a 60 mm mullion face spans 120 texels
STEEL_TEXEL_M = 0.0005     # 0.5 mm across; V is stretched to the plate height
KICK_M = (0.02, 0.30)      # andel.mjs bay(): g.bar(metal, ink, a, b, .02, .3, ...)
MULLION_W = 0.06           # andel.mjs and corner.py: 60 mm mullions
SEED = 3201

# Values ----------------------------------------------------------------------
# Physically Based database (CC0-1.0), deploy/v2/materials.json at bed520a:
# "Aluminum" colour srgb-linear [0.916, 0.923, 0.924], metalness 1;
# "Car Paint" ior 1.5, metalness 0 -> F0 ((1.5-1)/(1.5+1))^2 = 0.04, which is
# also URP's kDielectricSpec.
ALUMINIUM_LINEAR = (0.916, 0.923, 0.924)
PAINT_IOR = 1.5

# Current game values (andel.mjs line 14 and bay()).
CURRENT = {
    'name': 'Bronze and steel', 'smoothness': .56, 'metallic': .24,
    'mullion_srgb': 0xa7acaa, 'kick_srgb': 0x2b3134,
    'radlicka_mullion_srgb': 0x8e9497,
}

# Design choices (not measured from any real shopfront).
ALU_BASE_SMOOTHNESS = .80
ALU_GROOVE_SLOPE = .11     # RMS surface slope across the brushing
ALU_ALONG_SLOPE = .012     # RMS slope along the brushing
STEEL_BASE_SMOOTHNESS = .62
STEEL_PEEL_SLOPE = .018    # orange-peel RMS slope
SCUFF_SMOOTHNESS = .32


def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.asarray(c, float)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def hex_linear(h):
    return srgb_to_linear([(h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255])


def hex_of_linear(c):
    s = np.clip(np.round(linear_to_srgb(c) * 255), 0, 255).astype(int)
    return '%02x%02x%02x' % tuple(s)


# Periodic fields --------------------------------------------------------------

def band_noise(rng, shape, lo, hi, aniso=(1.0, 1.0)):
    """Periodic Gaussian noise with energy between `lo` and `hi` cycles per tile.

    `aniso` scales the (y, x) frequencies before the band test, so a large y
    factor removes variation along y (features elongated along the brushing).
    """
    h, w = shape
    fy = np.fft.fftfreq(h)[:, None] * h * aniso[0]
    fx = np.fft.fftfreq(w)[None, :] * w * aniso[1]
    f = np.hypot(fy, fx)
    band = ((f >= lo) & (f <= hi)).astype(float)
    spec = np.fft.fft2(rng.standard_normal(shape)) * band
    out = np.real(np.fft.ifft2(spec))
    return out / (out.std() + 1e-12)


def slopes(height, texel_x, texel_y):
    """Central differences with wrap, in metres per metre."""
    sx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * texel_x)
    sy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * texel_y)
    return sx, sy


def normals_from(sx, sy):
    """Tangent-space normals, +X along U, +Y along V, +Z out of the surface."""
    n = np.stack([-sx, -sy, np.ones_like(sx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def brushed_aluminium(seed=SEED, size=SIZE):
    """Brushing runs along V (the mullion's length). Wraps in U and V."""
    rng = np.random.default_rng(seed)
    # Fine grooves: high frequency across (U), long along (V).
    grooves = band_noise(rng, (size, size), 8, size / 2, aniso=(24.0, 1.0))
    # Gentle long waviness from the brushing pass.
    wave = band_noise(rng, (size, size), 1, 6)
    height = grooves + .25 * wave
    sx, sy = slopes(height, ALU_TEXEL_M, ALU_TEXEL_M)
    sx *= ALU_GROOVE_SLOPE / sx.std()
    sy *= ALU_ALONG_SLOPE / sy.std()
    n = normals_from(sx, sy)
    # A few deeper scratches along the brushing, each a narrow rough column.
    scratch = np.zeros(size)
    for c in rng.choice(size, 6, replace=False):
        scratch[c] = 1
    scratch = np.tile(scratch, (size, 1)) * (band_noise(rng, (size, size), 1, 3) > .3)
    smooth = ALU_BASE_SMOOTHNESS + .03 * band_noise(rng, (size, size), 2, 12, aniso=(6.0, 1.0))
    smooth = np.where(scratch > 0, .55, smooth)
    albedo = 1 + .025 * band_noise(rng, (size, size), 2, 24, aniso=(10.0, 1.0))
    return {'normal': n, 'smoothness': np.clip(smooth, 0, 1), 'albedo': albedo}


def painted_steel(seed=SEED + 1, size=SIZE):
    """Wraps in U. V runs from the plate bottom (0) to its top (1), no wrap needed."""
    rng = np.random.default_rng(seed)
    v_texel = (KICK_M[1] - KICK_M[0]) / size
    peel = band_noise(rng, (size, size), 20, 70)
    sx, sy = slopes(peel, STEEL_TEXEL_M, v_texel)
    k = STEEL_PEEL_SLOPE / math.sqrt((sx.std() ** 2 + sy.std() ** 2) / 2)
    n = normals_from(sx * k, sy * k)
    v = (np.arange(size) + .5) / size * (KICK_M[1] - KICK_M[0])   # metres above plate bottom
    # Shoe and trolley scuffs: likely in the bottom 6 cm, rare above.
    falloff = np.exp(-v / .06)[:, None]
    blotch = band_noise(rng, (size, size), 3, 30, aniso=(.5, 1.0))
    scuff = np.clip((blotch * .5 + falloff * 1.6 - 1.0) * 2.2, 0, 1)
    smooth = STEEL_BASE_SMOOTHNESS + (SCUFF_SMOOTHNESS - STEEL_BASE_SMOOTHNESS) * scuff
    albedo = 1 + .45 * scuff        # dust and abraded paint read lighter than the ink
    return {'normal': n, 'smoothness': smooth, 'albedo': albedo, 'scuff': scuff}


# Mips and roughness ------------------------------------------------------------

def mip_chain(field, wrap_v=True):
    """Box-filtered chain down to one texel. Normals stay unnormalised."""
    out = [field]
    while out[-1].shape[0] > 1:
        a = out[-1]
        out.append((a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4)
    return out


def alpha_of(smoothness):
    """URP: perceptualRoughness = 1 - smoothness, roughness = perceptual^2."""
    return np.maximum((1 - smoothness) ** 2, 2 ** -7)


def smoothness_of(alpha):
    return 1 - np.sqrt(alpha)


def toksvig(smoothness, mean_normal, k=1.0):
    """Widen GGX alpha by the spread implied by a shortened mean normal.

    sigma^2 = (1 - |n|) / |n| (Toksvig 2005); alpha'^2 = alpha^2 + k sigma^2.
    k is checked against a supersampled reference in `shimmer()`.
    """
    length = np.clip(np.linalg.norm(mean_normal, axis=-1), 1e-4, 1)
    var = (1 - length) / length
    a = alpha_of(smoothness)
    return smoothness_of(np.sqrt(a * a + k * var))


# Shading (numpy copy of the URP terms the shader calls) -------------------------

def ggx_spec(n, l, v, smoothness):
    """URP BRDF.hlsl DirectBRDFSpecular, generic (non-Quest) branch."""
    a = alpha_of(smoothness)
    a2 = np.maximum(a * a, 6.103515625e-05)
    h = l + v
    h = h / np.linalg.norm(h)
    noh = np.clip(np.sum(n * h, -1), 0, 1)
    loh = np.clip(np.dot(l, h), 0, 1)
    d = noh * noh * (a2 - 1) + 1.00001
    return a2 / (d * d * max(.1, loh * loh) * (a * 4 + 2))


def sky_env(ray_y):
    """PragueSurface.shader fallback env gradient (used when gloss <= .5 or no probe)."""
    t = np.clip(.12 + ray_y, 0, 1)[..., None]
    return (1 - t) * np.array([.07, .074, .08]) + t * np.array([.43, .55, .70])


SUN_TINT = np.array([1.14, 1.17, 1.23])   # shader: sun.color *= half3(1.14, 1.17, 1.23)
FILL_DAY = (np.array([.056, .065, .072]), np.array([.22, .34, .51]))   # weather 0 fill
BLUE_ADD = np.array([.006, .013, .021])   # weather BlueHour additive ambient


def shade(n, l, v, albedo, metallic, smoothness, scene):
    """Linear RGB for one or many normals. World frame: +Z out of the facade, +Y up.

    Direct: (diffuse + spec * GGX) * NdotL * sun (URP LightingPhysicallyBased with
    attenuation 1). Indirect: EnvironmentBRDF with the shader's env scaling
    `env * ao * (.27 + .74 * gloss)`, ao = 1. Ambient: the shader's weather-0 fill
    (SampleSH replaced by the same fill) or, at blue hour, the additive term only.
    The street reflection probe (`StreetReflection`) is not modelled: the sky
    gradient stands in for it at every gloss.
    """
    n = np.asarray(n, float)
    albedo = np.asarray(albedo, float)
    metallic = float(metallic)
    smooth = np.asarray(smoothness, float)
    one_minus_r = .96 - metallic * .96
    diffuse = albedo * one_minus_r
    spec = .04 * (1 - metallic) + albedo * metallic
    reflectivity = 1 - one_minus_r
    nv = np.clip(np.sum(n * v, -1), 1e-4, 1)
    nl = np.clip(np.sum(n * l, -1), 0, 1)
    ray = 2 * nv[..., None] * n - v
    env = sky_env(ray[..., 1])
    a = alpha_of(smooth)
    gloss = np.minimum(.91, smooth)
    if scene == 'blue':
        ambient = BLUE_ADD * np.ones_like(n)
        env = env * .12        # dim sky after sunset (assumption, see README)
        direct = 0
    else:
        t = (n[..., 1] * .5 + .5)[..., None]
        ambient = .71 * ((1 - t) * FILL_DAY[0] + t * FILL_DAY[1])
        g = ggx_spec(n, l, v, smooth)[..., None]
        direct = (diffuse + spec * g) * nl[..., None] * SUN_TINT
    grazing = ((1 - nv) ** 4)[..., None]
    surface_reduction = (1 / (a * a + 1))[..., None]
    grazing_term = np.clip(smooth + reflectivity, 0, 1)[..., None]
    indirect = ambient * diffuse + env * (.27 + .74 * gloss)[..., None] * surface_reduction * (
        spec + (grazing_term - spec) * grazing)
    return direct + indirect


def luma(rgb):
    return np.asarray(rgb) @ np.array([.2126, .7152, .0722])


def direction(azimuth_deg, elevation_deg):
    """Azimuth 0 faces straight out of the facade (+Z), positive towards +X."""
    a, e = math.radians(azimuth_deg), math.radians(elevation_deg)
    return np.array([math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)])


# Scenes: sun and eye relative to a mullion face, from the street.
SCENES = {
    # Low sun raking along Plzeňská, pedestrian across the pavement.
    'oblique_sun_side': {'sun': (72, 14), 'eye': (-25, 8), 'scene': 'day'},
    # Same sun, eye on the mirror side: the glint direction.
    'oblique_sun_glint': {'sun': (72, 14), 'eye': (-70, 12), 'scene': 'day'},
    # Midday sun high over the street, driver 12 m away.
    'high_sun': {'sun': (20, 55), 'eye': (-35, 6), 'scene': 'day'},
    # Blue hour: no direct specular, faint sky.
    'blue_hour': {'sun': (72, -4), 'eye': (-25, 8), 'scene': 'blue'},
}


def tile_world_normals(tn, along_v_is_up=True):
    """Tangent space to the facade frame: U -> +X, V -> +Y, out -> +Z."""
    return tn if along_v_is_up else tn[..., [1, 0, 2]]


def scene_table(alu, steel, fallback):
    rows = {}
    cur_mull = hex_linear(CURRENT['mullion_srgb'])
    cur_kick = hex_linear(CURRENT['kick_srgb'])
    alu_lin = np.array(ALUMINIUM_LINEAR)
    for name, s in SCENES.items():
        l, v = direction(*s['sun']), direction(*s['eye'])
        flat = np.array([0, 0, 1.0])
        r = {}
        r['mullion_current'] = float(luma(shade(flat, l, v, cur_mull, CURRENT['metallic'], CURRENT['smoothness'], s['scene'])))
        r['mullion_fallback'] = float(luma(shade(flat, l, v, alu_lin, 1, fallback['aluminium'], s['scene'])))
        c = shade(alu['normal'], l, v, alu_lin * alu['albedo'][..., None], 1, alu['smoothness'], s['scene'])
        r['mullion_texture_mean'] = float(luma(c).mean())
        r['mullion_texture_p99'] = float(np.percentile(luma(c), 99))
        r['kick_current'] = float(luma(shade(flat, l, v, cur_kick, CURRENT['metallic'], CURRENT['smoothness'], s['scene'])))
        r['kick_fallback'] = float(luma(shade(flat, l, v, cur_kick, 0, fallback['steel'], s['scene'])))
        c = shade(steel['normal'], l, v, cur_kick * steel['albedo'][..., None], 0, steel['smoothness'], s['scene'])
        r['kick_texture_mean'] = float(luma(c).mean())
        rows[name] = {k: round(x, 5) for k, x in r.items()}
    return rows


# Shimmer ------------------------------------------------------------------------

def screen_texels(distance_m, view_from_normal_deg, texel_m, fov_deg=60.0, rows=1080):
    """Texels covered by one pixel across the face at a distance and view angle."""
    pixel_m = 2 * distance_m * math.tan(math.radians(fov_deg) / 2) / rows
    return pixel_m / math.cos(math.radians(view_from_normal_deg)) / texel_m


def shimmer(tile, albedo_lin, metallic, l, v, footprint, shifts=16, mode='toksvig', k=1.0, flat=None):
    """Render one texel row across U with point sampling at the mip a GPU would pick.

    Returns (temporal flicker, bias): flicker is the mean over pixels of the std
    of luminance across sub-pixel camera shifts, divided by the mean; bias is the
    relative difference of the mean from a 64-sample-per-pixel mip-0 reference
    (rows already averaged along V).
    Modes: 'nomip' (mip 0 only), 'naive' (box mips, renormalised normal, averaged
    smoothness), 'toksvig' (box mips, widened alpha), 'flat' (no texture).
    """
    size = tile['normal'].shape[1]
    n0 = tile['normal']
    lum0 = luma(shade(n0, l, v, albedo_lin * tile['albedo'][..., None], metallic, tile['smoothness'], 'day'))
    # Reference: area average over each pixel footprint of the full-resolution shading.
    row_lum = lum0.mean(0)            # average along V (the pixel covers many rows too)
    if flat is not None:
        flat_l = float(luma(shade(np.array([0, 0, 1.0]), l, v, albedo_lin, metallic, flat, 'day')))
    lvl = max(0, int(round(math.log2(max(footprint, 1)))))
    lvl = 0 if mode == 'nomip' else min(lvl, int(math.log2(size)))
    if mode in ('naive', 'toksvig'):
        nm = mip_chain(n0)[lvl]
        sm = mip_chain(tile['smoothness'])[lvl]
        am = mip_chain(tile['albedo'])[lvl]
        unit = nm / np.linalg.norm(nm, axis=-1, keepdims=True)
        s_used = toksvig(sm, nm, k) if mode == 'toksvig' else sm
        lum_l = luma(shade(unit, l, v, albedo_lin * am[..., None], metallic, s_used, 'day')).mean(0)
    else:
        lum_l = row_lum
    texels_at_level = size >> lvl
    npix = 48
    vals, refs = [], []
    for s in range(shifts):
        off = s / shifts * footprint
        centres = off + (np.arange(npix) + .5) * footprint
        if mode == 'flat':
            vals.append(np.full(npix, flat_l))
        else:
            idx = np.floor(centres / (1 << lvl)).astype(int) % texels_at_level
            vals.append(lum_l[idx])
        # supersampled reference for these pixels
        sub = centres[:, None] + (np.arange(64) / 64 - .5 + 1 / 128)[None, :] * footprint
        refs.append(row_lum[np.floor(sub).astype(int) % size].mean(1))
    vals, refs = np.array(vals), np.array(refs)
    mean_ref = refs.mean()
    flicker = float((vals.std(0) / max(vals.mean(), 1e-9)).mean())
    ref_flicker = float((refs.std(0) / max(mean_ref, 1e-9)).mean())
    bias = float(vals.mean() / mean_ref - 1)
    return flicker, bias, ref_flicker, lvl


DISTANCES = (3, 8, 15, 30, 60, 120)


def shimmer_table(alu, steel, fallback, ks):
    s = SCENES['oblique_sun_glint']
    l, v = direction(*s['sun']), direction(*s['eye'])
    view_angle = 70.0
    out = {}
    for label, tile, alb, met, flat in (
            ('aluminium', alu, np.array(ALUMINIUM_LINEAR), 1, fallback['aluminium']),
            ('steel', steel, hex_linear(CURRENT['kick_srgb']), 0, fallback['steel'])):
        kfit = max(0.0, ks[label])
        rows = []
        for d in DISTANCES:
            fp = screen_texels(d, view_angle, ALU_TEXEL_M)
            row = {'distance_m': d, 'texels_per_pixel': round(fp, 2)}
            for mode, k, key in (('nomip', 1, 'nomip'), ('naive', 1, 'naive'), ('toksvig', 1, 'toksvig_k1'),
                                 ('toksvig', kfit, 'toksvig_fitted_k'), ('flat', 1, 'flat_fallback')):
                f, b, rf, lvl = shimmer(tile, alb, met, l, v, fp, mode=mode, k=k, flat=flat)
                row[key] = {'flicker': round(f, 4), 'bias': round(b, 4)}
                row['mip'] = lvl
                row['reference_64x_flicker'] = round(rf, 4)
            row['mullion_px'] = round(MULLION_W / (fp * ALU_TEXEL_M), 2)
            rows.append(row)
        out[label] = rows
    return out


# Fitting a flat stand-in ----------------------------------------------------------

def view_grid():
    """Sun and eye directions on the street side of a facade, both above the horizon."""
    out = []
    for sa in range(-60, 81, 20):
        for se in (10, 30, 50):
            for ea in (-70, -35, 0, 35, 70):
                for ee in (5, 12):
                    out.append((direction(sa, se), direction(ea, ee)))
    return out


def fit_flat(tile, albedo_lin, metallic, grid=None):
    """Flat smoothness that best matches the tile's mean luminance over `grid`.

    Error is the RMS of log(flat / textured mean) over every sun and eye pair,
    so dim and bright pairs count alike. Returns (smoothness, rms, worst, pairs
    more than 25 % off).
    """
    grid = grid or view_grid()
    flat_n = np.array([0, 0, 1.0])
    ref = np.array([luma(shade(tile['normal'], l, v, albedo_lin * tile['albedo'][..., None], metallic,
                                tile['smoothness'], 'day')).mean() for l, v in grid])
    best = None
    for s in np.arange(.30, .951, .005):
        flat = np.array([float(luma(shade(flat_n, l, v, albedo_lin, metallic, s, 'day'))) for l, v in grid])
        err = np.log(flat / ref)
        rms = float(np.sqrt((err ** 2).mean()))
        if best is None or rms < best[1]:
            best = (round(float(s), 3), rms, float(np.abs(err).max()),
                    int((np.abs(err) > math.log(1.25)).sum()))
    return best


def fitted_k(tile, smoothness_fit):
    """The Toksvig k that reproduces the fitted flat smoothness at the 1x1 mip."""
    top_n = mip_chain(tile['normal'])[-1][0, 0]
    top_s = float(mip_chain(tile['smoothness'])[-1][0, 0])
    length = float(np.linalg.norm(top_n))
    var = (1 - length) / length
    a = float(alpha_of(top_s))
    target = float(alpha_of(smoothness_fit))
    return (target * target - a * a) / var


# Fallback and storage -----------------------------------------------------------

def effective_smoothness(tile, k=1.0):
    """Smoothness of a flat surface that keeps the tile's 1x1 mip highlight width."""
    top_n = mip_chain(tile['normal'])[-1]
    top_s = mip_chain(tile['smoothness'])[-1]
    return float(toksvig(top_s, top_n, k)[0, 0])


def mip_bytes(size, bytes_per_texel):
    total, s = 0, size
    while s >= 1:
        total += s * s * bytes_per_texel
        s //= 2
    return int(total)


def storage():
    return {
        'tile_texels': SIZE,
        'aluminium_tile_m': SIZE * ALU_TEXEL_M,
        'steel_tile_m': [SIZE * STEEL_TEXEL_M, round(KICK_M[1] - KICK_M[0], 3)],
        'layout': 'R albedo scale, G smoothness, B normal x, A normal y (linear, not sRGB)',
        'rgba8_with_mips_bytes': mip_bytes(SIZE, 4),
        'bc7_with_mips_bytes': mip_bytes(SIZE, 1),
        'both_tiles_bc7_bytes': 2 * mip_bytes(SIZE, 1),
        'fallback_bytes': 0,
    }


def export(directory, alu, steel):
    from PIL import Image
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    for name, t in (('BrushedAluminium', alu), ('PaintedSteel', steel)):
        rgba = np.stack([
            np.clip(t['albedo'] / 1.5, 0, 1),
            t['smoothness'],
            t['normal'][..., 0] * .5 + .5,
            t['normal'][..., 1] * .5 + .5], -1)
        Image.fromarray(np.round(rgba[::-1] * 255).astype(np.uint8), 'RGBA').save(d / (name + '.png'))


def _digest(a):
    import hashlib
    return hashlib.sha256(np.round(np.asarray(a), 6).tobytes()).hexdigest()[:16]


def compute():
    alu = brushed_aluminium()
    steel = painted_steel()
    alu_lin = np.array(ALUMINIUM_LINEAR)
    kick_lin = hex_linear(CURRENT['kick_srgb'])
    fit_a = fit_flat(alu, alu_lin, 1)
    fit_s = fit_flat(steel, kick_lin, 0)
    fallback = {'aluminium': fit_a[0], 'steel': fit_s[0]}
    ks = {'aluminium': fitted_k(alu, fit_a[0]), 'steel': fitted_k(steel, fit_s[0])}
    sh = shimmer_table(alu, steel, fallback, ks)
    cur_fit = []
    for l, v in view_grid():
        f = np.array([0, 0, 1.0])
        cur = float(luma(shade(f, l, v, hex_linear(CURRENT['mullion_srgb']), CURRENT['metallic'], CURRENT['smoothness'], 'day')))
        ref = float(luma(shade(alu['normal'], l, v, alu_lin * alu['albedo'][..., None], 1, alu['smoothness'], 'day')).mean())
        cur_fit.append(math.log(cur / ref))
    cur_fit = np.array(cur_fit)
    return {
        'tasks': '320-322',
        'seed': SEED,
        'tile_digests': {'aluminium_normal': _digest(alu['normal']), 'steel_normal': _digest(steel['normal'])},
        'scale': {
            'texel_mm': ALU_TEXEL_M * 1000,
            'mullion_face_texels': round(MULLION_W / ALU_TEXEL_M),
            'kick_plate_height_m': round(KICK_M[1] - KICK_M[0], 3),
            'texels_per_pixel_at': {str(d): round(screen_texels(d, 0, ALU_TEXEL_M), 2) for d in DISTANCES},
        },
        'tile_stats': {
            'aluminium_rms_slope_across': round(float(np.std(alu['normal'][..., 0] / alu['normal'][..., 2])), 4),
            'aluminium_rms_slope_along': round(float(np.std(alu['normal'][..., 1] / alu['normal'][..., 2])), 4),
            'aluminium_mean_smoothness': round(float(alu['smoothness'].mean()), 4),
            'steel_mean_smoothness': round(float(steel['smoothness'].mean()), 4),
            'steel_scuff_share_bottom_6cm': round(float(steel['scuff'][:int(SIZE * .06 / .28)].mean()), 4),
            'steel_scuff_share_top_half': round(float(steel['scuff'][SIZE // 2:].mean()), 4),
            'mean_normal_length_by_mip_aluminium': [round(float(np.linalg.norm(m, axis=-1).mean()), 4) for m in mip_chain(alu['normal'])],
        },
        'fallback': {
            'aluminium': {'vertex_srgb': hex_of_linear(alu_lin), 'metallic': 1.0, 'smoothness': fallback['aluminium'],
                          'fit_rms_log': round(fit_a[1], 4), 'fit_worst_log': round(fit_a[2], 4), 'pairs_over_25pct': fit_a[3],
                          'isotropic_toksvig_smoothness': round(effective_smoothness(alu), 3),
                          'fitted_toksvig_k': round(ks['aluminium'], 3)},
            'steel': {'vertex_srgb': '%06x' % CURRENT['kick_srgb'], 'metallic': 0.0, 'smoothness': fallback['steel'],
                      'fit_rms_log': round(fit_s[1], 4), 'fit_worst_log': round(fit_s[2], 4), 'pairs_over_25pct': fit_s[3],
                      'isotropic_toksvig_smoothness': round(effective_smoothness(steel), 3),
                      'fitted_toksvig_k': round(ks['steel'], 3) if ks['steel'] >= 0 else None},
            'grid_pairs': len(view_grid()),
            'current_mullion_vs_brushed_rms_log': round(float(np.sqrt((cur_fit ** 2).mean())), 4),
            'current_mullion_vs_brushed_mean_log': round(float(cur_fit.mean()), 4),
        },
        'scenes': scene_table(alu, steel, fallback),
        'shimmer': sh,
        'storage': storage(),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--check', action='store_true', help='exit 1 if results.json is stale')
    p.add_argument('--export', metavar='DIR', help='write the two RGBA tiles as PNG to DIR (outside git)')
    a = p.parse_args(argv)
    result = compute()
    text = json.dumps(result, indent=1, ensure_ascii=False) + '\n'
    if a.export:
        export(a.export, brushed_aluminium(), painted_steel())
    if a.check:
        if not RESULTS.exists() or RESULTS.read_text() != text:
            print('results.json is stale; run shopmetal.py', file=sys.stderr)
            return 1
        print('results.json is current')
        return 0
    RESULTS.write_text(text)
    print('wrote', RESULTS)
    return 0


if __name__ == '__main__':
    sys.exit(main())
