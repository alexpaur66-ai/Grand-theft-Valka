"""Find coincident faces around the crossover's front doors and test which ones show.

Car frame: metres, +X right, +Y up, +Z forward, origin on the road between
the axles. Door batches in the player pack are stored relative to their
hinges; this tool swings them with the generator's own `exterior.swing`.

A *pair* is two opaque triangles that are near-parallel (within 4 degrees),
overlap by at least 1 mm^2 when one is projected onto the other, and stay
within `--gap` metres of each other over that overlap. Pairs that face
opposite ways are back to back: back-face culling draws only one of them,
so they cannot alternate. Pairs that face the same way are probed with depth
rays from fixed eye points to sample points in the overlap. A sample is
*visible* when both faces draw toward the eye and nothing else is in front
of it. A visible sample *alternates*
when the two faces would put a different material or colour on that pixel.
Anything else is a hidden seam or a visible but identical overlap (a false
positive for flicker).

Run from the repository root:
    python3 -B unity/Tools/MotorPool/SeatSeams/seams.py              # baseline and fitted pack
    python3 -B unity/Tools/MotorPool/SeatSeams/seams.py --check      # results.json is current
"""
import argparse
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
from shapely.geometry import Polygon

import apply_patch

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
PLAYER = TOOLS / 'PlayerCar'
RESULTS = HERE / 'results.json'

GAP = 3e-4                 # the 0.3 mm from the close-up probes
PARALLEL = math.cos(math.radians(4))
MIN_AREA = 1e-6            # 1 mm^2
POSES = (0, 30, 60)        # degrees open, both doors; 60 is exterior.MAX_OPEN
# Region round the two front doors, posts, sills and the front seats.
ROI = dict(x=.30, y=(.15, 1.60), z=(-.60, 1.40))

EYE = (-.37065, 1.1982, .24705)   # CrossoverCabin.Eye
PROBES = {
    'driver seat': EYE,
    # No passenger camera exists; the mirrored seat eye stands in for it.
    'passenger seat': (-EYE[0], EYE[1], EYE[2]),
}
for side, name in ((-1, 'left'), (1, 'right')):
    for z, where in ((1.5, 'ahead'), (.3, 'abeam'), (-.9, 'behind')):
        PROBES[f'{name} kerb {where}'] = (side * 2.1, 1.65, z)
    PROBES[f'{name} at opening'] = (side * 1.45, 1.65, .05)
    PROBES[f'{name} crouched'] = (side * 1.6, .9, .25)
PROBES['chase'] = (0., 2.4, -6.5)


def load_generator(root=PLAYER):
    """Import the PlayerCar generator from `root` (production or scratch copy)."""
    sys.path.insert(0, str(root))
    try:
        for name in ('build', 'exterior', 'cockpit', 'adapter', 'playercar', 'WetCabin.wetcabin', 'WetCabin'):
            sys.modules.pop(name, None)
        build = importlib.import_module('build')
        exterior = importlib.import_module('exterior')
        return build, exterior
    finally:
        sys.path.remove(str(root))


def material(batch):
    return (batch['name'], batch.get('mode') or 'solid', batch.get('texture') or '',
            float(batch.get('metallic') or 0), float(batch.get('smoothness') or 0),
            bool(batch.get('doubleSided')))


def scene(batches, exterior, angle):
    """Opaque triangles with the doors swung `angle` degrees."""
    P, C, owner, double = [], [], [], []
    for number, b in enumerate(batches):
        mode = b.get('mode') or 'solid'
        if mode == 'glass' or b['part'].startswith(('spindle', 'blade')):
            # Glass is transparent; the wiper arms move on their own pivots.
            continue
        pos = np.asarray(b['positions'], float)
        if b['part'] in ('doorL', 'doorR'):
            pos = exterior.swing(pos, -1 if b['part'] == 'doorL' else 1, angle)
        index = np.asarray(b['indices']).reshape(-1, 3)
        tri = pos[index]
        colour = np.asarray(b['colors'], float)[index][:, :, :3]
        P.append(tri)
        C.append(colour)
        owner.append(np.full(len(tri), number))
        double.append(np.full(len(tri), bool(b.get('doubleSided'))))
    P = np.concatenate(P)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    area = np.linalg.norm(n, axis=1) / 2
    ok = area > 1e-10
    n[ok] /= (2 * area[ok])[:, None]
    centre = P.mean(1)
    radius = np.max(np.linalg.norm(P - centre[:, None], axis=2), 1)
    return dict(P=P, n=n, area=area, centre=centre, radius=radius, colour=np.concatenate(C),
                owner=np.concatenate(owner), double=np.concatenate(double), batches=batches)


def in_roi(P):
    c = P.mean(1)
    return ((np.abs(c[:, 0]) > ROI['x']) & (c[:, 1] > ROI['y'][0]) & (c[:, 1] < ROI['y'][1])
            & (c[:, 2] > ROI['z'][0]) & (c[:, 2] < ROI['z'][1]))


def basis(normal):
    a = np.array([1., 0, 0]) if abs(normal[0]) < .9 else np.array([0., 1, 0])
    u = np.cross(normal, a)
    u /= np.linalg.norm(u)
    return u, np.cross(normal, u)


def candidates(S, gap):
    """Index pairs whose padded bounding boxes share a 4 cm cell."""
    P, area = S['P'], S['area']
    idx = np.flatnonzero(in_roi(P) & (area > 1e-10))
    lo = P[idx].min(1) - gap
    hi = P[idx].max(1) + gap
    cell = .04
    grid = {}
    for k, (a, b) in enumerate(zip(np.floor(lo / cell).astype(int), np.floor(hi / cell).astype(int))):
        for x in range(a[0], b[0] + 1):
            for y in range(a[1], b[1] + 1):
                for z in range(a[2], b[2] + 1):
                    grid.setdefault((x, y, z), []).append(k)
    pairs = set()
    for members in grid.values():
        if len(members) < 2:
            continue
        m = np.array(members)
        for i in range(len(m)):
            for j in m[i + 1:]:
                pairs.add((m[i], j) if m[i] < j else (j, m[i]))
    if not pairs:
        return np.zeros((0, 2), int)
    pairs = np.array(sorted(pairs))
    a, b = idx[pairs[:, 0]], idx[pairs[:, 1]]
    keep = np.all(lo[pairs[:, 0]] <= hi[pairs[:, 1]], 1) & np.all(lo[pairs[:, 1]] <= hi[pairs[:, 0]], 1)
    keep &= np.abs(np.sum(S['n'][a] * S['n'][b], 1)) > PARALLEL
    return np.column_stack((a[keep], b[keep]))


def overlap(S, i, j, gap):
    """Overlap polygon in i's plane and the gap range over it, or None."""
    P, n = S['P'], S['n']
    ni, nj = n[i], n[j]
    dj = (P[j] - P[i][0]) @ ni
    if np.all(dj > gap) or np.all(dj < -gap):
        return None
    u, v = basis(ni)
    A = Polygon((P[i] - P[i][0]) @ np.column_stack((u, v)))
    B = Polygon((P[j] - P[i][0]) @ np.column_stack((u, v)))
    if not A.is_valid or not B.is_valid:
        return None
    X = A.intersection(B)
    if X.is_empty or X.area < MIN_AREA:
        return None
    polys = [X] if X.geom_type == 'Polygon' else [g for g in getattr(X, 'geoms', []) if g.geom_type == 'Polygon']
    if not polys:
        return None
    X = max(polys, key=lambda g: g.area)
    ring = np.array(X.exterior.coords[:-1])
    pts = P[i][0] + ring[:, :1] * u + ring[:, 1:] * v
    # Distance along i's normal from i's plane to j's plane at each corner.
    denom = float(nj @ ni)
    gaps = ((P[j][0] - pts) @ nj) / denom
    if np.max(np.abs(gaps)) > gap:
        return None
    centre = np.array(X.centroid.coords[0])
    centre3 = P[i][0] + centre[0] * u + centre[1] * v
    return dict(area=X.area, gap_min=float(np.min(np.abs(gaps))), gap_max=float(np.max(np.abs(gaps))),
                points=pts, centre=centre3)


def samples(o):
    """Overlap centroid plus points 70 % of the way to each corner (max 6)."""
    corners = o['points']
    if len(corners) > 6:
        corners = corners[np.linspace(0, len(corners) - 1, 6).astype(int)]
    return np.vstack([o['centre'], o['centre'] + .7 * (corners - o['centre'])])


def first_hits(S, eye, targets):
    """Nearest front-facing (or double-sided) hit distance and triangle per target ray."""
    P, n, double = S['P'], S['n'], S['double']
    eye = np.asarray(eye, float)
    w = S['centre'] - eye
    out_t = np.full(len(targets), np.inf)
    out_k = np.full(len(targets), -1)
    for r, target in enumerate(targets):
        d = target - eye
        length = np.linalg.norm(d)
        d = d / length
        s = np.clip(w @ d, 0, length + .01)
        near = np.linalg.norm(w - s[:, None] * d, axis=1) <= S['radius'] + 1e-4
        k = np.flatnonzero(near)
        if not len(k):
            continue
        facing = (n[k] @ d < 0) | double[k]
        k = k[facing]
        v0, e1, e2 = P[k, 0], P[k, 1] - P[k, 0], P[k, 2] - P[k, 0]
        h = np.cross(np.broadcast_to(d, e2.shape), e2)
        a = np.sum(e1 * h, 1)
        good = np.abs(a) > 1e-14
        f = np.zeros_like(a)
        f[good] = 1 / a[good]
        sv = eye - v0
        uu = f * np.sum(sv * h, 1)
        q = np.cross(sv, e1)
        vv = f * (q @ d)
        t = f * np.sum(e2 * q, 1)
        eps = 1e-7
        hit = good & (uu >= -eps) & (vv >= -eps) & (uu + vv <= 1 + eps) & (t > 1e-4)
        if hit.any():
            m = np.argmin(np.where(hit, t, np.inf))
            out_t[r], out_k[r] = t[m], k[m]
    return out_t, out_k


def colour_at(S, k, point):
    P = S['P'][k]
    e1, e2, w = P[1] - P[0], P[2] - P[0], point - P[0]
    d00, d01, d11 = e1 @ e1, e1 @ e2, e2 @ e2
    d20, d21 = w @ e1, w @ e2
    den = d00 * d11 - d01 * d01
    v = (d11 * d20 - d01 * d21) / den
    w2 = (d00 * d21 - d01 * d20) / den
    bary = np.clip(np.array([1 - v - w2, v, w2]), 0, 1)
    return bary @ S['colour'][k]


def label(S, k):
    b = S['batches'][S['owner'][k]]
    return f"{b['part']}/{b['name']}"


def analyse(batches, exterior, gap=GAP, poses=POSES):
    report = dict(gap_m=gap, probes={k: list(v) for k, v in PROBES.items()}, poses={})
    for angle in poses:
        S = scene(batches, exterior, angle)
        rows = []
        for i, j in candidates(S, gap):
            o = overlap(S, i, j, gap)
            if o is None:
                continue
            same = bool(S['n'][i] @ S['n'][j] > 0)
            row = dict(a=label(S, i), b=label(S, j), tri=[int(i), int(j)],
                       self=bool(S['owner'][i] == S['owner'][j]),
                       facing='same' if same else 'opposite',
                       area_mm2=round(o['area'] * 1e6, 3),
                       gap_mm=[round(o['gap_min'] * 1e3, 4), round(o['gap_max'] * 1e3, 4)],
                       centre=np.round(o['centre'], 4).tolist(), visible_from=[], alternates_from=[])
            if same:
                pts = samples(o)
                ka, kb = material(S['batches'][S['owner'][i]]), material(S['batches'][S['owner'][j]])
                pair_normals = S['n'][[i, j]]
                pair_double = S['double'][[i, j]]
                for name, eye in PROBES.items():
                    to_eye = np.asarray(eye) - pts
                    facing = ((to_eye @ pair_normals.T > 0) | pair_double).all(axis=1)
                    if not facing.any():
                        continue
                    visible_pts = pts[facing]
                    t, k = first_hits(S, eye, visible_pts)
                    dist = np.linalg.norm(to_eye[facing], axis=1)
                    seen = (k >= 0) & (t >= dist - gap - 2e-4)
                    if not seen.any():
                        continue
                    row['visible_from'].append(name)
                    differ = ka != kb
                    if not differ:
                        for p in visible_pts[seen]:
                            if np.max(np.abs(colour_at(S, i, p) - colour_at(S, j, p))) > 2:
                                differ = True
                                break
                    if differ:
                        row['alternates_from'].append(name)
            rows.append(row)
        report['poses'][str(angle)] = summarise(rows)
    return report


def summarise(rows):
    def count(sel):
        return len(sel), round(sum(r['area_mm2'] for r in sel), 1)
    same = [r for r in rows if r['facing'] == 'same']
    shown = [r for r in same if r['visible_from']]
    alt = [r for r in same if r['alternates_from']]
    groups = {}
    for r in rows:
        key = ' + '.join(sorted((r['a'], r['b'])))
        g = groups.setdefault(key, dict(pairs=0, area_mm2=0., same=0, visible=0, alternating=0,
                                        gap_mm=[np.inf, 0.], probes=set()))
        g['pairs'] += 1
        g['area_mm2'] += r['area_mm2']
        g['same'] += r['facing'] == 'same'
        g['visible'] += bool(r['visible_from'])
        g['alternating'] += bool(r['alternates_from'])
        g['gap_mm'] = [min(g['gap_mm'][0], r['gap_mm'][0]), max(g['gap_mm'][1], r['gap_mm'][1])]
        g['probes'] |= set(r['alternates_from'])
    for g in groups.values():
        g['area_mm2'] = round(g['area_mm2'], 1)
        g['probes'] = sorted(g['probes'])
    return dict(
        pairs=count(rows), back_to_back=count([r for r in rows if r['facing'] == 'opposite']),
        same_facing=count(same), self_overlaps=count([r for r in same if r['self']]),
        hidden=count([r for r in same if not r['visible_from']]),
        visible_identical=count([r for r in shown if not r['alternates_from']]),
        visible_alternating=count(alt),
        groups=dict(sorted(groups.items(), key=lambda kv: -kv[1]['alternating'] * 1e6 - kv[1]['area_mm2'])),
        alternating=[r for r in alt])


def run(player, output, poses=POSES, gap=GAP):
    """Measure a generator and bake its pack independently into scratch."""
    build, exterior = load_generator(player)
    batches = build.generate()
    build.pc.bake.write_pack(output, batches)
    if player == PLAYER and output.read_bytes() != build.OUTPUT.read_bytes():
        sys.exit('Crossover.bytes differs from the fitted bake. Run unity/Tools/PlayerCar/build.py')
    return analyse(batches, exterior, gap, poses), batches


def triangles(batches):
    return int(sum(np.asarray(b['indices']).size // 3 for b in batches))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--patched', action='store_true', help='measure only the live fitted generator')
    parser.add_argument('--check', action='store_true', help='fail if results.json is stale')
    parser.add_argument('--gap', type=float, default=GAP)
    parser.add_argument('--closed', action='store_true', help='measure only the closed doors')
    args = parser.parse_args()
    default = not args.patched and not args.closed and args.gap == GAP
    if args.check and not default:
        parser.error('--check requires the default poses, gap and both generators')
    poses = (0,) if args.closed else POSES
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        sources = {}
        if not args.patched:
            sources['before'] = apply_patch.scratch(folder / 'baseline') / apply_patch.PLAYER
        sources['after'] = PLAYER
        data = {}
        counts, hashes = {}, {}
        for phase, source in sources.items():
            pack = folder / f'{phase}.bytes'
            data[phase], batches = run(source, pack, poses, args.gap)
            counts[phase] = triangles(batches)
            hashes[phase] = hashlib.sha256(pack.read_bytes()).hexdigest()
        data.update(triangles=counts, pack_sha256=hashes)
    text = json.dumps(data, indent=1, ensure_ascii=False) + '\n'
    if args.check:
        if not RESULTS.is_file() or RESULTS.read_text(encoding='utf8') != text:
            sys.exit('results.json is stale. Run unity/Tools/MotorPool/SeatSeams/seams.py')
        print('results.json and Crossover.bytes are current')
        return
    if default:
        RESULTS.write_text(text, encoding='utf8')
    report(data)


def report(data):
    for phase, rep in data.items():
        if phase in ('triangles', 'pack_sha256'):
            print(phase, rep)
            continue
        for angle, s in rep['poses'].items():
            print(f"{phase} {angle:>2}°: pairs {s['pairs']}, back-to-back {s['back_to_back']}, "
                  f"same-facing {s['same_facing']}, hidden {s['hidden']}, identical {s['visible_identical']}, "
                  f"alternating {s['visible_alternating']}")


if __name__ == '__main__':
    main()
