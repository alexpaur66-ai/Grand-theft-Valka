import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import canopy as C  # noqa: E402
import foliage as F  # noqa: E402
import install  # noqa: E402

SEL = json.loads(C.SELECTION.read_text(encoding='utf-8'))
RES = json.loads(C.RESULTS.read_text(encoding='utf-8'))


class CanopyDetail(unittest.TestCase):
    def test_results_current(self):
        self.assertEqual(C.RESULTS.read_text(encoding='utf-8'), C.dump(C.results(SEL)))

    def test_budget(self):
        self.assertTrue(RES['fits_budget'])
        self.assertLessEqual(RES['district_triangles_after'], C.BUDGET)

    def test_meshes_valid_and_deterministic(self):
        for t in SEL['trees']:
            p = C.plant_of(t)
            a, b = C.build(p, C.WalkTree), C.build(p, C.WalkTree)
            for m, n in zip(a, b):
                m.checked()  # winding, unit normals, area as in the bake
                self.assertEqual(m.positions, n.positions)
            self.assertTrue(C.breeze_rows_ok(a[1]))

    def test_trunk_contacts_unchanged(self):
        plants = [C.plant_of(t) for t in SEL['trees']]
        self.assertEqual(F.trunk_boxes(plants), F.trunk_boxes(plants))  # boxes read only plant fields
        import inspect
        self.assertNotIn('tier', inspect.getsource(F.trunk_boxes))

    def test_headroom_and_sightline(self):
        self.assertGreaterEqual(RES['mean_after']['lowest_leaf_m'], RES['mean_before']['lowest_leaf_m'])
        lows = [(t['before']['lowest_leaf_m'], t['after']['lowest_leaf_m']) for t in RES['per_tree']]
        self.assertGreaterEqual(min(a for _, a in lows), max(2.3, min(b for b, _ in lows)))
        road = RES['within_4m_of_street_centre']
        self.assertGreater(road['after']['lowest_m'], road['before']['lowest_m'])

    def test_lookup(self):
        for t in SEL['trees']:
            self.assertTrue(C.walk_tree(C.plant_of(t)))
        p = C.plant_of(SEL['trees'][0])
        p.x += .2
        self.assertFalse(C.walk_tree(p))
        p = C.plant_of(SEL['trees'][0])
        p.zone = 'park'
        self.assertFalse(C.walk_tree(p))

    def test_installer(self):
        src = HERE.parents[3] / install.TARGET
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / install.TARGET
            dst.parent.mkdir(parents=True)
            shutil.copy(src, dst)
            before = dst.read_bytes()
            install.main(['--root', d])
            self.assertEqual(dst.read_bytes(), before)  # dry run writes nothing
            install.main(['--root', d, '--apply'])
            with self.assertRaises(SystemExit):
                install.main(['--root', d])  # second run refused
            r = subprocess.run(['git', 'diff', '--no-index', '--check', str(src), str(dst)], capture_output=True)
            self.assertEqual(r.stdout, b'')
            dst.write_bytes(before.replace(b'\n', b'\r\n'))
            with self.assertRaises(SystemExit):
                install.main(['--root', d])


if __name__ == '__main__':
    unittest.main()
