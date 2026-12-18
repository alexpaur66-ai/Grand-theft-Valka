#!/usr/bin/env python3
"""Tasks 59-61: a residential edge south of the Pod Děvínem junction.

© OpenStreetMap contributors via Protomaps and the OSM API, ODbL 1.0. See README.md.

Dresses the two bare survey windows of Na Konvářce after the junction
(task 35: east 29-94 m and west 94-150 m) with eight separate pieces, each
placed against an existing house, garden or access rather than as one run:

* E1, E2  letterboxes at the two slab walks that #111 links to the pavement;
* E3      a front fence with a gate, letterbox and bin store before the house
          set back on the downhill side, ending short of the garage turn;
* W1      a stair with gabion cheeks and a handrail up the bank to the house
          above, with a letterbox at its foot (89-92 m, just before the window);
* W2      a timber summerhouse on a stepped stone plinth high on the bank;
* W3      a picket fence with an arched gate along the top of the bank;
* W4, W5  washing-line posts and a log store in the gardens on the bank.

Only hard parts get collision rows (proposed-collisions.json, the Konvarce
`stone` and `garden` convention). Treads, sills, roof overhangs and the
open gate swing are passable and listed in passable.json with the openings.
No planting is added. Nothing is baked into Ground.bytes here.

    python3 -I unity/Tools/Smichov/SouthGardens/build.py           # write the pack and JSON
    python3 -I unity/Tools/Smichov/SouthGardens/build.py --check   # rebuild and compare
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
import math
from pathlib import Path
import random
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402

from SouthGardens import context as C  # noqa: E402
from SouthGardens.context import Site  # noqa: E402
from geometry import RES, write_pack  # noqa: E402
from Konvarce.layer import read_pack, rectangles  # noqa: E402
from buildings import GARDEN_FRONTAGES, tint  # noqa: E402
from SouthGardens.shapes import Frame, Mesh  # noqa: E402

PACK = RES / 'SouthGardens.bytes'
PROPOSED = HERE / 'proposed-collisions.json'
PASSABLE = HERE / 'passable.json'
REPORT = HERE / 'report.json'
CAMERA_TOPS = HERE / 'camera-tops.csv'
WALK_STEPS = RES / 'WalkSteps.csv'
BUDGET = 30000

# Paints and finishes. All are estimates; no photograph was used.
RENDER = ('d6cdb8', 'cdc3ad', 'dcd3c1')
CLINKER = ('8e5540', '9a6048', '7f4c3a')
STEEL = '3c4743'
GALVANISED = 'a9ada6'
TIMBER = ('7b5a3f', '6d5039', '86654a')
PICKET = ('e6e1d4', 'ddd8ca')
GABION = ('9b968c', 'a8a297', '8f8b83', 'a29b8d')
CONCRETE = 'b9b4aa'
PLINTH_STONE = ('a39a88', '988f7e', 'ab a291'.replace(' ', ''))
TILE = 'a4553f'
SOFFIT = '7a5f45'
BINS = ('3e5b45', '55595a')
LETTERBOX = ('3f5a4b', '8b3b2f', '4a4e55')


class Piece:
    """One placed element: its mesh, hard rows, passable extents and openings."""

    def __init__(self, key, side, label, evidence):
        self.key, self.side, self.label, self.evidence = key, side, label, evidence
        self.mesh = Mesh()
        self.rows = {'stone': [], 'garden': []}
        self.soft = []        # (kind, polygon)
        self.steps = []           # foot supports in order up the flight
        self.openings = []    # dict(label, width_m, xz)
        self.targets = []     # (label, xz) points that must stay reachable on foot

    def hard(self, group, frame, u0, u1, v0, v1, along_v=False):
        if along_v:
            # Length along v: turn the frame so u follows v.
            turned = Frame(frame.xz(0, 0), frame.w, -frame.a)
            self.rows[group].append(turned.row(v0, v1, -u1, -u0))
        else:
            self.rows[group].append(frame.row(u0, u1, v0, v1))

    def passable(self, kind, frame, u0, u1, v0, v1):
        self.soft.append((kind, sh.Polygon(frame.corners(u0, u1, v0, v1))))


def ground(site, pts):
    return site.ground(np.asarray(pts, float).reshape(-1, 2))


def lows(site, f, u0, u1, v0, v1, sink=.08):
    return ground(site, f.corners(u0, u1, v0, v1)) - sink


def letterbox(piece, f, u, v, y, colour, depth=.11, width=.34, height=.3):
    """A wall-mounted letterbox on the street face (towards -v) at height y."""
    m = piece.mesh
    m.block(f, u-width/2, u+width/2, v-depth, v, y, y+height, colour, shade=.9)
    m.block(f, u-width/2-.02, u+width/2+.02, v-depth-.03, v, y+height, y+height+.035, tint(colour, .8))
    # Slot flap and a small blank name card: no names or numbers.
    m.block(f, u-.11, u+.11, v-depth-.012, v-depth, y+height-.09, y+height-.06, tint(colour, .6))
    m.block(f, u-.07, u+.07, v-depth-.01, v-depth, y+.07, y+.13, 'efeee8')


# --------------------------------------------------------------------------
# East: letterboxes at the #111 slab walks (E1, E2)


def walk_letterbox(site, key, link, offset, along, style):
    """Post or pier beside a #111 link, outside the slab walk and the pavement."""
    (x0, z0), (x1, z1) = link
    t = np.array([x1-x0, z1-z0])
    t /= np.linalg.norm(t)
    q = np.array([-t[1], t[0]])
    centre = np.array([x1, z1]) + t*along + q*offset
    # Face the pavement: -v points back along the link towards the street.
    f = Frame(centre, q, t)
    piece = Piece(key, 'east', 'Letterbox beside the slab walk',
                  'Walk and link from #111 (surfaces.south_hill_links, Terminal/hillplots.PATHS). '
                  'Letterbox, post and colours are estimates.')
    g = ground(site, f.corners(-.2, .2, -.2, .2))
    base = float(g.min()) - .08
    top = float(g.max())
    m = piece.mesh
    if style == 'post':
        m.block(f, -.03, .03, -.03, .03, base, top+1.02, STEEL)
        letterbox(piece, f, 0, -.03, top+.95, LETTERBOX[0], depth=.14)
        piece.hard('garden', f, -.19, .19, -.2, .03)
    else:
        colour = RENDER[1]
        m.block(f, -.16, .16, -.13, .16, base, top+1.12, colour)
        m.block(f, -.19, .19, -.16, .19, top+1.12, top+1.17, 'e3ddd0')
        m.pyramid(f, -.19, .19, -.16, .19, top+1.17, top+1.27, 'bdb5a6')
        letterbox(piece, f, 0, -.13, top+.7, LETTERBOX[1], depth=.06, width=.3, height=.26)
        piece.hard('stone', f, -.19, .19, -.24, .19)
    piece.targets.append(('slab walk ' + key, tuple(np.array([x1, z1]) + t*.4)))
    return piece


# --------------------------------------------------------------------------
# East: the front fence before the house on the downhill side (E3)


LEAF_FALL = .15   # most the grass may fall under the open gate leaf (E3)
GOING_MAX = .55   # longest going of a garden stair tread (as BankPath)


def front_fence(site, s0, s1, setback, gate_at):
    """Rendered plinth, painted steel bars and clinker piers; gate and bin store."""
    a = site.point(s0, -(edge(site, s0, -1)+setback))
    b = site.point(s1, -(edge(site, s1, -1)+setback))
    along = b - a
    length = float(np.linalg.norm(along))
    _, _, n = site.frame((s0+s1)/2)
    away = np.array([-along[1], along[0]])
    if away @ (-n) < 0:
        away = -away
    f = Frame(a, along, away)
    piece = Piece('E3', 'east', 'Front fence, gate, letterbox and bin store',
                  'House footprint 35184422304125 (OSM way 50215293, building=house) set back '
                  'about 15 m below the pavement. OSM maps no fence, wall or gate here: the line, '
                  'heights, materials and gate position are estimates.')
    m = piece.mesh
    rng = random.Random(5901)
    render, clinker = RENDER[0], CLINKER[0]
    pier = .19
    gate_u = float(np.linalg.norm(site.point(gate_at, -(edge(site, gate_at, -1)+setback)) - a))
    clear = 1.1
    g1, g2 = round(gate_u - clear/2 - pier, 4), round(gate_u + clear/2 + pier, 4)
    store0, store1 = g2 + pier + .05, g2 + pier + 1.5
    piers = [0., g1, g2]
    # Bays of at most 2.6 m between piers; the bin store takes one bay.
    def split(u0, u1):
        count = max(1, math.ceil((u1-u0)/2.6))
        return [u0 + (u1-u0)*k/count for k in range(1, count)]
    piers += split(0, g1)
    after = round(store1 + .05 + pier, 4)
    piers += [after] + split(after, length) + [length]
    piers = sorted(set(round(p, 4) for p in piers))
    plinth_v = (0., .24)
    tops = {}

    def plinth(u0, u1):
        g = ground(site, f.corners(u0, u1, *plinth_v))
        low = g - .08
        top = round(float(g.max()) + .38, 3)
        m.block(f, u0, u1, *plinth_v, low, top, render)
        m.block(f, u0-.01, u1+.01, plinth_v[0]-.03, plinth_v[1]+.03, top, top+.05, 'e4dfd3')
        piece.hard('stone', f, u0, u1, plinth_v[0]-.03, plinth_v[1]+.03)
        return top + .05

    def bars(u0, u1, base, height):
        """Flat painted bars at 11 cm with two rails, centred on the plinth."""
        count = max(2, round((u1-u0)/.11))
        for k in range(count):
            u = u0 + (u1-u0)*(k+.5)/count
            m.block(f, u-.01, u+.01, .1, .14, base-.01, base+height, STEEL, shade=.95)
            m.pyramid(f, u-.01, u+.01, .1, .14, base+height, base+height+.05, STEEL)
        for y in (base+.1, base+height-.12):
            m.block(f, u0, u1, .095, .145, y, y+.035, STEEL, shade=.95)

    for u in piers:
        if u in (g1, g2):
            continue
        g = ground(site, f.corners(u-pier, u+pier, -.04, .32))
        tops[u] = float(g.max())
    # Piers first so the bays can meet them.
    for u in piers:
        g = ground(site, f.corners(u-pier, u+pier, -.04, .32))
        colour = tint(CLINKER[rng.randrange(3)], rng.uniform(.95, 1.03))
        high = float(g.max()) + (1.48 if u in (g1, g2) else 1.36)
        m.block(f, u-pier, u+pier, -.04, .32, g-.08, high, colour)
        m.block(f, u-pier-.03, u+pier+.03, -.07, .35, high, high+.05, 'cfc9bd')
        m.pyramid(f, u-pier-.03, u+pier+.03, -.07, .35, high+.05, high+.16, 'b8b1a3')
        piece.hard('stone', f, u-pier-.03, u+pier+.03, -.07, .35)
    # Bays.
    for u0, u1 in zip(piers, piers[1:]):
        if (u0, u1) == (g1, g2):
            continue
        if u0 >= store0-pier-.06 and u1 <= after+.01:
            continue
        a0, a1 = u0+pier, u1-pier
        if a1-a0 < .2:
            continue
        top = plinth(a0, a1)
        bars(a0, a1, top, .82)
    # Gate: concrete sill, letterbox and bell on the downhill pier, leaf open inwards.
    g = ground(site, f.corners(g1+pier, g2-pier, -.04, .32))
    # Fit a plane to the four samples so the low sill follows the slope.
    twist = (g[0]-g[1]+g[2]-g[3]) / 4
    top = g + .025 + twist*np.array([-1, 1, -1, 1])
    m.block(f, g1+pier, g2-pier, -.04, .32, g-.06, top, CONCRETE)
    piece.passable('sill', f, g1+pier, g2-pier, -.04, .32)
    gp = float(ground(site, [f.xz(g2, -.04)])[0])
    letterbox(piece, f, g2, -.04, gp+1.0, LETTERBOX[2])
    piece.hard('garden', f, g2-.2, g2+.2, -.19, -.04)
    m.block(f, g2-.05, g2+.05, -.06, -.04, gp+1.42, gp+1.58, 'c8c4bb')
    m.block(f, g2-.02, g2+.02, -.075, -.06, gp+1.5, gp+1.54, '2d2d2d')
    # The leaf stands open inwards at 72 degrees. Where the ground falls away
    # behind the gate (the lidar bank) by more than LEAF_FALL under that leaf,
    # it is folded right back against the inside of the fence on the other
    # pier instead, where the grass runs along the fence line.
    hinge = Frame(f.xz(g2-pier-.03, .3), -f.a, f.w).rotated((0, 0), 72)
    under = ground(site, [hinge.xz(u, 0) for u in np.linspace(0, 1.04, 9)])
    if float(under.max() - under.min()) > LEAF_FALL:
        hinge = Frame(f.xz(g1+pier, .39), -f.a, -f.w)
        under = ground(site, [hinge.xz(u, 0) for u in np.linspace(0, 1.04, 9)])
    gl = float(under.max())
    for k in range(9):
        u = .04 + (1.0-.08)*k/8
        m.block(hinge, u-.01, u+.01, -.015, .015, gl+.06, gl+1.12, STEEL, shade=.95)
    for y in (gl+.12, gl+1.04):
        m.block(hinge, 0, 1.04, -.02, .02, y, y+.04, STEEL, shade=.95)
    piece.hard('garden', hinge, 0, 1.04, -.021, .021)
    swing = sh.Polygon([f.xz(g1+pier, .32), f.xz(g2-pier, .32), f.xz(g2-pier, 1.45), f.xz(g1+pier, 1.45)])
    piece.soft.append(('gate swing', swing))
    piece.openings.append(dict(label='front gate', width_m=round(clear, 2),
                               xz=[round(float(c), 3) for c in f.xz(gate_u, .12)]))
    piece.targets.append(('garden behind the front gate', tuple(f.xz(gate_u, 2.4))))
    # Bin store: slatted timber box with a sloping lid, two bins inside.
    u0, u1, v0, v1 = store0, store1, 0., .86
    g = ground(site, f.corners(u0, u1, v0, v1))
    base = float(g.max())
    wood = TIMBER[0]
    for pu, pv in ((u0, v0), (u1-.07, v0), (u0, v1-.07), (u1-.07, v1-.07)):
        hi = base + (1.3 if pv == v0 else 1.2)
        m.block(f, pu, pu+.07, pv, pv+.07, float(ground(site, [f.xz(pu+.035, pv+.035)])[0])-.08, hi, wood)
    for k in range(13):
        y = base + .08 + k*.088
        if y+.065 > base+1.2:
            break
        shade = tint(TIMBER[k % 3], rng.uniform(.92, 1.05))
        m.block(f, u0+.07, u1-.07, v0, v0+.022, y, y+.065, shade, shade=.92)
        m.block(f, u0+.07, u1-.07, v1-.022, v1, y, y+.065, shade, shade=.92)
        m.block(f, u0, u0+.022, v0+.07, v1-.07, y, y+.065, shade, shade=.92)
        m.block(f, u1-.022, u1, v0+.07, v1-.07, y, y+.065, shade, shade=.92)
    m.block(f, u0-.04, u1+.04, v0-.06, v1+.04, [base+1.3, base+1.3, base+1.2, base+1.2],
            [base+1.335, base+1.335, base+1.235, base+1.235], tint(wood, .85))
    # Level pad under both bins, sunk into the falling bank.
    m.block(f, u0+.075, u1-.075, .05, .81, lows(site, f, u0+.075, u1-.075, .05, .81),
            base+.02, CONCRETE)
    for k, colour in enumerate(BINS):
        b0 = u0 + .1 + k*.66
        m.block(f, b0, b0+.58, .14, .78, base+.015, base+1.0, colour, shade=.85)
        m.block(f, b0-.02, b0+.6, .12, .8, base+1.0, base+1.05, tint(colour, .8))
    piece.hard('garden', f, u0-.04, u1+.04, v0-.06, v1+.04)
    # Return along the side boundary at the far end.
    end = piers[-1]
    rv0, rv1 = .35, 1.9
    g = ground(site, f.corners(end-.12, end+.12, rv0, rv1))
    top = round(float(g.max()) + .32, 3)
    m.block(f, end-.12, end+.12, rv0, rv1, g-.08, top, render)
    m.block(f, end-.13, end+.13, rv0, rv1, top, top+.05, 'e4dfd3')
    piece.hard('stone', f, end-.13, end+.13, rv0, rv1, along_v=True)
    for k in range(13):
        v = rv0 + (rv1-rv0)*(k+.5)/13
        m.block(f, end-.02, end+.02, v-.01, v+.01, top+.04, top+.84, STEEL, shade=.95)
    for y in (top+.14, top+.72):
        m.block(f, end-.025, end+.025, rv0, rv1, y, y+.035, STEEL, shade=.95)
    gr = ground(site, f.corners(end-.15, end+.15, rv1, rv1+.3))
    m.block(f, end-.15, end+.15, rv1, rv1+.3, gr-.08, float(gr.max())+1.2, CLINKER[1])
    m.block(f, end-.17, end+.17, rv1-.02, rv1+.32, float(gr.max())+1.2, float(gr.max())+1.25, 'cfc9bd')
    piece.hard('stone', f, end-.17, end+.17, rv1-.02, rv1+.32)
    piece.frame, piece.length = f, length
    return piece


# --------------------------------------------------------------------------
# West: stair up the bank (W1)


def bank_stair(site, station, turn, run, cheek=.4, mail_side=-1, back=0.):
    """Concrete flight between stepped gabion cheeks, handrail on the downhill cheek."""
    foot = site.point(station, edge(site, station, 1) + .4 + back)
    _, t, n = site.frame(station)
    base = Frame(foot, t, n).rotated((0, 0), turn)
    f = base
    piece = Piece('W1', 'west', 'Stair, gabion cheeks, handrail and letterbox up the bank',
                  'House footprint 35184422304181 (OSM way 50215349, building=house) about 18 m '
                  'up the bank. OSM maps no path or steps from the street: the stair position, '
                  'materials and handrail are estimates.')
    m = piece.mesh
    rng = random.Random(5902)
    width = .5
    # Carry the last two risers through the landing to follow the bank.
    end = run + .9
    y0 = float(ground(site, [f.xz(0, 0)])[0]) + .03
    y1 = float(ground(site, [f.xz(u, end) for u in (-width, width)]).max()) + .01
    # Risers near 0.165 m, but enough treads that no going in the run exceeds
    # GOING_MAX: on the lidar street grade the pavement is higher and the
    # bank lower, so the risers shrink rather than the goings grow.
    steps = max(3, round((y1-y0)/.165), math.ceil(run/GOING_MAX - 1e-9) + 2)
    rise = (y1-y0)/steps
    edges = np.r_[np.linspace(0, run, steps-1), run+.45, end]

    climb = Frame(f.o, f.w, -f.a)
    for k, (v0, v1) in enumerate(zip(edges, edges[1:])):
        corners = f.corners(-width, width, v0, v1)
        g = ground(site, corners)
        top = y0 + rise*(k+1)
        # Flush nosing. Foot supports meet exactly at the risers.
        m.block(f, -width, width, v0, v1, g-.1, top, CONCRETE, shade=.7, top=tint(CONCRETE, 1.1))
        m.block(f, -width, width, v0-.005, v0, top-.03, top, 'a19c93', shade=.9)
        piece.steps.append([*climb.row(v0, v1, -width, width), float(top)])
    piece.passable('stair', f, -width, width, -.02, run)
    piece.passable('landing', f, -width, width, run, end)
    # Gabion cheeks in 1 m baskets, stepped in 0.25 m courses above the bank.
    count = math.ceil(run/1.0)
    cheek_tops = {}
    for sign in (-1, 1):
        u0, u1 = sorted((sign*width, sign*(width+cheek)))
        for k in range(count):
            v0, v1 = k*run/count, (k+1)*run/count
            g = ground(site, f.corners(u0, u1, v0, v1))
            top = y0 + .25*math.ceil((float(g.max()) + .18 - y0)/.25)
            cheek_tops[sign, k] = top
            colour = tint(GABION[rng.randrange(4)], rng.uniform(.93, 1.04))
            m.block(f, u0, u1, v0, v1, g-.1, top, colour, shade=.8)
            # Wire edge: a darker band along the top of each basket.
            m.block(f, u0-.005, u1+.005, v0, v1, top-.03, top+.005, tint(colour, .62))
        piece.hard('stone', f, u0-.01, u1+.01, 0, run, along_v=True)
    # Handrail posts on the cheek opposite the letterbox.
    hand = -mail_side
    hu = hand*(width + cheek/2)
    posts = [.35, run/2, run-.25]
    tops = []
    for v in posts:
        k = min(count-1, int(v // (run/count)))
        top = y0 + rise*(.5 + v*(steps-2)/run) + .92
        m.block(f, hu-.025, hu+.025, v-.025, v+.025, cheek_tops[hand, k]-.05, top, GALVANISED)
        tops.append(top)
    # Sloping rail: heights linear in v keep the top face planar.
    k0, k1 = posts[0]-.2, posts[-1]+.15
    slope = (tops[-1]-tops[0])/(posts[-1]-posts[0])
    r0, r1 = tops[0] + slope*(k0-posts[0]), tops[0] + slope*(k1-posts[0])
    m.block(f, hu-.03, hu+.03, k0, k1, [r0-.045, r0-.045, r1-.045, r1-.045], [r0, r0, r1, r1], GALVANISED)
    # Letterbox on a post beside the foot, facing the road.
    lu, lv = mail_side*(width+cheek+.45), .25
    g = ground(site, f.corners(lu-.2, lu+.2, lv-.2, lv+.06))
    m.block(f, lu-.03, lu+.03, lv-.03, lv+.03, g-.08, float(g.max())+1.05, STEEL)
    letterbox(piece, f, lu, lv-.03, float(g.max())+.98, LETTERBOX[0], depth=.15)
    piece.hard('garden', f, lu-.19, lu+.19, lv-.22, lv+.04)
    piece.openings.append(dict(label='stair', width_m=round(2*width, 2),
                               xz=[round(float(c), 3) for c in f.xz(0, 0)]))
    piece.targets.append(('top of the bank stair', tuple(f.xz(0, run+1.4))))
    piece.frame, piece.run, piece.rise = f, run, rise
    return piece


# --------------------------------------------------------------------------
# West: summerhouse high on the bank (W2)


def summerhouse(site, station, offset, width=2.4, depth=2.0):
    p = site.point(station, offset)
    _, t, n = site.frame(station)
    f = Frame(p, t, n)
    piece = Piece('W2', 'west', 'Timber summerhouse on a stepped stone plinth',
                  'Garden of house footprint 35184422304178 (OSM way 50215346, building=house). '
                  'OSM maps no outbuilding here: the summerhouse, its size and finish are estimates.')
    m = piece.mesh
    rng = random.Random(5903)
    u0, u1 = -width/2, width/2
    g = ground(site, f.corners(u0, u1, 0, depth))
    floor = float(g.max()) + .07
    # Stone plinth in two visible courses where the bank falls away.
    m.block(f, u0, u1, 0, depth, g-.1, floor, tint(PLINTH_STONE[0], 1), shade=.75)
    course = float(g.min()) + (floor-float(g.min()))/2
    m.block(f, u0-.005, u1+.005, -.005, .01, course-.02, course+.01, tint(PLINTH_STONE[1], .8))
    eave, ridge = floor + 2.05, floor + 2.8
    boards = TIMBER[2]
    m.block(f, u0+.04, u1-.04, .04, depth-.04, floor-.02, eave, boards, shade=.85)
    # Face the door uphill. The sill meets the high corner of the bank.
    door = Frame(f.xz(-.52, depth), f.a, -f.w)
    m.block(door, -.4, .4, .015, .04, floor+.02, floor+1.95, tint(TIMBER[1], .9))
    m.block(door, -.35, .35, .005, .015, floor+.08, floor+1.88, '5a7064')
    m.block(door, .22, .26, -.008, .005, floor+.95, floor+1.0, 'b9b39e')
    piece.sill = [door.xz(u, 0) for u in (-.4, 0, .4)]
    for cu in (u0+.04, u1-.12):
        m.block(f, cu, cu+.08, .02, .04, floor, eave, tint(boards, .75))
    for bu in (-.99, -.14, .14, .99):
        m.block(f, bu-.012, bu+.012, .026, .04, floor+.05, eave-.05, tint(boards, .82))
    for wu in (-.9, .25):
        m.block(f, wu, wu+.65, .02, .04, floor+.78, floor+1.67, 'f0ede4')
        for side in (.04, .34):
            m.block(f, wu+side, wu+side+.27, .01, .02, floor+.83, floor+1.62, '8fa3ad')
        m.block(f, wu-.04, wu+.69, -.055, .04, floor+.74, floor+.78, tint(TIMBER[1], .85))
    m.gable(f, u0-.28, u1+.28, -.32, depth+.32, eave, ridge, tint(TILE, rng.uniform(.92, 1.02)), SOFFIT)
    piece.hard('stone', f, u0, u1, 0, depth)
    piece.passable('roof overhang', f, u0-.28, u1+.28, -.32, depth+.32)
    piece.targets.append(('summerhouse door', tuple(door.xz(0, -.60))))
    piece.frame, piece.floor = f, floor
    return piece


# --------------------------------------------------------------------------
# West: picket fence with an arched gate on the bank top (W3)


def picket_fence(site, s0, s1, offset, gate_at, open_degrees=-78):
    a, b = site.point(s0, offset), site.point(s1, offset)
    _, _, n = site.frame((s0+s1)/2)
    along = b - a
    length = float(np.linalg.norm(along))
    f = Frame(a, along, n)
    piece = Piece('W3', 'west', 'Picket fence and arched timber gate along the top of the bank',
                  'Front of house footprint 35184422304178 (OSM way 50215346, building=house) on the '
                  'bank above the road. OSM maps no fence, gate or path here: line, height, colour '
                  'and the gate are estimates.')
    m = piece.mesh
    rng = random.Random(5904)
    gate_u = float((site.point(gate_at, offset) - a) @ f.a)
    clear = 1.1
    gp0, gp1 = round(gate_u - clear/2 - .05, 4), round(gate_u + clear/2 + .05, 4)
    posts = [0.]
    for lo, hi in ((0., gp0), (gp1, length)):
        count = max(1, math.ceil((hi-lo)/2.1))
        posts += [lo + (hi-lo)*k/count for k in range(1, count+1)]
    posts = sorted(set(round(p, 4) for p in posts + [gp1]))
    paint = PICKET[0]

    def gy(u, v=.03):
        return float(ground(site, [f.xz(u, v)])[0])
    for u in posts:
        g = ground(site, f.corners(u-.045, u+.045, -.015, .075))
        tall = 2.25 if u in (gp0, gp1) else 1.15
        size = .05 if u in (gp0, gp1) else .045
        m.block(f, u-size, u+size, .03-size, .03+size, g-.1, float(g.max())+tall, tint(paint, .96))
        m.pyramid(f, u-size-.01, u+size+.01, .02-size, .04+size, float(g.max())+tall,
                  float(g.max())+tall+.07, tint(paint, .9))
        piece.hard('garden', f, u-size-.012, u+size+.012, .018-size, .042+size)
    for u0, u1 in zip(posts, posts[1:]):
        if (u0, u1) == (gp0, gp1):
            continue
        c0, c1 = u0+.045, u1-.045
        h0, h1 = gy(c0), gy(c1)
        for y in (.25, .82):
            m.block(f, c0, c1, .05, .085, [h0+y, h1+y, h1+y, h0+y], [h0+y+.07, h1+y+.07, h1+y+.07, h0+y+.07],
                    tint(paint, .9), shade=.95)
        count = max(2, round((c1-c0)/.13))
        for k in range(count):
            u = c0 + (c1-c0)*(k+.5)/count
            g = gy(u)
            top = g + .98 + .04*math.sin(u*2.3)
            colour = tint(PICKET[k % 2], rng.uniform(.94, 1.03))
            m.block(f, u-.036, u+.036, .03, .05, g-.05, top, colour, shade=.9)
            m.pyramid(f, u-.036, u+.036, .03, .05, top, top+.07, colour)
        piece.hard('garden', f, c0, c1, .025, .09)
    # Arch: six straight members over the gate posts.
    g = max(gy(gp0), gy(gp1))
    spring = g + 2.25
    pts = [(gate_u + (clear/2+.05)*math.cos(math.pi*k/6), spring + .38*math.sin(math.pi*k/6))
           for k in range(7)]
    for (ua, ya), (ub, yb) in zip(pts, pts[1:]):
        d = np.array([ub-ua, yb-ya])
        mid = (np.array([ua, ya]) + np.array([ub, yb]))/2
        seg = Frame(f.xz(min(ua, ub), 0), f.a, f.w)
        lo_u, hi_u = min(ua, ub), max(ua, ub)
        y_lo = [ya, yb] if ua < ub else [yb, ya]
        m.block(f, lo_u-.02, hi_u+.02, -.015, .075, [y_lo[0]-.05, y_lo[1]-.05, y_lo[1]-.05, y_lo[0]-.05],
                [y_lo[0]+.03, y_lo[1]+.03, y_lo[1]+.03, y_lo[0]+.03], tint(paint, .93))
        del d, mid, seg
    # Open downhill to keep the leaf clear of the rising bank.
    hinge = Frame(f.xz(gp1-.05, -.015), -f.a, f.w).rotated((0, 0), open_degrees)
    gl = gy(gp1, -.015)
    for k in range(8):
        u = .05 + (1.04-.1)*k/7
        m.block(hinge, u-.034, u+.034, -.01, .01, gl+.05, gl+1.0, PICKET[1], shade=.9)
        m.pyramid(hinge, u-.034, u+.034, -.01, .01, gl+1.0, gl+1.06, PICKET[1])
    for y in (gl+.2, gl+.82):
        m.block(hinge, 0, 1.04, .01, .04, y, y+.07, tint(paint, .9), shade=.95)
    piece.hard('garden', hinge, 0, 1.04, -.02, .05)
    sill = sh.Polygon([f.xz(gp0+.05, -1.15), f.xz(gp1-.05, -1.15), f.xz(gp1-.05, .1), f.xz(gp0+.05, .1)])
    piece.soft.append(('gate swing', sill))
    piece.openings.append(dict(label='arched gate', width_m=round(clear, 2),
                               xz=[round(float(c), 3) for c in f.xz(gate_u, .03)]))
    piece.targets.append(('garden behind the arched gate', tuple(f.xz(gate_u, 2.0))))
    piece.frame, piece.length = f, length
    return piece


# --------------------------------------------------------------------------
# West: washing line in the garden above the stair (W4)


def washing_line(site, station, offset, span=3.2):
    """Two painted T-posts with four lines between them, parallel to the road."""
    p = site.point(station, offset)
    _, t, n = site.frame(station)
    f = Frame(p, t, n)
    piece = Piece('W4', 'west', 'Washing-line posts in the garden above the stair',
                  'Garden of house footprint 35184422304181 (OSM way 50215349). Not mapped: '
                  'an illustrative domestic detail at an estimated position.')
    m = piece.mesh
    colour = '5d6f66'
    tops = []
    for u in (-span/2, span/2):
        g = ground(site, f.corners(u-.04, u+.04, -.04, .04))
        top = float(g.max()) + 2.10
        m.block(f, u-.035, u+.035, -.035, .035, g-.12, top, colour)
        m.block(f, u-.03, u+.03, -.42, .42, top-.06, top, colour, shade=.9)
        piece.hard('garden', f, u-.036, u+.036, -.036, .036)
        tops.append(top)
    for v in (-.36, -.12, .12, .36):
        y0, y1 = tops[0]-.035, tops[1]-.035
        m.block(f, -span/2+.03, span/2-.03, v-.004, v+.004, [y0-.008, y1-.008, y1-.008, y0-.008],
                [y0, y1, y1, y0], 'd9d6cc', shade=1)
    piece.passable('washing lines and crossbars overhead', f, -span/2-.05, span/2+.05, -.43, .43)
    piece.targets.append(('beside the washing line', tuple(f.xz(0, -1.2))))
    piece.frame = f
    return piece


# --------------------------------------------------------------------------
# West: log store under a lean-to roof (W5)


def log_store(site, station, offset, length=2.2, depth=.8):
    p = site.point(station, offset)
    _, t, n = site.frame(station)
    f = Frame(p, t, n)
    piece = Piece('W5', 'west', 'Log store under a lean-to roof on the bank',
                  'Garden south of house footprint 35184422304178 (OSM way 50215346). Not mapped: '
                  'an illustrative domestic detail at an estimated position.')
    m = piece.mesh
    rng = random.Random(5905)
    u0, u1 = -length/2, length/2
    g = ground(site, f.corners(u0, u1, 0, depth))
    base = float(g.max())
    # Keep the existing eaves and pitch. Cut every joint on the same roof
    # plane, measured down from the top of the felt. Exposed soffits need
    # underside faces, which the ground-contact block primitive omits.
    def plane(v0, v1, drop):
        v = np.array([v0, v0, v1, v1])
        return base + 1.82 - .34*(v+.22)/(depth+.34) - drop

    def timber(a, b, v0, v1, drop, thick, colour):
        bottom = plane(v0, v1, drop+thick)
        m.block(f, a, b, v0, v1, bottom, plane(v0, v1, drop), colour)
        corners = f.corners(a, b, v0, v1)
        m.face([(x, y, z) for (x, z), y in zip(corners, bottom)], tint(colour, .78), (0, -1, 0))

    deck = base+.10
    m.block(f, u0, u1, 0, depth, g-.10, deck, tint(TIMBER[1], .8))
    m.block(f, u0+.01, u1-.01, -.025, 0, deck-.075, deck, TIMBER[2])
    for v0, v1 in ((0, .11), (depth-.11, depth)):
        for a in (u0, u1-.11):
            m.block(f, a, a+.11, v0, v1, deck, plane(v0, v1, .26), TIMBER[2])
        timber(u0-.03, u1+.03, v0-.005, v1+.005, .15, .11, TIMBER[0])
    # End boards, rear sheathing and four pitched rafters.
    for a in (u0+.015, u1-.045):
        for i in range(5):
            v0 = .11 + i*(depth-.22)/5
            v1 = v0 + (depth-.22)/5
            m.block(f, a, a+.03, v0, v1, deck, plane(v0, v1, .15), TIMBER[i % 3])
    m.block(f, u0+.11, u1-.11, depth-.045, depth, deck,
            plane(depth-.045, depth, .26), tint(TIMBER[1], .75))
    for u in np.linspace(u0+.055, u1-.055, 4):
        timber(u-.045, u+.045, -.19, depth+.09, .055, .095, TIMBER[2])
    timber(u0-.12, u1+.12, -.22, depth+.12, 0, .055, '3f4543')
    timber(u0-.105, u1+.105, -.211, -.19, .055, .085, TIMBER[0])

    # Split firewood. Flat bearing surfaces, irregular bark, fresh end grain
    # and individual cut lengths. The rear ends run into the back boards.
    outward = f.at(0, -1, 0) - f.at(0, 0, 0)
    y = deck
    courses = ((9, .21), (10, .18), (9, .20), (10, .17), (9, .19), (9, .18))
    for row, (count, height) in enumerate(courses):
        widths = np.array([rng.uniform(.76, 1.24) for _ in range(count)])
        widths *= (length-.236)/widths.sum()
        x = u0+.118
        for k, width in enumerate(widths):
            h = height if row < len(courses)-1 else height*rng.uniform(.68, 1.14)
            v = rng.uniform(-.055, .082)
            # Vary the width of the flats left by splitting each billet.
            a, b, c, d = (rng.uniform(.16, .37) for _ in range(4))
            cuts = ((a,0), (1-a,0), (1,b), (1,1-b),
                    (1-c,1), (c,1), (0,1-d), (0,d))
            ring = [f.at(x+width*i, v, y+h*j) for i, j in cuts]
            rear = [q-outward*(depth-.035-v) for q in ring]
            centre = f.at(x+width*rng.uniform(.39, .61), v, y+h*rng.uniform(.36, .64))
            inner = [centre+(q-centre)*rng.uniform(.83, .91) for q in ring]
            bark = tint(TIMBER[k % 3], rng.uniform(.72, .98))
            wood = tint(rng.choice(('eab878', 'edce9b', 'd79a5e')), rng.uniform(.85, 1.04))
            split = rng.randrange(16)   # a drying crack on about half the ends
            for j in range(8):
                i = j-1
                normal = (ring[i]+ring[j])/2-centre
                m.face((ring[i], rear[i], rear[j], ring[j]), bark, normal)
                m.face((ring[i], ring[j], inner[j], inner[i]), bark, outward)
                edge = inner[i]
                if j == split:
                    edge = inner[i]*.87 + inner[j]*.13
                    m.face((centre, inner[i], edge), tint(bark, .56), outward)
                m.face((centre, edge, inner[j]), wood, outward,
                       corners=[tint(wood, .8), wood, tint(wood, .96)])
            x += width
        y += height
    piece.hard('garden', f, u0-.12, u1+.12, -.22, depth+.12)
    piece.frame = f
    return piece


# --------------------------------------------------------------------------
# Placement (stations from the junction, offsets as in context.py)


def edge(site, station, side):
    """Distance from the centre line to the outer edge of the installed paving."""
    o = 3.0
    while sh.contains_xy(site.paving, *site.point(station, side*o)):
        o += .01
    return round(o, 2)


LINKS = (((-6.95, -2011.80), (-6.25, -2011.53)),   # #111 villa walk at about 49 m
         ((-2.93, -2020.60), (-1.96, -2020.17)))   # #111 villa walk at about 59 m

PLACEMENT = dict(
    E1=dict(link=0, offset=-1.1, along=.3, style='post'),
    E2=dict(link=1, offset=-1.3, along=.3, style='pier'),
    E3=dict(s0=72.8, s1=84.0, setback=.55, gate_at=77.2),
    W1=dict(station=90.6, turn=0, run=5.0, cheek=.3, mail_side=-1, back=.4),
    W2=dict(station=136.0, offset=13.5),
    W3=dict(s0=113.0, s1=123.0, offset=14.5, gate_at=115.5),
    W4=dict(station=96.5, offset=12.5),
    W5=dict(station=144.0, offset=14.5),
)


# Estimated approach axes normal to the door walls. Use the same opening
# and sill as the house mesh, with the landing 25 mm below the sill.
DOORS = {}
for key, house, normal in (('W1', '35184422304181', (.8773317, .4798845)),
                           ('W3', '35184422304178', (.87097535, .49132671))):
    entry = GARDEN_FRONTAGES[house]
    DOORS[key] = (entry.opening, normal, entry.sill-.025)


def flight(site, piece, frame, edges, heights, width=.90, label='garden steps'):
    """Paving follows local u uphill. Each stone cap has one walking support."""
    r = width/2
    for i, (a, b, y) in enumerate(zip(edges[:-1], edges[1:], heights, strict=True)):
        low = lows(site, frame, a, b, -r, r)
        stone = ('c1b6a4', 'bcb4a7', 'c5bcaf')[i % 3]
        piece.mesh.block(frame, a, b, -r, r, low, y-.04, '908778')
        piece.mesh.block(frame, a, b, -r, r, y-.04, y, stone, shade=.86)
        piece.steps.append([*frame.row(a, b, -r, r), float(y)])
    piece.passable(label, frame, edges[0], edges[-1], -r, r)


def front_walk(site, piece):
    wall, outward, height = DOORS[piece.key]
    wall, outward = np.array(wall), np.array(outward)
    door = Frame(wall, -outward, [outward[1], -outward[0]])
    if piece.key == 'W1':
        # Meet the existing 15-tread stair at both ends. The garden path
        # turns right above the last tread and flattens out after 3 m.
        f = Frame(piece.frame.o, piece.frame.w, piece.frame.a)
        main = piece.steps
        piece.steps = []
        # From the pavement up to the stair foot in equal risers of at most
        # 0.17 m (two on the earlier ground: 53.842 and 54.009 m).
        t0, t1 = main[0][5], main[1][5]
        foot = t0 - (t1 - t0)
        pave = float(ground(site, [f.xz(-.8, 0)])[0])
        # On the lidar street grade the pavement has come up to within a few
        # centimetres of the stair foot: one landing stone instead, level with
        # the foot or just clear of the grass under it.
        if foot - pave < .05:
            grass = float(lows(site, f, -.8, 0, -.5, .5, sink=0).max())
            flight(site, piece, f, [-.8, 0], [round(max(foot, grass + .02), 3)], 1., 'pavement steps')
        else:
            n = max(2, math.ceil((foot - pave)/.17 - 1e-9))
            flight(site, piece, f, list(np.linspace(-.4*n, 0, n+1)),
                   [round(pave + (foot-pave)*(k+1)/n, 3) for k in range(n)], 1., 'pavement steps')
        piece.steps.extend(main)
        flight(site, piece, f, [5.9, 6.25], [56.66], 1.)
        start = f.xz(6.25, 0)
    else:
        # Come up the bank on the diagonal between the arch and the open
        # gate leaf. The shallow first step meets the crossfall of the lawn.
        d = np.radians(226.82)
        f = Frame(piece.openings[0]['xz'], [np.sin(d), np.cos(d)], [-np.cos(d), np.sin(d)])
        flight(site, piece, f, np.r_[-2.26, np.linspace(-2.085, 1.415, 11), 1.865, 2.35],
               [56.94, 57.10, 57.26, 57.41, 57.57, 57.72, 57.87,
                58.02, 58.17, 58.32, 58.46, 58.595, 58.735])
        start = f.xz(2.35, 0)

    # Overlap the lower stone at bends to avoid triangular holes at the
    # outside corner. The highest cap at each point is the walking surface.
    d = door.xz(-1.03, 0) - start
    path = Frame(start, d, [-d[1], d[0]])
    run = np.linalg.norm(d)
    if piece.key == 'W1':
        edges = np.r_[-.17, np.linspace(.38, 2.95, 8), np.linspace(2.95, run+.15, 5)[1:]]
        tops = np.r_[56.795, np.linspace(56.965, 57.92, 7), np.linspace(57.92, 58.34, 5)[1:]]
    else:
        edges = np.linspace(-.11, run+.25, 7)
        tops = np.linspace(58.735, 59.555, 7)[1:]
    flight(site, piece, path, edges, tops)
    flight(site, piece, door, [-1.03, -.14], [height], 1.28, 'door landing')
    piece.targets.append((piece.key + ' front door', tuple(door.xz(-.78, 0))))


def pieces(site):
    from BankPath import bank_path

    out = []
    for key in ('E1', 'E2'):
        p = PLACEMENT[key]
        out.append(walk_letterbox(site, key, LINKS[p['link']], p['offset'], p['along'], p['style']))
    out.append(front_fence(site, **PLACEMENT['E3']))
    out.append(bank_stair(site, **PLACEMENT['W1']))
    out.append(summerhouse(site, **PLACEMENT['W2']))
    arch = picket_fence(site, **PLACEMENT['W3'])
    out.append(arch)
    out.append(washing_line(site, **PLACEMENT['W4']))
    out.append(log_store(site, **PLACEMENT['W5']))
    for piece in out:
        if piece.key in DOORS:
            front_walk(site, piece)
    # The output walks uphill from the bank path onto the existing W3 flight.
    out.insert(out.index(arch), bank_path.piece(site, first_w3=arch.steps[0]))
    return out


def exclude_previous(site, boxes):
    """Clear only one exact copy of our own block from the neighbour checks."""
    source = json.loads(PROPOSED.read_text(encoding='utf-8')) if PROPOSED.exists() else boxes
    own = np.asarray(source['stone'] + source['garden'], dtype='<f4')
    rows, shapes = site.walls
    for start in np.flatnonzero((rows == own[0]).all(axis=1)):
        stop = start + len(own)
        if rows[start:stop].tobytes() == own.tobytes():
            keep = np.r_[:start, stop:len(rows)]
            site.walls = rows[keep], shapes[keep]
            site.__dict__.pop('installed', None)
            break


def build(site=None):
    site = site or Site()
    parts = pieces(site)
    meshes = [p.mesh.export(p.key) for p in parts]
    boxes = {'stone': [r for p in parts for r in p.rows['stone']],
             'garden': [r for p in parts for r in p.rows['garden']]}
    exclude_previous(site, boxes)
    # A swung gate leaf narrows the walk even if the gate posts are far apart.
    for p in parts:
        for opening in p.openings:
            rows = p.rows['stone'] + p.rows['garden']
            left = (np.array(rows)[:, :2] - opening['xz']) @ p.frame.a < 0
            shapes = rectangles(rows)
            gap = sh.union_all(shapes[left]).distance(sh.union_all(shapes[~left]))
            opening['clear_m'] = round(float(gap), 3)
            if gap < C.PASSAGE:
                raise ValueError(f'{p.key} leaves only {gap:.3f} m between obstacles')
    return site, parts, boxes, meshes


# --------------------------------------------------------------------------
# Checks


def footprint(piece):
    shapes = list(rectangles(piece.rows['stone'] + piece.rows['garden'])) + [s for _, s in piece.soft]
    return sh.union_all(shapes)


def check(site, parts, meshes):
    """Raise on any violated clearance; return the measured values."""
    from BankPath import bank_path

    report = {}
    cars, walkers, _ = site.movement
    solids_all = []
    for piece, mesh in zip(parts, meshes):
        solid = sh.union_all(rectangles(piece.rows['stone'] + piece.rows['garden']))
        if not solid.is_empty:
            solids_all.append(solid)
        whole = footprint(piece)
        v = mesh['positions'].astype(float)
        r = {}
        shell = whole.buffer(.002)
        if not sh.contains_xy(shell, v[:, 0], v[:, 2]).all():
            raise ValueError(f'{piece.key}: a vertex lies outside its solid rows and passable extents')
        if not (v[:, 2].max() < C.NORTH_Z and v[:, 2].min() > C.SOUTH_Z):
            raise ValueError(f'{piece.key}: outside Z {C.SOUTH_Z}..{C.NORTH_Z}')
        r['paving_m'] = float(whole.distance(site.paving))
        r['buildings_m'] = float(whole.distance(site.buildings))
        r['installed_any_m'] = float(whole.distance(site.installed))
        r['installed_solid_m'] = None if solid.is_empty else float(solid.distance(site.installed))
        r['walkers_m'] = float(whole.distance(walkers))
        r['car_lanes_m'] = float(whole.distance(cars))
        r['links_111_m'] = float(whole.distance(site.links))
        r['slab_walks_m'] = float(whole.distance(site.slab_walks))
        r['approaches_m'] = float(whole.distance(site.approaches)) if not site.approaches.is_empty else None
        r['kept_clear_m'] = float(whole.distance(site.keep_clear))
        r['scrub_m'] = float(whole.distance(site.scrub)) if not site.scrub.is_empty else None
        doors = [DOORS[piece.key]] if piece.key in DOORS else []
        canopy_limit = max(step[5] for step in piece.steps) + bank_path.HEAD if piece.key == 'BP' else None
        r['foreign_vertices'] = site.foreign_inside(whole, doors=doors, canopy_limit=canopy_limit)
        residential, osm_scrub = site.osm
        r['osm_residential'] = bool(residential.contains(whole))
        r['osm_scrub_m'] = float(whole.distance(osm_scrub))
        r['lowest_below_grass_m'] = float(-(v[:, 1] - site.ground(v[:, [0, 2]])).min())
        r['highest_above_grass_m'] = float((v[:, 1] - site.ground(v[:, [0, 2]])).max())
        r['triangles'] = len(mesh['indices'])//3
        r['stations'] = [round(float(x), 1) for x in np.percentile(site.station_offset(v[:, [0, 2]])[:, 0], [0, 100])]
        r['offsets'] = [round(float(x), 2) for x in np.percentile(site.station_offset(v[:, [0, 2]])[:, 1], [0, 100])]
        fails = []
        # Only the pedestrian links can meet paving or house thresholds.
        # Preserve every existing margin around structures and street furniture.
        street = sh.union_all([solid] + [q for k, q in piece.soft if k != 'pavement steps'])
        garden = sh.union_all([solid] + [q for k, q in piece.soft if k not in ('garden steps', 'door landing')])
        if street.distance(site.paving) < C.CLEAR - 1e-6 or whole.intersects(site.paving):
            fails.append('paving')
        if garden.distance(site.buildings) < C.HOUSE_GAP or r['buildings_m'] < .135:
            fails.append('building')
        if garden.distance(site.installed) < C.OBSTACLE_GAP or r['installed_any_m'] < .045:
            fails.append('installed box (any)')
        if r['installed_solid_m'] is not None and r['installed_solid_m'] < C.PASSAGE:
            fails.append('installed box (solid)')
        if r['walkers_m'] < C.WALKER_GAP:
            fails.append('walker line')
        if r['car_lanes_m'] < C.LANE_GAP:
            fails.append('car lane')
        if min(r['links_111_m'], r['slab_walks_m']) < C.APPROACH_GAP:
            fails.append('#111 link or slab walk')
        if r['approaches_m'] is not None and r['approaches_m'] < C.APPROACH_GAP:
            fails.append('inferred approach')
        if r['kept_clear_m'] <= 0:
            fails.append('garage turn or door sight line')
        if r['scrub_m'] is not None and r['scrub_m'] <= 0:
            fails.append('mapped scrub')
        if not r['osm_residential'] or r['osm_scrub_m'] <= 0:
            fails.append('outside OSM residential land use or inside OSM scrub')
        if r['foreign_vertices']:
            fails.append(f'{r["foreign_vertices"]} vertices of other packs')
        if fails:
            raise ValueError(f'{piece.key}: ' + ', '.join(fails) + f' {r}')
        report[piece.key] = {k: (round(x, 3) if isinstance(x, float) else x) for k, x in r.items()}
    between = []
    for i, a in enumerate(solids_all):
        for b in solids_all[i+1:]:
            between.append(float(a.distance(b)))
    report['solid_between_pieces_min_m'] = round(min(between), 3) if between else None
    if between and min(between) < C.PASSAGE:
        raise ValueError('Two pieces leave less than a walking passage')
    return report


# --------------------------------------------------------------------------
# Passability on foot


def walk_grid(site, solids, cell=.1):
    """Cells whose centres keep half a passage from every solid and building."""
    from scipy import ndimage
    x0, z0, x1, z1 = sh.union_all([site.line.buffer(22)]).intersection(C.AREA).bounds
    xs = np.arange(x0, x1, cell) + cell/2
    zs = np.arange(z0, z1, cell) + cell/2
    X, Z = np.meshgrid(xs, zs)
    band = site.line.buffer(22).intersection(C.AREA)
    blocked = sh.union_all([site.installed, site.buildings, *solids])
    inside = sh.contains_xy(band, X, Z)
    hit = sh.contains_xy(blocked, X, Z) | ~inside
    distance = ndimage.distance_transform_edt(~hit) * cell
    free = distance >= C.PASSAGE/2
    labels, _ = ndimage.label(free)
    return xs, zs, free, labels


def reachable(site, solids, targets):
    xs, zs, free, labels = walk_grid(site, solids)
    pav = sh.contains_xy(site.paving, *np.meshgrid(xs, zs))
    seeds = np.unique(labels[pav & free])
    seeds = seeds[seeds > 0]
    region = np.isin(labels, seeds)
    out = {}
    for label, (x, z) in targets:
        i = np.clip(np.searchsorted(zs, z), 0, len(zs)-1)
        j = np.clip(np.searchsorted(xs, x), 0, len(xs)-1)
        win = region[max(0, i-3):i+4, max(0, j-3):j+4]
        out[label] = bool(win.any())
    return out, region


def passability(site, parts):
    """Every target reachable from the paving after the build; no pocket that
    was reachable before is cut off, apart from the new solids themselves."""
    solids = [sh.union_all(rectangles(p.rows['stone'] + p.rows['garden'])) for p in parts]
    targets = [t for p in parts for t in p.targets]
    # Existing accesses: #111 links and garage apron, inferred doors and the garage turn.
    targets += [('#111 garage apron', (-19.48, -2007.57)), ('#111 villa walk north', (-6.25, -2011.53)),
                ('#111 villa walk south', (-1.96, -2020.17)), ('garage 35184422304182 apron', (14.0, -2043.5)),
                ('door sight line 35184422304126', (-15.0, -2025.5))]
    before, region0 = reachable(site, [], targets)
    after, region1 = reachable(site, solids, targets)
    xs, zs, _, _ = walk_grid(site, [])
    X, Z = np.meshgrid(xs, zs)
    near_new = sh.contains_xy(sh.union_all(solids).buffer(C.PASSAGE/2 + .15), X, Z)
    lost = region0 & ~region1 & ~near_new
    result = dict(passage_m=round(C.PASSAGE, 2), cell_m=.1,
                  targets=[dict(label=k, before=before[k], after=after[k]) for k in before],
                  cells_cut_off=int(lost.sum()))
    lost_targets = [k for k in after if before[k] and not after[k]]
    new_targets = [t for p in parts for t, _ in p.targets]
    unreachable = [k for k in new_targets if not after[k]]
    if lost_targets or unreachable:
        raise ValueError(f'Unreachable after the build: {lost_targets + unreachable}')
    if lost.sum():
        raise ValueError(f'{int(lost.sum())} walkable cells cut off by the new solids')
    return result


# --------------------------------------------------------------------------
# Eye-height coverage of the two windows (before and after)


def coverage(site, extra=()):
    """For each whole station and side in the two windows: the tallest geometry
    above the ground in the strip 3.5-16 m from the centre line (off the
    paving), within 0.5 m of the station. `planted` counts any mesh, including
    the cutout planting of Terminal.bytes; `built` counts only opaque, non-plant
    batches (walls, fences, posts, furniture), which is what this layer adds."""
    x0, z0, x1, z1 = C.AREA.buffer(5).bounds
    parts = []
    for name in C.OTHER_PACKS:
        for m in read_pack(RES.parent/f'{name}.bytes'):
            if name == 'Smichov/Street' and m['name'].split()[0] in C.GROUND_BATCHES:
                continue
            v = m['positions'].astype(float)
            sel = (v[:, 0] > x0) & (v[:, 0] < x1) & (v[:, 2] > z0) & (v[:, 2] < z1)
            if sel.any():
                plant = m['mode'] == 'cutout' or any(k in m['name'] for k in ('trunk', 'Bark', 'flowers'))
                parts.append((v[sel], not plant))
    parts += [(m['positions'].astype(float), True) for m in extra]
    v = np.concatenate([p for p, _ in parts])
    built = np.concatenate([np.full(len(p), b) for p, b in parts])
    so = site.station_offset(v[:, [0, 2]])
    keep = (~sh.contains_xy(site.paving, v[:, 0], v[:, 2]) & (np.abs(so[:, 1]) > 3.5)
            & (np.abs(so[:, 1]) < 16) & ~sh.contains_xy(site.buildings, v[:, 0], v[:, 2]))
    v, so, built = v[keep], so[keep], built[keep]
    above = v[:, 1] - site.ground(v[:, [0, 2]])
    out = {}
    for side, (s0, s1) in C.WINDOWS.items():
        sign = C.SIDE[side]
        rows = []
        for s in np.arange(s0, s1+.5, 1.0):
            sel = (np.abs(so[:, 0]-s) <= .5) & (np.sign(so[:, 1]) == sign)
            planted = float(above[sel].max()) if sel.any() else 0.
            hard = float(above[sel & built].max()) if (sel & built).any() else 0.
            rows.append((float(s), round(planted, 2), round(hard, 2)))
        out[side] = dict(stations=len(rows), planted_eye=sum(r[1] >= .9 for r in rows),
                         built_eye=sum(r[2] >= .9 for r in rows), built_any=sum(r[2] >= .3 for r in rows),
                         rows=rows)
    return out


# --------------------------------------------------------------------------
# Output


def camera_tops(meshes, boxes_by_piece):
    """Highest vertex over each solid row, as Konvarce's CameraTops.csv (proposal only)."""
    for mesh, rows in zip(meshes, boxes_by_piece):
        tri = mesh['positions'][mesh['indices'].reshape(-1, 3)].astype(float)
        for row in rows:
            x, z, w, d, yaw = row
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            a, b = tri[:, :, 0]-x, tri[:, :, 2]-z
            u, v = a*c-b*s, a*s+b*c
            near = ((u.min(1) <= w+.001) & (u.max(1) >= -w-.001) & (v.min(1) <= d+.001) & (v.max(1) >= -d-.001))
            yield [*row, math.ceil(tri[near, :, 1].max()*1000)/1000]


def contacts():
    """Street and camera rows in the same order, even during a clean rebuild."""
    if PROPOSED.exists() and CAMERA_TOPS.exists():
        boxes = json.loads(PROPOSED.read_text(encoding='utf-8'))
        tops = np.loadtxt(CAMERA_TOPS, skiprows=1, delimiter=',', ndmin=2)
    else:
        # Derive the missing sidecars in memory from installed terrain.
        _, parts, boxes, meshes = build()
        tops = list(camera_tops(meshes, [p.rows['stone'] + p.rows['garden'] for p in parts]))
    rows = boxes['stone'] + boxes['garden']
    by_row = {tuple(r[:5]): r for r in tops}
    if (not boxes['stone'] or not boxes['garden'] or len(by_row) != len(tops)
            or set(by_row) != {tuple(r) for r in rows} or len(rows) != len(tops)
            or not np.isfinite(tops).all()):
        raise ValueError('Rebuild SouthGardens collision and camera rows')
    return rows, [by_row[tuple(r)] for r in rows]


def outputs(site, parts, boxes, meshes, folder, pack):
    write_pack(pack, meshes)
    rows = {'note': 'Proposed for street.py and the shared Ground.bytes; not baked here. Same convention '
                    'as garden-collisions.json and Konvarce/proposed-collisions.json: x, z, half width, '
                    'half length, yaw degrees clockwise from north, all in metres. Hard parts only: '
                    'rendered plinths, clinker piers, gabion cheeks and the summerhouse (stone); posts, '
                    'letterboxes, bin store, gate leaves and picket panels (garden). Treads, sills, '
                    'roof overhangs and gate swings are in passable.json.',
            'stone': boxes['stone'], 'garden': boxes['garden']}
    (folder/PROPOSED.name).write_text(json.dumps(rows, separators=(',', ':'))+'\n', encoding='utf-8')
    tops = list(camera_tops(meshes, [p.rows['stone'] + p.rows['garden'] for p in parts]))
    np.savetxt(folder/CAMERA_TOPS.name, tops, delimiter=',', fmt='%.5f',
               header='x,z,halfWidth,halfLength,yaw,top', comments='')
    # Uphill within each approach, PG01 orientation, visible top in metres.
    from HillHomes.draw import walk_rows
    from HouseEntries import house_entries
    steps = [step for p in parts for step in p.steps]
    np.savetxt(pack.parent/WALK_STEPS.name, steps + walk_rows() + house_entries.walk_rows(),
               delimiter=',', fmt='%.6f', header='x,z,halfWidth,halfLength,yaw,height', comments='')
    soft = []
    for p in parts:
        for kind, shape in p.soft:
            st = site.station_offset(sh.get_coordinates(shape))[:, 0]
            soft.append(dict(piece=p.key, side=p.side, kind=kind,
                             stations=[round(float(st.min()), 2), round(float(st.max()), 2)],
                             corners_xz=[[round(float(x), 3), round(float(z), 3)]
                                         for x, z in sh.get_coordinates(sh.orient_polygons(shape))[:-1]]))
    data = {'note': 'Passable parts with no collision, the openings kept on each side and the '
                    'walking test. Metres, +X east, +Z north; stations from the Pod Děvínem junction '
                    'along way 35184408235286 and the spur, as in the task-35 survey.',
            'body_m': C.BODY, 'passage_m': round(C.PASSAGE, 2),
            'soft': soft, 'gates': [dict(piece=p.key, **o) for p in parts for o in p.openings],
            'openings': openings(site, parts), 'walking': passability(site, parts)}
    (folder/PASSABLE.name).write_text(json.dumps(data, ensure_ascii=False, indent=1)+'\n', encoding='utf-8')


def openings(site, parts):
    """Station ranges in each window with no new geometry, and the clear width."""
    out = []
    for side, (w0, w1) in C.WINDOWS.items():
        spans = []
        for p in parts:
            if p.side != side:
                continue
            st = site.station_offset(sh.get_coordinates(footprint(p)))[:, 0]
            spans.append((float(st.min()), float(st.max()), footprint(p)))
        spans.sort(key=lambda s: s[0])
        edges = [(w0, w0, None)] + spans + [(w1, w1, None)]
        for (a0, a1, sa), (b0, b1, sb) in zip(edges, edges[1:]):
            start, end = max(a1, w0), min(b0, w1)
            if end - start < C.PASSAGE:
                continue
            clear = round(float(sa.distance(sb)), 2) if sa is not None and sb is not None else None
            out.append(dict(side=side, stations=[round(start, 2), round(end, 2)],
                            length_m=round(end - start, 2), clear_m=clear))
    return out


def summary(site, parts, boxes, meshes):
    report = check(site, parts, meshes)
    before, after = coverage(site), coverage(site, meshes)
    report['coverage'] = {side: {k: [before[side][k], after[side][k]] if k != 'stations' else before[side][k]
                                 for k in ('stations', 'planted_eye', 'built_eye', 'built_any')}
                          for side in before}
    report['triangles'] = sum(len(m['indices'])//3 for m in meshes)
    report['budget'] = BUDGET
    report['solid_rows'] = {k: len(v) for k, v in boxes.items()}
    report['soft_extents'] = sum(len(p.soft) for p in parts)
    if report['triangles'] > BUDGET:
        raise ValueError('Over the triangle budget')
    return report, before, after


def main():
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('--check', action='store_true', help='rebuild in a temporary folder and compare')
    args = cli.parse_args()
    site, parts, boxes, meshes = build()
    report, _, _ = summary(site, parts, boxes, meshes)
    text = json.dumps(report, indent=1, ensure_ascii=False) + '\n'
    if args.check:
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            outputs(site, parts, boxes, meshes, folder, folder/PACK.name)
            (folder/REPORT.name).write_text(text, encoding='utf-8')
            if gzip.decompress((folder/PACK.name).read_bytes()) != gzip.decompress(PACK.read_bytes()):
                raise SystemExit('Rebuild ' + str(PACK))
            for name in (PROPOSED, PASSABLE, CAMERA_TOPS, WALK_STEPS, REPORT):
                if (folder/name.name).read_bytes() != name.read_bytes():
                    raise SystemExit('Rebuild ' + str(name))
        print('Matches', PACK.name, PROPOSED.name, PASSABLE.name, CAMERA_TOPS.name, WALK_STEPS.name, 'and', REPORT.name)
    else:
        outputs(site, parts, boxes, meshes, HERE, PACK)
        REPORT.write_text(text, encoding='utf-8')
        print(text)


if __name__ == '__main__':
    main()
