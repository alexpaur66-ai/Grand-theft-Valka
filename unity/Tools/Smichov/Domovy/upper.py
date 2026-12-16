"""Reversible upper-floor trial for the Radlická (west) face of Ženské domovy:
two widths of shallow balcony stacks, a gallery along the top full row, a
rail on the main roof edge and a thin projecting roof slab over the set-back
attic. Tasks 80-82 of issue #7, from findings F4-F6 of the Radlická study in
PR #127 (reference R1, Wikimedia Commons, ŠJů, CC BY-SA 4.0). No image is
stored and no geometry is traced: every part is an original box placed on
the shell axes that domovy.py already reads.

    python3 unity/Tools/Smichov/Domovy/upper.py          # print the report
    python3 -m unittest unity/Tools/Smichov/Domovy/test_upper.py -v

Interface. `build(layer)` takes a finished or unfinished `domovy.Layer`, reads
its body and attic faces, sash bays and wall heights, and returns an `Upper`
with its own meshes, a list of `Part` records and a report. It never edits
the layer, Houses.bytes, Ground.bytes or any pack, so leaving the call out
removes the trial completely. `ribbon(layer)` is an isolated helper for the
attic glazing of F5; it is off by default because it would double the 28
punched attic windows that `Layer.attic()` draws on the same wall. See
`attic_limits()` for the exact numbers.

Measured here means read from the committed shell (Houses.bytes and the
generator's seeded bay layout). Every other dimension is an estimate and is
labelled as such where it is defined.
"""
from dataclasses import dataclass, field
import json
from pathlib import Path
import random
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import domovy  # noqa: E402
from domovy import GLASS, INFILL, Mesh, WINDOW_TILES, tile_uv, tint  # noqa: E402

# ---------------------------------------------------------------- dimensions

# Measured from Houses.bytes on the west body wall (face 17) and the west
# attic wall (upper face 6). The tests assert that these still hold.
COPING_TOP = 25.892        # top of the 0.25 m projecting coping of the main roof
COPING_REACH = .25
ATTIC_COPING = (28.685, .052)   # bottom and depth of the attic coping band

# Inferred from R1 (F4): the north stack is four window axes wide and starts
# one and a half axes from the north corner, the south stack is three axes
# wide and ends at the last bay. Axes are the sash centres domovy.py draws,
# 30 per row, about 2.1 m apart. "Window axis" assumes that one real window
# corresponds to one sash axis (F3: window and panel alternate). Indices are
# zero-based from the north corner.
STACKS = {'north': (1, 4), 'south': (27, 29)}
# R1 shows three stacked balcony levels on both stacks, a plain ground floor
# below them and a continuous gallery on the top full row. Shell rows are
# counted from 0 (the lowest drawn window row); row 5 is the top full row.
STACK_ROWS = (2, 3, 4)
GALLERY_ROW = 5

# Estimates. R1 does not give depths, so "shallow" is read as one standing
# person deep. Rail height follows the usual 1.0 m guard height; slab and
# rail sections are typical for 1930s cantilevered concrete with later steel
# rails. None of these is measured.
DEPTH = 1.0                # balcony projection beyond the wall plane
SLAB = .18                 # slab thickness; slab top sits on the bay bottom
RAIL = 1.0                 # handrail top above the slab or coping
POST = .05                 # square post section
POST_SPACING = 1.25        # maximum clear post pitch along a rail
HANDRAIL = (.05, .06)      # height, depth
PANEL_INSET = .03          # infill sheet behind the front of the posts
PANEL_GAP = .1             # clear gap between slab and infill
CAP = (.12, .12, .02)      # wall plate at each rail end: width, height, depth
WALL = INFILL              # front of the domovy.py render, where wall plates sit
TERRACE_INSET = .12        # rail centre line on the coping, from the wall plane
ROOF_REACH = .5            # attic slab overhang along the face (F5, estimate)
ROOF_END = 1.0             # extra overhang beyond each attic end (F5, estimate)

SLAB_COLOR = 'e3e5e1'      # cool light render, matching F7 in kind only
SOFFIT = 'c9ccc8'
STEEL = '3b4446'
INFILL_COLOR = 'aeb9b8'    # glazed or sheet infill (F4: either; unverified)
MULLION = '2f3b44'


@dataclass(frozen=True)
class Part:
    """One placed box, in the local frame of `wall` ('body' or 'attic')."""
    kind: str      # slab, post, handrail, panel, cap, roof
    group: str     # north-2, south-4, gallery, terrace, attic
    wall: str
    u0: float
    u1: float
    y0: float
    y1: float
    d0: float
    d1: float
    back: bool = False  # back face drawn: the part stands free of the wall


@dataclass
class Upper:
    face: object
    attic: object
    meshes: list
    parts: list = field(default_factory=list)
    report: dict = field(default_factory=dict)

    def batches(self):
        return [m.export() for m in self.meshes if m.triangles()]


# ---------------------------------------------------------------- shell readings

def west_face(layer):
    """The Radlická wall: the longest body wall, as `Layer.prominent()`."""
    index, = layer.prominent()
    return layer.body[index]


def attic_face(layer, face):
    """The attic wall parallel to and behind the Radlická wall."""
    best = None
    for f in layer.upper:
        if f.t @ face.t < .99:
            continue
        _, d = face.local(np.array([f.a[0], f.b[0]]), np.array([f.a[1], f.b[1]]))
        if best is None or f.length > best[0].length:
            best = (f, d)
    return best[0]


def rows(layer, face):
    """Bay bottom (inferred floor line) and sash axes for each window row."""
    out = {}
    for bay in layer.bays:
        if bay.face == face.index and bay.kind == 'sash':
            out.setdefault(bay.y1, []).append(bay)
    table = []
    for head in sorted(out):
        bays = sorted(out[head], key=lambda b: b.u0)
        axes = []
        for b in bays:
            # Same split as Layer.facades(): two sashes per 3.9 m bay.
            n = max(1, round((b.u1-b.u0)/1.95))
            axes += [b.u0 + (i+.5)*(b.u1-b.u0)/n for i in range(n)]
        table.append(dict(head=head, floor=max(b.y0 for b in bays), axes=axes))
    return table


def stack_span(axes, first, last, length):
    """Slab ends halfway between the outer axes and their neighbours."""
    left = (axes[first-1]+axes[first])/2 if first else axes[0]-(axes[1]-axes[0])/2
    right = ((axes[last]+axes[last+1])/2 if last+1 < len(axes)
             else axes[last]+(axes[last]-axes[last-1])/2)
    return max(left, .2), min(right, length-.2)


def attic_limits(layer):
    """Where set-back glazing may go, and what already occupies that wall.

    The numbers mirror `Layer.attic()` so that a later change there shows up
    as a failing test rather than as doubled faces.
    """
    face = west_face(layer)
    attic = attic_face(layer, face)
    low, high = layer.upper_walls[attic.index]
    n = int((attic.length-.6)//domovy.UPPER_PITCH)
    sill = low+.85
    head = min(sill+1.45, high-.35)
    centres = [attic.length/2 + (i-(n-1)/2)*domovy.UPPER_PITCH for i in range(n)]
    _, setback = face.local(np.array([attic.a[0], attic.b[0]]), np.array([attic.a[1], attic.b[1]]))
    return dict(
        attic_face=attic.index, length=round(attic.length, 3),
        wall=(round(low, 3), round(high, 3)),
        setback=tuple(round(-float(s), 3) for s in setback),
        coping=(ATTIC_COPING[0], round(high, 3), ATTIC_COPING[1]),
        punched=dict(count=n, pitch=domovy.UPPER_PITCH, width=1.2, glass=GLASS,
                     sill=round(sill, 3), head=round(head, 3),
                     trim=(round(sill-.06, 3), round(head+.07, 3)), reach=.09,
                     first=round(centres[0], 3), last=round(centres[-1], 3)),
        # Free band for continuous glazing once the punched windows go:
        # 0.15 m curb above the terrace, 0.1 m below the coping band.
        ribbon=dict(u=(.3, round(attic.length-.3, 3)),
                    y=(round(low+.15, 3), round(ATTIC_COPING[0]-.1, 3)),
                    glass=GLASS, mullion=(GLASS, .07)),
    )


# ---------------------------------------------------------------- parts

def block(mesh, face, u0, u1, y0, y1, d0, d1, color, *, back=False, under=None):
    """Closed box in the wall frame. The back face is drawn only on request."""
    n = (face.n[0], 0, face.n[1])
    t = (face.t[0], 0, face.t[1])
    flat = [(0, 0), (0, 1), (1, 1), (1, 0)]
    at = face.at
    mesh.polygon([at(u0, y0, d1), at(u0, y1, d1), at(u1, y1, d1), at(u1, y0, d1)], color, flat, facing=n)
    if back:
        mesh.polygon([at(u0, y0, d0), at(u0, y1, d0), at(u1, y1, d0), at(u1, y0, d0)],
                     tint(color, .8), flat, facing=tuple(-v for v in n))
    for y, up, tone in ((y1, 1, tint(color, 1.04)), (y0, -1, under or tint(color, .78))):
        mesh.polygon([at(u0, y, d0), at(u1, y, d0), at(u1, y, d1), at(u0, y, d1)], tone, flat,
                     facing=(0, up, 0))
    for u, sign in ((u0, -1), (u1, 1)):
        mesh.polygon([at(u, y0, d0), at(u, y1, d0), at(u, y1, d1), at(u, y0, d1)],
                     tint(color, .9), flat, facing=tuple(sign*v for v in t))


class Builder:
    def __init__(self, layer):
        self.layer = layer
        self.face = west_face(layer)
        self.attic = attic_face(layer, self.face)
        self.mesh = Mesh('Domovy · balconies', '', .3, .25)
        self.parts = []

    def put(self, kind, group, wall, u0, u1, y0, y1, d0, d1, color, **kw):
        face = self.face if wall == 'body' else self.attic
        block(self.mesh, face, u0, u1, y0, y1, d0, d1, color, **kw)
        self.parts.append(Part(kind, group, wall, *(round(float(v), 4) for v in (u0, u1, y0, y1, d0, d1)),
                               back=bool(kw.get('back', False))))

    def posts(self, a, b):
        """Evenly spaced post centres from a to b, both ends included."""
        n = max(1, int(np.ceil((b-a)/POST_SPACING - 1e-9)))
        return [a + i*(b-a)/n for i in range(n+1)]

    def rail(self, group, wall, u0, u1, floor, front, *, returns, panels=True):
        """Posts, handrail and infill along u at depth `front`, plus returns."""
        h, w = HANDRAIL
        top = floor+RAIL
        half = POST/2
        along = self.posts(u0+half, u1-half)
        for u in along:
            self.put('post', group, wall, u-half, u+half, floor, top-h, front-POST, front, STEEL, back=True)
        self.put('handrail', group, wall, u0, u1, top-h, top, front-w, front, STEEL, back=True)
        if not panels:
            # An open rail: one mid rail instead of infill sheets.
            mid = floor + (RAIL-h)/2
            self.put('handrail', group, wall, u0+POST, u1-POST, mid-.02, mid+.02,
                     front-POST+.01, front-.01, STEEL, back=True)
        for a, b in zip(along, along[1:]) if panels else ():
            self.put('panel', group, wall, a+half, b-half, floor+PANEL_GAP, top-h-.05,
                     front-POST, front-PANEL_INSET, INFILL_COLOR, back=True)
        if not returns:
            return
        for u, sign in ((u0, 1), (u1, -1)):
            a, b = sorted((u, u+sign*POST))
            # Side rail back to the wall, one intermediate post, a wall plate.
            back = WALL+CAP[2]
            mid = (back+front-POST)/2
            self.put('post', group, wall, a, b, floor, top-h, mid-half, mid+half, STEEL, back=True)
            self.put('handrail', group, wall, a, b, top-h, top, back, front-w, STEEL, back=True)
            for d0, d1 in ((back, mid-half), (mid+half, front-POST)):
                self.put('panel', group, wall, a+.01, b-.01, floor+PANEL_GAP, top-h-.05,
                         d0, d1, INFILL_COLOR, back=True)
            c = (a+b)/2
            self.put('cap', group, wall, c-CAP[0]/2, c+CAP[0]/2, top-CAP[1], top, WALL, back, STEEL)

    def balcony(self, group, u0, u1, floor):
        self.put('slab', group, 'body', u0, u1, floor-SLAB, floor, 0., DEPTH, SLAB_COLOR, under=SOFFIT)
        self.rail(group, 'body', u0, u1, floor, DEPTH, returns=True)

    def terrace(self):
        """Rail on the coping of the main roof, in front of the attic (F5, F6)."""
        L = self.face.length
        front = TERRACE_INSET+POST/2
        self.rail('terrace', 'body', .3, L-.3, COPING_TOP, front, returns=False, panels=False)
        for u in (.3, L-.3-POST):
            # End caps close the open ends of the handrail on the coping.
            self.put('cap', 'terrace', 'body', u-.01, u+POST+.01, COPING_TOP+RAIL-HANDRAIL[0]-.01,
                     COPING_TOP+RAIL+.01, front-HANDRAIL[1]-.01, front+.01, STEEL, back=True)

    def roof_edge(self, top):
        """Thin projecting slab over the attic, flush with its roof (F5, F6)."""
        L = self.attic.length
        low = ATTIC_COPING[0]
        self.put('roof', 'attic', 'attic', -ROOF_END, L+ROOF_END, low, top, 0., ROOF_REACH,
                 SLAB_COLOR, under=SOFFIT)
        # Beyond each attic end the slab is free, so its back face is visible.
        # Along the attic the back would lie on the shell wall: leave it out.
        at, n = self.attic.at, (-self.attic.n[0], 0, -self.attic.n[1])
        for u0, u1 in ((-ROOF_END, 0.), (L, L+ROOF_END)):
            self.mesh.polygon([at(u0, low, 0.), at(u0, top, 0.), at(u1, top, 0.), at(u1, low, 0.)],
                              tint(SLAB_COLOR, .8), facing=n)


def build(layer, *, stacks=STACKS, stack_rows=STACK_ROWS, gallery=True, terrace=True,
          roof=True):
    """Geometry for the trial. Never modifies `layer`."""
    b = Builder(layer)
    table = rows(layer, b.face)
    axes = table[GALLERY_ROW]['axes']
    spans = {name: stack_span(axes, *pick, b.face.length) for name, pick in stacks.items()}
    for name, (u0, u1) in spans.items():
        for r in stack_rows:
            b.balcony(f'{name}-{r}', u0, u1, table[r]['floor'])
    if gallery:
        lo = min(u0 for u0, _ in spans.values())
        hi = max(u1 for _, u1 in spans.values())
        b.balcony('gallery', lo, hi, table[GALLERY_ROW]['floor'])
    if terrace:
        b.terrace()
    if roof:
        b.roof_edge(layer.upper_walls[b.attic.index][1])
    up = Upper(b.face, b.attic, [b.mesh], b.parts)
    up.report = dict(
        face=b.face.index, attic_face=b.attic.index,
        stacks={k: dict(u=[round(v, 3) for v in s], width=round(s[1]-s[0], 3),
                        axes=stacks[k][1]-stacks[k][0]+1) for k, s in spans.items()},
        floors={r: round(table[r]['floor'], 3) for r in (*stack_rows, GALLERY_ROW)},
        posts=sum(p.kind == 'post' for p in b.parts),
        triangles=b.mesh.triangles())
    return up


def ribbon(layer, mesh=None, pitch=domovy.UPPER_PITCH/2, seed=80_82):
    """Continuous attic glazing for F5. Use only with the punched attic
    windows on that wall suppressed: both sit at depth GLASS on the same wall."""
    lim = attic_limits(layer)
    attic = layer.upper[lim['attic_face']]
    mesh = mesh or Mesh('Domovy · attic ribbon', 'Smichov/FacadeBays', .38, .045)
    frame = Mesh('Domovy · attic mullions', '', .3, .25)
    (u0, u1), (y0, y1) = lim['ribbon']['u'], lim['ribbon']['y']
    n = max(1, round((u1-u0)/pitch))
    step = (u1-u0)/n
    rng = random.Random(seed)
    for i in range(n):
        a, b = u0+i*step, u0+(i+1)*step
        domovy.rect(mesh, attic, a+.03, b-.03, y0, y1, GLASS, 'ffffff',
                    list(tile_uv('window', rng.choice(WINDOW_TILES))))
    for i in range(n+1):
        u = u0+i*step
        block(frame, attic, u-.03, u+.03, y0, y1, 0., lim['ribbon']['mullion'][1], MULLION)
    block(frame, attic, u0-.03, u1+.03, y0-.06, y0, 0., .09, MULLION)
    return [mesh, frame]


def conflicts(layer, limits=None):
    """Punched attic windows that a ribbon over the free band would cover."""
    lim = limits or attic_limits(layer)
    p = lim['punched']
    (u0, u1), (y0, y1) = lim['ribbon']['u'], lim['ribbon']['y']
    n = p['count']
    out = []
    for i in range(n):
        c = lim['length']/2 + (i-(n-1)/2)*p['pitch']
        if c+.6 > u0 and c-.6 < u1 and p['head'] > y0 and p['sill'] < y1:
            out.append(round(c, 3))
    return out


def main():
    layer = domovy.Layer()
    up = build(layer)
    report = dict(up.report, attic=attic_limits(layer), ribbon_conflicts=len(conflicts(layer)))
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
