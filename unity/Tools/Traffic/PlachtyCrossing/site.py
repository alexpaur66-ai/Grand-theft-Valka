"""Build site.json for the Plachty zebra walk group from pinned inputs.

Inputs (read with `git show`, never from a working tree):
  * #334 head f3c67f2 ReturnMarkings/layout.json: zebra centre, travel yaw,
    carriageway half-widths at the zebra.
  * #324 head 9d8869c AndelReturn/contract.json: footway shoulder width and
    the leg the zebra sits on.
  * osm-snapshot.json (this folder): crossing tags, footway nodes, buildings.
  * main Transit/Track.csv: tram centreline, to keep away from the rail.

    python3 -I site.py            # rewrite site.json
    python3 -I site.py --check    # compare with the committed file
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'unity', 'Tools', 'Smichov', 'data'))
from projection import xz  # noqa: E402

PINS = {'markings': 'f3c67f2', 'route': '9d8869c'}
NODE = 1511563738
ZEBRA_LENGTH = 3.60        # along the road, as markings.py / #334
BODY = 0.28                # walker square half-size, WalkContacts.cs
UMBRELLA = 0.55            # open umbrella radius used by the crowd (design here)
APPROACH = 8.0             # metres along the pavement to each walk end (design)


def git(*args):
    return subprocess.run(['git', '-C', ROOT] + list(args), check=True,
                          capture_output=True, text=True).stdout


def pinned(sha, path):
    return git('show', f'{sha}:{path}')


def seg_dist(p, a, b):
    ax, az = a; bx, bz = b; px, pz = p
    dx, dz = bx - ax, bz - az
    L = dx * dx + dz * dz
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L))
    return math.hypot(px - ax - t * dx, pz - az - t * dz)


def inside(p, poly):
    x, z = p; c = False
    for i in range(len(poly)):
        (x1, z1), (x2, z2) = poly[i], poly[i - 1]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            c = not c
    return c


def build():
    full = {k: git('rev-parse', v).strip() for k, v in PINS.items()}
    layout = json.loads(pinned(full['markings'], 'unity/Tools/Smichov/ReturnMarkings/layout.json'))
    contract = json.loads(pinned(full['route'], 'unity/Tools/Smichov/AndelReturn/contract.json'))
    zebra = next(i for i in layout['items'] if i['kind'] == 'zebra' and i['osm_node'] == NODE)
    leg = next(l for l in contract['legs'] if l['station_m'][0] <= zebra['s_m'] <= l['station_m'][1])
    snap = json.load(open(os.path.join(HERE, 'osm-snapshot.json'), encoding='utf-8'))
    node = snap['nodes'][str(NODE)]

    yaw = math.radians(zebra['yaw'])
    fwd = (math.sin(yaw), math.cos(yaw))          # travel direction, clockwise from +Z
    right = (fwd[1], -fwd[0])
    cx, cz = zebra['x'], zebra['z']
    left_hw, right_hw = zebra['span_left'], zebra['span_right']
    shoulder = leg['footway_shoulder_m']

    def at(across, along):
        return (round(cx + right[0] * across + fwd[0] * along, 3),
                round(cz + right[1] * across + fwd[1] * along, 3))

    sides = []
    for sign, hw in ((-1, left_hw), (+1, right_hw)):
        kerb = sign * hw
        wait_dry = sign * (hw + 0.22 + BODY)
        wait_wet = sign * (hw + 0.15 + UMBRELLA)
        pave = sign * (hw + shoulder / 2)
        sides.append({'side': 'left' if sign < 0 else 'right', 'kerb_across': round(kerb, 3),
                      'wait_across_dry': round(wait_dry, 3), 'wait_across_wet': round(wait_wet, 3),
                      'pavement_across': round(pave, 3), 'pavement_outer_across': round(sign * (hw + shoulder), 3)})

    # Evidence checks.
    ox, oz = xz(node['lon'], node['lat'])
    foot = next(w for w in snap['ways'] if w['kind'] == 'footway' and NODE in w['nodes'])
    ends = [xz(snap['nodes'][str(n)]['lon'], snap['nodes'][str(n)]['lat']) for n in foot['nodes'] if n != NODE]
    end_across = [round((e[0] - cx) * right[0] + (e[1] - cz) * right[1], 3) for e in ends]
    buildings = [[xz(snap['nodes'][str(n)]['lon'], snap['nodes'][str(n)]['lat']) for n in w['nodes']]
                 for w in snap['ways'] if w['kind'] == 'building'
                 and all(str(n) in snap['nodes'] for n in w['nodes'])]

    # Every point a walker can occupy: the pavement runs on both sides and the
    # crossing line itself, sampled every 5 cm.
    samples = []
    for s in sides:
        for across in (s['pavement_across'], s['wait_across_dry'], s['wait_across_wet']):
            for i in range(int(2 * APPROACH / .05) + 1):
                samples.append(at(across, -APPROACH + i * .05))
    for i in range(int((sides[1]['pavement_across'] - sides[0]['pavement_across']) / .05) + 1):
        for lane in (-.6, 0, .6):
            samples.append(at(sides[0]['pavement_across'] + i * .05, lane))
    clear = min(min(seg_dist(p, poly[i], poly[i - 1]) for poly in buildings for i in range(len(poly)))
                for p in samples)
    inside_any = sum(1 for p in samples for poly in buildings if inside(p, poly))

    track = []
    with open(os.path.join(ROOT, 'unity/Assets/PragueDrive/Resources/Transit/Track.csv'), encoding='utf-8') as f:
        next(f)
        for line in f:
            x, z = line.split(',')[:2]
            track.append((float(x), float(z)))
    tram = min(math.hypot(x - cx, z - cz) for x, z in track)

    return {
        'name': 'Plachty zebra walk group (tasks 479-481)',
        'frame': '+X east, +Z north, metres, game frame of #324; yaw clockwise from +Z',
        'pins': full,
        'licence': snap['licence'],
        'osm_node': NODE,
        'osm_tags': node['tags'],
        'osm_footway': foot['id'],
        'road_way': next(w['id'] for w in snap['ways'] if w['kind'] == 'road' and NODE in w['nodes']),
        'leg': leg['name'], 'leg_oneway': leg['oneway'],
        'centre': [cx, cz], 'travel_yaw_deg': zebra['yaw'],
        'forward': [round(fwd[0], 6), round(fwd[1], 6)], 'right': [round(right[0], 6), round(right[1], 6)],
        'station_m': zebra['s_m'],
        'stripes_station_m': [round(zebra['s_m'] - ZEBRA_LENGTH / 2, 2), round(zebra['s_m'] + ZEBRA_LENGTH / 2, 2)],
        'zebra_length_m': ZEBRA_LENGTH,
        'footway_shoulder_m': shoulder,
        'approach_m': APPROACH,
        'sides': sides,
        'evidence': {
            'node_projected_offset_m': round(math.hypot(ox - cx, oz - cz), 3),
            'footway_end_across_m': end_across,
            'buildings_in_snapshot': len(buildings),
            'min_building_clearance_m': round(clear, 3),
            'samples_inside_buildings': inside_any,
            'tram_track_distance_m': round(tram, 2),
        },
    }


def main():
    data = build()
    text = json.dumps(data, indent=1, ensure_ascii=False) + '\n'
    path = os.path.join(HERE, 'site.json')
    if '--check' in sys.argv:
        ok = open(path, encoding='utf-8').read() == text
        print('site.json current' if ok else 'site.json STALE')
        sys.exit(0 if ok else 1)
    open(path, 'w', encoding='utf-8', newline='\n').write(text)
    print(json.dumps(data['evidence']))


if __name__ == '__main__':
    main()
