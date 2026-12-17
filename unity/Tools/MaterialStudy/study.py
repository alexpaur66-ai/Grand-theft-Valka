"""Offline material tile maker and tester (tasks 152–154).

Builds an original, deterministic four-metre lime plaster tile with a linear
height channel, using the node ideas common to open procedural material tools
(periodic fractal noise, domain warp, thresholded patches, height-derived
normals), written independently here in numpy. It then measures that tile and
the existing district material `Smichov/FacadeLime.png` with the same tests:
close and distant repetition, seam error, normal direction and mip cost.

Nothing here touches the bake, the game code or the shader. The candidate tile
is never written into the repository; `--preview` writes it to a path you give.

    python3 -I unity/Tools/MaterialStudy/study.py            # rewrite results.json
    python3 -I unity/Tools/MaterialStudy/study.py --check    # exit 1 if stale
    python3 -I unity/Tools/MaterialStudy/study.py --preview /tmp/plaster.png
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[1]
LIME = UNITY / 'Assets/PragueDrive/Resources/Smichov/FacadeLime.png'
RESULTS = HERE / 'results.json'

SIZE = 1024          # pixels per tile edge, as FacadeLime
METRES = 4.0         # FacadeLime covers four metres (buildings.py: uv = metres / 4)
SEED = 1531
RELIEF_M = 0.002     # full alpha range in metres, the order of the paving reliefs


# Periodic noise ---------------------------------------------------------------

def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def value_noise(rng, size, cells_x, cells_y=None):
    """Smooth value noise with an integer lattice per tile, so it wraps exactly."""
    cells_y = cells_x if cells_y is None else cells_y
    lattice = rng.standard_normal((cells_y, cells_x))
    x = np.arange(size) * cells_x / size
    y = np.arange(size) * cells_y / size
    i, j = x.astype(int), y.astype(int)
    fx, fy = _fade(x - i), _fade(y - j)
    i1, j1 = (i + 1) % cells_x, (j + 1) % cells_y
    top = lattice[j][:, i] * (1 - fx) + lattice[j][:, i1] * fx
    bottom = lattice[j1][:, i] * (1 - fx) + lattice[j1][:, i1] * fx
    return top * (1 - fy)[:, None] + bottom * fy[:, None]


def fbm(rng, size, cells, octaves, gain=.5, stretch=1):
    """Fractal sum of periodic octaves. `stretch` > 1 elongates features vertically."""
    total, amp, norm = np.zeros((size, size)), 1.0, 0.0
    for o in range(octaves):
        c = cells * 2 ** o
        # Shift each octave by a random whole number of pixels. Quintic value
        # noise is flat at lattice points; aligned octaves would draw a grid.
        layer = value_noise(rng, size, c, max(1, c // stretch))
        total += amp * np.roll(layer, tuple(rng.integers(0, size, 2)), axis=(0, 1))
        norm += amp * amp
        amp *= gain
    return total / math.sqrt(norm)


def wrap_sample(field, dx, dy):
    """Bilinear lookup of a periodic field at (col + dx, row + dy), in pixels."""
    n = field.shape[0]
    rows, cols = np.indices(field.shape, dtype=float)
    x, y = cols + dx, rows + dy
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    x0, y0 = x0 % n, y0 % n
    x1, y1 = (x0 + 1) % n, (y0 + 1) % n
    return ((field[y0, x0] * (1 - fx) + field[y0, x1] * fx) * (1 - fy)
            + (field[y1, x0] * (1 - fx) + field[y1, x1] * fx) * fy)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# Candidate tile ---------------------------------------------------------------

def plaster(seed=SEED, size=SIZE):
    """Return (albedo uint8 HxW, height uint8 HxW). Original, deterministic.

    Pixel scale is METRES / size (3.9 mm at 1024). The design keeps the
    lowest-frequency albedo weak, because the tile period (4 m) is what a
    driver sees repeat along a long façade.
    """
    rng = np.random.default_rng(seed)
    px = METRES / size
    # Trowel undulation (0.3–1 m), warped so the lattice is not visible.
    warp_x = fbm(rng, size, 4, 3) * (0.18 / px)
    warp_y = fbm(rng, size, 4, 3) * (0.18 / px)
    trowel = wrap_sample(fbm(rng, size, 6, 4, .55), warp_x, warp_y)
    # Patched repairs: raised plateaus with soft edges, 0.2–0.6 m across.
    repair_field = wrap_sample(fbm(rng, size, 10, 3, .5), warp_y * .5, warp_x * .5)
    repair = smoothstep(1.05, 1.25, repair_field)
    # Aggregate grain, 4–16 mm, and a softer 0.1–0.4 m mottling.
    grain = fbm(rng, size, 256, 2, .6)
    mottle = fbm(rng, size, 16, 3, .6)
    # Sparse pits: thresholded fine noise.
    pit_field = value_noise(rng, size, 256)
    pits = smoothstep(2.1, 2.6, pit_field)
    # Hairline cracks: thin bands along warped zero crossings, kept rare.
    crack_field = wrap_sample(fbm(rng, size, 5, 4, .6), warp_x * 1.6, warp_y * 1.6)
    crack_gate = smoothstep(.9, 1.3, fbm(rng, size, 3, 2))
    cracks = (1 - smoothstep(.0, .035, np.abs(crack_field))) * crack_gate
    height = (.30 * trowel + .55 * repair + .22 * grain - .9 * pits - .7 * cracks)
    # Albedo: limewash with vertical runoff streaks and chalky aggregate.
    runoff = fbm(rng, size, 24, 3, .55, stretch=8)
    wash = fbm(rng, size, 3, 2, .5)
    albedo = (232 + 1.2 * wash + 3.0 * runoff + 4 * mottle + 9 * grain
              - 6 * smoothstep(.8, 1.8, runoff + .25 * trowel)
              + 2 * repair - 26 * pits - 14 * cracks)
    h = height - height.min()
    h = h / h.max()
    return (np.clip(albedo, 98, 255).astype(np.uint8),
            np.clip(np.round(h * 255), 0, 255).astype(np.uint8))


# Measurements -----------------------------------------------------------------

def luminance(path_or_array):
    if isinstance(path_or_array, np.ndarray):
        return path_or_array.astype(float)
    rgb = np.asarray(Image.open(path_or_array).convert('RGB'), dtype=float)
    return rgb @ np.array([.2126, .7152, .0722])


def seam(a):
    """Compare the wrap edge with every interior pair of neighbouring rows or
    columns. Returns (ratio, rank) for the worse axis: `ratio` is the wrap
    edge's mean |difference| over the median interior pair, `rank` the share of
    interior pairs that differ at least as much. A visible seam has a ratio well
    above 1 and a rank near 0; a seamless tile sits among its interior pairs."""
    a = a.astype(float)
    worst = None
    for axis in (0, 1):
        pairs = np.abs(np.diff(a, axis=axis)).mean(axis=1 - axis)
        edge = float(np.abs(np.take(a, 0, axis=axis) - np.take(a, -1, axis=axis)).mean())
        ratio = edge / max(float(np.median(pairs)), 1e-12)
        rank = float((pairs >= edge).mean())
        if worst is None or ratio > worst[0]:
            worst = (ratio, rank)
    return worst


def seam_ratio(a):
    return seam(a)[0]


def autocorrelation(a):
    a = a - a.mean()
    f = np.fft.rfft2(a)
    ac = np.fft.irfft2(f * np.conj(f), s=a.shape)
    return ac / ac[0, 0]


def close_repeat(a, metres=METRES, lo=.25, hi=None):
    """Largest normalised circular autocorrelation at lags between `lo` m and half
    the tile. A tile that repeats a motif inside itself scores high."""
    n = a.shape[0]
    hi = metres / 2 if hi is None else hi
    ac = autocorrelation(a)
    k = np.minimum(np.arange(n), n - np.arange(n)) * metres / n
    dist = np.hypot(k[:, None], k[None, :])
    band = (dist >= lo) & (dist <= hi)
    return float(ac[band].max())


def distant_contrast(a, metres=METRES, block=.5):
    """Coefficient of variation of `block`-metre means: the pattern left when the
    tile is seen from far away, which then repeats every tile."""
    n = a.shape[0]
    b = int(round(n * block / metres))
    m = a[:n - n % b, :n - n % b].reshape(n // b, b, n // b, b).mean(axis=(1, 3))
    return float(m.std() / m.mean())


def lowfreq_share(a, metres=METRES, wavelength=1.0):
    """Share of variance at wavelengths of `wavelength` m or more."""
    a = a - a.mean()
    p = np.abs(np.fft.fft2(a)) ** 2
    n = a.shape[0]
    f = np.fft.fftfreq(n, d=metres / n)
    r = np.hypot(f[:, None], f[None, :])
    keep = (r > 0) & (r <= 1 / wavelength)
    return float(p[keep].sum() / p[r > 0].sum())


def mips(a):
    """Box-filtered chain to 1 × 1, as a list of float arrays."""
    chain = [a.astype(float)]
    while chain[-1].shape[0] > 1:
        c = chain[-1]
        chain.append(c.reshape(c.shape[0] // 2, 2, c.shape[1] // 2, 2).mean(axis=(1, 3)))
    return chain


def mip_contrast(a):
    """Standard deviation of each mip level relative to level 0."""
    chain = mips(a)
    s0 = chain[0].std()
    return [round(float(c.std() / s0), 4) for c in chain]


def mip_bytes(size, bytes_per_pixel):
    total, s = 0, size
    while s >= 1:
        total += s * s * bytes_per_pixel
        s //= 2
    return int(total)


def normals(height_u8, metres=METRES, relief=RELIEF_M):
    """Tangent-space normals from a linear height map, OpenGL / Unity convention
    (+X right, +Y towards the top of the image = +V, +Z out of the wall).
    Uses periodic central differences, so the result wraps like the tile."""
    h = height_u8.astype(float) / 255 * relief
    step = metres / h.shape[0]
    dhdx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) / (2 * step)
    # Image rows grow downwards while V grows upwards.
    dhdv = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) / (2 * step)
    n = np.stack([-dhdx, -dhdv, np.ones_like(h)], axis=-1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def normal_stats(height_u8, relief=RELIEF_M):
    n = normals(height_u8, relief=relief)
    mean = n.reshape(-1, 3).mean(axis=0)
    tilt = np.degrees(np.arccos(np.clip(n[..., 2], -1, 1)))
    return {
        'relief_m': relief,
        'mean_normal': [round(float(v), 5) for v in mean],
        'mean_tilt_deg': round(float(np.degrees(np.arctan2(math.hypot(mean[0], mean[1]), mean[2]))), 4),
        'p99_tilt_deg': round(float(np.percentile(tilt, 99)), 2),
        'max_tilt_deg': round(float(tilt.max()), 2),
        'seam_ratio_x': round(seam(n[..., 0])[0], 3),
        'seam_ratio_y': round(seam(n[..., 1])[0], 3),
    }


def as_height(lum):
    lo, hi = lum.min(), lum.max()
    return np.round((lum - lo) / (hi - lo) * 255).astype(np.uint8)


def measure(lum, height=None):
    out = {
        'size_px': int(lum.shape[0]),
        'mean_luminance': round(float(lum.mean()), 2),
        'std_luminance': round(float(lum.std()), 2),
        'seam_ratio': round(seam(lum)[0], 3),
        'seam_rank': round(seam(lum)[1], 3),
        'close_repeat_max_autocorr_0_25_to_2m': round(close_repeat(lum), 4),
        'distant_contrast_cv_0_5m_blocks': round(distant_contrast(lum), 5),
        'distant_contrast_cv_1m_blocks': round(distant_contrast(lum, block=1.0), 5),
        'lowfreq_share_ge_1m': round(lowfreq_share(lum), 4),
        # Contrast that survives at distance, relative to the full-resolution
        # contrast, so tiles of different overall contrast compare fairly.
        'distant_share_0_5m': round(distant_contrast(lum) / (lum.std() / lum.mean()), 4),
        'mip_contrast': mip_contrast(lum),
        'height_channel': height is not None,
    }
    if height is not None:
        out['height'] = {
            'seam_ratio': round(seam(height)[0], 3),
            'seam_rank': round(seam(height)[1], 3),
            'albedo_correlation': round(float(np.corrcoef(lum.ravel(), height.ravel())[0, 1]), 4),
            'close_repeat_max_autocorr_0_25_to_2m': round(close_repeat(height.astype(float)), 4),
            'normals': normal_stats(height),
        }
    return out


def compare(seed=SEED):
    t = time.perf_counter()
    albedo, height = plaster(seed)
    seconds = time.perf_counter() - t
    lime = luminance(LIME)
    n = SIZE
    return {
        'note': ('Measured by unity/Tools/MaterialStudy/study.py. Candidate is an original '
                 'procedural tile, not committed as an image. Mip sizes are arithmetic for a '
                 'full chain; GPU formats are what Unity would use, not measured in Unity.'),
        'tile': {'metres': METRES, 'size_px': n, 'mm_per_px': round(METRES / n * 1000, 3)},
        'existing_FacadeLime': measure(lime),
        # The "height from diffuse" route of browser normal-map tools, applied
        # to the existing tile: every stain would also become a dent.
        'existing_FacadeLime_luminance_as_height': measure(lime, as_height(lime))['height'],
        'candidate_plaster': dict(measure(albedo.astype(float), height), seed=seed),
        'mip_cost_bytes': {
            'RGB24_uncompressed_existing_import': mip_bytes(n, 3),
            'RGBA32_uncompressed_with_height_in_alpha': mip_bytes(n, 4),
            'BC1_rgb': mip_bytes(n, .5),
            'BC3_rgba_with_height': mip_bytes(n, 1),
            'R8_separate_height': mip_bytes(n, 1),
            'BC4_separate_height': mip_bytes(n, .5),
        },
        'albedo_sha256_of_candidate': _sha(albedo),
        'height_sha256_of_candidate': _sha(height),
    }, seconds


def _sha(a):
    import hashlib
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--check', action='store_true', help='exit 1 if results.json is stale')
    p.add_argument('--preview', type=Path, help='write the candidate RGBA tile here (not in git)')
    p.add_argument('--seed', type=int, default=SEED)
    args = p.parse_args(argv)
    result, seconds = compare(args.seed)
    text = json.dumps(result, indent=1, ensure_ascii=False) + '\n'
    if args.preview:
        albedo, height = plaster(args.seed)
        Image.fromarray(np.dstack([albedo, albedo, albedo, height])).save(args.preview)
        print('wrote', args.preview)
    if args.check:
        if not RESULTS.is_file() or RESULTS.read_text() != text:
            print('results.json is stale: run study.py', file=sys.stderr)
            return 1
        print('results.json is current')
        return 0
    if args.seed == SEED and not args.preview:
        RESULTS.write_text(text)
        print('wrote', RESULTS.relative_to(UNITY.parent))
    print(f'candidate generated in {seconds:.2f} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
