"""Offline checks for KonvarceBend (tasks 509-511). Run from the repository root:

    python3 -B -m unittest discover -s unity/Tools/Architecture/KonvarceBend -p 'test_*.py'
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
from shapely import Point, Polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bend  # noqa: E402


class Bend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh, cls.info, cls.doors = bend.build()
        cls.polys = [Polygon(np.reshape(r['outline'], (-1, 2))) for r in bend.records()]

    def test_outputs_current(self):
        for script in ('select_pair.py', 'bend.py'):
            run = subprocess.run([sys.executable, '-B', str(HERE / script), '--check'], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_selection_excludes_terrace_and_touched(self):
        sel = json.loads((HERE / 'selection.json').read_text(encoding='utf-8'))
        self.assertNotIn('35184422304275', sel['chosen'])
        self.assertEqual(len(sel['chosen']), 2)
        self.assertEqual(sel['pairs'][0]['ids'], sel['chosen'])

    def test_roofs_face_up(self):
        for p, n in self.mesh.batches['Roof']:
            self.assertGreater(n[1], .99)

    def test_walls_face_outward(self):
        bad = total = 0
        for p, n in self.mesh.batches['Concrete']:
            if abs(n[1]) > .5:
                continue
            c = p.mean(0)
            probe = Point(c[0] + .2*n[0], c[2] + .2*n[2])
            back = Point(c[0] - .2*n[0], c[2] - .2*n[2])
            total += 1
            bad += any(poly.contains(probe) and not poly.contains(back) for poly in self.polys)
        self.assertGreater(total, 400)
        self.assertEqual(bad, 0)

    def test_low_geometry_stays_on_outline(self):
        """Walking contacts come from the outlines: nothing below 2.5 m above
        the game ground may stand more than 0.06 m outside them."""
        from geometry import elevation
        worst = 0.0
        for batch in self.mesh.batches.values():
            for p, _ in batch:
                for v in p:
                    g = float(elevation(np.array([v[0]]), np.array([v[2]]))[0])
                    if v[1] < g + 2.5:
                        worst = max(worst, min(poly.exterior.distance(Point(v[0], v[2])) if not poly.contains(Point(v[0], v[2])) else 0.0
                                               for poly in self.polys))
        self.assertLessEqual(worst, .06 + 1e-6)

    def test_roof_is_measured_height(self):
        meas = bend.measured()
        for b in self.info:
            self.assertAlmostEqual(b['roof_y'] - b['game_base_y'], meas[b['target_id']]['roof_low_m'], places=3)

    def test_doors_fit_under_roof(self):
        for d in self.doors:
            for h in d['clear_height_m']:
                self.assertGreaterEqual(h, bend.DOOR_H)

    def test_installer_dry_run(self):
        run = subprocess.run([sys.executable, '-B', str(HERE / 'install.py')], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('dry run', run.stdout)
        import importlib.util
        spec = importlib.util.spec_from_file_location('kb_install', HERE / 'install.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.SKIP_NEW.count("'3518"), 4)


if __name__ == '__main__':
    unittest.main()
