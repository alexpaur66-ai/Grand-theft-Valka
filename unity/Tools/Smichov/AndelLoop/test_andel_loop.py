"""Offline tests. Run from the repository root:
python3 -I -B -m unittest discover -s unity/Tools/Smichov/AndelLoop -p 'test_*.py'"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from shapely.geometry import Point

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from AndelLoop import loop, replay, install  # noqa: E402


class Source(unittest.TestCase):
    def test_snapshot_has_no_contributor_details(self):
        text = (HERE / 'osm-snapshot.json').read_text(encoding='utf-8')
        for key in ('"user"', '"uid"', 'changeset', 'name:'):
            self.assertNotIn(key, text)
        self.assertIn('ODbL', json.loads(text)['licence'])

    def test_directions_from_osm(self):
        bel = loop.way(loop.BELIDLE)
        self.assertEqual(bel['tags']['oneway'], 'yes')
        self.assertLess(bel['nodes'].index(338749426), bel['nodes'].index(loop.SOUTH))   # eastbound
        self.assertNotIn(loop.way(loop.STAROPRAMENNA)['tags'].get('oneway', 'no'), ('yes', '-1'))
        eb, wb = loop.way(loop.LIDICKA_EB)['tags'], loop.way(loop.LIDICKA_WB)['tags']
        self.assertEqual((eb['oneway'], eb['access']), ('yes', 'destination'))
        self.assertEqual((wb['highway'], wb['access']), ('busway', 'no'))
        self.assertEqual(loop.snapshot()['restrictions_at_junctions'], [])

    def test_legs_start_at_the_old_ends(self):
        legs = loop.legs()
        for name, end, first in (('na_belidle', loop.BELIDLE_END, True),
                                 ('lidicka_eastbound', loop.LIDICKA_EB_END, True),
                                 ('lidicka_westbound', loop.LIDICKA_WB_END, False)):
            c = legs[name][0].coords
            self.assertLess(Point(c[0] if first else c[-1]).distance(Point(end)), .10, name)


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary, cls.data, cls.groups, cls.boxes = loop.build()

    def test_loop_json_current(self):
        text = json.dumps(self.summary, ensure_ascii=False, indent=1) + '\n'
        self.assertEqual((HERE / 'loop.json').read_text(encoding='utf-8'), text)

    def test_clear_of_buildings_and_shipped_obstacles(self):
        self.assertEqual(self.summary['road_overlaps_building_m2'], 0)
        self.assertGreaterEqual(self.summary['min_road_to_building_m'], loop.CLEAR)
        self.assertGreater(self.summary['min_road_to_shipped_obstacle_m'], loop.CLEAR)

    def test_heights_meet_old_ends_and_each_other(self):
        h, _, ends = loop.heights()
        self.assertAlmostEqual(h['na_belidle'][1][0], ends['na_belidle'], places=6)
        self.assertAlmostEqual(h['lidicka_eastbound'][1][0], ends['lidicka_eastbound'], places=6)
        self.assertAlmostEqual(h['lidicka_westbound'][1][-1], ends['lidicka_westbound'], places=6)
        self.assertAlmostEqual(h['na_belidle'][1][-1], h['staropramenna'][1][0], places=6)
        self.assertAlmostEqual(h['staropramenna'][1][-1], h['lidicka_eastbound'][1][-1], places=6)
        self.assertAlmostEqual(h['preslova_stub'][1][-1], h['lidicka_westbound'][1][0], places=6)

    def test_grades_moderate(self):
        for k, g in self.summary['grades'].items():
            self.assertLess(g['max_grade_pct'], 6.0, k)

    def test_mesh_faces_up_and_is_finite(self):
        for kind, t in self.groups:
            self.assertTrue(np.isfinite(t).all())
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            self.assertTrue((n[:, 1] > 0).all(), kind)


class Replay(unittest.TestCase):
    def test_replay_current_and_clean(self):
        replay.PAVED = replay.paved_union()
        data = json.loads((HERE / 'replay.json').read_text(encoding='utf-8'))
        for route, runs in data.items():
            for key, r in runs.items():
                if key == 'length_m':
                    continue
                self.assertTrue(r['finished'], (route, key))
                self.assertEqual(r['off_paved_m2'], 0.0, (route, key))
                self.assertLess(r['max_lock_use'], 1.0, (route, key))
        # Recompute one run to make sure the file matches the code.
        path = replay.routes()['A_belidle_in_lidicka_out']
        self.assertEqual(replay.run(path, replay.CARS['gt'], 60), data['A_belidle_in_lidicka_out']['gt_60hz'])


class Installer(unittest.TestCase):
    def test_anchor_once_then_refuses(self):
        repo = Path(__file__).resolve().parents[4]
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / 'unity/Tools/Smichov'
            dst.mkdir(parents=True)
            shutil.copy(repo / 'unity/Tools/Smichov/surfaces.py', dst / 'surfaces.py')
            self.assertEqual(len(install.plan(tmp)), 1)
            subprocess.run([sys.executable, '-I', str(HERE / 'install.py'), '--repo', tmp, '--apply'],
                           check=True, capture_output=True)
            with self.assertRaises(SystemExit):
                install.plan(tmp)
            (dst / 'surfaces.py').write_bytes((dst / 'surfaces.py').read_bytes().replace(b'\n', b'\r\n'))
            with self.assertRaises(SystemExit):
                install.plan(tmp)


if __name__ == '__main__':
    unittest.main()
