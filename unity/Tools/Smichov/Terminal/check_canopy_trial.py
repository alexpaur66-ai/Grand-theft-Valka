"""Compare the native Na Knížecí bus canopies with the previous roofs.

Both sides use the same station layout, surfaces and baked ground. Run from
the repository root without writing any assets:

    python3 unity/Tools/Smichov/Terminal/check_canopy_trial.py
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures import rectangle
from surfaces import layer, polygon
from tactile import ground
from Terminal import shelters
from Terminal.canopy_trial import PreviousStation
from Terminal.build import Surface, parked

# Waiting positions from unity/Tools/Crowd/routes.py (Na Knížecí section) and
# the seated passenger on the north island. Read them, never move them.
WAITING = [(49.58, -390.44), (55.05, -386.07), (56.2, -385.56), (62.87, -379.83),
           (39.11, -377.41), (44.6, -373.06), (52.44, -366.85), (53.54, -366.25),
           (30.07, -365.94), (35.55, -361.59), (36.32, -360.52), (48.86, -351.01),
           (57.48, -344.17), (42.0078, -353.0768)]
# The two parked buses from build.hub, as (lane start, lane end, stop).
PARKED = [((82.93, -337.76), (10.94, -379.97), 39., 'b5272d', 'SMÍCHOV'),
          ((76.40, -373.76), (28.20, -411.10), 17., '405c73', 'PŘESTÁVKA')]
APPROACHES = [(start, end) for start, end, *_ in PARKED] + [
    ((77.93, -349.82), (15.31, -393.22))]
EYE, SEATED = 1.60, 1.20
# The parked check pads the actual obstacle box on both sides. Retain the
# original conservative envelope as well as confirming physical separation.
BUS_ENVELOPE_PAD = 1.55


def triangles(meshes, names=None):
    out = []
    for m in meshes:
        if names and not any(m['name'].startswith(n) for n in names):
            continue
        p = np.asarray(m['positions'], float)
        out.append(p[np.asarray(m['indices']).reshape(-1, 3)])
    return np.concatenate(out)


def hits(tris, origin, target):
    """Möller–Trumbore: does the open segment origin→target cross a triangle?"""
    o, d = np.asarray(origin, float), np.asarray(target, float) - origin
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    e1, e2 = b - a, c - a
    p = np.cross(d, e2)
    det = (e1 * p).sum(1)
    ok = abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = o - a
    u = (s * p).sum(1) * inv
    q = np.cross(s, e1)
    v = (q * d).sum(1) * inv
    t = (e2 * q).sum(1) * inv
    return bool((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-4) & (t < 1 - 1e-4)).any())


def clipped_roof(tris, zones):
    """Yield the horizontal clipping vertices and true mesh heights in each zone."""
    plans = sh.polygons(tris[:, :, [0, 2]])
    valid = np.flatnonzero(sh.area(plans) > 1e-8)
    tree = sh.STRtree(zones)
    owners, indices = tree.query(plans[valid], predicate='intersects')
    for owner, index in zip(valid[owners], indices):
        points = sh.get_coordinates(plans[owner].intersection(zones[index]))
        if not len(points):
            continue
        a, b, c = tris[owner]
        basis = np.array([(b - a)[[0, 2]], (c - a)[[0, 2]]]).T
        u, v = np.linalg.solve(basis, (points - a[[0, 2]]).T)
        yield index, points, a[1] + u*(b[1] - a[1]) + v*(c[1] - a[1])


def coverage(tris):
    plans = sh.polygons(tris[:, :, [0, 2]])
    return sh.union_all(plans[sh.area(plans) > 1e-8])


def roof_headroom(tris, walk):
    minimum = math.inf
    faces = walk.faces
    bounds = sh.box(*coverage(tris).bounds)
    indices = faces.tree.query(bounds)
    for index, points, height in clipped_roof(tris, faces.faces[indices]):
        face = indices[index]
        a = faces.xyz[face, 0]
        n = faces.normal[face]
        ground_y = a[1] - (points - a[[0, 2]]) @ n[[0, 2]] / n[1]
        minimum = min(minimum, float(np.min(height - ground_y)))
    return minimum


def island_geometry(station, site, bays, walk):
    class Probe(station):
        def roof(self, top, count, metro=False):
            super().roof(top, count, metro=metro)
            # The station starts with this roof before drawing the supports.
            self.roof_faces = triangles(self.batches.values())

        def annex(self, top):
            sizes = {k: len(v['indices']) for k, v in self.batches.items()}
            super().annex(top)
            faces = []
            for key, batch in self.batches.items():
                indices = np.asarray(batch['indices'][sizes.get(key, 0):])
                if indices.size:
                    faces.append((batch['name'], np.asarray(batch['positions'])[indices],
                                  np.asarray(batch['normals'])[indices],
                                  np.asarray(batch['colors'])[indices]))
            self.annex_mesh = faces

    probe = Probe(walk)
    probe.site(site, False)
    probe.bus(bays)
    return probe.roof_faces, getattr(probe, 'annex_mesh', [])


def same_meshes(before, after):
    return len(before) == len(after) and all(
        a.keys() == b.keys() and all(np.array_equal(a[k], b[k]) for k in a)
        for a, b in zip(before, after))


def same_annex(before, after):
    return len(before) == len(after) and all(
        all(np.array_equal(a, b) for a, b in zip(old, new))
        for old, new in zip(before, after))


def digest(meshes, boxes):
    h = hashlib.sha256()
    for m in meshes:
        for key in sorted(m):
            data = np.asarray(m[key])
            h.update(f'{key} {data.shape} {data.dtype}'.encode())
            h.update(data.tobytes())
    h.update(np.asarray(boxes, '<f8').tobytes())
    return h.hexdigest()[:16]


def windbreaks(sites, walk):
    """Compare every seat, case and bag, then clip each plinth against the pavement."""
    margins, embedded = [], []
    for key in shelters.BUS:
        bays = 3 if key == shelters.BUS[-1] else 2
        for bay in range(bays):
            def sample(parent):
                front, other = [], []

                class Probe(parent):
                    collecting = False

                    def windbreak(self, *args):
                        self.collecting = True
                        super().windbreak(*args)
                        self.collecting = False

                    def face(self, points, color, mode='solid', label=None):
                        destination = front if self.collecting else other
                        destination.append((color, mode, label, tuple(self.point(*p) for p in points)))
                        super().face(points, color, mode, label)

                probe = Probe(walk)
                probe.site(sites[key], False)
                middle = (3*bay+1)*probe.length/(3*bays)
                probe.furniture(middle, 1.56, occupied=bays == 3 and bay == 1)
                return front, other, probe.boxes

            _, reference, boxes = sample(PreviousStation)
            panels, now, new_boxes = sample(shelters.Station)
            if now != reference or boxes != new_boxes or not now:
                raise ValueError(f'Furniture outside the windbreak changed on {key}')
            if sum(mode == 'glass' for _, mode, _, _ in panels) != 4:
                raise ValueError(f'Check the four panes on {key}')
            wall = rectangle(*np.asarray(np.round(boxes[0],5), dtype=np.float32))
            xyz = np.vstack([v[3] for v in panels]).astype(np.float32)
            area = sh.MultiPoint(xyz[:, [0,2]]).convex_hull
            if not wall.contains(area):
                raise ValueError(f'Windbreak extends past its contact on {key}')
            margins.append(area.distance(wall.boundary))
            # First six quads form the concrete base. A sloping surface
            # can expose an edge even if the centre is below ground.
            bottom = sh.MultiPoint(xyz[:24, [0,2]]).convex_hull
            hits = walk.faces.tree.query(bottom, predicate='intersects')
            floors = sh.polygons(walk.faces.xyz[hits][:, :, [0,2]])
            if not sh.union_all(floors).covers(bottom):
                raise ValueError(f'Unsupported windbreak on {key}')
            floor = walk.heights(sh.get_coordinates(sh.intersection(bottom, floors)))
            embedded.append(float(floor.min()-xyz[:,1].min()))
    if len(embedded) != 7 or min(embedded) < .01 or min(margins) < .004:
        raise ValueError('Check windbreak grounding and contact margins')
    return dict(count=len(embedded), contact_margin_mm=round(min(margins)*1000, 2),
                min_depth_mm=round(min(embedded)*1000, 2))


def main():
    data = layer('terminal')
    sites = {r['id']: polygon(r) for r in data['bus'] + data['metro']}
    groups, _ = ground({'station': sh.box(-35, -480, 190, -250)})
    walk, road = Surface(groups, 2), Surface(groups, 0)

    base_meshes, base_boxes = shelters.build(sites, walk, station=PreviousStation)
    current_meshes, current_boxes = shelters.build(sites, walk)
    again = shelters.build(sites, walk)
    report = {'windbreaks': windbreaks(sites, walk)}
    errors = []

    def need(ok, message):
        if not ok:
            errors.append(message)

    # A horizontal obstruction can cover a whole zone while all three of
    # its vertices sit outside it. Check the original clipping blind spot.
    probe = np.array([[(0., 1.9, 0.), (4., 1.9, 0.), (0., 1.9, 4.)]])
    hits_probe = list(clipped_roof(probe, [sh.box(1, 1, 1.25, 1.25)]))
    need(len(hits_probe) == 1 and np.allclose(hits_probe[0][2], 1.9),
         'Triangle clipping missed an obstruction that spans the test zone')

    # Positions and obstacles: identical rows, nothing added.
    need(np.array_equal(base_boxes, current_boxes), 'Obstacle rows differ')
    report['obstacles'] = len(current_boxes)
    boxes = [rectangle(*b) for b in current_boxes]
    inside = [sum(p.contains(sh.Point(w)) for p in boxes) for w in WAITING]
    # Standing passengers stand clear. The seated one sits inside the bench box.
    need(inside[:-1] == [0]*(len(WAITING)-1) and inside[-1] == 1,
         'A waiting position moved relative to the obstacles')
    report['waiting_positions'] = len(WAITING)

    # Determinism.
    d1, d2 = digest(current_meshes, current_boxes), digest(*again)
    need(d1 == d2, 'Current station is not deterministic')
    report['digest'] = d1

    # Triangle cost and batches.
    count = lambda ms: {m['name']: len(m['indices']) // 3 for m in ms}
    cb, ct = count(base_meshes), count(current_meshes)
    need(set(cb) == set(ct), 'Batch names differ')
    report['batches'] = len(ct)
    report['triangles_previous'] = sum(cb.values())
    report['triangles_current'] = sum(ct.values())
    report['triangles_by_batch'] = {k: [cb[k], ct[k]] for k in sorted(cb)}
    need(sum(ct.values()) <= sum(cb.values()), 'Current station costs more triangles')

    # Station geometry only (both packs also hold the unchanged stairheads).
    names = ('Na Knížecí canopies', 'Terminal edge Furniture bay lights')
    tb, tt = triangles(base_meshes, names), triangles(current_meshes, names)

    # Stairheads include the existing metro thresholds. Every overhead lens
    # and lamp socket keeps the same material, transforms and attributes.
    unchanged = []
    for name in ('Anděl canopies', 'Na Knížecí canopies unlit', 'Na Knížecí canopies labels',
                 'Terminal edge Furniture bay lights'):
        before = [m for m in base_meshes if m['name'].startswith(name)]
        after = [m for m in current_meshes if m['name'].startswith(name)]
        unchanged.append(bool(before) and same_meshes(before, after))
        need(unchanged[-1], f'Changed geometry in {name}')
    report['metros_and_lights_identical'] = all(unchanged)

    # Compare each physical roof, not the global convex hull of all canopies.
    base_roofs, current_roofs, islands = [], [], []
    for key in shelters.BUS:
        bays = 3 if key == shelters.BUS[-1] else 2
        old, old_annex = island_geometry(PreviousStation, sites[key], bays, walk)
        new, new_annex = island_geometry(shelters.Station, sites[key], bays, walk)
        before, after = coverage(old), coverage(new)
        base_roofs.append(before)
        current_roofs.append(after)
        need(same_annex(old_annex, new_annex), f'Changed annex geometry on {key}')
        outside = after.difference(sites[key]).area
        need(outside < 1e-5, f'Roof leaves the mapped footprint {key}')
        headroom = roof_headroom(new, walk)
        need(math.isfinite(headroom) and headroom >= 2.5, f'Invalid roof headroom at {key}')
        islands.append(dict(roof_id=key, coverage_m2=[round(before.area, 3), round(after.area, 3)],
                            roof_headroom_m=[round(roof_headroom(old, walk), 3), round(headroom, 3)],
                            outside_m2=round(outside, 4)))
    report['islands'] = islands
    before_cover, after_cover = sh.union_all(base_roofs), sh.union_all(current_roofs)
    for point in map(sh.Point, WAITING):
        need(before_cover.covers(point) and after_cover.covers(point), f'Uncovered waiting spot {point.wkt}')

    # Clip the actual scene triangles against the full parked bus envelope.
    # A roof panel can pass over the box with none of its vertices inside.
    clear = []
    for start, end, stop, paint, panel in PARKED:
        lane, = [f for f in data['yard'] if tuple(f['xz'][0]) == start and tuple(f['xz'][-1]) == end]
        meshes, (x, z, hw, hl, yaw) = parked(lane, stop, road, paint, panel)
        body = [m for m in meshes if m['name'] != 'Bus contact']
        bus_top = max(float(np.max(np.asarray(m['positions'])[:, 1])) for m in body)
        need(not coverage(tt).intersects(coverage(triangles(body))), 'Canopy touches physical bus in plan')
        zone = rectangle(x, z, hw + BUS_ENVELOPE_PAD, hl, yaw)
        pair = []
        for scene in (tb, tt):
            low = min((float(y.min()) for _, _, y in clipped_roof(scene, [zone])), default=math.inf)
            pair.append(round(low - bus_top, 3) if np.isfinite(low) else None)
            need(low > bus_top + .25, 'Roof encroaches within 0.25 m of the parked bus')
        clear.append(pair)
    report['bus_clearance_over_roof_m'] = clear

    # Sight lines. Standing and seated passengers to each parked bus's front
    # display, and drivers on each of three approach lanes to all seven bay signs.
    rays = []
    fronts = []
    for start, end, stop, paint, panel in PARKED:
        lane, = [f for f in data['yard'] if tuple(f['xz'][0]) == start and tuple(f['xz'][-1]) == end]
        _, (x, z, hw, hl, yaw) = parked(lane, stop, road, paint, panel)
        f = np.array([x, z]) + (hl - .15) * np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))])
        fronts.append((f[0], road(*f) + 2.75, f[1]))
    for w in WAITING:
        for h in (EYE, SEATED):
            eye = (w[0], walk(*w) + h, w[1])
            for f in fronts:
                rays.append(('passenger', eye, f))
    signs = _bay_signs(sites, walk)
    for start, _ in APPROACHES:
        for sight_height in (1.20, 2.14):
            eye = (start[0], road(*start) + sight_height, start[1])
            for s in signs:
                # Stop just short of the sign so its own box does not count.
                s = np.asarray(s) - .25 * (np.asarray(s) - eye) / np.linalg.norm(np.asarray(s) - eye)
                rays.append(('driver', eye, s))
    blocked = {'passenger': [0, 0, 0], 'driver': [0, 0, 0]}
    for kind, a, b in rays:
        before, after = hits(tb, a, b), hits(tt, a, b)
        blocked[kind][0] += 1
        blocked[kind][1] += before
        blocked[kind][2] += after
        need(not after or before, f'Current station blocks a {kind} sight line {np.round(a, 2)} -> {np.round(b, 2)}')
    report['sight_lines'] = {k: dict(rays=v[0], blocked_previous=v[1], blocked_current=v[2])
                             for k, v in blocked.items()}

    print(json.dumps(report, indent=1, ensure_ascii=False))
    if errors:
        raise SystemExit('FAIL: ' + '; '.join(errors))
    print('PASS')


def _bay_signs(sites, walk):
    """Centres of the hanging bay signs, from the unchanged layout code."""
    centres = []

    class Probe(shelters.Station):
        def sign(self, x, y, z, w, h, d, key, color, sides=2):
            if key == 'bus':
                centres.append(self.point(x, y, z))
            super().sign(x, y, z, w, h, d, key, color, sides)

    probe = Probe(walk)
    for key in shelters.BUS:
        probe.site(sites[key], False)
        probe.bus(3 if key == shelters.BUS[-1] else 2)
    return centres


if __name__ == '__main__':
    main()
