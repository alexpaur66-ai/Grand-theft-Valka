"""Measure how sparse the local ambience is near the Na Konvářce gates and
the Ženské domovy court, using the game's own source positions and the
level formulas of the runtime sound code (Assets/PragueDrive/Sound).

Inputs (all committed): Resources/Traffic/Lanes.csv, Resources/Transit/Track.csv,
Resources/Crowd/Promenades.csv and the fixed anchors of GardenBirdSound.cs and
ParkedBusSound.cs. Output: spots.csv. Run: python3 -I survey.py [--check]
"""
import csv, io, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, '..', '..', '..', 'Assets', 'PragueDrive', 'Resources')

# Runtime anchors copied from the C# sources named.
GARDEN_BIRDS = [(5.45, -2031.2), (11.6, -2078.0)]   # GardenBirdSound.cs SetGardenBirds
BUS_GRILLE = (67.536, -380.290)                     # ParkedBusSound.cs BusListener

# Candidate regions: centre and search radius in metres (x east, z north).
REGIONS = {
    # W3 arched gate leaf, SouthGardens/proposed-collisions.json garden row
    'konvarce-w3-gate': ((7.945, -2076.768), 14.0),
    # E3 gate sill centre, SouthGardens/passable.json
    'konvarce-e3-gate': ((5.38, -2033.28), 14.0),
    # Court central path box x -84..-74, z -375..-350 (DomovyLife), centre
    'domovy-court': ((-79.0, -362.5), 14.0),
    # The two new sources (HillCourtsSound.cs HillCourtsPlaces)
    'konvarce-log-store': ((18.902, -2100.420), 10.0),
    'domovy-window': ((-80.58, -373.87), 10.0),
}


def polylines(path, xcol, zcol):
    lines, cur = [], []
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.reader(f):
            if not row or row[0] == xcol:
                continue
            if row[0].startswith('@'):
                if cur:
                    lines.append(cur)
                cur = []
                continue
            cur.append((float(row[0]), float(row[2] if zcol == 2 else row[1])))
    if cur:
        lines.append(cur)
    return lines


def seg_dist(p, a, b):
    ax, az = a; bx, bz = b; px, pz = p
    dx, dz = bx - ax, bz - az
    l2 = dx * dx + dz * dz
    t = 0 if l2 == 0 else max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / l2))
    return math.hypot(px - ax - t * dx, pz - az - t * dz)


def nearest(p, lines):
    return min(seg_dist(p, l[i], l[i + 1]) for l in lines for i in range(len(l) - 1))


def traffic_level(d):      # PassingCar.cs TrafficListener.Hear, car at distance d
    if d >= 64: return 0.0
    f = 1 - d * d / 64 ** 2
    return f * f / math.sqrt(1 + d * d / 24)


def tram_level(d):         # DriveSynth.cs DriveFrame.SetTram
    return max(0, min(1, 1.08 - d / 125)) / math.sqrt(1 + d * d / 84)


def bird_level(p):         # GardenBirdSound.cs GardenBirdAt
    best = 0.0
    for b in GARDEN_BIRDS:
        d2 = (b[0] - p[0]) ** 2 + (b[1] - p[1]) ** 2
        if d2 < 63 * 63:
            e = 1 - d2 / 63 ** 2
            best = max(best, e * e / math.sqrt(1 + d2 / 590))
    return best


def bus_level(p):          # ParkedBusSound.cs BusListener.At
    d2 = (BUS_GRILLE[0] - p[0]) ** 2 + (BUS_GRILLE[1] - p[1]) ** 2
    if d2 >= 25 * 25: return 0.0
    e = 1 - d2 / 625
    return e * e / math.sqrt(1 + d2 / 16)


def chat_pairs():
    with open(os.path.join(RES, 'Crowd', 'Promenades.csv'), newline='') as f:
        rows = list(csv.DictReader(f))
    return [(float(r['x0']), float(r['z0'])) for r in rows if r['role'] in ('2', '3')]


def chat_level(p, talkers):  # StreetLife.cs Conversations, full speaking turn
    s = 0.0
    for t in talkers:
        d2 = (t[0] - p[0]) ** 2 + (t[1] - p[1]) ** 2
        if d2 < 14 * 14:
            e = 1 - d2 / 196
            s += e * e / math.sqrt(1 + d2 / 9)
    return min(1.0, s)


def measure():
    lanes = polylines(os.path.join(RES, 'Traffic', 'Lanes.csv'), 'x', 1)
    track = polylines(os.path.join(RES, 'Transit', 'Track.csv'), 'x', 1)
    talkers = chat_pairs()
    out = []
    for name, ((cx, cz), radius) in REGIONS.items():
        best = None
        for i in range(-int(radius), int(radius) + 1):
            for j in range(-int(radius), int(radius) + 1):
                if i * i + j * j > radius * radius:
                    continue
                p = (cx + i, cz + j)
                dl, dt = nearest(p, lanes), nearest(p, track)
                v = dict(region=name, x=p[0], z=p[1], lane_m=dl, tram_m=dt,
                         traffic=traffic_level(dl), tram=tram_level(dt), birds=bird_level(p),
                         bus=bus_level(p), chat=chat_level(p, talkers))
                v['local'] = v['traffic'] + v['tram'] + v['birds'] + v['bus'] + v['chat']
                if i == 0 and j == 0:
                    centre = dict(v, kind='anchor')
                if best is None or v['local'] < best['local'] - 1e-9:
                    best = dict(v, kind='quietest')
        out += [centre, best]
    return out


def render(rows):
    f = io.StringIO()
    cols = ['region', 'kind', 'x', 'z', 'lane_m', 'tram_m', 'traffic', 'tram', 'birds', 'bus', 'chat', 'local']
    w = csv.writer(f, lineterminator='\n')
    w.writerow(cols)
    for r in rows:
        w.writerow([r[c] if isinstance(r[c], str) else f'{r[c]:.3f}' for c in cols])
    return f.getvalue()


if __name__ == '__main__':
    text = render(measure())
    path = os.path.join(HERE, 'spots.csv')
    if '--check' in sys.argv:
        ok = open(path, encoding='utf-8').read() == text
        print('spots.csv', 'current' if ok else 'STALE')
        sys.exit(0 if ok else 1)
    open(path, 'w', encoding='utf-8').write(text)
    print(text)
