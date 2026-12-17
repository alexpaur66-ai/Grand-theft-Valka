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

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))
sys.path.append(str(HERE))

TARGET = '35184422304286'
WAY = 50215454
STATION_M = 2788.1           # Survey/targets.csv
WALL_HALF = .09              # street.obstacles() building wall half thickness
ROOF_SLAB = .20              # proposed roof slab thickness below the eaves (m)


@lru_cache(maxsize=1)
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
    bay = doors[0]
    # Opening of the drawn door, as buildings.Building.mapped_door sizes it.
    low = float(bay.ground)
    high = float(min(low+2.42, house.eaves-.27))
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
    from bay import inner_ring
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


if __name__ == '__main__':
    out = dict(site(), overhang=ceiling_row())
    text = json.dumps(out, indent=1)
    (HERE/'site.json').write_text(text+'\n', encoding='utf-8')
    print(text)


@lru_cache(maxsize=1)
def door_paint():
    """The paint of the closed door the bake draws here today (kept for the raised leaf)."""
    from unittest.mock import patch
    import buildings
    house = building()
    seen = []
    real = buildings.Building.mapped_door

    def spy(self, face, bay, style):
        if self is house:
            seen.append(style)
        return real(self, face, bay, style)
    with patch.object(buildings.Building, 'mapped_door', spy):
        house.bake()
    if len(seen) != 1:
        raise ValueError(f'Expected one drawn door, saw {seen}')
    return ('b5dbcd', 'fcf3ee', 'effbfe', 'fef1ed', 'ebf3ff', 'bcd4df', 'f0c1ae', 'f0f4ff')[seen[0]]
