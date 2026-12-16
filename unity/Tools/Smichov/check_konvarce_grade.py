"""Check the southern Na Konvářce grade against the installed Ground.bytes."""
import gzip
import json
import struct

import numpy as np
import shapely as sh

from geometry import DATA, RES, elevation, ungraded
from konvarce_grade import SPUR
from road_grade import adjustment
from surfaces import polygon


def asphalt():
    with gzip.open(RES/'Ground.bytes') as stream:
        magic, groups, _ = struct.unpack('<4sII', stream.read(12))
        assert magic == b'PG01'
        parts = []
        for _ in range(groups):
            kind, n = struct.unpack('<BI', stream.read(5))
            xyz = np.frombuffer(stream.read(n*36), '<f4').reshape(-1, 3, 3)
            if kind == 0:
                parts.append(xyz[xyz[:, :, 2].min(axis=1) < -2070])
    return np.concatenate(parts).astype(float)


def contact(triangles, xz):
    """Sample the same triangle planes as the GT, requiring paved contacts."""
    mesh = sh.STRtree(sh.polygons(triangles[:, :, [0, 2]]))
    points = xz.reshape(-1, 2)
    query, face = mesh.query(sh.points(points), predicate='intersects')
    if len(np.unique(query)) != len(points):
        raise ValueError('Missing asphalt on the Na Konvářce continuation')
    a, b, c = np.moveaxis(triangles[face], 1, 0)
    nx, ny, nz = np.cross(b-a, c-a).T
    dx, dz = (points[query]-a[:, [0, 2]]).T
    y = np.empty(len(points))
    y[query] = a[:, 1] - (nx*dx+nz*dz)/ny
    return y.reshape(xz.shape[:-1])


def wheel_strips(xyz):
    # Protomaps feature 35184408235286, see data/ROADS.md. Sample both
    # lanes through recovery and up to front tyre contact at the south edge.
    line = sh.LineString(SPUR)
    # Stop the axle centre 1.5 m short of the Z -2160 terrain seam.
    end = line.project(sh.Point(47.59, -2160))
    station = np.arange(2, end-1.5, .25)

    def at(offset):
        return sh.get_coordinates(sh.line_interpolate_point(line, station+offset))
    tangent = at(1.24)-at(-1.24)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    right = tangent[:, [1, 0]]*[1, -1]
    for lane in (-1.45, 0., 1.45):
        xz = np.stack([at(0)+a*tangent+(lane+b)*right
                       for a in (1.24, -1.24) for b in (-.766, .766)])
        fl, fr, rl, rr = contact(xyz, xz)
        bank = abs((fr-fl)+(rr-rl)).max()/(4*.766)
        grade = abs((fl-rl)+(fr-rr)).max()/(4*1.24)
        twist = abs(fl+rr-fr-rl).max()/4
        print(f'Lane {lane:+.2f} m, peak bank {bank:.2%}, grade {grade:.2%}, twist {twist*100:.2f} cm')
        assert bank < .13 and grade < .18 and twist < .03


def foundations():
    sites = []
    for path in (DATA/'buildings.json', DATA.parents[1]/'Architecture/distance-sites.json'):
        sites.extend(polygon(record) for record in json.loads(path.read_text(encoding='utf8')))
    region = sh.box(20, -2172, 60, -2090)
    local = [p for p in sites if p.intersects(region)]
    x, z = sh.get_coordinates(sh.segmentize(local, .25)).T
    assert len(local) and np.array_equal(elevation(x,z), ungraded(x,z)+adjustment(x,z))
    print(f'{len(local)} local foundation outlines unchanged')


if __name__ == '__main__':
    wheel_strips(asphalt())
    foundations()
