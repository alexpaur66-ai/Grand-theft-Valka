"""Check the Nádražní south-frontage bay plan (ring edge 12) against the footprint, the OSM snapshot and the ground.

Run from the repository root:
    python3 -I -m unittest discover -s unity/Tools/Architecture/NadrazniRow -p 'test_nadrazni_row.py'
"""
import math
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCH = HERE.parent
sys.path.insert(0, str(ARCH))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from shapely.geometry import Point, Polygon  # noqa: E402

import build_row as B  # noqa: E402
import test_andel_bays as A  # noqa: E402  (frame helpers, ground sampler and the main bay plan)

ROW, SNAP, EDGE = B.ROW, B.SNAP, B.EDGE
FOOT = Polygon(B.RING)
GLASS = (ARCH / 'glass.mjs').read_text(encoding='utf-8')
# Chains named in the OSM tenants on and near the Anděl crossing. None may appear on a sign.
CHAINS = ('MCDONALD', 'KFC', 'UGO', 'BAGETERIE', 'SUBWAY', 'STARBUCKS', 'COSTA', 'PAUL', 'ALBERT', 'ROSSMANN',
          'TERRANOVA', 'DELMART', 'RAIFFEISEN', 'ŠNYCL', 'SNYCL', 'BURGER', 'POPEYES', 'BENU', 'AIR BANK')


def existing_names():
    block = GLASS[GLASS.index('export const shops'):]
    block = block[:block.index('\n]')]
    rows = re.findall(r"\[('[^\]]+')\]", block)
    return [re.findall(r"'([^']*)'", r) for r in rows]


class NadrazniRow(unittest.TestCase):
    def test_bays_cover_the_edge(self):
        _, width, _, _ = B.frame()
        cursor = 0
        for bay in ROW['bays']:
            self.assertIn(bay['kind'], B.KINDS)
            self.assertAlmostEqual(bay['from'], cursor, places=2)
            self.assertGreater(bay['to'], bay['from'])
            self.assertIn(bay['status'], ROW['status'])
            if bay['kind'] == 'shop':
                self.assertTrue(('fascia' in bay) ^ ('shop' in bay), 'a shop bay names a new fascia or an existing shop')
                self.assertIn(bay.get('door', 'none'), ('a', 'b', 'mid', 'none'))
            cursor = bay['to']
        self.assertLess(abs(cursor - width), .02, f'bays end at {cursor}, edge is {width:.3f}')

    def test_andel_bays_json_carries_this_plan(self):
        # The plan was merged into ../andel-bays.json at bake time; the two must not drift apart.
        self.assertEqual(A.PLAN['edges'][str(EDGE)], B.fragment(first=12)['edges'][str(EDGE)])

    def test_evidence_resolves(self):
        nodes = B.nodes()
        table = (HERE / 'bay-table.md').read_text(encoding='utf-8')
        for bay in ROW['bays']:
            self.assertTrue(bay['evidence'], bay)
            for ref in bay['evidence']:
                if ref in ROW['sources']:
                    continue
                self.assertRegex(ref, r'^osm-\d+$')
                self.assertIn(ref, nodes)
                self.assertIn(ref[4:], table)

    def test_every_tenant_sits_in_its_own_bay(self):
        nodes = B.nodes()
        for bay in ROW['bays']:
            anchor = bay.get('anchor')
            if not anchor:
                continue
            u, v = B.locate(nodes[anchor])
            self.assertTrue(bay['from'] < u < bay['to'], f'{anchor} at U {u:.1f} outside {bay["from"]}–{bay["to"]}')
            self.assertLess(v, 0, f'{anchor} is not behind the wall line')
            self.assertTrue(FOOT.contains(Point(B.projection.xz(nodes[anchor]['lon'], nodes[anchor]['lat']))))
            # Keep clear of the bay ends so the node is not read as belonging to the pier next door.
            self.assertGreater(min(u - bay['from'], bay['to'] - u), 2.0, anchor)

    def test_category_lines_follow_osm(self):
        nodes = B.nodes()
        wanted = {'rizkarna': ('amenity', 'restaurant'), 'krupka': ('amenity', 'fast_food'), 'grilovna': ('amenity', 'fast_food')}
        for f in ROW['fascias']:
            tags = nodes[f['categoryFrom']]['tags']
            key, value = wanted[f['id']]
            self.assertEqual(tags[key], value)
            for pair in re.findall(r'(\w+)=([\w;]+)', f['basis']):
                self.assertEqual(tags.get(pair[0]), pair[1], f['basis'])
        bank = next(b for b in ROW['bays'] if b.get('shop') == 9)
        self.assertEqual(nodes[bank['anchor']]['tags']['amenity'], 'bank')

    def test_signs_are_neutral_and_new(self):
        brands = {t for n in SNAP['nodes'] for k in ('name', 'brand') if (t := n['tags'].get(k))}
        known = [r[0].upper() for r in existing_names()[:12]]
        for f in ROW['fascias']:
            shown = (f['name'] + ' ' + f['category']).upper()
            for word in set(CHAINS) | {b.upper() for b in brands}:
                self.assertNotIn(word, shown, f'{f["name"]} shows {word}')
            self.assertNotIn(f['name'].upper(), known)
            self.assertLessEqual(len(f['category']), 25)
            for key in ('panel', 'accent', 'wall', 'lettering'):
                self.assertRegex(f[key], r'^#[0-9a-f]{6}$')
            self.assertIn(f['mark'], ('dot', 'square', 'ring', 'slash'))
            self.assertIn(f['display'], ('bread', 'press', 'optics', 'fruit', 'fashion', 'bottles', 'dining', 'phones', 'shoes', 'counter', 'homeware'))
        self.assertEqual(len({f['name'] for f in ROW['fascias']}), len(ROW['fascias']))

    def test_rooms_stay_inside_and_away_from_e6(self):
        a, w, t, n = B.frame(17)
        arcade = Polygon([A.at(17, 0, 0), A.at(17, w, 0), A.at(17, w, -11.97), A.at(17, 0, -11.97)])
        for bay in ROW['bays']:
            if bay['kind'] != 'shop':
                continue
            d = bay.get('depth', B.KINDS['shop'])
            width = bay['to'] - bay['from']
            for u in (bay['from'] + .05, bay['to'] - .05):
                for v in (-d, -d - 2.6):
                    p = Point(A.at(EDGE, u, v))
                    self.assertTrue(FOOT.contains(p), f'u {u:.2f} v {v:.2f}')
                    self.assertFalse(arcade.buffer(.02).contains(p))
            door = min(2.1, max(1.8, width * .32))
            start = {'a': bay['from'] + .25, 'b': bay['to'] - .25 - door, 'mid': (bay['from'] + bay['to'] - door) / 2}[bay.get('door', 'none')]
            self.assertGreaterEqual(start, bay['from'] + .2)
            self.assertLessEqual(start + door, bay['to'] - .2)

    def test_base_meets_ground(self):
        tris = A.ground()
        for u in np.linspace(.1, B.frame()[1] - .1, 12):
            x, z = A.at(EDGE, u, .35)
            g = A.sample(tris, x, z)
            self.assertIsNotNone(g, f'no ground at U {u:.1f}')
            base = .17 + max(0, -z * .003 - .04)  # vertex() in andel.mjs: 17 cm lift plus the plaza apron
            self.assertLess(abs(base - g), .05, f'U {u:.1f}: base {base:.3f} ground {g:.3f}')

    def test_baked_plan_is_valid(self):
        shops = len(existing_names())
        self.assertEqual(shops, 12 + len(ROW['fascias']))
        bays = A.PLAN['edges'][str(EDGE)]['bays']
        for bay in bays:
            if bay['kind'] == 'shop':
                self.assertIn(bay['shop'], range(shops))
            self.assertNotIn('fascia', bay)
        self.assertEqual([b['shop'] for b in bays if b['kind'] == 'shop'], [12, 13, 9, 14])
        self.assertIsNone(next(b for b in bays if b['kind'] == 'lobby')['plaque'])
        # The three fascias sit in glass.mjs in the order of the fascia list, with the same text.
        for f, row in zip(ROW['fascias'], existing_names()[12:]):
            self.assertEqual([f['name'], f['panel'], f['accent'], f['display'], f['wall'], f['category'], f['lettering'], f['mark']], row)
        # The bay sheet lists each name next to its category.
        sheet = (ARCH / 'References/andel-bays.md').read_text(encoding='utf-8')
        for f in ROW['fascias']:
            self.assertIn(f"| {f['name']} | {f['category']} |", sheet)

    def test_table_is_current(self):
        self.assertEqual((HERE / 'bay-table.md').read_text(encoding='utf-8'), B.table(12),
                         'run build_row.py --write-table')


if __name__ == '__main__':
    unittest.main()
