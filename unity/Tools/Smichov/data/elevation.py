"""Rebuild the Anděl to Pod Děvínem game profile from a cropped HGT tile.

Requires only Python 3's standard library. See ELEVATION.md for source, licence,
grid geometry, limitations, and the distinction between radar and road heights.
"""

import argparse
from bisect import bisect_right
import csv
from hashlib import sha256
from math import ceil, exp, floor
from pathlib import Path
import struct

CROP = Path(__file__).with_name('n50e014-smichov.csv')
SHA256 = 'd0f5378bae428b0772aa2fcabc3ac020bc142a69193c3245474d8e244f285444'
# Inclusive columns 450…510 and rows 1098…1152 of the N50E014 3" grid.
WEST, NORTH, WIDTH, HEIGHT = 450, 1098, 61, 55
VOID = -32768


def crop(source, destination=CROP):
    raw = Path(source).read_bytes()
    if sha256(raw).hexdigest() != SHA256:
        raise ValueError('This HGT does not match the documented source')
    with Path(destination).open('w', newline='', encoding='ascii') as f:
        out = csv.writer(f, lineterminator='\n')
        for r in range(NORTH, NORTH + HEIGHT):
            out.writerow(struct.unpack_from(f'>{WIDTH}h', raw, 2 * (r * 1201 + WEST)))


def read_grid(filename=CROP):
    with Path(filename).open(encoding='ascii') as src:
        grid = [list(map(int, row)) for row in csv.reader(src)]
    if len(grid) != HEIGHT or any(len(row) != WIDTH for row in grid):
        raise ValueError('Expected a 61 by 55 Smíchov HGT crop')
    return grid


def radar(grid, longitude, latitude):
    """Bilinear radar-surface height in metres. Reject voids and extrapolation."""
    x = (longitude - 14) * 1200 - WEST
    y = (51 - latitude) * 1200 - NORTH
    if not (-1e-8 <= x <= WIDTH - 1 + 1e-8 and -1e-8 <= y <= HEIGHT - 1 + 1e-8):
        raise ValueError(f'Outside height crop at {longitude}, {latitude}')
    i = max(0, min(floor(x), WIDTH - 2))
    j = max(0, min(floor(y), HEIGHT - 2))
    a, b = grid[j][i:i + 2]
    c, d = grid[j + 1][i:i + 2]
    if VOID in (a, b, c, d):
        raise ValueError(f'Missing elevation near {longitude}, {latitude}')
    top = a + (b - a) * (x - i)
    bottom = c + (d - c) * (x - i)
    return top + (bottom - top) * (y - j)


def interpolate(stations, values, distance):
    segment = max(0, min(bisect_right(stations, distance) - 1, len(stations) - 2))
    t = (distance - stations[segment]) / (stations[segment + 1] - stations[segment])
    return values[segment] * (1 - t) + values[segment + 1] * t


def smooth(samples, step, sigma):
    # Reflect around both end samples. No padding with zero altitude.
    half = ceil(4 * sigma / step)
    weights = [exp(-.5 * (i * step / sigma)**2) for i in range(-half, half + 1)]
    total = sum(weights)
    period = 2 * (len(samples) - 1)
    extended = (samples + samples[-2:0:-1])
    padded = [extended[index % period] for index in range(-half, len(samples) + half)]
    return [sum(a*b for a, b in zip(weights, padded[i:i + len(weights)])) / total
            for i in range(len(samples))]


def profile(rows, grid):
    """Estimate a smooth road profile from the radar surface at equal distances."""
    stations, longitudes, latitudes = (
        [float(r[key]) for r in rows] for key in ('s_m', 'longitude', 'latitude'))
    if len(rows) < 2 or stations[0] != 0 or any(b <= a for a, b in zip(stations, stations[1:])):
        raise ValueError('s_m must increase from zero')
    count = ceil(stations[-1] / 4)
    step = stations[-1] / count
    chain = [i * step for i in range(count + 1)]
    samples = [radar(grid, interpolate(stations, longitudes, s),
                     interpolate(stations, latitudes, s)) for s in chain]

    # Dense city radar includes rooftop returns. Softly reduce isolated positive
    # deviations and blend into shorter smoothing for the actual hillside.
    trend = smooth(samples, step, 166)
    softened = [v - .8 * max(0, v - t - 1.5) for v, t in zip(samples, trend)]
    urban = smooth(softened, step, 158)
    hill = smooth(samples, step, 86)
    result = []
    for s, low, high in zip(chain, urban, hill):
        t = min(1.0, max(0.0, (s - 1200) / 530))
        result.append(low + t*t*(3 - 2*t) * (high - low))
    return [interpolate(chain, result, s) for s in stations]


def bake(source, destination):
    with Path(source).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    heights = profile(rows, read_grid())
    for row, h in zip(rows, heights):
        row['y'] = f'{h - heights[0]:.3f}'
    grades = [(float(b['y']) - float(a['y'])) / (float(b['s_m']) - float(a['s_m']))
              for a, b in zip(rows, rows[1:])]
    if max(map(abs, grades)) > .15:
        raise ValueError('Road grade exceeds the 15 percent drive model test envelope')
    with Path(destination).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(f'{len(rows)} nodes, estimated rise {heights[-1]-heights[0]:.2f} m, '
          f'segment grades {min(grades):+.2%} to {max(grades):+.2%}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Ordered route CSV with s_m, longitude, latitude and y')
    parser.add_argument('destination', type=Path, help='Output CSV. Only y is changed.')
    parser.add_argument('--crop', type=Path, help='Recreate the checked-in crop from N50E014.hgt')
    args = parser.parse_args()
    if args.crop:
        crop(args.crop)
    bake(args.source, args.destination)
