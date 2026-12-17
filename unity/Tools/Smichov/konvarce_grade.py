"""Local road grade at the southern edge of Na Konvářce.

The road centre is derived from © OpenStreetMap contributors via Protomaps
(ODbL 1.0, data/ROADS.md, feature 35184408235286). The vertical curve is
a game estimate: a cubic fitted to the ČÚZK DMR 5G ground on the centre
line from 2090 to 2172 m south (data/ELEVATION.md), residual under 0.36 m.
"""
import numpy as np


# Easting by metres south. Include the last original segment past the edge
# so the interpolated terrain can blend back into the skyline skirt.
SPUR = ((26.29, -2080.08), (40.12, -2112.07), (45.69, -2133.14),
        (47.80, -2152.68), (47.23, -2172.41))
_EAST = tuple(x for x, z in SPUR)
_SOUTH = tuple(-z for x, z in SPUR)


def _smooth(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3-2*t)


def shape_spur(x, z, terrain):
    """Continue the graded road through Z -2160. Preserve terrain elsewhere."""
    if np.ndim(terrain) == 0:
        if not (20 < x < 60 and -2172 < z < -2090):
            return terrain
        east, south = x, -z
    else:
        x, z = np.broadcast_arrays(x, z)
        active = (x > 20) & (x < 60) & (z > -2172) & (z < -2090)
        if not active.any():
            return terrain
        east, south = x[active].astype(float), -z[active].astype(float)
    dx = east - np.interp(south, _SOUTH, _EAST)
    # At the tightest setback the east wall lies 7.18 m from the centre
    # at equal Z. Widen the blend into the banks beyond this building.
    outside = 6.7 + 1.8*_smooth((south-2102)/10)
    across = _smooth((outside-abs(dx))/(outside-4.95))
    along = _smooth((south-2090)/10) * _smooth((2172-south)/12)
    # Follow the bare ground along the centre line through the terrain
    # seam. Retain a mild eastward fall for drainage.
    t = south - 2090
    profile = 54.43 + t*(.0746 + t*(-.001706 + t*.000015)) - .02*dx
    if np.ndim(terrain) == 0:
        return terrain + (profile-terrain)*(along*across)
    result = terrain.copy()
    result[active] += (profile-terrain[active])*(along*across)
    return result
