"""Fit ČÚZK DMR 5G terrain to the 183 original Smíchov route stations.

ČÚZK, 2026 (CC BY 4.0). © OpenStreetMap contributors (ODbL 1.0).
See data/ELEVATION.md for the modifications, rights and road-deck caveats.
"""
import argparse
import csv
import hashlib
import io

import numpy as np

from geometry import DATA, HERE, RES, table

PROFILE = HERE.parent / 'TerrainEvidence/route-profile-dmr5g-4m.csv'
ROUTE = RES / 'Route.csv'
# One reviewed route and TIN profile. Check deck tags and data rights before
# reusing this fit with another trace, product or triangulation.
RADAR_SHA = '027f7e5df17345f97b2d5bdd89cd4efba106fa483b47d3f86e0a350d42af1d6a'
PROFILE_SHA = '2d7ead46c5ce938ab561680bf24b2ac323886a05660f4c006510642042a6b8c8'
# The separately evaluated last node in TerrainEvidence/README.md. The
# regular 4 m sampling ends 2.884 m short of this position.
END_STATION, END_HEIGHT = 3198.884, 92.30


def read_input(path, checksum):
    raw = path.read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError(f'Review changed route, evidence or attribution in {path.name}')
    return raw.decode('utf-8')


def check_alignment(nodes, segments):
    for a, b, segment in zip(nodes[:-1], nodes[1:], segments, strict=True):
        if (any(a[k] != segment[k] for k in ('index', 's_m', 'street', 'osm_way_id'))
                or b['s_m'] != segment['end_m']
                or segment['bridge'] != 'False' or segment['tunnel'] != 'False'):
            raise ValueError(f"Review route or separate deck at {a['s_m']} m")


def check_samples(data, stations, radar):
    if data.shape != (800, 4) or not np.isfinite(data).all():
        raise ValueError('Expected all 800 finite profile rows')
    t, h, reference, delta = data.T
    if not np.array_equal(t, np.arange(0, 3200, 4)) or stations[-1] != END_STATION:
        raise ValueError('Check station spacing and the off-grid endpoint')
    if h[0] != 0 or np.abs(np.diff(h)).max() > .64:
        raise ValueError('Check datum or raw grade over 16%')
    # Each source column is independently rounded to the nearest millimetre.
    if (np.abs(reference-np.interp(t, stations, radar)).max() > .000501
            or np.abs(reference-h-delta).max() > .001001):
        raise ValueError('Wrong radar reference or inconsistent difference')


def inputs():
    text = read_input(DATA / 'route-elevated.csv', RADAR_SHA)
    nodes = list(csv.DictReader(io.StringIO(text)))
    check_alignment(nodes, table('segments.csv'))
    stations, radar = np.array([(float(row['s_m']), float(row['y'])) for row in nodes]).T
    text = read_input(PROFILE, PROFILE_SHA)
    data = np.loadtxt(io.StringIO(text), delimiter=',', skiprows=2)
    check_samples(data, stations, radar)
    return nodes, stations, data


def fit(stations, t, height, end_height):
    """Minimize height residuals and the spatial rate of change of grade."""
    basis = np.eye(len(stations))
    # The player's piecewise-linear interpolation, evaluated at the TIN stations.
    evaluate = np.column_stack([np.interp(t, stations, col) for col in basis])
    length = np.diff(stations)
    slopes = np.diff(basis, axis=0)/length[:, None]
    # Integrated squared curvature. Limit the effective distance across a
    # knot so two long straight segments cannot meet at a sharp vertical kink.
    span = np.minimum((length[1:]+length[:-1])*.5, 10.)
    curvature = np.diff(slopes, axis=0)/np.sqrt(span[:, None])
    # Quadrature on a 4 m grid and a 15 m smoothing length. Constrain both
    # endpoint heights exactly by eliminating them from the unknowns.
    matrix = np.vstack([evaluate*2, curvature*15**2])
    target = np.r_[height*2, np.zeros(len(curvature))]
    for step in range(5):
        interior = np.linalg.lstsq(matrix[:, 1:-1], target-matrix[:, -1]*end_height,
                                   rcond=None)[0]
        y = np.r_[0., interior, end_height]
        # Limit steep sustained grades near the 9.7% parked-car envelope
        # without clipping individual samples and creating steps.
        grade = slopes@y
        high = np.abs(grade) > .095
        if step == 4 or not np.any(high):
            break
        matrix = np.vstack([matrix, slopes[high]*1000])
        target = np.r_[target, np.sign(grade[high])*.095*1000]
    y = np.round(y, 3)
    if not np.isfinite(y).all() or np.max(np.abs(np.diff(y)/length)) > .15:
        raise ValueError('Road exceeds the 15% authoring limit')
    return y


def encode(nodes, heights):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(('s', 'x', 'y', 'z', 'street'))
    for row, h in zip(nodes, heights, strict=True):
        writer.writerow((row['s_m'], row['x'], f'{h:.3f}', row['z'], row['street']))
    return stream.getvalue().encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true', help='update Route.csv before a full grading and district bake')
    mode.add_argument('--check', action='store_true', help='compare the installed route with a fresh fit')
    args = parser.parse_args()
    nodes, stations, data = inputs()
    t, height = data[:, :2].T
    y = fit(stations, t, height, END_HEIGHT)
    expected = encode(nodes, y)
    grades = np.diff(y)/np.diff(stations)
    rms = np.sqrt(np.mean((np.interp(t, stations, y)-height)**2))
    print(f'{len(y)} nodes, rise {y[-1]:.3f} m, grades {grades.min():+.2%} to {grades.max():+.2%}, '
          f'RMS to {len(t)} terrain stations {rms:.3f} m')
    if args.write:
        ROUTE.write_bytes(expected)
        print('Wrote Route.csv. Refit grading.py and rebuild the district before use.')
    elif ROUTE.read_bytes().replace(b'\r\n', b'\n') != expected:
        raise ValueError('Route.csv does not match the terrain fit')


if __name__ == '__main__':
    main()
