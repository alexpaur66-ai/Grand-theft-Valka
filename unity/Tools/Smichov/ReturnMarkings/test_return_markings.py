import json
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import install  # noqa: E402
import pinned  # noqa: E402

HAVE_PIN = pinned.available()
LAYOUT = json.loads((HERE / 'layout.json').read_text(encoding='utf-8'))
RESULTS = json.loads((HERE / 'results.json').read_text(encoding='utf-8'))
EVIDENCE = json.loads((HERE / 'osm-evidence.json').read_text(encoding='utf-8'))


class Outputs(unittest.TestCase):
    @unittest.skipUnless(HAVE_PIN, 'pinned #324 commit not fetched')
    def test_layout_and_results_current(self):
        import checks
        import return_markings as rm
        text = json.dumps(rm.layout(), ensure_ascii=False, indent=1) + '\n'
        self.assertEqual(text, (HERE / 'layout.json').read_text(encoding='utf-8'))
        text = json.dumps(checks.results(), ensure_ascii=False, indent=1) + '\n'
        self.assertEqual(text, (HERE / 'results.json').read_text(encoding='utf-8'))

    def test_pin_matches_layout(self):
        self.assertEqual(LAYOUT['route_pin'], pinned.PINNED['commit'])
        self.assertEqual(EVIDENCE['route_pin'], pinned.PINNED['commit'])

    def test_default_layer_passes(self):
        s = RESULTS['summary']
        self.assertEqual(s['failures_default_layer'], [])
        self.assertEqual(s['zebras_ok'], 9)
        self.assertEqual(s['stop_lines'], 0)
        self.assertGreater(s['min_plate_post_clearance_m'], .5)

    def test_every_item_has_osm_evidence(self):
        legs = {}
        for w in EVIDENCE['ways']:
            if w['leg']:
                legs[w['id']] = w['tags']
        for r in LAYOUT['items']:
            ev = r['evidence']
            if r['kind'] == 'street_plate':
                self.assertTrue(all(legs[w]['name'] == r['label'] for w in ev['osm_ways']))
            elif r['kind'] in ('one_way_entry', 'no_entry'):
                self.assertTrue(r['regulatory'])
                self.assertTrue(all(legs[w]['oneway'] == 'yes' for w in ev['osm_ways']))
            elif r['kind'] == 'zebra':
                node = next(n for n in EVIDENCE['nodes'] if n['id'] == ev['osm_node'])
                self.assertTrue(node['on_leg'])
                self.assertIn('zebra', (node['tags'].get('crossing'), node['tags'].get('crossing:markings')))

    def test_no_item_on_busway(self):
        excluded = set(LAYOUT['navigation_excluded_ways'])
        for r in LAYOUT['items']:
            self.assertFalse(excluded & set(r['evidence'].get('osm_ways', [])))

    def test_evidence_has_no_contributor_fields(self):
        text = (HERE / 'osm-evidence.json').read_text(encoding='utf-8')
        for key in ('"user"', '"uid"', '"changeset"', '"timestamp"'):
            self.assertNotIn(key, text)


class Hooks(unittest.TestCase):
    def test_zebra_bars(self):
        import return_markings as rm

        class Paint:
            def __init__(self):
                self.rows = []

            def stripe(self, *args):
                self.rows.append(args)
        p = Paint()
        added = rm.add_return_zebras(p)
        self.assertEqual(added, len(p.rows))
        self.assertGreaterEqual(added, 9 * 5)
        labels = {row[4] for row in p.rows}
        self.assertEqual(len(labels), 9)

    def test_place_signs_with_stub_world(self):
        import return_markings as rm
        mod = types.ModuleType('stub_fixtures')
        mod.elevation = lambda x, z: 0.0
        mod.CURB = .12
        mod.RED = 'b52d29'
        from shapely.geometry import Point
        mod.Point = Point
        sys.modules['stub_fixtures'] = mod

        class Labels:
            def street(self, name):
                return 'street ' + name

            def tile(self, key, w, h, bg, paint):
                return key

        class Mesh:
            def __init__(self):
                self.labels, self.plates, self.origins = Labels(), [], []

            def origin(self, *a):
                self.origins.append(a)

            def plate(self, *a):
                self.plates.append(a)

        class Path:
            def project(self, p):
                return 0.0

        class World:
            __module__ = 'stub_fixtures'

            def __init__(self):
                self.mesh, self.path, self.placed, self.boxes = Mesh(), Path(), [], []

            def collision(self, w, d):
                self.boxes.append((w, d))
        w = World()
        self.assertEqual(rm.place_signs(w), 5)
        self.assertEqual(len(w.boxes), 5)
        self.assertTrue(all(p[0].startswith('street ') for p in w.mesh.plates))
        w = World()
        self.assertEqual(rm.place_signs(w, regulatory=True), 15)


class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name in ('fixtures.py', 'markings.py'):
            shutil.copy(HERE.parent / name, self.tmp / name)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_dry_run_writes_nothing(self):
        before = {p.name: p.read_bytes() for p in self.tmp.iterdir()}
        install.main(['--root', str(self.tmp)])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.tmp.iterdir()})

    def test_apply_once(self):
        install.main(['--root', str(self.tmp), '--apply'])
        fx = (self.tmp / 'fixtures.py').read_text(encoding='utf-8')
        mk = (self.tmp / 'markings.py').read_text(encoding='utf-8')
        self.assertEqual(fx.count('place_signs(world, regulatory=False)'), 1)
        self.assertLess(fx.index('place_signs(world'), fx.index('world.validate()'))
        self.assertEqual(mk.count('add_return_zebras(paint)'), 1)
        self.assertLess(mk.index('lane_stripes(paint,roads'), mk.index('add_return_zebras(paint)'))
        self.assertLess(mk.index('add_return_zebras(paint)'), mk.index('paint.trim_overlaps()'))
        compile(fx, 'fixtures.py', 'exec')
        compile(mk, 'markings.py', 'exec')
        with self.assertRaises(SystemExit):
            install.main(['--root', str(self.tmp), '--apply'])

    def test_crlf_refused(self):
        p = self.tmp / 'markings.py'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        with self.assertRaises(SystemExit):
            install.main(['--root', str(self.tmp), '--apply'])


if __name__ == '__main__':
    unittest.main()
