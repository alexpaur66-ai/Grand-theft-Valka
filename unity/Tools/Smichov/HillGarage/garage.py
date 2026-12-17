"""The chosen hill garage, read from the game's own generators.

Target 35184422304286 is OSM way 50215454 (building=garage), on the right of
Pod Děvínem at route station 2788.1 m. Everything here is computed from the
committed bake inputs: the outline in data/buildings.json, the drawn door in
buildings.Building, and the collision rows street.obstacles() writes for it.
Nothing is measured on site. Run `python3 garage.py` to print site.json.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
if __name__ == '__main__':
    sys.path.insert(0, str(SMICHOV))

TARGET = '35184422304286'
WAY = 50215454
STATION_M = 2788.1           # Survey/targets.csv
WALL_HALF = .09              # street.obstacles() building wall half thickness
FLOOR_FINISH = .006         # thin concrete over the wheel surface
ROOF_SLAB = .20              # roof slab thickness below the eaves (m)


def building():
    import buildings
    city = buildings.City()
    for i, (record, shape) in enumerate(city.parcels):
        if record['id'] == TARGET:
            house = buildings.Building(record, shape, city.parts[i], city,
                                       defaultdict(buildings.Batch))
            return house
    raise LookupError(TARGET)


def wall_row(a, b):
    """The exact row street.obstacles() emits for one outline edge."""
    delta = np.asarray(b, float)-np.asarray(a, float)
    x, z = (np.asarray(a, float)+np.asarray(b, float))*.5
    length = float(np.linalg.norm(delta))
    return [float(x), float(z), WALL_HALF, length*.5+.03, float(np.degrees(np.arctan2(*delta)))]


@lru_cache(maxsize=1)
def site():
    house = building()
    descriptors = house.descriptors()
    face = house.primary
    doors = [bay for f, grade, direction in descriptors if f is face
             for bay in house.bays(f, grade, direction, house.base, house.eaves) if bay.entry]
    if len(doors) != 1 or doors[0].entry != 'garage':
        raise ValueError(f'Expected one drawn garage door on the primary face, got {doors}')
    return describe(house, face, doors[0])


def describe(house, face, bay):
    from geometry import elevation

    # Opening of the drawn door, as buildings.Building.mapped_door sizes it.
    # The former closed door sat on the raised footway. For the open bay
    # keep the original head and drop the threshold to the road profile.
    low = float(elevation(*face.xz(bay.center)))
    high = float(min(bay.ground+2.42, house.eaves-.27))
    half = float(min(1.56, bay.width*.5-.12))
    a = np.array([face.x, face.z])
    t = np.array([face.tx, face.tz])
    b = a+t*face.length
    # Outward normal: Wall.xz(u, d) moves to +d outside the house.
    n = np.asarray(face.xz(0, 1.0))-a
    n /= np.linalg.norm(n)
    centre = a+t*bay.center
    ring = np.reshape(house.shape.exterior.coords, (-1, 2))[:-1]
    depth = float(max(np.dot(p-a, -n) for p in ring))
    front = wall_row(a, b)
    piers = []
    for lo, hi in ((0., bay.center-half), (bay.center+half, face.length)):
        # Two short returns either side of the opening, same thickness and overlap rule.
        piers.append(wall_row(a+t*lo, a+t*hi))
    return dict(
        target=TARGET, way=WAY, station_m=STATION_M,
        outline=[[float(x), float(z)] for x, z in ring],
        face=dict(a=a.tolist(), b=b.tolist(), tangent=t.tolist(), outward=n.tolist(),
                  length=float(face.length)),
        door=dict(centre=centre.tolist(), along=float(bay.center), half_width=half,
                  sill=low, head=high, bay_width=float(bay.width)),
        house=dict(base=float(house.base), eaves=float(house.eaves), top=float(house.top),
                   bottom=float(house.bottom), height=float(house.height), style=house.style,
                   walls=house.walls, steel=house.steel, depth=depth),
        yaw_in=float(math.degrees(math.atan2(-n[0], -n[1]))),
        collision=dict(remove=[front], add=piers),
        ceiling=dict(height=float(house.eaves-ROOF_SLAB)),
    )


def ceiling_row(s=None):
    """Overhangs.csv region over the interior: x,z,halfWidth,halfLength,yaw,ceiling.

    The rectangle inscribed in the outline inset by the wall row thickness, in
    the door's frame (local X along the face, local Z out of the door).
    """
    s = s or site()
    t, n = np.asarray(s['face']['tangent']), np.asarray(s['face']['outward'])
    a = np.asarray(s['face']['a'])
    inner = inner_ring(np.asarray(s['outline']), WALL_HALF)
    u = np.sort((inner-a) @ t)
    d = np.sort((inner-a) @ n)
    u0, u1, d0, d1 = u[1], u[2], d[1], d[2]
    centre = a+t*(u0+u1)*.5+n*(d0+d1)*.5
    yaw = float(np.degrees(np.arctan2(n[0], n[1])))
    return [float(centre[0]), float(centre[1]), float((u1-u0)*.5), float((d1-d0)*.5), yaw,
            s['ceiling']['height']]


def inner_ring(ring, inset):
    """Keep corresponding corners in order even if the buffer flips winding."""
    ring = np.asarray(ring, float)
    inner = sh.Polygon(ring).buffer(-inset, join_style='mitre')
    pts = np.asarray(inner.exterior.coords)[:-1]
    if len(pts) != 4:
        raise ValueError('Expected four interior corners')
    order = np.argmin(np.linalg.norm(pts[:, None]-ring, axis=2), axis=0)
    if len(set(order)) != 4:
        raise ValueError('Unexpected garage footprint')
    return pts[order]


def lighting_csv(s=None):
    """Describe only the enclosed bay. The other camera ceilings are open canopies."""
    from geometry import elevation
    if s is None:
        s = site()
    door = s['door']
    centre = np.asarray(door['centre'])
    outward = np.asarray(s['face']['outward'])
    right = np.array([outward[1], -outward[0]])
    inside = inner_ring(np.asarray(s['outline']), WALL_HALF) - centre
    local = inside @ np.stack((right, -outward), axis=1)
    front, rear = np.split(local[np.argsort(local[:, 1])], 2)
    left, right_rear = rear[np.argsort(rear[:, 0])]
    half = np.ptp(front[:, 0]) * .5
    slope = (elevation(*(centre+right)) - elevation(*(centre-right))) * .5
    yaw = np.degrees(np.arctan2(*outward))
    header = ('x,z,yaw,frontHalfWidth,depth,ceiling,doorHalfWidth,doorHead,'
              'floorY,floorSlopeX,backLeft,backRight,backDepthLeft,backDepthRight')
    values = (*centre, yaw, half, max(rear[:, 1]), s['ceiling']['height'],
              door['half_width'], door['head'], door['sill']+FLOOR_FINISH, slope,
              left[0], right_rear[0], left[1], right_rear[1])
    digits = (4, 4, 9, 5, 5, 10, 7, 10, 7, 4, 5, 5, 5, 5)
    return header + '\n' + ','.join(f'{v:.{n}f}' for v, n in zip(values, digits)) + '\n'


def contacts(points, ceilings):
    """Preserve the three closed wall rows in order. Split just the front."""
    s = site()
    if not np.array_equal(points, s['outline']):
        raise ValueError('Garage outline order changed')
    ceilings.append(ceiling_row(s))
    return [wall_row(a, b) for a, b in zip(points, points[1:])] + s['collision']['add']


def floor_cut(tri, floor):
    """Clip the finished pavement and verge only where they enter the building.

    Preserve each original float32 edge at the road. Re-polygonising the whole
    layer would perturb faraway triangles and hand a different road to marking
    and plant placement. The floor inherits its material and grade from asphalt.
    """
    outline = np.asarray(site()['outline'])
    lo, hi = outline.min(axis=0), outline.max(axis=0)
    mask = np.all((tri.max(axis=1) > lo) & (tri.min(axis=1) < hi), axis=1)
    if not mask.any():
        return tri
    building = sh.Polygon(outline)
    mask[mask] = sh.intersects(sh.polygons(tri[mask]), building)
    cells = sh.polygons(tri[mask].astype(float))
    outside = triangulate(sh.difference(cells, building))
    inside = triangulate(sh.intersection(cells, building))
    if not len(inside):
        return tri
    if abs(sh.area(cells).sum()-area(outside)-area(inside)) > .002:
        raise ValueError('Gap or overlap in garage apron')
    floor.append(inside)
    return np.concatenate([tri[~mask], outside])


def area(tri):
    a, b = tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]
    return np.sum(a[:, 1]*b[:, 0]-a[:, 0]*b[:, 1], dtype=float)*.5


def triangulate(parts):
    faces = sh.get_parts(sh.constrained_delaunay_triangles(parts))
    faces = sh.orient_polygons(faces, exterior_cw=True)
    return sh.get_coordinates(faces).reshape(-1, 4, 2)[:, :3].astype('<f4')


def open_kerb(edges):
    """Trim the granite at the garage. Preserve all neighbouring UV indices."""
    s = site()
    near = np.flatnonzero(np.linalg.norm(edges.mean(axis=1)-s['door']['centre'], axis=1) < 3)
    # A cut ends under each pier, with up to one surviving piece per edge.
    visible = np.ones(len(edges), dtype=bool)
    if len(near):
        kept = sh.difference(sh.linestrings(edges[near]), sh.Polygon(s['outline']))
        visible[near] = ~sh.is_empty(kept)
        edges[near[visible[near]]] = sh.get_coordinates(kept).reshape(-1, 2, 2)
    return edges[visible], np.flatnonzero(visible)


if __name__ == '__main__':
    out = dict(site(), overhang=ceiling_row())
    text = json.dumps(out, indent=1)
    (HERE/'site.json').write_text(text+'\n', encoding='utf-8')
    from geometry import RES
    (RES/'CoveredLighting.csv').write_text(lighting_csv(), encoding='utf-8', newline='\n')
    print(text)
