#!/usr/bin/env python3
"""Rebuild route-profile-dmr5g-4m.csv from local ČÚZK DMR 5G LAZ sheets.

Local only: reads files you already downloaded and writes one CSV. No network.

    python3 -I derive_profile.py --route ../Smichov/data/route-elevated.csv \
        --laz /path/PRAH72.laz /path/PRAH73.laz --out /tmp/profile.csv

Pipeline (the same as the committed CSV):
1. Route nodes (longitude, latitude; WGS 84) -> S-JTSK / Krovak East North (EPSG:5514)
   with pyproj, always_xy=True. No extra shift is applied.
2. Stations every --step metres on the repo's own distance scale `s_m`
   (0, 4, ..., <= last s_m). Station x, y and the repo height `y` are linearly
   interpolated between neighbouring route nodes by `s_m`.
3. DMR 5G points (all are class 8, TIN key points) within --radius metres of the
   route polyline (densified to 1 m) are kept.
4. A Delaunay triangulation of those points (scipy LinearNDInterpolator) gives a
   linear TIN height H (Bpv) at each station.
5. Heights are written relative to the first station; repo_minus_dmr = repo - dmr.

The route ends at s_m 3198.884, which is not on the 4 m grid; its values are
printed separately (and written with --endpoint-out) and kept out of the CSV.
"""
import argparse
import csv
import sys

import laspy
import numpy as np
import pyproj
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

HEADER = ('# Derived from ČÚZK DMR 5G (sheets PRAH72, PRAH73; dataset feeds updated 2026-01-19), '
          'licence CC BY 4.0 per product metadata CZ-CUZK-DMR5G-V; credit: "ČÚZK, 2026". '
          'Modification: bare-earth TIN points interpolated linearly at 4 m stations along the repo '
          'route and expressed relative to the start; no raw points included. See README.md.')


def load_route(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    lon = np.array([float(r['longitude']) for r in rows])
    lat = np.array([float(r['latitude']) for r in rows])
    s = np.array([float(r['s_m']) for r in rows])
    y = np.array([float(r['y']) for r in rows])
    return lon, lat, s, y


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--route', required=True)
    ap.add_argument('--laz', nargs='+', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--step', type=float, default=4.0)
    ap.add_argument('--radius', type=float, default=150.0)
    a = ap.parse_args(argv)

    lon, lat, s, y = load_route(a.route)
    t = pyproj.Transformer.from_crs('EPSG:4326', 'EPSG:5514', always_xy=True)
    rx, ry = (np.asarray(v) for v in t.transform(lon, lat))

    # Route polyline densified to 1 m in the S-JTSK plane, for point selection only.
    seg = np.hypot(np.diff(rx), np.diff(ry))
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    d = np.arange(0.0, cum[-1] + 1.0, 1.0)
    dense = np.column_stack([np.interp(d, cum, rx), np.interp(d, cum, ry)])

    pts = []
    for p in a.laz:
        las = laspy.read(p)
        arr = np.column_stack([np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)])
        dist, _ = cKDTree(dense).query(arr[:, :2], distance_upper_bound=a.radius)
        pts.append(arr[np.isfinite(dist)])
    P = np.vstack(pts)
    if len(P) < 3:
        sys.exit('no DMR points near the route')
    tin = LinearNDInterpolator(P[:, :2], P[:, 2])

    stations = np.arange(0.0, s[-1] + 1e-9, a.step)
    sx, sy = np.interp(stations, s, rx), np.interp(stations, s, ry)
    h = tin(sx, sy)
    if np.isnan(h).any():
        sys.exit('stations outside the TIN: %d' % int(np.isnan(h).sum()))
    repo = np.interp(stations, s, y)
    dmr_rel = h - h[0]

    with open(a.out, 'w', encoding='utf-8', newline='') as f:
        f.write(HEADER + '\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['station_m', 'dmr_rel_height_m', 'repo_rel_height_m', 'repo_minus_dmr_m'])
        for st, dr, rp in zip(stations, dmr_rel, repo):
            w.writerow(['%g' % st, '%.3f' % dr, '%.3f' % rp, '%.3f' % (rp - dr)])

    he = float(tin(rx[-1], ry[-1]))
    print('points used: %d (within %g m)' % (len(P), a.radius))
    print('start H %.2f m Bpv at s 0' % h[0])
    print('last grid station s %g: H %.2f, rel %.3f, repo %.3f' % (stations[-1], h[-1], dmr_rel[-1], repo[-1]))
    print('route end s %.3f: H %.2f, rel %.3f, repo %.3f, repo-dmr %.3f'
          % (s[-1], he, he - h[0], y[-1], y[-1] - (he - h[0])))


if __name__ == '__main__':
    main()
