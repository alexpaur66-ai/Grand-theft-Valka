"""Measurements and offline views for the saloon finish (tasks 431–433).

    GTV_SALOON_SRC=<tree> python3 -B unity/Tools/PlayerSaloon/Finish/measure.py            # print
    GTV_SALOON_SRC=<tree> python3 -B unity/Tools/PlayerSaloon/Finish/measure.py --write    # results.json
    GTV_SALOON_SRC=<tree> python3 -B unity/Tools/PlayerSaloon/Finish/measure.py --views views.jpg

The views come from a small numpy rasterizer (perspective-correct UVs, box
mip chain, bilinear sampling, hemisphere light). They are not Unity frames.
"""
import argparse
import contextlib
import io
import gzip
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import finish as fn  # noqa: E402


# ---- mips and bleed ----------------------------------------------------------
def mip_chain(lin):
    """Box-filtered chain down to 1 x 1 (linear values)."""
    out = [lin]
    while out[-1].shape[0] > 1 or out[-1].shape[1] > 1:
        a = out[-1]
        h, w = max(a.shape[0]//2, 1), max(a.shape[1]//2, 1)
        a = a[:h*2 if a.shape[0] > 1 else 1, :w*2 if a.shape[1] > 1 else 1]
        a = a.reshape(h, a.shape[0]//h, w, a.shape[1]//w, -1).mean(axis=(1, 3))
        out.append(a)
    return out


def bilinear(img, x, y, wrap=False):
    """Sample img (h, w, c) at texel-space coordinates (centre of texel i is i+.5)."""
    h, w = img.shape[:2]
    x, y = np.asarray(x, float)-.5, np.asarray(y, float)-.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x-x0)[..., None], (y-y0)[..., None]
    if wrap:
        X0, X1, Y0, Y1 = x0 % w, (x0+1) % w, y0 % h, (y0+1) % h
    else:
        X0, X1 = np.clip(x0, 0, w-1), np.clip(x0+1, 0, w-1)
        Y0, Y1 = np.clip(y0, 0, h-1), np.clip(y0+1, 0, h-1)
    a = img[Y0, X0]*(1-fx)+img[Y0, X1]*fx
    b = img[Y1, X0]*(1-fx)+img[Y1, X1]*fx
    return a*(1-fy)+b*fy


def bleed(img=None):
    """Worst difference between sampling the atlas and sampling each tile on its own
    torus (the ideal), over the usable UV region of each tile, per mip level."""
    img = fn.atlas() if img is None else img
    lin = fn.srgb_to_linear(img)
    chain = mip_chain(lin)
    per_level = []
    lo, hi = fn.GUTTER, fn.TILE-fn.GUTTER
    s = np.linspace(lo, hi, 64)
    U, V = np.meshgrid(s, s)
    for level, m in enumerate(chain):
        k = 2**level
        if k > fn.TILE:
            break
        worst = 0.
        for t, name in enumerate(fn.TILES):
            r, c = divmod(t, fn.COLS)
            tile = lin[r*fn.TILE:(r+1)*fn.TILE, c*fn.TILE:(c+1)*fn.TILE]
            ideal = mip_chain(tile)[level]
            got = bilinear(m, (c*fn.TILE+U)/k, (r*fn.TILE+V)/k)
            want = bilinear(ideal, U/k, V/k, wrap=True)
            worst = max(worst, float(np.abs(got-want).max()))
        per_level.append(dict(level=level, texel_footprint=k, max_abs_linear=round(worst, 5),
                              max_abs_8bit=round(float(fn.linear_to_srgb(np.array(.5+worst))-fn.linear_to_srgb(np.array(.5))), 2)))
    return per_level


# ---- geometry and colour checks ---------------------------------------------
def area(b):
    p = b['positions'].astype(float)[b['indices']]
    return float(np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1).sum()/2)


def bbox(bs):
    p = np.concatenate([b['positions'].astype(float) for b in bs])
    return p.min(0), p.max(0)


def mean_colour(b, means=None):
    """Area-weighted mean linear colour; with means, multiplied by the sampled tile mean."""
    p = b['positions'].astype(float)[b['indices']]
    a = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1)/2
    c = fn.srgb_to_linear(b['colors'][b['indices']][:, :, :3].astype(float)).mean(1)
    if means is not None and b.get('uvs') is not None:
        uv = b['uvs'][b['indices']].mean(1)
        col = np.clip((uv[:, 0]*fn.W//fn.TILE).astype(int), 0, fn.COLS-1)
        row = np.clip(((1-uv[:, 1])*fn.H//fn.TILE).astype(int), 0, fn.ROWS-1)
        tiles = [fn.TILES[r*fn.COLS+k] for r, k in zip(row, col)]
        c = c*np.stack([means[t] for t in tiles])
    return (c*a[:, None]).sum(0)/a.sum()


def density(b):
    """Effective texels per metre per textured triangle (sqrt of the area ratio)."""
    p = b['positions'].astype(float)[b['indices']]
    uv = b['uvs'].astype(float)[b['indices']]*np.array([fn.W, fn.H])
    a3 = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1)/2
    e = uv[:, 1:]-uv[:, :1]
    a2 = np.abs(e[:, 0, 0]*e[:, 1, 1]-e[:, 0, 1]*e[:, 1, 0])/2
    ok = (a3 > 1e-8) & (a2 > 1e-6)
    return np.sqrt(a2[ok]/a3[ok])


def pack_bytes(bs):
    sys.path.insert(0, str(fn.TOOLS/'Smichov'))
    from geometry import write_pack
    with tempfile.TemporaryDirectory() as d:
        f = Path(d)/'p.bytes'
        with contextlib.redirect_stdout(io.StringIO()):
            write_pack(f, bs)
        raw = f.read_bytes()
        return len(raw), len(gzip.decompress(raw))


def texture_bytes():
    n = sum(m.shape[0]*m.shape[1] for m in mip_chain(np.zeros((fn.H, fn.W, 1))))
    return dict(size=[fn.W, fn.H], texels_with_mips=n, rgba32_bytes=n*4, rgb24_bytes=n*3,
                bc1_bytes=sum(max(1, math.ceil(m.shape[0]/4))*max(1, math.ceil(m.shape[1]/4))*8
                              for m in mip_chain(np.zeros((fn.H, fn.W, 1)))))


def results():
    cb, cw = fn.load_sources()
    means = fn.tile_means()
    src = cb.batches()
    out, stats = fn.finish_cabin(src)
    by = {b['name']: b for b in out}
    res = dict(pinned=fn.PINNED, texture=fn.TEXTURE, atlas_sha256=__import__('hashlib').sha256(fn.atlas().tobytes()).hexdigest(),
               cabin_source_sha256=cb.summary(src)['cabin_sha256'],
               cabin_finished_sha256=fn.digest(out), stats=stats)
    res['cabin_source_matches_pin'] = res['cabin_source_sha256'] == fn.PINNED['cabin']['cabin_sha256']
    # unchanged batches and anchors
    res['passed_through_identical'] = {n: fn.digest([b]) == fn.digest([s]) for s in src for n in [s['name']]
                                       if n in fn.SKIP for b in [by[n]]}
    # geometry preserved: area and bounds per source batch
    geo = {}
    for s in src:
        if s['name'] in fn.SKIP:
            continue
        parts = [b for b in out if b['name'] == s['name'] or (s['name'] == 'Trim' and b['name'] == 'TrimMetal')]
        lo0, hi0 = bbox([s])
        lo1, hi1 = bbox(parts)
        a0, a1 = area(s), sum(area(b) for b in parts)
        geo[s['name']] = dict(area_m2=round(a0, 5), area_rel_change=float(f'{abs(a1-a0)/a0:.2e}'),
                              bounds_max_shift_m=float(f'{max(np.abs(lo1-lo0).max(), np.abs(hi1-hi0).max()):.2e}'))
    res['geometry'] = geo
    # mean colour
    col = {}
    for s in src:
        if s['name'] in fn.SKIP:
            continue
        parts = [b for b in out if b['name'] == s['name'] or (s['name'] == 'Trim' and b['name'] == 'TrimMetal')]
        m0 = mean_colour(s)
        ws = np.array([area(b) for b in parts])
        m1 = sum(mean_colour(b, means)*w for b, w in zip(parts, ws))/ws.sum()
        col[s['name']] = round(float(np.abs(m1/m0-1).max()), 4)
    res['mean_colour_max_rel_change'] = col
    # texel density
    dens = {}
    for b in out:
        if b.get('uvs') is None or b['name'] in fn.SKIP:
            continue
        uv = b['uvs'][b['indices']].mean(1)
        cc = np.clip((uv[:, 0]*fn.COLS).astype(int), 0, fn.COLS-1)
        rr = np.clip(((1-uv[:, 1])*fn.ROWS).astype(int), 0, fn.ROWS-1)
        d = density(b)
        names = np.array([fn.TILES[r*fn.COLS+k] for r, k in zip(rr, cc)])
        p = b['positions'].astype(float)[b['indices']]
        a3 = np.linalg.norm(np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]), axis=1)/2
        e = b['uvs'].astype(float)[b['indices']]*np.array([fn.W, fn.H])
        e = e[:, 1:]-e[:, :1]
        a2 = np.abs(e[:, 0, 0]*e[:, 1, 1]-e[:, 0, 1]*e[:, 1, 0])/2
        names = names[(a3 > 1e-8) & (a2 > 1e-6)]
        for t in set(names) - {'neutral'}:
            v = d[names == t]
            cur = dens.setdefault(t, [])
            cur.append(v)
    res['texels_per_metre'] = {t: dict(design=fn.DENSITY[t], min=round(float(np.concatenate(v).min()), 1),
                                       median=round(float(np.median(np.concatenate(v))), 1),
                                       max=round(float(np.concatenate(v).max()), 1))
                               for t, v in sorted(dens.items())}
    res['mip_bleed'] = bleed()
    # coachwork wheels and paints
    body_p, door_p = cw.build('pine')
    body_c, door_c = cw.build('cream')
    wp, ws = fn.finish_wheels(body_p)
    wc, _ = fn.finish_wheels(body_c)
    res['wheels'] = ws
    res['wheels_same_for_both_paints'] = fn.digest([b for b in wp if b['name'].startswith('wheel')]) == \
        fn.digest([b for b in wc if b['name'].startswith('wheel')])
    res['paint_batches_untouched'] = all(fn.digest([a]) == fn.digest([b]) for a, b in zip(body_p, wp)
                                         if not a['name'].startswith('wheel'))
    # cost
    before = pack_bytes(src)
    after = pack_bytes(out)
    res['cost'] = dict(
        cabin_triangles=[int(sum(len(b['indices']) for b in src)), int(sum(len(b['indices']) for b in out))],
        cabin_vertices=[int(sum(len(b['positions']) for b in src)), int(sum(len(b['positions']) for b in out))],
        cabin_pack_gzip_bytes=[before[0], after[0]], cabin_pack_raw_bytes=[before[1], after[1]],
        cabin_batches=[len(src), len(out)],
        wheel_vertices=[int(sum(len(b['positions']) for b in body_p if b['name'].startswith('wheel'))),
                        int(sum(len(b['positions']) for b in wp if b['name'].startswith('wheel')))],
        texture=texture_bytes(), extra_texture_fetches_per_pixel=0,
        note='PragueSurface samples _BaseMap for every batch (white when no texture), so the fetch count is unchanged; '
             'the cost is one more draw call (TrimMetal), one more material (texture key), the atlas memory and the '
             'unshared vertices.')
    res['tile_means_linear'] = {k: [round(float(x), 4) for x in v] for k, v in means.items()}
    return res


# ---- views -------------------------------------------------------------------
LIGHTS = dict(overcast=dict(sky=1.0, ground=.35, exposure=1.0),
              low=dict(sky=.10, ground=.03, exposure=1.0))


def render(cam, tris, uvs, cols, kinds, metal, texture_chain, light, W_, H_):
    """tris (N,3,3) world; uvs (N,3,2) atlas or None rows (nan); cols linear (N,3,3);
    kinds 0 opaque, 1 glass, 2 unlit. Returns sRGB uint8 image."""
    eye, f, r, u, tanv = cam
    aspect = W_/H_
    d = tris-eye
    cz, cx, cy = d@f, d@r, d@u
    keep = (cz > .05).all(1)
    img = np.zeros((H_, W_, 3))
    sky = np.array([.62, .66, .72])
    img[:] = sky*light['sky']*.9
    zb = np.full((H_, W_), np.inf)
    glass_layer = []
    n = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    view = (eye-tris.mean(1))
    n = np.where((np.sum(n*view, 1) < 0)[:, None], -n, n)
    hemi = light['ground']+(light['sky']-light['ground'])*(.5+.5*n[:, 1])
    sx = (cx/cz/(tanv*aspect)+1)*W_/2
    sy = (1-cy/cz/tanv)*H_/2
    order = np.argsort(-cz.mean(1))
    for i in order:
        if not keep[i]:
            continue
        x0, x1 = int(max(np.floor(sx[i].min()), 0)), int(min(np.ceil(sx[i].max()), W_))
        y0, y1 = int(max(np.floor(sy[i].min()), 0)), int(min(np.ceil(sy[i].max()), H_))
        if x1 <= x0 or y1 <= y0:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1)+.5, np.arange(y0, y1)+.5)
        p0, p1, p2 = sx[i]
        q0, q1, q2 = sy[i]
        den = (p1-p0)*(q2-q0)-(p2-p0)*(q1-q0)
        if abs(den) < 1e-9:
            continue
        w1 = ((X-p0)*(q2-q0)-(p2-p0)*(Y-q0))/den
        w2 = ((p1-p0)*(Y-q0)-(X-p0)*(q1-q0))/den
        w0 = 1-w1-w2
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not m.any():
            continue
        iz = 1/cz[i]
        zi = w0*iz[0]+w1*iz[1]+w2*iz[2]
        z = 1/zi
        if kinds[i] == 1:
            glass_layer.append((i, y0, y1, x0, x1, m & (z < zb[y0:y1, x0:x1])))
            continue
        sub = zb[y0:y1, x0:x1]
        m &= z < sub
        if not m.any():
            continue
        sub[m] = z[m]
        c = cols[i].mean(0)
        if kinds[i] == 2:
            img[y0:y1, x0:x1][m] = c
            continue
        tex = np.ones(3)
        if not np.isnan(uvs[i]).any():
            uvp = uvs[i]*np.array([fn.W, fn.H])
            uvp[:, 1] = fn.H-uvp[:, 1]   # back to PNG rows
            U = (w0*uvp[0, 0]*iz[0]+w1*uvp[1, 0]*iz[1]+w2*uvp[2, 0]*iz[2])*z
            V = (w0*uvp[0, 1]*iz[0]+w1*uvp[1, 1]*iz[1]+w2*uvp[2, 1]*iz[2])*z
            ta = abs((uvp[1, 0]-uvp[0, 0])*(uvp[2, 1]-uvp[0, 1])-(uvp[2, 0]-uvp[0, 0])*(uvp[1, 1]-uvp[0, 1]))/2
            sa = abs(den)/2
            lod = int(np.clip(np.round(.5*math.log2(max(ta/max(sa, 1e-6), 1e-6))), 0, len(texture_chain)-1))
            k = 2**lod
            tex = bilinear(texture_chain[lod], U[m]/k, V[m]/k)
        shade = hemi[i]*(1.25 if metal[i] else 1.)
        img[y0:y1, x0:x1][m] = c*tex*shade
    for i, y0, y1, x0, x1, m in glass_layer:
        m = m & (np.isfinite(zb[y0:y1, x0:x1]) | True)
        img[y0:y1, x0:x1][m] = img[y0:y1, x0:x1][m]*.82+cols[i].mean(0)*hemi[i]*.18*light['sky']
    out = fn.linear_to_srgb(img*light['exposure'])
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def look(eye, target, vfov):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = target-eye
    f /= np.linalg.norm(f)
    r = np.cross(np.array([0, 1., 0]), f)
    r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return (eye, f, r, u, math.tan(math.radians(vfov/2)))


def scene(finished, include_body=True):
    """Triangles of the body (pinned #308, door closed, placeholder cabin removed) and cabin."""
    cb, cw = fn.load_sources()
    sys.path.insert(0, str(fn.source_root()/fn.PINNED['cabin']['path']))
    import scene as sc
    cw.Coachwork.cabin = lambda self: None   # the #280 placeholder interior; #311 replaces it
    body, door = cw.build('pine')
    body = body+cw.door_world(door, 0.)
    cab = cb.batches()
    if finished:
        cab, _ = fn.finish_cabin(cab)
        body, _ = fn.finish_wheels(body)
    T, UV, C, K, M = [], [], [], [], []

    def add(b, matrix=None, offset=(0, 0, 0), kind=0):
        p = b['positions'].astype(float)
        if matrix is not None:
            p = p@matrix.T
        t = p[b['indices']]+offset
        T.append(t)
        uv = b.get('uvs')
        UV.append(uv[b['indices']].astype(float) if uv is not None and b.get('texture') == fn.TEXTURE
                  else np.full((len(t), 3, 2), np.nan))
        C.append(fn.srgb_to_linear(b['colors'][b['indices']][:, :, :3].astype(float)))
        K.append(np.full(len(t), kind))
        M.append(np.full(len(t), b['name'] == 'TrimMetal' or b.get('metallic', 0) > .5))
    hubs = cb.cs.hubs()
    if include_body:
        for b in body:
            if b['name'] in hubs:
                add(b, offset=hubs[b['name']])
            else:
                add(b, kind=1 if b.get('mode') == 'glass' else (2 if b.get('mode') == 'unlit' else 0))
    for b in cab:
        name = b['name']
        if name == 'wheel':
            add(b, sc.wheel_matrix(0.), cb.WHEEL_PIVOT)
        elif name == 'needleSpeed':
            add(b, sc.dial_matrix(cb.speed_angle(50)), cb.SPEED_PIVOT)
        elif name == 'needleFuel':
            add(b, sc.dial_matrix(cb.combi_angle(.6, True)), cb.COMBI_PIVOT)
        elif name == 'needleTemp':
            add(b, sc.dial_matrix(cb.combi_angle(.5, False)), cb.COMBI_PIVOT)
        elif name in cb.PEDALS:
            add(b, sc.pedal_matrix(0.), cb.PEDALS[name])
        else:
            add(b, kind=1 if name == 'Glass' else (2 if name == 'Markings' else 0))
    return [np.concatenate(a) for a in (T, UV, C, K, M)], cb


def views(path, scale=1):
    from PIL import Image, ImageDraw
    chain = mip_chain(fn.srgb_to_linear(fn.atlas()))
    W_, H_ = 400*scale, 250*scale
    rows = []
    before, cb = scene(False)
    after, _ = scene(True)
    cams = [('driver eye, ahead', look(cb.EYE, np.array(cb.EYE)+[0.05, -.32, 1.], 68)),
            ('driver eye, passenger seat', look(cb.EYE, (0.38, 0.52, -0.05), 40)),
            ('close three-quarter, front left', look((-2.05, 1.05, 1.75), (-0.45, 0.55, 0.35), 50))]
    meta = []
    for label, cam in cams:
        row = []
        for lname, light in LIGHTS.items():
            for tag, sc_ in (('before', before), ('after', after)):
                img = render(cam, sc_[0], sc_[1], sc_[2], sc_[3], sc_[4], chain, light, W_, H_)
                im = Image.fromarray(img)
                ImageDraw.Draw(im).text((6, 4), f'{label} | {lname} | {tag}', fill=(255, 255, 90))
                row.append(im)
                meta.append(dict(view=label, light=lname, state=tag,
                                 mean_8bit=round(float(img.mean()), 2)))
        rows.append(row)
    sheet = Image.new('RGB', (W_*4, H_*len(rows)))
    for r, row in enumerate(rows):
        for c, im in enumerate(row):
            sheet.paste(im, (c*W_, r*H_))
    sheet.save(path, quality=80)
    return meta


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--views')
    a = ap.parse_args()
    res = results()
    text = json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else int(o)) + '\n'
    if a.write:
        (HERE/'results.json').write_text(text)
    if a.check:
        old = (HERE/'results.json').read_text()
        if old != text:
            sys.exit('results.json is stale')
        print('results.json is current')
    if a.views:
        print(json.dumps(views(a.views), indent=1))
    if not (a.write or a.check):
        print(text)
