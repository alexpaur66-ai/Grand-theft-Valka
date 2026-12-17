"""Bake the corner block with the hi-fi window and check it (tasks 332–334).

    python3 unity/Tools/Architecture/RadlickaShop/check_shop.py           # report, prints OK
    python3 unity/Tools/Architecture/RadlickaShop/check_shop.py --json    # rewrite shop.json
    python3 unity/Tools/Architecture/RadlickaShop/check_shop.py --check   # fail if shop.json is stale

The production generator bakes the corner into fresh batches. A control
disables the display and draws the ordinary shop atlas tile. Every batch
goes through the normal export, which rejects inverted or non-planar faces.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent
sys.path.insert(0, str(ARCH / 'RadlickaCorner'))
sys.path.insert(0, str(ARCH))

import numpy as np  # noqa: E402

import check_corner as C  # noqa: E402  (puts Smichov on the path)
import buildings as B  # noqa: E402
from Domovy.domovy import read_pack  # noqa: E402
from HillGarage.ground import Ground  # noqa: E402
from RadlickaCorner import corner  # noqa: E402
from RadlickaShop import shop  # noqa: E402

OUT = HERE / 'shop.json'
SCENE = ('Showcase', 'ShopGlass')
EYE = 1.65           # standing player eye height
DRIVER = 1.10        # typical seat eye height above the road


triangles_of = C.triangles


class Bay:
    pass


def bake(hooked):
    """Bake the corner. Returns the house and the bay record when hooked."""
    bay = Bay()
    bay.found = 0
    original = corner.storefront

    def storefront(face, left, right, ground, bottom, head, display, entry, display_roofs):
        if shop.matches(face, left, right):
            if entry:
                raise ValueError('The display bay overlaps an entrance')
            bay.ground, bay.head = ground, head
        return original(face, left, right, ground, bottom, head, display, entry, display_roofs)

    make_display = shop.build

    def display(face, left, right, sill, transom, recess):
        count = make_display(face, left, right, sill, transom, recess) if hooked else 0
        if count:
            bay.found += 1
            bay.face, bay.left, bay.right = face, left, right
            bay.sill, bay.transom, bay.recess = sill, transom, recess
            bay.triangles = count
        return count

    with patch.object(corner, 'storefront', storefront), patch.object(shop, 'build', display):
        city, house, _, _, _ = C.drawn()
    if hooked and bay.found != 1:
        raise SystemExit(f'Expected one surveyed bay, found {bay.found}')
    bay.roofs = house.radlicka['display_roofs']
    return city, house, bay


def tris(house, materials=None, skip=()):
    out, tags = [], []
    for m, b in sorted(house.batches.items()):
        if (materials and m not in materials) or m in skip:
            continue
        t = C.triangles(b)
        out.append(t)
        tags += [m]*len(t)
    return np.concatenate(out), np.array(tags)


def local(face, pts):
    """World points to the wall frame (u, y, d)."""
    rel = pts - np.array([face.x, 0, face.z])
    u = rel[..., 0]*face.tx + rel[..., 2]*face.tz
    d = rel[..., 0]*face.tz - rel[..., 2]*face.tx
    return np.stack((u, pts[..., 1], d), -1)


def normals(t):
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def intruders(others, lo, hi, n=10):
    """Triangles with any sampled point strictly inside the box lo..hi (local frame)."""
    w = np.array([(i/n, j/n) for i in range(n+1) for j in range(n+1-i)])
    pts = (others[:, None, 0]*(1-w[:, 0:1]-w[:, 1:2])[None] + others[:, None, 1]*w[None, :, 0:1]
           + others[:, None, 2]*w[None, :, 1:2])
    inside = ((pts > lo) & (pts < hi)).all(-1).any(-1)
    return int(inside.sum())


def coplanar(a, b, same=True, tol=5e-4):
    """Pairs of overlapping triangles in one plane. same: facing the same way."""
    na, nb = normals(a), normals(b)
    count = 0
    for i in range(len(a)):
        dot = nb @ na[i]
        facing = dot > .9995 if same else dot < -.9995
        dist = np.abs((b[:, 0]-a[i, 0]) @ na[i])
        cand = np.nonzero(facing & (dist < tol))[0]
        for j in cand:
            if j == i and a is b:
                continue
            if _overlap(a[i], b[j], na[i]):
                count += 1
    return count//2 if a is b else count


def _overlap(p, q, n):
    """Do two coplanar triangles overlap with positive area? (sampled interior points)"""
    axis = np.argmax(np.abs(n))
    keep = [k for k in range(3) if k != axis]
    P, Q = p[:, keep], q[:, keep]

    def inside(t, pts):
        def side(a, b, c):
            return (b[0]-a[0])*(c[..., 1]-a[1]) - (b[1]-a[1])*(c[..., 0]-a[0])
        s = np.stack([side(t[0], t[1], pts), side(t[1], t[2], pts), side(t[2], t[0], pts)])
        eps = 1e-6
        return ((s > eps).all(0) | (s < -eps).all(0))
    w = np.array([(.6, .2, .2), (.2, .6, .2), (.2, .2, .6), (1/3, 1/3, 1/3)])
    return bool(inside(Q, w @ P).any() or inside(P, w @ Q).any())


def raycast(origin, dirs, t):
    """First hit per ray. Returns index (-1 for none) and whether it hit a back face."""
    v0, e1, e2 = t[:, 0], t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
    out, back = np.full(len(dirs), -1), np.zeros(len(dirs), bool)
    n = np.cross(e1, e2)
    for k, d in enumerate(dirs):
        p = np.cross(d, e2)
        det = (e1*p).sum(1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1/np.where(ok, det, 1), 0)
        s = origin - v0
        u = (s*p).sum(1)*inv
        q = np.cross(s, e1)
        v = (q*d).sum(1)*inv
        dist = (q*e2).sum(1)*inv
        hit = ok & (u >= 0) & (v >= 0) & (u+v <= 1) & (dist > 1e-4)
        if hit.any():
            i = np.nonzero(hit)[0][np.argmin(dist[hit])]
            out[k] = i
            back[k] = (n[i] @ d) > 0
    return out, back


def furniture():
    """Pavement collision rows near the bay: (layer, x, z, half_x, half_z, heading_deg)."""
    rows = []
    for name in C.COLLISIONS:
        for x, z, hx, hz, yaw in json.loads((C.DATA / f'{name}-collisions.json').read_text(encoding='utf-8')):
            rows.append((name, x, z, hx, hz, yaw))
    return rows


def inside_row(row, x, z):
    """Oriented box test, using the local frame of Smichov/fixtures.py Mesh.point()."""
    _, cx, cz, hx, hz, yaw = row
    a = math.radians(yaw)
    sn, cs = math.sin(a), math.cos(a)
    rx, rz = x - cx, z - cz
    return abs(cs*rx - sn*rz) <= hx and abs(sn*rx + cs*rz) <= hz


def blocked(origin, target, rows, step=.02):
    """Does a collision box (as a full-height column) cut the sight line?"""
    n = max(2, int(math.dist((origin[0], origin[2]), (target[0], target[2])) / step))
    for k in range(n + 1):
        t = k / n
        x, z = origin[0] + (target[0]-origin[0])*t, origin[2] + (target[2]-origin[2])*t
        if any(inside_row(r, x, z) for r in rows):
            return True
    return False


def _box_gap(row, face, bay):
    """Distance from a collision box to the bay's wall line (0 to 0.6 m outside the glass)."""
    best = 1e9
    _, cx, cz, hx, hz, yaw = row
    a = math.radians(yaw)
    sn, cs = math.sin(a), math.cos(a)
    corners = [(cx + cs*x + sn*z, cz - sn*x + cs*z) for x, z in ((-hx, -hz), (-hx, hz), (hx, hz), (hx, -hz))]
    for u in np.linspace(bay.left, bay.right, 46):
        p = np.array(face.xz(u, 0))
        for k in range(4):
            a0, b0 = np.array(corners[k]), np.array(corners[(k+1) % 4])
            t = np.clip((p-a0) @ (b0-a0) / ((b0-a0) @ (b0-a0)), 0, 1)
            best = min(best, float(np.linalg.norm(a0 + t*(b0-a0) - p)))
    return round(best, 3)


def views(bay, house, ground):
    """Sight lines from the actual pavement and road through the clear pane."""
    face = bay.face
    every, every_tags = tris(house)
    lo = np.array([bay.left - 12, -50, -14.0])
    hi = np.array([bay.right + 12, 80, 14.0])
    loc = local(face, every)
    near = ((loc.min(1) < hi) & (loc.max(1) > lo)).all(1)
    t, tags = every[near], every_tags[near]
    is_scene = np.zeros(len(t), bool)
    # Scene triangles are the Showcase/ShopGlass ones; this building has no others.
    is_scene[np.isin(tags, SCENE)] = True
    glass_tags = tags == 'ShopGlass'
    rows = [r for r in furniture() if math.dist((r[1], r[2]), face.xz((bay.left+bay.right)/2)) < 20]
    mid = (bay.left + bay.right)/2
    out = {}
    for name, du, dd, eye_height, expected in (
        ('front 1.5 m', 0, 1.5, EYE, 'sidewalk'),
        ('front 3 m', 0, 3.0, EYE, 'sidewalk'),
        ('north 4 m', -4, 2.0, EYE, 'sidewalk'),
        ('south 4 m', 4, 2.0, EYE, 'sidewalk'),
        ('north 8 m', -8, 2.5, EYE, 'sidewalk'),
        ('south 8 m', 8, 2.5, EYE, 'sidewalk'),
        ('driver north', -7, 7, DRIVER, 'asphalt'),
        ('driver south', 7, 7, DRIVER, 'asphalt'),
    ):
        x, z = face.xz(mid + du, dd)
        y, surface = ground.sample(x, z)
        if surface != expected:
            raise ValueError(f'{name} eye sampled {surface}, expected {expected}')
        eye = np.array([x, y + eye_height, z])
        us = np.linspace(bay.left + shop.JAMB + .05, bay.right - shop.JAMB - .05, 15)
        ys = np.linspace(bay.sill + .05, bay.transom - .05, 9)
        targets = np.array([face.at(u, y, bay.recess) for y in ys for u in us])
        dirs = targets - eye
        dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
        # Skip the glass itself: start the ray 1 mm behind the glass line.
        starts = targets + dirs*.001
        counts = Counter()
        for s, dvec, tgt in zip(starts, dirs, targets):
            idx, back = raycast(s, dvec[None], t[~glass_tags])
            i = idx[0]
            if blocked(eye, tgt, rows):
                counts['street furniture in the line'] += 1
            if i < 0:
                counts['miss'] += 1
            elif back[0]:
                counts['back face'] += 1
            elif is_scene[~glass_tags][i]:
                tri = t[~glass_tags][i]
                d = local(face, tri[None])[0][:, 2]
                counts['lining' if (np.abs(d - (bay.recess - shop.DEEP)) < 1e-3).all() and
                       np.abs(normals(tri[None])[0] @ np.array([face.tz, 0, -face.tx])) > .999
                       else 'display'] += 1
            else:
                counts['other building faces'] += 1
            # And the frame in front of the glass, from the eye to the glass point.
            j, _ = raycast(eye, dvec[None], t[~is_scene])
            if j[0] >= 0:
                hit = t[~is_scene][j[0]]
                hu = local(face, hit[None])[0]
                if (hu[:, 2] > bay.recess - 1e-3).all():
                    counts['frame or rail in front'] += 1
        n = len(targets)
        out[name] = {k: round(v/n, 3) for k, v in sorted(counts.items())}
        out[name]['eye'] = [round(float(v), 2) for v in eye]
        out[name]['surface'] = surface
    return out


def pavement_route(bay, ground):
    """Test an actual footway corridor past the adjoining pair of doors."""
    face = bay.face
    stations = np.linspace(16.9, bay.right + .8, 61)
    offsets = (1.2-.29, 1.2, 1.2+.29)
    for u in stations:
        for d in offsets:
            x, z = face.xz(u, d)
            if ground.sample(x, z)[1] != 'sidewalk':
                raise ValueError(f'Pavement missing at {x:.2f}, {z:.2f}')
            for cx, cz, w, l, yaw in ground.near_obstacles(x, z, .61):
                if inside_row(('ground', cx, cz, w, l, yaw), x, z):
                    raise ValueError(f'Blocked pavement at {x:.2f}, {z:.2f}')
    return {'length_m': round(float(stations[-1]-stations[0]), 3),
            'clear_width_m': round(offsets[-1]-offsets[0], 3), 'samples': len(stations)*len(offsets)}


def zone_materials():
    """Materials already in the Houses pack zone that holds the corner (same key as City.bake)."""
    city = B.City()
    key = None
    mats = Counter()
    for record, shape in city.parcels:
        if record['id'] == corner.KEY:
            x, z = shape.centroid.coords[0]
            key = math.floor((x+120)/220), math.floor((z+120)/160)
    for i, (record, shape) in enumerate(city.parcels):
        x, z = shape.centroid.coords[0]
        if record['id'] in B.ANDEL or (math.floor((x+120)/220), math.floor((z+120)/160)) != key:
            continue
        house = B.Building(record, shape, city.parts[i], city, __import__('collections').defaultdict(B.Batch))
        with patch.object(shop, 'build', return_value=0):
            house.bake()
        mats.update({m: len(b.indices) for m, b in house.batches.items() if b.indices})
    return list(key), sorted(mats)


def luminance(rgb):
    lin = [((c/255 + .055)/1.055)**2.4 if c/255 > .04045 else c/255/12.92 for c in rgb]
    return .2126*lin[0] + .7152*lin[1] + .0722*lin[2]


def sign_contrast(bay):
    """Weber contrast measured from the baked plaque and lettering colours."""
    stub = object.__new__(shop.Scene)
    stub.w = (bay.right - bay.left)/2 - shop.JAMB
    stub.h = bay.transom - bay.sill
    stub.back = bay.recess - shop.DEEP
    stub.spots = (-stub.w*.5, stub.w*.5)
    y, d = shop.SIGN_Y + .12, bay.recess - .002 - shop.SIGN_INSET
    letter = luminance(shop._rgb(shop.WARM))
    band = luminance(shop._tint(shop.FELT, stub.light(0, y, d)))
    return {'letters_vs_band': round((letter - band)/band, 3)}


def report():
    _, plain, _ = bake(False)
    _, house, bay = bake(True)
    face = bay.face
    before = {m: len(b.indices) for m, b in plain.batches.items()}
    after = {m: len(b.indices) for m, b in house.batches.items()}
    scene, scene_tags = tris(house, SCENE)
    others, _ = tris(house, skip=SCENE)
    loc = local(face, scene)
    glass = scene[scene_tags == 'ShopGlass']
    props = scene[scene_tags == 'Showcase']
    back = bay.recess - shop.DEEP
    lo = np.array([bay.left + shop.JAMB + 1e-3, bay.sill + 1e-3, back + 1e-3])
    hi = np.array([bay.right - shop.JAMB - 1e-3, bay.transom - 1e-3, bay.recess - 3e-3])
    oth = local(face, others)
    near = ((oth.max(1) > lo - .5) & (oth.min(1) < hi + .5)).all(1)
    # The adjacent entrance bay and its pulls (corner.storefront, entry=1).
    door_mid = (17.654 + 22.163)/2
    nearest_pull = min(abs(u - (door_mid + s*.108)) for u in loc[..., 0].ravel() for s in (-1, 1))
    rows = furniture()
    nearest_row = min((_box_gap(r, face, bay), r[0]) for r in rows if math.dist((r[1], r[2]), face.xz(bay.left)) < 25)
    ground = Ground(B.RES / 'Ground.bytes')
    eyes = views(bay, house, ground)
    vertices = sum(len(set(map(tuple, house.batches[m].points))) for m in SCENE)
    letter = .24
    angle = {f'{d} m': round(math.degrees(2*math.atan(letter/2/(d))), 2) for d in (3, 6, 10)}
    data = {
        'bay': {
            'street': 'radlicka', 'osm_way': 30635554, 'game_id': corner.KEY,
            'u_m': [round(bay.left, 3), round(bay.right, 3)],
            'ends_xz': [[round(v, 3) for v in face.xz(bay.left)], [round(v, 3) for v in face.xz(bay.right)]],
            'pavement_y': round(bay.ground, 3), 'sill_y': round(bay.sill, 3),
            'transom_y': round(bay.transom, 3), 'fascia_bottom_y': round(bay.head, 3),
            'glass_d': bay.recess,
            'clear_glass_m': [round(bay.right - bay.left, 3), round(bay.transom - bay.sill, 3)],
            'display_inside_m': [round(2*(bay.right - bay.left)/2 - 2*shop.JAMB, 3),
                                 round(bay.transom - bay.sill, 3), shop.DEEP],
        },
        'triangles': {
            'scene': int(len(scene)), 'Showcase': int(len(props)), 'ShopGlass': int(len(glass)),
            'shop tile removed': int(before['FacadeBays'] - after['FacadeBays']),
            'building before': int(sum(before.values())), 'building after': int(sum(after.values())),
            'scene vertices': int(vertices),
            'pack bytes added (approx.)': int(vertices*36 + len(scene)*12),
            'new materials on this building': sorted(m for m in SCENE if m not in before),
        },
        'bounds_local': {
            'u': [round(float(loc[..., 0].min()), 3), round(float(loc[..., 0].max()), 3)],
            'y': [round(float(loc[..., 1].min()), 3), round(float(loc[..., 1].max()), 3)],
            'd': [round(float(loc[..., 2].min()), 3), round(float(loc[..., 2].max()), 3)],
        },
        'checks': {
            'existing faces inside the display': intruders(oth[near], lo, hi),
            'same-facing coincident pairs, scene': coplanar(props, props),
            'same-facing coincident pairs, scene vs building': coplanar(scene, others[near]),
            'opposite-facing coincident pairs, scene (hidden)': coplanar(props, props, same=False),
            'protrusion beyond the glass line m': round(max(0.0, float(loc[..., 2].max() - bay.recess)), 3),
            'nearest pull of the next entrance m': round(float(nearest_pull), 3),
            'nearest collision box to the bay wall line m': [nearest_row[0], nearest_row[1]],
        },
        'sign': {'text': shop.LETTERS, 'letter_m': letter,
                 'angle_deg_from_eye': angle, 'weber_contrast': sign_contrast(bay)},
        'pack_zone': dict(zip(('key', 'materials_before'), zone_materials())),
        'pavement_route': pavement_route(bay, ground),
        'rain_roof': [round(v, 6) for v in bay.roofs[0]],
        'views': eyes,
    }
    return data


def problems(data):
    c, b, bay = data['checks'], data['bounds_local'], data['bay']
    out = []
    if c['existing faces inside the display']:
        out.append('existing geometry inside the display volume')
    if c['same-facing coincident pairs, scene'] or c['same-facing coincident pairs, scene vs building']:
        out.append('coincident faces')
    if c['protrusion beyond the glass line m'] > 0:
        out.append('scene in front of the glass')
    if b['u'][0] < bay['u_m'][0] - 1e-3 or b['u'][1] > bay['u_m'][1] + 1e-3:
        out.append('scene outside the bay')
    if b['y'][0] < bay['sill_y'] - 1e-3 or b['y'][1] > bay['transom_y'] + 1e-3:
        out.append('scene outside sill..transom')
    for name, v in data['views'].items():
        if v.get('miss') or v.get('back face'):
            out.append(f'hole or back face seen from {name}')
        if v.get('other building faces'):
            out.append(f'other building faces behind the glass from {name}')
    if data['triangles']['shop tile removed'] != 2:
        out.append('expected exactly the two shop-tile triangles to go')
    return out


def verify_pack(filename, data):
    _, house, _ = bake(True)
    zone = data['pack_zone']['key']
    wanted = {f'Smíchov {zone[0]} {zone[1]} {name}': name for name in SCENE}
    entries = [row for row in read_pack(filename) if row['name'] in wanted]
    if len(entries) != len(wanted) or len({row['name'] for row in entries}) != len(wanted):
        raise ValueError('Missing or duplicate packed display batches')
    for row in entries:
        expected = house.batches[wanted[row['name']]].export(zone, wanted[row['name']])
        for key in ('part', 'texture', 'mode', 'smoothness', 'metallic',
                    'positions', 'normals', 'colors', 'uvs'):
            np.testing.assert_array_equal(row[key], expected[key])
        np.testing.assert_array_equal(row['indices'].ravel(), expected['indices'])
    print('Installed mesh, material modes and pane alpha match the generator')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--pack', type=Path, help='Verify the generated display batches in an installed Houses pack')
    args = ap.parse_args()
    data = report()
    text = json.dumps(data, indent=1, ensure_ascii=False) + '\n'
    if args.json:
        OUT.write_text(text, encoding='utf-8')
    elif args.check:
        if OUT.read_text(encoding='utf-8') != text:
            raise SystemExit('shop.json is stale: rerun with --json')
    else:
        print(text)
    bad = problems(data)
    if bad:
        raise SystemExit('; '.join(bad))
    if args.pack:
        verify_pack(args.pack, data)
    print('OK')


if __name__ == '__main__':
    main()
