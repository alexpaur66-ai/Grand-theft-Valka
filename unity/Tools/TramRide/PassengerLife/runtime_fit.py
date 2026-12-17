"""Audit the installed tram skin against the baked floor, seats, rails and doors."""
import argparse
from collections import Counter
from itertools import product
import re

import numpy as np

from passenger_life import PACK, ROOT, TRAM_JS, VISIT, parse_eyes, parse_riders
from skin import skin
from tram_ride import point_triangle_distance, ray_hits, read_pack

TRANSIT = ROOT / 'unity/Assets/PragueDrive/Transit'


def load_motion():
    source = (TRANSIT / 'PassengerMotion.cs').read_text()
    limits = {k: float(v) for k, v in re.findall(r'(Max\w+) = (\.[\d]+)f', source)}
    entries = re.findall(r'new Seat\(\d+,\s*(-?\.[\d]+)f,\s*(-?[\d.]+)f,\s*(-?\.[\d]+)f,\s*(-?\.[\d]+)f\)', source)
    seats = [dict(X=float(x), Z=float(z), RestYaw=float(yaw)) for x, z, yaw, _ in entries]
    assert len(seats) == 4
    return limits, seats


def triangle_rows(batch, keep=None):
    indices = batch['I'] if keep is None else batch['I'][keep]
    rows = np.column_stack((batch['P'], batch['N'], batch['rgb']))[indices]
    return Counter(row.tobytes() for row in rows)


def benchmark(reference, batches, riders):
    base = read_pack(reference)
    originals = { (b['part'], b['name']): b for b in base }
    for b in batches:
        if b['part'] == 'passengers':
            continue
        key = (b['part'], b['name'])
        other = originals.pop(key)
        if b['name'] == 'Driver and passengers':
            old = triangle_rows(other)
            existing = triangle_rows(b)
            moved = triangle_rows(riders, riders['uv'][riders['I'][:, 0], 1] != 3)
            assert existing + moved == old, "Part of an original rider or fixture was changed"
        else:
            for field in ('P', 'N', 'I', 'rgb', 'uv', 'mode'):
                assert np.array_equal(b[field], other[field]), (key, field)
    assert not originals
    print(f"Original 38 batches preserve all {sum(len(b['I']) for b in base):,} faces and shading exactly")


def audit(reference):
    batches = read_pack(PACK)
    people = next(b for b in batches if b['name'] == 'Driver and passengers')
    riders = next(b for b in batches if b['part'] == 'passengers')
    P, I, uv = riders['P'], riders['I'], riders['uv']
    assert (uv[I] == uv[I[:, :1]]).all(), "A face crosses authored regions"
    regions = {(int(i), int(j)) for i, j in uv}
    assert regions == set(product(range(4), range(-1, 4))) | {(4, 3)}
    if reference:
        benchmark(reference, batches, riders)

    # Use the actual seat and floor meshes. The source floor measure rounds
    # to .834 m in controller code, while the baked surface is 0.8335 m.
    deck = next(b for b in batches if b['name'] == 'Saloon floor and ceiling')
    deck_tris = deck['P'][deck['I']][(deck['N'][deck['I'], 1] > .99).all(1)]
    cushion = people['P'][people['I']][people['rgb'][people['I'][:, 0]] == 0x87372b]
    feet = np.unique(P[(uv[:, 1] == 3) & (riders['rgb'] == 0x2f2b27) & (P[:, 1] < .834)], axis=0)
    assert len(feet) == 18
    floor_gap = max(point_triangle_distance(q, deck_tris).min() for q in feet)
    assert floor_gap < .0001
    fixed = P[uv[:, 1] == 3]
    source_seats, _, grip_z = parse_riders(TRAM_JS.read_text())
    assert len(source_seats) == 9
    cushion_overlap = np.inf
    for source in source_seats:
        x, z = .834*source['side'], source['z']
        p = fixed[(np.abs(fixed[:, 0] - x) < .15) & (np.abs(fixed[:, 2] - z) < .09) & (fixed[:, 1] > 1.20)]
        q = cushion[np.abs(cushion.mean(1)[:, 0] - x) < .19]
        q = q[np.abs(q.mean(1)[:, 2] - z) < .20]
        top = q[:, :, 1].max()
        assert p[:, 1].max() > top and p[:, 1].min() < top
        cushion_overlap = min(cushion_overlap, top - p[:, 1].min())

    # Samples over the full plausible head/torso bounds, including mixed
    # extremes. Outer aperture and closest actual eye rays must remain clear.
    limits, seats = load_motion()
    fields = ['Yaw', 'Pitch', 'Roll', 'Lean', 'Breath', 'Hand']
    bound = [limits[k] for k in ('MaxYaw', 'MaxPitch', 'MaxRoll', 'MaxLeanPitch', 'MaxBreath', 'MaxHandLift')]
    degrees = list(product(*[(-v, v) for v in bound]))
    degrees = [(*d[:-1], max(0, d[-1])) for d in degrees] + [(0,) * 6]
    grip_clear, rail_clear, aisle, window_clear, door_clear = [np.inf]*5
    nearest_hits = 0
    gaze = uv[:, 1] == 1
    nearest_rays = []
    for eye in parse_eyes(VISIT.read_text()):
        start = np.array(eye['eye'])
        z = min((-5.4, 0, 5.4), key=lambda d: abs(d - start[2]))
        for zz, yy in product(np.linspace(z - .4, z + .4, 5), np.linspace(.95, 2.25, 7)):
            delta = np.array([1.2375, yy, zz]) - start
            length = np.linalg.norm(delta)
            nearest_rays.append((start, delta / length, length))

    for values in degrees:
        poses = [dict(s, **dict(zip(fields, values))) for s in seats]
        posed, _ = skin(P, uv, poses)
        assert np.array_equal(posed[uv[:, 1] == 3], fixed)
        assert np.max(np.abs(posed - P)) < .09
        head = posed[gaze]
        aisle = min(aisle, float(np.abs(posed[:, 0]).min()))
        window_clear = min(window_clear, float(1.21 - np.abs(posed[:, 0]).max()))
        rail_clear = min(rail_clear, np.linalg.norm(np.column_stack((np.abs(head[:, 0]) - .573, head[:, 1] - 2.411)), axis=1).min() - .021)
        rail_xy = ((np.abs(head[:, 0]) - .573)**2 + (head[:, 1] - 2.266)**2)
        grip_clear = min(grip_clear, float(np.sqrt((rail_xy[:, None] + (head[:, 2:3] - grip_z)**2).min()) - .065))
        right = posed[posed[:, 0] > 0, 2]
        door_clear = min(door_clear, float(np.abs(right[:, None] - [0, -5.4, 5.4]).min() - .72))
        triangles = posed[I]
        nearest_hits += sum(bool((ray_hits(eye, direction, triangles) < length - 1e-6).any())
                            for eye, direction, length in nearest_rays)
    assert nearest_hits == 0
    assert rail_clear > .25 and grip_clear > .10 and aisle > .52
    assert window_clear > .08 and door_clear > .45
    print(f"18 shoe contacts within {floor_gap*1000:.3f} mm of deck, at least {cushion_overlap*1000:.1f} mm cushion overlap")
    print(f"{len(degrees)} skin sweeps, {len(nearest_rays)*len(degrees):,} nearest-door rays, no rider intersections")
    print(f"Head gaps to rail ≥{rail_clear:.3f} m and grip ≥{grip_clear:.3f} m")
    print(f"Actor edges ≥{aisle:.3f} m from aisle axis, ≥{window_clear:.3f} m from window plane, "
          f"right-side riders ≥{door_clear:.3f} m from doorway z bands")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=str, help='Optional pre-integration Tram.bytes for exact face comparison')
    audit(parser.parse_args().reference)


if __name__ == '__main__':
    main()
