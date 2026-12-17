"""Road marking study (tasks 299–301): mip coverage, legibility and a worn zebra.

Reads the shipped Paint, Asphalt textures and the production zebra layout from
Tools/Smichov (markings.crossing_stripes) and the tactile strips (tactile.strip).
Writes only results.json next to this file. Original code; no third-party code.

    python3 -I unity/Tools/MaterialStudy/Markings/study.py           # rewrite results.json
    python3 -I unity/Tools/MaterialStudy/Markings/study.py --check   # exit 1 if stale
    python3 -I unity/Tools/MaterialStudy/Markings/study.py --preview /tmp/zebra.png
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
SMICHOV = HERE.parents[1] / 'Smichov'
RES = HERE.parents[2] / 'Assets/PragueDrive/Resources/Smichov'
OUT = HERE / 'results.json'

CLIP = 0.47            # PragueSurface.shader: clip(paint.a - 0.47), vertex alpha 255
ANISO = 8              # Paint.png.meta aniso
SCREEN_H = 1080        # assumed 1080p output, vertical pixels
VFOV = 68.0            # CabinLook.FieldOfView (vertical, degrees)
EYES = {'driver': 1.1, 'walker': 1.65}   # metres above the road; driver is an estimate
DISTANCES = (5, 10, 15, 20, 30, 40, 60)
BARS = {'zebra bar': 0.51, 'lane dash': 0.135}   # markings.py stripe widths, metres
SRGB_PAINT, SRGB_ROAD = None, None

# The Anděl crossing chosen for the bake: the Plzeňská zebra at route metre
# 97.96 (data/crossings.csv), next to tram platforms A and B with tactile strips.
BAKE_NEAR = (-95.76, -7.449)
PX = 0.02              # bake resolution, metres per pixel
TRACK_HALF = 0.78      # estimated passenger-car half track, metres
WEAR_SIGMA = 0.17      # width of a worn wheel path, metres (design choice)
WEAR_MAX = 0.55        # share of paint lost at a wheel-path centre (design choice)
MIN_CONTRAST_SHARE = 0.5   # worn bar keeps at least half the fresh Weber contrast


def linear(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def luminance(rgb):
    r, g, b = linear(rgb)
    return .2126 * r + .7152 * g + .0722 * b


def _halve(a, axis):
    """Box filter one axis. A single texel is already at the minimum."""
    x = np.moveaxis(a, axis, 0)
    n = x.shape[0]
    if n == 1:
        return a
    if n % 2 == 0:
        y = (x[::2] + x[1::2]) * .5
    else:
        # Integrate fractional end texels instead of discarding the last
        # row or column of the non-power-of-two prototype mask.
        ends = np.linspace(0, n, n // 2 + 1)
        j = np.minimum(ends.astype(int), n-1)
        area = np.vstack((np.zeros_like(x[0]), np.cumsum(x, axis=0)))
        edge = area[j] + (ends-j)[:, None] * x[j]
        y = np.diff(edge, axis=0) / (n / (n // 2))
    return np.moveaxis(y, 0, axis)


def mips(alpha):
    """Full box-filtered chain down to 1 × 1, as floats in 0..1."""
    chain = [alpha.astype(np.float64)]
    while chain[-1].size > 1:
        chain.append(_halve(_halve(chain[-1], 1), 0))
    return chain


def coverage(alpha, scale=1.0):
    return float((np.clip(alpha * scale, 0, 1) >= CLIP).mean())


def preserve(chain):
    """Scale each level's alpha so its alpha-test coverage matches level 0.

    Bisection on one scale per level: the idea behind 'preserve coverage'
    mips (Unity's mipMapsPreserveCoverage; Castaño's NVTT scaleAlphaToCoverage).
    Written here from the description, not copied.
    """
    target = coverage(chain[0])
    out, scales = [chain[0]], [1.0]
    for a in chain[1:]:
        lo, hi = 0.0, 8.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if coverage(a, mid) < target:
                lo = mid
            else:
                hi = mid
        out.append(np.clip(a * hi, 0, 1))
        scales.append(hi)
    return out, scales


def level(d, eye, metres_per_texel):
    """Mip level for a stripe running away from the viewer (anisotropic)."""
    f = (SCREEN_H / 2) / math.tan(math.radians(VFOV / 2))
    across = (d / f) / metres_per_texel                 # texels per pixel sideways
    along = (d * d / (eye * f)) / metres_per_texel      # texels per pixel in depth
    big, small = max(across, along), min(across, along)
    ratio = min(big / small, ANISO)
    return max(0.0, math.log2(big / ratio))


def sample(chain, lam):
    """Trilinear filtering at level-zero texel centres, repeat in U and V."""
    height, width = chain[0].shape

    def axis(count, size):
        xy = (np.arange(count) + .5) * (size/count) - .5
        base = np.floor(xy).astype(int)
        return base % size, (base+1) % size, xy - base

    def bilinear(image):
        h, w = image.shape
        x, x1, tx = axis(width, w)
        y, y1, ty = axis(height, h)
        rows = image[:, x] * (1 - tx) + image[:, x1] * tx
        return rows[y] * (1 - ty[:, None]) + rows[y1] * ty[:, None]

    lod = min(max(lam, 0.), len(chain)-1)
    lower = int(lod)
    blend = lod - lower
    a = bilinear(chain[lower])
    return a if blend == 0 else a * (1 - blend) + bilinear(chain[lower+1]) * blend


def legibility(chain, lam, paint, road, fresh):
    a = sample(chain, lam)
    passed = a >= CLIP
    width = float(passed.mean())                     # share of the strip drawn
    cover = float(passed[:, 32:96].mean())           # core of the bar (u .25–.75)
    lum = cover * paint + (1 - cover) * road
    return dict(coverage_vs_mip0=round(width / fresh, 4), core=round(cover, 4),
                contrast=round((lum - road) / road, 3))


def texture_part():
    rgba = np.asarray(Image.open(RES / 'Paint.png').convert('RGBA'))
    road_rgb = np.asarray(Image.open(RES / 'Asphalt.png').convert('RGB')).reshape(-1, 3).mean(0)
    alpha = rgba[..., 3] / 255.0
    paint = luminance(rgba[..., :3].reshape(-1, 3)[rgba[..., 3].ravel() > 120].mean(0))
    road = luminance(road_rgb)
    chain = mips(alpha)
    kept, scales = preserve(chain)
    fresh = float((alpha >= CLIP).mean(axis=0).mean())
    result = dict(
        texture=dict(size=list(alpha.shape[::-1]), levels=len(chain),
                     bytes_rgba_with_mips=int(sum(a.size for a in chain) * 4),
                     paint_luminance=round(float(paint), 4), asphalt_luminance=round(float(road), 4)),
        coverage_by_level=dict(current=[round(coverage(a), 4) for a in chain],
                               preserved=[round(coverage(a), 4) for a in kept],
                               alpha_scale=[round(s, 4) for s in scales]),
        legibility={})
    for name, width in BARS.items():
        texel = width / alpha.shape[1]     # u spans the stripe width; v spans 8 widths over 1024 px
        for eye_name, eye in EYES.items():
            rows = []
            for d in DISTANCES:
                lam = level(d, eye, texel)
                rows.append(dict(d=d, mip=round(lam, 2),
                                 current=legibility(chain, lam, paint, road, fresh),
                                 preserved=legibility(kept, lam, paint, road, fresh)))
            result['legibility'][f'{name}, {eye_name}'] = rows
    return result, paint, road


def hash01(ix, iy, seed):
    h = (ix * 374761393 + iy * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return (h ^ (h >> 16)) / 0xFFFFFFFF


def value_noise(x, y, cell, seed):
    gx, gy = x / cell, y / cell
    ix, iy = np.floor(gx).astype(np.int64), np.floor(gy).astype(np.int64)
    fx, fy = gx - ix, gy - iy
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    def h(a, b):
        return hash01(a, b, seed)
    top = h(ix, iy) * (1 - sx) + h(ix + 1, iy) * sx
    bot = h(ix, iy + 1) * (1 - sx) + h(ix + 1, iy + 1) * sx
    return top * (1 - sy) + bot * sy


def bake_part(paint, road):
    sys.path.insert(0, str(SMICHOV))
    import shapely as sh
    from shapely import LineString
    import markings
    import tactile
    from geometry import samples
    from surfaces import layer, width
    path = LineString(samples()[:, [1, 3]])
    roads = [f for f in layer('roads')['features'] if not (f['tunnel'] or f['bridge'])]
    terminal = layer('terminal')
    roads.extend([*terminal['street'], *terminal['yard'], *terminal['crossing']])
    strips = markings.Strips()
    markings.crossing_stripes(strips, roads, path, terminal['crossing'])
    near = sh.Point(BAKE_NEAR)
    groups = {}
    for shape, label in zip(strips.shapes, strips.labels):
        if label.startswith('route crossing'):
            groups.setdefault(label, []).append(shape)
    label = min(groups, key=lambda k: sh.union_all(groups[k]).distance(near))
    bars = groups[label]
    zebra = sh.union_all(bars)
    # Carriageways under the zebra, and their estimated wheel paths.
    tracks = []
    for f in roads:
        if f['kind'] not in ('major_road', 'minor_road'):
            continue
        line = LineString(f['xz'])
        if not line.intersects(zebra.convex_hull):
            continue
        hw = width(f)
        lanes = [0.0] if f['oneway'] else [-hw / 2, hw / 2]
        for c in lanes:
            for t in (-TRACK_HALF, TRACK_HALF):
                off = c + t
                tracks.append(line.offset_curve(off) if off else line)
    x0, z0, x1, z1 = zebra.bounds
    x0, z0 = math.floor(x0 / PX) * PX - .1, math.floor(z0 / PX) * PX - .1
    nx, nz = int(math.ceil((x1 - x0 + .2) / PX)), int(math.ceil((z1 - z0 + .2) / PX))
    xs = x0 + (np.arange(nx) + .5) * PX
    zs = z0 + (np.arange(nz) + .5) * PX
    X, Z = np.meshgrid(xs, zs)
    pts = sh.points(X.ravel(), Z.ravel())
    # Signed distance to the bar outlines gives a 1-pixel antialiased edge.
    inside = sh.contains_xy(zebra, X.ravel(), Z.ravel())
    edge = sh.distance(zebra.boundary, pts)
    sdf = np.where(inside, -edge, edge).reshape(nz, nx)
    fresh = np.clip(0.5 - sdf / PX, 0, 1)
    wheel = np.zeros_like(fresh)
    for line in tracks:
        dist = sh.distance(line, pts).reshape(nz, nx)
        wheel = np.maximum(wheel, np.exp(-0.5 * (dist / WEAR_SIGMA) ** 2))
    grain = .6 * value_noise(X, Z, .09, 7180) + .4 * value_noise(X, Z, .023, 299)
    loss = WEAR_MAX * wheel * (0.55 + 0.9 * grain) + 0.06 * grain
    worn = np.clip(fresh * (1 - np.clip(loss, 0, 1)), 0, 1)
    mask = np.round(worn * 255).astype(np.uint8)
    # Checks.
    sites = tactile.platforms()
    tactile_area = sum(tactile.strip(sites[k], tactile.SETBACK[k])[0].intersection(zebra).area
                       for k in tactile.SETBACK)
    platform_area = sum(s.intersection(zebra).area for s in sites.values())
    fresh_pass = fresh >= CLIP
    worn_pass = worn >= CLIP
    in_track = (wheel > .6) & fresh_pass
    def weber(cover):
        lum = cover * paint + (1 - cover) * road
        return float((lum - road) / road)
    c_fresh = weber(float(fresh_pass[fresh > .99].mean()))
    c_worn_track = weber(float(worn_pass[in_track].mean()))
    chain = mips(worn)
    kept, _ = preserve(chain)
    return dict(
        crossing=label, bars=len(bars), paint_area_m2=round(zebra.area, 3),
        carriageways=len(tracks) // 2, wheel_paths=len(tracks),
        grid=[nx, nz], metres_per_pixel=PX,
        bytes_r8_with_mips=int(sum(a.size for a in chain)),
        sha256=hashlib.sha256(mask.tobytes()).hexdigest(),
        drawn_share_of_fresh=round(float(worn_pass.sum() / fresh_pass.sum()), 4),
        weber_contrast=dict(fresh=round(c_fresh, 3), worn_wheel_path=round(c_worn_track, 3),
                            share=round(c_worn_track / c_fresh, 3), floor=MIN_CONTRAST_SHARE),
        tactile_overlap_m2=round(tactile_area, 6), platform_overlap_m2=round(platform_area, 6),
        coverage_by_level=dict(current=[round(coverage(a), 4) for a in chain[:6]],
                               preserved=[round(coverage(a), 4) for a in kept[:6]]),
    ), mask


def build():
    tex, paint, road = texture_part()
    bake, mask = bake_part(paint, road)
    return dict(note='Generated by study.py. Do not edit by hand.',
                inputs=dict(clip=CLIP, aniso=ANISO, screen_height=SCREEN_H, vfov=VFOV,
                            eyes=EYES, bake_near=BAKE_NEAR),
                texture=tex, bake=bake), mask


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--check', action='store_true')
    p.add_argument('--preview')
    args = p.parse_args()
    result, mask = build()
    text = json.dumps(result, indent=1, ensure_ascii=False) + '\n'
    if args.preview:
        Image.fromarray(mask[::-1]).save(args.preview)
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding='utf-8') != text:
            print('results.json is stale')
            return 1
        print('results.json is current')
        return 0
    OUT.write_text(text, encoding='utf-8')
    print(text[:2000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
