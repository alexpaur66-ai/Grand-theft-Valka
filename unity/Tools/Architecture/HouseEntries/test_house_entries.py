"""Tasks 350-352 checks. Run from the repository root:

    python3 -I -B -m unittest discover -s unity/Tools/Architecture/HouseEntries
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import house_entries as E  # noqa: E402

DATA = json.loads(E.DATA.read_text(encoding='utf-8'))


class Current(unittest.TestCase):
    def test_outputs_are_current(self):
        data, obj = E.build()
        self.assertEqual(E.dump(data), E.DATA.read_text(encoding='utf-8'))
        self.assertEqual(obj, E.OBJ.read_text(encoding='utf-8'))


class Entrances(unittest.TestCase):
    def test_chosen_walls_had_no_seeded_door(self):
        lacking = {(r['way'], r['wall']) for r in DATA['survey']['walls'] if r['seeded_doors'] == 0}
        for rec in DATA['entrances']:
            self.assertIn((rec['way'], rec['wall']), lacking)

    def test_avoids_other_packets(self):
        for rec in DATA['entrances']:
            self.assertNotIn(rec['way'], E.AVOID_WAYS)
            st = rec['checks']['drive_line_station_m']
            self.assertFalse(E.AVOID_STATIONS[0] <= st <= E.AVOID_STATIONS[1])

    def test_clear_of_printed_openings_and_corners(self):
        for rec in DATA['entrances']:
            c = rec['checks']
            self.assertEqual(c['door_window_overlap_m'], 0)
            self.assertEqual(c['canopy_window_overlap_m'], 0)
            self.assertGreaterEqual(c['corner_clearance_m'], E.CORNER_CLEAR)
            self.assertGreater(c['canopy_top_below_eaves_m'], .3)

    def test_walkable_path(self):
        for rec in DATA['entrances']:
            c = rec['checks']
            self.assertLessEqual(c['path_largest_rise_m'], E.RISER)
            self.assertLessEqual(abs(c['path_end_minus_public_surface_0_3m_beyond_m']), .225)  # WalkModel MAX_RISE
            self.assertGreaterEqual(c['path_top_minus_highest_ground_min_m'], -E.BURIED)
            self.assertEqual(c['path_crosses_other_footprints'], [])
            self.assertEqual(c['path_crosses_existing_solids'], 0)
            self.assertIn(c['path_end_surface'], ('pavement', 'asphalt', 'setts'))
            self.assertGreater(c['player_clearance_m'], 0)

    def test_walk_rows_match_pieces(self):
        rows = E.walk_rows(DATA)
        self.assertEqual(len(rows), sum(1 + len(r['path']['pieces']) for r in DATA['entrances']))
        for row in rows:
            self.assertEqual(len(row), 6)


class Geometry(unittest.TestCase):
    def test_budget_and_outward_winding(self):
        records, _ = E.meshes(DATA)
        total = sum(len(r['indices'])//3 for r in records)
        self.assertLess(total, 1500)
        from collections import defaultdict
        from buildings import Batch
        for rec in DATA['entrances']:
            b = defaultdict(Batch)
            E.cuboid(b['x'], E.Local(rec), -.5, .5, 0, 1, 0, 1, 'ffffff', 'lrtbf')
            p, ids = np.array(b['x'].points), np.array(b['x'].indices)
            c = p.mean(0)
            out = [np.dot(np.cross(p[j]-p[i], p[k]-p[i]), p[[i, j, k]].mean(0)-c) for i, j, k in ids]
            self.assertTrue(all(o > 0 for o in out))

    def test_door_in_front_of_wall(self):
        # The leaf face, frame and surround never sit behind the wall plane.
        _, batches = E.meshes(DATA)
        for rec in DATA['entrances']:
            o, n = np.array(rec['door_xz']), np.array(rec['normal'])
            for b in batches.values():
                p = np.array(b.points)[:, [0, 2]]
                near = np.linalg.norm(p - o, axis=1) < 1.0
                self.assertGreaterEqual(float(((p[near] - o) @ n).min()), -1e-3)


class Integration(unittest.TestCase):
    def test_diff_applies_to_this_checkout(self):
        root = HERE.parents[3]
        r = subprocess.run(['git', 'apply', '--check', '--unidiff-zero', str(HERE / 'integration.diff')],
                           cwd=root, capture_output=True, text=True)
        if r.returncode and 'already exists' not in r.stderr and 'patch does not apply' in r.stderr:
            # Already applied (integrated checkout): it must then reverse cleanly.
            r = subprocess.run(['git', 'apply', '--check', '-R', '--unidiff-zero', str(HERE / 'integration.diff')],
                               cwd=root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
