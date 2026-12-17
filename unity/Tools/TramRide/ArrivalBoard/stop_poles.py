"""Print where Tools/Smichov/fixtures.py places tram and bus stop poles.

Runs the fixture placement only (no files written) and lists the stop poles
near the tram line, so the Anděl display constants in Runtime/ArrivalBoards.cs
can be checked against the current bake. Usage, from the repository root:

    python3 -I unity/Tools/TramRide/ArrivalBoard/stop_poles.py [--font PATH]

Glyph shapes do not affect placement, so any TrueType font works.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SMICHOV = os.path.normpath(os.path.join(HERE, '..', '..', 'Smichov'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', default='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    args = parser.parse_args()
    sys.path.insert(0, SMICHOV)
    import fixtures
    labels = fixtures.Labels(args.font)
    labels.common()
    world = fixtures.Placement(fixtures.Scene(labels))
    world.furniture()
    for kind, x, z, yaw, moved in world.placed:
        if kind in ('tram_stop', 'bus_stop') and -200 < x < 200 and -200 < z < 50:
            print(f'{kind:9s} x {x:9.3f}  z {z:9.3f}  yaw {yaw % 360:8.3f}  moved {moved:.2f} m from source')


if __name__ == '__main__':
    main()
