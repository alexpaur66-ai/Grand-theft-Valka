"""Smooth local correction to the hill for baking roads and adjacent assets."""
from functools import lru_cache
import math
from pathlib import Path

import numpy as np

FILE = Path(__file__).resolve().parent / 'data' / 'road-grade.csv'
PITCH = 3
X0, Z0 = -650, -2400
GRID = (966, 450)
SCALE = 10000  # 0.1 mm units


@lru_cache(maxsize=1)
def controls():
    x, z, delta = np.loadtxt(FILE, delimiter=',', skiprows=1, dtype=int).T
    col, row = (x-X0)//PITCH, (z-Z0)//PITCH
    if (np.any((x-X0) % PITCH) or np.any((z-Z0) % PITCH)
            or np.min(col) < 3 or np.max(col) >= GRID[1]-3
            or np.min(row) < 3 or np.max(row) >= GRID[0]-3
            or len(np.unique(row*GRID[1]+col)) != len(row)):
        raise ValueError('Invalid road grade knots')
    grid = np.zeros(GRID)
    grid[row, col] = delta/SCALE
    return grid


def weights(t):
    """Three quadratic B-spline weights centred on the nearest control point."""
    return .5*(.5-t)**2, .75-t*t, .5*(.5+t)**2


def adjustment(x, z):
    """Evaluate the C1 spline in metres. Padding gives zero beyond the district."""
    grid = controls()
    if np.ndim(x) == np.ndim(z) == 0:
        u, v = (float(x)-X0)/PITCH, (float(z)-Z0)/PITCH
        i, j = math.floor(u+.5), math.floor(v+.5)
        if i < 1 or i >= GRID[1]-1 or j < 1 or j >= GRID[0]-1:
            return 0.
    else:
        u, v = (np.asarray(x)-X0)/PITCH, (np.asarray(z)-Z0)/PITCH
        i = np.clip(np.floor(u+.5).astype(int), 1, GRID[1]-2)
        j = np.clip(np.floor(v+.5).astype(int), 1, GRID[0]-2)
    a, b, c = weights(u-i)
    d, e, f = weights(v-j)

    def row(k):
        return a*grid[k, i-1] + b*grid[k, i] + c*grid[k, i+1]

    return d*row(j-1) + e*row(j) + f*row(j+1)
