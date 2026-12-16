"""Bake the Na Knížecí terminal and the south end of Na Konvářce into PD01.

Uses the same triangles that support the tyres. Platform outlines and sheltered
footprints are derived from © OpenStreetMap contributors (ODbL 1.0).
"""
import argparse
from collections import Counter
import gzip
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from banks import read_ground
from fixtures import rectangle
from geometry import DATA, RES, write_pack
from markings import PavedFaces
from surfaces import layer, polygon
from tactile import ground
from Terminal import bus, hillplots, hillposts, islands, radlicka, shelters, streetedge, verge

PACK = 'Terminal.bytes'
WALLS = 'terminal-collisions.json'


class Surface:
    """Barycentric road or pavement height at a set of XZ positions."""

    def __init__(self, groups, kind):
        self.faces = PavedFaces(groups, (kind,))

    def heights(self, xz):
        q = np.asarray(xz, dtype=float).reshape(-1, 2)
        point, face = self.faces.tree.query(sh.points(q), predicate='intersects')
        if len(np.unique(point)) != len(q):
            left = np.setdiff1d(np.arange(len(q)), point)
            raise ValueError(f'Surface missing at {q[left[0]]}')
        a = self.faces.xyz[face, 0]
        n = self.faces.normal[face]
        result = np.empty(len(q))
        result[point] = a[:, 1] - ((q[point] - a[:, [0, 2]]) * n[:, [0, 2]]).sum(1) / n[:, 1]
        return result

    def __call__(self, x, z):
        return self.heights([[x, z]])[0]


def contact_patch(centre, frame, surface):
    """Fit the game's contact shadow to the two axles and the road crown."""
    x = [-1.57, -1.3, -1.06, -.8, -.5, 0, .5, .8, 1.06, 1.3, 1.57]
    z = np.linspace(-6.25, 6.35, 29)
    side, along = np.meshgrid(x, z)
    xz = np.column_stack((side.ravel(), along.ravel())) @ frame + centre
    y = surface.heights(xz) + .014
    width = len(x)
    a = np.arange(len(y)).reshape(side.shape)[:-1, :-1].ravel()
    triangles = a[:, None] + [0, width, width+1, 0, width+1, 1]
    u = np.interp(x, [-1.57, -1.06, 1.06, 1.57], [0, .218, .782, 1])
    v = np.interp(z, [-6.25, -2.95, 3.05, 6.35], [0, .266, .734, 1])
    return dict(name='Bus contact', positions=np.column_stack((xz[:, 0], y, xz[:, 1])),
                normals=np.tile((0., 1., 0.), (len(y), 1)),
                uvs=np.stack(np.meshgrid(u, v), axis=-1).reshape(-1, 2),
                texture='Car/Contact', indices=triangles, smoothness=.12, mode='glass')


def parked(lane, stop, road, paint, panel):
    """Follow the one-way alignment, with the doors facing the island."""
    line = sh.LineString(lane['xz'])
    centre = np.asarray(line.interpolate(stop).coords[0])
    heading = np.diff(sh.get_coordinates(sh.line_interpolate_point(
        line, [stop-5.8, stop+5.8])), axis=0)[0]
    heading /= np.linalg.norm(heading)
    right = heading[::-1] * [1, -1]
    frame = np.array([right, heading])
    centre += right * .36
    points = np.array(bus.TYRES)
    y = road.heights(points @ frame + centre)
    # A single least-squares plane keeps the body rigid. Check the actual
    # transformed contact points as well as the initial vertical projection.
    side, pitch, h = np.linalg.lstsq(np.c_[points, np.ones(4)], y, rcond=None)[0]
    forward = np.array([heading[0], pitch, heading[1]])
    forward /= np.linalg.norm(forward)
    up = np.cross(forward, [right[0], side, right[1]])
    up /= np.linalg.norm(up)
    rotation = np.array([np.cross(up, forward), up, forward])
    offset = np.array((centre[0], h, centre[1]))
    checks = np.column_stack((points[:, 0], np.zeros(len(points)), points[:, 1])) @ rotation + offset
    error = np.max(abs(checks[:, 1] - road.heights(checks[:, [0, 2]])))
    if error > .018:
        raise ValueError(f'Bus tyre contact error {error:.4f} m')
    box = [*centre, bus.HALF_WIDTH, bus.HALF_LENGTH, math.degrees(math.atan2(*heading))]
    meshes = bus.build(paint, panel)
    for m in meshes:
        m['positions'] = m['positions'] @ rotation + offset
        m['normals'] = m['normals'] @ rotation
    meshes.append(contact_patch(centre, frame, road))
    print(f'{panel} at {centre.round(1)}, max wheel height error {1000*error:.1f} mm')
    return meshes, box


def hub():
    data = layer('terminal')
    sites = {r['id']: polygon(r) for r in data['bus'] + data['metro']}
    groups, fixtures = ground({'station': sh.box(-35, -480, 190, -250)})
    walk, road = Surface(groups, 2), Surface(groups, 0)
    meshes, rows = shelters.build(sites, walk)
    trams, seats = islands.build(data, walk, fixtures)
    meshes.extend(trams)
    rows.extend(seats)
    # Original illustrative vehicles. Leave the middle lane passable.
    placements = [
        ((82.93, -337.76), (10.94, -379.97), 39., 'b5272d', 'SMÍCHOV'),
        ((76.40, -373.76), (28.20, -411.10), 17., '405c73', 'PŘESTÁVKA'),
    ]
    for start, end, stop, paint, panel in placements:
        lane, = [f for f in data['yard']
                 if tuple(f['xz'][0]) == start and tuple(f['xz'][-1]) == end]
        group, box = parked(lane, stop, road, paint, panel)
        if any(rectangle(*box).distance(rectangle(*other)) < .6 for other in rows):
            raise ValueError('Bus could obstruct a shelter')
        for part in group:
            part['name'] += ' ' + panel
        meshes.extend(group)
        rows.append(box)
    return meshes, rows


def check_linked(rows):
    """A matching PD01 alone cannot stop a GT from driving through a bus."""
    _, _, walls, _ = read_ground()
    expected = set(map(tuple, np.array(rows, dtype='<f4')))
    if len(expected) != len(rows):
        raise ValueError('Duplicate terminal collisions')
    counts = Counter(map(tuple, walls))
    if any(counts[row] != 1 for row in expected):
        raise ValueError('Rebuild Ground.bytes to include each terminal obstacle exactly once')


def bake(directory):
    meshes, boxes = hub()
    for build in (streetedge.build, hillposts.build, hillplots.build, verge.build, radlicka.build):
        extra, obstacles = build()
        meshes.extend(extra)
        boxes.extend(obstacles)
    rows = np.round(boxes, 5).tolist()
    if any(w <= 0 or d <= 0 for x, z, w, d, yaw in rows) or not np.isfinite(rows).all():
        raise ValueError('Invalid terminal fixtures')
    write_pack(directory / PACK, meshes)
    (directory / WALLS).write_text(json.dumps(rows, separators=(',', ':'), allow_nan=False)+'\n',
                                   encoding='utf-8')
    print(f'{len(rows)} collision boxes')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare geometry and obstacle rows with the installed data')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as output:
        folder = Path(output)
        rows = bake(folder)
        for target in (RES / PACK, DATA / WALLS):
            generated = (folder / target.name).read_bytes()
            if args.check:
                actual = target.read_bytes()
                if target.suffix == '.bytes':
                    actual, generated = gzip.decompress(actual), gzip.decompress(generated)
                if generated != actual:
                    raise ValueError('Regenerate ' + target.name)
            else:
                target.write_bytes(generated)
        if args.check:
            check_linked(rows)


if __name__ == '__main__':
    main()
