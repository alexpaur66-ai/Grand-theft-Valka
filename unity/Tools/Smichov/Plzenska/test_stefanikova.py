"""Checks for the Štefánikova return of Plzeňská 23/2 (tasks 62–64).

    python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
"""
import math
import sys
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import buildings as art  # noqa: E402
import stefanikova  # noqa: E402

SPEC = art.RETURN[art.EATERY_CASES]


def capture(name, calls, owner=art):
    original = getattr(owner, name)

    def wrapper(*a, **kw):
        calls.append((a, kw))
        return original(*a, **kw)
    return patch.object(owner, name, wrapper)


class ReturnTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = stefanikova.site()
        cls.report = stefanikova.audit()
        cls.rows = {r['name']: r for r in stefanikova.sightlines()}

    def bake(self, turn=True):
        return stefanikova.bake(self.args, turn)

    def test_only_this_footprint(self):
        self.assertEqual(set(art.RETURN), {'35184401000472'})
        house = self.bake()
        start, end = (house.turn.x, house.turn.z), house.turn.xz(house.turn.length)
        self.assertLess(math.dist(start, stefanikova.CORNER), .001)
        self.assertLess(math.dist(end, stefanikova.RETURN[1]), .001)
        self.assertAlmostEqual(house.turn.length, 16.56, places=2)

    def test_layout_streams_and_rooms_unchanged(self):
        r = self.report
        self.assertTrue(r['streams_equal'])
        self.assertTrue(r['bays_equal'])
        self.assertEqual(r['entrances'][0], r['entrances'][1])
        for material in ('Showcase', 'ShopGlass', 'Prints'):
            self.assertTrue(r[f'{material}_equal'], material)

    def test_geometry_stays_on_the_two_facades(self):
        r = self.report
        self.assertLessEqual(set(r['where']), {'front', 'return', 'corner'})
        self.assertEqual(r['inside_footprint'], 0)
        self.assertEqual(r['neighbours_touched'], [])
        # Only the fascia carried across the corner pier is new on the front.
        self.assertLess(r['where'].get('front', 0), 60)

    def test_glazing_turns_the_corner_without_doors_or_lettering(self):
        calls = []
        with capture('modern_front', calls):
            house = self.bake()
        turn = [(a, kw) for a, kw in calls if a[0] is house.turn]
        a, b = SPEC['glazing']
        self.assertEqual(len(turn), 6)
        lefts = sorted(x[0][1] for x in turn)
        rights = sorted(x[0][2] for x in turn)
        self.assertAlmostEqual(lefts[0], a)
        self.assertAlmostEqual(rights[-1], b)
        for left, right in zip(rights, lefts[1:]):
            self.assertAlmostEqual(left, right)  # contiguous bays
        for args, kw in turn:
            self.assertFalse(args[6], 'no new entrance on the return')
            self.assertIsNone(args[7], 'no random stream reaches the return glazing')
            self.assertEqual(args[5], 8)  # the dining glazing of the front
            self.assertIsNone(kw.get('lettering'))
            self.assertLess(args[4], house.level(1))

    def test_ground_floor_windows_replaced_upper_windows_kept(self):
        calls = []
        with capture('aperture', calls):
            fitted = self.bake()
        def returning(wall):  # the wall that starts at the Štefánikova corner
            return math.dist((wall.x, wall.z), stefanikova.CORNER) < .001

        on_turn = [a for a, _ in calls if returning(a[0])]
        self.assertTrue(all(a[0] is fitted.turn for a in on_turn))
        calls.clear()
        with capture('aperture', calls):
            plain = self.bake(turn=False)
        before = [a for a, _ in calls if returning(a[0])]
        ground = [a for a in before if a[3] < plain.level(1)-.5]
        self.assertEqual(len(ground), 6)
        self.assertFalse([a for a in on_turn if a[3] < fitted.level(1)-.5])
        self.assertEqual(len(on_turn), len(before)-6)
        # Same window centres, widths and tiles above the ground floor.
        self.assertEqual([(a[1], a[2], a[5]) for a in on_turn],
                         [(a[1], a[2], a[5]) for a in before if a[3] >= plain.level(1)-.5])

    def test_corner_balconies(self):
        calls = []
        with capture('balcony', calls):
            house = self.bake()
        mine = [a for a, _ in calls if a[0] is house.turn]
        self.assertEqual(len(mine), len(SPEC['balconies']))
        floors = sorted(round((a[3]-.04-house.level(2))/house.pitch)+2 for a in mine)
        self.assertEqual(floors, list(SPEC['balconies']))
        for a in mine:
            self.assertAlmostEqual(a[1]-.14, -SPEC['overhang'])  # slab reaches past the corner
            self.assertLess(a[2], 2.6)                            # first bay only
            self.assertGreater(a[3]-.12, house.level(2)-.2)       # well above the pavement
        self.assertFalse([a for a, _ in calls if a[0] is house.primary])

    def test_profile_closes_the_outside_corner(self):
        calls = []
        with capture('ledge', calls, art.Wall):
            house = self.bake()
        # Blocks that end at the corner and reach back by their own depth.
        fillers = [a for a, _ in calls if a[0] is house.turn and a[2] == 0 and a[1] < 0]
        # Frieze and cornice, and the belt courses. The upper shell
        # (upper_shell.py) keeps only the first-floor belt.
        belts = (1,) if house.shell else (1, house.stories-1)
        self.assertEqual(len(fillers), 4+3*len(belts))
        tops = {round(a[4], 3) for a in fillers}
        self.assertIn(round(house.eaves+.047, 3), tops)
        for floor in belts:
            self.assertIn(round(house.level(floor)+.145, 3), tops)
        for a in fillers:
            self.assertAlmostEqual(-a[1], a[5], places=6)
        # The dark fascia and its cap continue on both sides of the pier.
        fascia = [a for a, _ in calls if a[5] in (.135, .17) and (
            a[0] is house.turn and a[1] < 0 or a[0] is house.primary and a[2] == house.primary.length)]
        self.assertEqual(len(fascia), 4)

    def test_closed_from_plzenska_pavement(self):
        house = self.bake()
        face = house.turn
        mesh = face.lime.export((0, 0), art.LIME)
        triangles = mesh['positions'][mesh['indices'].reshape(-1, 3)].astype(float)
        eye = np.array([-9., 1.65, 14.])
        a, b, c = triangles.transpose(1, 0, 2)
        normals = np.cross(b-a, c-a)

        def covered(point):
            # A sight ray must hit an outward triangle at the expected point.
            toward = eye - point
            front = normals @ toward > 0
            coplanar = abs(((point-a)*normals).sum(axis=1)) < 1e-5*np.linalg.norm(normals, axis=1)
            inside = front & coplanar
            for p, q in ((a, b), (b, c), (c, a)):
                inside &= (np.cross(q-p, point-p)*normals).sum(axis=1) >= -1e-10
            self.assertTrue(inside.any(), f'Open corner at {point}')

        for floor in SPEC['balconies']:
            y = house.level(floor)+.04
            covered(np.array(face.at(-.175, y-.03)))  # exposed slab back
            covered(np.array(face.at(-.30, y+.945)))  # exposed end of the rail
        # The front and the return are not perpendicular. Probe between
        # their outer edges at the fascia, both belt courses and the coping.
        probes = [(.135, 3.8), (.17, 4.1), (.208, house.level(1)+.12), (.25, house.eaves)]
        if not house.shell:
            probes.append((.208, house.level(4)+.12))
        for depth, y in probes:
            front = np.array(house.primary.at(house.primary.length, y, depth))
            covered(.96*front + .04*np.array(face.at(-depth, y, depth)))

    def test_render_follows_the_table(self):
        house, plain = self.bake(), self.bake(turn=False)
        self.assertEqual(house.walls, SPEC['render'])
        self.assertNotEqual(plain.walls, SPEC['render'])
        # Without the eatery table (check_plzenska's plain bake) nothing changes.
        unseeded = art.Building(*self.args, defaultdict(art.Batch))
        unseeded.eatery = {}
        unseeded.bake()
        self.assertEqual(unseeded.walls, plain.walls)
        self.assertFalse(unseeded.returning(unseeded.turn))

    def test_sightlines(self):
        rows = self.rows
        # From Plzeňská the return is edge-on or turned away: only the
        # corner, the balcony ends and the fascia read from the lane.
        for name in ('tram stop U1040Z1 (Anděl)', 'Plzeňská zebra, north kerb', 'lane, GT eye at 10 m'):
            self.assertEqual(rows[name]['turn']['fraction'], 0, name)
            self.assertEqual(rows[name]['front']['fraction'], 1, name)
        self.assertLess(rows['lane, GT eye at 0 m']['turn']['span'], 1)
        for name in ('Štefánikova crossing, west end', 'Štefánikova crossing, middle',
                     'Štefánikova pavement by the north corner'):
            self.assertEqual(rows[name]['turn']['fraction'], 1, name)
            self.assertGreater(rows[name]['turn']['span'], 20, name)

    def test_bake_is_reproducible(self):
        self.assertEqual(stefanikova.digest(self.bake()), stefanikova.digest(self.bake()))


if __name__ == '__main__':
    unittest.main()
