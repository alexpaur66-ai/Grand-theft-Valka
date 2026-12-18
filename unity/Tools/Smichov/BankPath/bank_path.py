#!/usr/bin/env python3
"""Tasks 137-139: the missing garden path up the bank to the W3 arch on Na Konvářce.

© OpenStreetMap contributors via Protomaps, ODbL 1.0, see ../data/SURROUNDINGS.md.
Ground heights come from the installed Ground.bytes (ČÚZK DMR 5G, CC BY 4.0,
see ../data/ELEVATION.md). The path itself is an original, fictional game
detail. No photograph, survey or property record was used.

The south gardens (../SouthGardens, piece W3) already lay stone steps from
the foot of the arched gate to the red door: 13 treads through the arch, six
more to the house and a door landing. Between the west pavement and the
first of those treads there is nothing but a 40 % grass bank, 3.3 m high.
This module adds only that link: a short flight of worn stone treads in the
same stone as W3, from the back of the pavement to W3's lowest tread.

It adds no collision rows. Every tread is a walking support in the
`Resources/Smichov/WalkSteps.csv` format (x, z, half width, half length,
yaw, height). Nothing here writes into a pack or a shared file.

    python3 -I unity/Tools/Smichov/BankPath/bank_path.py           # write the JSON and CSV sidecars
    python3 -I unity/Tools/Smichov/BankPath/bank_path.py --check   # rebuild in memory and compare
    python3 -I unity/Tools/Smichov/BankPath/bank_path.py --keepout-effect

Drop-in call (see README.md):

    from bank_path import piece
    part = piece(site)      # a SouthGardens Piece: .mesh, .steps, .soft, .targets
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
SOUTH = HERE.parent / 'SouthGardens'
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402

from SouthGardens import build as SG, context as C  # noqa: E402
from SouthGardens.context import Site  # noqa: E402
from Konvarce.layer import read_pack, rectangles  # noqa: E402
from buildings import tint  # noqa: E402
from SouthGardens.shapes import Frame  # noqa: E402

REPORT = HERE / 'report.json'
STEPS = HERE / 'steps.csv'
KEEPOUT = HERE / 'keepout.json'
ROUTE = HERE / 'route.csv'

# Waypoints given with the task (Astra, issue #7 comment 7790690962), X/Z metres.
WAYPOINTS = {'west pavement': (14.60, -2069.40), 'white arch': (9.412, -2074.662),
             'garden': (5.357, -2078.466), 'red-door landing': (3.219, -2081.386)}

# Layout. The upper run continues W3's own axis so that the last tread meets
# its first one edge to edge. The lower run bends 5.6 degrees north so that
# the stones keep clear of the trunk at (14.09, -2071.18) standing beside the
# straight line from the pavement.
LEAD = 1.0             # metres of the upper run, on W3's axis
AIM = (15.6, -2067.4)  # the lower run heads for this pavement point
WIDTH = .90            # as W3's garden steps
GOING_MAX = .55
RISE = .157            # target riser; the tread count follows the bank height
# Between the lidar-fitted pavement and the foot of the bank the verge rises
# gently. It is paved as an apron from the pavement; the steps start at the
# bank toe, the first place where the grass climbs faster than one riser per
# longest going over the next APRON_LOOK metres.
APRON_GRADE = RISE/GOING_MAX
APRON_LOOK = .5
APRON_SLAB = .5        # the apron is laid in slabs of at most this length
CLEAR = .025           # least height of a tread over the grass at its far edge
GAP = .004             # the lowest stone stops this far short of the paving
OVERLAP = .10          # the lower stone runs on under the higher one at the bend
STONE = ('c1b6a4', 'bcb4a7', 'c5bcaf')   # W3's caps (SouthGardens/build.py flight)
PAVING = 'b2aca0'                         # apron slabs, a little darker than the caps
BED = '908778'                            # W3's stone body and joints
CAP = .04
SEED = 13739

# Limits checked by audit() and the tests.
RISER_MAX = .19        # visible riser between treads (the walker allows 0.225)
WALK_STEP = .225       # WalkModel.Footing: largest change of support height
GRADE_SPAN = .30       # WalkModel.Footing: terrain range within +-0.25 m
ABOVE_GRASS = .02      # every tread stands at least this far over its grass
FLOAT_MAX = .40        # and no corner more than this
HEAD = 2.10            # nothing of another pack lower than this over a tread
TRUNK_GAP = .60        # stone to an installed collision box (SouthGardens OBSTACLE_GAP)


def w3(site):
    """W3 as the south-gardens generator builds it, with its walking supports."""
    part = SG.picket_fence(site, **SG.PLACEMENT['W3'])
    SG.front_walk(site, part)
    axis, foot = junction(part.steps[0])
    return part, axis, foot, float(part.steps[0][5])


def junction(first):
    d = math.radians(first[4])
    axis = np.array([math.sin(d), math.cos(d)])
    return axis, np.array(first[:2]) - axis*first[3]


def runs(site, first_w3):
    """Two plan frames, uphill along u: the lower run from the pavement and
    the upper run on W3's axis, with their tread edges in local u."""
    axis, foot = junction(first_w3)
    bend = foot - axis*LEAD
    up = bend - np.asarray(AIM, float)
    up /= np.linalg.norm(up)
    lower = Frame(bend, up, [up[1], -up[0]])
    upper = Frame(bend, axis, [axis[1], -axis[0]])
    # Start where the whole first stone, both corners, is off the paving.
    r = WIDTH/2
    lo = -12.0
    for u in np.arange(-12.0, 0, .001):
        edge = sh.LineString([lower.xz(u, -r), lower.xz(u, r)])
        if edge.distance(site.paving) >= GAP:
            lo = round(float(u), 3)
            break
    return lower, (lo, 0.), upper, (0., LEAD)


def ridge(site, f, u, r=WIDTH/2):
    """Highest grass across the tread width at local u."""
    return float(site.ground(np.array([f.xz(u, w) for w in np.linspace(-r, r, 9)])).max())


def apron(site, lower, le):
    """The paved apron from the pavement to the bank toe: slabs (u0, u1, top0,
    top1) on the lower run. Its top rises in a straight line from the paving
    to ABOVE_GRASS over the grass at the toe, and never comes nearer the grass
    than that. Returns the slabs and the toe."""
    lo = le[0]
    toe = lo
    for u in np.arange(lo, le[1] - APRON_LOOK, .01):
        if ridge(site, lower, u + APRON_LOOK) - ridge(site, lower, u) > APRON_GRADE*APRON_LOOK:
            toe = round(float(u), 3)
            break
    if toe - lo < .05:
        return [], lo
    pave = float(site.ground(np.array([lower.xz(lo - .05, 0)]))[0])
    end = ridge(site, lower, toe) + ABOVE_GRASS
    n = math.ceil((toe - lo)/APRON_SLAB - 1e-9)
    cuts = np.linspace(lo, toe, n + 1)

    def top(u):
        line = pave + (end - pave)*(u - lo)/(toe - lo)
        return round(max(line, ridge(site, lower, u) + ABOVE_GRASS), 3)
    return [(round(float(a), 3), round(float(b), 3), top(a), top(b)) for a, b in zip(cuts[:-1], cuts[1:])], toe


def _treads(site, treads_n, start, w3_top, lower, le, upper):
    """Treads for one count: equal risers, each ending where the grass under
    its far edge comes within CLEAR of its top."""
    rise = (w3_top - start)/treads_n
    lo, bend, end = le[0], 0., LEAD

    def at(s):           # path length from the bend, negative below it
        return (lower, s) if s < 0 else (upper, s)
    edges = [lo]
    for k in range(1, treads_n):
        target = start + rise*k - CLEAR
        s = edges[-1] + .05
        while s < end and ridge(site, *at(s)) < target:
            s += .002
        edges.append(round(min(s, end), 3))
    edges.append(end)
    # The tread across the bend stops there; the next one starts there.
    for k in range(1, len(edges)):
        if edges[k-1] < bend < edges[k]:
            edges[k] = bend
            break
    treads = []
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        top = round(start + rise*(k+1), 3)
        if b <= bend:
            treads.append((lower, a, b + (OVERLAP if b == bend else 0), top))
        else:
            treads.append((upper, a, b, top))
    return treads


def layout(site, *, first_w3=None):
    """Tread list (frame, u0, u1, top) uphill. Risers are equal from the
    pavement to W3's first tread. The last tread is a short landing level
    with that tread. Each tread ends where the grass under its far edge
    comes within CLEAR of its top, so the going follows the grade."""
    if first_w3 is None:
        first_w3 = w3(site)[0].steps[0]
    lower, le, upper, ue = runs(site, first_w3)
    w3_top = float(first_w3[5])
    slabs, toe = apron(site, lower, le)
    if slabs:
        start = slabs[-1][3]
    else:
        start = float(site.ground(np.array([lower.xz(le[0]-.05, 0)]))[0])
    # The count follows the bank, so the treads keep one riser height when the
    # pavement moves (21 on the earlier ground). The generator adds a tread
    # when the rounded count would leave a going over GOING_MAX.
    nominal = max(2, round((w3_top - start)/RISE))
    for treads_n in range(nominal, nominal + 4):
        treads = _treads(site, treads_n, start, w3_top, lower, (toe, le[1]), upper)
        if max(b - a for f, a, b, _ in treads) <= GOING_MAX:
            break
    return treads, start, w3_top


def piece(site=None, *, first_w3=None):
    """The bank path as a SouthGardens Piece with only walk supports.
    The two lowest treads may approach the paving; the rest are garden steps."""
    site = site or Site()
    part = SG.Piece('BP', 'west', 'Stone steps up the bank from the pavement to the arched gate',
                    'Links the west pavement to the lowest W3 tread (SouthGardens) across the grass '
                    'bank of house footprint 35184422304178 (OSM way 50215346). OSM maps no path '
                    'here: line, stone and colour are estimates. Fictional game detail.')
    rng = random.Random(SEED)
    r = WIDTH/2
    m = part.mesh
    first_w3 = first_w3 if first_w3 is not None else w3(site)[0].steps[0]
    lower, le, _, _ = runs(site, first_w3)
    slabs, _ = apron(site, lower, le)
    # The apron: paving slabs on a bed, each with one level walking support at
    # its higher end (the walker takes the grass where that is higher).
    for k, (a, b, t0, t1) in enumerate(slabs):
        low = SG.lows(site, lower, a, b, -r, r)
        tops = [t0, t1, t1, t0]
        m.block(lower, a, b, -r, r, low, [t - CAP for t in tops], BED)
        m.block(lower, a, b, -r, r, [t - CAP for t in tops], tops,
                '%02x%02x%02x' % tint(PAVING, rng.uniform(.95, 1.02)), shade=.88)
        part.steps.append([*lower.row(a, b, -r, r), max(t0, t1)])
    if slabs:
        # SouthGardens lets only 'pavement steps' meet the paving.
        part.passable('pavement steps', lower, slabs[0][0], slabs[-1][1], -r, r)
    treads = layout(site, first_w3=first_w3)[0]
    for i, (f, a, b, top) in enumerate(treads):
        low = SG.lows(site, f, a, b, -r, r)
        m.block(f, a, b, -r, r, low, top - CAP, BED)
        # Two worn slabs per tread with a dark 12 mm joint at an uneven place.
        cut = rng.uniform(-.14, .14)
        for v0, v1 in ((-r, cut - .006), (cut + .006, r)):
            stone = tint(STONE[(i + (v0 > 0)) % 3], rng.uniform(.93, 1.03))
            m.block(f, a, b, v0, v1, top - CAP, top, '%02x%02x%02x' % stone, shade=.86)
        part.steps.append([*f.row(a, b, -r, r), top])
        # The two lowest stones may come nearer the paving than 0.3 m, as
        # SouthGardens allows for W1's 'pavement steps'.
        part.passable('pavement steps' if i < 2 and not slabs else 'garden steps', f, a, b, -r, r)
    f, a = (lower, slabs[0][0]) if slabs else treads[0][:2]
    part.targets.append(('foot of the bank path', tuple(f.xz(a - .3, 0))))
    return part


def planting_clearance(site=None, margin=.25):
    """The apron and flight's plan footprint plus margin and canopy clearance."""
    site = site or Site()
    treads = layout(site)[0]
    lower, le, _, _ = runs(site, w3(site)[0].steps[0])
    r = WIDTH/2
    footprint = sh.union_all([sh.Polygon(f.corners(a, b, -r, r)) for f, a, b, _ in treads] +
                             [sh.Polygon(lower.corners(a, b, -r, r)) for a, b, _, _ in apron(site, lower, le)[0]])
    return footprint.buffer(margin, join_style='mitre'), max(t[3] for t in treads) + HEAD


def keepout(site=None, margin=.25):
    return planting_clearance(site, margin)[0]


# --------------------------------------------------------------------------
# Measurements


def others(site, box):
    """Vertices of the installed packs near the path, with their batch names."""
    pts, names = [], []
    x0, z0, x1, z1 = box.bounds
    for name in C.OTHER_PACKS + ('Smichov/SouthGardens',):
        for mesh in read_pack(SG.RES.parent/f'{name}.bytes'):
            if name == 'Smichov/SouthGardens' and mesh['name'].endswith(' · BP'):
                continue
            if name == 'Smichov/Street' and mesh['name'].split()[0] in C.GROUND_BATCHES:
                continue
            v = mesh['positions'].astype(float)
            sel = (v[:, 0] > x0) & (v[:, 0] < x1) & (v[:, 2] > z0) & (v[:, 2] < z1)
            if sel.any():
                pts.append(v[sel])
                names += [f'{name} · {mesh["name"]}']*int(sel.sum())
    return np.concatenate(pts), np.array(names)


def support(rows, x, z, terrain):
    """WalkModel.Support: the highest tread over the point, if above the terrain."""
    best = terrain
    for bx, bz, hw, hl, yaw, h in rows:
        if h <= best:
            continue
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        dx, dz = x - bx, z - bz
        if abs(dx*c - dz*s) <= hw + .001 and abs(dx*s + dz*c) <= hl + .001:
            best = h
    return best


def walk(site, rows, line, spacing=.08):
    """Replay WalkModel.Footing along a plan line: support change per probe
    step and the terrain range at each probe. Returns the worst values."""
    probes = [line.interpolate(d) for d in np.arange(0, line.length, spacing)] + [line.interpolate(line.length)]
    xy = np.array([[p.x, p.y] for p in probes])
    terrain = site.ground(xy)
    heights = np.array([support(rows, x, z, t) for (x, z), t in zip(xy, terrain)])
    ring = []
    for x, z in xy:
        q = np.array([[x, z], [x-.25, z], [x+.25, z], [x, z-.25], [x, z+.25]])
        g = site.ground(q)
        ring.append(float(g.max() - g.min()))
    return xy, heights, float(np.abs(np.diff(heights)).max()), float(max(ring))


def audit(site, part=None):
    """Every limit in one dictionary. Raises nothing: the tests assert."""
    part = part or piece(site)
    treads, start, w3_top = layout(site)
    w3_part, axis, foot, _ = w3(site)
    mesh = part.mesh.export('BP')
    v = mesh['positions'].astype(float)
    r = WIDTH/2
    out = {}
    # Terrain under each tread.
    above, floating = [], []
    stones = [sh.Polygon(f.corners(a, b, -r, r)) for f, a, b, _ in treads]
    for i, (f, a, b, top) in enumerate(treads):
        grid = np.array([f.xz(u, w) for u in np.linspace(a, b, 9) for w in np.linspace(-r, r, 9)])
        if i + 1 < len(stones):   # the part under the next stone is hidden
            grid = grid[~sh.contains_xy(stones[i+1], grid[:, 0], grid[:, 1])]
        g = site.ground(grid)
        above.append(top - float(g.max()))
        floating.append(top - float(g.min()))
    tops = [t[3] for t in treads]
    out['treads'] = len(treads)
    out['rise_m'] = round(w3_top - start, 3)
    out['riser_m'] = round(float(np.diff([start] + tops + [w3_top]).max()), 4)
    out['riser_min_m'] = round(float(np.diff([start] + tops).min()), 4)
    out['landing_m'] = round(treads[-1][2] - treads[-1][1] + w3_part.steps[0][3]*2, 3)
    lower, upper = treads[0][0], treads[-1][0]
    out['bend_deg'] = round(math.degrees(math.acos(float(np.clip(lower.a @ upper.a, -1, 1)))), 2)
    depths = [b - a for f, a, b, _ in treads]
    out['going_m'] = [round(min(depths), 3), round(max(depths), 3)]
    out['plan_length_m'] = round(float(sum(b - a for f, a, b, _ in treads) - OVERLAP), 3)
    lower = treads[0][0]
    slabs, toe = apron(site, lower, runs(site, w3_part.steps[0])[1])
    out['apron_m'] = round(slabs[-1][1] - slabs[0][0], 3) if slabs else 0.
    out['apron_slabs'] = len(slabs)
    out['apron_grade_max'] = round(max(abs(t1 - t0)/(b - a) for a, b, t0, t1 in slabs), 4) if slabs else None
    pads = [sh.Polygon(lower.corners(a, b, -r, r)) for a, b, _, _ in slabs]
    lo = slabs[0][0] if slabs else treads[0][1]
    if slabs:
        g = [ridge(site, lower, u) for a, b, _, _ in slabs for u in (a, b)]
        t = [x for a, b, t0, t1 in slabs for x in (t0, t1)]
        out['apron_above_grass_m'] = [round(min(np.subtract(t, g)), 3), round(max(np.subtract(t, g)), 3)]
    out['least_above_grass_m'] = round(min(above), 3)
    out['most_above_grass_m'] = round(max(floating), 3)
    out['pavement_height_m'] = round(float(site.ground(np.array([lower.xz(lo - .05, 0)]))[0]), 3)
    out['steps_foot_m'] = round(start, 3)
    out['w3_first_tread_m'] = round(w3_top, 3)
    # Joins: the pavement, the bend and W3.
    whole = sh.union_all(stones + pads)
    out['paving_gap_m'] = round(float(whole.distance(site.paving)), 4)
    out['paving_gap_far_corner_m'] = round(float(max(sh.Point(p).distance(site.paving) for p in (
        lower.xz(lo, -r), lower.xz(lo, r)))), 3)
    w3_first = rectangles([w3_part.steps[0][:5]])[0]
    out['seam_to_w3_m'] = round(float(stones[-1].distance(w3_first)), 4)
    out['overlap_with_w3_m2'] = round(float(stones[-1].intersection(w3_first).area), 6)
    seams = [float(p.distance(q)) for p, q in zip(pads + stones, (pads + stones)[1:])]
    out['largest_seam_m'] = round(max(seams), 4)
    out['holes_m2'] = round(float(sum(h.area for g in sh.get_parts(whole) for h in
                                      [sh.Polygon(i) for i in g.interiors])), 6)
    out['parts'] = len(sh.get_parts(whole))
    # Overlapping stones must differ in height (no coplanar tops).
    same = []
    for i in range(len(stones)):
        for j in range(i+1, len(stones)):
            if stones[i].intersection(stones[j]).area > 1e-6:
                same.append(abs(tops[i] - tops[j]))
    out['overlap_height_step_m'] = round(min(same), 4) if same else None
    # Clearances to the installed scene.
    walls, shapes = site.walls
    near = [(float(whole.distance(g)), row) for row, g in zip(walls.tolist(), shapes)]
    near.sort()
    out['installed_box_m'] = round(near[0][0], 3)
    out['installed_box_row'] = [round(x, 3) for x in near[0][1]]
    cars, walkers, _ = site.movement
    out['car_lanes_m'] = round(float(whole.distance(cars)), 3)
    out['walkers_m'] = round(float(whole.distance(walkers)), 3)
    out['buildings_m'] = round(float(whole.distance(site.buildings)), 3)
    out['kept_clear_m'] = round(float(whole.distance(site.keep_clear)), 3)
    residential, osm_scrub = site.osm
    out['osm_residential'] = bool(residential.contains(whole))
    # Other packs over the stones.
    pts, names = others(site, whole.buffer(1))
    inside = sh.contains_xy(whole.buffer(C.FOREIGN_GAP), pts[:, 0], pts[:, 2])
    top_here = np.array([support(part.steps, x, z, -1e9) for x, z in pts[:, [0, 2]]])
    lift = pts[:, 1] - top_here
    # W3's own first tread meets the landing edge to edge: not a conflict.
    joint = (np.char.find(names.astype(str), 'W3') >= 0) & sh.contains_xy(
        w3_first.buffer(.002), pts[:, 0], pts[:, 2])
    out['w3_joint_vertices'] = int((inside & joint).sum())
    low = inside & (lift < HEAD) & ~joint
    out['foreign_vertices_plan'] = int(inside.sum())
    out['foreign_vertices_below_head'] = int(low.sum())
    batches = {}
    for name in names[low]:
        batches[name] = batches.get(name, 0) + 1
    out['foreign_below_head_by_batch'] = dict(sorted(batches.items()))
    over = inside & ~low & ~joint
    out['overhead_lowest_m'] = round(float(lift[over].min()), 3) if over.any() else None
    leaves = low & (np.char.find(names.astype(str), 'Canopy') >= 0)
    out['low_leaves_m'] = sorted(round(float(x), 2) for x in lift[leaves])
    # Walking replay from the pavement to the red-door landing.
    rows = part.steps + w3_part.steps
    tread_line = [lower.xz(lo - .35, 0)]
    tread_line += [lower.xz((a + b)/2, 0) for a, b, _, _ in slabs]
    tread_line += [f.xz((a + b)/2, 0) for f, a, b, _ in treads]
    tread_line += [np.array(s[:2]) for s in w3_part.steps]
    line = sh.LineString(tread_line)
    xy, heights, jump, ring = walk(site, rows, line)
    out['walk_length_m'] = round(line.length, 2)
    out['walk_largest_support_change_m'] = round(jump, 4)
    out['walk_terrain_range_m'] = round(ring, 4)
    out['walk_start_end_m'] = [round(float(heights[0]), 3), round(float(heights[-1]), 3)]
    ours = xy[:np.argmin(np.linalg.norm(xy - foot, axis=1)) + 1]
    body = sh.LineString(ours).buffer(.28, cap_style='square')
    out['walk_body_to_boxes_m'] = round(float(body.distance(site.installed)), 3)
    out['triangles'] = len(mesh['indices'])//3
    out['vertex_below_grass_m'] = round(float(-(v[:, 1] - site.ground(v[:, [0, 2]])).min()), 3)
    out['highest_above_grass_m'] = round(float((v[:, 1] - site.ground(v[:, [0, 2]])).max()), 3)
    out['stations'] = [round(float(x), 2) for x in np.percentile(site.station_offset(v[:, [0, 2]])[:, 0], [0, 100])]
    out['offsets'] = [round(float(x), 2) for x in np.percentile(site.station_offset(v[:, [0, 2]])[:, 1], [0, 100])]
    out['waypoints_to_path_m'] = {k: round(float(sh.Point(p).distance(sh.union_all([whole, sh.union_all(
        [s for s in rectangles([q[:5] for q in w3_part.steps])])]))), 3) for k, p in WAYPOINTS.items()}
    return out


def route(site, part):
    """Walking route for Check/: where the GT parks on the road centre line,
    then every tread centre uphill (ours, then W3's 20 supports to the door)."""
    w3_part = w3(site)[0]
    first = part.steps[0]
    station = float(site.station_offset(np.array([first[:2]]))[0, 0])
    park = site.point(station, 0.)
    rows = [('park', float(park[0]), float(park[1]), 0.)]
    rows += [('bank', s[0], s[1], s[5]) for s in part.steps]
    rows += [('w3', s[0], s[1], s[5]) for s in w3_part.steps]
    return 'kind,x,z,height\n' + ''.join('%s,%.6f,%.6f,%.6f\n' % r for r in rows)


def southgardens_rules(site, part):
    """The SouthGardens check() verdict on this piece, as text (it raises on failure)."""
    mesh = part.mesh.export('BP')
    try:
        SG.check(site, [part], [mesh])
        return 'pass'
    except ValueError as error:
        text = str(error)
        return text.split(' {')[0]


def keepout_effect(site=None):
    """Rerun the Terminal verge pass with and without the keep-out (read only).
    Report the clumps removed while keeping the other seeded geometry."""
    from Terminal import verge
    site = site or Site()
    zone = keepout(site)
    whole = sh.union_all([shape for _, shape in piece(site).soft]).buffer(C.FOREIGN_GAP)
    base, trunks0 = verge.build(extra_keepouts=())
    new, trunks1 = verge.build(extra_keepouts=[zone])
    a, b = base[1]['positions'], new[1]['positions']
    before, after = set(map(tuple, np.round(a, 4))), set(map(tuple, np.round(b, 4)))
    return {'tuft_vertices_over_stones': [int(sh.contains_xy(whole, a[:, 0], a[:, 2]).sum()),
                                          int(sh.contains_xy(whole, b[:, 0], b[:, 2]).sum())],
            'meadow_vertices': [len(a), len(b)], 'meadow_vertices_removed': len(before - after),
            'meadow_vertices_added': len(after - before),
            'trunks_unchanged': trunks0 == trunks1}


def sidecars(site=None):
    """Text of every committed sidecar, keyed by path."""
    site = site or Site()
    part = piece(site)
    report = audit(site, part)
    report['southgardens_check'] = southgardens_rules(site, part)
    steps = 'x,z,halfWidth,halfLength,yaw,height\n' + ''.join(
        ','.join('%.6f' % x for x in row) + '\n' for row in part.steps)
    shape = keepout(site)
    keep = json.dumps({'note': 'Plan keep-out for planting passes (X/Z metres, +X east, +Z north): '
                               'the stones plus 0.25 m. Pass as Terminal/verge.py build(extra_keepouts=...).',
                       'polygon': [[round(x, 3), round(z, 3)] for x, z in sh.get_coordinates(shape)]},
                      indent=1) + '\n'
    return {REPORT: json.dumps(report, indent=1, ensure_ascii=False) + '\n', STEPS: steps,
            KEEPOUT: keep, ROUTE: route(site, part)}


def main():
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('--check', action='store_true', help='rebuild in memory and compare the sidecars')
    cli.add_argument('--keepout-effect', action='store_true',
                     help='rerun the Terminal verge pass with the keep-out and print what changes')
    args = cli.parse_args()
    if args.keepout_effect:
        print(json.dumps(keepout_effect(), indent=1))
        return
    files = sidecars()
    if args.check:
        stale = [p.name for p, text in files.items() if not p.exists() or p.read_text(encoding='utf-8') != text]
        if stale:
            raise SystemExit('Rebuild ' + ', '.join(stale))
        print('Matches', ', '.join(p.name for p in files))
    else:
        for p, text in files.items():
            p.write_text(text, encoding='utf-8')
        print(files[REPORT])


if __name__ == '__main__':
    main()
