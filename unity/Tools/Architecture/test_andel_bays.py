"""Check the Anděl ground-floor bay plan against the footprint, ground and bay sheet.

Run from the repository root:
    python3 -I -m unittest discover -s unity/Tools/Architecture -p 'test_andel_bays.py'
"""
import csv
import gzip
import json
import math
import re
import struct
import unittest
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1] / 'Assets/PragueDrive/Resources'
PLAN = json.loads((HERE / 'andel-bays.json').read_text(encoding='utf-8'))
RING = json.loads((HERE / 'andel.json').read_text(encoding='utf-8'))['levels'][0]['rings'][0]
SHEET = (HERE / 'References/andel-bays.md').read_text(encoding='utf-8')
FOOT = Polygon(RING)
KINDS = {'shop': .35, 'service': .25, 'door': .35, 'pier': 0, 'lobby': 0, 'metro': 0}
# Brands named by OSM tenants near the building (re-read 2026-12-19). Signs
# carry fictional shop names and a category, never one of these.
BRANDS = ('PAUL', 'RELAY', 'FIELMANN', 'ROSSMANN', 'DELMART', 'TERRANOVA', 'RAIFFEISEN',
          'ALBERT', 'NATIONALE', 'COLOSEUM', 'BENU', 'AIR BANK', 'BURGER', 'POPEYES',
          'ŠNYCL', 'INFOCENTRUM')


def frame(i):
    a, b = RING[i], RING[(i + 1) % len(RING)]
    w = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / w, (b[1] - a[1]) / w)
    n = (t[1], -t[0])
    return a, w, t, n


def at(i, u, v):
    a, _, t, n = frame(i)
    return (a[0] + u * t[0] + v * n[0], a[1] + u * t[1] + v * n[1])


def depth(bay):
    return bay.get('depth', KINDS[bay['kind']])


def ground(kinds=None):
    with gzip.open(RES / 'Smichov/Ground.bytes', 'rb') as stream:
        magic, count, _ = struct.unpack('<4sII', stream.read(12))
        assert magic == b'PG01'
        parts = []
        for _ in range(count):
            kind, size = struct.unpack('<BI', stream.read(5))
            xyz = np.frombuffer(stream.read(36 * size), '<f4').reshape(size, 3, 3).astype(float)
            if kinds is not None and kind not in kinds:
                continue
            keep = ((xyz[:, :, 0].max(1) > -45) & (xyz[:, :, 0].min(1) < 60)
                    & (xyz[:, :, 2].max(1) > -195) & (xyz[:, :, 2].min(1) < 10))
            parts.append(xyz[keep])
    return np.concatenate(parts)


def sample(tris, x, z):
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    d = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
    l1 = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / d
    l2 = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / d
    l3 = 1 - l1 - l2
    hit = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
    if not hit.any():
        return None
    return float((l1[hit] * a[hit, 1] + l2[hit] * b[hit, 1] + l3[hit] * c[hit, 1]).max())


class BayPlan(unittest.TestCase):
    def test_paired_cameras_follow_the_correct_surface(self):
        source = (HERE / 'preview.mjs').read_text(encoding='utf-8')
        for suffix, kinds, eye in [('curb', (2,), 1.60), ('gt', (0, 1), 1.085)]:
            tris = ground(kinds)
            for name in ('corner', 'plzenska', 'nadrazni', 'e6'):
                key = name + '-' + suffix
                view = re.search(rf"'{key}':\[(\[[^\]]+\])", source)
                self.assertIsNotNone(view, key)
                x, y, z = json.loads(view[1])
                floor = sample(tris, x, -z)
                self.assertIsNotNone(floor, key)
                self.assertAlmostEqual(y - floor, eye, delta=.002, msg=key)

    def test_bays_cover_each_edge(self):
        for key, edge in PLAN['edges'].items():
            _, w, _, _ = frame(int(key))
            cursor = 0
            for bay in edge['bays']:
                self.assertIn(bay['kind'], KINDS, key)
                self.assertAlmostEqual(bay['from'], cursor, places=2, msg=key)
                self.assertGreater(bay['to'], bay['from'], key)
                self.assertIn(bay['status'], PLAN['status'], key)
                if bay['kind'] == 'shop':
                    self.assertIn(bay['shop'], range(15), key)  # 12 original fascias + 3 on the Nádražní south frontage
                    self.assertIn(bay.get('door', 'none'), ('a', 'b', 'mid', 'none'), key)
                cursor = bay['to']
            self.assertLess(abs(cursor - w), .02, f'edge {key} ends at {cursor}, width {w:.2f}')

    def test_evidence_is_recorded(self):
        for key, edge in PLAN['edges'].items():
            self.assertRegex(SHEET, rf'\| {key} \|', f'edge {key} missing from the bay sheet')
            for bay in edge['bays']:
                for ref in bay['evidence']:
                    if ref.startswith('osm-'):
                        self.assertRegex(ref, r'^osm-\d+$')
                        self.assertIn(ref[4:], SHEET, f'{ref} not cited in the sheet')
                    else:
                        self.assertIn(ref, PLAN['sources'])

    def test_recesses_and_rooms_stay_inside(self):
        # The storefront line and the back of each room lie inside the
        # footprint and outside the E6 arcade, which is open to the street.
        a, w, t, n = frame(17)
        arcade = Polygon([at(17, 0, 0), at(17, w, 0), at(17, w, -11.97), at(17, 0, -11.97)])
        for key, edge in PLAN['edges'].items():
            i = int(key)
            for bay in edge['bays']:
                if bay['kind'] != 'shop':
                    continue
                d = depth(bay)
                width = bay['to'] - bay['from']
                room = 1.3 if width < 3 and bay.get('door') == 'none' else 2.6
                for u in (bay['from'] + .05, bay['to'] - .05):
                    for v in (-d, -d - room):
                        p = Point(at(i, u, v))
                        self.assertTrue(FOOT.contains(p), f'edge {key} u {u:.2f} v {v:.2f}')
                        self.assertFalse(arcade.buffer(.02).contains(p), f'edge {key} enters E6')

    def test_columns_inside_footprint(self):
        spec = PLAN['columns']
        r = spec['radius']
        centres = [at(int(k), u, -spec['inset']) for k, us in spec['edges'].items() for u in us]
        for v in spec['vertices']:
            _, _, _, n0 = frame((v - 1) % len(RING))
            _, _, _, n1 = frame(v)
            denom = max(.54, 1 + n0[0] * n1[0] + n0[1] * n1[1])
            m = ((n0[0] + n1[0]) / denom, (n0[1] + n1[1]) / denom)
            centres.append((RING[v][0] - m[0] * spec['inset'], RING[v][1] - m[1] * spec['inset']))
        self.assertTrue(centres)
        for c in centres:
            circle = Point(c).buffer(r, quad_segs=8)
            self.assertTrue(FOOT.buffer(-.015).contains(circle), f'column at {c} reaches the pavement')

    def test_nadrazni_columns_clear_doors_and_piers(self):
        spec = PLAN['columns']
        r = spec['radius'] + .03  # wider foot
        for bay in PLAN['edges']['21']['bays']:
            a, b = bay['from'], bay['to']
            if bay['kind'] == 'shop':
                width = min(2.1, max(1.8, (b-a)*.32))
                a = {'a': a+.25, 'b': b-.25-width, 'mid': (a+b-width)/2}[bay['door']]
                b = a + width
            elif bay['kind'] not in ('door', 'pier'):
                continue
            for u in spec['edges']['21']:
                self.assertTrue(u+r < a or u-r > b, f'column at {u} overlaps {a}–{b}')

    def baked_batch(self, prefix):
        with gzip.open(RES / 'Architecture/Andel.bytes', 'rb') as stream:
            magic, length = struct.unpack('<4sI', stream.read(8))
            self.assertEqual(magic, b'PD01')
            for batch in json.loads(stream.read(length))['batches']:
                n = batch['nv']
                if batch['name'].startswith(prefix):
                    positions = np.frombuffer(stream.read(12*n), '<f4').reshape(n, 3)
                    stream.seek(12*n, 1)  # normals
                    uv = np.frombuffer(stream.read(8*n), '<f4').reshape(n, 2) if batch['hasUV'] else None
                    rgba = np.frombuffer(stream.read(4*n), 'u1').reshape(n, 4) if batch['hasColor'] else None
                    indices = np.frombuffer(stream.read(4*batch['ni']), '<u4').reshape(-1, 3)
                    return positions, uv, rgba, indices, batch
                stride = 24 + 8*batch['hasUV'] + 4*batch['hasColor']
                stream.seek(stride*n + 4*batch['ni'], 1)
            else:
                self.fail(f'Missing {prefix} mesh')

    def retail_quads(self):
        # The retail batch emits independent quads in face() order.
        positions, uv, _, _, _ = self.baked_batch('Retail displays')
        return positions.reshape(-1, 4, 3), uv.reshape(-1, 4, 2)

    def test_baked_shop_fitting_materials(self):
        for name, triangles, rgb, smoothness, metallic in (
                ('Shop aluminium', 3890, (226, 230, 228), .655, .82),
                ('Shop painted steel', 500, (43, 49, 52), .595, 0)):
            positions, uv, colors, indices, batch = self.baked_batch(name)
            self.assertEqual(len(indices), triangles, name)
            self.assertEqual(batch['part'], 'static', name)
            self.assertEqual(batch['mode'], 'solid', name)
            self.assertFalse(batch['doubleSided'], name)
            self.assertEqual(batch['texture'], '', name)
            self.assertIsNone(uv, name)
            self.assertEqual(batch['smoothness'], smoothness, name)
            self.assertEqual(batch['metallic'], metallic, name)
            self.assertTrue(np.all(colors[:, :3] == rgb), name)
            self.assertLess(float(positions[:, 1].max()), 4.37, name)

        bronze = self.baked_batch('Bronze and steel')[-1]
        glazing = self.baked_batch('Shop glass')[-1]
        signage = self.baked_batch('Enamel and shop signs')[-1]
        lights = self.baked_batch('Soffit lights')[-1]
        self.assertEqual((bronze['smoothness'], bronze['metallic']), (.56, .24))
        self.assertEqual((glazing['texture'], glazing['mode']), ('Architecture/AndelGlass', 'glass'))
        self.assertEqual((signage['texture'], signage['mode']), ('Architecture/AndelShops', 'solid'))
        self.assertEqual(lights['mode'], 'unlit')

    def test_clear_glass_covers_only_the_bakery(self):
        positions, _, rgba, indices, glass = self.baked_batch('Shop glass')
        self.assertFalse(glass['doubleSided'])
        self.assertEqual(len(indices), 68)
        panes = positions.reshape(-1, 4, 3)
        plan = panes[:, :, (0, 2)]
        bakery = np.zeros(len(panes), dtype=bool)
        for key, edge in PLAN['edges'].items():
            for bay in edge['bays']:
                if bay.get('shop') != 0:
                    continue
                origin, _, _, normal = frame(int(key))
                matches = np.all(np.abs((plan - origin) @ normal + depth(bay)) < .0001, axis=1)
                self.assertEqual(matches.sum(), 1, key)
                bakery |= matches
        self.assertEqual(bakery.sum(), 7)
        alpha = rgba[:, 3].reshape(-1, 4)
        self.assertTrue(np.all(alpha[bakery] == 55))
        self.assertFalse(np.any(alpha[~bakery] == 55))

    def test_baked_retail_art(self):
        faces, uv = self.retail_quads()
        # The bakery's back walls share a tile across the five narrow
        # facets. Its painted width must stay proportional to its length.
        widths = np.linalg.norm(faces[:, 1] - faces[:, 0], axis=1)
        du = uv[:, 1, 0] - uv[:, 0, 0]
        bakery = (uv[:, 0, 0] < .25) & (uv[:, 0, 1] > .78) & (du > .01) & (widths < 1)
        self.assertEqual(bakery.sum(), 5)
        np.testing.assert_allclose(du[bakery].sum(), 483/2560, atol=1e-6)  # the sheet is 2560 px wide
        np.testing.assert_allclose(du[bakery]/widths[bakery], du[bakery].sum()/widths[bakery].sum(), rtol=1e-4)
        # Posters must hang behind the glass on opposite sides of the
        # drugstore's door. Both posters use the right strip of tile 5.
        bay = next(b for b in PLAN['edges']['21']['bays'] if b.get('shop') == 5)
        a, _, t, n = frame(21)
        cards = faces[(uv[:, 0, 0] > .36) & (uv[:, 0, 0] < .40) &
                      (uv[:, 0, 1] > .57) & (uv[:, 0, 1] < .79) & (du > .01)]
        self.assertEqual(len(cards), 2)
        offsets = cards[:, :, (0, 2)] - a
        self.assertTrue(np.all(offsets @ n < -depth(bay)))
        u = offsets @ t
        mid = (bay['from'] + bay['to'])/2
        self.assertLess(u.max(axis=1).min(), mid-1.05)
        self.assertGreater(u.min(axis=1).max(), mid+1.05)

    def test_baked_corner_rooms(self):
        faces, _ = self.retail_quads()
        floors = [Polygon(q[:, (0, 2)]) for q in faces if q[:, 1].max() < 1]
        self.assertAlmostEqual(sum(f.area for f in floors), unary_union(floors).area, places=4)
        # Eye-height rays that used to pass through gaps behind both corners.
        walls = unary_union([LineString(q[:2, (0, 2)]) for q in faces
                             if q[:, 1].min() < 1.84 < q[:, 1].max()])
        for x, z, angle, reach in [(-10, -14, -40, 8), (4, -22, 147, 7), (-34, -16, -92, 9)]:
            theta = math.radians(angle)
            ray = LineString([(x, z), (x+reach*math.cos(theta), z+reach*math.sin(theta))])
            self.assertTrue(walls.intersects(ray), (x, z, angle))

    def test_baked_bakery_canopy_and_fascia(self):
        trim = PLAN['bakeryTrim']
        spec = trim['canopy']
        fascia = trim['fascia']
        bay = PLAN['edges'][str(spec['edge'])]['bays'][0]
        positions, _, colours, indices, _ = self.baked_batch('Spandrels and reveals')

        def colour(value):
            return np.all(colours[indices, :3] == tuple(bytes.fromhex(value)), axis=(1, 2))

        self.assertFalse(colour('e3d9c3').any(), 'old beige panels still present')
        fabric = positions[indices[colour('303b40') | colour('263034') | colour('b7bab1') | colour('858b83')]]
        self.assertEqual(len(fabric), 58)  # nine striped sections and two sides
        a, _, tangent, normal = frame(spec['edge'])
        offsets = fabric[:, :, (0, 2)] - a
        along = offsets @ tangent
        lip = offsets @ normal
        np.testing.assert_allclose([along.min(), along.max()], [spec['from'], spec['to']], atol=2e-5)
        np.testing.assert_allclose([lip.min(), lip.max()],
                                   [spec['attachment']-depth(bay), spec['projection']-depth(bay)], atol=2e-5)
        extent = Polygon([at(spec['edge'], u, v) for u, v in [(along.min(), lip.min()), (along.max(), lip.min()),
                                                             (along.max(), lip.max()), (along.min(), lip.max())]])
        self.assertTrue(FOOT.buffer(-1.09).contains(extent), 'fabric leaves the recessed area')
        posts = PLAN['columns']
        column = Point(at(spec['edge'], posts['edges'][str(spec['edge'])][0], -posts['inset']))
        self.assertGreater(extent.distance(column) - posts['radius'] - .03, .55)
        pavement = ground((2,))
        ground_y = [sample(pavement, x, z) for x, z in extent.exterior.coords[:-1]]
        self.assertTrue(all(y is not None for y in ground_y), 'material floats above non-pedestrian ground')
        self.assertGreater(fabric[:, :, 1].min() - max(ground_y), 2.30)

        faces = indices[colour('262b2e')].reshape(-1, 6)
        band = np.array([positions[np.unique(pair)] for pair in faces])
        self.assertEqual(len(band), fascia['lastEdge'] - fascia['firstEdge'] + 1)
        np.testing.assert_allclose(band[:-1, 1], band[1:, 0], atol=2e-5)
        np.testing.assert_allclose(band[:-1, 2], band[1:, 3], atol=2e-5)

        with (RES/'Smichov/Overhangs.csv').open(encoding='utf-8') as stream:
            roofs = [roof for roof in csv.DictReader(stream)
                     if -15 < float(roof['x']) < 4 and -26 < float(roof['z']) < -12]
        self.assertFalse(any(float(roof['ceiling']) == 2.69 for roof in roofs), 'old fabric ceilings still present')
        canopy, = [roof for roof in roofs if float(roof['ceiling']) < 3]
        centre = ((along.min()+along.max())*.5, (lip.min()+lip.max())*.5)
        np.testing.assert_allclose([float(canopy['x']), float(canopy['z'])], at(spec['edge'], *centre), atol=2e-5)
        np.testing.assert_allclose([float(canopy['halfLength']), float(canopy['halfWidth'])],
                                   [(along.max()-along.min())*.5, (lip.max()-lip.min())*.5], atol=2e-5)
        self.assertAlmostEqual(float(canopy['yaw']), math.degrees(math.atan2(*tangent)), places=5)
        self.assertLessEqual(float(canopy['ceiling']), fabric[:, :, 1].min())

    def test_base_meets_ground(self):
        # Mirror vertex() in andel.mjs: 17 cm lift plus the plaza apron.
        tris = ground()
        for key in PLAN['edges']:
            i = int(key)
            _, w, _, _ = frame(i)
            for u in np.linspace(.1, w - .1, 5):
                x, z = at(i, u, .35)
                g = sample(tris, x, z)
                self.assertIsNotNone(g, f'no ground at edge {key}')
                base = .17 + max(0, -z * .003 - .04)
                self.assertLess(abs(base - g), .05, f'edge {key} base {base:.3f} ground {g:.3f}')

    def all_batches(self):
        with gzip.open(RES / 'Architecture/Andel.bytes', 'rb') as stream:
            _, length = struct.unpack('<4sI', stream.read(8))
            for batch in json.loads(stream.read(length))['batches']:
                n = batch['nv']
                positions = np.frombuffer(stream.read(12*n), '<f4').reshape(n, 3)
                stream.seek(12*n, 1)
                uv = np.frombuffer(stream.read(8*n), '<f4').reshape(n, 2) if batch['hasUV'] else None
                rgba = np.frombuffer(stream.read(4*n), 'u1').reshape(n, 4) if batch['hasColor'] else None
                stream.seek(4*batch['ni'], 1)
                yield batch, positions, uv, rgba

    def test_upper_floors_clad_beside_the_corner(self):
        # Photo-mismatch rows 5-6: ribbed cladding and balcony trays on the
        # blocks behind the corner; corner glass (V below 0.5) stays put.
        trays, cladding, corner = [], 0, 0
        for batch, positions, uv, rgba in self.all_batches():
            if batch['name'].startswith('Spandrels and reveals'):
                trays.append(positions[np.all(rgba[:, :3] == (0x3f, 0x46, 0x49), axis=1)])
                cladding += int(np.all(rgba[:, :3] == (0xc0, 0xc5, 0xc4), axis=1).sum())
            if batch['name'].startswith('Curtain wall'):
                corner += int((uv.reshape(-1, 4, 2)[:, :, 1].max(1) < .5).sum())
        trays = np.concatenate(trays)
        self.assertGreater(cladding, 0)
        self.assertEqual(corner, 253)
        self.assertGreater(len(trays), 0)
        # Trays start above the first office storey and stay within 1.3 m of
        # the mapped footprints, on the Nádražní (east) faces only.
        self.assertGreater(float(trays[:, 1].min()), 7.5)
        blocks = unary_union([Polygon(r) for level in json.loads(
            (HERE / 'andel.json').read_text(encoding='utf-8'))['levels'] for r in level['rings']])
        near = blocks.buffer(1.3)
        for x, _, z in trays[::7]:
            self.assertTrue(near.contains(Point(x, z)), f'tray at {x:.2f}, {z:.2f}')
        self.assertGreater(float(trays[:, 0].min()), -4.5)  # west faces lie past x -15

    def test_signs_are_neutral(self):
        text = (HERE / 'glass.mjs').read_text(encoding='utf-8')
        block = text[text.index('export const shops'):text.index('const product')]
        rows = re.findall(r"\[('[^\]]+')\]", block)
        self.assertEqual(len(rows), 15)
        # The comment right above the list marks every name as made up.
        self.assertIn('FICTIONAL', text[:text.index('export const shops')][-400:])
        for row in rows:
            fields = re.findall(r"'([^']*)'", row)
            self.assertEqual(len(fields), 8, row)
            name, category = fields[0], fields[5]
            for brand in BRANDS:
                self.assertNotIn(brand, name.upper())
                self.assertNotIn(brand, category.upper())
            # The bay sheet lists every fictional name with its source.
            self.assertIn(f'| {name} | {category} |', SHEET)


if __name__ == '__main__':
    unittest.main()
