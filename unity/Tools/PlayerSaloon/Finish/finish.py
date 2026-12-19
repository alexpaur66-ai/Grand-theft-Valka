"""PlayerSaloon Finish: period materials for the player's city saloon (tasks 431–433).

A bake-time pass over the pinned cabin (PR #311, head 4001b7a) and the pinned
coachwork wheels (PR #308, head 2cbda45). It adds no new shader feature:

* `atlas()` draws one 1024 x 512 texture of eight 256 px tiles: neutral white,
  check weave (seats), vinyl grain (door cards, seat backs), dash grain,
  ribbed rubber (wheel rim, pedal pads, tyres), brushed metal, carpet
  loop and headliner perforation. Every tile is a greyscale modulator that
  repeats every PERIOD texels, so a triangle can be moved by whole periods
  without a visible seam. All patterns are generated here; nothing is copied.
* `finish(batch)` gives each triangle box-projected UVs at DENSITY texels per
  metre, shifted by whole periods into its tile with a GUTTER margin, and
  splits a triangle in four (positions interpolated, so the surface does not
  move) where it is too large for one tile. Vertex colours are divided by the
  tile's mean so that the average colour of each surface stays as it was.
* Metal-coloured trim moves to a separate `TrimMetal` batch with a metallic
  finish; everything else keeps its batch name, part and frame.

The runtime samples `_BaseMap` once per pixel already (white when a batch has
no texture), and multiplies it by the vertex colour (PragueSurface.shader,
`paint = input.color * texel`). Glass, mirrors, markings, needles and the door
batches are passed through unchanged.

    python3 -B unity/Tools/PlayerSaloon/Finish/finish.py             # summary
    python3 -B unity/Tools/PlayerSaloon/Finish/finish.py --atlas OUT.png
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]

PINNED = dict(
    coachwork=dict(pr=308, head='2cbda4508690eab20292ef24168eb5029263ac71',
                   path='unity/Tools/PlayerSaloon/Coachwork'),
    cabin=dict(pr=311, head='4001b7a55ba7cc46e4e09fb71337722cfaeebdf3',
               path='unity/Tools/PlayerSaloon/Cabin',
               cabin_sha256='a8af19962d2ba7f711b4bd51446765e3eb7eb425692b34a76459d8db1ed408e1'),
)
TEXTURE = 'PlayerSaloon/Finish'      # Resources path of the atlas after integration
TILE, COLS, ROWS = 256, 4, 2
W, H = TILE*COLS, TILE*ROWS
PERIOD = 32                          # texels; every tile repeats with this period
GUTTER = 8                           # texels kept clear at each tile edge
# Texels per metre on the projection plane, per tile (design values). Close
# surfaces get more; the floor, seen 0.8-1.1 m below the eye, gets less.
DENSITY = dict(neutral=1., weave=640., vinyl=512., dash=512., rubber=640., metal=512.,
               carpet=256., headliner=400.)
TILES = ['neutral', 'weave', 'vinyl', 'dash', 'rubber', 'metal', 'carpet', 'headliner']

# Pinned #311 palette (cabin.py) -> tile. Exact vertex colours; others stay neutral.
CABIN_MAP = {
    (90, 70, 54): 'weave', (110, 88, 67): 'weave', (63, 49, 40): 'weave',      # TWEED_A/B/C
    (47, 42, 38): 'vinyl', (107, 92, 76): 'vinyl',                              # VINYL, LINER
    (43, 40, 38): 'dash', (34, 32, 30): 'dash',                                 # DASH_C, DASH_TOP
    (31, 28, 26): 'carpet', (25, 23, 21): 'carpet',                             # FLOOR_C, floor shade
    (185, 176, 160): 'headliner', (172, 164, 149): 'headliner', (166, 158, 144): 'headliner',
    (185, 193, 197): 'metal', (128, 135, 138): 'metal',                         # CHROME, METAL
    (28, 26, 25): 'rubber', (38, 35, 34): 'rubber', (44, 41, 38): 'rubber',     # wheel rim
    (38, 36, 34): 'rubber', (30, 30, 30): 'rubber',                             # rim, pedal pads
}
METAL_FINISH = dict(smoothness=.62, metallic=.85)   # design values for chrome and bright steel trim
NEUTRAL_UV = np.array([[(GUTTER+PERIOD/2)/W, 1-(GUTTER+PERIOD/2)/H]]*3)   # inside tile 0 (white)
SKIP = {'Markings', 'Mirror', 'Glass', 'needleSpeed', 'needleFuel', 'needleTemp'}


# ---- pinned sources ----------------------------------------------------------
def source_root():
    """Tree that holds the pinned Cabin and Coachwork folders.

    After integration they sit beside this folder. Before that, point
    GTV_SALOON_SRC at a tree made with `git archive` of the two pinned heads."""
    env = os.environ.get('GTV_SALOON_SRC')
    for root in ([Path(env)] if env else []) + [TOOLS.parents[1]]:
        if (root/PINNED['cabin']['path']/'cabin.py').is_file() and \
           (root/PINNED['coachwork']['path']/'coachwork.py').is_file():
            return root
    return None


def load_sources():
    root = source_root()
    if root is None:
        raise FileNotFoundError('pinned Cabin/Coachwork sources not found; set GTV_SALOON_SRC')
    for key in ('cabin', 'coachwork'):
        p = str(root/PINNED[key]['path'])
        if p not in sys.path:
            sys.path.insert(0, p)
    import cabin as cb   # noqa: E402
    import coachwork as cw  # noqa: E402
    return cb, cw


# ---- atlas -------------------------------------------------------------------
def _noise(rng, sigma, n=PERIOD):
    """Periodic band-limited noise on an n x n torus, zero mean, unit std."""
    f = np.fft.fftfreq(n)
    fx, fy = np.meshgrid(f, f, indexing='ij')
    amp = np.exp(-(fx**2+fy**2)*(n/sigma)**2/2)
    amp[0, 0] = 0
    z = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n)))*amp).real
    return z/z.std()


def _patterns():
    rng = np.random.default_rng(431)
    i, j = np.meshgrid(np.arange(PERIOD), np.arange(PERIOD), indexing='ij')   # i = v (rows), j = u
    out = {'neutral': np.ones((PERIOD, PERIOD))}
    # Check weave: 2-texel threads (3.1 mm), 2/2 twill offset so the over/under
    # steps diagonally, with a slub noise so the threads are not printed lines.
    over = ((i//2 + j//2) % 2 == 0)
    thread = np.where(over, np.cos(np.pi*((j % 2)-.5)/2), np.cos(np.pi*((i % 2)-.5)/2))
    out['weave'] = .78 + .14*thread + .05*_noise(rng, 6) - .07*((i % 16 < 2) | (j % 16 < 2))
    # Vinyl: fine pebble grain, low contrast.
    out['vinyl'] = .86 + .05*_noise(rng, 10) + .03*_noise(rng, 3)
    # Dash: slightly coarser leather-like grain with soft cells.
    g = _noise(rng, 5)
    out['dash'] = .84 + .06*np.tanh(2*g) + .025*_noise(rng, 12)
    # Rubber: ribs every 4 texels (6.3 mm) across u, matte.
    out['rubber'] = .80 + .12*np.cos(2*np.pi*j/4) + .03*_noise(rng, 8)
    # Brushed metal: streaks along u (noise stretched along one axis).
    streak = np.repeat(_noise(rng, 14)[:, :1], PERIOD, axis=1)
    out['metal'] = .88 + .06*streak + .02*_noise(rng, 16)
    # Carpet: short loop pile, noisy.
    out['carpet'] = .78 + .08*_noise(rng, 14) + .05*np.cos(2*np.pi*(i+j)/4)
    # Headliner: perforated vinyl, a dot every 4 texels.
    dots = ((i % 4)-1.5)**2 + ((j % 4)-1.5)**2 < 1.0
    out['headliner'] = .92 - .16*dots + .02*_noise(rng, 10)
    return {k: np.clip(v, .3, 1.) for k, v in out.items()}


def atlas():
    """RGB uint8 atlas (H, W, 3). Tiles are greyscale with a faint warm cast."""
    pats = _patterns()
    img = np.zeros((H, W, 3))
    reps = TILE//PERIOD
    for k, name in enumerate(TILES):
        r, c = divmod(k, COLS)
        tile = np.tile(pats[name], (reps, reps))
        img[r*TILE:(r+1)*TILE, c*TILE:(c+1)*TILE] = tile[..., None]*np.array([1., .99, .97])
    img[0:TILE, 0:TILE] = 1.   # neutral tile is exact white
    return np.clip(np.rint(img*255), 0, 255).astype(np.uint8)


def srgb_to_linear(c):
    c = np.asarray(c, float)/255.
    return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)


def linear_to_srgb(c):
    c = np.clip(c, 0, 1)
    return 255*np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)


def tile_means(img=None):
    """Mean linear value of each tile (the texture is imported as sRGB)."""
    img = atlas() if img is None else img
    out = {}
    for k, name in enumerate(TILES):
        r, c = divmod(k, COLS)
        t = srgb_to_linear(img[r*TILE:(r+1)*TILE, c*TILE:(c+1)*TILE])
        out[name] = t.mean(axis=(0, 1))
    return out


# ---- UVs ---------------------------------------------------------------------
def _project(p, n, tile):
    """Box projection on the dominant axis of the face normal; metres -> texels."""
    ax = np.argmax(np.abs(n))
    a, b = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[ax]
    return np.stack((p[:, a], p[:, b]), -1)*DENSITY[tile]


def _fits(uv):
    span = uv.max(0)-uv.min(0)
    return bool((span <= TILE-2*GUTTER-PERIOD).all())


def _split(p, n, c):
    """Split one triangle in four at its edge midpoints (planar: the surface stays put)."""
    m = lambda a, b: (a+b)/2  # noqa: E731
    P = [p[0], p[1], p[2], m(p[0], p[1]), m(p[1], p[2]), m(p[2], p[0])]
    N = [n[0], n[1], n[2], m(n[0], n[1]), m(n[1], n[2]), m(n[2], n[0])]
    C = [c[0], c[1], c[2], m(c[0], c[1]), m(c[1], c[2]), m(c[2], c[0])]
    out = []
    for a, b, d in ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)):
        out.append((np.array([P[a], P[b], P[d]]), np.array([N[a], N[b], N[d]]), np.array([C[a], C[b], C[d]])))
    return out


def _place(uv, tile):
    """Shift texel coords by whole periods into the tile; return atlas UV (0..1)."""
    lo = uv.min(0)
    shift = np.floor((lo-GUTTER)/PERIOD)*PERIOD
    t = uv-shift   # min now in [GUTTER, GUTTER+PERIOD)
    r, c = divmod(TILES.index(tile), COLS)
    x = (c*TILE+t[:, 0])/W
    y = 1-(r*TILE+t[:, 1])/H        # Unity UV origin is the bottom-left; row 0 is the top of the PNG
    return np.stack((x, y), -1)


def classify(rgb):
    return CABIN_MAP.get(tuple(int(v) for v in rgb[:3]), 'neutral')


def finish(batch, means=None, force=None, depth=5):
    """Return (finished batch, stats). Every triangle gets its own three vertices."""
    means = tile_means() if means is None else means
    P = batch['positions'].astype(float)[batch['indices']]
    N = batch['normals'].astype(float)[batch['indices']]
    C = batch['colors'].astype(float)[batch['indices']]
    pos, nor, col, uvs, tiles = [], [], [], [], []
    splits = 0
    for p, n, c in zip(P, N, C):
        tile = force or classify(c[0])
        face = np.cross(p[1]-p[0], p[2]-p[0])
        stack = [(p, n, c, 0)]
        while stack:
            p1, n1, c1, d = stack.pop()
            uv = _project(p1, face, tile)
            if tile != 'neutral' and not _fits(uv) and d < depth:
                splits += 1
                stack += [(a, b, e, d+1) for a, b, e in _split(p1, n1, c1)]
                continue
            if tile != 'neutral' and not _fits(uv):
                raise ValueError('triangle does not fit its tile after splitting')
            pos.append(p1)
            nor.append(n1)
            col.append(c1)
            uvs.append(_place(uv, tile) if tile != 'neutral' else NEUTRAL_UV)
            tiles.append(tile)
    pos, nor, col, uvs = (np.array(a) for a in (pos, nor, col, uvs))
    tiles = np.array(tiles)
    # Compensate the tile mean in linear space so the surface average stays put.
    lin = srgb_to_linear(col[..., :3])
    gain = np.stack([means[t] for t in tiles])[:, None, :]
    comp = lin/gain
    clipped = int((comp > 1).any(-1).sum())
    col = np.concatenate((np.rint(linear_to_srgb(comp)), col[..., 3:]), -1)
    out = dict(batch)
    P4 = pos.reshape(-1, 3).astype('<f4')
    N4 = (nor/np.linalg.norm(nor, axis=-1, keepdims=True)).reshape(-1, 3).astype('<f4')
    C4 = np.clip(col, 0, 255).reshape(-1, 4).astype('u1')
    U4 = uvs.reshape(-1, 2).astype('<f4')
    # Share vertices that are identical in every attribute (stable order).
    key = np.concatenate([P4.view('u1').reshape(len(P4), -1), N4.view('u1').reshape(len(P4), -1),
                          C4, U4.view('u1').reshape(len(P4), -1)], 1)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)
    remap = np.empty_like(order)
    remap[order] = np.arange(len(order))
    keep = first[order]
    out.update(positions=P4[keep], normals=N4[keep], colors=C4[keep], uvs=U4[keep],
               indices=remap[inverse.ravel()].astype(np.int32).reshape(-1, 3), texture=TEXTURE)
    return out, dict(triangles_in=int(len(P)), triangles_out=int(len(pos)), splits=splits,
                     clipped_vertices=clipped, tiles=tiles)


def take(batch, mask, name, **extra):
    """Triangles of `batch` where mask is true, as a new batch."""
    idx = np.asarray(batch['indices'])[mask].ravel()
    out = dict(batch)
    uvs = batch.get('uvs')
    out.update(positions=batch['positions'][idx], normals=batch['normals'][idx], colors=batch['colors'][idx],
               uvs=None if uvs is None else uvs[idx], indices=np.arange(len(idx), dtype=np.int32).reshape(-1, 3), name=name, **extra)
    return out


def finish_cabin(bs):
    """Finished cabin batches: same names and frames, plus `TrimMetal`."""
    means = tile_means()
    out, stats = [], {}
    for b in bs:
        if b['name'] in SKIP:
            out.append(b)
            continue
        f, s = finish(b, means)
        tiles = s.pop('tiles')
        stats[b['name']] = s
        if b['name'] == 'Trim':
            metal = tiles == 'metal'
            out.append(take(f, ~metal, 'Trim'))
            out.append(take(f, metal, 'TrimMetal', **METAL_FINISH))
            stats['TrimMetal'] = dict(triangles_out=int(metal.sum()))
        else:
            out.append(f)
    return out, stats


def finish_wheels(bs, tyre_rgb_max=60):
    """Rubber on dark tyre triangles of the coachwork wheel batches (hub frames)."""
    means = tile_means()
    out, stats = [], {}
    for b in bs:
        if not b['name'].startswith('wheel'):
            out.append(b)
            continue
        cols = b['colors'][b['indices']][:, 0, :3].astype(int)
        dark = cols.max(1) <= tyre_rgb_max
        rub, s1 = finish(take(b, dark, b['name']), means,
                         force='rubber')
        rest, s2 = finish(take(b, ~dark, b['name']), means)
        merged = dict(rub)
        base = len(rub['positions'])
        for k in ('positions', 'normals', 'colors', 'uvs'):
            merged[k] = np.concatenate((rub[k], rest[k]))
        merged['indices'] = np.concatenate((rub['indices'], rest['indices']+base))
        out.append(merged)
        stats[b['name']] = dict(triangles_in=s1['triangles_in']+s2['triangles_in'],
                                triangles_out=s1['triangles_out']+s2['triangles_out'],
                                splits=s1['splits']+s2['splits'], rubber_triangles=int(dark.sum()))
    return out, stats


def digest(bs):
    h = hashlib.sha256()
    for b in bs:
        h.update(b['name'].encode())
        for k in ('positions', 'normals', 'colors', 'indices'):
            h.update(np.ascontiguousarray(b[k]).tobytes())
        if b.get('uvs') is not None:
            h.update(np.ascontiguousarray(b['uvs']).tobytes())
    return h.hexdigest()


def write_png(img, path):
    from PIL import Image
    Image.fromarray(img).save(path)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--atlas', help='write the atlas PNG here')
    a = ap.parse_args()
    img = atlas()
    if a.atlas:
        write_png(img, a.atlas)
    cb, cw = load_sources()
    cabin, cs_ = finish_cabin(cb.batches())
    body, door = cw.build('pine')
    wheels, ws = finish_wheels(body)
    print(json.dumps(dict(atlas_sha256=hashlib.sha256(img.tobytes()).hexdigest(),
                          cabin_sha256=digest(cabin), wheels_sha256=digest(wheels),
                          cabin=cs_, wheels=ws), indent=1, default=int))
