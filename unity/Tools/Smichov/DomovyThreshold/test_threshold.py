"""Checks for the Ženské domovy threshold study (tasks 308–310).

    python3 -I -m unittest discover -s unity/Tools/Smichov/DomovyThreshold -v
"""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'Domovy'), str(HERE)]
import domovy as D  # noqa: E402
import recipe  # noqa: E402
import threshold as T  # noqa: E402

RESULT = json.loads(T.CLUSTER.read_text(encoding='utf-8'))


class Outputs(unittest.TestCase):
    def test_pack_and_table_are_current(self):
        run = subprocess.run([sys.executable, '-I', str(HERE / 'threshold.py'), '--check'],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_pack_decodes_with_outward_winding_and_budget(self):
        batches = D.read_pack(T.PACK)
        self.assertEqual({b['name'] for b in batches},
                         {f'DomovyThreshold · {n}' for n in ('stone', 'glazing', 'metal', 'lamp', 'threshold')})
        total = 0
        for b in batches:
            tri = b['positions'][b['indices']].astype(float)
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            stored = b['normals'][b['indices'][:, 0]]
            self.assertTrue((np.einsum('ij,ij->i', n, stored) > 0).all(), b['name'])
            total += len(tri)
            if b['texture']:
                self.assertTrue((D.RES / (Path(b['texture']).name + '.png')).exists(), b['texture'])
        self.assertLessEqual(total, 400)


class Survey(unittest.TestCase):
    def test_game_wall_matches_mapped_outline(self):
        layer = D.Layer()
        f = layer.body[RESULT['survey']['face']]
        nodes = {n['id']: np.array(n['xz']) for n in T.sources()['nodes']}
        self.assertLess(np.linalg.norm(f.a - nodes[338726937]), .3)
        self.assertLess(np.linalg.norm(f.b - nodes[338726939]), .3)

    def test_weakest_frontage_is_the_doorless_stroupeznickeho_side(self):
        weakest = RESULT['survey']['weakest']
        self.assertFalse(weakest['door'])
        self.assertEqual(weakest['faces'], [1, 2, 3, 4, 5])
        self.assertEqual(weakest, max((r for r in RESULT['survey']['runs'] if not r['door']),
                                      key=lambda r: r['length']))
        # The mapped complex has one entrance node, on the north court.
        self.assertEqual(T.sources()['complex']['entrances'], [3808331000])
        address = RESULT['address']
        self.assertTrue(address['inside_outline'])
        self.assertEqual(address['street_walls_with_door'], [])

    def test_choice_keeps_clear_of_the_waiting_group(self):
        pick = RESULT['chosen']
        self.assertGreaterEqual(pick['to_group'], T.GROUP_CLEAR)
        better = [c for c in RESULT['candidates'] if c['ok'] and c['stop_cos'] > pick['stop_cos']]
        self.assertEqual(better, [])


class Fit(unittest.TestCase):
    c = RESULT['checks']

    def test_nothing_below_head_height_projects_past_domovy_limit(self):
        self.assertLessEqual(self.c['max_depth_below_2_5m'], D.HUG)
        self.assertGreaterEqual(self.c['min_depth'], -.001)

    def test_retained_windows_stay_clear(self):
        self.assertGreaterEqual(self.c['nearest_pane_gap'], T.PANE_GAP)
        self.assertGreater(self.c['gap_to_sill_above'], .5)

    def test_threshold_is_flush_on_pavement(self):
        lo, hi = self.c['threshold_lift_mm']
        self.assertTrue(4 <= lo <= hi <= 12)
        self.assertTrue(self.c['threshold_on_pavement'])
        self.assertTrue(self.c['jamb_foot_below_ground'])
        self.assertLess(self.c['sill_line_fall_mm'], 25)

    def test_walkers_and_group_keep_clear(self):
        self.assertGreater(self.c['min_walker_clearance'], T.WALK_CLEAR)
        self.assertGreater(self.c['group_to_solids'], 1.)

    def test_pavement_routes_reach_stop_metro_and_main_entrance(self):
        for name, route in RESULT['access'].items():
            self.assertIsNotNone(route, name)
            self.assertGreaterEqual(route['widest_route_clear_width'], .9, name)
            self.assertLess(route['steepest_grade_pct'], 5., name)


class Read(unittest.TestCase):
    def test_day_contrast_appears_and_lamp_is_seen(self):
        for name, row in RESULT['read'].items():
            self.assertLess(abs(row['weber_before']), .05, name)
            self.assertGreater(abs(row['weber_after']), .3, name)
            self.assertGreater(row['lamp_pixels'], 0, name)

    def test_lamp_lights_the_threshold(self):
        lux = RESULT['lamp_lux']
        self.assertGreater(min(lux['1.0 m']), 20)


class Recipe(unittest.TestCase):
    def test_edit_is_local(self):
        report = recipe.compare()
        self.assertEqual(report['Domovy · plaster west']['removed'] + report['Domovy · plaster west']['added'], 0)
        self.assertEqual(report['Domovy · metalwork']['removed'] + report['Domovy · metalwork']['added'], 0)
        glazing = report['Domovy · windows and doors']
        self.assertEqual((glazing['removed'], glazing['added']), (2, 0))
        # tints.assign re-pairs one neighbouring window; nothing else moves.
        self.assertLessEqual(glazing['recoloured'], 2)
        east = report['Domovy · plaster east']
        self.assertEqual(east['recoloured'], 0)
        # Only the plaster's bottom return along this wall is re-split around the doorway.
        f = D.faces_of(D.outline('buildings.json', D.COMPLEX))[RESULT['recipe']['face']]
        for c in east['elsewhere_centroids']:
            _, d = f.local(np.array([c[0]]), np.array([c[2]]))
            self.assertLess(abs(d[0]), .2)

    def test_committed_diff_matches_recipe(self):
        old, new = recipe.patched_source()
        import difflib
        diff = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                            'a/unity/Tools/Smichov/Domovy/domovy.py',
                                            'b/unity/Tools/Smichov/Domovy/domovy.py'))
        self.assertEqual(diff, (HERE / 'recipe.diff').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
