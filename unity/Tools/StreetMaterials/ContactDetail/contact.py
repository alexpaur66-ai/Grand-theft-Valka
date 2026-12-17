"""Arm's-length contact detail for the asphalt finish (tasks 404–406).

The Na Konvářce road draws `Smichov/Asphalt` with 1.2 mm relief in alpha.
Asphalt repeats every 4.7 m at 768 px, so each texel covers 6.12 mm. The
footway pilot has a separate base material and keeps its existing finish.

This script builds an original second layer: a 0.64 m tile at 256 px
(2.5 mm per pixel) holding fine chippings and binder pores. It is sampled in
world space at an angle and scale that share no period with the 4.7 m base,
multiplies the albedo around 1.0 and adds height around 0. The production
shader fades coverage with distance and projected footprint. Geometry, UVs
and material joins stay in the baked packs.

It renders offline comparisons with a small numpy ray caster (ground plane,
trilinear sampling over full mip chains, simple sun + sky + wet film) and
measures aliasing, tiling, memory and cost.

    python3 -I unity/Tools/StreetMaterials/ContactDetail/contact.py            # rewrite results.json
    python3 -I unity/Tools/StreetMaterials/ContactDetail/contact.py --check    # exit 1 if stale
    python3 -I unity/Tools/StreetMaterials/ContactDetail/contact.py --views views.png
    python3 -I unity/Tools/StreetMaterials/ContactDetail/contact.py --tile /tmp/ContactDetail.png
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'MaterialStudy'))
import study  # noqa: E402  (shared periodic value noise)

UNITY = HERE.parents[2]
BASE = UNITY / 'Assets/PragueDrive/Resources/Smichov/Asphalt.png'
RESULTS = HERE / 'results.json'

SIZE = 256            # 2.5 mm per pixel
METRES = 0.64         # detail tile edge
ANGLE_DEG = 23.0      # rotation of the detail lattice against the road grid
BASE_METRES = 4.7     # street.py PAVING['asphalt']
BASE_RELIEF = .0012   # PragueSurface.shader finish 4
DETAIL_RELIEF = .0010 # added relief for the detail height, metres for 0..1
ALBEDO_SWING = .5     # maximum factor for the signed albedo modulation
SEED = 4041


# ---------------------------------------------------------------- tile

def detail(seed=SEED, size=SIZE):
    """Return (albedo_mod uint8, height uint8): an exactly periodic tile whose
    channels average 128 (neutral) to within one code value."""
    rng = np.random.default_rng(seed)
    chips = study.value_noise(rng, size, size // 2)          # 5 mm cells
    chips2 = study.value_noise(rng, size, size // 4)         # 10 mm cells
    tops = study.value_noise(rng, size, size // 2)           # chip height, independent of tone
    pores = study.value_noise(rng, size, size)               # 2.5 mm binder voids
    binder = study.fbm(rng, size, 8, 2, gain=.5)             # 8 cm film thickness
    stone = study.value_noise(rng, size, size // 4)          # chip colour, independent of height
    exposed = study.smoothstep(.15, .75, .65 * chips + .55 * chips2 + .25 * binder)
    void = study.smoothstep(.55, 1.1, -pores) * (1 - exposed)
    tone = .9 * exposed * (.3 + .7 * np.clip(stone + .5, 0, 1)) - .5 * void + .1 * binder
    height = .8 * exposed * (.5 + .5 * np.clip(tops + .5, 0, 1)) - .9 * void + .05 * binder

    def neutral(a, spread):
        a = a - a.mean()
        a = a / (np.abs(a).max() + 1e-9) * spread
        q = np.clip(np.round(128 + a), 0, 255)
        q += np.round(128 - q.mean())                          # recentre after rounding
        return np.clip(q, 0, 255).astype(np.uint8)
    return neutral(tone, 70), neutral(height, 120)


def mip_chain(a):
    """Full box-filtered chain down to 1x1 (#243's study stopped at 1x8)."""
    chain = [a.astype(np.float32)]
    while chain[-1].shape[0] > 1 or chain[-1].shape[1] > 1:
        c = chain[-1]
        h, w = c.shape[:2]
        c = c[:h - h % 2 or 1, :w - w % 2 or 1]
        h2, w2 = max(1, h // 2), max(1, w // 2)
        fy, fx = (2 if h > 1 else 1), (2 if w > 1 else 1)
        chain.append(c.reshape(h2, fy, w2, fx, *c.shape[2:]).mean(axis=(1, 3)))
    return chain


def bytes_chain(w, h, bpp):
    total = 0
    while True:
        total += w * h * bpp
        if w == 1 and h == 1:
            return total
        w, h = max(1, w // 2), max(1, h // 2)


# ---------------------------------------------------------------- sampling

def bilinear(img, u, v):
    """Wrapped bilinear sample; u, v in tiles; img (H, W[, C]) float."""
    h, w = img.shape[:2]
    x = (u % 1.0) * w - .5
    y = (v % 1.0) * h - .5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    if img.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    x0 %= w
    y0 %= h
    x1, y1 = (x0 + 1) % w, (y0 + 1) % h
    return ((img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy)
            + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy)


def trilinear(chain, u, v, footprint_texels):
    """Isotropic trilinear: mip from the pixel footprint in level-0 texels."""
    lod = np.clip(np.log2(np.maximum(footprint_texels, 1e-6)), 0, len(chain) - 1)
    lo = np.floor(lod).astype(int)
    t = lod - lo
    out = None
    for k in np.unique(np.concatenate([lo, np.minimum(lo + 1, len(chain) - 1)])):
        s = bilinear(chain[k], u, v)
        wgt = np.where(lo == k, 1 - t, 0) + np.where(np.minimum(lo + 1, len(chain) - 1) == k, t, 0)
        if k == len(chain) - 1:
            wgt = np.where(lo == k, 1.0, wgt)
        if s.ndim == 3:
            wgt = wgt[..., None]
        out = s * wgt if out is None else out + s * wgt
    return out, lod


def detail_uv(x, z):
    a = math.radians(ANGLE_DEG)
    c, s = math.cos(a), math.sin(a)
    return (c * x - s * z) / METRES, (s * x + c * z) / METRES


def linear_rgba(rgba8):
    """Decode base RGB before filtering. The authored alpha is linear height."""
    rgba = rgba8.astype(np.float32) / 255.0
    rgb = rgba[..., :3]
    rgba[..., :3] = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    return rgba


# ---------------------------------------------------------------- renderer

def camera_rays(w, h, eye_y, pitch_deg, fov_deg=60.0, display_h=None):
    j, i = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5)
    f = ((display_h or h) / 2) / math.tan(math.radians(fov_deg) / 2)
    d = np.stack([(j - w / 2) / f, -(i - h / 2) / f, np.ones_like(j)], -1)
    p = math.radians(pitch_deg)
    cy, sy = math.cos(p), math.sin(p)
    d = np.stack([d[..., 0], d[..., 1] * cy + d[..., 2] * sy, -d[..., 1] * sy + d[..., 2] * cy], -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    t = np.where(d[..., 1] < -1e-4, eye_y / -np.minimum(d[..., 1], -1e-4), np.inf)
    return d, t, f


def render(view, tex, with_detail, wet, x0=0.0, z0=0.0):
    """Render one view; returns linear RGB float image (sky where no hit)."""
    w, h, eye_y, pitch = view['w'], view['h'], view['eye'], view['pitch']
    d, t, f = camera_rays(w, h, eye_y, pitch, display_h=view.get('display_h'))
    hit = np.isfinite(t)
    tt = np.where(hit, t, 1.0)
    x = x0 + d[..., 0] * tt
    z = z0 + d[..., 2] * tt
    # Pixel footprint on the ground (metres): distance / focal / |cos incidence|,
    # the isotropic estimate (max axis) a GPU without anisotropy would use.
    cos_i = np.maximum(-d[..., 1], 1e-3)
    foot_m = tt / f / cos_i
    base_rgba, lod_b = trilinear(tex['base'], x / BASE_METRES, z / BASE_METRES,
                                 foot_m / (BASE_METRES / tex['base'][0].shape[0]))
    albedo = base_rgba[..., :3]
    hgt = base_rgba[..., 3] * BASE_RELIEF
    if with_detail:
        du, dv = detail_uv(x, z)
        footprint = foot_m / (METRES / SIZE)
        det, _ = trilinear(tex['detail'], du, dv, footprint)
        strength = (1 - study.smoothstep(4, 64, footprint**2)) * (1 - study.smoothstep(5, 12, tt))
        grain = (det - 128) * (strength / 255.0)[..., None]
        albedo = albedo * (1 + 2 * ALBEDO_SWING * grain[..., 0:1])
        hgt = hgt + grain[..., 1] * DETAIL_RELIEF
    # Screen-space height gradient -> normal (as TextureRelief does with ddx/ddy).
    near = 1 - study.smoothstep(17, 32, tt)
    gx = np.zeros_like(hgt)
    gz = np.zeros_like(hgt)
    dxw = np.gradient(x, axis=1)
    dzw = np.gradient(z, axis=0)
    dhx = np.gradient(hgt, axis=1)
    dhz = np.gradient(hgt, axis=0)
    gx = dhx / np.where(np.abs(dxw) > 1e-6, dxw, 1e-6)
    gz = dhz / np.where(np.abs(dzw) > 1e-6, dzw, 1e-6)
    k = near * (1 - .62 * wet)
    n = np.stack([-gx * k, np.ones_like(gx), -gz * k], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    sun = np.array([.45, .72, .53])
    sun /= np.linalg.norm(sun)
    vdir = -d
    lam = np.clip(n @ sun, 0, None)
    paint = albedo * (1 - .54 * wet)
    sky_amb = np.array([.36, .42, .50])
    col = paint * (lam[..., None] * np.array([1.0, .96, .88]) * 1.6 + sky_amb * .5)
    gloss = .23 + .47 * wet
    r = 2 * (n * vdir).sum(-1, keepdims=True) * n - vdir
    fres = .04 + .96 * (1 - np.clip((n * vdir).sum(-1), 0, 1)) ** 5
    env = np.where(r[..., 1:2] > 0, np.array([.43, .55, .70]) * (.6 + .4 * r[..., 1:2]),
                   np.array([.07, .074, .08]))
    spec_sun = np.clip((r * sun).sum(-1), 0, 1) ** (8 + 400 * gloss ** 4) * (gloss ** 2) * 6
    col = col + (fres * gloss)[..., None] * env + spec_sun[..., None] * np.array([1, .96, .88])
    sky = np.array([.55, .68, .85])
    col = np.where(hit[..., None], col, sky)
    return col, {'x': x, 'z': z, 't': np.where(hit, t, np.nan), 'lod_base': lod_b}


def to_srgb8(c):
    c = np.clip(c, 0, None)
    c = c / (1 + c * .35)                      # gentle tone map
    encoded = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    return np.round(np.clip(encoded, 0, 1) * 255).astype(np.uint8)


VIEWS = {
    # Each view is a 320 x 200 pixel crop from the centre of a 1920 x 1200
    # frame with a 60 degree vertical field of view, so texel-per-pixel
    # density is that of a real desktop frame.
    # Crouched / stepping out: eye 1.0 m, looking 50 deg down; road at 1.2–1.4 m.
    'near': {'w': 320, 'h': 200, 'display_h': 1200, 'eye': 1.0, 'pitch': -50.0},
    # Standing, looking along the road: ground 6.7–28 m, where aliasing shows.
    'oblique': {'w': 320, 'h': 200, 'display_h': 1200, 'eye': 1.7, 'pitch': -9.0},
}


def textures():
    with Image.open(BASE) as image:
        base = linear_rgba(np.asarray(image.convert('RGBA')))
    alb, hgt = detail()
    det = np.stack([alb, hgt], -1).astype(np.float32)
    return {'base': mip_chain(base), 'detail': mip_chain(det), 'raw': (alb, hgt)}


# ---------------------------------------------------------------- measures

def supersampled(view, tex, with_detail, wet, n=4):
    """Reference: n x n jittered sub-pixels, each sampled at a 1/n footprint."""
    big = dict(view, w=view['w'] * n, h=view['h'] * n, display_h=view['display_h'] * n)
    img, _ = render(big, tex, with_detail, wet)
    return img.reshape(view['h'], n, view['w'], n, 3).mean(axis=(1, 3))


def aliasing(view, tex, with_detail, shimmer=True):
    """RMSE (8-bit sRGB) of the trilinear frame against a 4x4 supersampled
    reference, and frame-to-frame shimmer for a 2 cm camera step, in the
    far band (> 15 m) and overall."""
    a, info = render(view, tex, with_detail, 0.0)
    ref = supersampled(view, tex, with_detail, 0.0)
    b, _ = render(view, tex, with_detail, 0.0, z0=.02)
    s8 = lambda c: to_srgb8(c).astype(float)
    far = np.nan_to_num(info['t'], nan=0) > 15
    ground = np.isfinite(info['t'])
    out = {}
    for name, m in (('ground', ground), ('beyond_15m', far)):
        if m.sum() == 0:
            continue
        out[name] = {
            'rmse_vs_4x4_reference': round(float(np.sqrt(((s8(a) - s8(ref))[m] ** 2).mean())), 3),
            **({'shimmer_2cm_step_mean_abs': round(float(np.abs(s8(a) - s8(b))[m].mean()), 3)} if shimmer else {}),
            'pixels': int(m.sum()),
        }
    return out


def mip_energy(chain, channel):
    """Std of a channel per mip level, relative to level 0 (energy kept)."""
    s0 = chain[0][..., channel].std()
    return [round(float(c[..., channel].std() / s0), 4) for c in chain]


def tiling(tex, with_detail):
    """Normalised autocorrelation of rendered top-down albedo at the base
    period (4.7 m along x), from an 9.4 m x 2 m strip at 5 mm, at mip 0.
    1.0 = the 4.7 m repeat is exact; lower = broken up."""
    xs = np.arange(0, 9.4, .005)
    zs = np.arange(0, 2.0, .005)
    X, Z = np.meshgrid(xs, zs)
    base = bilinear(tex['base'][0], X / BASE_METRES, Z / BASE_METRES)
    lum = base[..., :3] @ np.array([.2126, .7152, .0722])
    if with_detail:
        du, dv = detail_uv(X, Z)
        det = bilinear(tex['detail'][0], du, dv)
        lum = lum * (1 + 2 * ALBEDO_SWING * (det[..., 0] - 128) / 255.0)
    half = len(xs) // 2
    a, b = lum[:, :half], lum[:, half:half * 2]
    a, b = a - a.mean(), b - b.mean()
    return round(float((a * b).sum() / math.sqrt((a * a).sum() * (b * b).sum())), 4)


def near_texel_density():
    """Texels per screen pixel at the centre of the near view (ground 1.31 m)."""
    view = VIEWS['near']
    d, t, f = camera_rays(view['w'], view['h'], view['eye'], view['pitch'], display_h=view['display_h'])
    i, j = view['h'] // 2, view['w'] // 2
    foot = t[i, j] / f / max(-d[i, j, 1], 1e-3)
    return {
        'centre_distance_m': round(float(t[i, j]), 3),
        'footprint_mm_per_pixel_1920x1200': round(float(foot * 1000), 3),
        'base_mm_per_texel': round(BASE_METRES / 768 * 1000, 2),
        'detail_mm_per_texel': round(METRES / SIZE * 1000, 2),
    }


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def compare():
    tex = textures()
    alb, hgt = tex['raw']
    seam = lambda a: round(study.seam(a.astype(float))[0], 3)
    res = {
        'note': ('Offline NumPy surface study. Base RGB is decoded from sRGB before filtering. '
                 'Base alpha and both detail channels remain linear. Original procedural tile.'),
        'detail_tile': {
            'size_px': SIZE, 'metres': METRES, 'mm_per_px': round(METRES / SIZE * 1000, 2),
            'angle_deg': ANGLE_DEG, 'seed': SEED,
            'albedo_mean': round(float(alb.mean()), 3), 'height_mean': round(float(hgt.mean()), 3),
            'albedo_std': round(float(alb.std()), 2), 'height_std': round(float(hgt.std()), 2),
            'seam_ratio_albedo': seam(alb), 'seam_ratio_height': seam(hgt),
            'albedo_height_correlation': round(float(np.corrcoef(alb.ravel(), hgt.ravel())[0, 1]), 4),
            'mip_levels': len(tex['detail']),
            'mip_energy_albedo': mip_energy(tex['detail'], 0),
            'mip_energy_height': mip_energy(tex['detail'], 1),
            'last_mip_value': [round(float(v), 3) for v in tex['detail'][-1].reshape(-1)],
            'sha256_albedo': sha(alb), 'sha256_height': sha(hgt),
        },
        'base_mip_energy_luminance': mip_energy(
            [c[..., :3] @ np.array([.2126, .7152, .0722])[..., None] for c in tex['base']], 0),
        'texel_density': near_texel_density(),
        'memory_bytes_full_chain': {
            'detail_RG16_uncompressed': bytes_chain(SIZE, SIZE, 2),
            'detail_RGBA32_uncompressed': bytes_chain(SIZE, SIZE, 4),
            'detail_BC5': sum(max(1, (SIZE >> k) // 4) ** 2 * 16 for k in range(9)),
            'base_Asphalt_RGBA32_for_scale': bytes_chain(768, 768, 4),
        },
        'tiling_autocorrelation_at_4_7m': {
            'base_only': tiling(tex, False), 'with_detail': tiling(tex, True)},
        'aliasing_oblique_day': {
            'base_only': aliasing(VIEWS['oblique'], tex, False),
            'with_detail': aliasing(VIEWS['oblique'], tex, True)},
        'aliasing_near_day': {
            # No shimmer here: at 1.3 m a 2 cm step moves the content itself.
            'base_only': aliasing(VIEWS['near'], tex, False, shimmer=False),
            'with_detail': aliasing(VIEWS['near'], tex, True, shimmer=False)},
        'shader_cost': {
            'max_extra_fetches_per_near_road_pixel': 1,
            'extra_samplers': 0,
            'note': ('Reuses sampler_BaseMap. The production shader skips the fetch at 12 m or '
                     'a projected footprint of eight texels and during reflection capture.'),
        },
    }
    return res, tex


def contact_sheet(tex, path):
    rows = []
    for vname in ('near', 'oblique'):
        cells = []
        for wet in (0.0, 1.0):
            for det in (False, True):
                img, _ = render(VIEWS[vname], tex, det, wet)
                cells.append(to_srgb8(img))
                cells.append(np.full((VIEWS[vname]['h'], 4, 3), 255, np.uint8))
        rows.append(np.concatenate(cells[:-1], 1))
        rows.append(np.full((4, rows[-1].shape[1], 3), 255, np.uint8))
    Image.fromarray(np.concatenate(rows[:-1], 0)).save(path, quality=88)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--views', type=Path)
    ap.add_argument('--tile', type=Path)
    a = ap.parse_args(argv)
    res, tex = compare()
    text = json.dumps(res, indent=1, ensure_ascii=False) + '\n'
    if a.tile:
        alb, hgt = tex['raw']
        Image.fromarray(np.stack([alb, hgt, np.full_like(alb, 128), np.full_like(alb, 255)], -1)).save(a.tile)
    if a.views:
        contact_sheet(tex, a.views)
    if a.check:
        if not RESULTS.exists() or RESULTS.read_text() != text:
            print('results.json is stale')
            return 1
        print('results.json current')
        return 0
    if not a.views and not a.tile:
        RESULTS.write_text(text)
        print(f'wrote {RESULTS}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
