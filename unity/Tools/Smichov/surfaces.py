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
from konvarce_grade import SPUR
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


def north_stops(terminal):
    """Three mapped stop poles on the south side of Ostrovského."""
    points = {p['id']: (p['x'], p['z']) for p in terminal['stops']}
    return [points[i] for i in ('17598127348954', '17598127348955', '17596904337483')]


def station_aprons(terminal):
    """Estimated station paving from each stairhead to its boarding kerb."""
    # The three diagonal bus bays taper into a common apron at the metro.
    # The road mask always cuts through this, leaving separate islands.
    # Leave the mapped tree beside E5 and the annex on their original verge.
    annex = polygon(terminal['annex'][0]).buffer(.18, join_style='mitre')
    plaza = Polygon([(1, -370), (16, -366), (30, -361), (60, -339), (79, -342),
                     (82, -372), (44, -396), (19, -415), (8, -412)])
    yield plaza.difference(annex)
    for roof in terminal['bus'] + terminal['metro']:
        yield polygon(roof).buffer(1.65, quad_segs=2).difference(annex)
    for platform in terminal['platforms']:
        yield polygon(platform).buffer(2.60, quad_segs=2)
    # The stop points lie between the kerb and the separate mapped walk.
    # Fit a waiting area from one to the other without moving the signs.
    street, = [f for f in terminal['street'] if f['id'] == 35184466927010]
    line = LineString(street['xz'])
    for stop in north_stops(terminal):
        foot = line.interpolate(line.project(sh.Point(stop)))
        direction = np.array(foot.coords[0]) - stop
        direction /= np.linalg.norm(direction)
        yield LineString([stop - 3.4 * direction, stop + 5.2 * direction]).buffer(
            5.6, cap_style='flat')


def courtyard_links():
    """Join all three Ženské domovy paths to the Ostrovského pavement.

    The centre path ends 1.07 m short after buffering. The side paths
    miss by 0.95 and 1.18 m. Continue their bearings into the existing
    pavement. The last few metres are estimates at the game kerb width.
    Endpoints from OSM 377460100 and 377460101 in Domovy/sources.json.
    """
    for path in (((-101.12, -353.69), (-101.55, -351.04)),
                 ((-80.91, -349.77), (-81.41, -346.97)),
                 ((-60.99, -345.93), (-61.51, -342.94))):
        yield LineString(path).buffer(.79, cap_style='flat')


def radlicka_apron():
    """Public pavement between the Radlická machines and the mapped walk.

    Follow the angled boundary of lawn 35184690991909 (landuse.json).
    Close against three vertices and two interpolated points of sidewalk
    35184513782120 (roads.json). The hard finish is an estimate. See
    Terminal/README.md for the four mapped service points on this corner.
    """
    walk = [(-118., -357.005), (-121.39, -357.67), (-131.76, -360.54),
            (-133.68, -363.03), (-133.68, -366.48), (-130.283, -377.)]
    lawn = [(-130.032, -375.096), (-128.88, -374.713), (-130.992, -368.585),
            (-126.383, -363.798), (-118.894, -362.074)]
    return Polygon(walk + lawn)


@lru_cache(maxsize=1)
def south_court_apron():
    """Ženské domovy parking surface, including its preserved planting islands."""
    plan = json.loads((DATA.parent / 'SouthCourt/court.json').read_text(encoding='utf-8'))
    # Split the apron edge where the two gate pavements meet grass. Without
    # shared vertices the three surfaces round the junctions independently
    # on the 5 mm grid, leaving two narrow holes in the actual triangle mesh.
    corners = sh.MultiPoint([(-62.905, -418.725), (-55.925, -418.050)])
    return sh.snap(polygon(plan['apron']), corners, STEP)


def e2_pavement(base):
    """Keep the Anděl E2 stairhead clear and connect its public walks.

    Keep the existing mapped bend north of the walls (OSM 141693320).
    Follow 141693321 into the mouth, as recorded in DomovyEdge/sources.json
    (ODbL 1.0). The short 2 m connection to the eastern kerb is estimated.
    """
    east = LineString([(-27.90, -414.57), (-26.60, -418.70),
                       (-25.45, -419.90), (-24.35, -419.94)])
    # Keep both metro sign feet on a shallow landing at the open west end.
    landing = LineString([(-41.16, -421.57), (-37.84, -420.78)]).buffer(
        1.0, cap_style='flat')
    # Keep a 25 cm paved kerb strip continuous. Cutting into the road
    # boundary introduces new vertices and cracks at the rounded grid.
    kerb = base['road'].buffer(.25, quad_segs=3)
    old = sh.difference(sh.box(-40.12, -424.70, -24.95, -419.73), kerb, grid_size=STEP)
    link = sh.difference(sh.union(ribbon(east, 1.0), landing, grid_size=STEP),
                         kerb, grid_size=STEP)
    walk = sh.union(sh.difference(base['sidewalk'], old, grid_size=STEP), link, grid_size=STEP)
    grass = sh.difference(sh.union(base['grass'], old, grid_size=STEP), link, grid_size=STEP)
    return walk, grass


def south_hill_links():
    """Meet two villa slab walks and one garage from the existing sidewalk.

    The villa links stop at the starts of the decorative runs in
    Terminal/hillplots.py. The garage apron ends at the generated entrance
    of footprint 35184422304420. These are inferred surface finishes.
    """
    links = (
        (((-6.95, -2011.80), (-6.25, -2011.53)), .43),
        (((-2.93, -2020.60), (-1.96, -2020.17)), .43),
        (((-18.09, -2007.00), (-20.87, -2008.1475)), 1.33),
    )
    for path, half_width in links:
        yield LineString(path).buffer(half_width, cap_style='flat')


def extend(base):
    """Add the out-of-corridor sites without reshaping unrelated streets.

    Simplifying a different union moves old kerb vertices and changes tyre
    heights on the hill. Join the new roads and walkways after that step.
    """
    t = layer('terminal')
    # Continue beyond the southern recovery line so the road reaches the
    # terrain seam. The pinned extract and grade share this same alignment.
    paving = [ribbon(LineString(SPUR), 3.15)]
    for feature in t['street'] + t['yard']:
        paving.append(ribbon(LineString(feature['xz']), width(feature)))
    for feature in t['track']:
        paving.append(ribbon(LineString(feature['xz']), 1.43))
    footways = [ribbon(LineString(f['xz']), .95 if f['detail'] == 'sidewalk' else .79)
                for f in t['path'] if not f['tunnel']]
    extension = merge(paving)
    shoulders = extension.buffer(1.38, quad_segs=3, join_style='mitre', mitre_limit=1.5)
    apron = merge([shoulders, *footways, *station_aprons(t)], .06)
    envelope = sh.set_precision(sh.box(*OUTER), STEP)
    extra = sh.intersection(extension, envelope, grid_size=STEP)
    # Keep the existing access loop and use the exact apron outline and hole.
    # The apron joins after simplifying so the gate and island edges stay put.
    extra = sh.union(extra, south_court_apron(), grid_size=STEP)
    road = sh.union(base['road'], extra, grid_size=STEP)
    additions = sh.intersection(apron, envelope, grid_size=STEP)
    # Join access links after simplifying the extensions to keep the kerbs.
    additions = sh.union_all([additions, *courtyard_links(), *south_hill_links(),
                               radlicka_apron()], grid_size=STEP)
    # Keep the original corridor for seeded planting and resident placement.
    sidewalk, grass = e2_pavement(base)
    walkway = sh.union(sidewalk, additions, grid_size=STEP)
    cover = sh.union(extra, additions, grid_size=STEP)
    return dict(road=road, asphalt=sh.union(base['asphalt'], extra, grid_size=STEP),
                stone=base['stone'], sidewalk=sh.difference(walkway, road, grid_size=STEP),
                grass=sh.difference(grass, cover, grid_size=STEP),
                gravel=sh.difference(base['gravel'], cover, grid_size=STEP))


@lru_cache(maxsize=1)
def district():
    """Keep the established tile layout outside the two new road tiles."""
    return extend(make_layers(include_extensions=False))


@lru_cache(maxsize=2)
def make_layers(include_extensions=True):
    if include_extensions:
        from DriveLinks import corridor
        from AndelLoop import loop as andel_loop
        return andel_loop.extend(corridor.extend(district()))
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
