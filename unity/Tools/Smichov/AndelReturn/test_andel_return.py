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
    def scratch(self, surfaces=None, street=None):
        d = Path(tempfile.mkdtemp())
        for rel, text in ((install.REL, surfaces), (install.STREET, street)):
            p = d / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            src = (REPO / rel).read_text(encoding='utf-8')
            p.write_bytes((src if text is None else text(src)).encode('utf-8'))
        return d

    def test_main_anchor_once_and_refuses_twice(self):
        d = self.scratch()
        try:
            out = install.plan(d)
            self.assertEqual([p.relative_to(d).as_posix() for p, _ in out], [install.REL, install.STREET])
            self.assertEqual(out[0][1].count(install.MARK), 1)
            street = out[1][1]
            self.assertEqual(street.count(install.MARK), 1)
            self.assertEqual(street.count('andel_return.tile_layers(tile, layers, original, corridor.active(tile))'), 1)
            self.assertEqual(street.count('andel_return.kerb_drawn(group, connector)'), 1)
            self.assertEqual(street.count('connector=andel_return.kerb_groups()'), 1)
            self.assertEqual(street.count('andel_return.base_layers(layers)'), 2)
            for p, text in out:
                p.write_text(text, encoding='utf-8')
            with self.assertRaises(SystemExit):
                install.plan(d)
        finally:
            shutil.rmtree(d)

    def test_nothing_written_if_street_anchor_missing(self):
        d = self.scratch(street=lambda s: s.replace('            local = layers if corridor.active(tile) else original\n', ''))
        try:
            before = (d / install.REL).read_bytes()
            with self.assertRaises(SystemExit):
                install.plan(d)
            self.assertEqual((d / install.REL).read_bytes(), before)
        finally:
            shutil.rmtree(d)

    def test_refuses_crlf(self):
        for kw in ({'surfaces': lambda s: s.replace('\n', '\r\n')}, {'street': lambda s: s.replace('\n', '\r\n')}):
            d = self.scratch(**kw)
            try:
                with self.assertRaises(SystemExit):
                    install.plan(d)
            finally:
                shutil.rmtree(d)


class Partition(unittest.TestCase):
    """Regression checks for the two #324 review cases (street selector and asphalt cap)."""

    @classmethod
    def setUpClass(cls):
        sys.path[:0] = [str(HERE.parent)]
        import surfaces
        from DriveLinks import corridor
        cls.surfaces, cls.corridor = surfaces, corridor
        cls.base = corridor.extend(surfaces.district())
        cls.ext = study.extend(cls.base)

    def test_outer_matches_surfaces(self):
        self.assertEqual(tuple(self.surfaces.OUTER), study.OUTER)

    def test_single_material_everywhere(self):
        import itertools
        import shapely as sh
        names = ('asphalt', 'stone', 'sidewalk', 'grass', 'gravel')
        for a, b in itertools.combinations(names, 2):
            before = sh.intersection(self.base[a], self.base[b]).area
            after = sh.intersection(self.ext[a], self.ext[b]).area
            self.assertLessEqual(after - before, 1e-4, f'{a}/{b}')
        ext = self.ext
        self.assertLess(sh.difference(ext['road'], sh.union(ext['asphalt'], ext['stone'])).area, 1e-4)
        self.assertLess(sh.difference(sh.union(ext['asphalt'], ext['stone']), ext['road']).area, 1e-4)
        cover = lambda L: sh.union_all([L[n] for n in names])
        self.assertLess(sh.difference(cover(self.base), cover(ext)).area, 1e-4)

    def test_new_setts_not_asphalt(self):
        import shapely as sh
        _, _, stone = study.new_paving()
        self.assertGreater(stone.area, 100)
        self.assertLess(sh.intersection(self.ext['asphalt'], stone).area, 1e-4)

    def test_selected_tiles_are_exactly_the_changed_tiles(self):
        import partition
        changed, selected = [], []
        for t in partition.tiles():
            if any(self._diff(t, n) for n in ('asphalt', 'stone', 'sidewalk', 'grass', 'gravel', 'road')):
                changed.append(t[:2])
            if study.active(t):
                selected.append(t[:2])
        self.assertTrue(changed)
        self.assertEqual(changed, selected)
        # The old selector (DriveLinks corridor only) misses every one of them.
        self.assertFalse(any(self.corridor.active(t) for t in partition.tiles() if t[:2] in changed))

    def _diff(self, t, n):
        import shapely as sh
        box = sh.box(*t)
        return sh.symmetric_difference(sh.intersection(self.base[n], box), sh.intersection(self.ext[n], box)).area > 1e-6

    def test_corridor_tiles_keep_their_layers(self):
        # DriveLinks tiles and kerbs are cut from the layers extend() was given,
        # so their triangles stay as shipped; return tiles use the extension.
        self.assertIs(study.base_layers(self.ext), self.base)
        self.assertIs(study.base_layers(self.base), self.base)
        import partition
        orig = object()
        for t in partition.tiles():
            got = study.tile_layers(t, self.ext, orig, self.corridor.active(t))
            want = self.ext if study.active(t) else (self.base if self.corridor.active(t) else orig)
            self.assertIs(got, want)

    def test_kerb_passes_draw_each_group_once(self):
        groups = {-108, -107, 5, -9} | set(study.kerb_groups())
        for g in groups:
            passes = [study.kerb_drawn(g, False), study.kerb_drawn(g, True), study.kerb_drawn(g, study.kerb_groups())]
            self.assertEqual(sum(passes), 1, g)

    def test_contract_current(self):
        import contract
        self.assertEqual((HERE / 'contract.json').read_text(encoding='utf-8'), contract.text())

    def test_kerb_groups_cover_the_new_road(self):
        import math
        import shapely as sh
        road, _, _ = study.new_paving()
        for x, z in sh.get_coordinates(sh.get_rings(sh.get_parts(road))):
            self.assertIn(math.floor(x / 192) * 100 + math.floor(z / 192), study.kerb_groups())
        self.assertTrue(study.kerb_groups().isdisjoint({-108, -107}))


if __name__ == '__main__':
    unittest.main()
