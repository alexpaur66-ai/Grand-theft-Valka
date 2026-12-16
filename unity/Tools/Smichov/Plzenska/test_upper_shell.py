"""Checks for the upper-shell trial of Plzeňská 23/2 (tasks 65–67).

    python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
"""
import math
import sys
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import buildings as art  # noqa: E402
import check_upper_shell as check  # noqa: E402
from Plzenska import upper_shell  # noqa: E402

SPEC = upper_shell.SHELL[art.EATERY_CASES]


def capture(name, calls, owner=art):
    original = getattr(owner, name)

    def wrapper(*a, **kw):
        calls.append((a, kw))
        return original(*a, **kw)
    return patch.object(owner, name, wrapper)


class UpperShellTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = check.site()
        cls.report = check.audit()

    def bake(self, shell=True):
        return check.bake(self.args, shell)

    def test_only_the_two_adjoining_frontages(self):
        expected = {'35184401000471', '35184401000472'}
        self.assertEqual(set(upper_shell.SHELL), expected)
        city = self.args[3]
        fitted = set()
        for i, (record, shape) in enumerate(city.parcels):
            if record['id'] in art.ANDEL:
                continue
            house = art.Building(record, shape, city.parts[i], city, defaultdict(art.Batch))
            if house.shell:
                fitted.add(record['id'])
        self.assertEqual(fitted, expected)

    def test_seeded_layout_and_shop_floor_unchanged(self):
        s = self.report['scope']
        for key in ('streams_equal', 'bays_equal', 'levels_equal',
                    'Showcase_equal', 'ShopGlass_equal', 'Prints_equal'):
            self.assertTrue(s[key], key)
        self.assertEqual(s['entrances'][0], s['entrances'][1])
        self.assertEqual(s['ground_removed'], 0)
        self.assertEqual(s['ground_added_outside_pilasters'], 0)
        self.assertEqual(s['neighbours_touched'], [])

    def test_fifth_row_and_flat_roof(self):
        house, plain = self.bake(), self.bake(shell=False)
        self.assertEqual(house.stories, plain.stories)       # seeded storeys kept
        self.assertEqual(house.rise, 0)
        self.assertGreater(plain.rise, 2)
        self.assertAlmostEqual(house.eaves, plain.eaves+plain.pitch)
        fourth = [r for r in house.shell_rows]
        calls = []
        with capture('aperture', calls):
            again = self.bake()
        y5 = again.level(again.stories)
        fifth = [a for a, _ in calls if y5 < a[3] < again.eaves]
        self.assertEqual(len(fifth), len(fourth))
        for a in fifth:
            self.assertFalse(a[9], 'plain surrounds on the fifth row')

    def test_long_balconies_skip_the_stacked_bay(self):
        # Tasks 83–85: the front run stops before the east bay with the stack;
        # the return run now covers its first bay up to the corner.
        house = self.bake()
        runs = {('front' if f is house.primary else 'turn'): (a, b)
                for f, a, b in upper_shell.balcony_runs(house, SPEC)}
        self.assertEqual(set(runs), {'front', 'turn'})
        middle, pitch, index = check.stack_bay(house)
        self.assertEqual(index, sum(1 for f, *_ in house.shell_rows if f is house.primary)-1)
        self.assertLessEqual(runs['front'][1]+.14, middle-pitch/2+1e-9)
        self.assertGreater(runs['front'][1]-runs['front'][0], 15)
        first = [(m, p) for f, i, _, m, p, *_ in house.shell_rows if f is house.turn and i == 0]
        self.assertEqual(len(first), 1)
        self.assertLessEqual(runs['turn'][0], first[0][0]-.745)
        lg = self.report['stack']['long']
        self.assertFalse(lg['fifth_over_stack']['door'])     # a window over the stack
        self.assertTrue(lg['fifth_over_old_bay']['door'])     # a door onto the return run

    def test_three_stacked_balconies_on_the_front(self):
        calls = []
        with capture('balcony', calls):
            house = self.bake()
        self.assertFalse([a for a, _ in calls if a[0] is house.turn])
        mine = [a for a, _ in calls if a[0] is house.primary]
        self.assertEqual(len(mine), 3)
        floors = sorted(round((a[3]-.04-house.level(2))/house.pitch)+2 for a in mine)
        self.assertEqual(floors, [2, 3, 4])
        self.assertEqual(sorted((round(a[1], 6), round(a[2], 6)) for a in mine),
                         sorted((round(l, 6), round(r, 6)) for _, l, r, _ in check.stack_slabs(house)))

    def test_stack_access_and_clearance(self):
        st = self.report['stack']
        self.assertEqual((st['front_balconies'], st['return_balconies']), (3, 0))
        for r in st['slabs']:
            d = r['door']
            self.assertTrue(r['drawn'])
            self.assertTrue(d['door'], r['floor'])
            self.assertGreaterEqual(d['height'], 2.0)              # door opening
            self.assertTrue(0 <= r['threshold_step'] <= .1)        # step from slab to door
            self.assertGreaterEqual(min(r['jamb_clearance']), .25)  # rail ends past both jambs
            self.assertGreaterEqual(r['corner_clearance'], .3)     # rail and slab short of the corner
            self.assertGreaterEqual(r['neighbour_clearance'], .3)  # clear of the next window
            self.assertGreaterEqual(r['headroom'], 2.1)
            self.assertGreaterEqual(r['lintel_below'], .25)
        for b in st['old_bay']:
            self.assertFalse(b['door'], b['floor'])                # a normal window again
            self.assertGreater(b['sill'], .5)

    def test_stack_camera_lines_from_both_streets(self):
        cams = {c['name']: c for c in self.report['stack']['cameras']}
        for name in ('tram stop U1040Z1 (Anděl)', 'Plzeňská zebra, south kerb', 'lane, GT eye at 10 m',
                     'Štefánikova crossing, west end', 'Štefánikova crossing, middle'):
            self.assertEqual(cams[name]['front'], 3, name)
        # East ends read from Štefánikova, west ends from the tram stop.
        self.assertEqual(cams['Štefánikova crossing, west end']['east'], 3)
        self.assertEqual(cams['tram stop U1040Z1 (Anděl)']['west'], 3)
        # Under the return the stack is round the corner and out of sight.
        self.assertEqual(cams['Štefánikova pavement under the return, 4 m out']['front'], 0)

    def test_period_ornament_removed_above_the_shops(self):
        for name in ('pediment', 'apron'):
            calls = []
            with capture(name, calls):
                self.bake()
            self.assertEqual(calls, [], name)
        calls = []
        with capture('ledge', calls, art.Wall):
            house = self.bake()
        dado = house.level(1)-.05
        # Wall.ledge(wall, left, right, low, high, depth, ...). Dentils (.143
        # deep), quoins (.105) and pilasters (.083) only start below the dado.
        for depth in (.143, .105, .083):
            high = [a for a, _ in calls if math.isclose(a[5], depth) and a[3] > dado]
            self.assertEqual(high, [], depth)
        pilasters = [a for a, _ in calls if math.isclose(a[5], .083)]
        self.assertTrue(pilasters)
        self.assertTrue(all(a[4] <= dado+1e-9 for a in pilasters))
        # Full-width belt courses: only the one over the shop floor.
        belts = {round(a[3]+.06, 3) for a, _ in calls
                 if math.isclose(a[5], .145) and a[1] == 0 and math.isclose(a[2], a[0].length)}
        self.assertEqual(belts, {round(house.level(1), 3)})

    def test_caps_are_closed(self):
        c = self.report['closure']
        self.assertEqual(c['open'], [])
        self.assertEqual(c['closed']+c['wall_backed'], c['boxes'])
        self.assertEqual(c['attic_walls_seen'], c['attic_edges'])
        self.assertAlmostEqual(c['attic_roof_m2'], c['attic_outline_m2'], places=1)
        self.assertAlmostEqual(c['main_roof_m2'], c['footprint_m2'], places=1)

    def test_roof_fit_and_envelope(self):
        r = self.report['roof']
        self.assertEqual(r['tiles'], 0)
        self.assertGreater(r['old_tiles'], 0)
        self.assertTrue(r['attic_inside'])
        self.assertLessEqual(r['street_wall_top'], SPEC['envelope'])
        self.assertLessEqual(r['terrace_rail_top'], SPEC['envelope']+.5)
        self.assertAlmostEqual(r['setback_front'], SPEC['setback'], places=3)
        self.assertAlmostEqual(r['setback_return'], SPEC['setback'], places=3)
        self.assertLess(r['highest_point'], r['measured_top'])
        self.assertAlmostEqual(r['highest_point'], r['attic_top'], places=2)

    def test_envelope_guard(self):
        with patch.dict(upper_shell.SHELL, {art.EATERY_CASES: dict(SPEC, envelope=18)}):
            with self.assertRaises(ValueError):
                art.Building(*self.args, defaultdict(art.Batch))
        with patch.dict(upper_shell.SHELL, {art.EATERY_CASES: dict(SPEC, upper_rows=6)}):
            with self.assertRaises(ValueError):
                art.Building(*self.args, defaultdict(art.Batch))

    def test_sight_lines(self):
        rows = {r['name']: r for r in self.report['sightlines']}
        # Under the walls the rail hides the set-back floor; across the
        # street and from the Štefánikova crossing it shows over the rail.
        for name in ('Plzeňská pavement under the front, 3 m out', 'lane, GT eye at 10 m'):
            self.assertEqual(rows[name]['front']['attic_shown_m'], 0, name)
        for name in ('tram stop U1040Z1 (Anděl)', 'Štefánikova crossing, east end'):
            self.assertGreater(rows[name]['front']['attic_shown_m'], .3, name)
        for row in rows.values():
            for side in ('front', 'return'):
                if row[side]:
                    self.assertGreater(row[side]['rail_deg'], row[side]['coping_deg'])

    def test_shade(self):
        sh = self.report['shade']
        self.assertEqual(sh['lines']['shaded'], sh['lines']['balconies'])
        for e in check.SUN:
            self.assertGreaterEqual(sh['shadow']['after'][e], sh['shadow']['before'][e])

    def test_both_corners_closed_at_street_height(self):
        probes = self.report['corners']['probes']
        self.assertGreaterEqual(len(probes), 10)
        for p in probes:
            self.assertTrue(p['closed'], p['name'])

    def test_bake_is_reproducible(self):
        a, b = check.triangles(self.bake()), check.triangles(self.bake())
        self.assertEqual(a, b)


if __name__ == '__main__':
    unittest.main()
