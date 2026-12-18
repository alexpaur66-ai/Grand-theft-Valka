#!/usr/bin/env python3
"""Crossfall and twist on the side-street carriageways, and the share of
graded ground more than 1 m from the DMR 5G lidar.

A car footprint (track 1.532 m, wheelbase 2.48 m, as grading.py) is placed
every metre along each mapped major or minor road centre line that is not
a bridge or tunnel and lies more than 12 m from the route, facing along the
street. Crossfall is the mean side-to-side slope of its wheels, twist the
quarter-sum (fl + rr - fr - rl) / 4, as in Checks/Traffic.

    python3 -I unity/Tools/Smichov/side_street_report.py [--ungraded]

--ungraded measures the ground before grading.py's road-grade.csv correction.
"""
import json
import sys
from pathlib import Path

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry as g  # noqa: E402

AXLE, HALF_TRACK = 1.24, .766


def wheels(fn):
    roads = json.loads((g.DATA / 'roads.json').read_text(encoding='utf-8'))['features']
    route = sh.LineString(g.samples()[:, [1, 3]])
    x0, z0, x1, z1 = -432, -2160, 336, 192
    out = {}
    for f in roads:
        if f['kind'] not in ('major_road', 'minor_road') or f['tunnel'] or f['bridge']:
            continue
        line = sh.LineString(f['xz'])
        s = np.arange(1, line.length - 1, 1.)
        if not len(s):
            continue
        p = sh.get_coordinates(sh.line_interpolate_point(line, s))
        q = sh.get_coordinates(sh.line_interpolate_point(line, s + .5))
        t = q - p
        t /= np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-9)
        n = np.column_stack((t[:, 1], -t[:, 0]))
        keep = (sh.distance(sh.points(p), route) > 12) & (p[:, 0] > x0+10) & (p[:, 0] < x1-10) \
            & (p[:, 1] > z0+10) & (p[:, 1] < z1-10)
        if not keep.any():
            continue
        p, t, n = p[keep], t[keep], n[keep]
        h = [fn(*(p + t*a + n*b).T) for a, b in ((AXLE, -HALF_TRACK), (AXLE, HALF_TRACK),
                                                  (-AXLE, -HALF_TRACK), (-AXLE, HALF_TRACK))]
        fl, fr, rl, rr = (np.asarray(v) for v in h)
        cross = ((fr-fl)+(rr-rl))/(4*HALF_TRACK)
        twist = (fl+rr-fr-rl)*.25
        name = f['name'] or f['detail']
        a, b = out.get(name, (np.empty(0), np.empty(0)))
        out[name] = (np.r_[a, cross], np.r_[b, twist])
    return out


def main():
    fn = g.ungraded if '--ungraded' in sys.argv else g.elevation
    data = wheels(fn)
    cross = np.concatenate([a for a, _ in data.values()])
    twist = np.concatenate([b for _, b in data.values()])
    print(f'{len(cross)} footprints on side streets')
    print(f'crossfall: p95 {np.percentile(abs(cross), 95):.1%}, max {abs(cross).max():.1%}, '
          f'over 6 % {np.mean(abs(cross) > .06):.1%}')
    print(f'twist: p95 {np.percentile(abs(twist), 95)*1000:.1f} mm, max {abs(twist).max()*1000:.1f} mm, '
          f'over 18 mm {np.mean(abs(twist) > .018):.2%}')
    xs, zs = np.arange(-432, 337, 2.), np.arange(-2160, 193, 2.)
    gx, gz = np.meshgrid(xs, zs)
    lid = g._bilinear(g.lidar_grid(), (gx-g.X0)/g.STEP, (gz-g.Z0)/g.STEP)
    gap = abs(fn(gx, gz) - lid)
    print(f'graded ground more than 1 m from lidar: {np.mean(gap > 1):.1%} of {gap.size} nodes')
    worst = sorted(data.items(), key=lambda kv: -abs(kv[1][1]).max())[:8]
    for name, (c, t) in worst:
        print(f'  {name}: crossfall max {abs(c).max():.1%}, twist max {abs(t).max()*1000:.1f} mm')


if __name__ == '__main__':
    main()
