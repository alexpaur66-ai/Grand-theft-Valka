"""Tests for the set-back roof of Plzeňská 232/4 (tasks 86–88).

    python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import check_west_shell as check  # noqa: E402
from Plzenska import upper_shell, west_shell  # noqa: E402


class WestShell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = check.run()

    def test_all_checks_pass(self):
        self.assertEqual(check.failures(self.report), [])

    def test_disable_only_west_for_comparison(self):
        before = dict(upper_shell.SHELL)
        with west_shell.without_west():
            self.assertEqual(set(upper_shell.SHELL), {upper_shell.EAST})
        self.assertEqual(upper_shell.SHELL, before)
        self.assertIn(upper_shell.WEST, upper_shell.SHELL)
        plain, _ = check.bake(fitted=False)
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
        self.assertEqual(s['shop_triangles'], 52)
        self.assertTrue(all(s['shop_equal'].values()), s['shop_equal'])

    def test_street_eyes(self):
        rows = self.report['sightlines']
        self.assertEqual([r['before']['ridge_deg'] for r in rows], [33.2, 36.7, 39.4, 42.2, 23.7, 28.0])
        self.assertTrue(all(r['before']['eaves_seen'] for r in rows))
        names = {r['name'] for r in rows if r['after']['top-floor_wall_seen']}
        self.assertIn('tram stop U1040Z1 (Anděl)', names)
        self.assertIn('Plzeňská zebra, south kerb', names)
        self.assertTrue(all(r['after']['long_balcony_front_seen'] for r in rows))

    def test_setback_and_balcony_face_plzenska_only(self):
        house, args = check.bake()
        self.assertEqual(args[0]['id'], upper_shell.WEST)
        self.assertIsNone(house.turn)
        self.assertEqual(upper_shell.street_faces(house, house.shell), (house.primary,))
        run, = upper_shell.balcony_runs(house, house.shell)
        self.assertIs(run[0], house.primary)
        self.assertEqual(house.walls, upper_shell.RENDER)
        self.assertEqual(house.city.stats['shell attic windows'], 7)


if __name__ == '__main__':
    unittest.main()
