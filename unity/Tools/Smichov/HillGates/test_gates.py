"""Tests for the HillGates cluster (tasks 290-292). About 10 s."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gates as G  # noqa: E402

CTX, OUT, DATA = G.evaluate()
R = DATA['report']
C = R['checks']


class Cluster(unittest.TestCase):
    def test_outputs_current(self):
        text = json.dumps(DATA, ensure_ascii=False, indent=1)+'\n'
        self.assertEqual(G.OUT.read_text(encoding='utf-8'), text)

    def test_inside_window_after_the_parked_pick(self):
        s0, s1 = R['stations_m']
        self.assertGreaterEqual(s0, G.PARKED[0] + 2.5)
        self.assertLessEqual(s1, G.WINDOW[1])
        self.assertGreaterEqual(C['parked_pick_2363_gap_m'], .6)

    def test_contacts(self):
        self.assertTrue(C['all_solids_on_free_lawn_with_passage'])
        self.assertGreaterEqual(C['min_gap_to_installed_solids_m'], C['passage_m'])
        self.assertGreaterEqual(C['min_gap_to_paving_m'], .3)
        self.assertEqual(C['footway_paving_overlap_m2'], 0)

    def test_access(self):
        self.assertGreaterEqual(C['gate_clear_width_m'], C['passage_m'])
        self.assertGreaterEqual(C['walk_line_through_gate_clearance_m'], G.K.BODY/2)
        self.assertGreater(C['door_and_garage_approaches_gap_m'], G.K.APPROACH_GAP)
        self.assertGreater(C['leaf_bottom_rail_over_swing_ground_m'], 0)

    def test_neighbours_and_views(self):
        self.assertGreater(C['porch_209_gap_m'], 5)
        self.assertFalse(C['view_218_house_row_crosses_cluster'])
        self.assertGreater(C['drive_line_gap_m'], 4.5)
        seen, total = C['seen_from_uphill_drive_samples']
        self.assertGreater(total, 0)
        self.assertGreaterEqual(seen/total, .8)

    def test_budget_and_meshes(self):
        self.assertLess(R['triangles_total'], 2000)
        for m in OUT['meshes']:
            self.assertEqual(len(m['indices']) % 3, 0)

    def test_base_below_ground(self):
        """Every wall length and pier reaches below the lowest ground under it."""
        import numpy as np
        p = np.asarray(OUT['meshes'][0]['positions'], float)
        for row in OUT['solid']:
            rect = G.K.rectangles([row])[0]
            ground = CTX.ground(G.sh.get_coordinates(rect)[:-1])
            inside = G.sh.contains_xy(rect.buffer(.01), p[:, 0], p[:, 2])
            self.assertTrue(inside.any())
            self.assertLess(p[inside, 1].min(), ground.min())


if __name__ == '__main__':
    unittest.main()
