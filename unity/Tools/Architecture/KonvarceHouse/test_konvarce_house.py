"""Regression tests for KonvarceHouse (tasks 419-421). No archives or network needed.

    python3 -I -B -m unittest discover -s unity/Tools/Architecture/KonvarceHouse -p 'test_*.py'

Needs numpy and shapely 2 (and scipy where Smichov/geometry needs it).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import house  # noqa: E402
import install  # noqa: E402
import select_house  # noqa: E402


class Selection(unittest.TestCase):
    def test_selection_is_current_and_chooses_this_outline(self):
        data = select_house.survey()
        self.assertEqual(json.loads((HERE / 'selection.json').read_text(encoding='utf-8')), json.loads(json.dumps(data)))
        self.assertEqual(data['chosen'], house.KEY)

    def test_chosen_is_not_touched_by_detail_packets(self):
        self.assertNotIn(int(house.KEY) - select_house.OFFSET, select_house.touched_ways())
        # the two HouseEntries doors and the fitted HillHomes houses are excluded
        for way in (50215594, 50215591, 50215477, 50215602, 50215380):
            self.assertIn(way, select_house.touched_ways())


class Shell(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = house.build()
        cls.summary = json.loads(json.dumps(house.summary(cls.h)))

    def test_house_json_is_current(self):
        self.assertEqual(json.loads((HERE / 'house.json').read_text(encoding='utf-8')), self.summary)

    def test_roof_is_the_measured_roof(self):
        roof = json.loads((HERE / 'roof.json').read_text(encoding='utf-8'))
        ys = [v[1] for t in self.h['roof_tris'] for v in t]
        self.assertAlmostEqual(max(ys) - self.h['base'], roof['top_m'], places=2)
        self.assertAlmostEqual(min(ys) - self.h['base'], roof['eave_m'], places=2)

    def test_archived_elevations_wind_outward(self):
        import numpy as np
        from shapely import LineString, Point

        edges = [(LineString((e['a'], e['b'])), e['n']) for e in self.h['edges']]
        arrays = self.h['mesh'].arrays()
        for part in ('render', 'glass', 'frame', 'door'):
            vertices, indices = arrays[part]
            for tri in vertices[indices]:
                center = Point(tri[:, [0, 2]].mean(axis=0))
                _, outward = min(edges, key=lambda e: e[0].distance(center))
                normal = np.cross(tri[1]-tri[0], tri[2]-tri[0])
                self.assertGreater(normal[[0, 2]] @ outward, 0, part)

    def test_budget(self):
        self.assertLess(self.summary['triangles_total'], 4000)

    def test_garden_wall_keeps_clear_of_footways_drive_and_solids(self):
        c = self.summary['checks']
        self.assertGreater(c['garden_wall_to_footway_edge_m'], 0.5)
        self.assertGreater(c['garden_wall_to_drive_line_m'], house.CARRIAGEWAY_CLEAR)
        self.assertGreater(c['garden_wall_to_nearest_solid_m'], 0.05)
        self.assertGreater(c['garden_wall_to_other_footprints_m'], 1.0)

    def test_player_square_fits_garden_gate_and_landing(self):
        c = self.summary['checks']
        for name, gap in c['player_square_clearance_m'].items():
            self.assertGreater(gap, 0.05, name)
        self.assertGreater(c['player_gate_walk_min_clearance_m'], 0.05)

    def test_entrance_on_street_facade(self):
        e = self.summary['entrance']
        self.assertEqual(e['xz'], self.summary['checks']['street_facade_mid_xz'])

    def test_collision_rows_reproduce_wall_runs(self):
        rows = self.summary['proposed_collisions']
        self.assertEqual(len(rows), 2)
        for row, wall in zip(rows, self.h['garden']):
            self.assertLess(house.box(row).hausdorff_distance(wall.buffer(house.GARDEN_T/2, cap_style='flat')), 0.002)


class Installer(unittest.TestCase):
    def scratch(self, extra=''):
        root = Path(tempfile.mkdtemp())
        for rel, old, _ in install.EDITS:
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('header\n' + old + extra + 'footer\n', encoding='utf-8')
        return root

    def test_anchors_match_once_on_main(self):
        ok, report = install.plan(HERE.parents[3])
        self.assertTrue(ok, report)

    def test_refuses_duplicate_anchor(self):
        root = self.scratch()
        rel, old, _ = install.EDITS[0]
        (root / rel).write_text(old + old, encoding='utf-8')
        self.assertFalse(install.plan(root)[0])

    def test_refuses_crlf_and_second_run(self):
        root = self.scratch()
        self.assertTrue(install.plan(root)[0])
        rel, old, new = install.EDITS[1]
        (root / rel).write_text(new, encoding='utf-8')
        self.assertFalse(install.plan(root)[0])
        root = self.scratch()
        rel = install.EDITS[0][0]
        (root / rel).write_bytes((root / rel).read_bytes().replace(b'\n', b'\r\n'))
        self.assertFalse(install.plan(root)[0])


if __name__ == '__main__':
    unittest.main()
