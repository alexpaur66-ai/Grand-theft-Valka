"""Tests for the reversible roof trial of Plzeňská 232/4 (tasks 86–88).

    python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import check_upper_shell as shell_check  # noqa: E402
import check_west_shell as check  # noqa: E402
from Plzenska import upper_shell, west_shell  # noqa: E402


class WestShell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = check.run()

    def test_all_checks_pass(self):
        self.assertEqual(check.failures(self.report), [])

    def test_trial_is_reversible(self):
        before = dict(upper_shell.SHELL)
        with west_shell.trial():
            self.assertIn(west_shell.WEST, upper_shell.SHELL)
        self.assertEqual(upper_shell.SHELL, before)
        self.assertNotIn(west_shell.WEST, upper_shell.SHELL)
        plain, _ = check.bake(trial=False)
        self.assertIsNone(plain.shell)
        self.assertGreater(plain.rise, 0)

    def test_party_wall_lines_up(self):
        t = self.report['thresholds']
        # Same storey pitches as 23/2: the only step left is the ground pad.
        self.assertAlmostEqual(t['coping_step_after'], t['ground'][0]-t['ground'][1], places=3)
        self.assertLess(abs(t['coping_step_after']), .5)

    def test_shop_floor_and_entries(self):
        s = self.report['scope']
        self.assertTrue(s['bays_equal'])
        self.assertEqual(s['entrances'][0], s['entrances'][1])
        self.assertIn('shop', s['entries'])
        self.assertTrue(all(s['shop_equal'].values()))

    def test_street_eyes(self):
        rows = self.report['sightlines']
        names = {r['name'] for r in rows if r['after']['top-floor_wall_seen']}
        self.assertIn('tram stop U1040Z1 (Anděl)', names)
        self.assertIn('Plzeňská zebra, south kerb', names)
        self.assertTrue(all(r['after']['long_balcony_front_seen'] for r in rows))

    def test_shared_check_helpers(self):
        # The trial reuses check_upper_shell's site lookup for both blocks.
        self.assertEqual(shell_check.site(west_shell.WEST)[0]['id'], west_shell.WEST)


if __name__ == '__main__':
    unittest.main()
