"""Project coordinates and the four junction sites. Standard library only.

The tangent frame is the one used by unity/Tools/Smichov/data/projection.py:
WGS 84, origin 14.403841 E, 50.072006 N, +X east, +Z north, metres.
"""
import math

ORIGIN_LON = 14.403841
ORIGIN_LAT = 50.072006
_A = 6378137.0
_F = 1 / 298.257223563
_E2 = _F * (2 - _F)

# The mesh was baked from the Protomaps build of this OSM replication time.
MESH_SNAPSHOT = "2026-10-07"

# Each site is centred on a node of the existing game route (junctions.json).
# radius_m bounds which mapped features and ways are reported for the site.
SITES = [
    {"id": "andel-turn", "name": "Anděl turn, Plzeňská to Radlická",
     "route_node": 1249876215, "centre": (-208.0, -22.0), "radius_m": 55.0,
     "note": "Centre lies between the route nodes 12315836165, 1249876215 and 1249876209 "
             "(route 208 to 231 m), which together make the turn."},
    {"id": "krizova", "name": "Křížová, Radlická to Křížová",
     "route_node": 21600009, "centre": (109.193, -1008.191), "radius_m": 60.0,
     "note": "Centred on route node 21600009 (route 1271 m)."},
    {"id": "kroupova", "name": "Kroupova junction on Pod Děvínem",
     "route_node": 26782535, "centre": (-221.573, -1876.339), "radius_m": 45.0,
     "note": "Centred on route node 26782535 (route 2644 m)."},
    {"id": "top-pod-devinem", "name": "Top of Pod Děvínem at K Závěrce",
     "route_node": 26782302, "centre": (-163.771, -1567.455), "radius_m": 45.0,
     "note": "Route end node 26782302 (route 3199 m), where K Závěrce and "
             "U Starého židovského hřbitova meet Pod Děvínem. This is one reading of "
             "'top junction'; the route has no junction beyond it."},
]


def _ecef(lon, lat):
    lam, phi = math.radians(lon), math.radians(lat)
    n = _A / math.sqrt(1 - _E2 * math.sin(phi) ** 2)
    return (n * math.cos(phi) * math.cos(lam), n * math.cos(phi) * math.sin(lam),
            n * (1 - _E2) * math.sin(phi))


def xz(lon, lat):
    """East and north metres from the origin for WGS 84 degrees."""
    phi, lam = math.radians(ORIGIN_LAT), math.radians(ORIGIN_LON)
    dx, dy, dz = (a - b for a, b in zip(_ecef(lon, lat), _ecef(ORIGIN_LON, ORIGIN_LAT)))
    east = -math.sin(lam) * dx + math.cos(lam) * dy
    north = (-math.sin(phi) * (math.cos(lam) * dx + math.sin(lam) * dy) + math.cos(phi) * dz)
    return east, north


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_segment(p, a, b):
    """Distance from p to segment ab, all (x, z)."""
    ax, az, bx, bz = a[0], a[1], b[0], b[1]
    dx, dz = bx - ax, bz - az
    L = dx * dx + dz * dz
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - az) * dz) / L))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (az + t * dz))


def point_line(p, line):
    return min(point_segment(p, line[i], line[i + 1]) for i in range(len(line) - 1))
