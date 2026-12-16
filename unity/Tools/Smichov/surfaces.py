"""Generate one connected roadway and keep cross-street and tram geometry.

Widths and paved margins are estimates. Every surface has a distinct polygon,
shared by rendering, tyre contact and prop placement. Always work in metres.
"""
from functools import lru_cache
import json

import numpy as np
import shapely as sh
from shapely import LineString, Polygon
from geometry import DATA, samples
from buildings import entrance_paths

OUTER = (-432, -2160, 336, 192)
CURB = .14
STEP = .005


def layer(name):
    return json.loads((DATA / (name+'.json')).read_text(encoding='utf-8'))


def polygon(feature):
    return Polygon(np.reshape(feature['outline'], (-1, 2)),
                   [np.reshape(r, (-1, 2)) for r in feature['holes']])


def merge(parts, simplify=.018):
    shape = sh.union_all(parts, grid_size=STEP)
    return sh.set_precision(sh.simplify(shape, simplify), STEP)


def ribbon(line, radius):
    return line.buffer(radius, quad_segs=5, join_style='round')


def width(f):
    """Approximate half-widths of individual carriageways from OSM classes."""
    if f['detail'] in ('primary','secondary','trunk','trunk_link'):
        return 3.52 if f['oneway'] else 4.12
    if f['detail'] in ('tertiary','unclassified'):
        return 3.20 if f['oneway'] else 3.64
    if f['detail']=='residential':
        return 2.90 if f['oneway'] else 3.15
    if f['detail']=='living_street':
        return 2.76
    return 2.12


@lru_cache(maxsize=1)
def make_layers():
    envelope = sh.set_precision(sh.box(*OUTER), STEP)
    roads, paths, plazas, tracks, gravel = [], [], [], [], []
    for f in layer('roads')['features']:
        if f['tunnel'] or f['detail'] in ('subway','disused','corridor'):
            continue
        line = LineString(f['xz'])
        d = f['detail']
        if f['kind'] in ('major_road','minor_road') or d in ('busway','living_street'):
            roads.append(ribbon(line, width(f)))
        elif d=='tram':
            tracks.append(ribbon(line, 1.43))
        elif d in ('footway','sidewalk','steps','cycleway'):
            paths.append(ribbon(line, .95 if d=='sidewalk' else .79))
        elif d=='pedestrian':
            plazas.append(ribbon(line,2.4))
        elif d in ('rail','track','path'):
            gravel.append(ribbon(line,1.42 if d=='rail' else .81))
    for f in layer('landuse'):
        if f['kind'] in ('pedestrian','platform'):
            plazas.append(polygon(f))
    # Preserve the playable corridor even at one-way road splits and tile seams.
    # Plzeňská's pedestrian apron is deliberately drivable for this game.
    a = samples()
    main = LineString(a[:,[1,3]])
    roads.append(ribbon(main, 3.10))
    road = merge(roads+tracks)
    road = sh.set_precision(road.buffer(.18,quad_segs=3).buffer(-.18,quad_segs=3).simplify(.05), STEP)
    road = sh.intersection(road, envelope, grid_size=STEP)
    # Clusters of cobblestones at the pedestrian area and two terminal aprons.
    stone = ribbon(LineString(a[a[:,0]<=95.104][:,[1,3]]), 3.50)
    stone = sh.intersection(sh.set_precision(stone, STEP), road, grid_size=STEP)
    asphalt = sh.difference(road, stone, grid_size=STEP)
    shoulders = road.buffer(1.38,quad_segs=3,join_style='mitre',mitre_limit=1.5)
    # In the urban centre, extend the stone apron to the front of the mapped
    # shops and station. A grass strip between the pavement and the doors
    # belongs on the residential climb, not in this plaza.
    urban = LineString(a[a[:,0] <= 590][:,[1,3]])
    for site in layer("buildings"):
        block = polygon(site)
        if block.distance(urban) < 52:
            plazas.append(block.buffer(2.85, quad_segs=2, join_style="mitre"))
    paths.extend(entrance_paths(road))
    apron = merge([shoulders,*paths,*plazas], .06)
    apron = sh.intersection(apron, envelope, grid_size=STEP)
    sidewalk = sh.difference(apron,road,grid_size=STEP)
    offroad = sh.difference(envelope,sh.union(road,sidewalk,grid_size=STEP),grid_size=STEP)
    loose = sh.intersection(merge(gravel,.07),offroad,grid_size=STEP).buffer(0)
    grass = sh.difference(offroad,loose,grid_size=STEP)
    return dict(road=road, asphalt=asphalt, stone=stone, sidewalk=sidewalk, grass=grass, gravel=loose)


if __name__ == '__main__':
    layers=make_layers()
    for name,value in layers.items():
        print(name, round(value.area), sh.get_num_coordinates(value), sh.is_valid(value))
    print('uncovered', LineString(samples()[:,[1,3]]).difference(layers['road']).length)
