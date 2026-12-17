"""Shared terrain interpolation and Unity mesh export. All coordinates in metres."""
import csv
import gzip
import json
from functools import lru_cache
from pathlib import Path
import struct

import numpy as np
import shapely as sh
from road_grade import adjustment
from DriveLinks.terrain import reshape as grade_connector
from konvarce_grade import shape_spur

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
RES = HERE.parents[1] / 'Assets/PragueDrive/Resources/Smichov'
X0, Z0, STEP = -560, -2280, 2


def table(name='route-elevated.csv'):
    with (DATA / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def samples():
    with (RES / 'Route.csv').open(encoding='utf-8-sig', newline='') as f:
        return np.array([[float(r[key]) for key in ('s','x','y','z')] for r in csv.DictReader(f)])


def _blend(a, b, t):
    return a + (b - a) * t


def _bilinear(grid, x, z):
    i = np.clip(np.asarray(x), 0, grid.shape[1] - 1.00001)
    j = np.clip(np.asarray(z), 0, grid.shape[0] - 1.00001)
    u, v = i.astype(np.int32), j.astype(np.int32)
    return _blend(_blend(grid[v,u], grid[v,u+1], i-u),
                  _blend(grid[v+1,u], grid[v+1,u+1], i-u), j-v)


def _blur(array, radius):
    w = np.exp(-.5 * (np.arange(-3 * radius, 3 * radius + 1)/radius)**2)
    w /= w.sum()
    def one(a):
        return np.convolve(np.pad(a, len(w)//2, mode='edge'), w, mode='valid')
    return np.apply_along_axis(one, 0, np.apply_along_axis(one, 1, array))


@lru_cache(maxsize=1)
def _height_grid():
    # Match the smoothed profile on the carriageway. Blend equally spaced
    # stations across bends to avoid discontinuities at a change of segment.
    # Fade into the broad radar hill away from the mapped route.
    xs, zs = np.arange(X0, 526, STEP), np.arange(Z0, 316, STEP)
    grid = np.loadtxt(DATA / 'n50e014-smichov.csv', delimiter=',')
    # Replace isolated SRTM voids with the nearest valid measurement.
    valid = np.argwhere(grid > -32000)
    for row, col in np.argwhere(grid <= -32000):
        r,c = valid[((valid - (row,col))**2).sum(axis=1).argmin()]
        grid[row,col] = grid[r,c]
    base = _bilinear(grid, (14.403841 - 14 + xs[None,:]/71590)*1200 - 450,
                     (51 - 50.072006 - zs[:,None]/111230)*1200 - 1098)
    base = _blur(base, 12) - 195.6539727  # SRTM smoothed Anděl datum in elevation.py
    path = samples()
    chain = np.linspace(0, path[-1,0], 1601)
    x, y, z = [np.interp(chain, path[:,0], path[:,i]) for i in [1,2,3]]
    # Remove the urban rooftop bias in the low end of the source terrain.
    old = np.array([[float(r['s_m']), float(r['y'])] for r in table()])
    offset = _bilinear(base, (x-X0)/STEP, (z-Z0)/STEP) - np.interp(chain, *old.T)
    base -= np.clip(np.median(offset[:110]), 0, 12)
    for radius, span in [(82, 278), (31, 99), (12, 39), (4, 14)]:
        # Continue the final grade past the last station over the short
        # kernel so the turn-around does not flatten or dip into the verge.
        if radius == 12:
            tail = np.arange(2, 22, 2)[:, None]
            direction = (path[-1]-path[-3])/(path[-1,0]-path[-3,0])
            x, y, z = np.vstack([np.stack([x,y,z],axis=-1),
                                 path[-1,1:]+direction[1:]*tail]).T
        total, weight = np.zeros_like(base), np.zeros_like(base)
        for cx,cy,cz in zip(x,y,z):
            ix = slice(*xs.searchsorted([cx-span,cx+span]))
            iz = slice(*zs.searchsorted([cz-span,cz+span]))
            u = (xs[ix]-cx)[None,:]
            v = (zs[iz]-cz)[:,None]
            w = np.exp((u*u+v*v) * (-.5/(radius*radius)))
            total[iz,ix] += w * cy
            weight[iz,ix] += w
        mix = np.clip(weight * (1.04 / radius), 0, 1)
        mix = mix*mix*(3-2*mix)
        base = _blend(base, total/np.maximum(weight,1e-8), mix)
    # Level the pedestrian plaza and metro concourse with the starting road.
    # This is an urban grading estimate, not the height of the office rooftops.
    reach = np.hypot(np.maximum(0, abs(xs[None,:]-10)-48),
                     np.maximum(0, abs(zs[:,None]+95)-98))
    taper = np.clip(reach/100, 0, 1)
    plaza = np.maximum(-zs[:,None] * .003, 0)
    # Carry the road's westward rise through the tram stop. Preserve
    # Zlatý Anděl's original 0.3% apron under the static landmark.
    west = np.interp(-xs, -path[:10,1], path[:10,2])[None,:]
    setback = 12 + np.clip(-xs[None,:]*.12, 0, 4)
    along = np.maximum((-xs[None,:]-40)/40, 0)
    across = np.maximum(zs[:,None]/setback+1, 0)
    blend = np.minimum(np.hypot(along, across), 1)
    west = west*blend*blend*(3-2*blend)
    weight = np.clip((zs[:,None]+95)/72, 0, 1)
    base = _blend(plaza+west*weight*weight*(3-2*weight),base,taper*taper*(3-2*taper))
    # Smooth building pads on the hillside. SRTM interpolates over roofs
    # and retaining walls. Limit that effect far from the reference lane
    # without editing the mapped footprint or the loaded height profile.
    weighted, influence = np.zeros_like(base), np.zeros_like(base)
    line = sh.LineString(path[:, [1,3]])
    for site in json.loads((DATA / 'buildings.json').read_text(encoding='utf-8')):
        pts = np.reshape(site['outline'], (-1, 2))
        ground = _bilinear(base, (pts[:,0]-X0)/STEP, (pts[:,1]-Z0)/STEP)
        if np.ptp(ground) < 1.8: continue
        footprint = sh.Polygon(pts)
        x0,z0,x1,z1 = footprint.bounds
        ix = slice(*xs.searchsorted([x0-20,x1+20]))
        iz = slice(*zs.searchsorted([z0-20,z1+20]))
        points = sh.points(*np.meshgrid(xs[ix],zs[iz]))
        dist = sh.distance(points,footprint)
        factor = np.clip(1-dist/19, 0, 1)
        w = (factor*factor*(3-2*factor))**2
        w *= np.clip((sh.distance(points, line)-7.5)/9, 0,1)
        # Very long blocks can span a grade and are stepped in the art.
        level = .65*np.median(ground)+.35*np.mean(ground)
        weighted[iz,ix] += w * level
        influence[iz,ix] += w
    base = _blend(base,weighted/np.maximum(influence,1e-8),.88*np.minimum(influence,1))
    return _blur(base, 1)


def ungraded(x, z):
    """Smoothed radar hill, historic route and building pads before side-road shaping."""
    return _bilinear(_height_grid(), (np.asarray(x) - X0)/STEP, (np.asarray(z) - Z0)/STEP)


def district_elevation(x, z):
    """Original grade underneath the Franty Kocourka extension."""
    val = ungraded(x, z) + adjustment(x, z)
    return shape_spur(x, z, val)


def elevation(x, z):
    """Metres above the starting terrain. Add 0.14 m for a raised footway."""
    val = grade_connector(x, z, district_elevation(x, z))
    return val if val.ndim else float(val)


def write_pack(filename, meshes):
    """Little-endian PD01. See Tools/shared/pack.mjs for the JS exporter."""
    header, chunks, count = [], [], 0
    for m in meshes:
        name = m['name']
        points = np.asarray(m['positions'],dtype='<f4').reshape(-1,3)
        normal = np.asarray(m['normals'],dtype='<f4').reshape(-1,3)
        index = np.asarray(m['indices']).reshape(-1)
        uv, color = m.get('uvs'), m.get('colors')
        if len(points)<3 or len(index)<3 or len(index)%3 or len(normal)!=len(points):
            raise ValueError(f'Bad mesh dimensions in {name}')
        if not (np.isfinite(points).all() and np.isfinite(normal).all() and
                np.issubdtype(index.dtype, np.integer) and index.min() >= 0 and index.max()<len(points)):
            raise ValueError(f'Non-finite or out-of-range data in {name}')
        count += len(index)//3
        mode = m.get('mode', 'solid')
        if mode not in ('solid','cutout','glass','unlit'):
            raise ValueError(f'Unknown mode {mode}')
        header.append(dict(name=name,part=m.get('part','static'),texture=m.get('texture',''),
            mode=mode,doubleSided=bool(m.get('doubleSided',False)),
            smoothness=float(m.get('smoothness',.24)), metallic=float(m.get('metallic',0)),
            nv=len(points),ni=len(index),hasUV=uv is not None,hasColor=color is not None))
        chunks += [points.tobytes(), normal.tobytes()]
        if uv is not None:
            v = np.asarray(uv, dtype='<f4').reshape(len(points), 2)
            if not np.isfinite(v).all():
                raise ValueError(f'Invalid UVs in {name}')
            chunks.append(v.tobytes())
        if color is not None:
            c = np.asarray(color).reshape(len(points), 4)
            if not (np.isfinite(c).all() and c.min()>=0 and c.max()<=255):
                raise ValueError(f'Invalid colors in {name}')
            chunks.append(c.astype('u1').tobytes())
        chunks.append(index.astype('<u4').tobytes())
    if not header:
        raise ValueError('Refusing to write an empty pack')
    desc = json.dumps({'batches':header},ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    file = Path(filename)
    file.parent.mkdir(parents=True,exist_ok=True)
    with file.open('wb') as out, gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0,compresslevel=7) as stream:
        stream.write(struct.pack('<4sI',b'PD01',len(desc)))
        stream.write(desc)
        for chunk in chunks:
            stream.write(chunk)
    print(f'{file.name}: {len(header)} batches, {count:,} triangles, {file.stat().st_size:,} bytes')


if __name__ == '__main__':
    a = samples()
    print('Route height error (m):',np.percentile(np.abs(elevation(a[:,1],a[:,3])-a[:,2]),[50,90,100]))
    print('At Anděl',elevation(0,0),'at metro',elevation(5.35,-85.75),'at K Závěrce',elevation(*a[-1,[1,3]]))
