"""Bake the exterior driver fitted to the shipped cushions, footwells and rims."""
import argparse
from dataclasses import dataclass, replace
import gzip
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pose
import build
import pack

STYLE = 10  # The same short-haired adult wardrobe in both cars.
SIDE = np.array([1., 0, 0])
UP = np.array([0., 1, 0])
FORWARD = np.array([0., 0, 1])


@dataclass(frozen=True)
class Fit:
    car: pose.Car
    hip: tuple
    recline: float
    heels: tuple
    floor: float
    grip: float
    stature: float
    arm_scale: float  # Length along the sleeve, with the same hands and shoulder width.
    knee_splay: float


FITS = (
    # src/coupe.js supplies the smaller visible GT rim. Cabin/Cockpit's
    # detailed wheel is separate and visible only from the seat camera.
    Fit(replace(pose.GT, wheel=(-.361, .819, .296), column_deg=math.degrees(.406),
                rim=.158, tube=.014, extra=()),
        (-.361, .723, -.080), 20., (.450, .466), .366, 22., .75, 1.23, .72),
    Fit(replace(pose.CROSSOVER, rim=.166, tube=.016),
        (-.37065, .824, .273), 20., (.575, .610), .340, 27., .78, 1.23, .58),
)


def weights(mesh):
    a, b = np.floor(mesh['UV']).astype(int).T
    return np.where(mesh['C'][:, 3] > 127, b, a)


def leg_frame(direction):
    y = -pose.unit(direction)
    x = pose.unit(SIDE - y * SIDE.dot(y))
    return pose.basis(x, y, np.cross(x, y))


def seat_leg(fit, side, foot_points, ankle_index):
    hip = SIDE * (side * .083)
    # The left shoe stays flat while the right toe rests up towards the
    # pedal. Place the transformed sole on the installed floor or mat.
    shoe = pose.ypr(yaw=side * .04, pitch=-.30 if side > 0 else 0)
    sole = (foot_points - pose.BIND[ankle_index]) @ shoe.T
    ankle = (np.array([
        fit.hip[0] + side * .115,
        fit.floor - sole[:, 1].min() * fit.stature,
        fit.heels[0 if side < 0 else 1],
    ]) - fit.hip) / fit.stature

    hip_to_ankle = ankle - hip
    span = np.linalg.norm(hip_to_ankle)
    if span >= 2 * pose.LEG:
        raise ValueError(f"{fit.car.name} foot is beyond the seated leg")
    axis = hip_to_ankle / span
    # Let the knees fall to either side of the low steering rim.
    pole = UP + side * fit.knee_splay * SIDE + .10 * FORWARD
    bend = pose.unit(pole - axis * pole.dot(axis))
    knee = (hip + ankle) * .5 + bend * math.sqrt(pose.LEG**2 - (span * .5)**2)
    return [(hip, leg_frame(knee - hip)), (knee, leg_frame(ankle - knee)), (ankle, shoe)]


def seat(fit, near):
    groups = weights(near)
    origin = np.array(fit.hip)
    back = pose.ypr(pitch=-math.radians(fit.recline))
    face = pose.ypr(pitch=.06)
    head = back @ pose.HEAD_BIND
    hip = np.zeros(3)
    joints = [(hip, back), (head, face), (head, face), (head, face),
              (hip, np.eye(3)), (hip, back)] + [None] * 14
    reaches = {}
    for side, index, thumb_index in ((-1, 6, 18), (1, 12, 19)):
        angle = fit.grip if side > 0 else 180 - fit.grip
        arm, thumb, reaches[side] = pose.reach_arm(
            fit.car, side, origin, fit.stature, back, angle, outward=.55, setback=-.20, arm_scale=fit.arm_scale)
        joints[index:index+3] = arm
        joints[thumb_index] = thumb
        ankle = index + 5
        joints[index+3:index+6] = seat_leg(fit, side, near['P'][groups == ankle], ankle)
    eye = origin + fit.stature * (head + face @ pose.eye_offset(near))
    return pose.Pose(joints, origin, fit.stature, fit.recline, 0., fit.floor, eye, reaches)


def static_batch(src, fitted, part, name):
    info, points, normals, uv, colors, indices = build.static_batch(src, fitted, part, name)
    # A posed fold can reverse a small face against its skinned normal.
    # Reorient after quantization, and omit faces collapsed at a joint.
    points, normals = points.astype('<f4'), normals.astype('<f4')
    a, b, c = points[indices].transpose(1, 0, 2)
    facing = np.sum(np.cross(b-a, c-a) * normals[indices].sum(axis=1), axis=1)
    triangles = indices.copy()
    triangles[facing < 0] = triangles[facing < 0, ::-1]
    return info, points, normals, uv, colors, triangles[np.abs(facing) > 1.e-10]


def baked():
    meshes = pose.residents()
    near, far = meshes[2*STYLE:2*STYLE+2]
    for fit in FITS:
        driver = seat(fit, near)
        part = fit.car.name
        yield fit, driver, (
            static_batch(near, pose.skin(near, driver, fit.arm_scale), part, 'Driver near'),
            static_batch(far, pose.skin(far, driver, fit.arm_scale), part, 'Driver far'),
        )


def fitted_pack():
    return gzip.compress(build.pd01([batch for _, _, batches in baked() for batch in batches]), mtime=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--out', type=Path, help='write the fitted PD01 driver pack')
    action.add_argument('--check', type=Path, help='verify the installed driver pack')
    args = parser.parse_args()
    data = fitted_pack()
    if args.out:
        args.out.write_bytes(data)
    elif gzip.decompress(args.check.read_bytes()) != gzip.decompress(data):
        parser.error('stale fitted driver pack')
    print(f"Fitted drivers: {len(data):,} bytes")


if __name__ == '__main__':
    main()
