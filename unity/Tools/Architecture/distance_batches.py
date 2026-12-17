"""Partition busy opaque distance batches and reuse exact vertices."""
import numpy as np


SIDE_STRIP = 1350
LARGE_BLOCK = 9000
STREAMS = (('positions', '<f4', 3), ('normals', '<f4', 3),
           ('uvs', '<f4', 2), ('colors', 'u1', 4))


def compact(mesh, triangles):
    # Compare the packed attributes. UV seams, hard normals and colour
    # boundaries keep separate vertices even at the same position.
    used, local = np.unique(triangles.ravel(), return_inverse=True)
    streams = {key: np.asarray(mesh[key], dtype=dtype).reshape(-1, width)[used]
               for key, dtype, width in STREAMS if mesh.get(key) is not None}
    rows = np.concatenate([values.view('u1') for values in streams.values()], axis=1)
    records = rows.view(f'V{rows.shape[1]}').ravel()
    _, first, inverse = np.unique(records, return_index=True, return_inverse=True)
    order = np.argsort(first)
    remap = np.empty_like(order)
    remap[order] = np.arange(len(order))
    return {**mesh, **{key: values[first[order]] for key, values in streams.items()},
            'indices': remap[inverse[local]]}


def wall_halves(mesh, sites, triangle_sites):
    # A building keeps all of its wall/flat-roof faces together, even if its
    # footprint crosses the split. Each half keeps the original face order.
    xy = np.asarray(mesh['positions'])[:, [0, 2]]
    axis = np.ptp(xy, axis=0).argmax()
    centres = sites[:, axis]
    order = np.argsort(centres, kind='stable')
    weights = np.bincount(triangle_sites, minlength=len(sites))
    left = np.cumsum(weights[order])[:-1]
    candidates = np.flatnonzero((np.diff(centres[order]) > 0) &
                               (left > 0) & (left < len(triangle_sites)))
    if not len(candidates):
        return np.zeros(len(triangle_sites), dtype=np.int32)
    cut = candidates[np.abs(left[candidates] - len(triangle_sites) / 2).argmin()]
    return centres[triangle_sites] >= centres[order[cut + 1]]


def batch(meshes):
    for mesh in meshes:
        mesh = dict(mesh)
        plots = mesh.pop('plots', None)
        colors = mesh.get('colors')
        if colors is not None and not np.all((np.asarray(colors) >= 0) & (np.asarray(colors) <= 255)):
            raise ValueError('Invalid colours in ' + mesh['name'])
        triangles = np.asarray(mesh['indices']).reshape(-1, 3)
        keys = None
        if mesh.get('mode', 'solid') != 'solid':
            yield compact(mesh, triangles)
            continue
        if mesh['name'] in ('Smíchov outer terrain 0', 'Smíchov outer terrain 1'):
            z = np.asarray(mesh['positions'])[:, 2]
            keys = np.floor(z[triangles].mean(axis=1) / SIDE_STRIP).astype(np.int32)
        elif plots is not None:
            keys = wall_halves(mesh, *plots)
        bands = np.unique(keys) if keys is not None else ()
        if len(bands) <= 1:
            yield compact(mesh, triangles)
            continue
        for i, key in enumerate(bands, 1):
            chunk = compact(mesh, triangles[keys == key])
            chunk['name'] = f"{mesh['name']} · {i}"
            yield chunk
