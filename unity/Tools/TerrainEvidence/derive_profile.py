#!/usr/bin/env python3
"""Rebuild route-profile-dmr5g-4m.csv from local ČÚZK DMR 5G LAZ sheets.

Local only: reads files you already downloaded and writes one CSV. No network.

    python3 -I derive_profile.py --route ../Smichov/data/route-elevated.csv \
        --laz /path/PRAH72.laz /path/PRAH73.laz --out /tmp/profile.csv

Pipeline (the same as the committed CSV):
1. Route nodes (longitude, latitude; WGS 84) -> S-JTSK / Krovak East North (EPSG:5514)
   with pyproj, always_xy=True. No extra shift is applied.
2. Stations every 4 metres on the repo's own distance scale `s_m`
   (0, 4, ..., <= last s_m). Station x, y and the repo height `y` are linearly
   interpolated between neighbouring route nodes by `s_m`.
3. DMR 5G points (all are class 8, TIN key points) within 150 metres of the
   route polyline (densified to 1 m) are kept.
4. A Delaunay triangulation of those points (scipy LinearNDInterpolator) gives a
   linear TIN height H (Bpv) at each station.
5. Heights are written relative to the first station; repo_minus_dmr = repo - dmr.

The route ends at s_m 3198.884, which is not on the 4 m grid; its values are
printed separately and kept out of the CSV.
"""
import argparse
import csv
import hashlib
from pathlib import Path
import sys

HEADER = ('# Derived from ČÚZK DMR 5G (sheets PRAH72, PRAH73; dataset feeds updated 2026-01-19), '
          'licence CC BY 4.0 per product metadata CZ-CUZK-DMR5G-V; credit: "ČÚZK, 2026". '
          'Modification: bare-earth TIN points interpolated linearly at 4 m stations along the repo '
          'route and expressed relative to the start; no raw points included. See README.md.')


def checked_sheets(paths, hashes=None):
    """Require the two documented inputs, in stable order, before decoding."""
    if hashes is None:
        hashes = Path(__file__).with_name("sha256.txt")
    manifest = [line.split() for line in hashes.read_text(encoding="utf-8").splitlines() if line.strip()]
    expected = {name: digest for digest, name in manifest if name.endswith(".laz")}
    if set(expected) != {"PRAH72.laz", "PRAH73.laz"} or len(paths) != 2:
        raise ValueError("Expected exactly PRAH72.laz and PRAH73.laz")
    ordered = sorted((Path(p) for p in paths), key=lambda p: p.name)
    if [p.name for p in ordered] != sorted(expected):
        raise ValueError("Expected PRAH72.laz and PRAH73.laz, once each")
    for path in ordered:
        with path.open("rb") as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(65536), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected[path.name]:
            raise ValueError(f"SHA-256 mismatch for {path.name}")
    return ordered


def load_route(path):
    import numpy as np
    with open(path, encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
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
    a = ap.parse_args(argv)

    try:
        sheets = checked_sheets(a.laz)
    except (OSError, ValueError) as error:
        ap.error(str(error))
    import laspy
    import numpy as np
    import pyproj
    from scipy.interpolate import LinearNDInterpolator
    from scipy.spatial import cKDTree

    # Keep the derivation consistent with the licence / modification header.
    step, radius = 4.0, 150.0
    lon, lat, s, y = load_route(a.route)
    t = pyproj.Transformer.from_crs('EPSG:4326', 'EPSG:5514', always_xy=True)
    rx, ry = (np.asarray(v) for v in t.transform(lon, lat))

    # Route polyline densified to 1 m in the S-JTSK plane, for point selection only.
    seg = np.hypot(np.diff(rx), np.diff(ry))
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    d = np.arange(0.0, cum[-1] + 1.0, 1.0)
    dense = np.column_stack([np.interp(d, cum, rx), np.interp(d, cum, ry)])

    pts = []
    for p in sheets:
        las = laspy.read(p)
        arr = np.column_stack([np.asarray(las.x), np.asarray(las.y), np.asarray(las.z)])
        dist, _ = cKDTree(dense).query(arr[:, :2], distance_upper_bound=radius)
        pts.append(arr[np.isfinite(dist)])
    P = np.vstack(pts)
    if len(P) < 3:
        sys.exit('no DMR points near the route')
    tin = LinearNDInterpolator(P[:, :2], P[:, 2])

    stations = np.arange(0.0, s[-1] + 1e-9, step)
    sx, sy = np.interp(stations, s, rx), np.interp(stations, s, ry)
    h = tin(sx, sy)
    if np.isnan(h).any():
        sys.exit('stations outside the TIN: %d' % int(np.isnan(h).sum()))
    repo = np.interp(stations, s, y)
    dmr_rel = h - h[0]

    he = float(tin(rx[-1], ry[-1]))
    if not np.isfinite(he) or not np.isfinite(repo).all():
        sys.exit("non-finite endpoint or reference values")
    with open(a.out, 'x', encoding='utf-8', newline='') as f:
        f.write(HEADER + '\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['station_m', 'dmr_rel_height_m', 'repo_rel_height_m', 'repo_minus_dmr_m'])
        for st, dr, rp in zip(stations, dmr_rel, repo):
            w.writerow(['%g' % st, '%.3f' % dr, '%.3f' % rp, '%.3f' % (rp - dr)])

    print('points used: %d (within %g m)' % (len(P), radius))
    print('start H %.2f m Bpv at s 0' % h[0])
    print('last grid station s %g: H %.2f, rel %.3f, repo %.3f' % (stations[-1], h[-1], dmr_rel[-1], repo[-1]))
    print('route end s %.3f: H %.2f, rel %.3f, repo %.3f, repo-dmr %.3f'
          % (s[-1], he, he - h[0], y[-1], y[-1] - (he - h[0])))


if __name__ == '__main__':
    main()
