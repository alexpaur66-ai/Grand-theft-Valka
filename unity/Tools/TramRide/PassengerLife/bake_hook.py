"""Remove the four moving riders from the baked 'Driver and passengers' batch.

Called by Tram/bake.py after install.py has been applied. The boxes and seat
colours come from riders.json; only triangles inside a rider box whose colour
is not a seat colour are dropped, so seats, grabs and rails stay.
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def rider_mask(positions, indices, colours):
    """True for triangles that belong to a moving rider. colours: (n,>=3) 0–255 sRGB."""
    spec = json.loads((HERE / 'riders.json').read_text(encoding='utf8'))
    c = np.asarray(positions)[np.asarray(indices)].mean(axis=1)
    rgb = np.asarray(colours)[:, :3].astype(np.int64)
    rgb = (rgb[:, 0] << 16) | (rgb[:, 1] << 8) | rgb[:, 2]
    seat = np.isin(rgb[np.asarray(indices)[:, 0]], [int(v, 16) for v in spec['seat_colours']])
    out = np.zeros(len(c), bool)
    for r in spec['riders']:
        b = r['pick_box']
        inside = np.ones(len(c), bool)
        for k, axis in enumerate('xyz'):
            inside &= (c[:, k] > b[axis][0]) & (c[:, k] < b[axis][1])
        out |= inside
    return out & ~seat


def exclude_riders(batch):
    keep = ~rider_mask(batch['positions'], batch['indices'], batch['colors'])
    batch['indices'] = batch['indices'][keep]
    return int((~keep).sum())
