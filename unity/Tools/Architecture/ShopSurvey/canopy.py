#!/usr/bin/env python3
"""Continuous canopies and a plain fascia for the Zlatý Anděl corner bakery.

Prototype for tasks 263–265. Original geometry, no imagery, no lettering.
Today andel.mjs draws one sand-coloured 0.8 m panel per 1.35 m mullion
module on every awning bay (13 panels on edges 26–32). Street-level
photographs from 2025-11-22 (sources.csv: px-*) show a few wider, dark
canopies with a valance, hung under a dark fascia band that runs round the
glass corner. This module builds that treatment in the same frame as
andel.mjs (wall()/inset(): U along the mapped edge, d outward from the
glass, which stands `depth` behind the footprint line), checks it and
writes canopy.json and canopy.obj.

Run: python3 -I canopy.py [--check] [--stripes]
"""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent
SMICHOV = ARCH.parent / 'Smichov'
sys.path.insert(0, str(HERE))
import survey  # noqa: E402

H = 4.19            # glazing head and soffit, andel.mjs
MODULE = 1.35
SPAN_MAX = 3.3      # longest canopy before it is split (estimate)
TOP, DROP, DEPTH = 2.96, .34, .90   # spring height, fall, projection (estimate)
VALANCE = .22
FASCIA = (2.98, 3.40)               # plain band on sign:false facets (estimate)
HEADROOM = 2.30
SIGN_Y = 2.99                       # lowest point of signBoard() on edge 32
CANVAS, CANVAS_LIGHT, FASCIA_RGB = 0x2e3336, 0xe9e4d8, 0x262b2e
EYE = 1.085
CAMERAS = {  # Panoramax capture points (sources.csv), x, z in game metres
    'px-afaac3b5': (8.92, 6.36), 'px-bdb7c225': (8.58, .80), 'px-65b0d3a0': (10.52, 11.62),
}


def frame(a, b):
    w = math.hypot(b[0] - a[0], b[1] - a[1])
    dx, dz = (b[0] - a[0]) / w, (b[1] - a[1]) / w
    n = (dz, 0, -dx)

    def p(u, y, v):
        return (a[0] + u * dx + v * dz, y, a[1] + u * dz - v * dx)
    return {'a': a, 'b': b, 'w': w, 'n': n, 'p': p}


def inset(f, d):
    n = f['n']
    return frame((f['a'][0] - n[0] * d, f['a'][1] - n[2] * d),
                 (f['b'][0] - n[0] * d, f['b'][1] - n[2] * d))


def ring():
    return [tuple(p) for p in json.loads((ARCH / 'andel.json').read_text(encoding='utf-8'))['levels'][0]['rings'][0]]


def spans(bay):
    """Open spans of glass in edge U, matching andel.mjs door placement."""
    a, b = bay['from'], bay['to']
    door = bay.get('door')
    if door in (None, 'none'):
        return [(a, b)]
    dw = min(2.1, max(1.8, (b - a) * .32))
    d0 = a + .25 if door == 'a' else (b - .25 - dw if door == 'b' else (a + b - dw) / 2)
    return [(s, e) for s, e in ((a, d0), (d0 + dw, b)) if e - s > .3]


def plan(bays):
    """Where canopies and fascia go (tasks 263–265, README 'Placement').
    The photographs show the dark fascia between the corner column (ring
    vertex 28) and the Plzeňská column (edge 32, U 4.6), and canopies only
    west of the latter."""
    col = bays['columns']['edges']['32'][0]
    corner = bays['columns']['vertices'][0]   # ring vertex 28, the left column in px-afaac3b5
    gap = bays['columns']['radius'] + .08
    canopy, band = {}, {}
    for edge, spec in bays['edges'].items():
        for bay in spec['bays']:
            if not bay.get('awning'):
                continue
            e = int(edge)
            if e == 32:
                canopy[e] = (col + gap, bay['to'])
                band[e] = (bay['from'], col - gap)
            elif corner <= e < 32:
                band[e] = (bay['from'], bay['to'])
            # Edges 26 and 27 lie south of the corner column, on Nádražní.
            # No canopy shows there; their fascia is not legible, so none is added.
    return canopy, band


def segments(bays):
    """Group the open glass west of the column into canopies no longer
    than SPAN_MAX."""
    out = []
    canopy, _ = plan(bays)
    for edge, spec in sorted(bays['edges'].items(), key=lambda kv: int(kv[0])):
        for bay in spec['bays']:
            if not bay.get('awning') or int(edge) not in canopy:
                continue
            lo, hi = canopy[int(edge)]
            for a, b in spans(bay):
                a, b = max(a, lo), min(b, hi)
                if b - a < .5:
                    continue
                n = max(1, math.ceil((b - a) / SPAN_MAX - 1e-9))
                for k in range(n):
                    u0, u1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
                    out.append({'edge': int(edge), 'u0': round(u0 + .04, 3), 'u1': round(u1 - .04, 3),
                                'depth': bay.get('depth', .35), 'signed': bay.get('sign') is not False})
    return out


class Mesh:
    def __init__(self):
        self.v, self.t, self.c = [], [], []

    def quad(self, a, b, c, d, rgb):
        i = len(self.v)
        self.v += [a, b, c, d]
        self.c += [rgb] * 4
        self.t += [(i, i + 1, i + 2), (i, i + 2, i + 3)]

    def tri(self, a, b, c, rgb):
        i = len(self.v)
        self.v += [a, b, c]
        self.c += [rgb] * 3
        self.t.append((i, i + 1, i + 2))


def canopy(mesh, g, u0, u1, stripes=False):
    """One canopy in glass frame g. Sloped canvas, front valance, closed
    cheeks and a dark underside so it reads from below."""
    y1 = TOP - DROP
    cuts = [u0, u1]
    if stripes:
        n = max(2, round((u1 - u0) / .25))
        cuts = [u0 + (u1 - u0) * k / n for k in range(n + 1)]
    for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
        rgb = CANVAS_LIGHT if stripes and k % 2 else CANVAS
        p = g['p']
        mesh.quad(p(a, TOP, .06), p(b, TOP, .06), p(b, y1, DEPTH), p(a, y1, DEPTH), rgb)
        mesh.quad(p(a, y1, DEPTH), p(b, y1, DEPTH), p(b, y1 - VALANCE, DEPTH), p(a, y1 - VALANCE, DEPTH), rgb)
    p = g['p']
    mesh.quad(p(u1, TOP, .06), p(u0, TOP, .06), p(u0, y1, DEPTH), p(u1, y1, DEPTH), 0x1f2325)  # underside
    for u in (u0, u1):
        # Opposite ends must both face away from the canvas.
        direction = 1 if u == u0 else -1
        tip = [p(u, TOP, .06), p(u, y1, DEPTH), p(u, y1, .06)]
        side = [p(u, y1, .06), p(u, y1, DEPTH), p(u, y1 - VALANCE, DEPTH), p(u, y1 - VALANCE, .06)]
        mesh.tri(*tip[::direction], CANVAS)
        mesh.quad(*side[::direction], CANVAS)


def fascia(mesh, g, u0, u1):
    p = g['p']
    # d 0.005: in front of the glass (d 0), behind signBoard() (d 0.01–0.075).
    mesh.quad(p(u0, FASCIA[0], .005), p(u0, FASCIA[1], .005), p(u1, FASCIA[1], .005), p(u1, FASCIA[0], .005),
              FASCIA_RGB)


def columns(bays, rng):
    """Column centres as andel.mjs places them: edge U at the column inset,
    plus listed ring vertices moved inward along the corner bisector."""
    spec = bays['columns']
    out = []
    for edge, us in spec['edges'].items():
        f = frame(rng[int(edge)], rng[(int(edge) + 1) % len(rng)])
        for u in us:
            q = f['p'](u, 0, -spec['inset'])
            out.append((q[0], q[2]))
    for v in spec['vertices']:
        f0 = frame(rng[v - 1], rng[v])
        f1 = frame(rng[v], rng[(v + 1) % len(rng)])
        m = (f0['n'][0] + f1['n'][0], f0['n'][2] + f1['n'][2])
        denom = max(.54, 1 + f0['n'][0] * f1['n'][0] + f0['n'][2] * f1['n'][2])
        out.append((rng[v][0] - m[0] / denom * spec['inset'], rng[v][1] - m[1] / denom * spec['inset']))
    return out, spec['radius'] + .03


def seg_point(p, a, b):
    return survey.seg_dist(p, a, b)[0]


def crosses(p, q, a, b):
    def o(x, y, z):
        return (y[0] - x[0]) * (z[1] - x[1]) - (y[1] - x[1]) * (z[0] - x[0])
    return o(p, q, a) * o(p, q, b) < 0 and o(a, b, p) * o(a, b, q) < 0


def andel_ways():
    ways = json.loads((ARCH / 'andel.json').read_text(encoding='utf-8'))['ways']
    return [w if isinstance(w, int) else w.get('id', w.get('way')) for w in ways]


def blockers():
    """Plan outlines that can hide a canopy: every generated house, plus
    the Zlatý Anděl ring itself (a canopy behind its own corner is hidden)."""
    lines = []
    skip = {str(2 ** 45 + int(w)) for w in andel_ways()}
    for b in json.loads((SMICHOV / 'data' / 'buildings.json').read_text(encoding='utf-8')):
        if b['id'] in skip:
            continue  # replaced by the landmark; the ring below stands for it
        o = b['outline']
        r = [(o[i], o[i + 1]) for i in range(0, len(o), 2)]
        lines += survey.edges_of(r)
    lines += survey.edges_of(ring())
    return lines


def sight(eye, target, lines):
    return not any(crosses(eye, target, a, b) for a, b in lines)


def eyes():
    line = survey.route()
    out = []
    for s in range(0, 62, 2):
        for (s0, x0, z0), (s1, x1, z1) in zip(line, line[1:]):
            if s0 <= s <= s1:
                t = (s - s0) / (s1 - s0) if s1 > s0 else 0
                out.append((s, (x0 + t * (x1 - x0), z0 + t * (z1 - z0)),
                            math.atan2(x1 - x0, z1 - z0)))
                break
    return out


def build(stripes=False):
    bays = json.loads((ARCH / 'andel-bays.json').read_text(encoding='utf-8'))
    rng = ring()
    mesh = Mesh()
    segs = segments(bays)
    cols, col_r = columns(bays, rng)
    lines = blockers()
    rows = []
    for s in segs:
        f = frame(rng[s['edge']], rng[(s['edge'] + 1) % len(rng)])
        g = inset(f, s['depth'])
        before = len(mesh.t)
        canopy(mesh, g, s['u0'], s['u1'], stripes)
        p = g['p']
        outer = [(p(u, 0, DEPTH)[0], p(u, 0, DEPTH)[2]) for u in (s['u0'], s['u1'])]
        mid = p((s['u0'] + s['u1']) / 2, 0, DEPTH)
        mid = (mid[0], mid[2])
        # Plan clearances. Outer edge behind the mapped footprint line,
        # columns outside the canopy's plan rectangle.
        behind = s['depth'] - DEPTH
        inner = [(p(u, 0, .06)[0], p(u, 0, .06)[2]) for u in (s['u0'], s['u1'])]
        quad = [inner[0], inner[1], outer[1], outer[0]]
        col = min(min(seg_point(c, quad[i], quad[(i + 1) % 4]) for i in range(4)) - col_r for c in cols)
        inside = [c for c in cols if all(
            ((quad[(i + 1) % 4][0] - quad[i][0]) * (c[1] - quad[i][1]) -
             (quad[(i + 1) % 4][1] - quad[i][1]) * (c[0] - quad[i][0])) <= 0 for i in range(4))]
        # Approach: driver eye every 2 m from s 0 to 60, in front of the
        # glass, plan sight line clear, within ±50° of the heading, leaving
        # Anděl (out) or driving back towards it on the same line (in).
        n = g['n']
        # The footprint lines of recessed bays are soffit edges, not walls.
        own = [(rng[int(k)], rng[(int(k) + 1) % len(rng)]) for k, v in bays['edges'].items()
               if any(b.get('depth', 0) >= 1 for b in v['bays'])]
        probe = (mid[0] + n[0] * .2, mid[1] + n[2] * .2)
        seen = {'out': [], 'in': []}
        for sm, e, head in eyes():
            d = (mid[0] - e[0], mid[1] - e[1])
            if d[0] * n[0] + d[1] * n[2] > 0:
                continue
            if not sight(e, probe, [l for l in lines if l not in own]):
                continue
            for way, h in (('out', head), ('in', head + math.pi)):
                ang = math.atan2(d[0], d[1]) - h
                ang = (ang + math.pi) % (2 * math.pi) - math.pi
                if abs(ang) <= math.radians(50):
                    seen[way].append(sm)
        cams = sorted(k for k, c in CAMERAS.items()
                      if (mid[0] - c[0]) * n[0] + (mid[1] - c[1]) * n[2] < 0 and
                      sight(c, probe, [l for l in lines if l not in own]))
        row = dict(s, triangles=len(mesh.t) - before,
                   width=round(s['u1'] - s['u0'], 3),
                   valance_bottom=round(TOP - DROP - VALANCE, 3),
                   behind_footprint=round(behind, 3),
                   column_clearance=round(col, 3), columns_under=len(inside),
                   sign_clearance=round(SIGN_Y - TOP, 3) if s['signed'] else None,
                   driver_out_s=[min(seen['out']), max(seen['out'])] if seen['out'] else None,
                   driver_in_s=[min(seen['in']), max(seen['in'])] if seen['in'] else None,
                   driver_samples=len(seen['out']) + len(seen['in']), cameras=cams,
                   outer_world=[[round(c, 3) for c in o] for o in outer])
        rows.append(row)
    fascias = []
    _, band = plan(bays)
    for edge, spec in sorted(bays['edges'].items(), key=lambda kv: int(kv[0])):
        e = int(edge)
        if e not in band:
            continue
        depth = next(b.get('depth', .35) for b in spec['bays'] if b.get('awning'))
        f = frame(rng[e], rng[(e + 1) % len(rng)])
        g = inset(f, depth)
        before = len(mesh.t)
        fascia(mesh, g, *band[e])
        fascias.append({'edge': e, 'u0': round(band[e][0], 3), 'u1': round(band[e][1], 3),
                        'triangles': len(mesh.t) - before})
    today = survey.awning_panels(bays)
    report = {
        'about': 'Canopy prototype for the Zlatý Anděl corner bakery. Generated by canopy.py.',
        'status': 'Original geometry. Heights, depth, span limit and colours are estimates read '
                  'from photographs (sources.csv); edge positions are mapped. Placement west of '
                  'the edge-32 column is inferred from relative column bearings (README).',
        'removes': 'every awning panel andel.mjs draws today (edges 26–32)',
        'stripes': stripes,
        'parameters': {'top': TOP, 'drop': DROP, 'depth': DEPTH, 'valance': VALANCE,
                       'span_max': SPAN_MAX, 'fascia': list(FASCIA), 'headroom_min': HEADROOM},
        'today': {'panels': sum(r['panels'] for r in today),
                  'triangles': 6 * sum(r['panels'] for r in today),
                  'colour': 'e3d9c3 top, cfc2a6 valance (andel.mjs)'},
        'proposed': {'canopies': len(rows), 'fascias': len(fascias),
                     'triangles': len(mesh.t), 'vertices': len(mesh.v)},
        'canopies': rows,
        'fascias': fascias,
    }
    return report, mesh


def obj(mesh):
    lines = ['# canopy.py prototype, game metres, +X east +Y up +Z north']
    for (x, y, z), c in zip(mesh.v, mesh.c):
        r, g, b = ((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255
        lines.append(f'v {x:.4f} {y:.4f} {z:.4f} {r:.3f} {g:.3f} {b:.3f}')
    lines += [f'f {a + 1} {b + 1} {c + 1}' for a, b, c in mesh.t]
    return '\n'.join(lines) + '\n'


def check(report):
    errs = []
    for r in report['canopies']:
        tag = f"edge {r['edge']} U {r['u0']}–{r['u1']}"
        if r['valance_bottom'] < HEADROOM:
            errs.append(f'{tag}: valance {r["valance_bottom"]} m below headroom')
        if r['behind_footprint'] < .2:
            errs.append(f'{tag}: canopy reaches the footprint line')
        if r['column_clearance'] < .1 or r['columns_under']:
            errs.append(f'{tag}: column clearance {r["column_clearance"]} m')
        if r['sign_clearance'] is not None and r['sign_clearance'] < 0:
            errs.append(f'{tag}: canopy overlaps the sign board')
        if r['width'] > SPAN_MAX:
            errs.append(f'{tag}: wider than {SPAN_MAX} m')
    if TOP > FASCIA[0] or FASCIA[1] > H:
        errs.append('fascia outside the glazing head')
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--stripes', action='store_true', help='alternate dark and light 0.25 m strips')
    args = ap.parse_args(argv)
    report, mesh = build(args.stripes)
    errs = check(report)
    text = json.dumps(report, ensure_ascii=False, indent=1) + '\n'
    suffix = '-stripes' if args.stripes else ''
    if args.check:
        if (HERE / f'canopy{suffix}.json').read_text(encoding='utf-8') != text:
            errs.append(f'canopy{suffix}.json is stale')
        if (HERE / f'canopy{suffix}.obj').read_text(encoding='utf-8') != obj(mesh):
            errs.append(f'canopy{suffix}.obj is stale')
    else:
        (HERE / f'canopy{suffix}.json').write_text(text, encoding='utf-8')
        (HERE / f'canopy{suffix}.obj').write_text(obj(mesh), encoding='utf-8')
    for e in errs:
        print('FAIL', e, file=sys.stderr)
    p = report['proposed']
    print(f"{p['canopies']} canopies, {p['fascias']} fascias, {p['triangles']} triangles "
          f"(today {report['today']['panels']} panels, {report['today']['triangles']} triangles)")
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main())
