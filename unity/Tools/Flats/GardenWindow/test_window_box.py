"""Fast checks for the garden-flat window box. Run from the repository root:

    python3 -B -m unittest discover -s unity/Tools/Flats/GardenWindow
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import window_box as wb  # noqa: E402
from checks import ray_tris, soil_visibility, tri_array  # noqa: E402
sys.path.insert(0, str(wb.TOOLS / 'Smichov'))
from geometry import write_pack  # noqa: E402
from world import RES, read_pack  # noqa: E402


class WindowBoxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hard, cls.soft, cls.anchors = wb.build()
        cls.v = np.concatenate([np.asarray(cls.hard.vertices), np.asarray(cls.soft.vertices)])
        cls.report = json.loads((HERE / 'report.json').read_text())

    def test_deterministic(self):
        h, s, _ = wb.build()
        self.assertEqual(h.vertices, self.hard.vertices)
        self.assertEqual(s.vertices, self.soft.vertices)

    def test_outside_the_clip_plane_and_inside_the_reveal(self):
        self.assertLess(self.v[self.v[:, 1] >= wb.SILL_TOP, 2].max(), wb.CLIP_Z)
        self.assertAlmostEqual(self.v[:, 2].max(), wb.WALL_FACE_Z, delta=.001)
        self.assertGreaterEqual(self.v[:, 0].min(), wb.REVEAL[0])
        self.assertLessEqual(self.v[:, 0].max(), wb.REVEAL[1])

    def test_tray_rests_on_the_measured_sill(self):
        op = self.report['opening_measured']
        self.assertAlmostEqual(op['sill_top'], wb.SILL_TOP, delta=.001)
        self.assertAlmostEqual(op['sill_nose'], wb.SILL_NOSE, delta=.001)
        for z in op['mount_wall_z']:
            self.assertAlmostEqual(z, wb.WALL_FACE_Z, delta=.001)
        self.assertEqual(op['reveal_faces'], list(wb.REVEAL))
        self.assertEqual(wb.TRAY['y'][0], wb.SILL_TOP)
        self.assertLess(wb.TRAY['z'][1], wb.CLIP_Z)
        self.assertEqual(self.report['overlap_triangles'], {'tray': 0, 'box': 0})

    def test_plants_stay_low_in_the_window(self):
        planting = np.asarray(self.soft.vertices)
        self.assertLess(planting[:, 1].max(), wb.PLANT_TOP + .03)
        for v in self.report['view'].values():
            self.assertLess(v['masked_pct'], 15)

    def test_open_top_and_oblique_soil_visibility(self):
        origin = (wb.U, 1.3, sum(wb.BOX['z'])/2)
        t = ray_tris(np.asarray(origin), np.array([0., -1., 0.]), tri_array(self.hard))
        self.assertAlmostEqual(origin[1] - t, wb.SOIL_Y)
        views = soil_visibility(self.hard, self.soft)
        self.assertGreater(views['directly above']['visible'], 70)
        self.assertGreater(views['at the window']['visible'], 60)
        self.assertGreater(views['bedroom doorway']['visible'], 20)
        self.assertEqual(views['entrance landing']['visible'], 0)

    def test_plant_roots_meet_the_soil(self):
        # Each four-triangle leaf or stem starts at its base.
        bases = np.asarray(self.soft.vertices)[::12]
        b = wb.BOX
        planted = ((bases[:, 0] > b['x'][0]+wb.WALL) & (bases[:, 0] < b['x'][1]-wb.WALL)
                   & (bases[:, 1] >= wb.SOIL_Y-.004) & (bases[:, 1] <= wb.SOIL_Y)
                   & (bases[:, 2] > b['z'][0]+wb.WALL) & (bases[:, 2] < b['z'][1]-wb.WALL))
        # The 102 upright leaves, 21 flower stems and six trailing roots.
        self.assertEqual(np.count_nonzero(planted), 129)

    def test_budget(self):
        self.assertLessEqual(len(self.hard.triangles) + len(self.soft.triangles), 1000)

    def test_pack_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'GardenWindow.bytes'
            write_pack(path, wb.batches(self.hard, self.soft))
            got = read_pack(path)
            self.assertEqual(path.read_bytes(), (RES / (wb.PACK + '.bytes')).read_bytes())
        self.assertEqual([b['name'] for b in got], ['Garden flat window box', 'Garden flat window box planting'])
        world = wb.to_world(self.hard.vertices)
        np.testing.assert_allclose(got[0]['positions'], world, atol=1e-3)
        for batch in got:
            a, b, c = batch['indices'].T
            p, n = batch['positions'], batch['normals']
            face = np.cross(p[b]-p[a], p[c]-p[a])
            self.assertTrue(((face * (n[a]+n[b]+n[c])).sum(1) > 0).all())

    def test_nothing_reachable_from_the_room(self):
        self.assertEqual(self.report['room']['inside_room_vertices'], 0)
        self.assertGreater(self.report['street']['min_clearance_above_ground_m'], 1.2)


if __name__ == '__main__':
    unittest.main()
