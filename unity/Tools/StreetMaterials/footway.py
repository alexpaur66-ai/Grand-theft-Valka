"""Original weathered-asphalt footway tile and a measured comparison (tasks 233–235).

The target is the hill footways along Na Konvářce, which OpenStreetMap tags
`surface=asphalt` (two of them also `smoothness=bad`; see `osm-target.csv`).
The bake currently draws every pavement, including those, with
`Smichov/Mosaic` (`Tools/Smichov/street.py` PAVING['sidewalk']).

This script builds an original, deterministic, exactly periodic 2.85 m tile
(the same metres per tile as Mosaic) with a linear height channel in alpha,
the layout `PragueSurface.shader` reads for `TextureRelief()`. It measures
the tile beside `Mosaic.png` and `Asphalt.png` with the tests of
`Tools/MaterialStudy/study.py`, using each tile's own scale at several mip levels.

    python3 -I unity/Tools/StreetMaterials/footway.py            # rewrite results.json
    python3 -I unity/Tools/StreetMaterials/footway.py --check    # exit 1 if stale
    python3 -I unity/Tools/StreetMaterials/footway.py --preview /tmp/footway.png
    python3 -I unity/Tools/StreetMaterials/footway.py --bake     # update the Unity texture
"""
import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'MaterialStudy'))
import study  # noqa: E402  (shared periodic noise and measures)

UNITY = HERE.parents[1]
RES = UNITY / 'Assets/PragueDrive/Resources/Smichov'
RESULTS = HERE / 'results.json'

SIZE = 512           # pixels per edge: 5.57 mm per pixel
METRES = 2.85        # as Mosaic (street.py PAVING['sidewalk'])
SEED = 2331
# Relief scales that PragueSurface.shader applies to alpha (metres for 0..1).
RELIEF = {'asphalt_finish4': .0012, 'setts_finish5': .007, 'mosaic_finish6': .0029}
EXISTING = {'Mosaic': (2.85, 'mosaic_finish6'), 'Asphalt': (4.7, 'asphalt_finish4')}


def _periodic_cracks(rng, size, count, steps, step_px):
    """Meandering hairline cracks drawn as wrapped random walks."""
    mask = np.zeros((size, size))
    for _ in range(count):
        x, y = rng.uniform(0, size, 2)
        heading = rng.uniform(0, 2 * math.pi)
        width = rng.uniform(.6, 1.0)
        for _ in range(steps):
            heading += rng.normal(0, .28)
            for t in np.linspace(0, 1, int(step_px * 2) + 1):
                px, py = x + math.cos(heading) * step_px * t, y + math.sin(heading) * step_px * t
                i, j = int(py) % size, int(px) % size
                mask[i, j] = max(mask[i, j], width)
            x += math.cos(heading) * step_px
            y += math.sin(heading) * step_px
            if rng.random() < .04:          # occasional branch stub
                heading += rng.choice((-1, 1)) * rng.uniform(.6, 1.2)
    # Soften by one pixel, periodically, so mips keep a faint line.
    soft = (mask + .5 * (np.roll(mask, 1, 0) + np.roll(mask, -1, 0)
                         + np.roll(mask, 1, 1) + np.roll(mask, -1, 1)) * .25)
    return np.clip(soft, 0, 1)


def footway(seed=SEED, size=SIZE):
    """Return (albedo uint8 grey, height uint8) for one exactly periodic tile.

    Layers, all periodic and fixed by the seed:
    - binder mottling at 0.1–0.7 m, kept weak so the 2.85 m period fades at range;
    - aggregate at 1–2 px (5.6–11 mm, the size range of a fine surface course);
    - ravelled zones at 0.36 m and finer (smoothness=bad) where binder is lost: darker, lower, coarser;
    - a few hairline cracks, grooves in the height channel.
    No large patch or drain is drawn into the tile: those would repeat every
    2.85 m. The bake's own decals (Tools/Smichov/details.py) place patches and
    gullies on the road surface.
    """
    rng = np.random.default_rng(seed)
    mottling = study.fbm(rng, size, 4, 3, gain=.5)                  # 0.7 m and finer
    tint = study.value_noise(rng, size, size // 8)                   # 4.5 cm binder tone
    agg = study.value_noise(rng, size, size // 2) + .6 * study.value_noise(rng, size, size // 4)
    lift = study.value_noise(rng, size, size // 2)                   # chip tops, independent of tone
    stones = np.clip((agg - .35) * 1.6, 0, None)                      # exposed chippings
    ravel = study.smoothstep(.75, 1.45, study.fbm(rng, size, 8, 3, gain=.6))  # 0.36 m and finer
    pits = np.clip(-agg - .9, 0, None) * ravel
    cracks = _periodic_cracks(rng, size, 5, 34, 6.0)

    lum = (100 + 2.2 * mottling + 5 * tint + 16 * stones - 6 * ravel
           - 24 * pits - 22 * cracks)
    albedo = np.clip(np.round(lum), 0, 255).astype(np.uint8)
    h = (.55 + .03 * mottling + .30 * np.clip(lift, 0, None) + .10 * stones
         - .12 * ravel - .35 * pits - .45 * cracks)
    h = (h - h.min()) / (h.max() - h.min())
    height = np.round(h * 255).astype(np.uint8)
    return albedo, height


def read_existing(name):
    rgba = np.asarray(Image.open(RES / f'{name}.png').convert('RGBA'))
    lum = rgba[..., :3].astype(float) @ np.array([.2126, .7152, .0722])
    return lum, rgba[..., 3]


def even_crop(a):
    """Largest power-of-two square, so the box mip chain stays exact."""
    n = 1 << int(math.log2(min(a.shape)))
    return a[:n, :n]


def mip_chain(a, levels):
    chain = [a.astype(float)]
    for _ in range(levels):
        c = chain[-1]
        if c.shape[0] < 2 or c.shape[0] % 2:
            break
        chain.append(c.reshape(c.shape[0] // 2, 2, c.shape[1] // 2, 2).mean(axis=(1, 3)))
    return chain


def visible_period(lum, metres):
    """How strongly the tile period shows from a distance: contrast of 0.5 m and
    1 m block means relative to full contrast (lower is better)."""
    cv = lum.std() / lum.mean()
    return {
        'share_0_5m': round(study.distant_contrast(lum, metres, .5) / cv, 4),
        'share_1m': round(study.distant_contrast(lum, metres, 1.0) / cv, 4) if metres >= 2 else None,
        'lowfreq_share_ge_1m': round(study.lowfreq_share(lum, metres), 4),
    }


def normal_stats(height, metres, relief):
    n = study.normals(height, metres=metres, relief=relief)
    mean = n.reshape(-1, 3).mean(axis=0)
    tilt = np.degrees(np.arccos(np.clip(n[..., 2], -1, 1)))
    return {
        'relief_m': relief,
        'mean_tilt_deg': round(float(np.degrees(np.arctan2(math.hypot(mean[0], mean[1]), mean[2]))), 4),
        'p99_tilt_deg': round(float(np.percentile(tilt, 99)), 2),
        'max_tilt_deg': round(float(tilt.max()), 2),
    }


def measure(lum, height, metres, relief_key, full_size):
    relief = RELIEF[relief_key]
    out = {
        'metres': metres,
        'size_px': int(full_size),
        'mm_per_px': round(metres / full_size * 1000, 2),
        'mean_luminance': round(float(lum.mean()), 2),
        'std_luminance': round(float(lum.std()), 2),
        'seam_ratio': round(study.seam(lum)[0], 3),
        'seam_rank': round(study.seam(lum)[1], 3),
        'close_repeat_0_25m_to_half_tile': round(study.close_repeat(lum, metres), 4),
        'visible_period': visible_period(lum, metres),
        'height': {
            'seam_ratio': round(study.seam(height)[0], 3),
            'seam_rank': round(study.seam(height)[1], 3),
            'albedo_correlation': round(float(np.corrcoef(lum.ravel(), height.ravel().astype(float))[0, 1]), 4),
            'normals_at_shader_relief': normal_stats(height, metres, relief),
        },
    }
    # Mips: contrast kept per level, and normal strength kept per level
    # (box-filtered height, re-derived normals), up to 4 levels down.
    lc, hc = mip_chain(even_crop(lum), 4), mip_chain(even_crop(height.astype(float)), 4)
    s0 = lc[0].std()
    out['mips'] = []
    for k, (l, h) in enumerate(zip(lc, hc)):
        crop_m = metres * l.shape[0] * 2 ** k / full_size
        n = study.normals(np.round(h).astype(np.uint8), metres=crop_m, relief=relief)
        out['mips'].append({
            'level': k,
            'mm_per_px': round(metres / full_size * 2 ** k * 1000, 2),
            'contrast_kept': round(float(l.std() / s0), 4),
            'p99_tilt_deg': round(float(np.percentile(np.degrees(np.arccos(np.clip(n[..., 2], -1, 1))), 99)), 2),
        })
    return out


def bytes_full_chain(w, h, bpp):
    total = 0
    while True:
        total += w * h * bpp
        if w == 1 and h == 1:
            return int(total)
        w, h = max(1, w // 2), max(1, h // 2)


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def compare(seed=SEED):
    t = time.perf_counter()
    albedo, height = footway(seed)
    seconds = time.perf_counter() - t
    result = {
        'note': ('Measured by unity/Tools/StreetMaterials/footway.py. The candidate is an original '
                 'procedural tile, not committed as an image. Box-filtered mips, luminance only, '
                 'no Unity import or lighting. Byte counts are arithmetic for full mip chains.'),
        'candidate_footway': dict(measure(albedo.astype(float), height, METRES, 'asphalt_finish4', SIZE),
                                  seed=seed, albedo_sha256=sha(albedo), height_sha256=sha(height)),
        'candidate_footway_at_mosaic_relief': measure(albedo.astype(float), height, METRES,
                                                      'mosaic_finish6', SIZE)['height'],
    }
    for name, (metres, relief) in EXISTING.items():
        lum, alpha = read_existing(name)
        result[f'existing_{name}'] = measure(lum, alpha, metres, relief, lum.shape[0])
    result['memory_bytes_full_mip_chain'] = {
        'Mosaic_680_RGBA32_as_imported': bytes_full_chain(680, 680, 4),
        'Asphalt_768_RGBA32_as_imported': bytes_full_chain(768, 768, 4),
        'candidate_512_RGBA32': bytes_full_chain(512, 512, 4),
        'candidate_512_BC3': bytes_full_chain(512, 512, 1),
    }
    return result, seconds


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--check', action='store_true')
    p.add_argument('--preview', type=Path)
    p.add_argument('--bake', action='store_true', help='write the runtime Footway.png resource')
    args = p.parse_args(argv)
    if args.bake:
        if args.check or args.preview:
            p.error('--bake takes no other options')
        write_tile(RES / 'Footway.png')
        return 0
    result, seconds = compare()
    text = json.dumps(result, indent=1, ensure_ascii=False) + '\n'
    if args.preview:
        write_tile(args.preview)
    if args.check:
        same = RESULTS.exists() and RESULTS.read_text(encoding='utf-8') == text
        print('results.json current' if same else 'results.json STALE')
        return 0 if same else 1
    RESULTS.write_text(text, encoding='utf-8')
    print(f'wrote {RESULTS.name}; candidate generated in {seconds:.2f} s')
    return 0


def write_tile(path):
    albedo, height = footway()
    Image.fromarray(np.dstack((albedo, albedo, albedo, height))).save(path)


if __name__ == '__main__':
    sys.exit(main())
