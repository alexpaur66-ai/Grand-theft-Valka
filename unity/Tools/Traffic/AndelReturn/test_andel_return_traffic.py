"""Offline tests for the Na Bělidle return lane (tasks 476–478).

  python3 unity/Tools/Traffic/AndelReturn/pinned.py
  python3 -m unittest discover -s unity/Tools/Traffic/AndelReturn -p 'test_*.py'
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import lane  # noqa: E402

HAVE_PIN = all((lane.PIN / n).exists() or p.exists() for n, p in lane.SOURCES.items())


@unittest.skipUnless(HAVE_PIN, 'run pinned.py first')
class Lane(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.points, cls.turns, cls.limit, cls.signal, cls.cross = lane.build()

    def test_runtime_format(self):
        rows = lane.rows()
        self.assertEqual(rows[0], '@Na Bělidle return,0,0')
        self.assertEqual(rows, lane.rows())
        p = np.array([[float(v) for v in r.split(',')[:2]] for r in rows[1:]])
        step = np.sum(np.diff(p, axis=0)**2, axis=1)
        self.assertTrue(np.all((step > .96) & (step < 1.03)), 'StreetTraffic needs 1 m samples')
        self.assertGreaterEqual(len(p), 24)
        self.assertTrue(np.all((self.limit > 0) & (self.limit < 16)))
        self.assertTrue(set(np.unique(self.signal)) <= {-1, 0, 1})

    def test_turns_follow_the_route(self):
        self.assertEqual([t for _, t in self.turns], [1, -1, 1, 1, 1])
        for station, turn in self.turns:
            self.assertTrue(np.all(self.signal[station-26:station+7] == turn))

    def test_radius_within_the_24_degree_lock(self):
        h = lane.heading(self.points)
        k = np.abs(np.convolve(np.gradient(h), np.ones(5)/5, 'same'))
        self.assertGreaterEqual(1/k.max(), 2.48/np.tan(np.radians(24)))

    def test_slow_over_every_mapped_zebra(self):
        z = {n: (x, y) for x, y, n in lane.zebras()}
        for node in z:
            i = int(np.argmin(np.linalg.norm(self.points - z[node], axis=1)))
            self.assertLess(np.linalg.norm(self.points[i] - z[node]), 1.0)
            self.assertEqual(self.cross[i], 1)
            self.assertLessEqual(self.limit[i], 5.4)
        # 479–481's zebra, OSM node 1511563738 (route s 450.6–454.2).
        i = int(np.argmin(np.linalg.norm(self.points - z[1511563738], axis=1)))
        self.assertTrue(np.all(self.cross[i-2:i+3] == 1))

    def test_direction_and_negative_control(self):
        import geometry_check as g
        self.assertGreater(g.wrong_way(self.points, None), .99)
        self.assertLess(g.wrong_way(self.points[::-1].copy(), None), -.99)


class Installer(unittest.TestCase):
    def scratch(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        for rel in {e[0] for e in install.EDITS}:
            (d/rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO/rel, d/rel)
        return d

    def call(self, d, *extra):
        return subprocess.run([sys.executable, '-I', str(HERE/'install.py'), '--repo', str(d), *extra],
                              capture_output=True, text=True)

    def test_anchors_once_apply_once(self):
        d = self.scratch()
        before = {r: (d/r).read_bytes() for r in {e[0] for e in install.EDITS}}
        r = self.call(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(before, {k: (d/k).read_bytes() for k in before}, 'dry run wrote')
        self.assertEqual(self.call(d, '--apply').returncode, 0)
        self.assertIn('TrafficVoices = 12', (d/'unity/Assets/PragueDrive/Sound/DriveSynth.cs').read_text())
        again = self.call(d, '--apply')
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('already installed', again.stderr)

    def test_refuses_crlf(self):
        d = self.scratch()
        p = d/'unity/Checks/Sound/TramRide.cs'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        r = self.call(d)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('CRLF', r.stderr)


if __name__ == '__main__':
    unittest.main()
