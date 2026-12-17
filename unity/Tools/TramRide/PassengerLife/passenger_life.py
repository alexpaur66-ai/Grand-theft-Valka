"""Tram passengers in motion (tasks 443–445): survey, rider pick and envelope checks.

Reads committed sources only and changes nothing in the game:
  src/tram.js                                   rider, seat, grab and door layout
  unity/Assets/PragueDrive/Transit/TramVisit.cs the three seat-camera eyes
  unity/Assets/PragueDrive/Resources/Transit/Tram.bytes  the baked coach
  PassengerMotion.cs (this folder)              motion limits

Writes riders.json and seats.csv. `--check` fails if they are stale.
Coach-local metres: +X door side, +Y up, +Z forward (see ../README.md).
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
from tram_ride import read_pack  # noqa: E402

TRAM_JS = ROOT / 'src/tram.js'
VISIT = ROOT / 'unity/Assets/PragueDrive/Transit/TramVisit.cs'
PACK = ROOT / 'unity/Assets/PragueDrive/Resources/Transit/Tram.bytes'
MOTION = HERE / 'PassengerMotion.cs'

SEAT_X = .834
HEAD_Y = 1.963            # person(..., y=1.963, ...) in tram.js
HEAD_R = .115             # design sphere around the portrait head
HIP_Y = 1.30              # lean pivot, just above the 1.231 cushion
NECK_DY = -.12            # head turns about a point below its centre
SEAT_COLOURS = {0x87372b, 0xb04831, 0xcc6144, 0x91703f}
DOORS = (-5.4, 0.0, 5.4)  # StreetTram.DoorSpacing 5.4 about the centre door
DOOR_X = 1.2375           # outer edge of the bottom tread (TramRide README)
PICK_COUNT = 4


def parse_riders(js):
    body = js[js.index('function carriage'):]
    block = re.search(r'for\(const \[style,s,z,yaw,coat(?:,slot=-1)?\] of \[(.*?)\]\)person', body, re.S).group(1)
    rows = re.findall(r'\[(\d+),(-?1),(-?[\d.]+),(-?[\d.]+),0x([0-9a-f]{6})(?:,\d)?\]', block)
    riders = [dict(style=int(a), side=int(b), z=float(c), yaw=float(d), coat=int(e, 16)) for a, b, c, d, e in rows]
    seats = re.search(r'for\(const z of \[(-5\.03[^\]]*)\]\)', body).group(1)
    seats = [float(v) for v in seats.split(',')]
    grips = re.search(r'for\(let i=0;i<11;i\+\+\)\{\s*const z=(-?[\d.]+)\+i\*([\d.]+)', body)
    grip_z = [float(grips.group(1)) + i * float(grips.group(2)) for i in range(11)]
    return riders, seats, grip_z


def parse_eyes(cs):
    out = []
    for x, y, z, yaw, pitch, name in re.findall(
            r'\(new Vector3\((-?[\d.]+)f, (-?[\d.]+)f, (-?[\d.]+)f\), (-?\d+), (-?\d+), "([^"]+)"\)', cs):
        out.append(dict(name=name, eye=[float(x), float(y), float(z)], yaw=float(yaw), pitch=float(pitch)))
    return out


def parse_limits(cs):
    found = dict(re.findall(r'internal const float (\w+) = (-?[\d.]+)f;', cs))
    return {k: float(v) for k, v in found.items()}


def free_seats(seats, riders):
    taken = {(r['side'], r['z']) for r in riders}
    allseats = [(s, z) for s in (-1, 1) for z in seats
                if not (s > 0 and any(abs(d - z) < .91 for d in DOORS))]
    return allseats, [p for p in allseats if p not in taken]


def choose(riders, eyes):
    """The riders nearest the two window seats, two for each eye."""
    chosen = []
    for eye in [e for e in eyes if 'window' in e['name']]:
        ex, _, ez = eye['eye']
        ranked = sorted((r for r in riders if r not in chosen),
                        key=lambda r: math.hypot(r['side'] * SEAT_X - ex, r['z'] - ez))
        chosen += ranked[:PICK_COUNT // 2]
    return sorted(chosen, key=lambda r: r['z'])


def rider_box(r):
    x = r['side'] * SEAT_X
    return dict(x=[x - .32, x + .32], y=[1.25, 2.2], z=[r['z'] - .3, r['z'] + .45])


def pick_mask(batch, rider):
    P, I, rgb = batch['P'], batch['I'], batch['rgb']
    c = P[I].mean(axis=1)
    b = rider_box(rider)
    inside = np.ones(len(I), bool)
    for k, axis in enumerate('xyz'):
        inside &= (c[:, k] > b[axis][0]) & (c[:, k] < b[axis][1])
    colour = rgb[I[:, 0]]
    seat = np.isin(colour, list(SEAT_COLOURS))
    return inside & ~seat, colour


def door_yaw(r):
    x = r['side'] * SEAT_X
    z = min(DOORS, key=lambda d: abs(d - r['z']))
    return math.atan2(DOOR_X - x, z - r['z'])


def rot(v, pivot, roll, pitch, yaw=0.0):
    """Rotate v about pivot: yaw about +Y, then pitch about +X, then roll about +Z."""
    d = np.asarray(v, float) - pivot
    cy, sy = math.cos(yaw), math.sin(yaw)
    d = np.array([d[0] * cy + d[2] * sy, d[1], -d[0] * sy + d[2] * cy])
    cp, sp = math.cos(pitch), math.sin(pitch)
    d = np.array([d[0], d[1] * cp - d[2] * sp, d[1] * sp + d[2] * cp])
    cr, sr = math.cos(roll), math.sin(roll)
    d = np.array([d[0] * cr + d[1] * sr, -d[0] * sr + d[1] * cr, d[2]])
    return pivot + d


def envelope(r, lim):
    """Head-sphere centres over the corners of the motion limits."""
    x = r['side'] * SEAT_X
    hip = np.array([x, HIP_Y, r['z']])
    head = np.array([x, HEAD_Y, r['z']])
    out = []
    for roll in (-lim['MaxLeanRoll'], 0, lim['MaxLeanRoll']):
        for pitch in (-lim['MaxLeanPitch'], 0, lim['MaxLeanPitch']):
            for gy in (-lim['MaxGazeYaw'], 0, lim['MaxGazeYaw']):
                for gp in (-lim['MaxGazePitch'], 0, lim['MaxGazePitch']):
                    neck = head + [0, NECK_DY, 0]
                    h = rot(head, neck, 0, -gp, gy)          # head about the neck
                    h = rot(h, hip, roll, pitch)               # body lean about the hip
                    out.append(h)
    return np.array(out)


def seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - (a + np.outer(t, ab) if p.ndim > 1 else a + t * ab), axis=-1)


def reference_people(pack=PACK):
    """Recover the study's original triangles from a current or historic pack."""
    batches = read_pack(pack)
    people = next(b for b in batches if b['name'] == 'Driver and passengers')
    skin = next((b for b in batches if b['part'] == 'passengers'), None)
    if skin is None:
        return people
    original = skin['uv'][skin['I'][:, 0], 1] != 3
    return dict(P=np.concatenate((people['P'], skin['P'])),
                rgb=np.concatenate((people['rgb'], skin['rgb'])),
                I=np.concatenate((people['I'], skin['I'][original] + len(people['P']))))


def survey():
    js = TRAM_JS.read_text(encoding='utf8')
    riders, seats, grip_z = parse_riders(js)
    eyes = parse_eyes(VISIT.read_text(encoding='utf8'))
    lim = parse_limits(MOTION.read_text(encoding='utf8'))
    allseats, free = free_seats(seats, riders)
    chosen = choose(riders, eyes)
    batch = reference_people()

    report = dict(sources=dict(tram_js='src/tram.js carriage()', eyes='Transit/TramVisit.cs Views',
                               pack='Resources/Transit/Tram.bytes batch "Driver and passengers"'),
                  seats=dict(total=len(allseats), occupied_baked=len(riders), free=len(free),
                             free_after=len(free), note='Moving riders keep their own seats; no free seat is used.'),
                  seat_colours=[f'{c:06x}' for c in sorted(SEAT_COLOURS)],
                  eyes=eyes, limits=lim, riders=[])
    union = np.zeros(len(batch['I']), bool)
    for k, r in enumerate(chosen):
        mask, colour = pick_mask(batch, r)
        coat_total = int((colour == r['coat']).sum())
        coat_inside = int(((colour == r['coat']) & mask).sum())
        overlap = int((union & mask).sum())
        union |= mask
        head = np.array([r['side'] * SEAT_X, HEAD_Y, r['z']])
        env = envelope(r, lim)
        # Grab handles: torus centres at (±.573, 2.266, z), ring radius .056 + .009 tube.
        grips = np.array([[r['side'] * .573, 2.266, z] for z in grip_z])
        grip_gap = float(min(np.linalg.norm(env[:, None] - grips[None], axis=2).min() - HEAD_R - .065, 9))
        # Rail along the coach at y 2.411, x ±.573.
        rail_gap = float(np.abs(env[:, 1] - 2.411).min() - HEAD_R - .021)
        aisle_static = float(SEAT_X - HEAD_R)
        aisle_moving = float((r['side'] * env[:, 0]).min() - HEAD_R)
        report['riders'].append(dict(
            id=k, seed=0x443 + k, style=r['style'], side=r['side'], seat_z=r['z'], baked_yaw=r['yaw'],
            coat=f"{r['coat']:06x}", door_yaw=round(door_yaw(r), 4),
            head=[round(v, 4) for v in head], pick_box=rider_box(r),
            triangles_removed=int(mask.sum()), coat_triangles=coat_total, coat_in_pick=coat_inside,
            overlap_with_other_picks=overlap,
            head_to_grip_min=round(grip_gap, 4), head_to_rail_min=round(rail_gap, 4),
            head_aisle_edge_static=round(aisle_static, 4), head_aisle_edge_moving=round(aisle_moving, 4)))
    seat_touched = int((union & np.isin(batch['rgb'][batch['I'][:, 0]], list(SEAT_COLOURS))).sum())
    report['pick'] = dict(batch_triangles=int(len(batch['I'])), removed=int(union.sum()),
                          seat_colour_triangles_removed=seat_touched)

    # Door sightlines: from every seat eye to the three door openings
    # (centre of the clear doorway, 0.95–2.25 m above the floor), a grid of
    # 5 × 7 targets each. Count rays passing within HEAD_R of a moving head
    # envelope, against the static heads that are baked today.
    blocked = []
    for e in eyes:
        eye = np.array(e['eye'])
        for d in DOORS:
            targets = np.array([[DOOR_X, .834 + y, d + z] for y in np.linspace(.95, 2.25, 7)
                                for z in np.linspace(-.4, .4, 5)])
            static = moving = 0
            for t in targets:
                hit_s = hit_m = False
                for r in chosen:
                    h = np.array([r['side'] * SEAT_X, HEAD_Y, r['z']])
                    hit_s |= seg_dist(h, eye, t) < HEAD_R
                    hit_m |= seg_dist(envelope(r, lim), eye, t).min() < HEAD_R
                static += hit_s
                moving += hit_m
            nearest = d == min(DOORS, key=lambda v: abs(v - e['eye'][2]))
            blocked.append(dict(eye=e['name'], door=d, nearest_door=nearest, rays=len(targets),
                                static=int(static), moving_worst=int(moving)))
    report['door_sightlines'] = blocked
    seats_csv = 'rider,seed,door_yaw\n' + ''.join(f"{r['id']},{r['seed']},{r['door_yaw']}\n" for r in report['riders'])
    return report, seats_csv


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    report, seats_csv = survey()
    text = json.dumps(report, indent=1, ensure_ascii=False) + '\n'
    outs = {HERE / 'riders.json': text, HERE / 'seats.csv': seats_csv}
    if args.check:
        stale = [p.name for p, t in outs.items() if not p.exists() or p.read_text(encoding='utf8') != t]
        if stale:
            sys.exit(f'stale: {stale}')
        print('riders.json and seats.csv are current')
        return
    for p, t in outs.items():
        p.write_text(t, encoding='utf8', newline='\n')
    print(json.dumps(report['pick']), json.dumps(report['seats']))


if __name__ == '__main__':
    main()
