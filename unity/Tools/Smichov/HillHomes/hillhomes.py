#!/usr/bin/env python3
"""Tasks 206-208: find the Na Konvářce homes that still read as generic or
empty, then fit a small group with stepped porches, retaining cheeks, mail
slots and garden gates.

Offline and read-only. Inputs are the committed district data: the house
footprints and the exact seeded door layout from ``buildings.py`` (the same
bays ``entrance_paths`` uses), the baked PG01 ground and obstacle boxes, the
WalkSteps treads, the garden, foliage and fixture collisions, the Konvarce,
SouthGardens and DomovyEdge layers and the crowd promenades.

Writes ``survey.csv`` (every residence in reach of the climb) and
``layer.json`` (the fitted rows for the chosen group). ``--check`` rebuilds
both in memory and fails if either file is stale.

Nothing here is surveyed. Doors are the game's existing seeded doors, not
observed entrances. Porches, cheeks, slots and gates are original design
choices fitted to the mapped footprints and the baked ground.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import LineString, Point, Polygon, box

HERE = Path(__file__).resolve().parent
SMICHOV_TOOLS = HERE.parent
UNITY = HERE.parents[2]
RES = UNITY / 'Assets/PragueDrive/Resources'
sys.path[:0] = [str(SMICHOV_TOOLS), str(UNITY / 'Tools/BenchStudy')]

import buildings as B                                   # noqa: E402
from bench_study import (MAX_RISE, PLAYER_HALF, Ground,  # noqa: E402
                         box_polygons, read_csv, read_ground)

# ----------------------------------------------------------- parameters
STATIONS = (2068.0, 2560.0)     # Na Konvářce climb to past the Pod Děvínem junction
REACH = 40.0                    # footprint distance from the drive line
SIGHT = 45.0                    # longest plan sight line from the road to a door
DRESS_RADIUS = 4.0              # dressing counted around a door's front point
# Keep clear of other jobs (brief): the Hill flat door (Resources/Flats/HillPlan.csv)
# and the #204 garage bay (Tools/Smichov/HillGarage/site.json on its branch).
EXCLUDE = {'hill flat door': (2.626735, -2081.719824, 25.0),
           'garage bay #204': (-151.3875, -1786.5205, 25.0)}
GROUP_RADIUS = 34.0             # door-to-door spread of one coherent group
GROUP_SIZE = 4

# Porch: equal risers no higher than RISER, well inside WalkModel's 0.225 m.
RISER, TREAD, LANDING = .17, .30, .90
PORCH_HALF = .50                # 1.00 m wide flight, wider than the 0.56 m player; narrower
                                # than the first 1.40 m so the level slab fits the cross slope
MIN_STEP_GAP = .10              # smaller differences get a flush sill only
MAX_STEP_GAP = 1.25             # beyond this a porch would need a guard rail
CHEEK_MIN = .18                 # ground this far off a tread gets a retaining cheek
CHEEK_THICK = .18
BURIED = .005                   # a walkable top may not sit more than this below the terrain
LIFT_CLEAR = .01                # a lifted landing clears the highest ground under it by this
MAX_LIFT = .05                  # largest threshold upstand above the door sill (design choice)
WALL = .10                      # PG01 wall rows are 0.09 m half thick about the outline
# Both the rectangular aperture and arched door have a 39 mm leaf relief.
LEAF_DEPTH = .039
PLATE_PROJECTION = .012
SLOT_RELIEF = .003
# A small border covers the printed rim even on oblique approaches.
PLATE_BORDER = .013
DEFAULT_SLOT = (0., 1.02, .30, .09)  # modern leaves and synthetic fit fixtures
GATE_WIDTH = 1.0

PALETTE = {  # existing materials only; colours are tints on those materials
    'porch': ('FacadeLime', 'b9b2a4'),
    'cheek': ('FacadeLime', '9d978b'),
    'slot': ('FacadeBays', 'b08d45'),
    'gate': ('Ironwork', '3c4441'),
}


def r3(v):
    return round(float(v), 3)


# ----------------------------------------------------------- inputs
def json_rows(path):
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding='utf-8'))
    return data if isinstance(data, list) else data.get('collisions', data.get('rows', []))


def dressing_boxes():
    """Everything already placed at street level that dresses a frontage."""
    data = SMICHOV_TOOLS / 'data'
    out = []
    for name in ('garden-collisions.json', 'foliage-collisions.json', 'fixture-collisions.json'):
        out += [(name, r) for r in json_rows(data / name)]
    for layer in ('Konvarce', 'SouthGardens', 'DomovyEdge'):
        for name in ('proposed-collisions.json', 'passable.json'):
            for r in json_rows(SMICHOV_TOOLS / layer / name):
                if isinstance(r, list) and len(r) >= 5:
                    out.append((f'{layer}/{name}', r[:5]))
    return out


def promenades():
    rows = read_csv(RES / 'Crowd/Promenades.csv')
    return [LineString(((float(r['x0']), float(r['z0'])), (float(r['x1']), float(r['z1']))))
            for r in rows]


def without_installed_rows(installed, own):
    # Exclude this layer if its exact floats are already in the bake. Fitting
    # again must see the terrain and its neighbours from before our own work.
    packed = np.asarray(installed, dtype='<f4')
    keep = np.ones(len(packed), dtype=bool)
    for row in own:
        hits = np.flatnonzero(np.all(packed == np.asarray(row, dtype='<f4'), axis=1))
        if len(hits) > 1:
            raise ValueError('Duplicate installed HillHomes contact or tread')
        keep[hits] = False
    return np.asarray(installed)[keep]


class World:
    def __init__(self):
        tris, kinds, self.boxes = read_ground()
        steps = [[float(r[k]) for k in ('x', 'z', 'halfWidth', 'halfLength', 'yaw', 'height')]
                 for r in read_csv(RES / 'Smichov/WalkSteps.csv')]
        source = HERE / 'layer.json'
        if source.exists():
            doors = json.loads(source.read_text(encoding='utf-8'))['doors']
            own_steps = [row for door in doors for row in door['walk_steps']]
            own_cheeks = [item['box'] for door in doors for item in door['items'] if item['kind'] == 'cheek']
            steps = without_installed_rows(steps, own_steps)
            self.boxes = without_installed_rows(self.boxes, own_cheeks)
        self.steps = np.array(steps)
        self.ground = Ground(tris, kinds, steps)
        self.box_polys = box_polygons(self.boxes)
        self.box_tree = sh.STRtree(self.box_polys)
        self.step_polys = box_polygons(self.steps[:, :5])
        self.dress = dressing_boxes()
        self.dress_polys = box_polygons(np.array([r for _, r in self.dress], float))
        self.dress_tree = sh.STRtree(self.dress_polys)
        self.walks = promenades()
        self.city = B.City()
        self.footprints = [shape for _, shape in self.city.parcels]
        self.foot_tree = sh.STRtree(self.footprints)
        self.road = self.city.route

    def support(self, x, z):
        return float(self.ground.support(x, z)[0][0])

    def terrain_at(self, xs, zs):
        """Baked PG01 terrain only, without WalkSteps (WalkContacts.Support ignores
        a tread at or below it)."""
        return self.ground.terrain(np.asarray(xs, float), np.asarray(zs, float))[0]


# ----------------------------------------------------------- doors
def doors_of(world, index):
    record, shape = world.city.parcels[index]
    house = B.Building(record, shape, world.city.parts[index], world.city, defaultdict(B.Batch))
    out = []
    for face, grade, direction in house.descriptors():
        for bay in house.bays(face, grade, direction, house.base, house.eaves):
            if bay.entry != 'door':
                continue
            (x0, z0), (x1, z1) = face.xz(bay.center, 0), face.xz(bay.center, 1)
            slot = DEFAULT_SLOT
            if not house.modern:
                craft = house.finish_grade(face, grade, direction)
                width, height = house.door_size(bay, house.eaves, craft == 3 and (house.period or house.arcade))
                _, tw, th, _ = B.TILES['door']
                tw, th = tw-2*B.PAD, th-2*B.PAD
                left, top, right, bottom = B.TRADITIONAL_DOOR_SLOT
                side = (.5 - (left+right)/(2*tw))*width
                up = (1 - (top+bottom)/(2*th))*height
                slot = side, up, (right-left)*width/tw + 2*PLATE_BORDER, (bottom-top)*height/th + 2*PLATE_BORDER
            out.append({'x': float(x0), 'z': float(z0), 'nx': float(x1-x0), 'nz': float(z1-z0),
                        'sill': float(bay.ground), 'direction': float(direction), 'plate': slot})
    return house, out


def visible(world, own, point):
    """Clear plan sight line from any drive-line sample within SIGHT metres."""
    p = Point(point)
    lo, hi = STATIONS
    s0 = world.road.project(p)
    for s in np.arange(max(lo - 40, s0 - SIGHT), min(hi + 40, s0 + SIGHT) + 1e-9, 2.0):
        q = world.road.interpolate(float(s))
        if q.distance(p) > SIGHT:
            continue
        ray = LineString((q, p))
        hit = False
        for i in world.foot_tree.query(ray, predicate='intersects'):
            if i == own:
                if ray.intersection(world.footprints[i]).length > .3:
                    hit = True
                    break
                continue
            hit = True
            break
        if not hit:
            return True, round(q.distance(p), 1)
    return False, None


def excluded(x, z):
    return [name for name, (ex, ez, r) in EXCLUDE.items() if math.hypot(x-ex, z-ez) < r]


def survey(world):
    rows = []
    for index, (record, shape) in enumerate(world.city.parcels):
        chain = world.road.project(shape.centroid)
        if not (STATIONS[0] <= chain <= STATIONS[1]) or shape.distance(world.road) > REACH:
            continue
        house, doors = doors_of(world, index)
        residential = house.style in ('villa', 'flats', 'period') and not house.mapped_garage
        for k, d in enumerate(doors):
            fx, fz = d['x'] + d['nx']*1.0, d['z'] + d['nz']*1.0
            ground = world.support(fx, fz)
            seen, dist = visible(world, index, (d['x'] + d['nx']*.3, d['z'] + d['nz']*.3))
            near = world.dress_tree.query(Point(fx, fz).buffer(DRESS_RADIUS), predicate='intersects')
            steps = world.ground.steps
            treads = sum(1 for sx, sz, *_ in steps if math.hypot(sx-fx, sz-fz) < 3)
            gap = d['sill'] - ground
            generic = seen and len(near) == 0 and treads == 0
            rows.append({
                'id': record['id'], 'way': int(record['id']) - 2**45, 'style': house.style,
                'residential': int(residential), 'station': r3(chain), 'door': k,
                'x': r3(d['x']), 'z': r3(d['z']), 'sill': r3(d['sill']), 'ground_1m': r3(ground),
                'gap': r3(gap), 'seen_from_road': int(seen), 'sight_m': '' if dist is None else dist,
                'dressing_4m': len(near), 'treads_3m': treads, 'surveyed': int(bool(house.survey)),
                'excluded': ';'.join(excluded(d['x'], d['z'])),
                'generic': int(generic and residential), '_door': d, '_index': index,
            })
    return rows


# ----------------------------------------------------------- the group
def choose_group(rows):
    pool = [r for r in rows if r['generic'] and not r['excluded'] and r['seen_from_road']
            and abs(r['gap']) <= MAX_STEP_GAP]
    best = None
    for seed in pool:
        near = [r for r in pool if math.hypot(r['x']-seed['x'], r['z']-seed['z']) <= GROUP_RADIUS]
        houses = sorted({r['id'] for r in near})
        # Most distinct houses, then most doors needing a step, then the lowest station.
        key = (len(houses), sum(MIN_STEP_GAP <= abs(r['gap']) for r in near), -seed['station'])
        if best is None or key > best[0]:
            best = (key, seed, near)
    _, seed, near = best
    near.sort(key=lambda r: (math.hypot(r['x']-seed['x'], r['z']-seed['z']), r['id'], r['door']))
    chosen, ids = [], []
    for r in near:
        if r['id'] not in ids and len(ids) >= GROUP_SIZE:
            continue
        if r['id'] not in ids:
            ids.append(r['id'])
        chosen.append(r)
    return sorted(chosen, key=lambda r: (r['station'], r['id'], r['door']))


# ----------------------------------------------------------- fitting
def oriented(cx, cz, half_w, half_l, yaw):
    return [r3(cx), r3(cz), r3(half_w), r3(half_l), r3(yaw)]


def fit_door(world, row):
    d = row['_door']
    nx, nz = d['nx'], d['nz']
    tx, tz = nz, -nx                          # along the wall
    yaw = math.degrees(math.atan2(nx, nz))    # heading out of the door
    door_sill = d['sill']
    items = []
    # Landing, then treads walking away from the door until the ground is met.
    land_c = (d['x'] + nx*(WALL+LANDING/2), d['z'] + nz*(WALL+LANDING/2))
    land_box = oriented(*land_c, PORCH_HALF, LANDING/2, yaw)
    # Review on #209: a walkable top at or below the baked terrain is ignored by
    # WalkContacts.Support and drawn buried. Lift the landing clear of the ground
    # by at most MAX_LIFT (a threshold upstand); a door further below its ground
    # needs excavation of the shared ground, which this layer does not do.
    lift = max(0.0, -terrain_clearance(world, {'box': land_box, 'top': door_sill}) + LIFT_CLEAR)
    flush = abs(door_sill - world.support(d['x'] + nx*(WALL+LANDING+.15),
                                          d['z'] + nz*(WALL+LANDING+.15))) < MIN_STEP_GAP
    no_slab = lift > MAX_LIFT + 1e-9 and flush
    if no_slab:
        lift = 0.0      # the ground already meets the door: no slab, door details only
    elif lift > MAX_LIFT + 1e-9:
        return {'skip': 'door %.3f m below the baked terrain; a porch needs excavation'
                        % (lift - LIFT_CLEAR)}
    sill = door_sill + lift
    # Iterate: the foot of the flight moves out as risers are added, and the
    # ground there sets the total drop. Stop when the count is stable.
    n = 0
    for _ in range(8):
        foot = WALL + LANDING + max(0, n-1)*TREAD
        gap = sill - world.support(d['x'] + nx*(foot+.15), d['z'] + nz*(foot+.15))
        m = max(0, math.ceil(abs(gap)/RISER - 1e-9)) if abs(gap) >= MIN_STEP_GAP else 0
        if m == n:
            break
        n = m
    if abs(gap) > MAX_STEP_GAP:
        # A taller flight needs a guard rail: left for a person to design.
        return {'skip': 'drop over %.2f m' % MAX_STEP_GAP}
    if n and gap < 0:
        # A flight climbing away from a door below its ground: the treads would cut the bank.
        return {'skip': 'door %.3f m below the ground at the foot; a porch needs excavation' % -gap}
    rise = gap/n if n else 0.0
    land = {'kind': 'landing' if n else 'sill', 'box': land_box, 'top': r3(sill)}
    land['terrain_clear_m'] = r3(terrain_clearance(world, land))
    land['ground_low'] = r3(terrain_low(world, land))
    land['threshold_lift_m'] = r3(lift)
    if not (no_slab and n == 0):
        items.append(land)
    treads = []
    for i in range(1, n):
        # n risers make n-1 intermediate treads; the last riser lands on the ground.
        c = WALL + LANDING + (i-.5)*TREAD
        top = sill - rise*i
        tread = {'kind': 'tread', 'box': oriented(d['x']+nx*c, d['z']+nz*c, PORCH_HALF, TREAD/2, yaw),
                 'top': r3(top)}
        tread['terrain_clear_m'] = r3(terrain_clearance(world, tread))
        tread['ground_low'] = r3(terrain_low(world, tread))
        if tread['terrain_clear_m'] < -BURIED:
            return {'skip': 'tread %d %.3f m below the baked terrain' % (i, -tread['terrain_clear_m'])}
        treads.append(tread)
    items += treads
    foot = WALL + LANDING + max(0, n-1)*TREAD
    end = (d['x'] + nx*(foot+.15), d['z'] + nz*(foot+.15))   # where the fit measured the drop
    landing_ground = world.support(*end)
    # Retaining cheeks where the side ground sits well off the flight.
    cheeks = []
    for side in (-1, 1):
        ox, oz = tx*side*(PORCH_HALF+CHEEK_THICK/2), tz*side*(PORCH_HALF+CHEEK_THICK/2)
        probe = [world.support(d['x']+nx*u+ox*1.6, d['z']+nz*u+oz*1.6) for u in np.linspace(WALL+.2, max(foot, .5), 5)]
        tops = [sill - rise*min(n, max(0, (u-WALL-LANDING)/TREAD+1)) if u > WALL+LANDING else sill
                for u in np.linspace(WALL+.2, max(foot, .5), 5)]
        diff = max(abs(a-b) for a, b in zip(probe, tops))
        if diff >= CHEEK_MIN:
            length = max(foot - WALL, .5)
            cheek = {'kind': 'cheek', 'box': oriented(d['x']+nx*(WALL+length/2)+ox, d['z']+nz*(WALL+length/2)+oz,
                                                      CHEEK_THICK/2, length/2, yaw),
                     'top': r3(max(sill, max(probe)) + .05), 'bottom': r3(min(min(probe), sill-gap) - .3),
                     'retains_m': r3(diff)}
            inner = footprint(cheek).buffer(-.02)
            if (len(world.box_tree.query(inner, predicate='intersects'))
                    or len(world.foot_tree.query(inner, predicate='intersects'))):
                continue    # would cut an existing wall or obstacle: leave this side open
            cheeks.append(cheek)
    items += cheeks
    slot_depth = LEAF_DEPTH + PLATE_PROJECTION + SLOT_RELIEF
    side, up, width, height = d.get('plate', DEFAULT_SLOT)
    slot = {'kind': 'mail_slot', 'x': r3(d['x']+nx*slot_depth+tx*side),
            'z': r3(d['z']+nz*slot_depth+tz*side), 'y': r3(door_sill+up),
            'yaw': r3(yaw), 'offset': r3(side), 'width': r3(width), 'height': r3(height)}
    items.append(slot)
    # Garden gate where the walk from the door to the road crosses a garden fence.
    q = world.road.interpolate(world.road.project(Point(d['x'], d['z'])))
    walk = LineString(((d['x']+nx*foot, d['z']+nz*foot), (q.x, q.y)))
    gates = []
    for i in world.dress_tree.query(walk, predicate='intersects'):
        name, r = world.dress[i]
        if name != 'garden-collisions.json':
            continue
        p = walk.intersection(world.dress_polys[i]).centroid
        gates.append({'kind': 'garden_gate', 'x': r3(p.x), 'z': r3(p.y), 'width': GATE_WIDTH,
                      'fence_row': [r3(v) for v in r], 'yaw': r3(r[4])})
    items += gates
    walk_rows = [[*it['box'], it['top']] for it in items if it['kind'] in ('landing', 'tread')]
    # Walking test route (Check/): park on the drive line, the foot of the
    # flight, then the landing or the door front. Read by Check/Program.cs.
    out = WALL + LANDING/2
    route = [[r3(q.x), r3(q.y)], [r3(d['x']+nx*(foot+.9)), r3(d['z']+nz*(foot+.9))],
             [r3(d['x']+nx*out), r3(d['z']+nz*out)]]
    return {
        'id': row['id'], 'way': row['way'], 'door': row['door'], 'station': row['station'],
        'door_x': row['x'], 'door_z': row['z'], 'sill': r3(door_sill), 'landing_top': r3(sill), 'outward_yaw': r3(yaw),
        'ground_at_foot': r3(landing_ground), 'risers': n, 'riser_m': r3(abs(rise)),
        'direction': 'down' if gap > 0 else 'up', 'items': items, 'walk_steps': walk_rows,
        'walk_route': route,
    }


def terrain_under(world, item, grid=5):
    """Baked terrain on a grid over the item's footprint (finite samples only)."""
    x, z, hw, hl, yaw = item['box']
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    a, b = np.meshgrid(np.linspace(-hw, hw, grid), np.linspace(-hl, hl, grid))
    xs, zs = x + a*c + b*s, z - a*s + b*c
    ground = np.asarray(world.terrain_at(xs.ravel(), zs.ravel()), float)
    return ground[np.isfinite(ground)]


def terrain_clearance(world, item):
    """Walkable top minus the highest baked terrain over the item's footprint."""
    ground = terrain_under(world, item)
    return float(item['top'] - ground.max()) if len(ground) else math.inf


def terrain_low(world, item):
    """Lowest baked terrain under the item: where its block must reach down to."""
    ground = terrain_under(world, item)
    return float(ground.min()) if len(ground) else float(item['top'])


def footprint(item):
    return box_polygons(np.array([item['box']], float))[0]


def clearance(world, fitted_door, everything):
    """Plan conflicts of one door's solid items. Empty lists mean clear."""
    own = next(i for i, (rec, _) in enumerate(world.city.parcels) if rec['id'] == fitted_door['id'])
    solids = [footprint(it) for it in fitted_door['items'] if 'box' in it]
    out = {'buildings': [], 'obstacles': 0, 'walk_steps': 0, 'promenades': 0, 'asphalt': 0,
           'other_porches': [], 'excluded': []}
    for poly in solids:
        inner = poly.buffer(-.02)
        for i in world.foot_tree.query(inner, predicate='intersects'):
            if world.footprints[i].intersection(inner).area > 1e-4:
                out['buildings'].append(world.city.parcels[i][0]['id'])
        out['obstacles'] += len(world.box_tree.query(inner, predicate='intersects'))
        out['walk_steps'] += sum(1 for q in world.step_polys if q.intersects(inner))
        out['promenades'] += sum(1 for w in world.walks if w.distance(inner) < .23)
        xs, zs = np.asarray(inner.exterior.coords).T
        out['asphalt'] += int(np.sum(world.ground.terrain(xs, zs)[1] == 0))
        for other in everything:
            if other is fitted_door:
                continue
            for it in other['items']:
                if 'box' in it and footprint(it).intersects(inner):
                    out['other_porches'].append(f"{other['id']}/{other['door']}")
        c = poly.centroid
        out['excluded'] += excluded(c.x, c.y)
    out['buildings'] = sorted(set(out['buildings']) - {fitted_door['id']} if False else set(out['buildings']))
    out['other_porches'] = sorted(set(out['other_porches']))
    out['excluded'] = sorted(set(out['excluded']))
    return out


def build():
    world = World()
    rows = survey(world)
    group = choose_group(rows)
    fitted, skipped = [], []
    for r in group:
        f = fit_door(world, r)
        if 'skip' in f:
            skipped.append({'id': r['id'], 'way': r['way'], 'door': r['door'], 'reason': f['skip']})
        else:
            fitted.append(f)
    for f in fitted:
        f['clearance'] = clearance(world, f, fitted)
    layer = {
        'note': ('Original design choices fitted to OSM footprints, the seeded door layout of '
                 'buildings.py and the baked ground. Not surveyed. No resident data.'),
        'credits': 'Spatial data © OpenStreetMap contributors (ODbL 1.0); ground fitted from ČÚZK DMR 5G (CC BY 4.0).',
        'palette': PALETTE,
        'parameters': {'riser_max': RISER, 'tread': TREAD, 'landing': LANDING, 'porch_width': 2*PORCH_HALF,
                       'walk_riser_limit': MAX_RISE},
        'houses': sorted({r['id'] for r in group}),
        'doors': fitted,
        'skipped': skipped,
    }
    buf = io.StringIO()
    cols = [k for k in rows[0] if not k.startswith('_')]
    w = csv.DictWriter(buf, cols, lineterminator='\n', extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    return world, rows, layer, buf.getvalue(), json.dumps(layer, indent=1, ensure_ascii=False) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='fail if survey.csv or layer.json is stale')
    args = ap.parse_args()
    _, rows, layer, table, text = build()
    outputs = {HERE / 'survey.csv': table, HERE / 'layer.json': text}
    if args.check:
        stale = [p.name for p, t in outputs.items() if not p.is_file() or p.read_text(encoding='utf-8') != t]
        if stale:
            raise SystemExit(f'Stale: {", ".join(stale)}. Run hillhomes.py.')
        print('survey.csv and layer.json match')
        return
    for p, t in outputs.items():
        p.write_text(t, encoding='utf-8')
    generic = sum(r['generic'] for r in rows)
    print(f'{len(rows)} doors surveyed, {generic} generic residential doors, '
          f'group {layer["houses"]} with {len(layer["doors"])} doors')


if __name__ == '__main__':
    main()
