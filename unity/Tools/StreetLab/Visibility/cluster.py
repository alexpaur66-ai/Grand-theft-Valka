"""Prototype: split wide pack batches into plan-view grid cells.

A batch whose plan box is wider than `limit` metres is split by triangle
centroid into square cells of `cell` metres aligned to world X/Z. Each
cell keeps the batch's material and vertex streams; vertices shared by
two cells are copied into both. Triangle order inside a cell is kept,
so winding and normals are unchanged. Mirrors MeshCells.cs.
"""
import numpy as np


def cells(positions, indices, cell):
    tri = indices.reshape(-1, 3)
    c = positions[tri].mean(axis=1)
    key = np.floor(c[:, [0, 2]] / cell).astype(np.int64)
    order = np.lexsort((key[:, 1], key[:, 0]))      # stable: X cell, then Z cell
    key = key[order]
    split = np.flatnonzero(np.any(np.diff(key, axis=0) != 0, axis=1)) + 1
    for group in np.split(order, split):
        group = np.sort(group)                       # original triangle order
        used, local = np.unique(tri[group], return_inverse=True)
        yield used, local.reshape(-1).astype(np.int32)


def wide(batch, limit):
    lo, hi = batch.bounds()
    return max(hi[0] - lo[0], hi[2] - lo[2]) > limit


def split_scene(batches, cell, limit, packs_filter=None):
    """Return a list of (source batch, vertex ids, local indices)."""
    out = []
    for b in batches:
        if (packs_filter is None or b.pack in packs_filter) and wide(b, limit):
            for used, local in cells(b.positions, b.indices, cell):
                out.append((b, used, local))
        else:
            out.append((b, None, None))
    return out
