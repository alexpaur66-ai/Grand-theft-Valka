"""Check the optional driver against a baked player saloon coachwork pack."""
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import fitted
import pack
import pose


def require(condition, message):
    if not condition:
        raise ValueError(message)


def first(triangles, point, ray):
    hits = pose.ray_hits(triangles, point, ray)
    return hits[0] if len(hits) else np.inf


def door_clearance(triangles, points):
    """Minimum lateral gap at common Y/Z offsets, using the inner door surface."""
    a = triangles[:,0,1:]
    u, v = triangles[:,1,1:] - a, triangles[:,2,1:] - a
    area = u[:,0]*v[:,1] - u[:,1]*v[:,0]
    face = abs(area) > 1.e-10
    a, u, v, area = a[face], u[face], v[face], area[face]
    x = triangles[face,:,0]
    q = points[:,None,1:] - a
    s = (q[:,:,0]*v[:,1] - q[:,:,1]*v[:,0]) / area
    t = (u[:,0]*q[:,:,1] - u[:,1]*q[:,:,0]) / area
    xs = x[:,0] + s*(x[:,1]-x[:,0]) + t*(x[:,2]-x[:,0])
    inner = np.where((s >= 0) & (t >= 0) & (s+t <= 1), xs, -np.inf).max(axis=1)
    return (points[:,0] - inner).min()


def coachwork(path, hinge):
    batches = pack.read(path)
    installed = any(b['info']['part'] == 'doorL' for b in batches)

    def on_door(info):
        return info['part'] == 'doorL' if installed else info['name'].startswith('doorFL')

    moving = [b for b in batches if on_door(b['info'])]
    names = {'Paint', 'Trim', 'Glass', 'Mirror'} if installed else {'doorFL', 'doorFLTrim', 'doorFLGlass'}
    require({b['info']['name'] for b in moving} == names, 'Expected a hinge-relative driver door')
    shell = {'solid': [], 'glass': []}
    for b in batches:
        info = b['info']
        mode, name = info['mode'], info['name']
        if mode in shell and not name.startswith('wheel') and info['part'] != 'shadow':
            tris = b['P'][b['I']]
            shell[mode].append(tris + hinge if on_door(info) else tris)
    return (np.concatenate(shell['solid']), np.concatenate(shell['glass']),
            np.concatenate([b['P'][b['I']] for b in moving]))


def cabin_fit(batches, fit, P, groups):
    trim = next(b for b in batches if b['info']['name'] == 'Trim')
    faces = trim['P'][trim['I']]
    x, y, z = faces.mean(1).T
    dx = abs(x - fit.hip[0])
    back = faces[(dx < .233) & (y > .542) & (y < 1.101) & (z > -.185) & (z < -.028)]
    headrest = faces[(dx < .125) & (y > 1.075) & (y < 1.274) & (z > -.29) & (z < -.15)]
    cushion = faces[(dx < .233) & (y > .51) & (y < .575) & (z > -.042) & (z < .457)]

    def clearance(surface, points):
        origins = points.copy()
        origins[:,2] = .10
        distances = build.first_hits(surface, origins, (0,0,-1.))
        return (points[:,2] + distances - .10).min()

    torso = P[(P[:,1] > .542) & (P[:,1] < 1.10) & (abs(P[:,0]-fit.hip[0]) < .22)]
    head = P[np.isin(groups,(1,2,3)) & (P[:,1] > 1.09)]
    back_gap = clearance(back, torso)
    head_gap = clearance(headrest, head)
    highest = head[np.argsort(-head[:,1])[:32]]
    liner_gap = build.first_hits(faces, highest, (0,1.,0))
    require(-.003 < back_gap < .040, 'Backrest collides with the torso or leaves a visible gap')
    require(-.002 < head_gap < .060, 'The head restraint collides with the figure or misses its envelope')
    require(np.isfinite(liner_gap).all() and liner_gap.min() > .04, 'Figure hits the detailed headliner')
    pelvis = P[np.isin(groups,(0,4,5,9,15)) & (P[:,1] < fit.hip[1]-.022)]
    probes = pelvis.copy()
    probes[:,1] = .68
    cushion_depth = (.68 - build.first_hits(cushion, probes, (0,-1.,0)) - pelvis[:,1]).max()
    require(-.008 < cushion_depth < .020, 'The sculpted cabin cushion misses or swallows the pelvis')

    wheel = next(b['P'] for b in batches if b['info']['name'] == 'wheel')
    radius = np.hypot(wheel[:,0], wheel[:,1])
    tube = np.hypot(radius-fit.car.rim, wheel[:,2])
    rim = wheel[(radius > fit.car.rim-fit.car.tube-.002) & (abs(tube-fit.car.tube) < .002)]
    require(len(rim) > 100, 'Expected matching cabin wheel hardpoints')
    tilt = pose.rot((1.,0.,0.), math.radians(fit.car.column_deg))
    gaps = []
    for angle in range(-408,409,17):
        spin = pose.rot((0,0,1.), math.radians(angle))
        world = rim @ (tilt @ spin).T + fit.car.wheel
        for hand in ((8,18),(14,19)):
            grip = P[np.isin(groups, hand)]
            gaps.append(np.sqrt(((world[:,None] - grip[None])**2).sum(2).min()))
    require(max(gaps) < .010, 'A hand lost the real cabin rim')
    print(f'  actual cabin: roof {liner_gap.min()*1000:.1f} mm, '
          f'backrest {back_gap*1000:.1f} mm, headrest {head_gap*1000:.1f} mm, '
          f'cushion depth {cushion_depth*1000:.1f} mm, max grip gap {max(gaps)*1000:.1f} mm')


def check(contract_path, coachwork_path, baseline_path, cabin_path):
    fit = fitted.saloon_fit(contract_path)
    contract = json.loads(contract_path.read_text(encoding='utf-8'))
    default = fitted.fitted_pack()
    if baseline_path:
        require(default == baseline_path.read_bytes(), 'Default two-car gzip changed')
    original = [b for _, _, batches in fitted.baked() for b in batches]
    extra = list(fitted.baked(fit))
    require(build.pd01([b for _, _, batches in extra[:-1] for b in batches]) == build.pd01(original),
            'Opting in changed one of the previous figures')
    _, driver, variants = extra[-1]
    require(np.linalg.norm(driver.eye-fit.car.eye) < .025, 'Fitted eye moved from the contract')
    require(all(34 < m['elbow_bend_deg'] < 85 and m['grip_error'] < .001 for m in driver.reach.values()),
            'Arm is overextended or misses the nominal steering grip')

    door = contract['door_front_left']
    hinge = np.array(door['hinge_point'])
    axis = pose.unit(np.array(door['hinge_axis']))
    opaque, panes, moving = coachwork(coachwork_path, hinge)
    cabin = pack.read(cabin_path) if cabin_path else None
    sweep = [moving @ pose.rot(axis, math.radians(a)).T + hinge
             for a in np.linspace(0, door['open_deg'], 69)]
    for pitch in (-8., 0., 3.):
        for yaw in (-12., 0., 12.):
            ray = pose.ypr(yaw=math.radians(yaw), pitch=math.radians(-pitch))[:,2]
            require(first(panes, fit.car.eye, ray) < first(opaque, fit.car.eye, ray),
                    'Coachwork obstructs a forward road sightline')

    meshes = pose.residents()[2*fit.style:2*fit.style+2]
    cushion = contract['seat_driver']['cushion_top']
    for src, (info,P,N,_,colors,tris), budget in zip(meshes, variants, (19000, 2000)):
        require(info['part'] == 'saloon' and info['texture'] == 'Crowd/Cloth' and len(tris) < budget,
                'Incorrect saloon render batch')
        require(np.all(colors[:,3] == 255), 'Static driver retained skinning weights')
        A,B,C = P[tris].transpose(1,0,2)
        require(np.all((np.cross(B-A,C-A)*N[tris].sum(1)).sum(1) > 0), 'Reversed or degenerate triangle')

        g = fitted.weights(src)
        head = np.isin(g, (1,2,3))
        highest = P[head][np.argsort(-P[head,1])[:40]]
        room = build.first_hits(opaque, highest, (0,1.,0))
        require(np.all(np.isfinite(room)) and room.min() > .04, 'The head touches the real headliner')
        left = P[(P[:,0] < -.55) & (P[:,1] >= fit.floor)]
        clearance = min(door_clearance(surface, left) for surface in sweep)
        require(.035 < clearance < np.inf, 'The occupied driver fouls the swinging door')

        face = P[tris[head[tris].all(1)]]
        for eye in ((-5.8,1.58,2.6),(-2.,1.45,4.6)):
            count = 0
            for offset in ((-.04,0,0),(0,0,0),(.04,0,0),(0,.04,0)):
                ray = driver.eye + offset - eye
                count += first(panes, eye, ray) < first(face, eye, ray) < first(opaque, eye, ray)
            require(count >= 2, 'Exterior driver is hidden behind a pillar')

        hip = np.isin(g, (0,4,5,9,15)) & (P[:,1] < fit.hip[1]-.022)
        pan = hip & (abs(P[:,0]-fit.hip[0]) < .22) & (P[:,2] >= -.05) & (P[:,2] <= .45)
        pan_depth = cushion - P[pan,1].min()
        require(-.008 < pan_depth < .018, 'Hip floats above or sinks into the cushion')
        for foot in (11,17):
            require(abs(P[g == foot,1].min()-fit.floor) < .005, 'Sole misses the nominal floor')
        require(not np.any((P[:,1] > .70) & (P[:,2] > contract['cabin_bounds']['z_front_dash'])),
                'Arms or legs intrude into the dash')

        gap = build.rim_distance(P, fit.car)
        hands = np.isin(g, (8,14,18,19))
        require(gap[~hands].min() > .015, 'Only hands should touch the nominal rim')
        for grip in ((8,18),(14,19)):
            require(-.014 < gap[np.isin(g,grip)].min() < -.001, 'Fingers do not wrap the nominal rim')
        print(f"{info['name']}: {len(tris):,} triangles, roof {room.min()*1000:.1f} mm, "
              f"door {clearance*1000:.1f} mm, cushion depth {pan_depth*1000:.1f} mm")
        if cabin:
            cabin_fit(cabin, fit, P, g)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contract', type=Path,
                        default=Path(__file__).resolve().parents[2]/'PlayerSaloon/Coachwork/contract.json')
    parser.add_argument('--coachwork', type=Path, required=True, help='hinge-relative Saloon.bytes')
    parser.add_argument('--baseline', type=Path, help='previous two-car Drivers.bytes for a gzip byte comparison')
    parser.add_argument('--cabin', type=Path, help='SaloonCabin.bytes, with its unplaced steering wheel')
    args = parser.parse_args()
    try:
        check(args.contract, args.coachwork, args.baseline, args.cabin)
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')
