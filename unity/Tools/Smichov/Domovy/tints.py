"""Per-window glass tints for the Ženské domovy sashes (tasks 134–136).

Before this step every Domovy sash carried vertex colour (255, 255, 255).
The evening rooms in PragueSurface.shader key each window on its atlas tile
and the red byte of that colour, so with only three sash tiles the 160
street-facing windows on Radlická showed a few repeating rooms.

Each opening gets one neutral tint (t, t, min(255, t + 4)) with t in
224..255, the same range and form that buildings.py writes for house
windows. The value comes from a hash of the opening's rounded centre, so it
does not draw from the layer's seeded generator and no tile or bay moves.
A window's tint differs by at least GAP steps from the window beside it and
the window directly above or below it on the same wall plane, so no storey
or column settles on one value. Panels, doors, stair
glazing and every other vertex keep their colour.

The tint is a fictional occupancy seed for the lighting effect. It does not
describe real residents or measured glass.
"""
from dataclasses import dataclass
import hashlib
import math

import numpy as np

LOW, HIGH = 224, 255
SEED = b'domovy-134'
BESIDE = 4.5          # metres along the wall, as EveningRooms counts neighbours
ROW = .6              # centres within this height share a storey
ABOVE = 4.5           # next storey up or down, same column
COLUMN = .6           # centres within this distance along the wall share a column
GAP = 3               # neighbouring tints differ by at least this many sRGB steps


@dataclass
class Opening:
    """A glass opening: a run of vertices in the glazing mesh."""
    start: int
    end: int
    kind: str          # 'sash', 'attic' or 'ribbon'
    centre: tuple = ()
    normal: tuple = ()
    tint: int = 255


def colour(t):
    return (t, t, min(255, t+4), 255)


def hashed(centre):
    key = ','.join(f'{round(c*20)}' for c in centre).encode()
    digest = hashlib.blake2s(key, key=SEED, digest_size=8).digest()
    return int.from_bytes(digest, 'little')


def plane_key(o):
    nx, nz = o.normal
    angle = round(math.degrees(math.atan2(nz, nx))/5)
    offset = round((o.centre[0]*nx + o.centre[2]*nz)/.5)
    return angle, offset


def along(o):
    nx, nz = o.normal
    return o.centre[0]*-nz + o.centre[2]*nx


def neighbours(openings):
    """Pairs beside each other on one storey, or stacked in one column."""
    groups = {}
    for i, o in enumerate(openings):
        groups.setdefault(plane_key(o), []).append(i)
    pairs = set()
    for members in groups.values():
        for n, i in enumerate(members):
            a = openings[i]
            for j in members[n+1:]:
                b = openings[j]
                du = abs(along(a)-along(b))
                dy = abs(a.centre[1]-b.centre[1])
                if (dy < ROW and du < BESIDE) or (du < COLUMN and dy < ABOVE):
                    pairs.add((min(i, j), max(i, j)))
    return sorted(pairs)


def locate(mesh, openings):
    p = np.asarray(mesh.points, float)
    for o in openings:
        q = p[o.start:o.end]
        o.centre = tuple(float(v) for v in q.mean(0))
        n = np.asarray(mesh.normals[o.start], float)
        h = math.hypot(n[0], n[2])
        o.normal = (float(n[0]/h), float(n[2]/h))


def assign(mesh, openings):
    """Write one tint per opening into mesh.colors. Returns the neighbour pairs."""
    openings[:] = [o for o in openings if o.end > o.start]   # degenerate rects add no vertices
    locate(mesh, openings)
    pairs = neighbours(openings)
    near = {i: set() for i in range(len(openings))}
    for a, b in pairs:
        near[a].add(b)
        near[b].add(a)
    span = HIGH-LOW+1
    order = sorted(range(len(openings)), key=lambda i: (plane_key(openings[i]),
                                                       round(openings[i].centre[1], 1),
                                                       round(along(openings[i]), 2)))
    done = set()
    for i in order:
        o = openings[i]
        start = hashed(o.centre) % span
        taken = {openings[j].tint for j in near[i] if j in done}
        # 7 is coprime with 32, so the probe visits every value once.
        candidates = [LOW + (start+step*7) % span for step in range(span)]
        o.tint = next((t for t in candidates if all(abs(t-u) >= GAP for u in taken)),
                      max(candidates, key=lambda t: min((abs(t-u) for u in taken), default=span)))
        done.add(i)
        for v in range(o.start, o.end):
            if tuple(mesh.colors[v]) != (255, 255, 255, 255):
                raise ValueError('Opening vertex is not plain white glass')
            mesh.colors[v] = colour(o.tint)
    return pairs


def stats(openings, pairs):
    t = np.array([o.tint for o in openings], float)

    def linear(x):
        x = np.asarray(x, float)/255
        return np.where(x <= .04045, x/12.92, ((x+.055)/1.055)**2.4)
    return dict(
        openings=len(openings),
        tint_min=int(t.min()), tint_max=int(t.max()), distinct=int(len(set(t))),
        neighbour_pairs=len(pairs),
        same_tint_neighbours=sum(openings[a].tint == openings[b].tint for a, b in pairs),
        min_neighbour_gap=min((abs(openings[a].tint-openings[b].tint) for a, b in pairs), default=0),
        mean_srgb_factor=round(float(t.mean()/255), 4),
        mean_linear_factor=round(float(linear(t).mean()), 4),
    )


TABLE = __import__('pathlib').Path(__file__).resolve().parent / 'tints.csv'


def table(openings):
    """One row per opening in glazing order, for review and --check."""
    lines = ['opening,kind,first_vertex,x,y,z,nx,nz,tint']
    for i, o in enumerate(openings):
        lines.append(f'{i},{o.kind},{o.start},' + ','.join(f'{v:.3f}' for v in (*o.centre, *o.normal))
                     + f',{o.tint}')
    return '\n'.join(lines) + '\n'


def main():
    import argparse
    import json
    import sys
    sys.path.insert(0, str(TABLE.parent))
    import domovy
    parser = argparse.ArgumentParser(description='Write or check tints.csv (does not write Domovy.bytes).')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    _, layer = domovy.generate()
    text = table(layer.openings)
    if args.check:
        if TABLE.read_text(encoding='utf-8') != text:
            raise SystemExit('Run tints.py to refresh ' + TABLE.name)
    else:
        TABLE.write_text(text, encoding='utf-8')
    print(json.dumps(layer.report['window tints']))


if __name__ == '__main__':
    main()
