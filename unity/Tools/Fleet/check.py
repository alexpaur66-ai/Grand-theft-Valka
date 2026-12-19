"""Check the installed parked-car geometry and world collisions without writing."""
import gzip
import json
import struct
from collections import Counter

import numpy as np
import shapely as sh

from parking import (BOXFILE, COURT_NAME, HILL_NAME, RESOURCE, RES, STREET_FLEET_COUNT,
                     footprint, layer, plan, samples, south_boxes)


def garage_floor(route):
    """Reproduce the sheltered asphalt group added after the road tiles."""
    from HillGarage import garage
    from street import build_ground, tiles, triangles
    from surfaces import make_layers

    layers = make_layers()
    footprint = sh.Polygon(garage.site()['outline'])
    floor = []
    for tile in tiles():
        bounds = sh.box(*tile)
        if not bounds.intersects(footprint):
            continue
        for name in ('sidewalk', 'grass'):
            tri = triangles(layers[name], tile, route.distance(bounds) < 170)
            if tri is not None:
                garage.floor_cut(tri, floor)
    ground = []
    build_ground([], ground, np.concatenate(floor), 'asphalt', 'Pod Děvínem garage')
    return ground[0][1]


def check_ground(sites):
    rows = json.loads(BOXFILE.read_text(encoding='utf-8'))
    street = STREET_FLEET_COUNT
    court = south_boxes()
    hill = street + len(court)
    HILL_COUNT = sum(b.street == HILL_NAME for b in sites)
    if (any(b.street in (COURT_NAME, HILL_NAME) for b in sites[:street])
            or rows[street:hill] != court or any(b.street != COURT_NAME for b in sites[street:hill])
            or not sites[hill:] or any(b.street != HILL_NAME for b in sites[hill:hill + HILL_COUNT])
            or any(b.street == HILL_NAME for b in sites[hill + HILL_COUNT:])):
        raise ValueError('Expected original street cars, south court selection, hill cars, then survey cars')
    if rows != [b.box for b in sites]:
        raise ValueError('Rebuild the fleet after changing streets, buildings or obstacles')
    with gzip.open(RES/'Ground.bytes') as f:
        magic, groups, n = struct.unpack('<4sII', f.read(12))
        if magic != b'PG01':
            raise ValueError('Unexpected ground format')
        asphalt = []
        for _ in range(groups):
            layer_id, count = struct.unpack('<BI', f.read(5))
            data = f.read(count*36)
            if layer_id == 0:
                asphalt.append(np.frombuffer(data, '<f4').reshape(-1,3,3))
        walls = np.frombuffer(f.read(), '<f4').reshape(n,5)
    # The private apron is not a street parking candidate. Check its
    # exact triangles separately and keep the full street comparison below.
    line = sh.LineString(samples()[:,[1,3]])
    # A separate sett group may follow the garage. Keep the last asphalt
    # group tied to the precise garage floor regardless of later finishes.
    if not asphalt or not np.array_equal(asphalt[-1], garage_floor(line)):
        raise ValueError('Fleet garage floor differs from Ground.bytes')
    ground = np.vstack(asphalt[:-1])
    road = sites[0].road
    # Match triangle vertices rather than a separate analytical ground model.
    if not np.array_equal(ground[:, :, (0,2)], road.points) or not np.allclose(
            ground[:,:,1], road.y0[:,None] + np.sum(
                (road.points - road.points[:,:1])*road.grad[:,None,:], axis=-1), atol=1.e-6, rtol=0):
        raise ValueError('Fleet parking surface differs from Ground.bytes')
    boxes = Counter(map(tuple, walls))
    for row in np.array(rows, dtype='<f4'):
        if boxes.pop(tuple(row), 0) != 1:
            raise ValueError(f'Expected exactly one obstacle for {row}')
    solids = sh.STRtree([footprint(*row) for row in boxes])
    rail = sh.union_all([sh.LineString(f['xz']) for f in layer('roads')['features'] if f['detail']=='tram'])
    rail_gap = min(b.outline.distance(rail) for b in sites)
    route_gap = min(b.outline.distance(line) for b in sites)
    if rail_gap < 2.35 or route_gap < 1.30:
        raise ValueError('Blocked tram or driving route')
    if any(len(solids.query(b.outline, predicate='intersects')) for b in sites):
        raise ValueError('Parked car overlaps another obstacle')
    print(f'{len(rows)} collision boxes in PG01. Minimum gaps to GT line {route_gap:.3f} m, tracks {rail_gap:.3f} m')


def positions():
    # Full mesh decoding, textures and winding are checked by Checks/Packs.
    with gzip.open(RESOURCE/'Parked.bytes') as f:
        magic, size = struct.unpack('<4sI', f.read(8))
        if magic != b'PD01':
            raise ValueError('Unexpected parked-car format')
        for item in json.loads(f.read(size))['batches']:
            count = item['nv']
            points = np.frombuffer(f.read(count*12),'<f4').reshape(-1,3)
            stride = 12 + 8*item['hasUV'] + 4*item['hasColor']
            f.read(stride*count + 4*item['ni'])
            yield item['name'].split()[-1], points


def check_mesh(sites):
    centers = sh.STRtree(sh.points([b.xz for b in sites]))
    gaps = []
    hill_shadows = set()
    edges = []
    for key, points in positions():
        indices = centers.nearest(sh.points(points[:,(0,2)]))
        for k in np.unique(indices):
            b = sites[k]
            p = points[indices==k]
            if key == 'Contact':
                if b.street == HILL_NAME:
                    lift = p[:,1] - b.road.height(p[:,(0,2)])
                    if np.max(abs(lift - .013)) > .0001:
                        raise ValueError(f'Hill contact shadow leaves the asphalt at {b.station:.1f} m')
                    hill_shadows.add(k)
                continue
            local = (p[:,(0,2)]-b.xz) @ b.frame.T
            if np.any(np.abs(local) > b.model.envelope):
                raise ValueError(f'Body geometry outside the car box at {b.station:.1f} m')
            if key != 'Trim':
                continue
            # Both ends of the flat tread at six o'clock are stored in the
            # exported tyre mesh. At least one must meet the actual road.
            # Invert the complete parking pose, including the hill grade.
            origin = np.array([b.xz[0],b.y,b.xz[1]])
            wheel = (p-origin) @ b.normal.T
            for x,z in b.hubs:
                tread = p[(np.abs(wheel[:,0]-x)<.12) & (np.abs(wheel[:,2]-z)<.002)]
                if len(tread) < 2:
                    raise ValueError(f'Missing tread at {b.station:.1f} m')
                delta = tread[:,1] - b.road.height(tread[:,(0,2)])
                if not -.003 < min(delta) < .0002:
                    raise ValueError(f'Missing, buried or floating tyre at {b.station:.1f} m')
                if b.street == HILL_NAME:
                    # The new hatches are on a 9–10 % grade. Check both
                    # shoulders of each exported tyre.
                    across = ((tread-origin) @ b.normal.T)[:,0]-x
                    for side in (-1, 1):
                        loaded = delta[side * across > .05]
                        if len(loaded) == 0 or not -.003 < min(loaded) < .0002:
                            raise ValueError(f'Unsupported tread edge at {b.station:.1f} m')
                        edges.append(min(loaded))
                gaps.append(min(delta))
    hills = {i for i, b in enumerate(sites) if b.street == HILL_NAME}
    if hill_shadows != hills or len(edges) != 8 * len(hills):
        raise ValueError('Missing hill contact shadows or tyres')
    print(f'{len(hills)} hill shadows and {len(edges)} tread edges, compression '
          f'{-1000*max(edges):.3f} to {-1000*min(edges):.3f} mm')
    if len(gaps) != 4*len(sites):
        raise ValueError('Unexpected wheel count')
    print(f'{len(gaps)} tyre contacts. Peak compression {-1000*min(gaps):.2f} mm')


if __name__ == '__main__':
    bays, _ = plan()
    check_ground(bays)
    check_mesh(bays)
