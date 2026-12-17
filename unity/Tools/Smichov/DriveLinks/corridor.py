"""Playable Franty Kocourka and Pod Kesnerkou, in district metres.

The alignment is the mapped one-way pair from the OSM snapshot (ODbL).
Carriageway and footway widths and the junction apron are game estimates.
"""
from functools import lru_cache
import json

import numpy as np
import shapely as sh

from . import link

STEP = .005                   # same 5 mm plan grid as surfaces.py
SHOULDER = 1.38               # raised mosaic, including the granite kerb
PINCH = ('35185747734320', '35184422299113')


@lru_cache(maxsize=1)
def centre():
    return link.centreline(link.snapshot())


def ease(fraction):
    t = np.clip(fraction, 0, 1)
    return t*t*(3 - 2*t)


@lru_cache(maxsize=1)
def paving():
    """Return the asphalt and the whole paved footprint, including shoulders."""
    line = centre()
    edge = line.buffer(link.HALF_WIDTH, cap_style='flat', quad_segs=6).segmentize(1.)
    points = sh.get_coordinates(edge)
    stations = sh.line_locate_point(line, sh.points(points))
    offsets = points - sh.get_coordinates(sh.line_interpolate_point(line, stations))
    # Blend into the two 5.8 m stubs. On the inside of the first long bend,
    # make room for the kerb between the carriageway and a mapped outbuilding.
    ends = np.minimum(stations, line.length - stations)
    taper = ease((stations - 66)/10) * ease((98 - stations)/11)
    change = .45*ease(1 - ends/9) - .30*taper*(offsets[:, 1] < 0)
    edge = sh.Polygon(points + offsets * (change/link.HALF_WIDTH)[:, None])
    node = sh.Point(link.node_xz(link.snapshot(), link.JUNCTION))
    asphalt = sh.set_precision(edge.union(node.buffer(link.APRON)).simplify(.012), STEP)
    apron = asphalt.buffer(SHOULDER, quad_segs=4)
    sites = json.loads((link.SMICHOV.parent/'Architecture/distance-sites.json').read_text(encoding='utf-8'))
    plots = [sh.Polygon(np.reshape(r['outline'], (-1, 2))) for r in sites if r['id'] in PINCH]
    if len(plots) != len(PINCH):
        raise ValueError('Recheck road shoulders against the distant house footprints')
    # Preserve the turf at the two close foundations. The opposite footway
    # carries a continuous pedestrian route through both narrow points.
    apron = sh.set_precision(apron.difference(sh.union_all(plots).buffer(.258)).simplify(.008), STEP)
    if not apron.covers(asphalt) or apron.boundary.distance(asphalt) < .19:
        raise ValueError('Footway is narrower than the granite kerb')
    return asphalt, apron


def extend(base):
    """Replace the two isolated end caps and a strip of turf in one partition."""
    link_road, apron = paving()
    road = sh.union(base['road'], link_road, grid_size=STEP)
    # Include the old asphalt when joining the aprons. Cutting around a
    # rounded end cap twice can leave tiny seams in the shared kerb edge.
    hard = sh.union_all([base['road'], base['sidewalk'], apron], grid_size=STEP)
    return dict(road=road, asphalt=sh.union(base['asphalt'], link_road, grid_size=STEP),
                stone=base['stone'], sidewalk=sh.difference(hard, road, grid_size=STEP),
                grass=sh.difference(base['grass'], apron, grid_size=STEP),
                gravel=base['gravel'])


def active(tile):
    return tile[1] == -1392 and tile[0] in (-240, -48)


@lru_cache(maxsize=1)
def contours():
    """Refine the turn and banks without T-junctions between mesh densities.

    West of X = -48 the height grid has 12 m cells. The existing street and
    tiles to the north and south have 6 m cells. Split to 1.5 m beside the
    new carriageway. Include each neighbour's vertices on the coarser side
    before clipping the same cells to every material.
    """
    asphalt, _ = paving()
    sh.prepare(asphalt)
    cells = []
    for start, stop, size in [(-240, -48, 12), (-48, 144, 6)]:
        squares = [(x, z, size) for z in range(-1392, -1200, size)
                   for x in range(start, stop, size)]
        while squares:
            leaves = []
            x, z, step = np.asarray(squares).T
            distance = sh.distance(asphalt, sh.box(x, z, x+step, z+step))
            split = distance < {12: 50, 6: 24, 3: 7, 1.5: 0}[step[0]]
            for (x, z, w), refine in zip(squares, split):
                # End the refinement a cell before the stock eastern
                # facades. Their unchanged outside triangles carry porches.
                stop_x = -24 if z < -1368 else -18
                if -1362 <= z < -1344:
                    stop_x = -6
                elif -1272 <= z < -1242:
                    stop_x = -12
                if refine and x < stop_x:
                    leaves.extend((x+u, z+v, w/2) for v in (0, w/2) for u in (0, w/2))
                else:
                    cells.append((start, x, z, w))
            squares = leaves
    pitch = 1.5
    knots = {(x+u, z+v) for _, x, z, w in cells for u in (0, w) for v in (0, w)}
    knots.update((x, z) for x in range(-240, -48, 6) for z in (-1392, -1200))
    result = {-240: [], -48: []}
    for start, x, z, w in cells:
        ring = []
        for a, b, dx, dz in ((x+w, z, 0, 1), (x+w, z+w, -1, 0),
                             (x, z+w, 0, -1), (x, z, 1, 0)):
            for i in range(int(w/pitch)):
                p = (a + dx*i*pitch, b + dz*i*pitch)
                if p in knots:
                    ring.append(p)
        result[start].append(sh.Polygon(ring))
    return {x: np.asarray(cells) for x, cells in result.items()}
