"""Bake the Smíchov trees, grates, shrubs and ground cover. The source points are OpenStreetMap
contributors' work (ODbL), via Protomaps. See data/SURROUNDINGS.md for provenance.
Species, planting between recorded trees and all materials are procedural.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import argparse
import json
import sys
from math import cos, sin, sqrt, pi, tau, floor, hypot
import random
from pathlib import Path

import numpy as np
import shapely as sh

from geometry import DATA, RES, elevation, samples, write_pack
from surfaces import make_layers, CURB, layer, polygon, radlicka_apron, south_court_apron
from street import tiles, triangles


GRATE_HEIGHT = .012
HILL_CROWN_STATIONS = 2068., 2430.
HILL_CROWN_DISTANCE = 95.
SURROUND = DATA / 'trees-surround.json'
CITY_TREES = Path(__file__).parent / 'CityTrees/placements.csv'
# Evergreen forms from the surround pass. Spruce is the original narrow form.
EVERGREEN = ('spruce', 'pine', 'cedar')
STREET_REACH = 150.
# New trunks closer to the driven route than this are drawn but add no collision box, so the
# hill-frontage, gate and garden layers that are fitted to the existing boxes stay valid.
SOFT_REACH = 80.
# SouthGardens/context.py AREA. Its garden packs forbid foreign geometry, so the surround pass leaves
# this box (plus a margin for crowns) as it was.
RESERVED = (-45., -2135., 65., -1976.)
RESERVED_MARGIN = 10.
# Raised from 450,000 to 485,000 for the surround planting, then to 570,000 for the city trees
# (477,913 before, 562,517 after; a design choice, not a measured limit).
BUDGET = 570000


@dataclass
class Plant:
    x: float
    z: float
    distance: float
    station: float
    species: str
    zone: str
    height: float
    width: float
    radius: float
    tier: int
    seed: int
    y: float = 0
    slope_x: float = 0
    slope_z: float = 0
    grate: tuple | None = None
    solid: bool = True


class TreeGrid:
    """Reject closely spaced trunks before generating any triangles."""
    def __init__(self):
        self.bins = defaultdict(list)

    def place(self, x, z, spacing):
        i, j = floor(x / 8), floor(z / 8)
        for u in range(i - 1, i + 2):
            for v in range(j - 1, j + 2):
                for a, b, d in self.bins.get((u, v), ()):
                    if hypot(x - a, z - b) < (spacing + d) * .5:
                        return False
        self.bins[i, j].append((x, z, spacing))
        return True


# Average *candidate* spacing area in square metres before rejecting overlaps.
# Grass within a residential block is mostly kept open. Dense scrub and forest
# have a middle layer of lower branches and understorey.
DENSITIES = {
    'forest': (32, 85), 'park': (70, 165), 'scrub': (155, 32),
    'garden': (106, 52), 'grass': (195, 205), 'meadow': (245, 300),
    'grassland': (275, 93), 'allotments': (141, 54),
    'village_green': (102, 91), 'residential': (246, 165),
    'verge': (1150, 425),
}


def surround_planting(plants, grid, safe, structures, walls, path, no_fill, valid, blocked):
    """Greenery for Pod Závěrkou and Na Konvářce, from data/trees-surround.json.

    Runs after every seeded pass with its own random sequence, so no earlier
    plant moves. Four things happen, all labelled in the zone name:
      evergreen  dark crowns seen in the leaf-off March 2025 orthophoto. Position and crown
                 size are observed. The form (spruce, pine, cedar) and the height are design.
      garden     existing generated trees within 45 m of either street turn into pine, cedar
                 or spruce in the proportions the photos suggest (design, no positions seen).
      edge       trees inside OSM scrub, wood and forest polygons within 150 m of the streets
                 that the land-cover pass did not seed (outside its 140 m corridor or
                 mapped with a different outline). Species by design.
      birch      one weeping birch beside Na Konvářce 20, placed by design.
    """
    data = json.loads(SURROUND.read_text(encoding='utf-8'))
    ways = {k: sh.LineString(v) for k, v in data['streets'].items()}
    streets = sh.union_all(list(ways.values()))
    sh.prepare(streets)
    rng = random.Random(220819)
    boxes = []
    for fixed in ('garden-collisions', 'fixture-collisions'):
        for x, z, w, d, yaw in layer(fixed):
            sn, cs = sin(yaw*pi/180), cos(yaw*pi/180)
            boxes.append(sh.Polygon([(x+i*cs+j*sn, z-i*sn+j*cs) for i, j in [(-w,-d),(w,-d),(w,d),(-w,d)]]))
    solids = sh.union_all(boxes).buffer(.55, quad_segs=2)
    sh.prepare(solids)
    # Keep clear of the Na Konvářce gate, its garden path and sight lines (HillGates).
    from Konvarce.layer import rectangles
    gate = json.loads((Path(__file__).parent / 'HillGates/cluster.json').read_text(encoding='utf-8'))
    gate_zone = sh.union(sh.union_all(rectangles(gate['solid'])),
                         sh.LineString(gate['garden_path_xz'])).convex_hull.buffer(7.)
    hold = sh.union(sh.box(*RESERVED).buffer(RESERVED_MARGIN), gate_zone)
    clear = sh.union(path.buffer(4.9), hold)
    sh.prepare(clear)
    clear_reserved = hold
    sh.prepare(clear_reserved)

    def free(x, z):
        # Stay 4.9 m from the route line, like the seeded trees (4.77 m minimum).
        return (safe(x, z) and not sh.intersects_xy(solids, x, z)
                and not sh.intersects_xy(clear, x, z))

    def route_gap(p):
        return path.distance(sh.Point(p.x, p.z))

    def wall_gap(x, z):
        point = sh.Point(x, z)
        return structures[walls.nearest(point)].distance(point)

    def reshape(p, species, crown, wall, tall=None):
        """Size an evergreen from its crown radius `crown` (m)."""
        if species == 'pine':
            height, width = tall or min(17., max(9., crown*4.4)), crown*.85
        elif species == 'cedar':
            height, width = tall or min(15., max(8., crown*3.4)), crown*.92
        else:
            height, width = tall or min(13., max(6., crown*3.6)), crown*.80
        width = min(width, .82*wall, 5.25)
        height = max(min(height, width*7.5), 4.2)
        p.species, p.height, p.width = species, float(height), float(width)
        # Full detail stays with the driven route. Near either street a
        # medium crown is enough, which keeps the triangle budget in check.
        route = path.distance(sh.Point(p.x, p.z))
        p.distance = float(route)
        p.tier = 2 if route < 12 else 1 if route < 53 or streets.distance(sh.Point(p.x, p.z)) < 22 else 0
        if species == 'spruce' and crown < 2.1 and p.tier == 2:
            p.tier = 1

    def evergreen_for(crown):
        pick = rng.random()
        if crown < 2.0:
            return 'spruce'
        if crown < 3.0:
            return 'pine' if pick < .75 else 'spruce'
        return 'cedar' if pick < .5 else 'pine'

    # 1. Observed crowns. Convert a generated tree already under the crown,
    # otherwise plant a new one on the nearest free spot.
    trees = [p for p in plants if p.radius and p.zone != 'mapped']
    tree_points = sh.points([(p.x, p.z) for p in trees])
    index = sh.STRtree(tree_points)
    converted, added, dropped = 0, 0, 0
    taken = set()
    for crown in sorted(data['crowns'], key=lambda c: -c['radius']):
        radius = min(crown['radius'], 4.)
        x, z = crown['east'], crown['north']
        species = evergreen_for(radius)
        if sh.intersects_xy(clear_reserved, x, z):
            dropped += 1
            continue
        near = [i for i in index.query(sh.Point(x, z).buffer(2.4)) if i not in taken]
        if near:
            i = min(near, key=lambda i: hypot(trees[i].x-x, trees[i].z-z))
            taken.add(i)
            p = trees[i]
            reshape(p, species, radius, wall_gap(p.x, p.z))
            p.zone = 'evergreen'
            converted += 1
            continue
        for n in range(11):
            dx, dz = (0., 0.) if n == 0 else (.25*n*cos(tau*n*.382), .25*n*sin(tau*n*.382))
            if free(x+dx, z+dz) and grid.place(x+dx, z+dz, max(2.8, 1.3*radius)):
                break
        else:
            dropped += 1
            continue
        x, z = x+dx, z+dz
        p = Plant(float(x), float(z), 0., float(path.project(sh.Point(x, z))), 'spruce',
                  'evergreen', 6., 1., min(.30, max(.12, radius*.09)), 0, rng.getrandbits(32))
        reshape(p, species, radius, wall_gap(x, z))
        p.radius = min(.30, max(.12, p.height*rng.uniform(.016, .024)))
        p.solid = route_gap(p) >= SOFT_REACH
        plants.append(p)
        added += 1

    # 2. Gardens near the streets lean to conifers. Heights and widths
    # follow the shared tree rules, the trunk and its collision box stay.
    mixed = 0
    for p in trees:
        if p.zone in ('evergreen', 'mapped'):
            continue
        d = streets.distance(sh.Point(p.x, p.z))
        if d > 45 or p.species in ('pine', 'cedar') or sh.intersects_xy(clear_reserved, p.x, p.z):
            continue
        pick = rng.random()
        if p.species == 'spruce':
            species = 'cedar' if pick < .30 else 'pine' if pick < .70 else 'spruce'
        else:
            species = 'pine' if pick < .13 else 'cedar' if pick < .19 else 'spruce' if pick < .28 else None
        if species and species != p.species:
            crown = max(p.width, 1.6) / (.85 if species == 'pine' else .92 if species == 'cedar' else .80)
            reshape(p, species, min(crown, 3.6), wall_gap(p.x, p.z))
            p.zone = 'garden'
            mixed += 1

    # 3. Scrub and woodland past the seeded corridor.
    shape = sh.union_all([sh.Polygon(a['outline']) for a in data['areas']
                          if a['kind'] != 'forest' or a['id'] != '25540210'])
    shape = sh.intersection_all([shape, streets.buffer(STREET_REACH), valid])
    shape = shape.difference(no_fill)
    sh.prepare(shape)
    extra = {'scrub': 0, 'wood': 0, 'forest': 0}
    kinds = {}
    for a in data['areas']:
        kinds.update({a['id']: a['kind']})
    pieces = {a['id']: sh.Polygon(a['outline']).buffer(0) for a in data['areas']}
    xmin, zmin, xmax, zmax = shape.bounds
    pts = np.random.default_rng(7720).uniform([xmin, zmin], [xmax, zmax],
                                              (int((xmax-xmin)*(zmax-zmin)/14), 2))
    inside = sh.contains_xy(shape, pts[:, 0], pts[:, 1])
    for x, z in pts[inside]:
        kind = next((kinds[i] for i, g in pieces.items() if sh.contains_xy(g, x, z)), None)
        if kind is None:
            continue
        wood = kind in ('wood', 'forest')
        # Same candidate rates as the land-cover pass for forest. Scrub is
        # denser here than its generic setting because the slopes are overgrown.
        if rng.random() > (1/32. if wood else 1/62.) * 14.:
            continue
        spacing = 4.1 if wood else 4.6
        if not (free(x, z) and grid.place(x, z, spacing)):
            continue
        chance = rng.random()
        needle = .22 if wood else .26
        species = 'spruce' if chance < needle*.62 else 'pine' if chance < needle else 'acacia' if chance < .53 else 'linden'
        height = rng.uniform(9.4, 17.8) if wood else rng.uniform(5.2, 10.2)
        wall = wall_gap(x, z)
        width = height*(rng.uniform(.14, .21) if species == 'spruce' else rng.uniform(.16, .24) if species == 'pine'
                        else rng.uniform(.246, .355))
        if species in EVERGREEN:
            height *= 1.14
        width = min(width, .82*wall, 5.25)
        height = min(height, width*(7.5 if species in EVERGREEN else 4.7))
        if height < 4.2:
            continue
        radius = min(.30, max(.096, height*rng.uniform(.014, .022)))
        distance = float(path.distance(sh.Point(x, z)))
        plants.append(Plant(float(x), float(z), distance, float(path.project(sh.Point(x, z))), species,
                            'edge-'+kind, float(height), float(width), radius, 0, rng.getrandbits(32),
                            solid=distance >= SOFT_REACH))
        extra[kind] += 1

    # 4. One weeping birch beside Na Konvářce 20, on the side away from the street.
    birch = 0
    for anchor in data['anchors']:
        origin = sh.Point(anchor['east'], anchor['north'])
        house = structures[walls.nearest(origin)]
        best = None
        for gap in (3.2, 4.0, 5.0):
            ring = house.buffer(gap, quad_segs=8).exterior
            for n in range(120):
                x, z = sh.get_coordinates(ring.interpolate(n/120, normalized=True))[0]
                point = sh.Point(x, z)
                if not free(x, z):
                    continue
                # Away from the street, where the garden is.
                score = streets.distance(point) - gap
                if best is None or score > best[0]:
                    best = score, x, z
        if best and grid.place(best[1], best[2], 3.6):
            _, x, z = best
            p = Plant(float(x), float(z), float(path.distance(sh.Point(x, z))),
                      float(path.project(sh.Point(x, z))), 'birch', 'birch', 8.4, 3.0, .12, 2, rng.getrandbits(32))
            p.tier = 2
            p.solid = route_gap(p) >= SOFT_REACH
            plants.append(p)
            birch += 1
    print(f'Surround planting: {converted} observed crowns on existing trees, {added} new, '
          f'{dropped} not placeable; {mixed} garden trees re-formed; edge trees {extra}; weeping birch {birch}',
          flush=True)


def city_planting(plants, path, structures, walls):
    """Trees at the City of Prague greenery points (CityTrees/placements.csv, © IPR Praha, CC BY).

    Runs after every other pass, so no seeded plant moves. The data gives a position only: species
    and size are design, drawn from a separate sequence with the ranges `add()` uses for ordinary
    trees. A procedural trunk listed in `drop_procedural_trunks` is the same tree as an IPR point
    and is removed. OSM (mapped) trees are never removed.
    """
    import csv
    with open(CITY_TREES, encoding='utf-8') as fp:
        rows = [r for r in csv.DictReader(fp) if r['status'] == 'placed']
    drop = {tuple(round(float(v), 3) for v in item.split(','))
            for r in rows for item in r['drop_procedural_trunks'].split(';') if item}
    before = len(plants)
    plants[:] = [p for p in plants
                 if not (p.radius and p.zone != 'mapped' and p.solid and (round(p.x, 3), round(p.z, 3)) in drop)]
    dropped = before - len(plants)
    if dropped != len(drop):
        raise ValueError(f'{len(drop)} procedural trunks listed, {dropped} found. Rerun CityTrees/citytrees.py')
    rng = random.Random(411022)
    for r in rows:
        x, z = float(r['x']), float(r['z'])
        pos = sh.Point(x, z)
        distance = path.distance(pos)
        wall = structures[walls.nearest(pos)].distance(pos)
        species = 'acacia' if rng.random() < .53 else 'linden'
        height = rng.uniform(6.6, 12.6)
        width = min(height * rng.uniform(.246, .355), .82 * wall, 5.25)
        height = min(height, width * 4.7)
        radius = min(.30, max(.096, height * rng.uniform(.014, .022)))
        p = Plant(x, z, distance, float(path.project(pos)), species, 'city', height, width, radius,
                  2 if distance < 20 else 1 if distance < 53 else 0, rng.getrandbits(32))
        # Like the surround pass: near the route a trunk is drawn but adds no collision box.
        p.solid = distance >= SOFT_REACH
        plants.append(p)
    print(f'City trees: {len(rows)} planted, {dropped} procedural trunks removed', flush=True)


def siting(surround=True, city=True):
    # Keep the original corridor inputs to the seeded planting sequence.
    # The terminal and southern extension have their own planting pass.
    layers = make_layers(include_extensions=False)
    path = sh.LineString(samples()[:, [1, 3]])
    furniture = layer('furniture')
    mapped = [p for p in furniture if p['kind'] == 'tree']
    structures = [polygon(p) for p in layer('buildings') + layer('parts')]
    walls = sh.STRtree(structures)
    fixtures = sh.MultiPoint([(p['x'], p['z']) for p in furniture if p['kind'] != 'tree'])
    blocked = [layers['road'].buffer(.38, quad_segs=3), layers['gravel'].buffer(.32),
               sh.union_all(structures).buffer(1.1, quad_segs=3), fixtures.buffer(1., quad_segs=4),
               path.buffer(3.9)]
    valid = sh.union(layers['sidewalk'], layers['grass'])
    grass = layers['grass'].buffer(-.42, quad_segs=3)
    # Restrict scattering to the mapped corridor. Rail yards, sports grounds,
    # tram platforms and the entrance to Zlatý Anděl are deliberately kept clear.
    corridor = path.buffer(140, quad_segs=8)
    zones = defaultdict(list)
    for region in layer('landuse'):
        zones[region['kind']].append(polygon(region))
    no_fill = sh.union_all([p for k in ('platform', 'playground', 'railway', 'commercial',
                                         'pedestrian', 'industrial', 'school') for p in zones[k]])
    for geometry in [*blocked, valid, grass, corridor, no_fill]:
        sh.prepare(geometry)

    def safe(x, z):
        return sh.contains_xy(valid, x, z) and not any(sh.intersects_xy(p, x, z) for p in blocked)

    grid = TreeGrid()
    rng = random.Random(490620)
    plants = []
    moves = []
    missed = []

    def add(x, z, zone, shrub=False):
        pos = sh.Point(x, z)
        distance = path.distance(pos)
        station = path.project(pos)
        wall = structures[walls.nearest(pos)].distance(pos)
        if shrub:
            species = 'shrub'
            height = rng.uniform(.53, 1.8) * (1 if zone == 'scrub' else .80)
            width = min(height * rng.uniform(.72, 1.25), wall * .81)
            radius, tier = 0, int(distance < 38)
        else:
            wood = zone in ('forest', 'park')
            dense = zone in ('garden', 'scrub', 'allotments', 'residential')
            needle = .19 if wood else .24 if dense else 0
            chance = rng.random()
            species = 'spruce' if chance < needle else 'acacia' if chance < .53 else 'linden'
            if zone == 'mapped':
                # The aligned trees in front of the shops have high crowns and
                # narrow trunks. Their species and age are estimates.
                species = 'linden' if station < 270 or rng.random() < .72 else 'acacia'
                height = rng.uniform(7.5, 11.7)
            elif wood:
                height = rng.uniform(9.4, 17.8)
            else:
                height = rng.uniform(5.2, 10.2) if dense else rng.uniform(6.6, 12.6)
            if species == 'spruce':
                height *= 1.14
            width = height * (rng.uniform(.14, .21) if species == 'spruce' else rng.uniform(.246, .355))
            width = min(width, .82 * wall, 2.85 if zone == 'mapped' else 5.25)
            height = min(height, width * (7.5 if species == 'spruce' else 4.7))
            if height < 4.2:
                return
            radius = min(.30, max(.096, height * rng.uniform(.014, .022)))
            tier = 2 if distance < 20 else 1 if distance < 53 else 0
        plants.append(Plant(float(x), float(z), distance, station, species, zone,
                            height, width, radius, tier, rng.getrandbits(32)))

    def shifts():
        yield 0., 0.
        for n in range(1, 10):
            for j in range(16):
                yield .2*n*cos(tau*j/16), .2*n*sin(tau*j/16)

    # Guard the modelled road first. The carriageway widths are approximated,
    # so a few mapped points sit in the asphalt. Move an affected point only
    # onto a safe verge nearby, otherwise leave it out.
    for p in mapped:
        for dx, dz in shifts():
            x, z = p['x'] + dx, p['z'] + dz
            if safe(x, z) and grid.place(x, z, 1.95):
                add(x, z, 'mapped')
                moves.append(hypot(dx, dz))
                break
        else:
            missed.append(p['id'])

    # Seed points without a visible grid. Ground cover comes from the tiles.
    # A planting candidate never uses the roadway or a walking surface.
    random_points = np.random.default_rng(374221)
    xmin, zmin, xmax, zmax = corridor.bounds
    area = (xmax - xmin) * (zmax - zmin)
    count = int(area / 14)
    x, z = random_points.uniform([xmin, zmin], [xmax, zmax], (count, 2)).T
    free = sh.contains_xy(corridor, x, z) & sh.contains_xy(grass, x, z) & ~sh.intersects_xy(no_fill, x, z)
    for mask in blocked:
        free &= ~sh.intersects_xy(mask, x, z)
    x, z = x[free], z[free]
    names = np.full(len(x), 'verge', dtype='U18')
    for zone in reversed(DENSITIES):
        if not zones[zone]:
            continue
        shape = sh.union_all(zones[zone])
        sh.prepare(shape)
        names[sh.contains_xy(shape, x, z)] = zone
    probability = random_points.random(len(x))
    for shrub in (False, True):
        for cx, cz, key, probability_value in zip(x, z, names, probability):
            zone = str(key)
            tree_density, shrub_density = DENSITIES[zone]
            t = area / (tree_density * count)
            if shrub:
                if not t < probability_value <= t + area / (shrub_density * count):
                    continue
                if grid.place(cx, cz, 1.3):
                    add(cx, cz, zone, True)
            elif probability_value <= t:
                spacing = 4.1 if zone == 'forest' else 4.9 if zone in ('park', 'scrub') else 5.7
                if grid.place(cx, cz, spacing):
                    add(cx, cz, zone)
    hedge_rows(plants, grid, layers, path, walls, blocked, no_fill)
    ground_cover(plants,layers,path,blocked,no_fill)
    # Two tufts under the machines' pavement. Keep the seed sequence for
    # every other root, including the mapped trees and their contacts.
    pad = radlicka_apron().buffer(.25)
    plants = [p for p in plants if p.species != 'grass' or not sh.intersects_xy(pad, p.x, p.z)]
    # Keep the original seed sequence and both trees in the court. Low plants
    # immediately outside the new kerb can also spread into the paved bays.
    court = south_court_apron().buffer(.20)
    plants = [p for p in plants if p.radius or not sh.intersects_xy(court, p.x, p.z)]
    # The Na Konvářce wall replaces a generic hedge. Clear through the open
    # gate too, after all seeded placements, keeping every trunk and grate.
    from Konvarce.layer import rectangles
    gate = Path(__file__).parent / 'HillGates/cluster.json'
    solids = json.loads(gate.read_text(encoding='utf-8'))['solid']
    frontage = sh.union_all(rectangles(solids)).convex_hull.buffer(.06)
    plants = [p for p in plants if p.radius or not sh.intersects_xy(frontage, p.x, p.z)]
    if surround:
        surround_planting(plants, grid, safe, structures, walls, path, no_fill, valid, blocked)
    if city:
        city_planting(plants, path, structures, walls)
    ground_roots(plants, make_layers(), path)
    if sum(p.zone == 'mapped' for p in plants) != len(moves):
        raise ValueError('Mapped point lost')
    print(f'Mapped {len(mapped)}, exact {moves.count(0)}, nudged {len(moves) - moves.count(0)}, '
          f'largest displacement {max(moves):.2f} m, omitted {missed}', flush=True)
    print('Species', dict(Counter(p.species for p in plants)))
    print('Trees by distance tier', dict(Counter(p.tier for p in plants if p.radius)))
    print('Hedge plants', sum(p.zone == 'hedge' for p in plants))
    print('Trees by land cover', dict(Counter(p.zone for p in plants if p.radius)))
    return plants


def hedge_rows(plants, grid, layers, path, walls, blocked, no_fill):
    """Short runs of shrubs along residential lawns, clear of driveways.

    Sample the inward grass contour. The same polygon contains gaps cut
    for each door, garage and path. Vary hedge height by nearby house.
    """
    rings = sh.get_rings(sh.get_parts(layers['grass'].buffer(-.89, quad_segs=3)))
    positions = []
    for ring in rings:
        if ring.length < 4 or path.distance(ring) > 27:
            continue
        coords = sh.get_coordinates(ring)
        delta = np.diff(coords, axis=0)
        along = np.r_[0, np.cumsum(np.hypot(*delta.T))]
        interval = np.arange(.45, along[-1]-.31, .79)
        positions.append(np.array([np.interp(interval, along, u) for u in coords.T]))
    if not positions:
        return
    x, z = np.hstack(positions)
    band = path.buffer(27)
    sh.prepare(band)
    free = sh.contains_xy(band,x,z) & ~sh.intersects_xy(no_fill,x,z)
    for mask in blocked:
        free &= ~sh.intersects_xy(mask,x,z)
    points = sh.points(x[free], z[free])
    nearest = walls.nearest(points)
    setbacks = sh.distance(walls.geometries[nearest], points)
    along = sh.line_locate_point(path, points)
    for point, owner, setback, station in zip(points, nearest, setbacks, along):
        if station < 640 or setback > 11.2:
            continue
        x, z = point.x, point.y
        # Leave some gardens unenclosed. Gaps follow the paving and a slow
        # spatial variation so a single yard does not get a continuous wall.
        phase = int(owner)*2.399963
        if sin(phase) < -.27 or sin(.45*x+.46*z+phase) < -.55:
            continue
        if not grid.place(x,z,.62):
            continue
        height = .93 + .22*cos(phase) + .075*sin(1.02*z-1.6*x)
        width = .77 + .05*sin(x+z)
        seed = (round(x*100)*61343 + round(z*100)*35971) & 0xffffffff
        plants.append(Plant(x,z,path.distance(point),float(station),'shrub','hedge',
                            height,width,0,1,seed))


def ground_cover(plants, layers, path, blocked, no_fill):
    """Small groups of grasses and flowering herbs along the residential climb.

    Use a separate sequence after all trees and hedges are placed. Reject
    whole tufts near a paved edge or structure. No added collision geometry.
    """
    rng = np.random.default_rng(29566)
    groups, count = 6400, 8
    s = rng.uniform(0,path.length,groups)
    def along(offset):
        return sh.get_coordinates(sh.line_interpolate_point(path,np.clip(s+offset,0,path.length)))
    tangent = along(.5)-along(-.5)
    normal = tangent[:,[1,0]]*[-1,1]/np.linalg.norm(tangent,axis=1,keepdims=True)
    d = rng.uniform(4.1,21,groups)*rng.choice([-1,1],groups)
    origin = along(0)+normal*d[:,None]
    # Some patches grow together into a low cushion. Others feather out.
    radius = rng.uniform(.22,1.22,(groups,1,1))
    scatter = origin[:,None,:]+rng.normal(size=(groups,count,2))*radius
    x, z = scatter.reshape(-1,2).T
    meadow = layers['grass'].buffer(-.29,quad_segs=3)
    sh.prepare(meadow)
    free = sh.contains_xy(meadow,x,z) & ~sh.intersects_xy(no_fill,x,z)
    for mask in blocked:
        free &= ~sh.intersects_xy(mask,x,z)
    height = rng.uniform(.11,.29,groups)
    bloom = rng.random(groups)<.15
    for k in np.flatnonzero(free):
        i = k//count
        flowers = bloom[i] and rng.random() < .51
        h = height[i]*rng.uniform(.69,1.12)* (1.23 if flowers else 1.)
        w = min(.57,h*rng.uniform(1.82,2.48))
        plants.append(Plant(float(x[k]),float(z[k]),abs(d[i]),float(s[i]),'grass',
                            'flowers' if flowers else 'tuft',float(h),float(w),0,0,
                            int(rng.integers(2**32))))
    print(f'Verge tufts {free.sum()}, with flowers {sum(p.zone == "flowers" for p in plants)}')


def ground_roots(plants, layers, path):
    """Anchor roots to each rendered triangle on the graded hillside.

    Sampling the source height field alone can leave a shrub hovering between
    the six-metre grid vertices. Repeat the two relevant triangulations from
    street.py here so this bake can run before Ground.bytes is assembled.
    """
    faces = []
    for tile in tiles():
        near = sh.distance(path, sh.box(*tile)) < 170
        for key in ('sidewalk', 'grass'):
            xz = triangles(layers[key], tile, near)
            if xz is not None:
                faces.append(xz)
    xz = np.vstack(faces).astype(float)
    i, y, slope_x, slope_z = surface_samples([(p.x,p.z) for p in plants], xz)
    for k, height, gx, gz in zip(i, y, slope_x, slope_z):
        plants[k].y = float(height)
        plants[k].slope_x = float(gx)
        plants[k].slope_z = float(gz)
    tree_pits(plants,layers,xz)


def tree_pits(plants, layers, xz):
    """Only fit grates where the swept rim stays fully on the pavement.

    Clip each one to the grade triangles so the iron does not float on the
    downhill side of a street. The original collision surface is unchanged.
    """
    paving = layers['sidewalk']
    edge = paving.boundary
    trees, disks = [], []
    for p in plants:
        if p.zone != 'mapped' or not sh.contains_xy(paving,p.x,p.z):
            continue
        root = sh.Point(p.x,p.z)
        radius = min(.89,edge.distance(root)-.045)
        if radius < max(.52,3*p.radius):
            continue
        p.grate = (radius,[])
        trees.append(p)
        disks.append(root.buffer(radius,quad_segs=(4,6,10)[p.tier]))
    if not trees:
        return
    terrain = sh.STRtree(sh.polygons(xz))
    i, j = terrain.query(disks, predicate='intersects')
    pieces = sh.intersection(np.asarray(disks)[i], terrain.geometries[j])
    y = (elevation(xz[j,:,0],xz[j,:,1])+CURB).astype('<f4').astype(float)
    for k, tri, h, face in zip(i,xz[j],y,pieces):
        if face.area < 1e-7:
            continue
        # Convex clip, clockwise in XZ. Sample before rounding the shared
        # seams to float so adjacent triangles meet without hairline gaps.
        outline = sh.get_coordinates(sh.orient_polygons(face,exterior_cw=True))
        slope = np.linalg.solve(tri[1:]-tri[0],h[1:]-h[0])
        top = h[0]+(outline-tri[0])@slope+GRATE_HEIGHT
        points = np.column_stack((outline[:,0],top,outline[:,1])).astype('<f4')
        middle = (outline[1:]+outline[:-1])*.5
        rim = sh.distance(disks[k].boundary,sh.points(middle)) < 1e-6
        trees[k].grate[1].append((points.tolist(),rim))
    print(f'Cast iron tree grates {len(trees)}')


def surface_samples(points, xz, heights=None):
    index = sh.STRtree(sh.polygons(xz))
    coords = np.asarray(points,dtype='<f4').astype(float)
    i, j = index.query(sh.points(coords), predicate='intersects')
    if len(np.unique(i)) != len(points):
        raise ValueError('Sample outside the rendered ground')
    tri = xz[j]
    if heights is None:
        h = (elevation(tri[:,:,0],tri[:,:,1])+CURB).astype('<f4').astype(float)
    else:
        h = heights[j]
    x, z = (coords[i]-tri[:,0]).T
    ax, az = (tri[:,1]-tri[:,0]).T
    bx, bz = (tri[:,2]-tri[:,0]).T
    ay, by = h[:,1]-h[:,0], h[:,2]-h[:,0]
    det = ax*bz - az*bx
    slope_x = (ay*bz-az*by)/det
    slope_z = (ax*by-ay*bx)/det
    y = h[:,0] + x*slope_x + z*slope_z
    if not np.all(np.isfinite(y)):
        raise ValueError('Invalid surface height')
    return i, y, slope_x, slope_z


def trunk_boxes(plants):
    trunks = [[round(p.x, 3), round(p.z, 3), round(p.radius, 4), round(p.radius, 4), 0]
              for p in plants if p.radius and p.solid]
    x, z, w, d, _ = np.asarray(trunks).T
    boxes = sh.box(x-w, z-d, x+w, z+d)
    layers = make_layers()
    path = sh.LineString(samples()[:, [1, 3]])
    clearance = np.min(sh.distance(boxes, path))
    if sh.intersects(layers['road'], boxes).any() or clearance < 3.5:
        raise ValueError('Trunk inside a road')
    walls = sh.union_all([polygon(p) for p in layer('buildings') + layer('parts')])
    if sh.intersects(walls, boxes).any():
        raise ValueError('Trunk inside a building')
    print(f'Minimum trunk clearance to route {clearance:.2f} m')
    return trunks


def check_ground(plants, trunks):
    """Verify the installed PG01 after the street and fixture passes."""
    import gzip
    import struct

    if layer('foliage-collisions') != trunks:
        raise ValueError('Trunk placements changed. Rebuild foliage, fixtures and street.')
    faces = []
    with gzip.open(RES/'Ground.bytes') as fp:
        magic, groups, count = struct.unpack('<4sII',fp.read(12))
        if magic != b'PG01':
            raise ValueError('Unexpected ground format')
        for _ in range(groups):
            surface, n = struct.unpack('<BI',fp.read(5))
            vertices = np.frombuffer(fp.read(n*36), dtype='<f4').reshape(n,3,3)
            if surface in (2,3):
                faces.append(vertices)
        obstacles = np.frombuffer(fp.read(),dtype='<f4').reshape(count,5)
    # Other producers can append obstacles after the tree layer.
    all_boxes = Counter(tuple(box) for box in obstacles)
    expected = Counter(tuple(box) for box in np.asarray(trunks,dtype='<f4'))
    if expected - all_boxes:
        raise ValueError('Ground.bytes is missing the current trunk boxes. Rebuild the street.')
    xyz = np.vstack(faces).astype(float)
    xz, h = xyz[:,:,[0,2]], xyz[:,:,1]
    i, y, _, _ = surface_samples([(p.x,p.z) for p in plants], xz, h)
    error = np.max(np.abs(np.array([p.y for p in plants])[i]-y))
    print(f'Checked {len(plants)} roots and {len(trunks)} boxes, maximum height error {error:.6f} m')
    if error > .001:
        raise ValueError('Plant root heights disagree with Ground.bytes')
    grates = np.asarray([v for p in plants if p.grate
                         for outline,_ in p.grate[1] for v in outline[:-1]])
    if len(grates):
        i, y, _, _ = surface_samples(grates[:,[0,2]],xz,h)
        error = np.max(np.abs(grates[i,1]-y-GRATE_HEIGHT))
        print(f'Checked {len(grates)} grate vertices, maximum height error {error:.6f} m')
        if error > .001:
            raise ValueError('Tree grates disagree with Ground.bytes')


def shade(rgb, value):
    return tuple(min(255, max(0, int(c * value))) for c in rgb)


class Sprays:
    """Paint individual leaves on branching stems in a 4 × 4 cutout sheet.
    Each cell has its own architecture, lighting variation and mip-safe inset.
    """
    def __init__(self, tile):
        from PIL import Image, ImageDraw
        self.tile = tile
        self.r = random.Random(8903 + 2027 * tile)
        self.image = Image.new('RGBA', (1408, 1408))
        self.draw = ImageDraw.Draw(self.image)

    @staticmethod
    def p(x, y):
        return 2*x + 192, 2*y + 192

    def twig(self, a, b, width, tint):
        self.draw.line([self.p(*a), self.p(*b)], tint, width=max(1, round(2*width)))

    def leaf(self, x, y, theta, length, tint, lime):
        """A folded heart-shaped leaf or one oval leaflet of black locust."""
        r = self.r
        dx, dy = cos(theta)*length, sin(theta)*length
        breadth = r.uniform(.26, .47) if lime else r.uniform(.18, .3)
        u, v = -dy*breadth, dx*breadth
        tip = r.uniform(-.3,.36)
        light = r.uniform(.76,1.26)
        # A few very bright leaf backs pick out the ends of the branches.
        if r.random() < .05:
            light *= 1.22
        def xy(t,k):
            return self.p(x+t*dx+k*u,y+t*dy+k*v)
        for sign in (-1,1):
            w = sign*r.uniform(.72,1.17)
            if lime:
                edge = [(0,0),(.03,.58*w),(.20,.91*w),(.37,w),(.53,.81*w),
                        (.66,.65*w),(.82,.30*w+.6*tip)]
            else:
                edge = [(0,0),(.17,.71*w),(.47,w),(.76,.91*w),(.92,.55*w)]
            points = [xy(*p) for p in edge]+[xy(1,tip)]
            self.draw.polygon(points,shade(tint,light*r.uniform(.77,1.16)))
        if length > 14:
            self.draw.line([xy(0,0),xy(.84,.84*tip)],shade(tint,light*1.29))

    def clump(self, ax, ay, x, y, radius, tint, lime, scale, flower):
        """Branchlets spread out from the supporting twig, with open gaps."""
        r = self.r
        # Bend back just before the tip so shoots have a little droop.
        for i in range(r.randint(6,10)):
            a = 2.399963*i + r.uniform(-.5,.5)
            reach = radius*r.uniform(.47,1.35)
            dx, dy = x+cos(a)*reach-ax, y+sin(a)*reach-ay
            theta = np.arctan2(dy,dx)
            elbow = ax+.55*dx, ay+.55*dy-.09*reach
            self.twig((ax,ay),elbow,1.45*scale,(88,84,47))
            self.twig(elbow,(ax+dx,ay+dy),1.*scale,(109,113,59))
            count = r.randint(6,10) if lime else r.randint(8,14)
            bright = r.uniform(.74,1.18)
            for j in range(count):
                # Lower, older leaves lie in the shade of the younger tip.
                t = 1.-.78*j/count
                px = ax+dx*t
                py = ay+dy*t-.36*reach*t*(1-t)
                face = 0 if j==0 else r.uniform(.72,1.75)*(1 if j%2 else -1)
                size = r.uniform(12,25) if lime else r.uniform(10,21)
                pigment = shade(tint,bright*(.76+.28*t))
                self.leaf(px,py,theta+face+.33*t*cos(theta+face),size*scale,pigment,lime)
            if flower and r.random() < .17:
                for j in range(17):
                    tx = ax+.84*dx+r.uniform(-4,4)
                    ty = ay+.84*dy+j*scale+r.uniform(-2,2)
                    w = scale*r.uniform(1.6,3.2)
                    self.draw.ellipse([self.p(tx-w,ty-w), self.p(tx+w,ty+w)],
                                      fill=shade((226,222,185),r.uniform(.70,1.12)))

    def broadleaf(self):
        r, tile = self.r, self.tile
        lime = tile in (0,1,4,5,12)
        shrub = tile in (12,13)
        whole = 4 <= tile < 8
        scale = .67 if whole else 1.12 if shrub else 1.
        color = (117,148,75) if lime else (137,157,87)
        if shrub:
            color = (90,126,69) if lime else (140,145,77)
        # An open fork, an arching outer branch and a complete tree have
        # different silhouettes. No opaque ellipse behind the leaf clusters.
        if shrub:
            arms = [(76,312),(102,185),(180,114),(260,133),(335,81),(406,208),(430,325)]
        elif whole:
            arms = [(83,319),(116,231),(179,156),(205,79),(271,63),
                    (343,103),(378,187),(450,246),(391,351)]
        elif tile % 2:
            arms = [(64,323),(126,194),(218,91),(260,168),(356,236),(423,285)]
        else:
            arms = [(64,238),(175,300),(186,145),(300,71),(357,172),(423,285)]
        tips = []
        for i,(tx,ty) in enumerate(arms):
            x = 256+(tx-256)*(.80 if shrub else .12 if whole else .05)
            y = 505-r.uniform(4,34) if shrub else 491.
            tx,ty = tx+r.uniform(-34,34),ty+r.uniform(-39,39)
            bend = r.uniform(-37,37)
            def point(t):
                return x+(tx-x)*t+bend*sin(pi*t), y+(ty-y)*t
            last = (x,y)
            count = 7 if whole else 5 if shrub else 4
            for j in range(count):
                t = .35 + .65*j/(count-1)
                new = point(t)
                self.twig(last,new,scale*(6.6-4.7*t),(92,82,60))
                spread = r.uniform(35,71)*(-1 if j%2 else 1)
                cx = new[0]+spread
                cy = new[1]-r.uniform(15,55)
                fork = cx-.28*spread,cy+r.uniform(10,26)
                self.twig(new,fork,scale*1.98,(105,96,63))
                depth = r.uniform(.82,1.17) - (cy-255)*.00115
                tips.append((depth,*fork,cx,cy,r.uniform(35,67)*scale))
                last = new
        for depth,ax,ay,x,y,radius in sorted(tips):
            self.clump(ax,ay,x,y,radius,shade(color,depth),lime,scale,tile in (3,7,13))

    def bough(self):
        """Lateral shoots with individual needles in an open, asymmetric comb."""
        r = self.r
        tint = (73,102,78) if self.tile == 8 else (86,116,83)
        lean = r.uniform(-26,26)
        def centre(t):
            return 256 + lean*sin(t*pi), 491-436*t
        for j in range(23):
            t = j/23
            self.twig(centre(t),centre(t+1/23),6-4*t,(88,76,55))
        tips = []
        for j in range(25):
            t = (j+1)/26
            sign = (-1)**j
            x, y = centre(t)
            span = r.uniform(104,218)*(1-.75*t)
            droop = r.uniform(25,116)
            last = x, y
            for k in range(1,11):
                v = k/10
                a,b = x+v*span*sign,y-droop*v-33*sin(v*pi)
                self.twig(last,(a,b),3-1.71*v,(87,90,65))
                last = a,b
                depth = r.uniform(.67,1.15)+.18*v
                dx = sign*r.uniform(16,65)
                dy = r.uniform(-66,49) if v<.79 else r.uniform(-39,-13)
                tips.append((depth,a,b,dx,dy))
        for depth,x,y,dx,dy in sorted(tips):
            for i in range(16):
                t = i/16
                a,b = x+dx*t,y+dy*t+12*sin(t*pi)
                color = shade(tint,depth*(.69+.48*t))
                for side in (-1,1):
                    theta = np.arctan2(dy+38*cos(t*pi),dx)+side*r.uniform(.41,1.39)
                    size = r.uniform(11,23)*(1.14-.43*t)
                    u,v = cos(theta),sin(theta)
                    self.draw.polygon([self.p(a-2*v,b+2*u),self.p(a+2*v,b-2*u),
                                       self.p(a+size*u,b+size*v)],shade(color,r.uniform(.78,1.32)))

    def spruce(self):
        r = self.r
        base = (69,103,63) if self.tile % 2 == 0 else (88,121,84)
        self.twig((256,30),(256,490),4,(87,74,58))
        count = 23
        for row in reversed(range(count)):
            v = row / count
            y = 40 + 365*v
            for sign in (-1,1):
                reach = (34 + 181*v) * r.uniform(.8,1.08)
                previous = (256,y)
                for i in range(1,25):
                    t = i/24
                    x = 256 + reach*sign*t
                    z = y + 250*t*(1.15-t)*r.uniform(.80,1.1)
                    self.twig(previous,(x,z),3*(1-t)+.9,(80,80,54))
                    previous = (x,z)
                    # Arching boughs carry little fans of downturned needles.
                    length = r.uniform(29,60)*(1-.45*t)
                    d = r.uniform(-.8, .97) * length
                    tint = shade(base, r.uniform(.62,1.17) + .21*t)
                    for k in range(12):
                        pos = k/11
                        tx, ty = x + sign*length*pos, z + d*pos - pos*pos*length*.37
                        extent = 8*(1.2-.5*pos)
                        tip = tx + sign * extent
                        for q in (-1,1):
                            self.draw.polygon([self.p(tx,ty),self.p(tx,ty+q*extent*.35),
                                               self.p(tip,ty+q*r.uniform(.4,1.25)*extent)],
                                              shade(tint,r.uniform(.79,1.42)))
        for k in range(5):
            self.twig((256,55),(256+r.uniform(-11,11),15),2,(115,147,72))

    def tuft(self):
        r = self.r
        meadow = self.tile == 15
        for i in range(340):
            x = r.gauss(256,79)
            y = r.uniform(427,486)
            dx = .69*(x-256) + r.uniform(-139,143)
            h = r.uniform(127,346)*(.81 if meadow else 1.)
            base = (125,152,88) if r.random() > .09 else (178,165,97)
            tint = shade(base,r.uniform(.58,1.32))
            if r.random() < .08:
                h *= 1.19
            root = (x,y)
            for k in range(1,8):
                t = k/7
                end = x + dx*t*t, y-h*t
                self.twig(root,end,7.5*(1.13-t),shade(tint,.48+.68*t))
                root = end
            if r.random() < .15:
                self.twig(root,(root[0]+dx*.12,root[1]-36),4.9,(195,177,105))
        if meadow:
            # A small stand of pale yarrow-like umbels and blue flower spikes.
            for j in range(23):
                x = r.gauss(265,78)
                h = r.uniform(195,402)
                tip = x+r.uniform(-109,141), 449-h
                self.twig((x,469),tip,3.6,(118,138,75))
                for i in range(6):
                    t = r.uniform(.1,.69)
                    self.leaf(x+(tip[0]-x)*t,465-h*t,r.choice((-2.65,-.58)),
                              r.uniform(28,42),(121,151,60),False)
                white = j%3
                for k in range(23):
                    tx = tip[0]+r.gauss(0,14 if white else 5)
                    ty = tip[1]+r.gauss(0,6) if white else tip[1]-k*2.5
                    size = r.uniform(3,6)
                    color = (249,233,180) if white else (147,136,231)
                    self.draw.ellipse([self.p(tx-size,ty-size),self.p(tx+size,ty+size)],
                                      shade(color,r.uniform(.72,1.22)))

    def paint(self):
        from PIL import Image
        if self.tile in (8,9):
            self.bough()
        elif self.tile in (10,11):
            self.spruce()
        elif self.tile in (14,15):
            self.tuft()
        else:
            self.broadleaf()
        # Generate the antialiased cell from a supersampled procedural canvas.
        cell = self.image.crop(self.image.getbbox()).resize((486,486),Image.Resampling.LANCZOS)
        ink = np.array(cell)
        ink[ink[:,:,3] == 0,:3] = (96,120,52)
        return Image.fromarray(ink)


def bark():
    """Seamless, vertically split bark with occasional blue-grey lichen."""
    from PIL import Image
    rng = np.random.default_rng(11621)
    y,x = np.mgrid[0:1024,0:512]
    x = x/512.
    y = y/1024.

    def noise(nx,ny,u=x,v=y):
        values = rng.random((ny,nx))
        i,j = np.floor(u*nx).astype('i'),np.floor(v*ny).astype('i')
        a,b = u*nx-i,v*ny-j
        a,b = a*a*(3-2*a),b*b*(3-2*b)
        def row(k):
            return values[k%ny,i%nx]*(1-a) + values[k%ny,(i+1)%nx]*a
        return row(j)*(1-b) + row(j+1)*b

    # Perturb both axes of the grain. A second, shorter set of cracks
    # splits the long plates without creating a regular tiled pattern.
    u = x+.047*noise(9,4)+.021*noise(24,16)+.009*noise(73,51)+.004*noise(206,171)
    v = y+.021*noise(4,13)+.015*noise(49,65)+.008*noise(123,137)+.004*noise(220,226)
    def plates(cols,rows):
        a, b = u*cols, v*rows
        i, j = np.floor(a).astype(int), np.floor(b).astype(int)
        cells = rng.uniform(.08,.92,(3,rows,cols))
        first = second = np.full(x.shape,3.)
        light = np.zeros_like(x)
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                tx,ty,tone = cells[:,(j+dy)%rows,(i+dx)%cols]
                dist = np.hypot(a-i-dx-tx,b-j-dy-ty)
                light = np.where(dist<first,tone,light)
                second = np.minimum(second,np.maximum(dist,first))
                first = np.minimum(first,dist)
        return second-first,light
    seams, hue = plates(22,12)
    chips, fleck = plates(57,37)
    furrows = np.abs(noise(25,8,u,v)-.48)
    ridges = 1-np.exp(-89*seams**2)
    scales = 1-np.exp(-74*chips**2)
    depth = .44*ridges+.22*scales+.34*(1-np.exp(-47*furrows**2))
    relief = .76 + .34*(hue-.5) + .22*(fleck-.5) + .29*(noise(148,91,u,v)-.5)
    relief += .32*(depth-.5) + .65*(np.roll(depth,1,axis=1)-np.roll(depth,-1,axis=1))
    relief += rng.normal(0,.061,x.shape)
    relief *= .47+.53*depth
    blue = noise(13,24)*.51+noise(37,82)*.21+noise(139,270)*.28
    moss = np.clip(21*(blue-.678),0,1)
    color = relief[...,None]*[165,148,128]+moss[...,None]*[26,48,36]
    color += (hue*fleck)[...,None]*[16,7,0]
    return Image.fromarray(np.uint8(np.clip(color,0,255)))


def cast_iron():
    """Dirt, drainage slots, rubbed metal ribs and the four bolted seams."""
    from PIL import Image
    randoms = np.random.default_rng(5487)
    resolution = 1024
    v, u = np.mgrid[0:resolution,0:resolution]
    x, z = (u+.5)/512-1, (v+.5)/512-1
    radius, angle = np.hypot(x,z), np.arctan2(z,x)
    def grain(count):
        tile = Image.fromarray(randoms.random((count,count),dtype='f'))
        return np.asarray(tile.resize((resolution,resolution),Image.Resampling.BILINEAR))-.5
    rust = np.maximum(0,.50*grain(43) + .44*grain(193) + .30*grain(492))
    grit = grain(1024)
    surface = 1+.33*grain(15)+.43*grit+.27*grain(262)
    soil = (surface[...,None]*[83,64,48] + rust[...,None]*[115,87,47])
    # Trunk contact, then a recessed lip at the edge of the soil well.
    shade_well = .19+.81*np.clip((radius-.14)*4.8,0,1)
    shade_well *= 1-.68*np.exp(-((radius-.365)*30)**2)
    soil *= shade_well[...,None]
    recess = (surface+.24*grit)[...,None]*[28,26,23] + rust[...,None]*[51,36,22]
    earth = np.where((radius>.37)[...,None],recess,soil)
    # Signed distances keep a narrow, continuous bevel along every rib.
    ring = np.abs(radius-.410)-.035
    for r,w in [(.566,.012),(.74,.016),(.907,.012),(.96,.033)]:
        ring = np.minimum(ring,np.abs(radius-r)-w)
    def rib(count):
        return np.abs(np.sin(angle*count/2.))*radius*2/count
    bar = np.where(radius<.56,rib(36),rib(72))-.012
    spokes = np.minimum(rib(12)-.022,bar)
    iron = np.maximum(np.minimum(ring,spokes),.375-radius)
    # Fixings rest on wider pads beside the outer ring.
    bolts = np.hypot(radius-.877,rib(12))
    iron = np.minimum(iron,bolts-.041)
    iron = np.maximum(iron,.004-np.minimum(np.abs(x),np.abs(z)))
    iron = np.maximum(iron,radius-.994)
    bolt = np.abs(bolts-.019)-.0036
    iron = np.maximum(iron,-bolt)
    face = np.clip(-145*iron,0,1)+np.maximum(.014-bolts,0)*27
    dy, dx = np.gradient(face)
    relief = np.clip(.74+.32*face+2.08*dy+1.28*dx,.39,1.76)
    cast = (relief + .16*grit + .26*grain(13))[...,None]*[87,86,80]
    cast += rust[...,None]*[92,37,9]
    color = np.where((iron<0)[...,None],cast,earth)
    image = Image.fromarray(np.uint8(np.clip(color,0,255)))
    return image.resize((512,512), Image.Resampling.LANCZOS)


def textures():
    from PIL import Image
    RES.mkdir(parents=True, exist_ok=True)
    atlas = Image.new('RGBA',(2048,2048),(96,120,52,0))
    coverage = []
    for i in range(16):
        tile = Sprays(i).paint()
        coverage.append(round(float(np.mean(np.asarray(tile)[...,3] >= .47*255)),3))
        atlas.paste(tile, ((i % 4)*512+13, (i//4)*512+13))
    print('Cutout coverage', coverage)
    atlas.save(RES/'LeafCanopy.png', compress_level=8)
    bark().save(RES/'LeafBark.png', compress_level=8)
    cast_iron().save(RES/'TreePits.png', compress_level=8)


UP = (0., 1., 0.)


def add(a, b, weight=1.):
    return a[0]+b[0]*weight, a[1]+b[1]*weight, a[2]+b[2]*weight


def scale(a, weight):
    return a[0]*weight, a[1]*weight, a[2]*weight


def cross(a, b):
    return a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]


def length(a):
    return sqrt(a[0]*a[0] + a[1]*a[1] + a[2]*a[2])


def unit(a):
    return scale(a, 1/length(a))


def direction(angle):
    return cos(angle), 0., sin(angle)


def basis(t):
    # The cross product of these two radial vectors points along the branch.
    ref = UP if abs(t[1]) < .91 else (0., 0., 1.)
    u = unit(cross(ref, t))
    return u, cross(t, u)


class Mesh:
    def __init__(self, station, label, *, clip_sprays=None):
        self.positions, self.normals, self.uvs, self.colors, self.indices = [], [], [], [], []
        self.clip_sprays = clip_sprays
        leaves = label == 'LeafCanopy'
        self.info = dict(name=f'{label}_{station:04d}', texture=f'Smichov/{label}',
                         mode='cutout' if leaves else 'solid', doubleSided=leaves,
                         smoothness=.15 if leaves else .085)
        if label == 'TreePits':
            self.info.update(smoothness=.29, metallic=.38)

    def vertex(self, point, normal, uv, color):
        self.positions.append(point)
        self.normals.append(normal)
        self.uvs.append(uv)
        self.colors.append((*color, 255))

    def quad(self, k, stride):
        self.indices.extend((k, k+1, k+stride, k+1, k+stride+1, k+stride))

    def truncate(self, vertices, indices):
        for stream in (self.positions, self.normals, self.uvs, self.colors):
            del stream[vertices:]
        del self.indices[indices:]

    def checked(self):
        # Check the final single-precision positions. A valid twig in double
        # precision can still collapse after quantisation at the edge of town.
        p = np.asarray(self.positions, dtype='<f4')
        n = np.asarray(self.normals, dtype='<f4')
        a, b, c = np.reshape(self.indices, (-1, 3)).T
        face = np.cross(p[b]-p[a], p[c]-p[a])
        if not (np.allclose(np.linalg.norm(n, axis=1), 1.) and
                np.all((face * (n[a]+n[b]+n[c])).sum(axis=1) > 1e-8)):
            raise ValueError(f'Bad winding, normal or area in {self.info["name"]}')
        return dict(**self.info, positions=p, normals=n, uvs=self.uvs,
                    colors=self.colors, indices=self.indices)


def timber(mesh, path, radii, sides, pigment, phase, root=False):
    """Sweep a tube through all joints with one UV seam and a continuous grain."""
    axis = add(path[-1], path[0], -1)
    distance = length(axis)
    axis = unit(axis)
    taper = (radii[0]-radii[-1])/distance
    u, v = basis(axis)
    vertical = phase
    for i, (centre, radius) in enumerate(zip(path, radii)):
        if i:
            vertical += length(add(path[i-1],centre,-1))/(2.14+.61*phase)
        start = len(mesh.positions)
        shade_factor = .81+.19*i/(len(path)-1)
        # Raised flutes splay out into the soil, with a darkened footing and
        # highlights along the projecting ribs. Fade them above ankle height.
        foot = root and sides>8
        strength = (.19,.19,.14,.06)[i] if foot and i<4 else .027
        if foot and i<3:
            shade_factor = (.31,.48,.77)[i]
        for j in range(sides+1):
            t = j/sides
            theta = tau*(t+phase)
            out = add(scale(u,cos(theta)), v,sin(theta))
            around = cross(axis,out)
            ripple = .63*cos(4*theta)+.37*sin(5*theta+phase)+.27*cos(3*theta)
            depth = ripple*strength
            tilt = strength*(2.52*sin(4*theta)-1.85*cos(5*theta+phase)+.81*sin(3*theta))
            normal = unit(add(add(out,around,tilt),axis,taper+strength))
            mesh.vertex(add(centre,out,radius*(1+depth)), normal, (phase+t,vertical),
                        shade(pigment,shade_factor*(.97+depth)))
        if i:
            for j in range(sides):
                mesh.quad(start-sides-1+j, sides+1)


def spray(mesh, tile, anchor, rise, width, twist, pigment, curved=False):
    """Sweep a leafy twig along its growing direction, curving both wings.

    Tip, flank and stem normals are blended independently, so a backlit
    branch remains rounded when seen from the street or from underneath.
    """
    t = unit(rise)
    u, v = basis(t)
    right = add(scale(u, cos(twist)), v, sin(twist))
    out = cross(right, t)
    stride = 3 if curved else 2
    start = len(mesh.positions)
    for row in (0,1):
        for j in range(stride):
            a = j/(stride-1)
            x = a-.5
            point = add(add(anchor, rise, row), right, x*width*(.82+.18*row))
            if curved:
                drop = (.35+.32*row+.21*x*sin(twist))*abs(x)
                point = add(point,out,-drop*width)
            normal = unit(add(add(out,right,x*2.25),t,row*1.46-.51))
            uv = ((tile % 4 + .018 + .964*a)*.25, 1-(tile//4 + .982 - .964*row)*.25)
            mesh.vertex(point, normal, uv, shade(pigment, .76 + .26*row))
    if mesh.clip_sprays is not None and mesh.clip_sprays(mesh.positions[start:]):
        mesh.truncate(start, len(mesh.indices))
        return
    for j in range(stride-1):
        mesh.quad(start+j, stride)


class Tree:
    def __init__(self, plant, wood, leaves, *, hill_crown=False):
        self.p, self.wood, self.leaves = plant, wood, leaves
        self.r = r = random.Random(plant.seed)
        self.root = plant.x, plant.y, plant.z
        self.start = r.uniform(0, tau)
        self.height, self.width = plant.height, plant.width
        self.tier = plant.tier
        # The path bends at Pod Děvínem. Several plants well south of the climb
        # project to its end station, including trees next to the bank path.
        varied = (hill_crown and plant.tier < 2 and plant.species in ('linden', 'acacia') and
                  HILL_CROWN_STATIONS[0] <= plant.station <= HILL_CROWN_STATIONS[1] and
                  plant.distance <= HILL_CROWN_DISTANCE)
        # Leaves have their own sequence so crown variation cannot move a limb or trunk.
        self.crown_random = random.Random(plant.seed ^ 0x4f12c3d9) if varied else None
        if plant.species == 'grass':
            self.tuft()
            return
        self.bark = shade((226,224,220),r.uniform(.86,1.08))
        # Hues are multipliers on the leaf pigments in the sRGB atlas.
        palette = [(245,231,189), (230,240,229), (209,225,222), (254,215,165),
                   (193,239,230), (225,227,245), (250,245,209)]
        if plant.species == 'cedar':
            # Blue-grey needles. The tint multiplies the same green bough cells.
            palette = [(196,222,232), (186,214,226), (205,226,230)]
        elif plant.species == 'pine':
            palette = [(245,231,189), (250,240,200), (232,236,196)]
        elif plant.species == 'birch':
            palette = [(250,245,209), (240,248,214)]
            self.bark = shade((250,248,244),r.uniform(1.04,1.18))
        self.tint = shade(r.choice(palette[:3] if plant.species == 'spruce' else palette),
                          r.uniform(.82,1.08))
        if plant.species == 'shrub':
            self.shrub()
        elif plant.species == 'spruce':
            self.conifer()
        elif plant.species == 'cedar':
            self.conifer(layered=True)
        elif plant.species == 'pine':
            self.pine()
        elif plant.species == 'birch':
            self.weeping()
        else:
            self.broadleaf()

    def trunk(self, height, fork):
        """Keep the first metre over the solid trunk, then bend into the crown."""
        r, w = self.r, self.p.radius
        side = direction(self.start)
        lean = scale(side, min(self.width*r.uniform(.07,.21), .51))
        ground = add(self.root, UP, -.56)
        neck = add(add(self.root, UP, fork),side,.34*w)
        end = add(add(self.root,UP,height),lean)
        if self.tier == 2:
            ankle = add(self.root, UP, .155)
            toe = add(self.root, UP, .035)
            flare = min(1.62*w,self.p.grate[0]*.31) if self.p.grate else 1.72*w
            shank = add(add(self.root,UP,.53),side,-.07*w)
            breast = add(add(self.root,UP,max(.56,.62*fork)),side,-.23*w)
            joint = add(add(neck,add(end,neck,-1),.42),direction(self.start+1.61),1.52*w)
            path = [ground,toe,ankle,shank,breast,neck,joint,end]
            radii = [flare,flare,min(w*1.27,flare),w*1.025,w*.98,w*.97,w*.62,w*.12]
            sides = 17 if self.p.grate else 11
        elif self.tier:
            path = [ground,add(self.root,UP,.57),neck,end]
            radii = [w*1.41, w, w*.89, w*.19]
            sides = 6
        else:
            path = [ground,neck,end]
            radii = [w*1.15, w*.85, w*.27]
            sides = 4
        timber(self.wood, path, radii, sides, self.bark, r.random(), True)

        def at(y):
            target = y+self.root[1]
            for a, b in zip(path,path[1:]):
                if b[1] >= target:
                    break
            return add(a,add(b,a,-1),(target-a[1])/(b[1]-a[1]))
        return at

    def fan(self, tile, base, rise, width, count, twist, tint, curved):
        for j in range(count):
            angle = twist + pi*j/count + self.r.uniform(-.15,.15)
            cell = tile + self.r.randrange(2)
            span = scale(rise, self.r.uniform(.91, 1.07))
            breadth = width*self.r.uniform(.83, 1.07)
            pigment = shade(tint, self.r.uniform(.89, 1.06))
            anchor = base
            if self.crown_random is not None:
                anchor, span, breadth, angle = self.hill_spray(tile, j, anchor, span, breadth, angle)
            spray(self.leaves, cell, anchor, span, breadth, angle, pigment, curved)

    def hill_spray(self, tile, card, anchor, span, width, angle):
        r = self.crown_random
        area = width * length(span)
        angle += r.uniform(-.48, .48)
        outward = direction(angle + pi/2)
        if tile >= 4:
            # Keep a full-height core. Shorter sprays branch from it at different
            # heights, opening gaps without leaving foliage above an empty stem.
            leaders = 2 if self.tier == 0 else 1
            if card < leaders:
                span = add(scale(span, r.uniform(.91, 1.05)), outward, width*r.uniform(-.13, .13))
                width *= r.uniform(.88, 1.04)
            else:
                shoulder = r.uniform(.12, .30)
                anchor = add(anchor, span, shoulder)
                span = add(scale(span, r.uniform(.60, .84)), outward, width*r.uniform(.22, .39))
                width *= r.uniform(.71, .95)
        else:
            # Limb tips get uneven sprays while their anchor stays at the branch.
            span = add(scale(span, r.uniform(.86, 1.17)), outward, width*r.uniform(-.25, .25))
            width *= r.uniform(.87, 1.10)
        # A planar spray's area is proportional to length times width.
        return anchor, span, min(width, area / length(span)), angle

    def broadleaf(self):
        r, h, w, tier = self.r, self.height, self.width, self.tier
        tile = 0 if self.p.species == 'linden' else 2
        # Pruning gives street trees headroom. Leave the edge of the garden
        # canopies low, particularly the pendulous sprays of black locust.
        trimmed = self.p.zone == 'mapped' or self.p.distance < 10
        fork = max(2.47 if trimmed else 1.33, h*r.uniform(.23,.31) if trimmed else h*r.uniform(.18,.31))
        stem = self.trunk(.76*h, fork)
        if not tier:
            base = stem(fork)
            self.fan(4+tile,base,add(stem(h),base,-1),2.03*w,4,self.start,self.tint,False)
            return
        if tier == 1:
            base = stem(fork+.05*h)
            self.fan(4+tile,base,add(stem(h),base,-1),1.56*w,3,self.start,self.tint,False)
        else:
            # Three overlapping off-axis leaders instead of a vertical X.
            for j in range(3):
                base = stem((.48+.08*j)*h)
                axis = direction(self.start+2.1*j)
                tip = add(stem(h*r.uniform(.91,1.01)),axis,r.uniform(.14,.57)*w)
                self.fan(tile,base,add(tip,base,-1),1.15*w,3,self.start+j,self.tint,True)

        count = 8 if tier==2 else 5
        for j in range(count):
            # Fork at irregular intervals and carry the weight of each limb
            # outward before lifting its tip back up toward the light.
            level = (j+r.uniform(0,.43))/count
            theta = self.start + 2.399963*j + r.uniform(-.48,.48)
            radial, side = direction(theta), direction(theta+pi/2)
            origin = stem(fork+level*(.64*h-fork))
            spread = w*(.62+.10*sin(pi*level)-.30*level)*r.uniform(.83,1.17)
            rise = h*r.uniform(.11,.21)+level*.04*h
            arm = self.p.radius*(.59-.31*level)*r.uniform(.87,1.07)
            twist = w*r.uniform(-.16,.16)
            def joint(t, upward, sideways):
                return add(add(add(origin,radial,spread*t),UP,rise*upward),side,twist*sideways)
            elbow = joint(r.uniform(.24,.42), r.uniform(.33,.49),.69)
            crook = joint(.72, r.uniform(.52,.71),1.)
            tip = joint(1.,1.,r.uniform(-.21,.51))
            if tier==2:
                timber(self.wood,[origin,elbow,crook,tip],[arm,arm*.79,arm*.48,.011],
                       5,self.bark,r.random())
            else:
                timber(self.wood,[origin,elbow,tip],[arm,arm*.64,.015],4,self.bark,r.random())

            tint = shade(self.tint,r.uniform(.91,1.03)+.04*level)
            flip = r.choice((-1,1))
            for k in range(2 if tier==2 else 1):
                # Secondary stems fork to either side of the elbow. The
                # forward one reaches up. The outer one often hangs down.
                base = crook if k else elbow
                outward = add(scale(side,flip*r.uniform(.21,.43)*w),radial,r.uniform(.06,.22)*w)
                height = r.uniform(-.018,.081)*h if k else r.uniform(.118,.19)*h
                bend = add(add(add(base,outward,.36),UP,height*.64),radial,.067*w)
                end = add(add(base,outward),UP,height)
                if tier == 2:
                    timber(self.wood,[base,bend,end],[arm*.60,arm*.35,.008],3,self.bark,r.random())
                    self.shoots(tile,bend,end,theta+flip*1.1,tint,.80 if k else 1.)
                else:
                    timber(self.wood,[base,end],[arm*.57,.011],3,self.bark,r.random())
                    self.fan(tile,base,add(add(end,UP,.13*h),base,-1),w,2,theta+1.1,tint,False)
                flip = -flip
            if tier==2:
                self.shoots(tile,crook,tip,theta,tint,1.)
                # A lower, bowing shoot breaks up the underside of the tree.
                swing = add(scale(radial,r.uniform(.25,.47)*w),UP,r.uniform(-.049,.039)*h)
                spray(self.leaves,tile+r.randrange(2),crook,swing,.65*w,r.random()*pi,tint,True)
            else:
                vec = add(add(add(tip,UP,r.uniform(.071,.16)*h),radial,.24*w),elbow,-1)
                self.fan(tile,elbow,vec,1.32*w,3,theta,tint,False)

    def shoots(self, tile, base, end, angle, tint, span):
        r, h, w = self.r, self.height, self.width
        # Three independently directed leaf sprays wrap the wooden branch.
        # Tilt their faces away from each other so they don't stack edge-on.
        twist = r.uniform(-1.04,1.04)
        for i in range(3):
            stem = add(base,add(end,base,-1),i*.36)
            radial = direction(angle+(i-1)*.97+r.uniform(-.44,.44))
            lift = r.uniform(.058,.16) if i < 2 else r.uniform(-.04,.069)
            dl = add(scale(radial,w*span*r.uniform(.22,.49)),UP,lift*h*span)
            shoot = add(dl,add(end,stem,-1))
            width = w*span*r.uniform(.63,1.04)
            spray(self.leaves,tile+r.randrange(2),stem,shoot,width,twist+i*1.21,
                  shade(tint,r.uniform(.88,1.05)),True)

    def conifer(self, layered=False):
        """Spruce tiers. With `layered` the boughs spread nearly level in broad
        decks with a slight lift at the tips, as on a cedar."""
        r, w, h, tier = self.r, self.width, self.height, self.tier
        fork = max(.63,h*r.uniform(.12,.19)) if not layered else max(.9,h*r.uniform(.06,.11))
        stem = self.trunk(.957*h, fork)
        if not tier:
            base = stem(fork*.44)
            self.fan(10,base,add(stem(h),base,-1),(2.55 if layered else 2.10)*w,3,self.start,self.tint,False)
            return

        # Full-height crossed cards leave a straight vertical seam against
        # the sky. Grow each irregular tier of branches from the stem instead.
        levels, count = (11,5) if tier==2 else (7,4)
        if layered:
            levels, count = (7,5) if tier==2 else (5,5)
        for i in range(levels):
            for j in range(count):
                t = (i+r.uniform(-.41,.41))/levels
                theta = self.start + i*2.39 + j*tau/count + r.uniform(-.41,.41)
                a = stem(fork+(.944*h-fork)*t)
                span = w*r.uniform(.90,1.26)*(1.-.71*t)
                ray = direction(theta)
                tilt = r.uniform(-.34,-.08)+.34*t
                if layered:
                    span = w*r.uniform(1.0,1.45)*(1.-.52*t)
                    tilt = r.uniform(-.16,.10)+.16*t
                reach = add(scale(ray,span),UP,span*tilt)
                if tier==2 or i < 2:
                    b = add(a,reach,.78)
                    timber(self.wood,[a,b],[self.p.radius*(.27-.19*t),.009],3,self.bark,r.random())
                # Green growing tips point outward. Outer twigs below them
                # droop under the weight of two or three years of needles.
                tint = shade(self.tint,r.uniform(.84,1.06)+.10*t)
                spray(self.leaves,8+r.randrange(2),a,reach,1.42*span,
                      pi+r.uniform(-.65,.65),tint,tier==2)
                drop = add(scale(ray,.84*span),UP,r.uniform(-.67,-.31)*span)
                spray(self.leaves,8+r.randrange(2),a,drop,1.22*span,
                      r.uniform(.91,2.09),tint,tier==2)
                if tier==2:
                    trail = add(scale(direction(theta+r.uniform(-.71,.71)),.4*span),
                                UP,r.uniform(-.85,-.34)*span)
                    spray(self.leaves,8+r.randrange(2),add(a,reach,.44),trail,.71*span,
                          r.uniform(0,pi),tint)
        # Fine new growth closes the tip of the tree without a flat apex.
        for j in range(4):
            base = stem(.83*h)
            tip = add(stem(h),direction(self.start+1.57*j),w*r.uniform(.031,.18))
            spray(self.leaves,8+r.randrange(2),base,add(tip,base,-1),.43*w,j*1.20,self.tint,True)

    def pine(self):
        """Scots-pine habit: a long bare stem, then a few flat-topped clumps of
        needles on heavy side limbs. Colours come from the same bough cells."""
        r, w, h, tier = self.r, self.width, self.height, self.tier
        fork = h*r.uniform(.42,.54)
        stem = self.trunk(.97*h, fork)
        if not tier:
            base = stem(fork+.12*(h-fork))
            self.fan(10,base,add(stem(h),base,-1),2.35*w,3,self.start,self.tint,False)
            return
        clumps = 10 if tier==2 else 6
        for j in range(clumps):
            t = (j+r.uniform(0,.8))/clumps
            theta = self.start + 2.399963*j + r.uniform(-.4,.4)
            ray = direction(theta)
            a = stem(fork+(.93*h-fork)*t)
            reach = w*r.uniform(.85,1.35)*(1.05-.45*t)
            b = add(add(a,ray,reach),UP,.07*h*r.uniform(.3,1.))
            timber(self.wood,[a,add(a,add(b,a,-1),.5),b],
                   [self.p.radius*(.30-.14*t),self.p.radius*.15,.01],4 if tier==2 else 3,
                   self.bark,r.random())
            tint = shade(self.tint,r.uniform(.84,1.06)+.08*t)
            for k in range(3 if tier==2 else 2):
                out = direction(theta+r.uniform(-1.1,1.1))
                vec = add(scale(out,reach*r.uniform(.8,1.2)),UP,reach*r.uniform(.15,.5))
                spray(self.leaves,8+r.randrange(2),b,vec,1.9*reach,r.uniform(0,pi),tint,tier==2)
        crown = stem(.88*h)
        for j in range(3):
            tip = add(stem(h),direction(self.start+2.1*j),w*r.uniform(.1,.5))
            spray(self.leaves,8+r.randrange(2),crown,add(tip,crown,-1),1.5*w,j*1.2,self.tint,True)

    def weeping(self):
        """Weeping birch: pale stem, then long strands of small leaves that arch
        outward from the crown and hang almost to the ground."""
        r, h, w, tier = self.r, self.height, self.width, self.tier
        fork = h*r.uniform(.30,.38)
        stem = self.trunk(.96*h, fork)
        strands = 14 if tier==2 else 9 if tier==1 else 5
        for j in range(strands):
            level = r.uniform(.0,1.)
            base = stem(fork+(.88*h-fork)*level)
            theta = self.start + 2.399963*j + r.uniform(-.3,.3)
            out = direction(theta)
            length = r.uniform(.30,.44)*h*(1.-.35*level)
            vec = add(scale(out,w*r.uniform(.35,.65)),UP,-length)
            tint = shade(self.tint,r.uniform(.88,1.06))
            if tier:
                timber(self.wood,[base,add(add(base,out,w*.22),UP,.04*h)],[self.p.radius*.34,.012],
                       4,self.bark,r.random())
                base = add(add(base,out,w*.22),UP,.04*h)
            spray(self.leaves,2+r.randrange(2),base,vec,w*r.uniform(.7,1.0),theta+pi/2,tint,True)
            if tier:
                spray(self.leaves,2+r.randrange(2),base,add(vec,UP,.12*h),w*.5,theta+pi/2+.9,tint,True)
        # A compact crown over the stem keeps the silhouette from reading as bare.
        top = stem(.72*h)
        spray(self.leaves,2,top,add(stem(h),top,-1),1.5*w,self.start,self.tint,True)

    def shrub(self):
        r, w, h, tier = self.r, self.width, self.height, self.tier
        start = len(self.leaves.positions)
        base = add(self.root,UP,-.14)
        rise = add(scale(UP,h+.13),direction(self.start),.10*w)
        hedge = self.p.zone == 'hedge'
        if hedge:
            # The clipped face grows together. Off-centre, leaning sprays
            # break up the seams between successive plants in the same row.
            spring = sin(.29*self.p.x+.53*self.p.z)
            tint = shade((221,232,224),r.uniform(.85,1.)+.058*spring)
            for j in range(4):
                angle = self.start + j*1.55 + r.uniform(-.36,.36)
                root = add(base,direction(angle),.14*w)
                axis = add(scale(UP,(h+.14)*r.uniform(.84,1.06)),direction(angle),w*r.uniform(.21,.45))
                spray(self.leaves,12,root,axis,w*r.uniform(1.29,1.67),angle,tint,True)
        else:
            self.fan(12,base,rise,w*1.92,3,self.start,self.tint,bool(tier))
        if tier and not hedge:
            for j in range(3):
                radial = direction(self.start+2.39*j)
                point = add(base,radial,w*r.uniform(.50,.75))
                vec = add(scale(UP,r.uniform(.26,.56)),radial,.12)
                spray(self.leaves,14,point,vec,r.uniform(.43,.64),self.start+j,self.tint)

        self.grade(start)

    def tuft(self):
        r, p = self.r, self.p
        start = len(self.leaves.positions)
        anchor = add(self.root,UP,-.036)
        rise = add(scale(UP,p.height+.04),direction(-.83+self.start*.11),p.height*.23)
        tint = shade((209,228,206),r.uniform(.74,1.02))
        for j in range(2 if p.distance < 11.5 else 1):
            tile = 15 if p.zone == 'flowers' and j==0 else 14
            spray(self.leaves,tile,anchor,rise,p.width,self.start+j*pi/2,tint)
        self.grade(start)

    def grade(self,start):
        # Shear the lower plants along the grade so individual grass tufts
        # stay rooted even where a verge falls away from the pavement.
        gx, gz = self.p.slope_x, self.p.slope_z
        for j in range(start, len(self.leaves.positions)):
            x,y,z = self.leaves.positions[j]
            nx,ny,nz = self.leaves.normals[j]
            self.leaves.positions[j] = x, y+(x-self.p.x)*gx+(z-self.p.z)*gz, z
            self.leaves.normals[j] = unit((nx-ny*gx,ny,nz-ny*gz))


def grate(mesh,p):
    radius, faces = p.grate
    tint = shade((251,249,242),.89+.12*(p.seed % 29)/28)
    def uv(point):
        return .5+.5*(point[0]-p.x)/radius, .5+.5*(point[2]-p.z)/radius
    for points, rim in faces:
        start = len(mesh.positions)
        for point in points[:-1]:
            mesh.vertex(point,UP,uv(point),tint)
        for j in range(1,len(points)-2):
            a = add(points[j],points[0],-1)
            b = add(points[j+1],points[0],-1)
            if cross(a,b)[1] > 1e-8:
                mesh.indices.extend((start,start+j,start+j+1))
        for a,b,outer in zip(points,points[1:],rim):
            if not outer or length(add(a,b,-1)) < 1e-4:
                continue
            up = len(mesh.positions)
            for point in (a,b):
                outward = unit((point[0]-p.x,0,point[2]-p.z))
                mesh.vertex(point,outward,uv(point),shade(tint,.71))
                mesh.vertex(add(point,UP,-.032),outward,uv(point),shade(tint,.19))
            mesh.quad(up,2)


def spray_clip(zone, ceiling):
    """Cull a whole leaf card when its low edge crosses the vision corridor."""
    west, south, east, north = zone.bounds
    sh.prepare(zone)

    def clip(vertices):
        x, y, z = zip(*vertices)
        if min(y) >= ceiling or max(x) < west or min(x) > east or max(z) < south or min(z) > north:
            return False
        return zone.intersects(sh.MultiPoint(list(zip(x, z))).convex_hull)

    return clip


def meshes(plants, *, clip_sprays=None, hill_crowns=False):
    # Bound the individual draw calls in space so the trees far behind the car
    # are not sent to the GPU along with the street ahead.
    bands = defaultdict(list)
    for plant in plants:
        bands[int(plant.station/80)*80].append(plant)
    grates = {}
    batches = []
    for station in sorted(bands):
        wood = Mesh(station, 'LeafBark')
        leaves = Mesh(station, 'LeafCanopy', clip_sprays=clip_sprays)
        for plant in bands[station]:
            # CanopyDetail walk crowns: street lindens beside the Stroupežnického footway.
            grower = Tree
            if plant.zone == 'mapped':
                from CanopyDetail.canopy import WalkTree, walk_tree
                grower = WalkTree if walk_tree(plant) else Tree
            grower(plant, wood, leaves, hill_crown=hill_crowns)
            if plant.grate:
                key = station//400*400
                if key not in grates:
                    grates[key] = Mesh(key,'TreePits')
                grate(grates[key],plant)
        for batch in (wood,leaves):
            if batch.indices:
                batches.append(batch.checked())
    batches.extend(mesh.checked() for mesh in grates.values())
    return batches


def bake(plants):
    from BankPath.bank_path import planting_clearance

    batches = meshes(plants, clip_sprays=spray_clip(*planting_clearance()), hill_crowns=True)
    count = sum(len(mesh['indices'])//3 for mesh in batches)
    largest = max(len(mesh['positions']) for mesh in batches)
    if count > BUDGET or largest > 65535:
        raise ValueError(f'Vegetation budget exceeded, {count} triangles, {largest} verts in one batch')
    print(f'Largest batch {largest:,} vertices')
    write_pack(RES / 'Foliage.bytes', batches)


def bake_frontage(plants):
    """Refit the one changed hedge band without rebaking unrelated tree pits."""
    from BankPath.bank_path import planting_clearance
    from Konvarce.layer import read_pack

    pack = RES / 'Foliage.bytes'
    district = read_pack(pack)
    band = [p for p in plants if 2320 <= p.station < 2400]
    fitted = meshes(band, clip_sprays=spray_clip(*planting_clearance()), hill_crowns=True)
    name = 'LeafCanopy_2320'
    index, = [i for i, m in enumerate(district) if m['name'] == name]
    district[index], = [m for m in fitted if m['name'] == name]
    write_pack(pack, district)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    modes = args.add_mutually_exclusive_group()
    modes.add_argument('--geometry-only',action='store_true',help='Reuse existing procedural PNGs')
    modes.add_argument('--hill-frontage', action='store_true', help='Refit the Na Konvářce gate canopy band only')
    modes.add_argument('--baseline', action='store_true', help='Write CityTrees/baseline-trunks.json: the solid trunks before city trees')
    modes.add_argument('--check-ground',action='store_true',help='Check installed roots and trunks without writing')
    options = args.parse_args()
    if options.baseline:
        rows = [[round(p.x, 3), round(p.z, 3), p.zone] for p in siting(city=False) if p.radius and p.solid]
        (CITY_TREES.parent / 'baseline-trunks.json').write_text(json.dumps(rows, separators=(',', ':')) + '\n', encoding='utf-8')
        sys.exit(0)
    stock = siting()
    solids = trunk_boxes(stock)
    if options.check_ground:
        check_ground(stock, solids)
    elif options.hill_frontage:
        bake_frontage(stock)
    else:
        if not options.geometry_only:
            textures()
        bake(stock)
        target = DATA / 'foliage-collisions.json'
        data = json.dumps(solids, separators=(',', ':')) + '\n'
        if not target.exists() or target.read_text(encoding='utf-8') != data:
            target.write_text(data, encoding='utf-8')
