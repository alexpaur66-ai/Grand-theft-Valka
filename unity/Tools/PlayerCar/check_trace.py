"""Bound wheel-arch clearance over both 60 Hz legs of a crossover Route trace."""
import argparse
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adapter  # noqa: E402
import playercar as pc  # noqa: E402


def read(path):
    fields = ('y', 'pitch', 'roll', 'flY', 'frY', 'rlY', 'rrY', 'flSteer', 'frSteer',
              'flSpin', 'frSpin', 'rlSpin', 'rrSpin', 'steer')
    with path.open(encoding='utf8') as stream:
        header = stream.readline().strip().split(',')
        data = np.loadtxt(stream, delimiter=',', usecols=[header.index(k) for k in fields], ndmin=2)
    if not len(data) or not np.isfinite(data).all():
        raise ValueError('Missing or non-finite Route data')
    return dict(zip(fields, data.T))


def clearance(trace, i, wheel, hub, radius, arch, liner):
    """Transform the rolling tyre into the suspended body frame in small blocks."""
    side, axle = hub
    key = ('fl', 'fr', 'rl', 'rr')[i]
    points = np.unique(wheel, axis=0)
    x, y, z = points.T
    least = np.full(2, np.inf)
    for first in range(0, len(trace['y']), 160):
        def read(name):
            return trace[name][first:first + 160, None]

        # Wheel axes in the horizontal car frame. Absolute yaw cancels.
        spin = np.deg2rad(read(key + 'Spin'))
        steer = np.deg2rad(read(key + 'Steer')) if i < 2 else 0.
        along = y * np.sin(spin) + z * np.cos(spin)
        dx = side + x * np.cos(steer) + along * np.sin(steer)
        dy = read(key + 'Y') - read('y') - .508 + y * np.cos(spin) - z * np.sin(spin)
        dz = axle + along * np.cos(steer) - x * np.sin(steer)

        # Undo shell pitch then roll about the 508 mm suspension pivot.
        pitch, roll = np.deg2rad(read('pitch')), np.deg2rad(read('roll'))
        up = dy * np.cos(pitch) + dz * np.sin(pitch)
        forward = dz * np.cos(pitch) - dy * np.sin(pitch) - axle
        across = dx * np.cos(roll) + up * np.sin(roll)
        above = up * np.cos(roll) - dx * np.sin(roll) + .508 - radius
        # The arch continues vertically below hub height.
        radial = np.sqrt(forward ** 2 + np.maximum(above, 0) ** 2)
        least = np.minimum(least, [arch - radial.max(), (np.sign(side) * across).min() - liner])
    return least


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    trace = read(parser.parse_args().trace)
    car, _, (rear, front, _) = adapter.adapt()
    track, axle = car.hub(1)
    t = np.tan(np.deg2rad(trace['steer']))
    expected = np.rad2deg(np.arctan2(t, 1 - track * t / (2 * axle)))
    if np.abs(t).max() < .1 or np.abs(trace['frSteer'] - expected).max() > .0001:
        sys.exit('Expected a Route trace with --crossover')
    # Inscribed radius of the twelve chords in Coach.shell, conservative
    # even between the lip vertices. Check the actual baked wheel meshes.
    arch = car.arch * car.scale * math.cos(math.pi / 24)
    wheels = pc.read_pack(pc.ASSETS / 'Resources/Car/Crossover.bytes')
    print(f"{len(t):,} frames. Minimum radial and inboard margins in millimetres")
    for i, name in enumerate(pc.bake.WHEELS):
        points = next(b['P'] for b in wheels if b['part'] == name)
        margins = clearance(trace, i, points, car.hub(i), car.m.wheel * car.scale,
                            arch, front if i < 2 else rear)
        print(f'{name}  {margins[0] * 1000:6.2f}  {margins[1] * 1000:6.2f}')
        if margins.min() < 0:
            sys.exit('Outside the conservative clearance bound. Inspect the lip and liner.')


if __name__ == '__main__':
    main()
