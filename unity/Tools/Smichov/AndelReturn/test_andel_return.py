"""Offline checks for the Na Bělidle return study. No network, no repo writes."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import install  # noqa: E402
import route  # noqa: E402
import study  # noqa: E402

REPO = HERE.parents[3]


class Graph(unittest.TestCase):
    def test_tag_rules(self):
        self.assertIsNone(route.car_access({'highway': 'busway', 'access': 'no'}))
        self.assertIsNone(route.car_access({'highway': 'busway'}))
        self.assertEqual(route.car_access({'highway': 'service', 'access': 'destination'}), 'destination')
        self.assertIsNone(route.car_access({'highway': 'residential', 'access': 'private'}))
        self.assertEqual(route.car_access({'highway': 'residential', 'motor_vehicle': 'destination'}), 'destination')
        self.assertEqual(route.directions({'oneway': 'yes'}), (True, False))
        self.assertEqual(route.directions({'oneway': '-1'}), (False, True))
        self.assertEqual(route.directions({}), (True, True))

    def test_real_ways(self):
        g = route.graph()
        self.assertIsNone(g[(25675223, 7806104772, 608944896)]['access'])        # Na Bělidle westbound
        self.assertEqual(g[(7806104772, 25675223, 608944896)]['access'], 'yes')  # Na Bělidle eastbound
        self.assertEqual(g[(25675223, 1511563758, 4415017)]['access'], 'yes')    # Staropramenná is two-way
        self.assertEqual(g[(25675223, 339038077, 106483723)]['access'], 'yes')   # southern Staropramenná, south only
        self.assertIsNone(g[(339038077, 25675223, 106483723)]['access'])

    def test_restriction_semantics(self):
        # 1380645: only_straight_on from Lidická 1198928573 via 4696829354 to 476017587
        self.assertTrue(route.turn_ok(1198928573, 4696829354, 476017587, 0, 1))
        self.assertFalse(route.turn_ok(1198928573, 4696829354, 4053743, 0, 1))
        # 1919501 exempts trams/psv/bicycles but not cars
        self.assertFalse(route.turn_ok(4053743, 25532540, 4053743 + 1, 0, 1))

    def test_routes_current(self):
        self.assertEqual((HERE / 'routes.json').read_text(encoding='utf-8'), route.dump(route.results()))

    def test_best_route(self):
        best = route.results()['legal'][0]
        self.assertEqual([l['way'] for l in best['legs']],
                         [608944896, 106483723, 27112458, 27889955, 25919746, 1122408692, 57403672])
        self.assertAlmostEqual(best['length_new_m'], 652.33, places=1)
        for l in best['legs']:
            self.assertEqual(l['access'], 'yes')

    def test_rejections(self):
        rej = route.results()['rejected']
        self.assertEqual({b['rule'] for b in rej['allow_busway_and_access_no']['illegal_legs']}, {'busway'})
        self.assertEqual({b['rule'] for b in rej['ignore_oneway']['illegal_legs']}, {'oneway'})
        self.assertLess(rej['ignore_oneway']['length_new_m'], 220)
        self.assertEqual(rej['ignore_turn_restrictions']['illegal_legs'], [])

    def test_destination_preserved(self):
        for r in route.results()['legal']:
            self.assertTrue(all(l['access'] == 'yes' for l in r['legs']))


class Study(unittest.TestCase):
    def test_outputs_current(self):
        out = subprocess.run([sys.executable, '-B', str(HERE / 'study.py'), '--check'],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_joins_and_houses(self):
        s = json.loads((HERE / 'study.json').read_text(encoding='utf-8'))
        best = s['routes'][0]
        for j in best['joins']:
            self.assertLess(j['gap_m'], 1.0)
            self.assertLess(j['axis_angle_deg'], 20)
            self.assertGreater(j['shipped_overlap_m2'], 1)
        self.assertEqual(best['houses'], [])
        self.assertLessEqual(best['profile']['max_grade_pct'], 4.0)


class Install(unittest.TestCase):
    def scratch(self, text):
        d = Path(tempfile.mkdtemp())
        p = d / install.REL
        p.parent.mkdir(parents=True)
        p.write_bytes(text.encode('utf-8'))
        return d, p

    def test_main_anchor_once_and_refuses_twice(self):
        src = (REPO / install.REL).read_text(encoding='utf-8')
        d, p = self.scratch(src)
        try:
            path, text = install.plan(d)
            self.assertEqual(text.count(install.MARK), 1)
            p.write_text(text, encoding='utf-8')
            with self.assertRaises(SystemExit):
                install.plan(d)
        finally:
            shutil.rmtree(d)

    def test_refuses_crlf(self):
        src = (REPO / install.REL).read_text(encoding='utf-8')
        d, _ = self.scratch(src.replace('\n', '\r\n'))
        try:
            with self.assertRaises(SystemExit):
                install.plan(d)
        finally:
            shutil.rmtree(d)


if __name__ == '__main__':
    unittest.main()
