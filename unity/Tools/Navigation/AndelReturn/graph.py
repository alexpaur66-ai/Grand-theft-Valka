"""Directed four-block return as one forward-only Wayfinding road (tasks 464-466).

Reads the pinned #324 OSM graph (pinned.py) and the shipped Wayfinding lines, then
finds with the same car rules (access, one-way, turn restrictions):
  entry  - legal path from the Na Knizeci branch (Ostrovskeho fork) to the Na Belidle cut
  return - legal path from the cut along #324 route 2 to Bozdechova and the
           Stroupeznickeho branch, which reaches the gold line at Karla Englise (Avenue).
Writes graph.json and road.cs.txt (the Road literal the installer inserts).

python3 -B graph.py          # rewrite outputs
python3 -B graph.py --check  # exit 1 if outputs differ
"""
import heapq
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pinned  # noqa: E402

REPO = pinned.REPO
WAYFINDING = REPO / 'unity/Assets/PragueDrive/Wayfinding/Wayfinding.cs'
ROUTE_CSV = REPO / 'unity/Assets/PragueDrive/Resources/Smichov/Route.csv'
OSTROVSKEHO, AVENUE = 565.637, 455.0          # gold stations, Wayfinding.cs constants
OSTROVSKEHO_FORK = (126.13, -304.43)          # Wayfinding.OstrovskehoFork
B0_JOIN = (-52.0, -203.0)                     # Stroupeznickeho branch vertex at Bozdechova
CUT_NODE_WAY = 608944896                      # Na Belidle beyond the cut (#324 START_WAY)
NEAR = 2.0                                    # m, OSM node to shipped Wayfinding line


def gold():
    rows = [l.split(',') for l in ROUTE_CSV.read_text(encoding='utf-8').splitlines()[1:] if l]
    return [(float(r[0]), float(r[1]), float(r[3])) for r in rows]


def gold_at(s):
    g = gold()
    for (s0, x0, z0), (s1, x1, z1) in zip(g, g[1:]):
        if s0 <= s <= s1:
            t = (s - s0) / (s1 - s0)
            return (round(x0 + (x1 - x0) * t, 3), round(z0 + (z1 - z0) * t, 3))
    raise ValueError(s)


def branches():
    """Literal points of each Wayfinding branch in source order (index 0 = Stroupeznickeho)."""
    src = WAYFINDING.read_text(encoding='utf-8')
    body = src[src.index('roads = new[]'):src.index('bool Nearest(')]
    out = []
    for chunk in body.split('new Road(')[2:]:
        out.append([(float(a), float(b)) for a, b in re.findall(r'new\(([-\d.]+)f?, ([-\d.]+)f?\)', chunk)])
    return out


def seg_dist(p, a, b):
    ax, az = a; bx, bz = b; px, pz = p
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L2))
    return math.hypot(px - ax - t * dx, pz - az - t * dz)


def near_line(p, pts):
    return min(seg_dist(p, a, b) for a, b in zip(pts, pts[1:]))


def legal_out(R, E):
    out = {}
    for (u, v, w), e in E.items():
        if e['access'] == 'yes':
            out.setdefault(u, []).append((v, w))
    return out


def dijkstra(R, E, starts, targets, min_len=0.0):
    """starts: [(dist, prev_node, node, way, path)]; targets: set of nodes. Edge-based."""
    out = legal_out(R, E)
    heap = list(starts)
    heapq.heapify(heap)
    seen = set()
    while heap:
        d, u, v, w, path = heapq.heappop(heap)
        if (u, v, w) in seen:
            continue
        seen.add((u, v, w))
        if v in targets and d >= min_len:
            return d, path
        for n2, w2 in out.get(v, ()):
            if w is not None and u is not None and not R.turn_ok(w, v, w2, u, n2):
                continue
            heapq.heappush(heap, (d + E[(v, n2, w2)]['length'], v, n2, w2, path + ((v, n2, w2),)))
    return None


def build():
    R = pinned.load()
    E = R.graph()
    nodes = sorted({u for (u, v, w) in E})
    b = branches()
    knizeci = b[2]
    entry_line = knizeci[:knizeci.index((3.04, -329.14)) + 1] + [OSTROVSKEHO_FORK]

    # Entry: any OSM node on the branch between gold and the fork, to the cut's first node.
    sources = [n for n in nodes if near_line(R.pos(n), entry_line) <= NEAR]
    a, bnode, d0, _ = R.start_state()
    entry = dijkstra(R, E, [(0.0, None, s, None, ()) for s in sources], {a})
    if entry is None:
        raise SystemExit('no legal entry')
    # Return: from the cut eastbound to Bozdechova's shipped westbound line.
    # Target: the node where #324 route 2 (rank 2, Bozdechova) meets the shipped street.
    rank2 = next(r for r in json.loads((Path(R.__file__).parent / 'routes.json').read_text(encoding='utf-8'))['legal']
                 if r['rank'] == 2)
    boz_nodes = {rank2['legs'][-1]['to_node']}
    ret = dijkstra(R, E, [(d0, a, bnode, CUT_NODE_WAY, ((a, bnode, CUT_NODE_WAY),))], boz_nodes, min_len=50)
    if ret is None:
        raise SystemExit('no legal return to Bozdechova')

    pts = []  # (x, z, name, way)

    def add(p, name, way):
        p = (round(p[0], 2), round(p[1], 2))
        if not pts or math.dist(pts[-1][:2], p) > 0.05:
            pts.append((p[0], p[1], name, way))

    add(gold_at(OSTROVSKEHO), 'Ostrovského', 'wayfinding')
    for p in entry_line:
        add(p, 'Ostrovského', 'wayfinding')
    for (u, v, w) in entry[1]:
        add(R.pos(u), E[(u, v, w)]['name'], w)
        add(R.pos(v), E[(u, v, w)]['name'], w)
    for (u, v, w) in ret[1]:
        add(R.pos(u), E[(u, v, w)]['name'], w)
        add(R.pos(v), E[(u, v, w)]['name'], w)
    stroup = b[0]
    for p in stroup[stroup.index(B0_JOIN):]:
        add(p, 'Stroupežnického', 'wayfinding')
    add(gold_at(AVENUE), 'Karla Engliše', 'wayfinding')

    s = 0.0
    line = []
    for i, (x, z, name, way) in enumerate(pts):
        if i:
            s += math.dist(pts[i - 1][:2], (x, z))
        line.append({'s': round(s, 2), 'x': x, 'z': z, 'street': name, 'way': way})

    legs = []
    for p in line:
        if legs and legs[-1]['street'] == p['street']:
            legs[-1]['to_s'] = p['s']
        else:
            legs.append({'street': p['street'], 'from_s': p['s'], 'to_s': p['s']})
    for leg in legs:
        leg['metres'] = round(leg['to_s'] - leg['from_s'], 2)
    cut_s, best = 0.0, 1e9
    for p, q in zip(line, line[1:]):
        d = seg_dist(R.START_CUT, (p['x'], p['z']), (q['x'], q['z']))
        if d < best:
            L = math.dist((p['x'], p['z']), (q['x'], q['z']))
            t = ((R.START_CUT[0] - p['x']) * (q['x'] - p['x']) + (R.START_CUT[1] - p['z']) * (q['z'] - p['z'])) / L / L
            best, cut_s = d, round(p['s'] + t * L, 2)
    names = [l['street'] for l in legs]
    # FreeDriveMap: West -432, East 336, North 192, South -2160; driving recovers within 10 m.
    def edge(x, z):
        return min(x + 432, 336 - x, z + 2160, 192 - z)
    outside, cur = [], None
    for i in range(int(line[-1]['s']) + 1):
        x, z = at(line, i)
        if edge(x, z) < 10:
            cur = [i, i] if cur is None else [cur[0], i]
        elif cur is not None:
            outside.append(cur); cur = None
    if cur is not None:
        outside.append(cur)
    mid = next(p for p in line if p['street'] == 'Svornosti')
    return {
        'pinned': {'pr': 324, 'commit': pinned.PIN, 'sha256': pinned.SHA256},
        'licence': 'Map data (c) OpenStreetMap contributors, ODbL 1.0 (via #324 osm-snapshot.json)',
        'frame': 'game metres, +X east, +Z north (roads.json convention)',
        'rules': 'car access, one-way and turn restrictions exactly as #324 route.py',
        'enters_gold_at': OSTROVSKEHO, 'leaves_gold_at': AVENUE,
        'entry_metres': round(entry[0], 2), 'return_metres_from_cut': round(ret[0] - d0, 2),
        'cut_s': cut_s, 'cut_offset_m': round(best, 3), 'midpoint': mid, 'length': line[-1]['s'],
        'atlas_recovery_inset_ranges_s': outside,
        'max_x': max(p['x'] for p in line),
        'legs': legs, 'street_order': names, 'line': line,
    }


def at(line, s):
    for p, q in zip(line, line[1:]):
        if s <= q['s']:
            t = (s - p['s']) / ((q['s'] - p['s']) or 1)
            return p['x'] + (q['x'] - p['x']) * t, p['z'] + (q['z'] - p['z']) * t
    return line[-1]['x'], line[-1]['z']


def cs_literal(g):
    """The Road entry for Wayfinding.cs, inserted by install.py."""
    pts = g['line']
    inner = []
    for p in pts[1:-1]:
        inner.append(f"new({p['x']}f, {p['z']}f)")
    rows = []
    row = '                    '
    for i, t in enumerate(inner):
        piece = t + ', '
        if len(row) + len(piece) > 112:
            rows.append(row.rstrip())
            row = '                    '
        row += piece
    rows.append(row + 'At(map, Avenue)),')
    head = ('                // Four-block public return (Navigation/AndelReturn, tasks 464-466): east on\n'
            '                // Ostrovského, north on Nádražní, east on Na Bělidle past the old cut, then\n'
            '                // Staropramenná, Vrázova, Svornosti, Jindřicha Plachty and Bozděchova to\n'
            '                // Karla Engliše. One-way loop: enter at its start, leave at its end. No busway.\n'
            '                new Road(Ostrovskeho, Avenue, true, At(map, Ostrovskeho),\n')
    return head + '\n'.join(rows) + '\n'


def main():
    g = build()
    text = json.dumps(g, ensure_ascii=False, indent=1) + '\n'
    cs = cs_literal(g)
    if '--check' in sys.argv:
        ok = (HERE / 'graph.json').read_text(encoding='utf-8') == text and \
             (HERE / 'road.cs.txt').read_text(encoding='utf-8') == cs
        print('graph.json and road.cs.txt current' if ok else 'STALE outputs')
        sys.exit(0 if ok else 1)
    (HERE / 'graph.json').write_text(text, encoding='utf-8', newline='\n')
    (HERE / 'road.cs.txt').write_text(cs, encoding='utf-8', newline='\n')
    print(f"length {g['length']} m, entry {g['entry_metres']} m, cut at s={g['cut_s']}, legs:")
    for leg in g['legs']:
        print(f"  {leg['street']:<20} {leg['from_s']:>8} {leg['metres']:>8}")


if __name__ == '__main__':
    main()
