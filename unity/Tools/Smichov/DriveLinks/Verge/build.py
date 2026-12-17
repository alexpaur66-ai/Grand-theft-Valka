"""Fit the two masonry verges on the south bank of the Kesnerka link."""
import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from DomovyEdge.edge import Mesh, fit_row
from DriveLinks.corridor import centre, paving
from geometry import DATA, write_pack
from HillGarage.ground import Ground, box_corners

# Metres. The low toe and stone coping share this footprint. Heights come
# from the wheel mesh and do not affect the PG01 obstacle rows.
FRONT = -.28
BACK = .35
BATTER = .13
CAP_FRONT = -.20
CAP_BACK = .32
CAP_HEIGHT = .09
BAY = 2.05
COURSE = .23
STONE_RELIEF = .032


@dataclass(frozen=True)
class WallRun:
    start: float
    end: float
    side: int
    start_offset: float
    end_offset: float


# Both runs follow the south bank. The link doubles back between them.
# Leave the mapped arm, bend, nearby house plots and end transitions open.
RUNS = (WallRun(110.5, 138., 1, 6.7, 8.1), WallRun(174., 194., -1, 7.2, 8.4))


@dataclass(frozen=True)
class Node:
    s: float
    xz: np.ndarray
    outward: np.ndarray

    def at(self, offset):
        return self.xz + offset * self.outward


def alignment(run):
    line = centre()
    for s in np.linspace(run.start, run.end, math.ceil((run.end - run.start) / BAY) + 1):
        a, b = (sh.get_coordinates(line.interpolate(s + delta))[0] for delta in (-.45, .45))
        axis = (b-a) / np.linalg.norm(b-a)
        outward = run.side * np.array([-axis[1], axis[0]])
        t = (s-run.start) / (run.end-run.start)
        offset = run.start_offset + t*(run.end_offset - run.start_offset)
        yield Node(float(s), sh.get_coordinates(line.interpolate(s))[0] + offset*outward, outward)


def panels(run):
    nodes = list(alignment(run))
    return zip(nodes, nodes[1:])


def contacts():
    """PG01 rows in wall and station order. Append after the existing rows."""
    result = []
    for run in RUNS:
        for a, b in panels(run):
            footprint = [a.at(FRONT-STONE_RELIEF), b.at(FRONT-STONE_RELIEF), b.at(BACK), a.at(BACK)]
            row = fit_row(footprint, b.xz-a.xz, pad=.015)
            result.append([round(v, 5) for v in row])
    return result


def point(xz, y):
    return (xz[0], y, xz[1])


def horizontal(xz):
    return (xz[0], 0, xz[1])


def height(ground, at):
    return ground.sample(*at)[0]


@dataclass(frozen=True)
class Section:
    node: Node
    bottom: float
    top: float
    toe: float

    def front(self, y, proud=0.):
        mix = (y-self.bottom) / (self.top-self.bottom)
        return point(self.node.at(FRONT + BATTER*mix - proud), y)


def section(ground, node, run):
    # The shoulder keeps the smooth street grading. Bury the toe, and set a
    # low coping from the rise into the bank over the next four metres.
    toe = height(ground, node.at(FRONT))
    rear = height(ground, node.at(BACK))
    rise = height(ground, node.at(4.0)) - toe
    end = min(node.s-run.start, run.end-node.s)
    taper = min(1., end/3.4)
    exposed = .33 + taper*(np.clip(rise+.32, .54, 1.22) - .33)
    top = max(toe+exposed, rear+.16)
    return Section(node, min(toe, rear)-.18, top, toe)


def camera_tops(ground):
    """The same wall rows with a rounded-up bound on each coping cap."""
    rows = iter(contacts())
    tops = []
    for run in RUNS:
        levels = [section(ground, node, run).top + CAP_HEIGHT for node in alignment(run)]
        for a,b in zip(levels, levels[1:]):
            tops.append([*next(rows), math.ceil(1000*max(a,b))/1000])
    return tops


def face(mesh, points, colour, normal, uv=None):
    if uv is None:
        uv = [(p[0]*.38+p[2]*.63,p[1]*.75) for p in points]
    # Tessellate each facet explicitly where a bend or a graded cap makes
    # the four corners slightly nonplanar.
    for ids in ((0, 1, 2), (0, 2, 3)):
        mesh.polygon([points[i] for i in ids], colour, [uv[i] for i in ids], facing=normal)


def structure(mesh, cap, a, b, first, last):
    na, nb = a.node, b.node
    inward = horizontal(-na.outward-nb.outward)
    outward = horizontal(na.outward+nb.outward)
    along = horizontal(nb.xz-na.xz)
    low_front = [a.front(a.bottom), b.front(b.bottom)]
    high_front = [a.front(a.top), b.front(b.top)]
    low_back = [point(na.at(BACK), a.bottom), point(nb.at(BACK), b.bottom)]
    high_back = [point(na.at(BACK-.07), a.top), point(nb.at(BACK-.07), b.top)]
    face(mesh, low_front + high_front[::-1], (103, 97, 86), inward)
    face(mesh, low_back + high_back[::-1], (129, 122, 104), outward)
    if first:
        face(mesh, [low_front[0], high_front[0], high_back[0], low_back[0]], (154, 143, 125),
             tuple(-v for v in along))
    if last:
        face(mesh, [low_front[1], high_front[1], high_back[1], low_back[1]], (154, 143, 125), along)
    # Two roughly one-metre coping stones per bay. Narrow dark vertical
    # joints separate the caps over the common wall core.
    cuts = ((0.0,.497), (.503,1.0))
    for u, v in cuts:
        front = [na.at(CAP_FRONT)*(1-t)+nb.at(CAP_FRONT)*t for t in (u,v)]
        back = [na.at(CAP_BACK)*(1-t)+nb.at(CAP_BACK)*t for t in (u,v)]
        levels = [a.top*(1-t)+b.top*t for t in (u,v)]
        bottom = [point(p,y-.035) for p,y in zip(front+back[::-1], levels+levels[::-1])]
        top = [point(p,y+CAP_HEIGHT) for p,y in zip(front+back[::-1], levels+levels[::-1])]
        station = [na.s*(1-t)+nb.s*t for t in (u,v)]
        l, r = (s / 5.05 for s in station)
        face(cap, top, (207, 201, 183), (0,1,0), [(.06,l),(.06,r),(.94,r),(.94,l)])
        for i, j, normal in ((0,1,inward), (1,2,along), (2,3,outward), (3,0,tuple(-v for v in along))):
            face(cap, [bottom[i], bottom[j], top[j], top[i]], (170, 162, 145), normal)


def rock_face(mesh, a, b, rng):
    """Staggered shallow stone relief, bounded by the underlying wall."""
    inward = horizontal(-a.node.outward-b.node.outward)
    length = b.node.s-a.node.s

    def face_point(t, y, relief):
        bottom = a.bottom*(1-t)+b.bottom*t
        top = a.top*(1-t)+b.top*t
        y = float(np.clip(y, bottom, top-.025))
        mix = (y-bottom)/(top-bottom)
        offset = FRONT + BATTER*mix - relief
        return np.asarray(point(a.node.at(offset)*(1-t)+b.node.at(offset)*t,y))

    first = math.floor(min(a.bottom,b.bottom)/COURSE)
    last = math.ceil(max(a.top,b.top)/COURSE)
    for row in range(first, last):
        low, high = row*COURSE+.008, (row+1)*COURSE-.011
        x = -.24 if row%2 else 0.
        while x < length:
            end = x + rng.uniform(.34,.62)
            u, v = max(x,0.)+.008, min(end,length)-.009
            x = end
            if v-u < .055:
                continue
            u, v = u/length, v/length
            corners = (face_point(u,low,0.),face_point(v,low,0.),
                       face_point(v,high,0.),face_point(u,high,0.))
            if min(corners[2][1]-corners[1][1], corners[3][1]-corners[0][1]) < .03:
                continue
            proud = rng.uniform(.017,STONE_RELIEF)
            inset = min(.016/length, (v-u)*.12)
            centres = (face_point(u+inset,low+.012,proud),face_point(v-inset,low+.012,proud),
                       face_point(v-inset,high-.012,proud),face_point(u+inset,high-.012,proud))
            warm = rng.uniform(-9.,9.)
            grey = rng.uniform(-22.,17.)
            moss = 5. if low-min(a.toe,b.toe) < .22 else 0.
            colour = np.clip(np.array([157+warm,145+warm*.5+moss,125-warm*.3])+grey, 87, 194).astype(int)
            face(mesh, centres, colour, inward)
            for i, j, tone in ((0,1,.75),(1,2,.86),(2,3,1.13),(3,0,.95)):
                face(mesh, [corners[i],corners[j],centres[j],centres[i]], (colour*tone).astype(int), inward)


def verge(mesh, ground, a, b):
    """Narrow gravel strip below the stone. The underlying ground is unchanged."""
    for u, v in zip(np.linspace(0,1,6)[:-1],np.linspace(0,1,6)[1:]):
        bounds = []
        for t in (u, v):
            s = a.s*(1-t)+b.s*t
            fade = .43 + .07*math.sin(s*2.3) + .05*math.sin(s*5.7)
            inner = a.at(FRONT)*(1-t)+b.at(FRONT)*t
            out = a.outward*(1-t)+b.outward*t
            bounds.append((inner, inner-fade*out))
        xz = (bounds[0][0],bounds[1][0],bounds[1][1],bounds[0][1])
        pts = [point(p,height(ground,p)+.012) for p in xz]
        face(mesh, pts, (137,127,101), (0,1,0), [tuple(p*.82) for p in xz])


def meshes(ground):
    stone = Mesh('Kesnerka · rough masonry', 'Smichov/FacadeLime', .12)
    coping = Mesh('Kesnerka · granite coping', 'Smichov/Granite', .22)
    drainage = Mesh('Kesnerka · gravel verges', 'Smichov/FacadeLime', .12)
    rng = np.random.default_rng(248)
    for run in RUNS:
        stations = [section(ground,node,run) for node in alignment(run)]
        for n, (a,b) in enumerate(zip(stations, stations[1:])):
            structure(stone, coping, a, b, n == 0, n == len(stations)-2)
            rock_face(stone, a, b, rng)
            verge(drainage, ground, a.node, b.node)
    return [batch.export() for batch in (stone,coping,drainage)]


def inventory(ground):
    rows = np.asarray(contacts(),'<f4')
    boxes = [sh.Polygon(box_corners(*row)) for row in rows]
    hull = sh.union_all(boxes)
    asphalt, aprons = paving()
    # These rows include solid buildings, fixtures and tree trunks already
    # in the district. Compare the exact shapes only near this verge.
    probe = hull.buffer(12)
    own = set(map(tuple, rows))
    installed = [row for row in ground.obstacles if tuple(row) in own]
    if installed and (len(installed) != len(rows) or len(set(map(tuple, installed))) != len(rows)):
        raise ValueError('The retaining wall contacts should each be baked once.')
    nearby = [sh.Polygon(box_corners(*row)) for row in ground.obstacles
              if tuple(row) not in own and sh.dwithin(probe,sh.Point(row[:2]),math.hypot(row[2],row[3]))]
    prior = min((hull.distance(p) for p in nearby), default=12.)
    street = hull.distance(aprons)
    if prior < .40 or street < 1.55:
        raise ValueError('Check the retaining wall clearances against roads and existing contacts.')
    visible = []
    toes = []
    for run in RUNS:
        levels = [section(ground,node,run) for node in alignment(run)]
        for a,b in zip(levels,levels[1:]):
            for t in np.linspace(0,1,21):
                base = a.bottom*(1-t)+b.bottom*t
                crest = a.top*(1-t)+b.top*t
                front = a.node.at(FRONT)*(1-t)+b.node.at(FRONT)*t
                back = a.node.at(BACK)*(1-t)+b.node.at(BACK)*t
                front_y = height(ground,front)
                visible.append(crest+CAP_HEIGHT-front_y)
                toes.append(min(front_y,height(ground,back))-base)
    if min(toes) < .055 or min(visible) < .25:
        raise ValueError('Check the wall footing and visible height against the baked terrain.')
    return dict(obstacles=len(boxes), footprint_m2=round(hull.area,3),
                asphalt_gap_m=round(hull.distance(asphalt),3), footway_gap_m=round(street,3),
                previous_contact_gap_m=round(prior,3), wall_exposure_m=[round(min(visible),3),round(max(visible),3)],
                minimum_toe_embedment_m=round(min(toes),3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ground', type=Path, required=True, help='Actual PG01 from the street bake')
    parser.add_argument('--out', type=Path, required=True, help='Scratch PD01 path for comparison')
    args = parser.parse_args()
    ground = Ground(args.ground)
    print(json.dumps(inventory(ground), indent=2))
    write_pack(args.out, meshes(ground))


if __name__ == '__main__':
    main()
