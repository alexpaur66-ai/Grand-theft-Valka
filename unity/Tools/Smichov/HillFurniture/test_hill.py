import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
sys.path.insert(0, str(SMICHOV))
sys.path.insert(0, str(HERE))

import hill  # noqa: E402
from fixtures import Labels, rectangle  # noqa: E402
from PIL import Image  # noqa: E402

RES = SMICHOV.parents[1] / 'Assets/PragueDrive/Resources/Smichov'
FONTS = ('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
         '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf')


def rows(name):
    return json.loads((SMICHOV / 'data' / name).read_text(encoding='utf-8'))


class Evidence(unittest.TestCase):
    def test_counts_and_ids(self):
        nodes = hill.read('evidence.json')['nodes']
        kinds = [n['kind'] for n in nodes]
        self.assertEqual({k: kinds.count(k) for k in set(kinds)},
                         {'street_lamp': 17, 'recycling': 3, 'waste_basket': 1, 'bus_stop': 2})
        self.assertEqual(len({n['osm_id'] for n in nodes}), len(nodes))
        for n in nodes:
            self.assertNotIn('user', n)
            self.assertNotIn('uid', n)

    def test_furniture_json_holds_the_nodes_once(self):
        furniture = rows('furniture.json')
        ids = [f['id'] for f in furniture]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, sorted(ids, key=int))
        by = {f['id']: f for f in furniture}
        for r in hill.osm_rows():
            self.assertEqual(by[r['id']], r)

    def test_derived_files_current(self):
        self.assertEqual(json.dumps(hill.plan(), ensure_ascii=False, indent=1) + '\n',
                         (HERE / 'placements.json').read_text(encoding='utf-8'))
        path, text = hill.merged_furniture()
        self.assertEqual(text, path.read_text(encoding='utf-8'))


class Plan(unittest.TestCase):
    def test_every_row_says_where_it_comes_from(self):
        plan = hill.read('placements.json')
        for kind in ('lamps', 'signs', 'bins'):
            for r in plan[kind]:
                self.assertIn(r['basis'], ('aerial', 'design'), r['id'])
        self.assertEqual(sorted(r['sign'] for r in plan['signs']),
                         ['bend_slippery', 'giveway', 'giveway', 'parking', 'truck_ban'])

    def test_lamp_spacing_on_pod_zaverkou(self):
        s = [r['station_m'] for r in hill.read('placements.json')['lamps']]
        gaps = [b - a for a, b in zip(s, s[1:])]
        self.assertEqual(len(s), 12)
        self.assertLessEqual(max(gaps), hill.LAMP_MAX_GAP + .5)
        self.assertGreaterEqual(min(gaps), 12)


class Baked(unittest.TestCase):
    def test_new_solids_clear_other_collision_layers(self):
        new = rows('fixture-collisions.json')[442:]
        self.assertEqual(len(new), 54)   # 52 hill rows + 2 parcel lockers (CornerShops)
        boxes = [rectangle(*r) for r in new]
        for name in ('garden-collisions.json', 'fleet-collisions.json', 'foliage-collisions.json',
                     'distance-collisions.json', 'terminal-collisions.json'):
            others = [rectangle(*r[:5]) for r in rows(name)]
            hits = [(i, j) for i, b in enumerate(boxes) for j, o in enumerate(others) if b.intersects(o)]
            self.assertEqual(hits, [], name)

    def test_atlas_has_the_hill_tiles(self):
        sheet = Image.open(RES / 'FixtureSigns.png').convert('RGB')
        for key, (x, y) in Labels.FIXED.items():
            r = (x + 40, y + 40)
            self.assertNotEqual(sheet.getpixel(r), (0x34, 0x3d, 0x40), key)

    def test_generator_check(self):
        font = next((f for f in FONTS if Path(f).is_file()), None)
        if font is None:
            self.skipTest('no bold sans font installed')
        out = subprocess.run([sys.executable, '-B', str(SMICHOV / 'fixtures.py'), '--check', '--font', font],
                             capture_output=True, text=True, timeout=300)
        self.assertEqual(out.returncode, 0, out.stderr[-800:])
        self.assertIn("'hill_lamp': 12", out.stdout)
        self.assertIn("'hill_lamp_osm': 17", out.stdout)


if __name__ == '__main__':
    unittest.main()
