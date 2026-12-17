"""Pose, skin, measure and optionally pack the seated drivers.

    python3 -I unity/Tools/Cabin/DriverPose/build.py            # report only
    python3 -I unity/Tools/Cabin/DriverPose/build.py --out /tmp/Drivers.bytes
    python3 -I unity/Tools/Cabin/DriverPose/build.py --poses unity/Tools/Cabin/DriverPose/poses.json

Reads Residents.bytes, Vltava.bytes, Crossover.bytes and Cockpit.bytes from
Resources; writes nothing unless asked.
"""
import argparse
import gzip
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack  # noqa: E402
import pose  # noqa: E402

SIZES = [1.04, .966, 1.057, .989, 1.012, .95, 1.046, 1.002, 1.037, .974, 1.017, .966]  # Crowd/routes.py
# Style 4: no tote or satchel (Crowd README: totes 1, 5, 9; satchels 3, 8).
STYLE = {'gt': 4, 'crossover': 4}
SILL = {'gt': .76, 'crossover': .894}   # lowest side-glass vertex, measured from the packs


def rim_distance(P, car):
    col = pose.rot((1, 0, 0), math.radians(car.column_deg))
    L = (P - np.array(car.wheel)) @ col
    rho = np.hypot(L[:, 0], L[:, 1])
    return np.hypot(rho - car.rim, L[:, 2]) - car.tube


def first_hits(tris, origins, direction, chunk=64):
    out = np.full(len(origins), np.inf)
    for i, o in enumerate(origins):
        h = pose.ray_hits(tris, o, direction)
        if len(h):
            out[i] = h[0]
    return out


def measure(car, near_far, p, tris):
    (P, N, a, b, w), far = near_far
    g = pose.joint_groups(a, b, w)
    hands = np.isin(g, (8, 14, 18, 19))
    head = np.isin(g, (1, 2, 3))
    arms = np.isin(g, (6, 7, 12, 13))
    m = {}
    m['eye_error_m'] = float(np.abs(p.eye - np.array(car.eye)).max())
    m['grip_error_m'] = max(v['grip_error'] for v in p.reach.values())
    m['shoulder_to_wrist_m'] = max(v['shoulder_to_wrist'] for v in p.reach.values())
    m['arm_limit_m'] = p.reach[1]['limit']
    m['elbow_bend_deg'] = [round(p.reach[s]['elbow_bend_deg'], 1) for s in (-1, 1)]
    # Fist on the rim: closest hand vertex to the rim tube surface.
    rd = rim_distance(P, car)
    m['hand_to_rim_surface_m'] = [float(rd[hands & (P[:, 0] < car.wheel[0])].min()),
                                  float(rd[hands & (P[:, 0] > car.wheel[0])].min())]
    m['non_hand_inside_rim_tube'] = int((rd[~hands] < 0).sum())
    m['non_hand_rim_clearance_m'] = float(rd[~hands].min())
    # Head room: upward rays from the 40 highest head vertices.
    top = np.argsort(-P[:, 1] * head)[:40]
    m['head_clearance_m'] = float(first_hits(tris, P[top], np.array([0, 1., 0])).min())
    # Outboard room for the shoulder and upper arm: rays towards the door.
    side = np.where(arms & (P[:, 0] < car.eye[0]))[0][::25]
    m['arm_to_door_m'] = float(first_hits(tris, P[side], np.array([-1., 0, 0])).min())
    # Anything above the sill must stay inside the shell: an outboard ray
    # from it has to meet the closed door, its glass or the body.
    shell = pose.interior(car, glass=True)
    up = np.where((P[:, 1] > SILL[car.name]) & (P[:, 0] < car.eye[0]))[0][::7]
    outside = int(np.isinf(first_hits(shell, P[up], np.array([-1., 0, 0]))).sum())
    m['above_sill_vertices_tested'] = int(len(up))
    m['above_sill_outside_cabin'] = outside
    m['pelvis_sink_into_cushion_m'] = float(p.sink)
    m['cushion_m'] = p.cushion
    m['eye_above_cushion_m'] = float(car.eye[1] - p.cushion)
    m['triangles_near'] = int(len(near_far[0][0]) and 0)
    return m


def build(car, residents=None, recline=20.):
    residents = residents or pose.residents()
    style = STYLE[car.name]
    near, far = residents[2 * style], residents[2 * style + 1]
    tris = pose.interior(car)
    p = pose.solve(car, near, recline, SIZES[style], tris=tris)
    sk_near = pose.skin(near, p)
    sk_far = pose.skin(far, p)
    m = measure(car, (sk_near, sk_far), p, tris)
    m['triangles_near'] = int(len(near['I']))
    m['triangles_far'] = int(len(far['I']))
    m['style'] = style
    m['size'] = SIZES[style]
    m['recline_deg'] = recline
    far_rd = rim_distance(sk_far[0], car)
    fg = pose.joint_groups(*sk_far[2:])
    m['far_non_hand_inside_rim_tube'] = int((far_rd[~np.isin(fg, (8, 14, 18, 19))] < 0).sum())
    return p, (near, sk_near), (far, sk_far), m


def pd01(batches):
    head, body = [], []
    for info, P, N, UV, C, I in batches:
        e = dict(info)
        e.update(nv=len(P), ni=I.size, hasUV=True, hasColor=True)
        head.append(e)
        body += [P.astype('<f4').tobytes(), N.astype('<f4').tobytes(), UV.astype('<f4').tobytes(),
                 C.astype('u1').tobytes(), I.astype('<u4').tobytes()]
    manifest = json.dumps({'batches': head}, separators=(',', ':')).encode()
    return b'PD01' + struct.pack('<I', len(manifest)) + manifest + b''.join(body)


def static_batch(src, skinned, part, name):
    P, N = skinned[0], skinned[1]
    UV = src['UV'] - np.floor(src['UV'])      # drop the joint indices
    C = src['C'].copy()
    C[:, 3] = 255                             # drop the skin weight
    info = {k: v for k, v in src['info'].items()}
    info.update(part=part, name=name)
    return info, P, N, UV, C, src['I']


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', help='write a gzipped PD01 pack with both drivers')
    ap.add_argument('--poses', help='write the solved joint poses as JSON')
    ap.add_argument('--recline', type=float, default=20.)
    a = ap.parse_args(argv)
    res = pose.residents()
    report, batches, poses = {}, [], {}
    for car in pose.CARS:
        p, (near, skn), (far, skf), m = build(car, res, a.recline)
        report[car.name] = m
        batches += [static_batch(near, skn, car.name, 'Driver near'), static_batch(far, skf, car.name, 'Driver far')]
        poses[car.name] = dict(style=m['style'], size=p.size, recline_deg=p.recline,
                               origin=[round(float(v), 5) for v in p.origin],
                               joints=[dict(p=[round(float(v), 5) for v in jp],
                                            r=[round(float(v), 6) for v in R.reshape(-1)]) for jp, R in p.joints])
    print(json.dumps(report, indent=1, default=lambda o: round(float(o), 4)))
    if a.out:
        data = pd01(batches)
        Path(a.out).write_bytes(gzip.compress(data, mtime=0))
        print('wrote', a.out, len(data), 'bytes raw')
    if a.poses:
        Path(a.poses).write_text(json.dumps(poses, indent=1) + '\n')
    return report


if __name__ == '__main__':
    main()
