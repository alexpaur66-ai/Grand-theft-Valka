"""Offline evaluator of the coach skin. Uses poses from production PassengerMotion."""
from math import cos, sin

import numpy as np


def rotation(axis, angle):
    m = np.eye(3)
    a, b = (axis + 1) % 3, (axis + 2) % 3
    m[a, a] = m[b, b] = cos(angle)
    m[a, b], m[b, a] = -sin(angle), sin(angle)
    return m


def smooth(t):
    t = np.clip(t, 0, 1)
    return t*t*(3 - 2*t)


def skin(points, markers, poses, normals=None):
    """Match the two-influence bind at rest and its animated local transforms."""
    out_p = points.copy()
    out_n = None if normals is None else normals.copy()
    for slot, pose in enumerate(poses):
        keep = markers[:, 0] == slot
        r = markers[keep, 1]
        p = points[keep]
        y = p[:, 1]
        hip = np.array([pose['X'], 1.364, pose['Z']])
        neck = hip + [0, 1.856 - 1.364, 0]
        scale = np.diag([1 + .55*pose['Breath'], 1, 1 + pose['Breath']])
        body = rotation(0, pose['Lean']) @ rotation(2, pose['Roll']) @ scale
        gaze = (rotation(1, pose['RestYaw'] + pose['Yaw'])
                @ rotation(0, pose['Pitch']) @ rotation(1, -pose['RestYaw']))
        body_weight = np.where(r == 0, smooth((y - 1.35) / .33), r != 3)
        neck_weight = np.where(r == 1, 1, np.where(r == -1, smooth((y - 1.815) / .110), 0))
        hand_weight = np.where(r == 2, smooth((1.515 - y) / .104), 0)
        # Body/neck and body/forearm never share the same vertices.
        posed = p + neck_weight[:, None]*((p - neck) @ gaze.T + neck - p)
        posed[:, 1] += hand_weight*pose['Hand']
        p_body = (posed - hip) @ body.T + hip
        out_p[keep] = p + body_weight[:, None]*(p_body - p)
        if out_n is not None:
            n = normals[keep]
            n_gaze = n + neck_weight[:, None]*(n @ gaze.T - n)
            n_body = n_gaze @ np.linalg.inv(body)
            n = n + body_weight[:, None]*(n_body - n)
            out_n[keep] = n / np.linalg.norm(n, axis=1, keepdims=True)
    return out_p, out_n
