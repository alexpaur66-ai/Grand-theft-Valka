"""Pick the parcel locker for the print locker and measure its access.

Reads only committed data: the three parcel lockers placed by
Smichov/Terminal/radlicka.py (MACHINES, parcel_art.DIMENSIONS) and the
walking obstacle rows of Resources/Smichov/Ground.bytes (PG01). The walker
is the live WalkModel square: world-aligned, half-size 0.28 m
(Assets/PragueDrive/Walking/WalkContacts.cs).

    python3 -I -B unity/Tools/Photo/PrintLocker/locker_site.py           # print
    python3 -I -B unity/Tools/Photo/PrintLocker/locker_site.py --write   # refresh locker.json + LockerSite.g.cs
    python3 -I -B unity/Tools/Photo/PrintLocker/locker_site.py --check   # compare
"""
import ast
import gzip
import json
import math
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
UNITY = HERE.parents[2]
RADLICKA = UNITY / 'Tools/Smichov/Terminal/radlicka.py'
PARCEL_ART = UNITY / 'Tools/Smichov/Terminal/parcel_art.py'
GROUND = UNITY / 'Assets/PragueDrive/Resources/Smichov/Ground.bytes'
TERMINAL = GROUND.with_name('Terminal.bytes')
WALK = UNITY / 'Assets/PragueDrive/Walking/WalkContacts.cs'
SITE = WALK.parents[1] / 'Flats/PrintLockerSite.g.cs'

HALF = .28            # WalkContacts.cs Half
MARGIN = .05          # design: gap between the square at the use point and any obstacle
RADIUS = .60          # design: walker centre within this of the use point
FACING_DEG = 60.0     # design: look within this of the panel normal
STEP = .02            # sampling grid for the access area


def literal(path, name):
    """Read a module-level tuple literal without importing the module."""
    tree = ast.parse(path.read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', '') == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


def walker_half():
    text = WALK.read_text(encoding='utf-8')
    at = text.index('const float Half = ')
    return float(text[at + 19:text.index('f', at + 19)])


def obstacles():
    data = gzip.decompress(GROUND.read_bytes())
    magic, groups, count = struct.unpack_from('<4sII', data)
    assert magic == b'PG01'
    o = 12
    for _ in range(groups):
        _, n = struct.unpack_from('<BI', data, o)
        o += 5 + 36 * n
    assert len(data) == o + 20 * count, 'Incomplete PG01'
    return [struct.unpack_from('<5f', data, o + 20 * i) for i in range(count)]


def polar(yaw):
    a = math.radians(yaw)
    return math.sin(a), math.cos(a)


def corners(x, z, w, d, yaw):
    sn, cs = polar(yaw)    # same as fixtures.rectangle
    return [(x + i * cs + j * sn, z - i * sn + j * cs) for i, j in ((-w, -d), (w, -d), (w, d), (-w, d))]


def sat_gap(a, b):
    """Largest separating gap between two convex polygons (<0 = overlap)."""
    best = -math.inf
    for poly in (a, b):
        for k in range(len(poly)):
            (x0, z0), (x1, z1) = poly[k], poly[(k + 1) % len(poly)]
            nx, nz = z1 - z0, x0 - x1
            L = math.hypot(nx, nz)
            nx, nz = nx / L, nz / L
            pa = [px * nx + pz * nz for px, pz in a]
            pb = [px * nx + pz * nz for px, pz in b]
            best = max(best, min(pb) - max(pa), min(pa) - max(pb))
    return best


def square(x, z, h=HALF):
    return [(x - h, z - h), (x + h, z - h), (x + h, z + h), (x - h, z + h)]


def panel(variant, x, z, yaw, dims):
    """Centre of the control panel on the cabinet front (parcel_art.locker)."""
    w, d, _ = dims[variant]
    control = .232 if variant != 1 else .275
    side = -1 if variant == 1 else 1
    px = (w / 2 - .071 - control / 2) * side
    front = d / 2
    sn, cs = polar(yaw)
    # local x axis (cs, -sn), local z axis (sn, cs)
    return x + px * cs + front * sn, z - px * sn + front * cs, (sn, cs)


def gap_to(rows, x, z, near=4.):
    sq = square(x, z)
    g = math.inf
    for r in rows:
        if abs(r[0] - x) > near or abs(r[1] - z) > near:
            continue
        g = min(g, sat_gap(sq, corners(*r)))
    return g


def accepts(site, px, pz, yaw):
    ux, uz = site['use']
    fx, fz = site['panel']
    nx, nz = site['normal']
    if (px - ux) ** 2 + (pz - uz) ** 2 > RADIUS ** 2:
        return False
    if (px - fx) * nx + (pz - fz) * nz <= 0:
        return False
    sn, cs = polar(yaw)
    return -(sn * nx + cs * nz) >= math.cos(math.radians(FACING_DEG))


def overlay_fit(site, dimensions):
    """Read the selected cabinet roof and the front within the retrofit area."""
    with gzip.open(TERMINAL, 'rb') as stream:
        assert stream.read(4) == b'PD01'
        batches = json.loads(stream.read(int.from_bytes(stream.read(4), 'little')))['batches']
        for batch in batches:
            count = batch['nv']
            positions = stream.read(12 * count)
            if batch['name'] == 'Terminal edge Furniture Radlická solid':
                break
            stream.seek(12 * count + (8 * count if batch['hasUV'] else 0)
                        + (4 * count if batch['hasColor'] else 0) + 4 * batch['ni'], 1)
        else:
            raise ValueError('Cabinets missing from the baked Terminal pack')
    x, z = site['centre']
    half_x, half_z = site['half']
    sn, cs = polar(site['yaw'])
    local = []
    for px, py, pz in struct.iter_unpack('<3f', positions):
        dx, dz = px - x, pz - z
        u, v = cs * dx - sn * dz, sn * dx + cs * dz
        if abs(u) < half_x + .001 and abs(v) < half_z + .001:
            local.append((u, py, v))
    base_y = max(y for _, y, _ in local) - dimensions[2]
    if not math.isclose(min(y for _, y, _ in local), base_y - .080, abs_tol=.001):
        raise ValueError('The cabinet roof or base moved')
    return round(base_y, 6)


def survey():
    assert abs(walker_half() - HALF) < 1e-6, 'WalkContacts Half changed'
    machines = literal(RADLICKA, 'MACHINES')
    dims = literal(PARCEL_ART, 'DIMENSIONS')
    rows = obstacles()
    sites = []
    for v in range(3):
        x, z, yaw = machines[v]
        own = [r for r in rows if abs(r[0] - x) < 1e-3 and abs(r[1] - z) < 1e-3]
        assert len(own) == 1, f'locker {v} not in PG01'
        fx, fz, (nx, nz) = panel(v, x, z, yaw, dims)
        reach = HALF * (abs(nx) + abs(nz)) + MARGIN
        ux, uz = fx + nx * reach, fz + nz * reach
        site = {'variant': v, 'centre': [x, z], 'yaw': yaw, 'half': [dims[v][0] / 2, dims[v][1] / 2],
                'panel': [round(fx, 4), round(fz, 4)], 'normal': [round(nx, 6), round(nz, 6)],
                'use': [round(ux, 4), round(uz, 4)], 'panel_to_use_m': round(reach, 4),
                'use_clearance_m': round(gap_to(rows, ux, uz), 4)}
        # Clear walker positions (square does not overlap any obstacle) that are accepted.
        clear = accepted = raw = 0
        n = int(RADIUS / STEP)
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                px, pz = ux + i * STEP, uz + j * STEP
                if (px - ux) ** 2 + (pz - uz) ** 2 > RADIUS ** 2:
                    continue
                if accepts(site, px, pz, yaw + 180):
                    raw += 1
                if gap_to(rows, px, pz) < 0:
                    continue
                clear += 1
                if accepts(site, px, pz, yaw + 180):
                    accepted += 1
        site['clear_positions_in_radius'] = clear
        site['accepted_positions'] = accepted
        site['accepted_ignoring_obstacles'] = raw
        site['accepted_area_m2'] = round(accepted * STEP * STEP, 4)
        sites.append(site)
    for s in sites:
        # Which whole-degree look directions are accepted at the use point.
        ok = [y for y in range(-180, 180) if accepts(s, *s['use'], y)]
        s['facing_yaw_centre_deg'] = round(math.degrees(math.atan2(-s['normal'][0], -s['normal'][1])), 2)
        s['facing_whole_degrees_accepted'] = len(ok)
    best = max(sites, key=lambda s: (s['use_clearance_m'], s['accepted_area_m2']))
    best['base_y'] = overlay_fit(best, dims[best['variant']])
    return {
        'source': 'Smichov/Terminal/radlicka.py MACHINES + parcel_art.DIMENSIONS; '
                  'Resources/Smichov/Ground.bytes PG01 obstacle rows; Terminal.bytes cabinet roof; WalkContacts.cs Half',
        'walker_half_m': HALF, 'margin_m': MARGIN, 'radius_m': RADIUS, 'facing_deg': FACING_DEG,
        'grid_m': STEP, 'sites': sites, 'chosen_variant': best['variant'],
        'rule': 'largest square clearance at the use point, then largest accepted area',
    }


def csharp(report):
    s = report['sites'][report['chosen_variant']]
    f = lambda v: f'{v:.4f}f'
    return (
        '// Generated by unity/Tools/Photo/PrintLocker/locker_site.py. Do not edit.\n'
        'namespace PragueDrive\n{\n'
        '    internal static class PrintLockerSite\n    {\n'
        f'        internal const float PanelX = {f(s["panel"][0])}, PanelZ = {f(s["panel"][1])};\n'
        f'        internal const float BaseY = {s["base_y"]:.6f}f, Yaw = {f(s["yaw"])};\n'
        f'        internal const float NormalX = {s["normal"][0]:.6f}f, NormalZ = {s["normal"][1]:.6f}f;\n'
        f'        internal const float UseX = {f(s["use"][0])}, UseZ = {f(s["use"][1])};\n'
        f'        internal const float Radius = {f(report["radius_m"])};\n'
        f'        internal const float FacingCos = {math.cos(math.radians(report["facing_deg"])):.6f}f;\n'
        '    }\n}\n')


def main(argv):
    report = survey()
    text = json.dumps(report, indent=1, ensure_ascii=False) + '\n'
    code = csharp(report)
    out_json, out_cs = HERE / 'locker.json', SITE
    if '--write' in argv:
        out_json.write_text(text, encoding='utf-8', newline='\n')
        out_cs.write_text(code, encoding='utf-8', newline='\n')
    elif '--check' in argv:
        ok = out_json.read_text(encoding='utf-8') == text and out_cs.read_text(encoding='utf-8') == code
        print('locker.json and PrintLockerSite.g.cs', 'current' if ok else 'STALE')
        return 0 if ok else 1
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
