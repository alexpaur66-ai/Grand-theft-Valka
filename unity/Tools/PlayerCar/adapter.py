"""Write the player-detail adapter of the chosen MotorPool shape to a scratch pack.

    python3 unity/Tools/PlayerCar/adapter.py [--out /tmp/playercar/Crossover.bytes]

The pack is a scratch preview, not a game resource. Nothing under Assets is
written. See README.md for the part contract and the game changes it needs.
"""
import argparse
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import playercar as pc  # noqa: E402

CHOSEN = 3          # crossover, see measure.py and README.md
DEFAULT_OUT = Path('/tmp/playercar/Crossover.bytes')


def adapt(index=CHOSEN):
    gt = pc.gt_constants()
    # Match DriveModel.WheelSteerAngle for the inner front wheel.
    car, batches = pc.build(index, drivable=True)
    track, axle = car.hub(1)
    t = math.tan(gt['lock_rad'])
    lock = math.degrees(math.atan2(t, 1 - track * t / (2 * axle)))
    liner = pc.widen_front_liners(car, batches, lock)
    return car, batches, liner


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    car, batches, (old, new, moved) = adapt()
    pc.bake.write_pack(args.out, batches)
    print(f'front arch liners moved from |x| {old:.3f} to {new:.3f} m ({moved} vertices)')
    for b in batches:
        print(f"{b['part']:<11} {b['name']:<11} {len(b['indices']):>6} triangles")


if __name__ == '__main__':
    main()
