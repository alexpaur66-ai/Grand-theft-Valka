"""Offline checks for ReturnLighting. Needs the pinned commits in the local git store."""
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import install  # noqa: E402
import pinned  # noqa: E402

HAVE_SCIPY = importlib.util.find_spec('scipy') is not None
DATA = json.loads((HERE / 'placements.json').read_text(encoding='utf-8'))
RESULTS = json.loads((HERE / 'results.json').read_text(encoding='utf-8'))


def pins_available():
    try:
        for k in pinned.PINS:
            pinned.full_sha(k)
        return True
    except subprocess.CalledProcessError:
        return False


class Placements(unittest.TestCase):
    def test_pins_recorded(self):
        self.assertEqual(DATA['pins'], RESULTS['pins'])
        self.assertEqual(len(DATA['pins']['route']), 40)

    def test_counts(self):
        self.assertEqual(RESULTS['placed'], len(DATA['placed']))
        self.assertEqual(RESULTS['contact_boxes'], len(DATA['placed']))
        self.assertEqual(RESULTS['new_lights'], len(DATA['placed']) + len(DATA['doors']))
        self.assertLessEqual(RESULTS['lamps_within_52m_after']['max'], RESULTS['slots'])

    def test_every_lamp_is_marked_as_estimate(self):
        for p in DATA['placed']:
            self.assertTrue(p['evidence'].startswith('estimate'))
        for d in DATA['doors']:
            self.assertTrue(d['evidence'].startswith('design'))

    @unittest.skipUnless(pins_available(), 'pinned commits not fetched')
    def test_clearances_against_pinned_layers(self):
        import shapely as sh
        from shapely.geometry import Point
        import return_lighting as rl
        c, kinds, marks, corner, checks, houses, osm = rl.load()
        road, foot = kinds['road'], kinds['footway']
        walk = sh.union_all([foot, sh.Polygon(checks['forecourt']).buffer(0)])
        zebras = [(m['x'], m['z']) for m in marks['items'] if m['kind'] == 'zebra']
        for p in DATA['placed']:
            box = sh.box(p['x'] - rl.POST, p['z'] - rl.POST, p['x'] + rl.POST, p['z'] + rl.POST)
            self.assertTrue(walk.contains(box), p)
            self.assertGreaterEqual(road.distance(box), .05)
            for j in c['junctions']:
                self.assertGreaterEqual(math.dist((p['x'], p['z']), j['xz']), rl.JUNCTION_CLEAR)
            for z in zebras:
                self.assertGreaterEqual(math.dist((p['x'], p['z']), z), rl.ZEBRA_CLEAR)
            for d in checks['doors']:
                self.assertGreaterEqual(math.dist((p['x'], p['z']), d['landing']), rl.DOOR_CLEAR)

    @unittest.skipUnless(HAVE_SCIPY and pins_available(), 'needs scipy and pinned commits')
    def test_outputs_current(self):
        r = subprocess.run([sys.executable, '-B', str(HERE / 'return_lighting.py'), '--check'],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    @unittest.skipUnless(HAVE_SCIPY, 'fixtures needs scipy')
    def test_lens_offset_matches_lamp_model(self):
        import numpy as np
        import fixtures
        import return_lighting as rl
        s = fixtures.Scene(None)
        s.origin(0, 0, 0, 0, 0)
        s.lamp()
        unlit = [b for b in s.batches.values() if b['mode'] == 'unlit'][0]
        pos = np.array(unlit['positions'], float).reshape(-1, 3)
        col = np.array(unlit['colors']).reshape(-1, 4)
        got = rl.lens_centres(pos, col)
        self.assertEqual(len(got), 1)
        self.assertTrue(np.allclose(got[0], rl.LENS, atol=1e-4), got)


class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name in ('fixtures.py', 'street.py'):
            shutil.copy(HERE.parent / name, self.tmp / name)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_dry_run_writes_nothing(self):
        before = {n: (self.tmp / n).read_bytes() for n in ('fixtures.py', 'street.py')}
        install.main(['--root', str(self.tmp)])
        self.assertEqual(before, {n: (self.tmp / n).read_bytes() for n in before})

    def test_apply_once(self):
        install.main(['--root', str(self.tmp), '--apply'])
        for n in ('fixtures.py', 'street.py'):
            self.assertEqual((self.tmp / n).read_text(encoding='utf-8').count(install.MARK), 1)
        with self.assertRaises(SystemExit):
            install.main(['--root', str(self.tmp), '--apply'])

    def test_refuses_crlf(self):
        p = self.tmp / 'street.py'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        with self.assertRaises(SystemExit):
            install.main(['--root', str(self.tmp)])

    def test_refuses_missing_anchor(self):
        p = self.tmp / 'fixtures.py'
        p.write_text(p.read_text(encoding='utf-8').replace("scene.batches['Kesnerkou', key]", 'x'),
                     encoding='utf-8')
        with self.assertRaises(SystemExit):
            install.main(['--root', str(self.tmp)])


if __name__ == '__main__':
    unittest.main()
