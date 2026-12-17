"""Measured checks for CitySaloon: dimensions, wheels, arches, clearance, lamps.

    python3 unity/Tools/MotorPool/CitySaloon/measure.py          # print
    python3 unity/Tools/MotorPool/CitySaloon/measure.py --write  # refresh report.json
"""
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import city_saloon as cs  # noqa: E402

BOX_HALF_WIDTH, BOX_HALF_LENGTH = .90, 2.15   # traffic collision box (MotorPool README)


def by_name(bs):
    return {b['name']: b for b in bs}


def winding_ok(b):
    face = b['positions'][b['indices']]
    a, c, d = face.transpose(1, 0, 2)
    area = np.cross(c-a, d-a)
    return int(np.sum(np.sum(area*b['normals'][b['indices']].sum(axis=1), axis=1) <= 0))


def outward_fraction(b):
    """Share of triangles whose normal points away from the body centre (ellipsoid)."""
    t = b['positions'][b['indices']].astype(float)
    c = t.mean(axis=1)
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    g = (c-[0, .70, 0])/np.array([cs.W, .70, cs.L])**2
    return float(np.mean(np.sum(n*g, axis=1) > 0))


def tyre_points(steer, lift, side):
    m = cs.Mesh()
    cs.Saloon().wheel(m, side)
    p = np.concatenate([i[0] for i in m.items])
    c, s = math.cos(steer), math.sin(steer)
    rot = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return p@rot.T + [0, lift, 0]


def arch_clearance():
    """Smallest gap between a swept tyre and the arch ceiling or inner liner.

    Tyre points are placed about the static hub at every steer angle from -24°
    to 24° and every travel from full droop to full bump. Body-relative, so
    the arch stays put while the wheel moves."""
    worst_ceiling, worst_liner, worst_outer = 9., 9., 0.
    for steer in np.radians(np.linspace(-24, 24, 13)):
        for lift in np.linspace(-cs.DROOP, cs.BUMP, 7):
            for side in (1, -1):
                p = tyre_points(steer, lift, side)
                x = cs.TRACK + side*p[:, 0]   # distance from centre line, outward positive
                r = np.hypot(p[:, 1], p[:, 2])
                under = x <= cs.W               # inside the body side
                worst_ceiling = min(worst_ceiling, float(cs.ARCH_R - r[under].max()))
                worst_liner = min(worst_liner, float(x.min() - cs.LINER_X))
                worst_outer = max(worst_outer, float(x.max()))
    return worst_ceiling, worst_liner, worst_outer


def measure():
    bs = cs.batches()
    named = by_name(bs)
    body = np.concatenate([b['positions'] for b in bs if b['name'] not in cs.WHEELS])
    ceiling, liner, outer = arch_clearance()
    wheel = named['wheelFL']['positions']
    radial = np.hypot(wheel[:, 1], wheel[:, 2])
    centre = (wheel.max(axis=0)+wheel.min(axis=0))/2
    sweep_len = cs.AXLE + max(
        float(np.max(np.abs(p[:, 2]))) for p in (tyre_points(a, 0, 1) for a in np.radians(np.linspace(-24, 24, 25))))
    variants = {k: cs.digest([b for b in cs.batches(k) if b['name'] != 'Paint']) for k in cs.PALETTE}
    paint_geo = {k: cs.digest([dict(b, colors=b['colors'][:0]) for b in cs.batches(k) if b['name'] == 'Paint'])
                 for k in cs.PALETTE}
    return dict(
        triangles=int(sum(len(b['indices']) for b in bs)),
        triangles_per_batch={b['name']: int(len(b['indices'])) for b in bs},
        reversed_triangles=sum(winding_ok(b) for b in bs),
        min_normal_length=float(min(np.linalg.norm(b['normals'], axis=1).min() for b in bs)),
        paint_outward_fraction=round(outward_fraction(named['Paint']), 4),
        glass_outward_fraction=round(outward_fraction(named['Glass']), 4),
        length=round(2*float(np.abs(body[:, 2]).max()), 4),
        width_body=round(2*cs.W, 4),
        width_with_mirrors=round(2*float(np.abs(body[:, 0]).max()), 4),
        height=round(float(body[:, 1].max()), 4),
        ground_clearance_static=round(float(body[:, 1].min()), 4),
        ground_clearance_full_bump=round(float(body[:, 1].min())-cs.BUMP, 4),
        wheelbase=2*cs.AXLE, track=2*cs.TRACK,
        tyre_radius_measured=round(float(radial.max()), 6),
        wheel_pivot_offset=[round(float(v), 6) for v in centre],
        arch_ceiling_gap_min=round(ceiling, 4),
        inner_liner_gap_min=round(liner, 4),
        steered_tyre_max_half_width=round(outer, 4),
        steered_tyre_max_half_length=round(sweep_len, 4),
        fits_traffic_box=bool(np.abs(body[:, 0]).max() <= BOX_HALF_WIDTH and np.abs(body[:, 2]).max() <= BOX_HALF_LENGTH
                              and outer <= BOX_HALF_WIDTH and sweep_len <= BOX_HALF_LENGTH),
        palette=sorted(cs.PALETTE),
        palette_changes_only_paint_colour=len(set(variants.values())) == 1 and len(set(paint_geo.values())) == 1,
        lamps={k: dict(x=[round(float(named[k]['positions'][:, 0].min()), 3), round(float(named[k]['positions'][:, 0].max()), 3)],
                       z=[round(float(named[k]['positions'][:, 2].min()), 3), round(float(named[k]['positions'][:, 2].max()), 3)])
               for k in cs.LIGHTS},
        hubs={k: list(v) for k, v in cs.hubs().items()},
        wheel_travel=dict(bump=cs.BUMP, droop=cs.DROOP),
        sha256=cs.digest(bs),
    )


if __name__ == '__main__':
    r = measure()
    text = json.dumps(r, indent=1, ensure_ascii=False)+'\n'
    if '--write' in sys.argv:
        (HERE/'report.json').write_text(text)
    print(text)
