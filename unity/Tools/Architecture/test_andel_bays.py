"""Check the Anděl ground-floor bay plan against the footprint, ground and bay sheet.

Run from the repository root:
    python3 -I -m unittest discover -s unity/Tools/Architecture -p 'test_andel_bays.py'
"""
import gzip
import json
import math
import re
import struct
import unittest
from pathlib import Path

import numpy as np
from shapely.geometry import Point, Polygon

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1] / 'Assets/PragueDrive/Resources'
PLAN = json.loads((HERE / 'andel-bays.json').read_text(encoding='utf-8'))
RING = json.loads((HERE / 'andel.json').read_text(encoding='utf-8'))['levels'][0]['rings'][0]
SHEET = (HERE / 'References/andel-bays.md').read_text(encoding='utf-8')
FOOT = Polygon(RING)
KINDS = {'shop': .35, 'service': .25, 'door': .35, 'pier': 0, 'lobby': 0, 'metro': 0}
# Brands named by OSM tenants near the building. Signs show categories only.
BRANDS = ('PAUL', 'RELAY', 'FIELMANN', 'ROSSMANN', 'DELMART', 'TERRANOVA', 'RAIFFEISEN',
          'ALBERT', 'NATIONALE', 'COLOSEUM', 'BENU', 'AIR BANK', 'BURGER', 'POPEYES')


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


def ground():
    with gzip.open(RES / 'Smichov/Ground.bytes', 'rb') as stream:
        magic, count, _ = struct.unpack('<4sII', stream.read(12))
        assert magic == b'PG01'
        parts = []
        for _ in range(count):
            _, size = struct.unpack('<BI', stream.read(5))
            xyz = np.frombuffer(stream.read(36 * size), '<f4').reshape(size, 3, 3).astype(float)
            keep = ((xyz[:, :, 0].max(1) > -45) & (xyz[:, :, 0].min(1) < 60)
                    & (xyz[:, :, 2].max(1) > -195) & (xyz[:, :, 2].min(1) < 0))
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
                    self.assertIn(bay['shop'], range(12), key)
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
                room = 1.3 if width < 2.6 and bay.get('door') == 'none' else 2.6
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

    def test_signs_are_neutral(self):
        text = (HERE / 'glass.mjs').read_text(encoding='utf-8')
        block = text[text.index('export const shops'):text.index('const product')]
        names = re.findall(r"\['([^']+)'", block)
        self.assertEqual(len(names), 12)
        for name in names:
            for brand in BRANDS:
                self.assertNotIn(brand, name.upper())


if __name__ == '__main__':
    unittest.main()
