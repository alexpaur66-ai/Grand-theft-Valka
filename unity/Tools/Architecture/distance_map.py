"""OSM background extraction, clearance checks and side-street collisions."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
import struct
import sys
import math

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Smichov'))
from geometry import DATA, RES, samples
from surfaces import OUTER, layer, polygon

SITES = HERE / 'distance-sites.json'
COLLISIONS = DATA / 'distance-collisions.json'
CROP = (-693, -2348, 606, 448)
ACTIVE = sh.box(*OUTER)
ROAD = sh.LineString(samples()[:, [1, 3]])
# Exclude already modelled buildings even if a wing extends beyond OUTER.
PRESENT = {r['id'].split('-')[0] for r in layer('buildings')}
# Mapped bus platforms beneath these roofs need open walkable space.
# Terminal/build.py supplies the overhead structures and pillar collisions.
CANOPIES = {r['id'] for r in layer('terminal')['bus']}
# Outer blocks that Houses.bytes now draws as full houses (Smichov/EdgeHouses). They stay in the site list so that
# every wall row in Ground.bytes after distance-collisions keeps its index; distance.py does not draw them.
PROMOTED_FILE = HERE.parent / 'Smichov/EdgeHouses/promoted.json'
PROMOTED = set(json.loads(PROMOTED_FILE.read_text(encoding='utf-8'))) if PROMOTED_FILE.is_file() else set()


def read_ground():
    """Only build on unpaved sites. Keep the actual terrain boundary to
    stitch the scenery without a visible step at the edge of the map."""
    data = gzip.decompress((RES / 'Ground.bytes').read_bytes())
    header, groups, count = struct.unpack_from('<4sII', data)
    if header != b'PG01':
        raise ValueError('Expected PG01')
    offset, paving, edges, terrain = 12, [], [], []
    x0, z0, x1, z1 = OUTER
    for _ in range(groups):
        kind, n = struct.unpack_from('<BI', data, offset)
        offset += 5
        points = np.frombuffer(data, '<f4', n * 9, offset).reshape(-1, 3)
        offset += 36 * n
        if kind != 3:
            paving.append(points[:, [0, 2]].reshape(-1, 3, 2))
        else:
            terrain.append(points.reshape(-1, 3, 3))
        edge = ((points[:, 0] == x0) | (points[:, 0] == x1) |
                (points[:, 2] == z0) | (points[:, 2] == z1))
        if edge.any():
            edges.append(points[edge])
    if len(data) != offset + count * 20:
        raise ValueError('Incomplete PG01')
    walls = np.frombuffer(data, '<f4', 5 * count, offset).reshape(-1, 5)
    return (sh.STRtree(sh.polygons(np.concatenate(paving))),
            np.unique(np.concatenate(edges), axis=0), walls, np.concatenate(terrain))


def boxes(rows):
    for x, z, w, h, angle in rows:
        a = math.radians(angle)
        u = np.array([math.sin(a), math.cos(a)]) * h
        v = np.array([math.cos(a), -math.sin(a)]) * w
        yield sh.Polygon([[x, z] + t*u + r*v for t, r in [(1, 1), (1, -1), (-1, -1), (-1, 1)]])


class Clearance:
    def __init__(self):
        self.paving, self.perimeter, self.walls, self.terrain = read_ground()
        self.blocks = sh.STRtree([polygon(r) for name in ('buildings', 'parts') for r in layer(name)])
        self.solids = sh.STRtree([p for name in ('fixture-collisions', 'foliage-collisions')
                                  for p in boxes(layer(name))])

    def clear(self, site):
        return not (site.distance(ROAD) <= 140 or
                    len(self.blocks.query(site, predicate='dwithin', distance=.18)) or
                    len(self.solids.query(site, predicate='dwithin', distance=.38)) or
                    len(self.paving.query(site, predicate='dwithin', distance=.24)))


def extract(path, clearance):
    """Reuse the exact Protomaps release, projection and tile join rules."""
    sys.path.insert(0, str(DATA))
    from extract_surroundings import gather, polygons, metric, flat
    pieces, properties, _ = gather(path)
    crop = sh.box(*CROP)
    candidates = []
    for key in sorted(pieces):
        ident, kind = key
        p = properties[key]
        if kind != 'building' or str(ident) in PRESENT | CANOPIES or p.get('min_height', 0) > 0:
            continue
        merged = sh.union_all(pieces[key], grid_size=1).simplify(.75)
        for i, shape in enumerate(sorted(polygons(merged), key=lambda s: -s.area)):
            raw = metric(shape)
            if raw.area < 21.5 or not crop.intersects(raw) or raw.distance(ROAD) <= 140:
                continue
            # Recess adjoining walls slightly to separate the individually
            # simplified plots. Drop an ambiguous site instead of moving it.
            site = raw.buffer(-.208, quad_segs=1, join_style='mitre').simplify(.24)
            site = sh.set_precision(site, .001)
            if site.geom_type != 'Polygon' or site.is_empty or not site.is_valid or site.area < 19:
                continue
            if not clearance.clear(site):
                continue
            site = sh.orient_polygons(site)
            name = str(ident) if i == 0 else f'{ident}-{i + 1}'
            candidates.append((name, site, p.get('height', 0)))
    tree = sh.STRtree([site for _, site, _ in candidates])
    selected, records = set(), []
    # Prefer the larger map feature if two source outlines occupy one plot.
    for i in sorted(range(len(candidates)), key=lambda j: -candidates[j][1].area):
        name, site, height = candidates[i]
        if any(j in selected for j in tree.query(site, predicate='dwithin', distance=.22)):
            continue
        selected.add(i)
        records.append(dict(id=name, height=height, outline=flat(site.exterior),
                            holes=[flat(r) for r in site.interiors]))
    records.sort(key=lambda r: r['id'])
    SITES.write_text('[\n' + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in records)
                     + '\n]\n', encoding='utf-8')


def walls(site):
    if not ACTIVE.intersects(site):
        return
    for ring in [site.exterior, *site.interiors]:
        points = list(ring.coords)
        for (x0, z0), (x1, z1) in zip(points, points[1:]):
            if not sh.LineString([(x0, z0), (x1, z1)]).intersects(ACTIVE):
                continue
            length = math.hypot(x1-x0, z1-z0)
            if length < .005:
                continue
            yield [round((x0+x1)/2, 4), round((z0+z1)/2, 4), .079,
                   round(.5*length+.023, 5), round(math.degrees(math.atan2(x1-x0, z1-z0)), 6)]


def verified(clearance, check=False, linked=False):
    records = json.loads(SITES.read_text(encoding='utf-8'))
    sites = [polygon(r) for r in records]
    tree = sh.STRtree(sites)
    for i, (site, record) in enumerate(zip(sites, records)):
        # A promoted block overlaps the house that replaced it, so it skips the present/clear test.
        if not (site.is_valid and site.exterior.is_ccw and site.area >= 19 and
                (record['id'] in PROMOTED or
                 record['id'].split('-')[0] not in PRESENT | CANOPIES and clearance.clear(site))):
            raise ValueError('Site no longer clear ' + record['id'])
        if set(tree.query(site, predicate='dwithin', distance=.22)) != {i}:
            raise ValueError('Overlapping distance sites ' + record['id'])
    collision = [row for site in sites for row in walls(site)]
    if not collision or max(row[3] for row in collision) >= 250:
        raise ValueError('Invalid collision data')
    for record, site in zip(records, sites):
        # The walls of a promoted block lie inside the house that replaced it: skip only the house test.
        own = record['id'] in PROMOTED
        for box in boxes(list(walls(site))):
            if (len(clearance.paving.query(box, predicate='intersects')) or
                    len(clearance.solids.query(box, predicate='intersects')) or
                    (not own and len(clearance.blocks.query(box, predicate='intersects')))):
                raise ValueError(f'Collision intrudes into another feature near {box.centroid}')
    if check or linked:
        if collision != json.loads(COLLISIONS.read_text()):
            raise ValueError('Regenerate distance-collisions.json')
    else:
        COLLISIONS.write_text(json.dumps(collision, separators=(',', ':')) + '\n')
    if linked:
        actual = set(map(tuple, clearance.walls))
        if not all(tuple(row) in actual for row in np.array(collision, dtype='<f4')):
            raise ValueError('Rebuild Ground.bytes after adding the distance collisions')
    print(f'{len(sites)} additional plots including {sum(s.intersects(ACTIVE) for s in sites)}'
          f' touching the playable rectangle and {len(collision)} solid wall segments.')
    return list(zip(records, sites))


if __name__ == '__main__':
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--extract', type=Path, help='Path to the original prague.pmtiles')
    cli.add_argument('--check', action='store_true')
    cli.add_argument('--linked', action='store_true', help='Also verify that PG01 contains all new walls')
    args = cli.parse_args()
    state = Clearance()
    if args.extract:
        extract(args.extract, state)
    verified(state, args.check, args.linked)
