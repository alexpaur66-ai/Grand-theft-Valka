"""Audit the crossover's instruments and measure the installed cluster.

Both packs come from the production generator. The baseline uses the
archived pre-cluster cockpit sources. The fitted bake must equal the
installed pack byte for byte.

    python3 -B unity/Tools/MotorPool/CrossoverCluster/cluster.py          # write results.json
    python3 -B unity/Tools/MotorPool/CrossoverCluster/cluster.py --check  # confirm it is current
"""
import argparse
from contextlib import contextmanager
import gzip
import hashlib
import importlib.util
import json
from math import atan2, degrees, radians
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np
import shapely as sh

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / 'unity/Tools/PlayerCar'))
sys.path.insert(0, str(REPO / 'unity/Tools/Cabin'))
import playercar as pc  # noqa: E402
from forms import turn  # noqa: E402
sys.path.insert(0, str(HERE))
import apply_cluster  # noqa: E402

PACK = 'unity/Assets/PragueDrive/Resources/Car/Crossover.bytes'
LAMPS = ('telltaleL', 'telltaleR', 'telltaleBrake', 'telltaleLights')
GEARS = ('gearR', 'gear1', 'gear2', 'gear3', 'gear4')
# Wheel angles to test: the 12:1 box turns the rim 12 × 36.5° = 438° at full lock.
WHEEL_ANGLES = list(range(-450, 451, 15))


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def floats(text, pattern):
    return [float(v) for v in re.findall(pattern, text)]


def drive_facts(root):
    model = (root / 'unity/Assets/PragueDrive/Simulation/DriveModel.cs').read_text(encoding='utf8')
    readings = (root / 'unity/Assets/PragueDrive/Cabin/CabinReadings.cs').read_text(encoding='utf8')
    cabin = (root / 'unity/Assets/PragueDrive/Cabin/CrossoverCabin.cs').read_text(encoding='utf8')
    top, = floats(model, r'float limit = Reversing \? [\d.]+f : ([\d.]+)f;')
    reverse, = floats(model, r'float limit = Reversing \? ([\d.]+)f')
    rpm_cap, = floats(model, r'Rpm = Approach\(Rpm, Min\(([\d.]+)f')
    idle, = floats(model, r'Rpm = ([\d.]+)f;')
    eye = [float(v) for v in re.search(r'Eye = new Vector3\((-?[.\d]+)f, (-?[.\d]+)f, (-?[.\d]+)f\)', cabin).groups()]
    uses = 'readings.CrossoverSpeed' if 'readings.CrossoverSpeed' in cabin else 'readings.Speed'
    field = 'CrossoverSpeed' if uses.endswith('CrossoverSpeed') else 'Speed'
    scale_definition = (r'CrossoverSpeedLimit = ([\d.]+)f' if field == 'CrossoverSpeed'
                        else r'Speed = Dial\(car\.Kph, ([\d.]+)f\)')
    limit, = floats(readings, scale_definition)
    tach, = floats(readings, r'Tach = Dial\(car\.Rpm, ([\d.]+)f\)')
    return dict(top_kph=top * 3.6, reverse_limit_kph=reverse * 3.6, rpm_cap=rpm_cap, idle_rpm=idle,
                eye=eye, speed_full_scale=limit, tach_full_scale=tach,
                telltales_mounted=all(f'"{p}"' in cabin for p in LAMPS))


def dial_angle(value, limit):
    return 132 - 264 * min(1, max(0, value / limit))


def to_body(local_mm, pivot, tilt):
    return turn(x=tilt) @ (np.asarray(local_mm, float) * .001) + np.asarray(pivot)


def pose(batch, pivots, angle=0):
    p = batch['P']
    if batch['part'] in pivots:
        origin, tilt = pivots[batch['part']]
        p = p @ turn(x=tilt, z=angle).T + origin
    return p[batch['I']]


def subtended(eye, a, b):
    u, v = a - eye, b - eye
    return degrees(np.arccos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1))) * 60


def side(cp, pack, facts):
    """Measure one version of the cluster."""
    eye = np.array(facts['eye'])
    pivots = {'cabinWheel': (cp.WHEEL_PIVOT, cp.WHEEL_TILT), 'cabinTach': (cp.TACH_PIVOT, cp.DIAL_TILT),
              'cabinSpeed': (cp.SPEED_PIVOT, cp.DIAL_TILT)}
    speed_limit = facts['speed_full_scale']
    divisions = int(speed_limit // 5)
    tick_arc = [to_body([*cp.dial_point(k / divisions, 53.6), -1], cp.SPEED_PIVOT, cp.DIAL_TILT)
                for k in (0, 1)]
    scale = dict(
        full_scale_kph=speed_limit,
        forward_cap_kph=round(facts['top_kph'], 2),
        sweep_used_at_forward_cap=round(1 - (dial_angle(facts['top_kph'], speed_limit) + 132) / 264, 4),
        degrees_per_kph=round(264 / speed_limit, 4),
        minor_tick_kph=5,
        minor_tick_arcmin_from_eye=round(subtended(eye, *tick_arc), 2),
        needle_degrees={str(v): round(dial_angle(v, speed_limit), 2)
                        for v in (0, 30, 50, round(facts['top_kph'], 1), 120, 131)},
        reverse_needle_degrees=round(dial_angle(facts['reverse_limit_kph'], speed_limit), 2),
        tach_idle_degrees=round(dial_angle(facts['idle_rpm'], facts['tach_full_scale']), 2),
        tach_cap_degrees=round(dial_angle(facts['rpm_cap'], facts['tach_full_scale']), 2),
    )

    # Items the driver must read: every major numeral, the units, the telltales.
    items = []
    for part, pivot, majors in (('tach', cp.TACH_PIVOT, 7), ('speed', cp.SPEED_PIVOT, int(speed_limit // 20))):
        for k in range(majors + 1):
            radius = getattr(cp, 'SPEED_NUMERAL_RADIUS', 38.6) if part == 'speed' else 38.6
            items.append((f'{part} {k}', to_body([*cp.dial_point(k / majors, radius), -1], pivot, cp.DIAL_TILT)))
    tells = getattr(cp, 'TELLTALES', {})
    for speed, entries in tells.items():
        pivot = cp.SPEED_PIVOT if speed else cp.TACH_PIVOT
        for name, centre, _, _ in entries:
            items.append((name, to_body([*centre, cp.LIT_Z], pivot, cp.DIAL_TILT)))
    if tells:
        items.extend([
            ('gear', to_body([*cp.GEAR_CENTRE, cp.GEAR_Z], cp.SPEED_PIVOT, cp.DIAL_TILT)),
            ('km/h', to_body([*cp.SPEED_UNIT, -1], cp.SPEED_PIVOT, cp.DIAL_TILT)),
            ('×1000 RPM', to_body([*cp.TACH_UNIT, -1], cp.TACH_PIVOT, cp.DIAL_TILT)),
        ])

    wheel = [b for b in pack if b['part'] == 'cabinWheel']
    fixed = np.concatenate([pose(b, pivots) for b in pack if b['part'] in ('cabin', 'body', 'clusterScale')
                            and b['mode'] != 'glass'])
    needles = np.concatenate([pose(b, pivots, dial_angle(0, 1)) for b in pack
                              if b['part'] in ('cabinTach', 'cabinSpeed')])
    # Every vertex of every lit telltale and gear letter, not just its centre.
    lit_parts = [b for b in pack if b['part'] in LAMPS + GEARS]
    vertex_blocked, vertex_fixed = {}, {}
    vertices = 0
    rims = {angle: np.concatenate([pose(b, pivots, angle) for b in wheel]) for angle in WHEEL_ANGLES}
    for b in lit_parts:
        for v in np.unique(np.round(b['P'], 6), axis=0):
            d = v - eye
            dist = np.linalg.norm(d)
            u = d / dist
            vertices += 1
            hits = sum(pc.first_hit(eye, u, r) < dist for r in rims.values())
            if hits:
                vertex_blocked[b['part']] = vertex_blocked.get(b['part'], 0) + int(hits)
            if pc.first_hit(eye, u, fixed) < dist - .00008:
                vertex_fixed[b['part']] = vertex_fixed.get(b['part'], 0) + 1
    wet = [b for b in pack if b['part'] == 'wetScreen']
    wet_tris = np.concatenate([b['P'][b['I']] for b in wet]) if wet else None
    blocked, fixed_blocked, wet_blocked = {}, [], []
    for name, mark in items:
        d = mark - eye
        dist = np.linalg.norm(d)
        u = d / dist
        if pc.first_hit(eye, u, fixed) < dist - .004 or pc.first_hit(eye, u, needles) < dist - .004:
            fixed_blocked.append(name)
        if wet_tris is not None and pc.first_hit(eye, u, wet_tris) < dist:
            wet_blocked.append(name)
        for angle, rim in rims.items():
            if pc.first_hit(eye, u, rim) < dist:
                blocked.setdefault(name, []).append(angle)
    visibility = dict(
        items=len(items), wheel_angles=len(WHEEL_ANGLES),
        blocked_by_fixed_trim_or_idle_needles=fixed_blocked,
        blocked_by_wet_screen=wet_blocked,
        blocked_by_rim={k: [v[0], v[-1], len(v)] for k, v in blocked.items()},
        rim_blocked_pairs=sum(len(v) for v in blocked.values()),
        lit_vertices=vertices, lit_vertex_rim_blocked_pairs=vertex_blocked,
        lit_vertices_blocked_by_fixed_trim=vertex_fixed,
    )
    return scale, visibility


def needle_sweep(pack):
    needle = next(b for b in pack if b['part'] == 'cabinSpeed' and b['mode'] == 'unlit')
    outline = sh.MultiPoint((needle['P'][:, :2] * 1000).tolist()).convex_hull.buffer(.5)
    return sh.unary_union([sh.affinity.rotate(outline, a, origin=(0, 0))
                           for a in np.arange(-132, 132.5, .5)])


def lamp_bounds(cp, pack, swept):
    """Telltales in the wedge the needle never sweeps, clear of labels and faces."""
    out = {}
    for speed, entries in cp.TELLTALES.items():
        pivot = np.array(cp.SPEED_PIVOT if speed else cp.TACH_PIVOT)
        to_local = turn(x=cp.DIAL_TILT).T
        cabin = [b for b in pack if b['part'] in ('cabin', 'clusterScale')]
        cabin_local = np.concatenate([((b['P'] - pivot) @ to_local.T * 1000)[b['I']] for b in cabin])
        markings = [sh.Polygon(t[:, :2]) for t in cabin_local
                    if np.all(np.abs(t[:, 2] + 1) < .01) and np.hypot(*t[:, :2].mean(axis=0)) < 57]
        markings = sh.unary_union([m for m in markings if m.area > 0])
        names = [e[0] for e in entries] + (list(GEARS) if speed else [])
        for name in names:
            b = next(x for x in pack if x['part'] == name)
            local = (b['P'] - pivot) @ to_local.T * 1000
            shape = sh.MultiPoint(local[:, :2].tolist()).convex_hull
            # Gap behind each lit triangle to the next cabin face (dim copy, dial face).
            gaps = []
            for tri in local[b['I']]:
                c = tri.mean(axis=0)
                hit = pc.first_hit(c, np.array([0., 0., 1.]), cabin_local)
                gaps.append(hit)
            out[name] = dict(
                max_radius_mm=round(float(np.hypot(*local[:, :2].T).max()), 2),
                needle_sweep_overlap_mm2=round(shape.intersection(swept).area, 3),
                z_mm=round(float(local[:, 2].mean()), 2),
                min_gap_to_face_behind_mm=round(float(min(gaps)), 3),
                clearance_to_dial_markings_mm=round(shape.distance(markings), 2),
                triangles=int(len(b['I'])),
            )
    return out


def scale_readability(cp, pack, swept):
    """Measure actual unit glyphs and their separation from the needle sweep."""
    face = next(b for b in pack if b['part'] == 'clusterScale')
    out = {}
    for name, pivot, centre, size in (
        ('km/h', cp.SPEED_PIVOT, cp.SPEED_UNIT, 6.2),
        ('×1000 RPM', cp.TACH_PIVOT, cp.TACH_UNIT, 4.8),
    ):
        local = (face['P'] - pivot) @ turn(x=cp.DIAL_TILT) * 1000
        tris = local[face['I']]
        extent = [((len(name) - 1) * .81 + .59) * size / 2 + .4, size / 2 + .4]
        is_legend = (np.abs(tris[:, :, :2] - centre) <= extent).all(axis=(1, 2))
        marks = sh.unary_union([sh.Polygon(tri[:, :2]) for tri in tris[is_legend]])
        out[name] = dict(triangles=int(is_legend.sum()),
                         needle_clearance_mm=round(marks.distance(swept), 2),
                         needle_overlap_mm2=round(marks.intersection(swept).area, 3))
    return out


def batch_bytes(path):
    """Read PD01 metadata and buffers for a complete per-batch comparison."""
    with gzip.open(path) as reader:
        magic, size = struct.unpack('<4sI', reader.read(8))
        if magic != b'PD01':
            raise ValueError(f'Invalid mesh pack {path}')
        return {(b['part'], b['name']): (b, reader.read(
                    b['nv'] * (24 + 8 * b['hasUV'] + 4 * b['hasColor']) + 4 * b['ni']))
                for b in json.loads(reader.read(size))['batches']}


def compare(before, after, before_bytes, after_bytes):
    key = lambda b: (b['part'], b['name'])  # noqa: E731
    a = {key(b): b for b in before}
    b = {key(x): x for x in after}
    same = [k for k in a if k in b and before_bytes[k] == after_bytes[k]]
    changed = sorted(f'{p}/{n}' for p, n in set(a) & set(b) if (p, n) not in same)
    added = sorted(f'{p}/{n}' for p, n in set(b) - set(a))
    removed = sorted(f'{p}/{n}' for p, n in set(a) - set(b))
    # Every cabin vertex that is not in the old cabin must sit inside a dial bezel.
    import cockpit as cp
    region = []
    for k in [k for k in changed if k.startswith('cabin/')]:
        p, n = k.split('/')
        old = {tuple(np.round(v, 6)) for v in a[p, n]['P']}
        new = [v for v in b[p, n]['P'] if tuple(np.round(v, 6)) not in old]
        for v in new:
            local = [turn(x=cp.DIAL_TILT).T @ (v - np.array(pv)) * 1000 for pv in (cp.TACH_PIVOT, cp.SPEED_PIVOT)]
            region.append(min(np.hypot(*l[:2]) for l in local))
    tri = lambda bs: sum(len(x['I']) for x in bs)  # noqa: E731
    return dict(
        unchanged_batches=len(same), changed=changed, added=added, removed=removed,
        new_cabin_vertices=len(region),
        new_cabin_vertices_max_radius_from_a_dial_mm=round(float(max(region)), 2) if region else 0,
        triangles_before=tri(before), triangles_after=tri(after),
    )


@contextmanager
def paired_packs():
    """Bake the current and archived pre-cluster sources."""
    apply_cluster.check_archive()
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        scratch = folder / 'baseline'
        player = Path('unity/Tools/PlayerCar')
        tools = (scratch / player).parent
        tools.mkdir(parents=True)
        for source in (REPO / 'unity/Tools').iterdir():
            if source.name != player.name:
                (tools / source.name).symlink_to(source)
        shutil.copytree(REPO / player, scratch / player, ignore=shutil.ignore_patterns('__pycache__'))
        assets = scratch / 'unity/Assets/PragueDrive'
        assets.mkdir(parents=True)
        for source in (REPO / 'unity/Assets/PragueDrive').iterdir():
            if source.name == 'Cabin':
                shutil.copytree(source, assets / source.name)
            else:
                (assets / source.name).symlink_to(source)
        apply_cluster.copy_sources(scratch, apply_cluster.BASE,
                                   (apply_cluster.COCKPIT, apply_cluster.READINGS, apply_cluster.CABIN))
        packs = []
        for label, root in (('before', scratch), ('after', REPO)):
            target = folder / f'{label}.bytes'
            code = ('from pathlib import Path; import sys; import build; '
                    'build.pc.bake.write_pack(Path(sys.argv[1]), build.generate())')
            subprocess.run([sys.executable, '-B', '-c', code, str(target)],
                           cwd=root / player, check=True)
            packs.append(target)
        if packs[1].read_bytes() != (REPO / PACK).read_bytes():
            raise ValueError('Live Crossover.bytes differs from the current generator')
        yield scratch, *packs


def measure():
    with paired_packs() as (root, before_file, after_file):
        before_cp = load_module(root / apply_cluster.COCKPIT, 'cockpit_before')
        after_cp = load_module(REPO / apply_cluster.COCKPIT, 'cockpit_after')
        before_pack, after_pack = [pc.read_pack(path) for path in (before_file, after_file)]
        facts_before, facts_after = drive_facts(root), drive_facts(REPO)
        before_bytes, after_bytes = batch_bytes(before_file), batch_bytes(after_file)
        hashes = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in (before_file, after_file)}
    scale_b, vis_b = side(before_cp, before_pack, facts_before)
    scale_a, vis_a = side(after_cp, after_pack, facts_after)
    swept = needle_sweep(after_pack)
    return dict(
        drive_model=dict(forward_cap_kph=round(facts_before['top_kph'], 2),
                         reverse_limit_kph=round(facts_before['reverse_limit_kph'], 2),
                         idle_rpm=facts_before['idle_rpm'], rpm_cap=facts_before['rpm_cap']),
        before=dict(scale=scale_b, visibility=vis_b, telltales_mounted=facts_before['telltales_mounted']),
        after=dict(scale=scale_a, visibility=vis_a, telltales_mounted=facts_after['telltales_mounted'],
                   telltales=lamp_bounds(after_cp, after_pack, swept),
                   units=scale_readability(after_cp, after_pack, swept)),
        pack=compare(before_pack, after_pack, before_bytes, after_bytes),
        pack_sha256=hashes,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    results = json.dumps(measure(), indent=1, ensure_ascii=False) + '\n'
    target = HERE / 'results.json'
    if args.check:
        if target.read_text(encoding='utf8') != results:
            sys.exit('results.json is stale. Run cluster.py')
        print('results.json is current')
        return
    target.write_text(results, encoding='utf8')
    print(results)


if __name__ == '__main__':
    main()
