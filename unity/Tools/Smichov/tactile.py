"""Bake the mapped tactile paving at Anděl onto the existing sidewalk faces.

Positions derive from OpenStreetMap contributors, ODbL 1.0. Dimensions, colours
and the tile pattern are illustrative. See Tactile.md for the evidence and fit.
"""
import argparse
import gzip
import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import shapely as sh

from data.projection import xz
from fixtures import rectangle
from geometry import HERE, RES, write_pack
from markings import PavedFaces, Strips

EXTRACT = HERE.parent / 'OverheadEvidence/osm-overhead-extract.json'
WAYS = {'A': 150818836, 'B': 150818802, 'C': 152460947, 'D': 491796845}
# Distances from the mapped track-facing edge. See the curb offsets in Tactile.md.
SETBACK = {'A': .98, 'B': .58}
WIDTH, LIFT = .48, .006
PACK, TILE = 'Tactile.bytes', 'TactilePaving.png'


def platforms():
    source = json.loads(EXTRACT.read_text(encoding='utf-8'))
    ways = {w['id']: w for w in source['features'] if w['type'] == 'way'}
    result = {}
    for ref, way in WAYS.items():
        obj = ways[way]
        tags = obj['tags']
        required = {'railway': 'platform', 'tram': 'yes', 'ref': ref,
                    'tactile_paving': 'yes' if ref in SETBACK else 'no'}
        if not required.items() <= tags.items():
            raise ValueError(f'Review the platform tags for OSM way {way}')
        ring = [xz(*source['nodes'][str(n)]) for n in obj['nodes']]
        if ring[0] != ring[-1] or not sh.Polygon(ring).is_valid:
            raise ValueError(f'Invalid platform ring for OSM way {way}')
        result[ref] = sh.Polygon(ring)
    return result


def ground(sites):
    # Read the same PG01 triangles and oriented obstacle boxes as DistrictGround.
    x0, z0, x1, z1 = sh.total_bounds(list(sites.values()))
    groups = []
    with gzip.open(RES / 'Ground.bytes', 'rb') as stream:
        magic, count, walls = struct.unpack('<4sII', stream.read(12))
        if magic != b'PG01':
            raise ValueError('Ground format')
        for _ in range(count):
            kind, size = struct.unpack('<BI', stream.read(5))
            xyz = np.frombuffer(stream.read(36*size), '<f4').reshape(size, 3, 3)
            x, z = xyz[:, :, 0], xyz[:, :, 2]
            near = ((x.max(1) > x0-1) & (x.min(1) < x1+1)
                    & (z.max(1) > z0-1) & (z.min(1) < z1+1))
            if near.any():
                groups.append((kind, xyz[near].astype(float)))
        rows = np.frombuffer(stream.read(), '<f4').astype(float).reshape(walls, 5)
    x, z, w, d, _ = rows.T
    near = (x+w+d > x0-1) & (x-w-d < x1+1) & (z+w+d > z0-1) & (z-w-d < z1+1)
    return groups, np.array([rectangle(*row) for row in rows[near]])


def strip(site, setback):
    # Of the two long edges take the one nearest the operating track, then
    # face its normal into the platform. No reliance on OSM node ordering.
    points = sh.get_coordinates(site)
    track = np.loadtxt(RES.parent/'Transit/Track.csv', skiprows=1, delimiter=',', usecols=(0, 1))
    path = sh.LineString(track)
    edges = [sh.LineString([a, b]) for a, b in zip(points, points[1:])]
    long_edges = sorted(edges, key=lambda e: e.length)[-2:]
    edge = min(long_edges, key=path.distance)
    a, b = sorted(edge.coords)
    along = (np.array(b) - a) / edge.length
    across = along[::-1] * [1, -1]
    if (sh.get_coordinates(site.centroid)[0]-a) @ across < 0:
        across = -across
    # Leave a clear end at both approaches and finish on a whole tile.
    span = np.floor((edge.length - 1.) / WIDTH) * WIDTH
    start = a + along*((edge.length-span)/2) + across*setback
    end = start + along*span
    band = sh.Polygon([start, end, end+across*WIDTH, start+across*WIDTH])
    return band.intersection(site), start, across/WIDTH, along/WIDTH


def inlays(sites, groups, obstacles):
    faces = PavedFaces(groups, kinds=(2,))
    # The granite cap reaches 19 cm into the sidewalk. Keep another 4 cm
    # clear, and cut out the bases of the stop signs, masts and bollards.
    walk = sh.union_all(faces.faces).buffer(-.23, join_style='mitre')
    strips = Strips()
    for ref, setback in SETBACK.items():
        band, start, u, v = strip(sites[ref], setback)
        shape = band.intersection(walk)
        # Cut around post bases on whole rows of studs. Keep at least 8 cm
        # clear and avoid a sliver narrower than the stone edge stripe.
        axes = np.stack((u, v))*WIDTH
        for post in obstacles[sh.dwithin(obstacles, band, .16)]:
            local = (sh.get_coordinates(post)-start) @ axes.T
            lo = np.floor((local.min(axis=0)-.08)/.06)
            hi = np.ceil((local.max(axis=0)+.08)/.06)
            if lo[0] < 2:
                lo[0] = -1
            if hi[0] > 6:
                hi[0] = 9
            corners = sh.get_coordinates(sh.box(*lo, *hi))
            shape = shape.difference(sh.Polygon(start + .06*corners @ axes))
        if shape.area < .94*band.area:
            raise ValueError(f'Review the pavement and posts on platform {ref}')
        strips.add(shape, start, u, v, 0, 0, ref)
        print(f'Anděl {ref}    {shape.area:.2f} m² of {band.area:.2f} m² retained')
    p, n, uv = faces.project(strips, LIFT)
    stream = np.column_stack((p.reshape(-1,3), np.repeat(n, 3, axis=0), uv.reshape(-1,2)))
    rows, indices = np.unique(stream.astype('<f4'), axis=0, return_inverse=True)
    return dict(name='Anděl A B', positions=rows[:, :3], normals=rows[:, 3:6],
                uvs=rows[:, 6:], indices=indices.ravel(), texture='Smichov/TactilePaving',
                smoothness=.16)


def tile():
    """A pale kerb-side line and six rows of terracotta studs, repeating every 48 cm."""
    rng = np.random.default_rng(150818836)
    v, u = (np.indices((256, 256)) + .5) / 256
    # 60 mm centres and a gently bevelled 30 mm stud. The shader uses
    # alpha for pavement relief and wet sheen, even in overcast light.
    r = np.hypot((8*u) % 1 - .5, (8*v) % 1 - .5)
    stud = (u > .25) * np.clip((.25-r)/.095, 0, 1)
    seam = np.minimum.reduce((u, abs(u-.25), 1-u, v, 1-v))
    bevel = np.clip((seam-.003)/.010, 0, 1)
    joint = np.clip((seam-.001)/.004, 0, 1)
    aggregate = rng.normal(0, 8, u.shape)
    grain = aggregate + rng.normal(0, 4, (64, 64)).repeat(4,0).repeat(4,1)
    face = np.where((u < .25)[:, :, None], [231, 223, 200], [171, 87, 63])
    lip = np.maximum(0, 1-abs(r-.27)/.056) * (u > .25)
    rgb = face + (grain + 13*stud - 31*lip - 20*(1-bevel))[:, :, None]
    rgb = 59 + (rgb-59)*joint[:, :, None]
    height = 14 + 62*bevel + 166*stud + aggregate*.9
    rgba = np.dstack((rgb, height)).round().clip(0, 255).astype('u1')
    return Image.fromarray(rgba)


def bake(directory):
    sites = platforms()
    mesh = inlays(sites, *ground(sites))
    write_pack(directory/PACK, [mesh])
    tile().save(directory/TILE)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    if cli.parse_args().check:
        with TemporaryDirectory() as temp:
            target = Path(temp)
            bake(target)
            for key in (PACK, TILE):
                if (target/key).read_bytes() != (RES/key).read_bytes():
                    raise SystemExit(f'Out of date: {key}')
            print('Both tactile paving assets match.')
    else:
        bake(RES)
