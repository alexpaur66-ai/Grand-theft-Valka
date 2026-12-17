"""Where the scene ends and the painted valley begins, seen from Na Konvářce.

Tasks 422-424. Reads only installed data: the PD01 packs the street loads
(via Tools/PhotoWalk/world.py), Smichov/ValleyAtlas.png, the Hill flat plan
and the walking ground. Writes nothing unless asked (--write, --views).

The sky and fog maths mirror PragueSky.shader EastBank() and
PragueSurface.shader Atmosphere(). The offline model simplifies the sky
above the bank, surface lighting and textures (see README.md).
Metres, +X east, +Y up, +Z north.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
UNITY = TOOLS.parent
for p in (TOOLS / 'PhotoWalk', TOOLS / 'Flats', TOOLS / 'Flats' / 'GardenWindow'):
    sys.path.insert(0, str(p))

ATLAS = UNITY / 'Assets/PragueDrive/Resources/Smichov/ValleyAtlas.png'
SKY_SHADER = UNITY / 'Assets/PragueDrive/Resources/Shaders/PragueSky.shader'
FAR_CLIP = 780.0
RESULTS = HERE / 'results.json'

# PragueAtmosphere.cs Apply() and PragueGame.cs: fog colour (sRGB bytes),
# ExponentialSquared density, ambient equator (sRGB bytes) and the
# _PragueWeather value. The afternoon equator is not set in code; 150 grey
# is an assumption of this model.
LOOKS = {
    'afternoon': dict(weather=0, fog=(231, 199, 157), density=.004, ambient=(150, 150, 150)),
    'overcast': dict(weather=1, fog=(183, 197, 211), density=.006, ambient=(147, 155, 166)),
    'blue_hour': dict(weather=2, fog=(94, 107, 150), density=.0036, ambient=(68, 79, 106)),
    'night': dict(weather=3, fog=(48, 57, 84), density=.0033, ambient=(43, 48, 69)),
}
# Edge starts for the original and fitted evening fade.
EDGE_STOCK = .88
EDGE_DUSK = .40
EDGE_NIGHT = .70
BANK = (1992.0395, 2290.3311, 2528.9645, 2827.2561, 3304.5228, 3841.4478, 4259.0561, 4974.9561)


def srgb_to_linear(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def response(c):
    """ValleyHaze()/Expose() camera response (identical in both shaders)."""
    c = np.maximum(c, 0)
    luma = c @ np.array((.2126, .7152, .0722))
    c = c + (luma[..., None] - c) * .052
    r = (c * (1.41 * c + .046)) / (c * (1.33 * c + .49) + .080)
    return np.clip(r + np.array((.0032, .0043, .006)) * (1 - np.clip(luma, 0, 1))[..., None], 0, 1)


def luma(c):
    return np.asarray(c) @ np.array((.2126, .7152, .0722))


def evening(weather):
    return weather in (LOOKS['blue_hour']['weather'], LOOKS['night']['weather'])


def fade_start(weather):
    if weather == LOOKS['blue_hour']['weather']:
        return EDGE_DUSK
    if weather == LOOKS['night']['weather']:
        return EDGE_NIGHT
    return EDGE_STOCK


class Atlas:
    def __init__(self, path=ATLAS):
        self.a = np.asarray(Image.open(path).convert('RGBA'), np.float64) / 255.

    def sample(self, col, row):
        """Bilinear, texel centres from the top left, clamped (Valley())."""
        c = np.clip(np.asarray(col, float), 0, 4095)
        r = np.clip(np.asarray(row, float), 0, 511)
        c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
        fc, fr = (c - c0)[..., None], (r - r0)[..., None]
        c1, r1 = np.minimum(c0 + 1, 4095), np.minimum(r0 + 1, 511)
        a = self.a
        return (a[r0, c0] * (1 - fc) + a[r0, c1] * fc) * (1 - fr) + (a[r1, c0] * (1 - fc) + a[r1, c1] * fc) * fr


def bank_slope(atlas, section, east, eye, ray):
    t = (east - eye[0]) / ray[..., 0]
    z = eye[2] + t * ray[..., 2]
    post = np.clip((.927994 - z / 111230.0) * 1200.0 - 1015.0, 0, 171)
    floor = np.floor(post)
    # The first eight PNG rows are sections. Radar posts run along each row.
    pair = atlas.sample(floor, section)[..., :2] * 255 - 67.6539727
    y = pair[..., 0] + (pair[..., 1] - pair[..., 0]) * (post - floor)
    return (y - eye[1]) / t


# Horizon/towers.json slabs as written into EasternSkyline(): bounds, axes.
PANKRAC = (((2315.4, -2405.6, 43.3, 177.3), (8.79, -36.05, -13.75, -3.35)),
           ((2532.7, -2419.4, 42.3, 176.3), (23.72, 4.48, 2.73, -14.47)),
           ((2282.9, -2547.3, 43.8, 103.8), (14.60, 8.81, 8.48, -14.06)),
           ((2280.9, -2548.6, 103.8, 148.8), (16.60, 10.05, 8.51, -14.05)),
           ((2277.7, -2550.5, 148.8, 178.8), (19.84, 11.97, 8.48, -14.06)),
           ((2311.6, -2525.8, 43.8, 103.8), (8.49, -13.49, -12.61, -7.94)),
           ((2318.0, -2521.8, 103.8, 148.8), (8.42, -13.47, -12.81, -8.01)),
           ((2327.0, -2516.1, 148.8, 178.8), (8.47, -13.50, -12.69, -7.96)),
           ((2457.1, -2536.9, 44.3, 153.3), (15.40, 2.91, 2.80, -14.80)))
HOTEL = (((2008.7, -1013.4, 11.3, 116.3), (0.61, -17.33, -13.52, -0.47)),
         ((2018.7, -1041.5, 11.3, 124.3), (0.67, -15.90, -7.98, -0.33)),
         ((2032.0, -1037.8, 11.3, 121.3), (0.58, -12.71, -5.48, -0.25)))


def slab_cover(eye, slope, bounds, axes):
    t = bounds[0] - eye[0]
    y = eye[1] + slope[..., 0] * t
    z = eye[2] + slope[..., 1] * t
    ex = axes[1] - slope[..., 1] * axes[0]
    ey = axes[3] - slope[..., 1] * axes[2]
    side = np.abs(ex) + np.abs(ey) - np.abs(z - bounds[1])
    return (np.minimum(side, np.minimum(y - bounds[2], bounds[3] - y)) > 0).astype(float)


def terrace(atlas, behind, fog, eye, slope, east, top, contrast, bluff, weather):
    y = eye[1] + slope[..., 0] * (east - eye[0])
    z = eye[2] + slope[..., 1] * (east - eye[0])
    u = (-674 - z) / 1.5 - .5 if bluff else (1180 - z) * .8 - .5
    v = np.clip((128 - y) * .8 - .5, 0, 119)
    c = atlas.sample(np.clip(u, 0, 255 if bluff else 4095), top + v)
    mask = ss(0, 34, u) * (1 - ss(222, 255, u)) if bluff else ss(-3650, -3430, z) * (1 - ss(650, 850, z))
    a = c[..., 3:4]
    warm = c[..., 1:2] - .5 * a
    paint = c[..., 0:1] + warm * np.array((.60, .12, -.39))
    if evening(weather):
        pigment = fog * (.34 * a + .38 * paint) + np.array((.33, .134, .042)) * c[..., 2:3]
    else:
        pigment = fog * (.26 * a + .74 * paint)
    tint = fog * a + (pigment - fog * a) * contrast
    return behind + mask[..., None] * (tint - behind * a), mask * c[..., 3]


def east_bank(atlas, sky, ray, eye, look, edge_start=EDGE_STOCK):
    """EastBank() for many rays. Returns colour and a layer label per ray."""
    w = look['weather']
    eye = np.asarray(eye, float)
    fogc = srgb_to_linear(look['fog'])
    out = sky.copy()
    label = np.zeros(len(ray), int)  # 0 sky, 1 ridge/terrain, 2 tower, 3 terrace, 4 haze edge
    ratio = ray[:, 2] / np.maximum(.36, ray[:, 0])
    weight = ss(650, 1050, -eye[2]) * ss(.37, .57, ray[:, 0]) * ss(-1.04, -.61, ratio) * (1 - ss(1.4, 2.13, ratio))
    live = (weight > 0) & (ray[:, 1] < .14)
    farz = eye[2] + (4974.9561 - eye[0]) * ratio
    weight = weight * ss(-6711, -6460, farz) * (1 - ss(8870, 9138, farz))
    haze = np.broadcast_to(response(fogc[None]) if w > 0 else response(np.array([[.68, .84, .98]])), sky.shape).copy()
    r = ray[live]
    s = sky[live]
    hz = haze[live]
    soft = .00085
    slopes = [bank_slope(atlas, i, e, eye, r) for i, e in enumerate(BANK)]
    farb = np.max(slopes[5:], 0)
    middle = np.max(slopes[3:5], 0)
    nearb = np.max(slopes[0:3], 0)
    cover = [ss(-soft, soft, b - r[:, 1]) for b in (farb, middle, nearb)]
    visibility = .33 if w == 1 else 1.
    veil = visibility * ss(-max(.026, (eye[1] + 6) / 760), .008, r[:, 1])[:, None]
    tint = np.array((.47, .39, .31))
    terr = s + (hz * (1 - tint * veil * .34) - s) * cover[0][:, None]
    terr = terr + (hz * (1 - tint * veil * .66) - terr) * cover[1][:, None]
    terr = terr + (hz * (1 - tint * veil) - terr) * cover[2][:, None]
    crest = np.maximum(farb, np.maximum(middle, nearb))
    lab = np.where(np.max(cover, 0) > .5, 1, 0)
    against = ss(-.008, soft, r[:, 1] - crest)
    rr = ratio[live]
    cluster = eye[2] + (2340 - eye[0]) * rr
    hotel = eye[2] + (2020 - eye[0]) * rr
    slope = np.stack((r[:, 1] / r[:, 0], r[:, 2] / r[:, 0]), 1)
    showp = np.abs(cluster + 2480) < 390
    showh = ~showp & (np.abs(hotel + 1030) < 130)
    shape = np.zeros(len(r))
    for group, sel in ((PANKRAC, showp), (HOTEL, showh)):
        for b, a in group:
            shape = np.maximum(shape, slab_cover(eye, slope, b, a) * sel)
    body = hz * np.array((.24, .33, .45))
    refl = hz * np.array((.22, .24, .29)) * (.76 + .24 * np.clip(33 * (r[:, 1] - crest), 0, 1))[:, None]
    contact = .52 + .48 * np.clip(53 * (r[:, 1] - crest), 0, 1)
    # Facade shading averaged to one half (panel detail not modelled).
    mass = shape[:, None] * (body - terr) + (.5 * shape)[:, None] * refl
    terr = terr + mass * (against * visibility * .93 * contact)[:, None]
    lab = np.where(shape * against > .5, 2, lab)
    above = eye[1] + 6.5
    val = terr
    tmask = np.zeros(len(r))
    for east, top, con, bl in ((1850, 392, .47, False), (1620, 272, .57, False), (1390, 152, .67, False),
                               (1150, 32, .78, False), (982, 32, .88, True)):
        val, m = terrace(atlas, val, hz, eye, slope, east, top, con, bl, w)
        tmask = np.maximum(tmask, m)
    lab = np.where(tmask > .5, 3, lab)
    # River(): its reveal is skipped here (see README); it only shows below
    # the terraces at depressions the near geometry already covers here.
    edge = ss(edge_start, 1.015, -r[:, 1] * 775 / np.clip(above, 12, 94))
    lab = np.where(edge > .5, 4, lab)
    val = val + (hz - val) * edge[:, None]
    res = terr + (val - terr) * visibility
    out[live] = s + (res - s) * weight[live][:, None]
    label[live] = np.where(weight[live] > .5, lab, 0)
    return out, label


def surface_fog(look, dist, ray, camera, shaded):
    """Atmosphere(): EXP2 fog with the Na Konvářce east thinning."""
    w = look['weather']
    fogc = srgb_to_linear(look['fog'])
    haze = fogc if w > 0 else np.array((.68, .84, .98))
    f = look['density'] / math.sqrt(math.log(2)) * dist
    if w != 1:
        east = ss(.41, .68, ray[:, 0]) * ss(16, 46, camera[1]) * ss(850, 1430, -camera[2])
        thin = .76 * east * (f - .96) * (1 - ss(2.85, 3.34, f))
        f = np.where(f > .96, f - thin, f)
    intensity = np.clip(np.exp2(-f * f), 0, 1)
    mixed = haze + (shaded - haze) * intensity[:, None]
    mixed = mixed + (haze - mixed) * (.042 * ss(.020, .52, f))[:, None]
    return response(mixed), intensity


def rays_for(yaws, pitches):
    y, p = np.radians(yaws), np.radians(pitches)
    return np.stack((np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)), -1)


def anchors():
    """Three eyes. The flat eye stands at the casement; rays start 0.4 m
    outside the street wall, which FlatView clips for the interior view."""
    import window_box as wb
    from world import Ground
    flat = wb.to_world([(wb.U, 1.62, 1.20)])[0]
    start = wb.to_world([(wb.U, 1.62, -.40)])[0]
    g = Ground()
    gx = wb.to_world([(wb.U, 0, -6.0)])[0]
    ground_y = g.sample(gx[0], gx[2])[0]
    garden = np.array((gx[0], ground_y + 1.65, gx[2]))
    road = np.array((34.2, 54.157, -2108.19))  # Horizon/RIDGE.md street eye
    return {'flat window': (flat, start), 'garden below the window': (garden, garden),
            'hill road (RIDGE.md eye)': (road, road)}


class Scene:
    def __init__(self):
        from world import World
        self.world = World()

    def hit(self, start, ray):
        ends = start + ray * FAR_CLIP
        t, k, _ = self.world.first_hit(start, ends, np.arange(len(self.world.tri)))
        d = np.where(k >= 0, t * FAR_CLIP, np.inf)
        names = [self.world.names[self.world.label[i]] if i >= 0 else '' for i in k]
        return d, names


def shade(look, ray, dist, eye, atlas, edge_start):
    hit = np.isfinite(dist)
    amb = srgb_to_linear(look['ambient'])
    sky = np.broadcast_to(response(srgb_to_linear(look['fog'])[None]) * 1.05, (len(ray), 3)).copy()
    col, lab = east_bank(atlas, sky, ray, eye, look, edge_start)
    if hit.any():
        g, _ = surface_fog(look, dist[hit], ray[hit], eye, np.broadcast_to(.25 * amb, (hit.sum(), 3)))
        col[hit] = g
        lab[hit] = 5
    return col, lab


def seam(atlas, eye, bearing, pitches, ray, d, names, look, edge_start):
    """Luminance just below and above the far-clip edge on one bearing."""
    col, lab = shade(look, ray, d, eye, atlas, edge_start)
    L = luma(col)
    geo = np.flatnonzero(lab == 5)
    sky = np.flatnonzero(lab != 5)
    if not len(geo) or not len(sky):
        return None
    top_geo = geo.max()
    above = sky[sky > top_geo]
    if not len(above):
        return None
    b = above.min()
    # Darkest sky layer within 3 degrees above the seam.
    win = above[pitches[above] <= pitches[b] + 3]
    return dict(bearing=bearing, seam_pitch=round(float(pitches[b]), 2),
                seam_distance=round(float(d[top_geo]), 1), seam_hit=names[top_geo],
                below=round(float(L[top_geo]), 4), above=round(float(L[b]), 4),
                darkest_above=round(float(L[win].min()), 4),
                dark_drop=round(float(L[top_geo] - L[win].min()), 4))


BEARINGS = (40, 50, 62, 75, 90)


def measure(scene, atlas):
    out = {}
    pitches = np.arange(-8, 2.001, .05)
    for name, (eye, start) in anchors().items():
        casts = []
        for bearing in BEARINGS:
            ray = rays_for(np.full_like(pitches, bearing), pitches)
            casts.append((bearing, pitches, ray, *scene.hit(start, ray)))
        rows = {}
        for look, settings in LOOKS.items():
            edge = fade_start(settings['weather'])
            for tag, e in (('stock', EDGE_STOCK), ('fitted', edge)):
                rows.setdefault(look, {})[tag] = [seam(atlas, eye, *cast, settings, e) for cast in casts]
        out[name] = dict(eye=[round(float(v), 3) for v in eye], looks=rows)
    return out


def summary(m):
    s = {}
    for name, a in m.items():
        for look, tags in a['looks'].items():
            for tag, rows in tags.items():
                steps = [abs(r['below'] - r['above']) for r in rows if r]
                s.setdefault(name, {}).setdefault(look, {})[tag] = round(max(steps), 4) if steps else None
    return s


def views(scene, atlas, path, width=300, height=90):
    yaws = np.linspace(30, 100, width)
    pitches = np.linspace(4.5, -9, height)
    Y, P = np.meshgrid(yaws, pitches)
    ray = rays_for(Y.ravel(), P.ravel())
    tiles = []
    for eye, start in anchors().values():
        d, _ = scene.hit(start, ray)
        row = []
        for look, e in (('afternoon', EDGE_STOCK), ('overcast', EDGE_STOCK),
                        ('blue_hour', EDGE_STOCK), ('blue_hour', EDGE_DUSK)):
            col, _ = shade(LOOKS[look], ray, d, eye, atlas, e)
            img = (linear_to_srgb(col.reshape(height, width, 3)) * 255 + .5).astype(np.uint8)
            row.append(img)
        tiles.append(np.concatenate([np.pad(t, ((2, 2), (2, 2), (0, 0)), constant_values=255) for t in row], 1))
    Image.fromarray(np.concatenate(tiles, 0)).save(path, quality=88)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write', action='store_true', help='refresh results.json')
    ap.add_argument('--check', action='store_true', help='compare with results.json')
    ap.add_argument('--views', type=Path, help='write a comparison JPG')
    a = ap.parse_args(argv)
    scene, atlas = Scene(), Atlas()
    if a.views:
        views(scene, atlas, a.views)
    m = measure(scene, atlas)
    res = dict(edge_stock=EDGE_STOCK, edge_dusk=EDGE_DUSK, edge_night=EDGE_NIGHT, bearings=list(BEARINGS),
               max_seam_step=summary(m), seams=m)
    text = json.dumps(res, indent=1, ensure_ascii=False) + '\n'
    if a.write:
        RESULTS.write_text(text, encoding='utf-8', newline='\n')
    if a.check:
        if RESULTS.read_text(encoding='utf-8') != text:
            print('results.json is stale'); return 1
        print('results.json is current')
    if not (a.write or a.check):
        print(json.dumps(res['max_seam_step'], indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
