"""Report the steepest ground slope under each pinned entrance path.

The 189 paths in data/entrance-paths.json are pinned (buildings.py
--pin-entrance-paths), so a terrain change does not move them. This report
lists each path's steepest slope on the current elevation() and names the
paths that now cross a bank. It changes nothing and always exits 0.

    python3 unity/Tools/Smichov/check_entrance_paths.py [--bank 0.25] [--all]
"""
import argparse
import json

import numpy as np
import shapely as sh

from buildings import PINNED_PATHS
from geometry import elevation


def slopes(path, pitch=.5, probe=.5):
    """Steepest ground slope (rise over run) at a grid of points in the path."""
    x0, z0, x1, z1 = path.bounds
    x, z = np.meshgrid(np.arange(x0, x1+pitch, pitch), np.arange(z0, z1+pitch, pitch))
    inside = sh.contains_xy(path, x, z)
    x, z = x[inside], z[inside]
    if not len(x):
        x, z = sh.get_coordinates(path.representative_point()).T
    gx = (elevation(x+probe, z) - elevation(x-probe, z)) / (2*probe)
    gz = (elevation(x, z+probe) - elevation(x, z-probe)) / (2*probe)
    return float(np.max(np.hypot(gx, gz))), float(np.ptp(elevation(x, z)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--bank', type=float, default=.25, help='slope that counts as crossing a bank (default 0.25 = 25%%)')
    parser.add_argument('--all', action='store_true', help='print every path, not only the banks')
    args = parser.parse_args()
    rows = json.loads(PINNED_PATHS.read_text(encoding='utf-8'))
    result = []
    for i, ring in enumerate(rows):
        path = sh.Polygon(ring)
        steepest, rise = slopes(path)
        c = path.centroid
        result.append((i, c.x, c.y, path.area, steepest, rise))
    banks = [r for r in result if r[4] > args.bank]
    for i, x, z, area, steepest, rise in (result if args.all else banks):
        flag = 'BANK' if steepest > args.bank else '    '
        print(f'{flag} path {i:3d} at X {x:8.2f}, Z {z:9.2f}: {area:5.1f} m2, steepest {steepest:6.1%}, height range {rise:5.2f} m')
    s = np.array([r[4] for r in result])
    print(f'{len(result)} pinned paths, steepest slope median {np.median(s):.1%}, 90th percentile '
          f'{np.percentile(s, 90):.1%}, max {s.max():.1%}; {len(banks)} cross a bank (> {args.bank:.0%})')


if __name__ == '__main__':
    main()
