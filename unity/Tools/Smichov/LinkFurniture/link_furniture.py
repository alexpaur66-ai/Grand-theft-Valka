"""Street furniture for the Franty Kocourka to Pod Kesnerkou link (tasks 329-331).

A bake-time placement module. It takes any ground sampler and any exclusion
list, clips every footprint to the carriageway, an estimated 1.3 m walking
line and the access corridors first, and only then places a small group of
hill lamps and the mapped stop bin. Nothing shared is read for writing.

  python3 link_furniture.py            # writes placements.json, rejections.csv
  python3 link_furniture.py --check    # outputs are current
  python3 link_furniture.py --obj /tmp/link-furniture.obj   # scratch preview

Reads the DriveLinks path and profile, the fitted PG01 ground, the district
collision sources and the local OpenStreetMap snapshot in evidence.json.
Map data © OpenStreetMap contributors, ODbL 1.0. Terrain © ČÚZK (DMR 5G).
"""
import argparse
from collections import Counter
import csv
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
DRIVE = SMICHOV / 'DriveLinks'
sys.path.insert(0, str(SMICHOV))

# ---- design parameters (all estimates, see README) --------------------------
HALF_WIDTH = 2.45        # #248 carriageway half width
ROAD_CLEAR = .30         # no footprint within 0.30 m of the carriageway edge
WALK = 1.30              # estimated walking line beside the carriageway edge
STRIP = 1.10             # furniture strip behind the walking line; verge walls start beyond it
HOUSE_RESERVE = 1.00     # kept free around each mapped outline for the houses being fitted
DOOR_WIDTH = 1.50        # inferred path from a house to the street
DRIVE_WIDTH = 3.00       # inferred drive in front of a garage close to the street
ACCESS_REACH = 12.0      # mapped steps / footways are kept clear this far from the link
JUNCTION_SIGHT = 10.0    # radius kept clear at node 26781914 (apron 6 m + 4 m)
OBSTACLE_PAD = .50       # also clear the coping on low masonry walls
PAVING_PAD = .21         # free turf beyond the finished raised footway
LAMP_SPACING = 32.0      # the hill infill rhythm in fixtures.lighting()
LAMP_MIN_GAP = 16.0      # fixtures.lighting() skips a lamp within 16 m of another
UNLIT_GAP = 15.0         # no new lamp this close to a mapped node tagged lit=no (the stop)
LAMP_HALF = .182         # include the 173 mm radius pedestal
BIN_HALF = .252          # include the 247 mm radius rim
FOOTING = .18            # fixtures.place(): max ground spread under a footprint
SEARCH_S = [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7, -7, 8, -8]


# ---- inputs -----------------------------------------------------------------

def read_path(path=DRIVE / 'link-path.csv'):
    with open(path, newline='') as f:
        rows = [(float(r['s']), float(r['x']), float(r['z']), float(r['y'])) for r in csv.DictReader(f)]
    return np.asarray(rows)


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def rectangle(x, z, w, d, yaw):
    r = math.radians(yaw)
    cs, sn = math.cos(r), math.sin(r)
    return Polygon([(x + i * cs + j * sn, z - i * sn + j * cs) for i, j in ((-w, -d), (w, -d), (w, d), (-w, d))])


class Verge:
    """Accept only grass on the installed wheel mesh, including its rise."""
    def __init__(self, ground):
        self.ground = ground

    def sample(self, x, z):
        y, kind = self.ground.sample(x, z)
        return y if kind == 'grass' else None


# ---- exclusions ---------------------------------------------------------------

def access_zones(line, evidence, carriageway):
    """Named no-go polygons from the mapped evidence. Doors are inferred."""
    zones = []
    for n in evidence['nodes']:
        p, t = Point(n['x'], n['z']), n['tags']
        if t.get('barrier') in ('gate', 'wicket_gate'):
            a, b = nearest_points(carriageway, p)
            zones.append(('gate_access', n['id'], LineString([a, b]).buffer(DOOR_WIDTH / 2).union(p.buffer(1.0))))
        elif t.get('highway') == 'crossing':
            a = line.interpolate(line.project(p))
            s = line.project(p)
            h = bearing(line, s)
            ca, cb = polar(h + 90)
            zones.append(('crossing', n['id'], LineString([(a.x - ca * 8, a.y - cb * 8), (a.x + ca * 8, a.y + cb * 8)]).buffer(1.5)))
        elif t.get('highway') == 'bus_stop':
            zones.append(('stop_pole', n['id'], p.buffer(.60)))
    reach = line.buffer(ACCESS_REACH)
    for w in evidence['ways']:
        t = w['tags']
        geom = Polygon(w['xz']) if w['closed'] else LineString(w['xz'])
        if t.get('highway') in ('steps', 'footway', 'path', 'cycleway') and not w['closed']:
            zones.append((f"{t['highway']}_access", w['id'], geom.intersection(reach).buffer(1.0)))
        elif 'building' in t and w['closed']:
            zones.append(('house_reserve', w['id'], geom.buffer(HOUSE_RESERVE)))
            if line.distance(geom) < 20:
                a, b = nearest_points(geom, carriageway)
                width = DRIVE_WIDTH if t['building'] == 'garage' and line.distance(geom) < 5 else DOOR_WIDTH
                kind = 'drive_inferred' if width == DRIVE_WIDTH else 'door_inferred'
                zones.append((kind, w['id'], LineString([a, b]).buffer(width / 2, cap_style='flat').union(a.buffer(width / 2))))
        elif t.get('barrier') in ('wall', 'fence', 'retaining_wall'):
            zones.append(('mapped_barrier', w['id'], geom.buffer(.5)))
    return zones


# ---- helpers ------------------------------------------------------------------

def polar(yaw):
    a = math.radians(yaw)
    return math.sin(a), math.cos(a)


def heading(dx, dz):
    return math.degrees(math.atan2(dx, dz))


def bearing(line, s):
    a = line.interpolate(max(s - 1.6, 0))
    b = line.interpolate(min(s + 1.6, line.length))
    return heading(b.x - a.x, b.y - a.y)


# ---- the planner -------------------------------------------------------------

class Planner:
    """Clip first, then place. `ground` has sample(x, z); `exclusions` are (kind, id, polygon)."""

    def __init__(self, path, junction, ground, exclusions, existing_lamps=()):
        self.line = LineString(path[:, [1, 2]])
        self.ground = ground
        apron = Point(junction['x'], junction['z']).buffer(junction['radius_m'])
        self.carriageway = self.line.buffer(HALF_WIDTH, cap_style='flat').union(apron)
        edge = HALF_WIDTH
        self.zones = [('carriageway', 0, self.carriageway.buffer(ROAD_CLEAR)),
                      ('walking_line', 0, self.line.buffer(edge + WALK, cap_style='flat').union(apron.buffer(WALK))),
                      ('junction_sight', junction['node'], Point(junction['x'], junction['z']).buffer(JUNCTION_SIGHT))]
        self.zones += list(exclusions)
        self.strip = (self.line.buffer(edge + WALK + STRIP, cap_style='flat')
                      .difference(self.line.buffer(edge + WALK, cap_style='flat')))
        self.tree = sh.STRtree([z for _, _, z in self.zones])
        self.existing_lamps = list(existing_lamps)
        self.placed, self.rejected = [], []
        self.tally = Counter()
        self.unlit = []

    def reasons(self, foot):
        out = []
        if not self.strip.buffer(1e-6).contains(foot):
            out.append('outside_furniture_strip')
        for i in self.tree.query(foot, predicate='intersects'):
            kind, ident, _ = self.zones[i]
            out.append(f'{kind}:{ident}' if ident else kind)
        corners = list(foot.exterior.coords)[:4] + [foot.centroid.coords[0]]
        ys = [self.ground.sample(x, z) for x, z in corners]
        if any(y is None for y in ys):
            out.append('no_ground')
        elif max(ys) - min(ys) > FOOTING:
            out.append(f'footing_{max(ys) - min(ys):.2f}m')
        for p in self.placed:
            if p['footprint'].buffer(.46).intersects(foot):
                out.append(f"crowds_{p['id']}")
        return out

    def pose(self, s, side, offset):
        p = self.line.interpolate(s)
        h = bearing(self.line, s)
        a, b = polar(h)
        nx, nz = (-b, a) if side > 0 else (b, -a)     # side +1 = left of the legal direction
        x, z = p.x + nx * offset, p.y + nz * offset
        return x, z, heading(-nx, -nz)                 # +Z (lamp arm) faces the carriageway

    def lamps(self):
        stations = np.arange(LAMP_SPACING / 2, self.line.length, LAMP_SPACING)
        for i, s0 in enumerate(stations):
            side = 1 if i % 2 == 0 else -1
            tried = []
            for ds in SEARCH_S:
                s = s0 + ds
                if not 0 <= s <= self.line.length:
                    continue
                for offset in (HALF_WIDTH + WALK + .35, HALF_WIDTH + WALK + .60, HALF_WIDTH + WALK + .85):
                    for sd in (side, -side) if abs(ds) >= 4 else (side,):
                        x, z, yaw = self.pose(s, sd, offset)
                        foot = rectangle(x, z, LAMP_HALF, LAMP_HALF, yaw)
                        why = self.reasons(foot)
                        near = [d for d in (math.hypot(x - lx, z - lz) for lx, lz in self.existing_lamps +
                                            [(p['x'], p['z']) for p in self.placed if p['kind'] == 'hill_lamp'])
                                if d < LAMP_MIN_GAP]
                        if near:
                            why.append(f'lamp_within_{min(near):.1f}m')
                        if any(math.hypot(x - ux, z - uz) < UNLIT_GAP for ux, uz in self.unlit):
                            why.append('mapped_lit_no')
                        self.tally.update({r.split(':')[0].split('_within')[0] for r in why})
                        if not why:
                            self.add('hill_lamp', x, z, yaw, s, sd, foot, LAMP_HALF,
                                     evidence='design infill (fixtures.lighting rhythm); adjacent mapped footway 1000785344 and steps 1000785340 carry lit=yes; no street_lamp node mapped on the link')
                            break
                        tried.append(why)
                    else:
                        continue
                    break
                else:
                    continue
                break
            else:
                self.rejected.append({'kind': 'hill_lamp', 'station': round(float(s0), 1), 'side': side,
                                      'reasons': sorted({r for w in tried for r in w})})

    def stop_bin(self, stop):
        """bin=yes on the mapped stop U121Z1P: one bin beside the pole, never on the walking line."""
        p = Point(stop['x'], stop['z'])
        s0 = self.line.project(p)
        a, b = nearest_points(self.line, p)
        side = 1 if (self.pose(s0, 1, 1)[0] - a.x) * (p.x - a.x) + (self.pose(s0, 1, 1)[1] - a.y) * (p.y - a.y) > 0 else -1
        tried = []
        for ds in (1.2, -1.2, 1.8, -1.8, 2.4, -2.4, 3.0, -3.0, 3.6, -3.6):
            for offset in (HALF_WIDTH + WALK + .40, HALF_WIDTH + WALK + .70):
                x, z, yaw = self.pose(s0 + ds, side, offset)
                foot = rectangle(x, z, BIN_HALF, BIN_HALF, yaw)
                why = self.reasons(foot)
                if math.hypot(x - p.x, z - p.y) > 4.0:
                    why.append('far_from_stop')
                self.tally.update({r.split(':')[0] for r in why})
                if not why:
                    self.add('stop_bin', x, z, yaw, s0 + ds, side, foot, BIN_HALF,
                             evidence=f"node {stop['id']} v{stop['version']}: highway=bus_stop, bin=yes, bench=no, shelter=no")
                    return
                tried.append(why)
        self.rejected.append({'kind': 'stop_bin', 'station': round(s0, 1), 'side': side,
                              'reasons': sorted({r for w in tried for r in w})})

    def add(self, kind, x, z, yaw, s, side, foot, half, evidence):
        y = self.ground.sample(x, z)
        self.placed.append({'id': f'{kind}_{len(self.placed) + 1:02}', 'kind': kind, 'x': round(x, 3), 'z': round(z, 3),
                            'y': round(y, 3), 'yaw': round(yaw, 3), 's': round(float(s), 2),
                            'side': 'left' if side > 0 else 'right', 'footprint': foot,
                            'collision': [round(x, 3), round(z, 3), half, half, round(yaw, 3)],
                            'evidence': evidence})


def plan(path, junction, ground, exclusions, evidence, existing_lamps=()):
    planner = Planner(path, junction, ground, exclusions, existing_lamps)
    planner.unlit = [(n['x'], n['z']) for n in evidence['nodes'] if n['tags'].get('lit') == 'no']
    planner.lamps()
    for n in evidence['nodes']:
        if n['tags'].get('highway') == 'bus_stop' and n['tags'].get('bin') == 'yes':
            planner.stop_bin(n)
    return planner


def default_inputs():
    from DriveLinks import planting
    from HillGarage.ground import Ground
    from street import obstacles
    import foliage

    path = read_path()
    junction = read_json(DRIVE / 'link.json')['junction_apron']
    evidence = read_json(HERE / 'evidence.json')
    ground = Ground()
    line = LineString(path[:, [1, 2]])

    # Derive the actual taper, junction and both footways from PG01.
    faces = sh.polygons(ground.t[:, :, [0, 2]])
    ids = sh.STRtree(faces).query(line.buffer(8), predicate='intersects')
    carriageway = sh.union_all(faces[ids[ground.kind[ids] == 0]])
    paving = sh.union_all(faces[ids[ground.kind[ids] != 3]])
    zones = access_zones(line, evidence, carriageway)
    zones.append(('paving', 0, paving.buffer(PAVING_PAD)))
    for plot in read_json(SMICHOV.parent / 'Architecture/distance-sites.json'):
        shape = Polygon(np.reshape(plot['outline'], (-1, 2)))
        if line.distance(shape) < 9:
            zones.append(('fitted_house', plot['id'], shape.buffer(HOUSE_RESERVE)))

    # Exclude the complete district through both verge walls, leaving the
    # ten current link placements out of their own clearance query.
    for i, row in enumerate(obstacles(link_furniture=False).astype(float)):
        if line.distance(Point(row[:2])) < 8 + math.hypot(*row[2:4]):
            zones.append(('ground_obstacle', i, rectangle(*row).buffer(OBSTACLE_PAD)))
    for i, plant in enumerate(planting.plants(ground)):
        wood, leaf = foliage.Mesh(0, 'LeafBark'), foliage.Mesh(0, 'LeafCanopy')
        foliage.Tree(plant, wood, leaf)
        points = np.asarray(wood.positions + leaf.positions)[:, [0, 2]]
        zones.append(('planting', i, sh.multipoints(points).convex_hull.buffer(.65)))
    existing = read_json(SMICHOV / 'data/fixture-collisions.json')
    lamps = [(x, z) for x, z, w, d, _ in existing
             if w == d == .147 and line.distance(Point(x, z)) < 60]
    return path, junction, zones, evidence, lamps, Verge(ground), carriageway


def contacts():
    return [p['collision'] for p in read_json(HERE / 'placements.json')['placed']]


def installed_batches():
    """The Fixtures pack registers unlit lenses with the eight-slot lamp field."""
    return meshes(read_json(HERE / 'placements.json')['placed']).batches


def meshes(placed):
    """Build the group with the existing fixtures palette and models (hill lamp, bin)."""
    import fixtures  # noqa: E402  (read only: Scene, lamp, bin)
    scene = fixtures.Scene(None)
    for p in placed:
        scene.origin(p['x'], p['y'], p['z'], p['yaw'], p['s'])
        if p['kind'] == 'hill_lamp':
            scene.lamp(hill=True)
        else:
            scene.bin()
    for batch in scene.batches.values():
        batch['name'] = 'Kesnerkou ' + batch['name']
    return scene


def report(planner, carriageway):
    placed = planner.placed
    scene = meshes(placed)
    tris = sum(len(b['indices']) // 3 for b in scene.batches.values())
    zone_hits = {}
    for p in placed:
        # Report the packed contact, including millimetre rounding, rather
        # than the floating-point candidate before it was fitted.
        box = rectangle(*np.asarray(p['collision'], '<f4').astype(float))
        p['road_edge_gap_m'] = round(carriageway.distance(box), 3)
    for kind, _, _ in planner.zones:
        zone_hits[kind] = zone_hits.get(kind, 0) + 1
    return {
        'attribution': '© OpenStreetMap contributors (ODbL 1.0); DMR 5G © ČÚZK',
        'fixture': 'DriveLinks/link-path.csv, DriveLinks/link.json and the installed PG01 terrain',
        'evidence_accessed': read_json(HERE / 'evidence.json')['accessed'],
        'parameters': {k: globals()[k] for k in ('HALF_WIDTH', 'ROAD_CLEAR', 'WALK', 'STRIP', 'HOUSE_RESERVE',
                                                  'DOOR_WIDTH', 'DRIVE_WIDTH', 'JUNCTION_SIGHT', 'OBSTACLE_PAD', 'PAVING_PAD',
                                                  'LAMP_SPACING', 'LAMP_MIN_GAP', 'UNLIT_GAP', 'FOOTING')},
        'exclusion_counts': dict(sorted(zone_hits.items())),
        'existing_lamps_within_60m': len(planner.existing_lamps),
        'placed': [{k: v for k, v in p.items() if k != 'footprint'} for p in placed],
        'rejected': planner.rejected,
        'candidate_poses_rejected_by_reason': dict(sorted(planner.tally.items())),
        'counts': {'hill_lamp': sum(p['kind'] == 'hill_lamp' for p in placed),
                   'stop_bin': sum(p['kind'] == 'stop_bin' for p in placed),
                   'triangles': tris, 'batches': len(scene.batches),
                   'min_road_edge_gap_m': min(p['road_edge_gap_m'] for p in placed) if placed else None},
    }


def build():
    path, junction, zones, evidence, lamps, ground, road = default_inputs()
    planner = plan(path, junction, ground, zones, evidence, lamps)
    return planner, report(planner, road)


def text(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1) + '\n'


def rejections_csv(doc):
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['kind', 'station', 'side', 'reasons'])
    for r in doc['rejected']:
        w.writerow([r['kind'], r['station'], 'left' if r['side'] > 0 else 'right', ';'.join(r['reasons'])])
    return out.getvalue()


def write_obj(scene, path):
    lines, base = [], 1
    for (section, mat), b in sorted(scene.batches.items()):
        lines.append(f'o {b["name"].replace(" ", "_")}')
        lines += [f'v {x:.4f} {y:.4f} {-z:.4f}' for x, y, z in b['positions']]
        idx = b['indices']
        lines += [f'f {base + idx[i]} {base + idx[i + 2]} {base + idx[i + 1]}' for i in range(0, len(idx), 3)]
        base += len(b['positions'])
    Path(path).write_text('\n'.join(lines) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--obj')
    args = ap.parse_args()
    planner, doc = build()
    outputs = {HERE / 'placements.json': text(doc), HERE / 'rejections.csv': rejections_csv(doc)}
    if args.check:
        stale = [p.name for p, t in outputs.items() if not p.is_file() or p.read_text(encoding='utf-8') != t]
        print('current' if not stale else f'stale: {", ".join(stale)}')
        return 1 if stale else 0
    for p, t in outputs.items():
        p.write_text(t, encoding='utf-8')
    if args.obj:
        write_obj(meshes(planner.placed), args.obj)
    c = doc['counts']
    print(f"{c['hill_lamp']} lamps, {c['stop_bin']} bin, {c['triangles']} triangles, "
          f"{len(doc['rejected'])} rejected station(s), min road gap {c['min_road_edge_gap_m']} m")
    return 0


if __name__ == '__main__':
    sys.exit(main())
