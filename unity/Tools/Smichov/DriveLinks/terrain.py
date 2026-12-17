"""Grade the missing bend into the existing hill, keeping the route spline fixed.

The centre profile is the smoothed ČÚZK DMR 5G survey in link-path.csv.
The banks and the little crest at the upstream join are engineering estimates.
All work is offline. The runtime only reads the finished PG01 triangles.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np

# Compact 1.5 m control grid within the two tiles crossed by the connector.
PITCH = 1.5
WEST, SOUTH, EAST, NORTH = -216, -1392, -3, -1200


def road_target(x, z):
    """Smooth along the mapped alignment and across the inside of the hairpin.

    A closest-station projection jumps between arms. Instead each nearby
    cross-section contributes a Gaussian weight, including the two tie-ins.
    """
    from .corridor import centre
    import shapely as sh

    s, px, pz, py = np.loadtxt(Path(__file__).with_name('link-path.csv'),
                               skiprows=1, delimiter=',').T
    # Continue into both stubs at the surveyed in-game approach grades.
    before = np.arange(-16., 0.)
    after = np.arange(1., 17.)
    station = np.arange(0., s[-1], 1.)
    path = sh.get_coordinates(sh.line_interpolate_point(centre(), station))
    first = [px[0], pz[0]] + before[:, None]*np.array([-.949, .315])
    last = [px[-1], pz[-1]] + after[:, None]*np.array([.983, .184])
    alignment = np.vstack([first, path, last])
    y = np.r_[py[0] + before*.10, np.interp(station, s, py), py[-1] - after*.10]
    target = np.zeros_like(x)
    weight = np.zeros_like(x)
    for (cx, cz), height in zip(alignment, y):
        square = (x-cx)**2 + (z-cz)**2
        close = square < 15**2
        influence = np.exp(-square[close]/(2 * 3.0**2))
        target[close] += influence * height
        weight[close] += influence
    target /= np.maximum(weight, 1e-12)
    # Restore the survey heights at the two joins after smoothing. Apply
    # the small crest correction across the whole width of each approach.
    for i, dx, dz in [(0, -.949, .315), (-1, .983, .184)]:
        square = np.sum((alignment - [px[i], pz[i]])**2, axis=1)
        residual = py[i] - np.average(y, weights=np.exp(-square/(2 * 3.0**2)))
        along = (x-px[i])*dx + (z-pz[i])*dz
        nearby = np.hypot(x-px[i], z-pz[i]) < 15
        target[nearby] += residual * np.exp(-along[nearby]**2/(2 * 2.5**2))
    return target


@lru_cache(maxsize=1)
def correction():
    """Minimise changes in slope and curvature between the road and the old hill."""
    import shapely as sh
    from scipy import sparse
    from scipy.sparse.linalg import spsolve
    from scipy.ndimage import spline_filter
    from geometry import district_elevation
    from .corridor import paving

    x, z = np.meshgrid(np.arange(WEST, EAST+.1, PITCH), np.arange(SOUTH, NORTH+.1, PITCH))
    native = district_elevation(x, z)
    road, _ = paving()
    distance = sh.distance(sh.points(x, z), road)
    # Hold the paved width plus a narrow bench for the raised footways.
    # Pin the outer two rows, the original house fronts and all existing
    # streets beyond the two short joins. This leaves room for the broad cut.
    fixed = ((x <= WEST+PITCH) | (z <= SOUTH+PITCH) | (z >= NORTH-PITCH) |
             (x >= EAST-PITCH) | ((x >= -16.5) & (z < -1365)) |
             ((x >= -10.5) & (z > -1347)) | (distance > 50))
    anchor = np.clip((3.5-distance)/1.6, 0, 1)**2
    target = road_target(x, z)
    # The five-point Laplacian penalises curvature. The weaker first
    # differences keep open slopes from oscillating beyond the kerbs.
    def axis(n):
        return sparse.diags((-1., 2., -1.), (-1, 0, 1), shape=(n, n))
    lap = sparse.kronsum(axis(x.shape[1]), axis(x.shape[0]), format='csr')
    free = ~fixed.ravel()
    design = (lap @ lap + .01*lap).tocsr()
    weights = 8*anchor.ravel()
    lhs = design + sparse.diags(weights + .00002)
    rhs = weights*(target-native).ravel() - design @ native.ravel()
    delta = np.zeros(x.size)
    delta[free] = spsolve(lhs[free][:, free], rhs[free])
    # Quadratic spline coefficients interpolate the solved differences and
    # join the zero corrections outside the patch. Round below PG01 precision.
    coeff = spline_filter(delta.reshape(x.shape), order=2, mode='constant')
    coeff[fixed] = 0
    return np.round(coeff, 6)


def reshape(x, z, original):
    """Apply the same local correction to every layer of the district bake."""
    if np.ndim(x) == np.ndim(z) == 0:
        if not (WEST < x < EAST and SOUTH < z < NORTH):
            return original
    x, z = np.broadcast_arrays(np.asarray(x), np.asarray(z))
    active = (x > WEST) & (x < EAST) & (z > SOUTH) & (z < NORTH)
    if not np.any(active):
        return original
    from scipy.ndimage import map_coordinates
    uv = np.array([(z[active]-SOUTH)/PITCH, (x[active]-WEST)/PITCH])
    result = np.array(original, copy=True)
    result[active] += map_coordinates(correction(), uv, order=2, prefilter=False)
    return result
