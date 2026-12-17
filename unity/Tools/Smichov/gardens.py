"""Inferred garden boundaries for the residential climb, in local metres.

© OpenStreetMap contributors via Protomaps, ODbL 1.0. See Gardens.md. No
parcel lines, mailboxes or gates in this artwork identify a particular home.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import gzip
import json
import math
from pathlib import Path
import random
import struct
from tempfile import TemporaryDirectory

import numpy as np
import shapely as sh
from shapely.ops import substring

from buildings import Batch, Building, City, LIME, Wall, tint
from foliage import surface_samples
from geometry import DATA, RES, write_pack
from street import tiles, triangles
from surfaces import layer, make_layers, polygon

COLLISIONS = 'garden-collisions.json'
PACK = 'Gardens.bytes'
HALF_DEPTH = .19
SOURCES = ('fixture', 'foliage', 'fleet', 'distance')


def rectangles(boxes):
    """Match DistrictGround's local half-width, half-length and yaw convention."""
    x, z, w, d, yaw = np.asarray(boxes, dtype='<f4').astype(float).reshape(-1, 5).T[:, :, None]
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    u, v = w * [-1, 1, 1, -1], d * [-1, -1, 1, 1]
    return sh.polygons(np.stack((x+c*u+s*v, z-s*u+c*v), axis=-1))


@dataclass
class Run:
    a: tuple
    b: tuple
    style: int
    station: float
    mailbox: int | None
    length: float
    bed: bool = False

    def box(self):
        x, z = self.a
        dx, dz = self.b[0]-x, self.b[1]-z
        return [round(x+dx*.5, 5), round(z+dz*.5, 5), HALF_DEPTH,
                round(self.length*.5, 5), round(math.degrees(math.atan2(dx, dz)), 5)]


PINNED = DATA / 'garden-approaches.json'


def plots(city, road):
    """Front-garden homes, detached garages and the openings at their doors.

    Pinned in data/garden-approaches.json so a terrain change cannot move the
    inferred door bays and with them the garden walls. Refresh deliberately
    with --pin-approaches (it writes inferred_plots() at the current terrain).
    """
    pinned = json.loads(PINNED.read_text(encoding='utf-8'))
    shapes = {int(record['id']): shape for record, shape in city.parcels}
    homes = [(shapes[i], i) for i in pinned['homes']]
    garages = [(shapes[i], i) for i in pinned['garages']]
    return homes, garages, sh.union_all([sh.Polygon(ring) for ring in pinned['approaches']])


def pin_plots():
    from surfaces import make_layers as layers
    city = City()
    homes, garages, approaches = inferred_plots(city, layers()['road'], parts=True)
    rows = {'homes': [i for _, i in homes], 'garages': [i for _, i in garages],
            'approaches': [np.asarray(p.exterior.coords).tolist() for p in approaches]}
    PINNED.write_text(json.dumps(rows, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'Pinned {len(homes)} homes, {len(garages)} garages, {len(approaches)} door approaches')


def inferred_plots(city, road, parts=False):
    """Find plausible front gardens and leave generous openings at doors.

    The exact paths from buildings.entrance_paths are already cut from grass.
    Check the bays too, including those already flush with the pavement.
    """
    homes, garages, approaches = [], [], []
    for index, (record, shape) in enumerate(city.parcels):
        if shape.distance(city.route) > 38 or city.route.project(shape.centroid) < 1960:
            continue
        building = Building(record, shape, city.parts[index], city, defaultdict(Batch))
        if building.garage:
            garages.append((shape, int(record['id'])))
        elif not building.modern and shape.area < 1200:
            homes.append((shape, int(record['id'])))
        for face, grade, direction in building.descriptors():
            for bay in building.bays(face, grade, direction, building.base, building.eaves):
                if not bay.entry:
                    continue
                start = sh.Point(face.xz(bay.center, .07))
                target = sh.LineString((start, face.xz(bay.center, 18))).intersection(road)
                if target.is_empty:
                    target = road
                access = sh.shortest_line(start, target)
                if access.length < 19:
                    width = 2.05 if bay.entry == 'garage' else 1.08
                    approaches.append(access.buffer(width, quad_segs=4))
    return homes, garages, approaches if parts else sh.union_all(approaches)


def layout():
    city, layers = City(), make_layers()
    route, road = city.route, layers['road']
    hill = substring(route, 1960, route.length)
    band = hill.buffer(18)
    homes, garages, gates = plots(city, road)
    owners = sh.STRtree([p for p, _ in homes])
    garages_by_place = sh.STRtree([p for p, _ in garages])
    # Interest follows nearby front gardens, including the first few metres
    # of a side road. Never fence public space across from the houses.
    buildings = sh.union_all([p for _, p in city.parcels if band.intersects(p)] +
                             [polygon(p) for p in layer('parts')])
    excluded = [polygon(p) for p in layer('landuse')
                if p['kind'] in ('playground', 'park', 'platform', 'railway', 'pedestrian',
                                 'school', 'commercial', 'industrial', 'forest', 'meadow')]
    obstacles = rectangles([box for name in SOURCES for box in layer(name+'-collisions')])
    fixed = sh.union_all(obstacles[sh.intersects(obstacles, band.buffer(1))])
    # The route test reverses eight metres before the end. Protect this full
    # manoeuvre along with the driveable road, both pavements and garden paths.
    turn = route.interpolate(route.length-8).buffer(8.1)
    free = layers['grass'].intersection(band).buffer(-.405, quad_segs=3)
    free = free.intersection(sh.union_all([p.buffer(11.5) for p, _ in homes] +
                                          [p.buffer(7.6) for p, _ in garages]))
    for block in (gates, turn, buildings.buffer(.87, quad_segs=3), fixed.buffer(.59, quad_segs=3),
                  sh.union_all(excluded)):
        free = free.difference(block)
    # Parallel to the street with the stone coping behind the public paving.
    edge = road.buffer(1.92, quad_segs=3, join_style='mitre', mitre_limit=1.5).boundary
    candidates = edge.intersection(free)
    sh.prepare(free)
    runs, shapes = [], []
    for piece in sh.get_parts(candidates):
        if piece.length < 2.28:
            continue
        chain = piece.simplify(.105).coords[:]
        for a, b in zip(chain, chain[1:]):
            length = math.dist(a, b)
            if length < 2.28:
                continue
            n = max(1, math.ceil(length/15))
            seams = np.linspace(a, b, n+1)
            for start, stop in zip(seams, seams[1:]):
                direction = (stop-start)/np.linalg.norm(stop-start)
                center = (start+stop)*.5
                right = np.array([direction[1], -direction[0]])
                if road.distance(sh.Point(center+right)) > road.distance(sh.Point(center-right)):
                    start, stop, right, direction = stop, start, -right, -direction
                p = sh.Point(center)
                owner, seed = homes[int(owners.nearest(p))]
                bed = (owner.distance(p) > 11.5 or
                       np.dot(np.array(owner.centroid.coords[0])-center, right) > -.25)
                if bed:
                    # A low planting trough rather than a full fence at detached
                    # garages. Retain open space across the actual doors.
                    if not garages:
                        continue
                    shed, seed = garages[int(garages_by_place.nearest(p))]
                    if shed.distance(p) > 7.6 or np.dot(np.array(shed.centroid.coords[0])-center, right) > -.25:
                        continue
                # Small end setbacks separate independently stepped panels.
                start = tuple(start+.088*direction)
                stop = tuple(stop-.088*direction)
                segment = sh.LineString((start, stop))
                if not free.covers(segment):
                    continue
                distances = [gates.distance(sh.Point(end)) for end in (start, stop)]
                mailbox = int(np.argmin(distances)) if not bed and min(distances) < .79 else None
                run = Run(start, stop, seed, route.project(p), mailbox, math.dist(start, stop), bed)
                footprint = rectangles([run.box()])[0]
                if not layers['grass'].contains(footprint) or any(footprint.intersects(q) for q in shapes):
                    continue
                runs.append(run)
                shapes.append(footprint)
    # Where room allows, turn a short bed back into the plot at an open gate.
    # One enamel box per inferred property keeps opposite gateposts distinct.
    served = set()
    for run in tuple(runs):
        side = run.mailbox
        if side is None:
            continue
        if run.style in served:
            run.mailbox = None
        served.add(run.style)
        if run.length > 6 and run.style % 3:
            continue
        wall = Wall(run.a, run.b, defaultdict(Batch))
        u = .195 if not side else run.length-.195
        a = wall.xz(u, -.199)
        for length in (2.37, 1.67, 1.16):
            b = wall.xz(u, -.199-length)
            if not free.covers(sh.LineString((a, b))):
                continue
            wing = Run(a, b, run.style, run.station, None, length, True)
            shape = rectangles([wing.box()])[0]
            if layers['grass'].contains(shape) and not any(shape.intersects(q) for q in shapes):
                runs.append(wing)
                shapes.append(shape)
                break
    if not runs:
        raise ValueError('No garden fronts')
    boxes = np.asarray(shapes)
    clearance = float(sh.distance(boxes, route).min())
    for geometry in (gates.buffer(-HALF_DEPTH-.005), turn.buffer(-HALF_DEPTH-.005),
                     fixed, buildings, layers['sidewalk'], road, layers['gravel']):
        if sh.intersects(geometry, boxes).any():
            raise ValueError('Garden obstructs a path or object')
    if clearance < 4.6:
        raise ValueError('Garden too close to the route')
    print(f'{sum(not r.bed for r in runs)} fences, {sum(r.bed for r in runs)} beds, '
          f'{sum(r.mailbox is not None for r in runs)} mailboxes, {sum(r.length for r in runs):.1f} m, '
          f'minimum route clearance {clearance:.2f} m')
    return runs, layers['grass'], route


def supports(runs):
    """Sample across and along every panel so even the short steps touch grass."""
    grid, sites = [], []
    for r in runs:
        face = Wall(r.a, r.b, defaultdict(Batch))
        count = max(1, round((r.length-.38)/2.45))
        posts = np.linspace(.19, r.length-.19, count+1)
        along = np.r_[.004, np.linspace(posts[0], posts[-1], count*4+1), r.length-.004]
        start = len(sites)
        sites.extend([face.xz(u, d) for u in along for d in (-.184, 0, .184)])
        grid.append((posts, slice(start, len(sites))))
    return grid, np.asarray(sites)


def heights(soil, route, sites):
    # Match the street's triangular surface instead of fitting the much
    # smoother source elevation function directly under each footing.
    probes = sh.STRtree(sh.points(sites))
    faces = []
    for bounds in tiles():
        tile = sh.box(*bounds)
        if not len(probes.query(tile)):
            continue
        mesh = triangles(soil, bounds, tile.distance(route) < 170)
        if mesh is not None:
            faces.append(mesh)
    i, y, _, _ = surface_samples(sites, np.vstack(faces).astype(float))
    result = np.empty(len(sites))
    result[i] = y
    return result


# Plaster, coping, ironwork or timber. Choices are artistic, not survey fields.
FINISHES = (
    ('b9a184', 'd8caba', '324045', 'iron'),
    ('a5988b', 'c8beae', '654231', 'timber'),
    ('b4a998', 'd5c9b2', '58605a', 'rail'),
    ('c5b197', 'e5d6bc', '80533a', 'timber'),
    ('ada69a', 'c9c4b7', '2d4d47', 'iron'),
)


def plinth(face, left, right, bottom, top, color, half):
    """Cast mineral plinth or pier. Darken both exposed sides at the footing."""
    for d, a, b in ((half, left, right), (-half, right, left)):
        face.panel(a, b, bottom, top, d, color, bottom=tint(color, .56))
    for x, a, b in ((left, -half, half), (right, half, -half)):
        face.lime.face((face.at(x, bottom, a), face.at(x, top, a),
                        face.at(x, top, b), face.at(x, bottom, b)), color, bottom=tint(color, .56))


def pier(face, u, ground, top, stone, cap, frame, box):
    plinth(face, u-.145, u+.145, ground, top, stone, .145)
    beam = face.ledge
    beam(u-.158, u+.158, top-.083, top-.047, .158, tint(stone, .68), inset=-.158, back=True)
    beam(u-.184, u+.184, top-.047, top+.027, .184, cap, inset=-.184, back=True)
    beam(u-.147, u+.147, top+.027, top+.059, .147, tint(cap, .9), inset=-.147, back=True)
    if box:
        y = top-.424
        # Small enamel mailbox, rain lip, brass keyplate and letter slot.
        beam(u-.131, u+.131, y, y+.278, .175, frame, inset=.143)
        beam(u-.138, u+.138, y+.253, y+.283, .186, tint(frame, 1.2), inset=.141)
        face.panel(u-.1, u+.1, y+.185, y+.215, .178, '101719')
        face.panel(u-.035, u+.035, y+.094, y+.129, .179, 'c6a369')
        face.panel(u-.018, u+.018, y+.102, y+.12, .18, '30281e')


def infill(face, left, right, foot, height, frame, style, rng):
    """Open metal railings and spaced vertical boards, visible from both sides."""
    top = foot+height
    timber = style == 'timber'
    for y in (foot+.128, top-.114):
        half = .032 if timber else .023
        beam = tint(frame, .73) if timber else frame
        face.ledge(left, right, y-half, y+half, -.005 if timber else .024, beam,
                   inset=-.054 if timber else -.024, back=True, close=False)
    if style == 'rail':
        face.ledge(left, right, top-.269, top-.235, .019, frame, inset=-.019, back=True, close=False)
        return
    width = right-left
    n = max(2, round(width/(.151 if timber else .158)))
    for k in range(n):
        u = left+width*(k+.5)/n
        if timber:
            half = .048
            crown = top-.04*math.sin(math.pi*(k+.5)/n)
            color = tint(frame, rng.uniform(.83, 1.18))
            face.ledge(u-half, u+half, foot+.051, crown, .031, color, inset=-.007, back=True)
            for y in (foot+.128, top-.114):
                face.panel(u-.009, u+.009, y-.009, y+.009, .034, '534f42')
        else:
            face.ledge(u-.012, u+.012, foot-.013, top, .014, frame, inset=-.014, back=True)
            if k % 3 == 1:
                # Hammered spearheads on every third square bar.
                ring = [(u-.03, 0), (u, .025), (u+.03, 0), (u, -.025)]
                peak = face.at(u, top+.074, 0)
                for a, b in zip(ring, ring[1:]+ring[:1]):
                    face.lime.face((face.at(a[0], top-.006, a[1]), peak,
                                    face.at(b[0], top-.006, b[1])), frame)


def planting(face, run, samples, rng, stone, cap):
    """A shallow, soil-filled stone trough with clumps of leaves and flowers."""
    count = max(1, round((run.length-.38)/2.45))
    pigment = ('d56658', 'e9ae4f', 'e5544f', 'd46681', 'd6bbc9')[run.style % 5]
    for i in range(count):
        left, right = i*run.length/count+.009, (i+1)*run.length/count-.009
        section = samples[4*i:4*i+7]
        high = float(section.max())+.352
        low = float(section.min())-.095
        plinth(face, left, right, low, high, tint(stone, .84), .15)
        face.ledge(left, right, high-.068, high-.024, .159, tint(stone, .55), inset=-.159, back=True)
        face.ledge(left, right, high-.033, high+.021, .173, cap, inset=-.173, back=True)
        face.ledge(left+.041, right-.041, high+.019, high+.027, .128, '483927', inset=-.128)
        joints = np.linspace(left, right, max(3, round((right-left)/.49)+1))
        for a, b in zip(joints, joints[1:]):
            block = tint(stone, rng.uniform(.82, 1.02))
            face.panel(a+.007, b-.007, high-.318, high-.068, .155, block, bottom=tint(block, .75))
        for u in np.linspace(left+.161, right-.161, max(4, round((right-left)/.178))):
            u += rng.uniform(-.019, .019)
            foot = high+.025
            rise = rng.uniform(.172, .321)
            for k in range(8):
                angle = math.tau*k/8 + rng.uniform(-.24, .24)
                x, z = math.cos(angle), math.sin(angle)
                p = face.at(u, foot, 0)
                q = face.at(u+.083*x+.057*z, foot+.59*rise, .087*z-.057*x)
                r = face.at(u+.137*x, foot+rise*rng.uniform(.61, .92), .112*z)
                s = face.at(u+.083*x-.057*z, foot+.64*rise, .087*z+.057*x)
                leaf = rng.choice(('63803f', '557934', '8d9b4a', '31552f'))
                face.lime.face((p, q, r), tint(leaf, .87))
                face.lime.face((p, r, s), leaf)
            if rng.random() > .26:
                y = foot+rise*.88
                for k in range(6):
                    a = math.tau*k/6
                    x, z = math.sin(a), math.cos(a)
                    color = tint(pigment, rng.uniform(.84, 1.18))
                    p = face.at(u, y+.04, 0)
                    q = face.at(u+.058*x-.035*z, y+.022, .058*z+.035*x)
                    r = face.at(u+.068*x, y-.014, .068*z)
                    s = face.at(u+.058*x+.035*z, y+.022, .058*z-.035*x)
                    face.lime.face((p, r, q), color)
                    face.lime.face((p, s, r), color)


def frontage(face, run, posts, samples):
    stone, cap, frame, style = FINISHES[run.style % len(FINISHES)]
    rng = random.Random(run.style)
    if run.bed:
        planting(face, run, samples.reshape(-1, 3), rng, stone, cap)
        return
    mortar = tint(stone, .62)
    base = rng.uniform(.23, .37) if style != 'rail' else .42
    height = rng.uniform(.72, .885) if style != 'rail' else .605
    caps = []
    samples = samples.reshape(-1, 3)
    for i, (u, v) in enumerate(zip(posts, posts[1:])):
        panel = samples[4*i+1:4*i+6]
        high, low = float(panel.max())+base, float(panel.min())-.09
        left, right = u+.143, v-.143
        # Individual courses step uphill. A darker bed line sits under the
        # slightly wider coping and cast shadows belong to the runtime sun.
        plinth(face, left, right, low, high, stone, .106)
        face.ledge(left, right, high-.028, high+.012, .117, mortar, inset=-.117, back=True, close=False)
        face.ledge(left, right, high+.01, high+.075, .135, cap, inset=-.135, back=True, close=False)
        if run.style % 3 != 1:
            count = max(2, round((right-left)/.49))
            for row in range(2):
                y = high-.028-.162*(row+1)
                shift = (right-left)*.5/count if row else 0
                for j in range(count+row):
                    a = max(left, left+(right-left)*j/count-shift)
                    b = min(right, left+(right-left)*(j+1)/count-shift)
                    block = tint(stone, rng.uniform(.8, 1.04))
                    face.panel(a+.006, b-.006, y+.011, y+.162, .112, block,
                               bottom=tint(block, .89))
        infill(face, left, right, high+.075, height, frame, style, rng)
        caps.append(high+.075+height+.082)
    for i, u in enumerate(posts):
        y = float(samples[4*i:4*i+3].min())-.09
        top = max(caps[max(i-1, 0):i+1])
        box = run.mailbox is not None and i == run.mailbox*(len(posts)-1)
        pier(face, u, y, top, stone, cap, frame, box)


def meshes(runs, grid, ground):
    groups = defaultdict(lambda: defaultdict(Batch))
    for r, (posts, span) in zip(runs, grid):
        zone = int(r.station//95)
        wall = Wall(r.a, r.b, groups[zone])
        frontage(wall, r, posts, ground[span])
    result = []
    for zone, materials in sorted(groups.items()):
        record = materials[LIME].export((zone, 0), LIME)
        record['name'] = f'Pod Děvínem garden {zone}'
        result.append(record)
    return result


def check_ground(boxes, sites, samples):
    """Read-only check of the installed driving surface and box registration."""
    if boxes != layer('garden-collisions'):
        raise ValueError('Garden placement has changed. Rebuild gardens and street.')
    faces = []
    with gzip.open(RES/'Ground.bytes') as f:
        magic, count, obstacle_count = struct.unpack('<4sII', f.read(12))
        if magic != b'PG01':
            raise ValueError('Unknown ground format')
        for _ in range(count):
            kind, n = struct.unpack('<BI', f.read(5))
            block = f.read(n*36)
            if kind == 3:
                faces.append(np.frombuffer(block, '<f4').reshape(n, 3, 3))
        packed = np.frombuffer(f.read(), '<f4').reshape(obstacle_count, 5)
    expected = Counter(map(tuple, np.asarray(boxes, '<f4')))
    actual = Counter(map(tuple, packed))
    if expected - actual:
        raise ValueError('Rebuild the street to include garden collisions')
    mesh = np.vstack(faces).astype(float)
    i, y, _, _ = surface_samples(sites, mesh[:, :, [0, 2]], mesh[:, :, 1])
    delta = np.max(np.abs(samples[i]-y))
    if delta > .001:
        raise ValueError('Garden levels differ from the installed grass')
    print(f'Checked {len(boxes)} garden boxes, {len(sites)} support samples, max error {delta:.6f} m')


def build(resources, data, verify_ground=False):
    runs, soil, route = layout()
    grid, sites = supports(runs)
    samples = heights(soil, route, sites)
    boxes = [r.box() for r in runs]
    if verify_ground:
        check_ground(boxes, sites, samples)
        return
    batches = meshes(runs, grid, samples)
    shells = sh.union_all(rectangles(boxes)).buffer(.001)
    sh.prepare(shells)
    for batch in batches:
        vertices = batch['positions']
        if not sh.contains_xy(shells, vertices[:, 0], vertices[:, 2]).all():
            raise ValueError('Garden mesh exceeds the collision footprints')
    write_pack(resources/PACK, batches)
    (data/COLLISIONS).write_text(json.dumps(boxes, separators=(',', ':'))+'\n', encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Compare the installed mesh and box file')
    mode.add_argument('--check-ground', action='store_true', help='Check PG01 after building the street')
    mode.add_argument('--pin-approaches', action='store_true',
                      help='Rewrite data/garden-approaches.json from the door bays at the current terrain')
    args = cli.parse_args()
    if args.pin_approaches:
        pin_plots()
    elif args.check:
        with TemporaryDirectory() as folder:
            path = Path(folder)
            build(path, path)
            for target in (RES/PACK, DATA/COLLISIONS):
                if (path/target.name).read_bytes() != target.read_bytes():
                    raise SystemExit(f'Garden bake differs for {target.name}')
                print(f'Matches {target.name}')
    else:
        build(RES, DATA, args.check_ground)
