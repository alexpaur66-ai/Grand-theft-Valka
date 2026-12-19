"""Pedestrian routes that flow into Na Konvářce and Pod Závěrkou.

Reads the street extract (data/roads.json, © OpenStreetMap contributors,
ODbL 1.0), snaps hand-picked anchor points onto the mapped footways, steps,
sidewalks and street centrelines, and traces the shortest mapped path between
consecutive anchors. Writes Assets/PragueDrive/Crowd/HillInflowRoutes.cs.

Measured: every vertex comes from a mapped way. Placed by design: the anchor
points, the sides of the road walked on streets that have no mapped sidewalk,
the number of walkers and their timing (see README.md).
"""
from pathlib import Path
import heapq
import json
import math
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[0] / 'Smichov/data'
OUTPUT = HERE.parents[1] / 'Assets/PragueDrive/Crowd/HillInflowRoutes.cs'

PATHS = {'sidewalk', 'footway', 'steps', 'path'}
ROADS = {'residential'}
BOX = (-380, -2200, 260, -1700)
SPACING = 1.0
# Pavement-less streets: walk on the left edge facing traffic. The street is
# about 5 to 6 m wide, so this keeps a gap to a car on its own lane.
EDGE = 1.9
ROUND = 5


class Graph:
    def __init__(self):
        roads = json.loads((DATA/'roads.json').read_text(encoding='utf-8'))['features']
        self.features = [f for f in roads
                         if f['detail'] in PATHS | ROADS | {'tertiary'}
                         and any(BOX[0] < x < BOX[2] and BOX[1] < z < BOX[3] for x, z in f['xz'])]
        self.nodes = []
        self.adj = {}
        raw = []
        for number, f in enumerate(self.features):
            ids = [self.node(p) for p in f['xz']]
            raw += [(a, b, number) for a, b in zip(ids, ids[1:]) if a != b]
        for a, b, number in raw:
            self.link(a, b, number)
        # Mapped ways that end on the side of another way (a T junction whose
        # shared node was clipped away) are joined to that segment's ends.
        degree = {}
        for a, b, _ in raw:
            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1
        for n, d in degree.items():
            if d != 1:
                continue
            for a, b, number in raw:
                if n in (a, b):
                    continue
                dist, t = self.project(self.nodes[n], a, b)
                if dist < 2.0 and 0 < t < 1:
                    self.link(n, a, number)
                    self.link(n, b, number)
                    break

    def node(self, p):
        for i, q in enumerate(self.nodes):
            if math.dist(p, q) < 1.0:
                return i
        self.nodes.append((float(p[0]), float(p[1])))
        return len(self.nodes) - 1

    def link(self, a, b, number):
        d = math.dist(self.nodes[a], self.nodes[b])
        self.adj.setdefault(a, []).append((b, d, number))
        self.adj.setdefault(b, []).append((a, d, number))

    def project(self, p, a, b):
        (ax, az), (bx, bz) = self.nodes[a], self.nodes[b]
        dx, dz = bx-ax, bz-az
        length = dx*dx + dz*dz
        t = max(0, min(1, ((p[0]-ax)*dx + (p[1]-az)*dz)/length)) if length else 0
        return math.dist(p, (ax+t*dx, az+t*dz)), t

    def snap(self, p, allowed, limit=20.0):
        """Return a node at p's projection onto the nearest allowed way."""
        best = None
        for a, edges in self.adj.items():
            for b, _, number in edges:
                if a < b and self.features[number]['detail'] in allowed:
                    dist, t = self.project(p, a, b)
                    if best is None or dist < best[0]:
                        best = (dist, a, b, t, number)
        if best is None or best[0] > limit:
            raise ValueError(f'No mapped way within {limit} m of {p}')
        dist, a, b, t, number = best
        if dist > 3.0 and t not in (0, 1):
            raise ValueError(f'Anchor {p} is {dist:.1f} m from the nearest way')
        (ax, az), (bx, bz) = self.nodes[a], self.nodes[b]
        q = (ax + t*(bx-ax), az + t*(bz-az))
        if math.dist(q, self.nodes[a]) < .01:
            return a
        if math.dist(q, self.nodes[b]) < .01:
            return b
        n = len(self.nodes)
        self.nodes.append(q)
        for x in (a, b):
            self.adj[x] = [e for e in self.adj[x] if e[0] != (b if x == a else a) or e[2] != number]
            self.link(n, x, number)
        return n

    def route(self, a, b, allowed, avoid=()):
        cost = {a: 0.0}
        came = {}
        heap = [(0.0, a)]
        while heap:
            d, u = heapq.heappop(heap)
            if u == b:
                break
            if d > cost[u]:
                continue
            for v, w, number in self.adj.get(u, []):
                detail = self.features[number]['detail']
                if detail not in allowed:
                    continue
                w *= 6 if detail in avoid else 1
                if d + w < cost.get(v, 1e9):
                    cost[v] = d + w
                    came[v] = (u, number)
                    heapq.heappush(heap, (d + w, v))
        if b not in cost:
            raise ValueError('No path between anchors')
        out = [(b, None)]
        while out[-1][0] != a:
            u, number = came[out[-1][0]]
            out.append((u, number))
        out.reverse()
        # Each point carries the kind of way used to leave it.
        return [(self.nodes[n], self.features[number]['detail']) for n, number in out[:-1]]


# name, pool size (walkers), mean gap between trips in seconds, anchors.
# An anchor is (x, z, allowed ways to the next anchor, ways to avoid).
FOOT = PATHS
STREET = {'residential'}
BOTH = PATHS | {'residential'}
ROUTES = [
    # A: Pod Konvářkou stop on Křížová, along the north pavement of Na Konvářce,
    # up the 70-step stair (OSM 189055361) and east along Pod Závěrkou.
    ('Stair', 2, 420, [
        (94.1, -1798.2, FOOT, ()),
        (-55.0, -1845.0, FOOT, ()),
        (-82.05, -1821.1, BOTH, ('steps',)),
        (34.0, -1789.0, BOTH, ()),
    ]),
    # B: from the Konvářka stop to Pod Závěrkou, which has no pavement, up the
    # street to the top of the stair.
    ('Konvářka', 1, 480, [
        (-152.2, -1923.8, BOTH, ()),
        (-75.3, -1956.3, BOTH, ()),
        (-82.05, -1821.1, STREET, ()),
    ]),
    # C: from Křížová up the south pavement of the Na Konvářce climb to the
    # upper junction with Pod Děvínem.
    ('Climb', 2, 420, [
        (97.0, -1808.0, FOOT, ()),
        (-55.0, -1854.0, FOOT, ()),
        (-24.0, -1953.0, FOOT, ()),
    ]),
    # D: from Pod Děvínem bus stops on Křížová up the footway and steps chain
    # (OSM 743436343/345/346/347, 141708371) to Na Konvářce.
    ('Footway chain', 1, 480, [
        (103.6, -2035.4, FOOT, ()),
        (-39.6, -1924.3, FOOT, ()),
        (-49.4, -1923.2, BOTH, ()),
    ]),
]


def resample(points, kinds):
    """Walk the polyline every SPACING metres; return x, z, left offset."""
    p = np.array(points, float)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    t = np.arange(0, s[-1], SPACING)
    t = np.r_[t, s[-1]] if s[-1] - t[-1] > .3 else t
    x = np.interp(t, s, p[:, 0])
    z = np.interp(t, s, p[:, 1])
    # Offset target: EDGE where the way used is a street, else 0. A box
    # filter over about 9 m eases the step on and off the street.
    way = np.array([kinds[min(len(kinds)-1, np.searchsorted(s, v, side='right')-1)] for v in t])
    target = np.where(way == 'residential', EDGE, 0.0)
    pad = 6
    k = np.ones(2*pad+1) / (2*pad+1)
    lat = np.convolve(np.pad(target, pad, mode='edge'), k, 'valid')
    # A walker 1.9 m off the centre of a street cannot follow a sharp corner
    # of the mapped line (the inside of the offset curve folds back), so
    # round the street legs with a Gaussian of about 4 m. Pavements stay as mapped.
    g = np.arange(-ROUND*3, ROUND*3+1)
    g = np.exp(-.5*(g/ROUND)**2)
    g /= g.sum()
    weight = lat / EDGE
    for v in (x, z):
        rounded = np.convolve(np.pad(v, ROUND*3, mode='edge'), g, 'valid')
        v += weight * (rounded - v)
    # Where the rounded line still bends tightly, stay inside the radius.
    heading = np.unwrap(np.arctan2(np.gradient(z), np.gradient(x)))
    bend = np.abs(np.gradient(heading)) / np.maximum(.2, np.hypot(np.gradient(x), np.gradient(z)))
    bend = np.convolve(np.pad(bend, 2, mode='edge'), np.ones(5)/5, 'valid')
    room = np.clip(1/np.maximum(bend, 1e-3) - .7, 0, EDGE)
    lat = np.minimum(lat, np.convolve(np.pad(room, 3, mode='edge'), np.ones(7)/7, 'valid'))
    return np.column_stack([x, z, lat]), s[-1]


def build():
    graph = Graph()
    out = []
    for name, walkers, gap, anchors in ROUTES:
        points, kinds = [], []
        nodes = [graph.snap((x, z), allowed) for x, z, allowed, _ in anchors]
        for i in range(len(anchors)-1):
            leg = graph.route(nodes[i], nodes[i+1], anchors[i][2], anchors[i][3])
            for point, kind in leg:
                if not points or math.dist(point, points[-1]) > .01:
                    points.append(point)
                    kinds.append(kind)
        points.append(graph.nodes[nodes[-1]])
        kinds.append(kinds[-1])
        track, length = resample(points, kinds)
        out.append((name, walkers, gap, track, length))
    return out


def source(routes):
    lines = ['// Generated by unity/Tools/HillInflow/walks.py. Do not edit.',
             '// Street geometry © OpenStreetMap contributors, ODbL 1.0 (roads.json).',
             '// Each route lists x, z (metres, +X east, +Z north) and the offset to the',
             '// left of a forward walker in metres, one sample per metre.',
             'namespace PragueDrive',
             '{',
             '    static class HillInflowRoutes',
             '    {',
             '        internal readonly struct Route',
             '        {',
             '            internal readonly string Name;',
             '            internal readonly int Walkers;',
             '            internal readonly float Gap;',
             '            internal readonly float[] Track;',
             '            internal Route(string name, int walkers, float gap, float[] track)',
             '            {',
             '                Name = name;',
             '                Walkers = walkers;',
             '                Gap = gap;',
             '                Track = track;',
             '            }',
             '        }',
             '',
             '        internal static readonly Route[] All =',
             '        {']
    for name, walkers, gap, track, length in routes:
        lines.append(f'            // {length:.0f} m')
        lines.append(f'            new Route("{name}", {walkers}, {gap}f, new float[]')
        lines.append('            {')
        row = []
        for x, z, lat in track:
            row.append(f'{x:.2f}f,{z:.2f}f,{lat:.2f}f')
            if len(row) == 6:
                lines.append('                ' + ','.join(row) + ',')
                row = []
        if row:
            lines.append('                ' + ','.join(row) + ',')
        lines.append('            }),')
    lines += ['        };', '    }', '}', '']
    return '\n'.join(lines)


def main():
    routes = build()
    text = source(routes)
    for name, walkers, gap, track, length in routes:
        print(f'{name}: {length:.0f} m, {len(track)} samples, {walkers} walkers, '
              f'{(track[:,2] > .1).mean()*100:.0f}% on a street edge')
    if '--check' in sys.argv[1:]:
        if OUTPUT.read_text(encoding='utf-8') != text:
            sys.exit('HillInflowRoutes.cs differs from the generator output')
        print('HillInflowRoutes.cs matches the generator output')
        return
    OUTPUT.write_text(text, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
