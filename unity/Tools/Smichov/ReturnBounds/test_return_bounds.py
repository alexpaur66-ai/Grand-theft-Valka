import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import bounds  # noqa: E402
import install  # noqa: E402


class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        paths = {e[1] for e in install.EDITS} | {install.SURFACES, 'unity/Assets/PragueDrive/FootRoute/FootRoute.cs'}
        for rel in paths:
            (self.tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, self.tmp / rel)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_install(self, *extra):
        return install.main(['--repo', str(self.tmp), *extra])

    def test_refuses_without_outer(self):
        with self.assertRaises(SystemExit):
            self.run_install()

    def test_dry_run_writes_nothing(self):
        before = {p: p.read_bytes() for p in self.tmp.rglob('*') if p.is_file()}
        self.run_install('--with-outer')
        self.assertEqual(before, {p: p.read_bytes() for p in self.tmp.rglob('*') if p.is_file()})

    def test_apply_once_then_refuse(self):
        self.run_install('--with-outer', '--apply')
        numbers = bounds.derive(self.tmp)
        self.assertEqual(numbers['bounds_m']['east'], 408)
        self.assertEqual(numbers['atlas_px'], [1260, 3528])
        self.assertTrue(numbers['street_mask']['shader_matches_bounds'])
        self.assertEqual(numbers['street_mask']['metres_per_px'][0], .5)
        self.assertTrue(numbers['district_route']['tier0_fits'] and numbers['district_route']['tier2_fits'])
        self.assertEqual(numbers['driving_recovery_x'], 398)
        with self.assertRaises(SystemExit):
            self.run_install('--with-outer', '--apply')
        # With OUTER already at 408 (the integrator's edit) the rest still refuses a second run.
        with self.assertRaises(SystemExit):
            self.run_install('--apply')

    def test_after_integrator_outer_edit(self):
        p = self.tmp / install.SURFACES
        p.write_text(p.read_text(encoding='utf-8').replace(install.OLD_OUTER, install.NEW_OUTER), encoding='utf-8')
        self.run_install('--apply')
        self.assertEqual(bounds.derive(self.tmp)['bounds_m']['east'], 408)

    def test_crlf_refused(self):
        p = self.tmp / install.EDITS[0][1]
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        with self.assertRaises(SystemExit):
            self.run_install('--with-outer')


class Numbers(unittest.TestCase):
    def test_main_numbers(self):
        n = bounds.derive(REPO)
        if n['bounds_m']['east'] != 336:
            self.skipTest('checkout already moved the bound')
        self.assertEqual(n['atlas_px'], [1152, 3528])
        self.assertEqual(n['district_route']['tier0_cells'], 140825)
        self.assertTrue(n['district_route']['tier0_fits'])
        self.assertEqual(n['mask_shift_if_shader_unchanged_m']['336'], 72.0)

    def test_unpatched_route_budget_breaks_at_408(self):
        # 3.6 m lattice over 840 x 2352 m against the shipped 220*660 budget.
        self.assertEqual(bounds.lattice(840, 2352, 3.6), 153925)
        self.assertGreater(bounds.lattice(840, 2352, 3.6), 220 * 660)
        self.assertGreater(bounds.lattice(840, 2352, 3.6, 1.8), 220 * 660)
        self.assertLessEqual(bounds.lattice(840, 2352, 3.6), 240 * 660)

    def test_memory_outputs_consistent(self):
        # memory-*.txt are recorded runs of Memory/ (production DistrictRoute).
        main = (HERE / 'memory-main.txt').read_text(encoding='utf-8')
        wide = (HERE / 'memory-408.txt').read_text(encoding='utf-8')
        self.assertIn('MaxCells 145200; whole-district coarse grid 215 x 655 = 140825', main)
        self.assertIn('MaxCells 158400; whole-district coarse grid 235 x 655 = 153925', wide)
        self.assertIn('29 B per cell -> %d B' % (29 * 145200), main)
        self.assertIn('29 B per cell -> %d B' % (29 * 158400), wide)
        for text in (main, wide):
            self.assertEqual(text.count('warm allocation 0 B'), 2)
            self.assertTrue(text.rstrip().endswith('PASS  ReturnBounds memory'))

    def test_report_current(self):
        if bounds.derive(REPO)['bounds_m']['east'] != 336:
            self.skipTest('report.json records main')
        self.assertEqual(bounds.main(['--repo', str(REPO), '--check']), 0)


if __name__ == '__main__':
    unittest.main()
