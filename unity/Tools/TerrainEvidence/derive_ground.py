#!/usr/bin/env python3
"""Rebuild Smichov/data/ground-dmr5g.csv.gz from local ČÚZK DMR 5G LAZ sheets.

Local only: reads the two sheets you already downloaded and writes one file.

    python3 -I derive_ground.py --laz /path/PRAH72.laz /path/PRAH73.laz \
        --out ../Smichov/data/ground-dmr5g.csv.gz

Pipeline:
1. Every node of the district height grid (geometry.py: X from -560 to 524 m,
   Z from -2280 to 314 m, 2 m apart, metres east and north of the first OSM
   point on Plzeňská) goes from the repo's WGS 84 tangent frame
   (data/projection.py) to ECEF, to longitude and latitude, then to S-JTSK /
   Krovak East North (EPSG:5514) with pyproj. No extra shift.
2. DMR 5G points (class 8, TIN key points) within 60 m of that box are kept.
3. A Delaunay triangulation (scipy LinearNDInterpolator) gives a linear TIN
   height H (Bpv) at each node. Nodes outside the sheets take the nearest
   point's height and are counted in the output header.
4. Heights are written in centimetres relative to H at the frame origin
   (the route start, where Route.csv has Y = 0), one grid row per line from
   south to north.
"""
import argparse
import gzip
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from derive_profile import checked_sheets  # noqa: E402

X0, Z0, STEP = -560, -2280, 2
XS = range(X0, 526, STEP)
ZS = range(Z0, 316, STEP)
ORIGIN_LON, ORIGIN_LAT = 14.403841, 50.072006
HEADER = ('# Derived from ČÚZK DMR 5G (sheets PRAH72, PRAH73; dataset feeds updated 2026-01-19), '
          'licence CC BY 4.0 per product metadata CZ-CUZK-DMR5G-V; credit: "ČÚZK, 2026". '
          'Modification: bare-earth TIN points interpolated linearly on the 2 m district grid '
          '(X {x0}..{x1}, Z {z0}..{z1}), centimetres above the route start; no raw points included. '
          '{outside} nodes outside the sheets take the nearest point. See ../../TerrainEvidence/README.md.')


def sjtsk(east, north):
    """Repo plan metres to S-JTSK X, Y. Inverse of data/projection.py on the tangent plane."""
    import numpy as np
    import pyproj
    to_ecef = pyproj.Transformer.from_crs('EPSG:4979', 'EPSG:4978', always_xy=True)
    to_geo = pyproj.Transformer.from_crs('EPSG:4978', 'EPSG:4979', always_xy=True)
    krovak = pyproj.Transformer.from_crs('EPSG:4326', 'EPSG:5514', always_xy=True)
    ox, oy, oz = to_ecef.transform(ORIGIN_LON, ORIGIN_LAT, 0)
    lam, phi = math.radians(ORIGIN_LON), math.radians(ORIGIN_LAT)
    e = np.array([-math.sin(lam), math.cos(lam), 0])
    n = np.array([-math.sin(phi)*math.cos(lam), -math.sin(phi)*math.sin(lam), math.cos(phi)])
    lon, lat, _ = to_geo.transform(ox + e[0]*east + n[0]*north, oy + e[1]*east + n[1]*north,
                                   oz + e[2]*east + n[2]*north)
    return krovak.transform(lon, lat)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--laz', nargs='+', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    try:
        sheets = checked_sheets(a.laz)
    except (OSError, ValueError) as error:
        ap.error(str(error))
    import laspy
    import numpy as np
    from scipy.interpolate import LinearNDInterpolator
    from scipy.spatial import cKDTree

    gx, gz = np.meshgrid(np.array(XS, float), np.array(ZS, float))
    px, py = (np.asarray(v) for v in sjtsk(gx.ravel(), gz.ravel()))
    lo, hi = np.array([px.min(), py.min()]) - 60, np.array([px.max(), py.max()]) + 60
    pts = []
    for path in sheets:
        las = laspy.read(path)
        arr = np.column_stack([np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)])
        pts.append(arr[np.all((arr[:, :2] >= lo) & (arr[:, :2] <= hi), axis=1)])
    P = np.vstack(pts)
    tin = LinearNDInterpolator(P[:, :2], P[:, 2])
    h = tin(px, py)
    outside = np.isnan(h)
    if outside.any():
        h[outside] = P[cKDTree(P[:, :2]).query(np.column_stack([px[outside], py[outside]]))[1], 2]
    start = float(tin(*sjtsk(np.array(0.), np.array(0.))))
    cm = np.rint((h - start) * 100).astype(int).reshape(gx.shape)
    text = HEADER.format(x0=X0, x1=XS[-1], z0=Z0, z1=ZS[-1], outside=int(outside.sum())) + '\n'
    text += ''.join(','.join(map(str, row)) + '\n' for row in cm)
    with open(a.out, 'wb') as out, gzip.GzipFile(filename='', fileobj=out, mode='wb', mtime=0, compresslevel=9) as f:
        f.write(text.encode('utf-8'))
    print('points used: %d; grid %d x %d; outside sheets: %d; start H %.2f m Bpv'
          % (len(P), cm.shape[1], cm.shape[0], int(outside.sum()), start))


if __name__ == '__main__':
    main()
