"""Measure the east skyline approximation against the original radar grid.

Run 'python3 check_ridge.py /path/to/N50E014.hgt'. No network access or writes.

NASA/NGA Shuttle Radar Topography Mission, February 2000, USGS public
domain elevation data. The archived tile lacks original product metadata.
Its exact revision is uncertain. See unity/Tools/Smichov/data/ELEVATION.md
for provenance, the pinned source URL, attribution and terrain limitations.

Errors are relative to the bilinear radar surface within the same eastings.
The sampled maxima describe the approximation only. SRTM includes
returns from trees and roofs. Other structures and sight obstructions are
excluded from this terrain comparison.
"""

import argparse
from pathlib import Path

import numpy as np
import ridge


COLUMNS = np.array(ridge.COLUMNS)
NORTH, SOUTH = ridge.ROWS[0], ridge.ROWS[-1]
# Same tangent frame, metre scale and radar datum as Smichov/geometry.py.
LON, LAT, DATUM = 14.403841, 50.072006, 195.6539727
MX, MZ = 71590, 111230
# Na Konvářce overlook, east-northeast. X east, Y up, Z north.
EYE = (44.375, 54.126, -2115.82)
HEADING, PITCH, VFOV = np.radians([63, -14, 40])
WIDTH, HEIGHT = 1088, 612
FOCAL = HEIGHT / (2 * np.tan(VFOV / 2))


def read_tile(path):
    if ridge.extract(path) != ridge.samples():
        raise ValueError('The installed elevation profiles differ from the source')
    grid = np.fromfile(path, dtype='>i2').reshape(1201, 1201)
    crop = grid[NORTH:SOUTH + 1, COLUMNS[0]:COLUMNS[-1] + 1]
    if np.any(crop == -32768):
        raise ValueError('Missing elevation inside the comparison area')
    return crop.astype(float)


def east(column):
    return (14 + column / 1200 - LON) * MX


def skyline(crop, eyes, columns):
    """Highest vertical angle on each ray, along fixed world-X sections."""
    x, y, z, azimuth = eyes
    azimuth = np.radians(azimuth[:, None])
    distance = (east(columns) - x[:, None]) / np.sin(azimuth)
    north = z[:, None] + distance * np.cos(azimuth)
    row = (51 - LAT - north / MZ) * 1200 - NORTH
    if row.min() < 0 or row.max() > SOUTH - NORTH:
        raise ValueError('Ray outside the available SRTM rows')
    col = columns - COLUMNS[0]
    i = np.minimum(col.astype(int), crop.shape[1] - 2)
    j = np.minimum(row.astype(int), crop.shape[0] - 2)
    u, v = col - i, row - j
    a = crop[j, i] * (1 - v) + crop[j + 1, i] * v
    b = crop[j, i + 1] * (1 - v) + crop[j + 1, i + 1] * v
    altitude = a * (1 - u) + b * u - DATUM
    return np.arctan(((altitude - y[:, None]) / distance).max(axis=1))


def compare(crop, eyes, subdivisions):
    count = (COLUMNS[-1] - COLUMNS[0]) * subdivisions + 1
    dense = np.linspace(COLUMNS[0], COLUMNS[-1], count)
    print(f'{eyes.shape[1]:,} rays, reference step {east(dense[1]) - east(dense[0]):.2f} m east')
    results = []
    for start in range(0, eyes.shape[1], 500):
        rays = eyes[:, start:start + 500]
        results.append((skyline(crop, rays, dense), skyline(crop, rays, COLUMNS)))
    return np.concatenate(results, axis=1)


def project(angle, azimuth):
    """Pinhole projection with zero roll. Screen Y increases downwards."""
    offset = np.radians(azimuth) - HEADING
    up = np.tan(angle) * np.cos(PITCH) - np.cos(offset) * np.sin(PITCH)
    depth = np.cos(offset) * np.cos(PITCH) + np.tan(angle) * np.sin(PITCH)
    return WIDTH / 2 + FOCAL * np.sin(offset) / depth, HEIGHT / 2 - FOCAL * up / depth


def stats(label, values):
    median, p95, worst = np.quantile(values, [.5, .95, 1])
    print(f'{label}   median {median:.3f}   p95 {p95:.3f}   max {worst:.3f}')


def report(crop):
    print(f'Verified N50E014.hgt   rows {NORTH}–{SOUTH}   columns', *COLUMNS)
    print('Eastings in metres', *np.round(east(COLUMNS), 2))
    x, y, z = EYE
    # Exercise 200 m in X, 100 m in Y and 1 km north of the overlook.
    positions = (x + np.linspace(-100, 100, 5), y + np.linspace(-50, 50, 3),
                 z + np.linspace(0, 1000, 11))
    print(f'\nBroad test at {np.prod([len(p) for p in positions])} eyes, bearings 30–130°')
    eyes = np.array(np.meshgrid(*positions, np.linspace(30, 130, 1001), indexing='ij')).reshape(4, -1)
    dense, planes = compare(crop, eyes, 10)
    error = np.abs(dense - planes)
    stats('Angular difference (degrees)', np.degrees(error))
    if not np.all(np.isfinite(error)) or np.degrees(error).max() > .34:
        raise ValueError('Check the modelled ridge angles')
    stats('Angle × focal length (px)', error * FOCAL)
    print('Worst sample X Y Z bearing', *np.round(eyes[:, error.argmax()], 3))

    print(f'\nOverlook at {WIDTH}×{HEIGHT}, bearings 31–95°')
    azimuth = np.linspace(31, 95, 1281)
    eyes = np.array(np.broadcast_arrays(x, y, z, azimuth))
    dense, planes = compare(crop, eyes, 20)
    sx, sy = project(dense, azimuth)
    px, py = project(planes, azimuth)
    visible = ((sx >= 0) & (sx < WIDTH) & (sy >= 0) & (sy < HEIGHT)
               & (px >= 0) & (px < WIDTH) & (py >= 0) & (py < HEIGHT))
    print(f'{visible.sum():,} projected pairs inside the frame')
    stats('Vertical difference at equal bearing (px)', np.abs(sy - py)[visible])
    if not np.all(visible) or np.abs(sy-py).max() > 3.5:
        raise ValueError('Check the overlook projection')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tile', type=Path, help='Original 1201×1201 big-endian N50E014.hgt')
    try:
        report(read_tile(parser.parse_args().tile))
    except (OSError, ValueError) as error:
        parser.error(str(error))
